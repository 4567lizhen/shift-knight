import type { Rng } from './rng';

/**
 * 锻造室的落锤（2026-11-28 Jacky 重新定义，原来是 6 台固定在铁砧上的液压锤）：
 * 「它不是在固定位置落下来，它是随机去落，而且是挑玩家周围的位置随机去落，对玩家的走位产生影响」
 * 「在场景中它没有实体……落下来的视觉效果：首先是阴影，就是一个阴影逐渐逐渐变大……然后等真正掉下来的时候，
 *   就是从上方直接砸下来一个巨大的一个正方形的铁柱，然后砸在这儿，然后对周围产生一些冲击波的伤害影响，然后直接压死在里面的这个敌人，
 *   如果玩家在里面的话产生大量的伤害。然后呢，它比如说砸在地上，两秒钟之后它会缓缓的升起」。
 * 这里只管时间和几何（纯 TypeScript）；伤害、画面在 src/game/levels/forge.ts 和 src/game/forgePillars.ts。数在 FORGE.pillar
 */
export interface PillarCfg {
  /** 开打后第几秒落第一根；之后每隔 every 秒（随机）落一根 */
  firstSec: number;
  every: readonly [number, number];
  /** 落在离骑士多远的一圈里 */
  ring: readonly [number, number];
  /** aheadChance 的概率挑在骑士前进方向 ±aheadDeg 度里（逼他改走位），其余随便哪个方向 */
  aheadDeg: number;
  aheadChance: number;
  /** 挑落点最多试几次 */
  tries: number;
  /** 方柱脚印半边长（世界像素） */
  half: number;
  /** 阴影变大（预警）、砸下来、压在地上、升回去各几秒 */
  warnSec: number;
  dropSec: number;
  holdSec: number;
  riseSec: number;
  /** 升起来这一段的前几成还是实心的（底还贴着地） */
  solidRise: number;
}

export type PillarPhase = 'warn' | 'drop' | 'down' | 'rise' | 'gone';

const ORDER: readonly PillarPhase[] = ['warn', 'drop', 'down', 'rise', 'gone'];

export class Pillar {
  phase: PillarPhase = 'warn';
  /** 这一阶段过了几秒 */
  t = 0;

  constructor(
    readonly x: number,
    readonly y: number,
    private readonly cfg: PillarCfg,
  ) {}

  private len(p: PillarPhase): number {
    const c = this.cfg;
    return p === 'warn' ? c.warnSec : p === 'drop' ? c.dropSec : p === 'down' ? c.holdSec : p === 'rise' ? c.riseSec : 0;
  }

  /** 这一阶段走了几成（0~1） */
  get k(): number {
    const l = this.len(this.phase);
    return l > 0 ? Math.min(1, this.t / l) : 1;
  }

  /** 往前走 dt 秒；返回这一帧新进入的阶段（可能一帧跨好几个） */
  update(dt: number): PillarPhase[] {
    const entered: PillarPhase[] = [];
    this.t += dt;
    while (this.phase !== 'gone' && this.t >= this.len(this.phase)) {
      this.t -= this.len(this.phase);
      this.phase = ORDER[ORDER.indexOf(this.phase) + 1];
      entered.push(this.phase);
    }
    return entered;
  }

  /** 柱子离地多高（0 = 压在地上，1 = 在天上、画面外）：往下砸是加速的，升起来先慢后快 */
  get lift(): number {
    const k = this.k;
    if (this.phase === 'drop') return 1 - k * k;
    if (this.phase === 'down') return 0;
    if (this.phase === 'rise') return k * k;
    return 1;
  }

  /** 地上的阴影多大（0~1，乘脚印大小）：预警时从 from 长到满，升起来时缩回去 */
  shadow(from: number): number {
    if (this.phase === 'warn') return from + (1 - from) * this.k;
    if (this.phase === 'rise') return 1 - (1 - from) * this.k;
    if (this.phase === 'gone') return 0;
    return 1;
  }

  /** 实心（挡人挡怪）：压在地上，或者刚开始升、底还贴着地 */
  get solid(): boolean {
    return this.phase === 'down' || (this.phase === 'rise' && this.k < this.cfg.solidRise);
  }

  /** 点（带半径 pad）碰到方柱脚印 */
  inside(px: number, py: number, pad = 0): boolean {
    const h = this.cfg.half + pad;
    return Math.abs(px - this.x) <= h && Math.abs(py - this.y) <= h;
  }

  /** 把半径 r 的圆推出脚印：碰到了返回推出去的位置，没碰到返回 null */
  pushOut(px: number, py: number, r: number): { x: number; y: number } | null {
    const h = this.cfg.half;
    const dx = px - this.x;
    const dy = py - this.y;
    // 圆心在方块外：离方块最近的点比 r 近就沿那个方向推开
    const cx = Math.max(-h, Math.min(h, dx));
    const cy = Math.max(-h, Math.min(h, dy));
    const ox = dx - cx;
    const oy = dy - cy;
    const d2 = ox * ox + oy * oy;
    if (d2 > 0) {
      if (d2 >= r * r) return null;
      const d = Math.sqrt(d2);
      return { x: this.x + cx + (ox / d) * r, y: this.y + cy + (oy / d) * r };
    }
    // 圆心在方块里：从最近的那条边推出去
    const toR = h - dx;
    const toL = dx + h;
    const toB = h - dy;
    const toT = dy + h;
    const m = Math.min(toR, toL, toB, toT);
    if (m === toR) return { x: this.x + h + r, y: py };
    if (m === toL) return { x: this.x - h - r, y: py };
    if (m === toB) return { x: px, y: this.y + h + r };
    return { x: px, y: this.y - h - r };
  }
}

/**
 * 挑落点：离骑士 ring 那一圈里随机一点；aheadChance 的概率挑在前进方向 ±aheadDeg 里。
 * canLand 说不行（墙外、沉下去的地板、和别的柱子叠着）就再试，试 tries 次都不行返回 null
 */
export function pickPillarSpot(
  kx: number,
  ky: number,
  heading: number,
  rng: Rng,
  cfg: PillarCfg,
  canLand: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  for (let i = 0; i < cfg.tries; i++) {
    const ahead = rng.next() < cfg.aheadChance;
    const a = ahead ? heading + rng.range(-1, 1) * ((cfg.aheadDeg * Math.PI) / 180) : rng.range(0, Math.PI * 2);
    const d = rng.range(cfg.ring[0], cfg.ring[1]);
    const x = kx + Math.cos(a) * d;
    const y = ky + Math.sin(a) * d;
    if (canLand(x, y)) return { x, y };
  }
  return null;
}

/** 管所有落锤：到点挑落点落一根，往前走，走完的清掉 */
export class PillarDropper {
  readonly pillars: Pillar[] = [];
  private next: number;

  constructor(private readonly cfg: PillarCfg) {
    this.next = cfg.firstSec;
  }

  /**
   * 往前走 dt 秒。active = false 时不落新的（BOSS 战、开场、倒地），已经在落的照常走完。
   * 返回这一帧开始预警的、砸到地上的
   */
  update(
    dt: number,
    active: boolean,
    kx: number,
    ky: number,
    heading: number,
    rng: Rng,
    canLand: (x: number, y: number) => boolean,
  ): { warns: Pillar[]; slams: Pillar[] } {
    const warns: Pillar[] = [];
    const slams: Pillar[] = [];
    for (const p of this.pillars) if (p.update(dt).includes('down')) slams.push(p);
    for (let i = this.pillars.length - 1; i >= 0; i--) if (this.pillars[i].phase === 'gone') this.pillars.splice(i, 1);
    if (active) {
      this.next -= dt;
      if (this.next <= 0) {
        this.next = rng.range(this.cfg.every[0], this.cfg.every[1]);
        const gap = this.cfg.half * 2.2;
        const ok = (x: number, y: number) => canLand(x, y) && this.pillars.every((p) => Math.abs(p.x - x) > gap || Math.abs(p.y - y) > gap);
        const s = pickPillarSpot(kx, ky, heading, rng, this.cfg, ok);
        if (s) {
          const p = new Pillar(s.x, s.y, this.cfg);
          this.pillars.push(p);
          warns.push(p);
        }
      }
    }
    return { warns, slams };
  }

  /** 把半径 r 的东西推出所有实心的柱子；碰到了返回新位置，没碰到返回 null */
  pushOut(x: number, y: number, r: number): { x: number; y: number } | null {
    let px = x;
    let py = y;
    let hit = false;
    for (const p of this.pillars) {
      if (!p.solid) continue;
      const o = p.pushOut(px, py, r);
      if (o) {
        px = o.x;
        py = o.y;
        hit = true;
      }
    }
    return hit ? { x: px, y: py } : null;
  }
}

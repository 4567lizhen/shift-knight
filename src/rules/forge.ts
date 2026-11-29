/**
 * 第二关锻造室的三样机关（2026-11-28 Jacky：「会影响人物和怪物方向的地面传送带，时不时从天而降砸飞骑士和敌人的重型锻造锤，
 * 从天花板喷射会遮挡视野的泄露蒸汽炉」）。玩法细节是第二关会话的提议，Jacky 没点头前都算假设；数值在 src/data/forge.ts。
 * 纯规则，不 import Phaser：这里只管「什么时候、在哪儿、多大」，画和伤害结算在游戏那边。
 */
import type { Rng } from './rng';

// 地面传送带 2026-11-29 拿掉了（Jacky：「把第二关传送带去掉，把这个元素去掉，我认为不太好」）

// ---------- 按阶段循环的机关（锤子用） ----------

/** 一个机关的一轮：先等 idle（每轮随机），再依次走 phases，走完回到 idle */
export interface CycleCfg {
  /** 每轮等多久（秒，区间内随机） */
  idle: readonly [number, number];
  /** 开局第一次等多久（秒，区间内随机；错开，免得一开局全场一起动） */
  first: readonly [number, number];
}

export class PhaseCycle<P extends string> {
  phase: P | 'idle' = 'idle';
  /** 在这个阶段里过了多久 */
  t = 0;
  private wait: number;
  private idx = -1;

  constructor(readonly phases: readonly { name: P; sec: number }[], readonly cfg: CycleCfg, private readonly rng: Rng) {
    this.wait = rng.range(cfg.first[0], cfg.first[1]);
  }

  /** 这个阶段走了几成（0–1）；idle 时是等了几成 */
  get k(): number {
    if (this.idx < 0) return this.wait > 0 ? Math.min(1, this.t / this.wait) : 1;
    const sec = this.phases[this.idx].sec;
    return sec > 0 ? Math.min(1, this.t / sec) : 1;
  }

  /** 正在等（idle）就让下一次 update 立刻进入第一个阶段 */
  startNow(): void {
    if (this.idx < 0) this.t = Math.max(this.t, this.wait);
  }

  /** 回到等待、重新随机等多久（所在的地板沉下去时用） */
  reset(): void {
    this.idx = -1;
    this.phase = 'idle';
    this.t = 0;
    this.wait = this.rng.range(this.cfg.idle[0], this.cfg.idle[1]);
  }

  /** 往前走 dt 秒；返回这一帧刚进入的阶段（按顺序，一帧可能跨好几个） */
  update(dt: number): (P | 'idle')[] {
    const entered: (P | 'idle')[] = [];
    this.t += dt;
    for (let guard = 0; guard < 16; guard++) {
      const dur = this.idx < 0 ? this.wait : this.phases[this.idx].sec;
      if (this.t < dur) break;
      this.t -= dur;
      this.idx++;
      if (this.idx >= this.phases.length) {
        this.idx = -1;
        this.wait = this.rng.range(this.cfg.idle[0], this.cfg.idle[1]);
      }
      this.phase = this.idx < 0 ? 'idle' : this.phases[this.idx].name;
      entered.push(this.phase);
    }
    return entered;
  }
}

// ---------- 锻造锤 ----------

export interface HammerDef {
  x: number;
  y: number;
}

export interface HammerCfg extends CycleCfg {
  /** 预警（地上洋红虚线圈 + 链条声）多久 */
  warnSec: number;
  /** 往下砸多久（很快） */
  dropSec: number;
  /** 砸在铁砧上停多久 */
  holdSec: number;
  /** 慢慢升回去多久 */
  riseSec: number;
}

export type HammerPhase = 'warn' | 'drop' | 'down' | 'rise';

export class Hammer {
  readonly cycle: PhaseCycle<HammerPhase>;
  constructor(readonly def: HammerDef, cfg: HammerCfg, rng: Rng) {
    this.cycle = new PhaseCycle<HammerPhase>(
      [
        { name: 'warn', sec: cfg.warnSec },
        { name: 'drop', sec: cfg.dropSec },
        { name: 'down', sec: cfg.holdSec },
        { name: 'rise', sec: cfg.riseSec },
      ],
      cfg,
      rng,
    );
  }

  /** 锤头离铁砧多高（1 = 吊在最高处，0 = 砸在铁砧上）：往下砸是加速的，升回去是先快后慢 */
  get height(): number {
    const { phase, k } = this.cycle;
    if (phase === 'drop') return 1 - k * k;
    if (phase === 'down') return 0;
    if (phase === 'rise') return 1 - (1 - k) * (1 - k);
    return 1;
  }

  /** 预警走了几成（不在预警时 0）：画虚线圈里那圈越长越大的细线 */
  get warn(): number {
    return this.cycle.phase === 'warn' ? this.cycle.k : 0;
  }

  /** 往前走 dt 秒，返回这一帧有没有砸到底（砸到底那一刻结算伤害、掀飞、震屏） */
  update(dt: number): boolean {
    return this.cycle.update(dt).includes('down');
  }
}

// ---------- 铁水渠（开局浇满圆池以后往外流） ----------

/** 一段熔炼槽：横的或竖的，宽 = 格子边长；铁水从 sources 里的端点流进来 */
export interface TroughSeg {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/**
 * 熔炼槽切成一格格（边长 cell，格子对齐到 cell 网格），每格离最近的源头有多远（沿槽走，格数）。
 * 铁水往前流的时候，前沿走到哪一格、哪一格就满（2026-11-28 Jacky：「在地上先预留一些这种熔炼液或者说钢铁的槽，等 BOSS 出场的时候，这些熔炼液直接进场」）。
 * 返回 key = `${ix},${iy}`（格子坐标），值 = 格数；源头接不上的格子不在里面
 */
export function troughField(segs: readonly TroughSeg[], sources: readonly (readonly [number, number])[], cell: number): Map<string, number> {
  const cells = new Set<string>();
  for (const s of segs) {
    const ax = Math.round(Math.min(s.x0, s.x1) / cell);
    const bx = Math.round(Math.max(s.x0, s.x1) / cell);
    const ay = Math.round(Math.min(s.y0, s.y1) / cell);
    const by = Math.round(Math.max(s.y0, s.y1) / cell);
    for (let ix = ax; ix <= bx; ix++) for (let iy = ay; iy <= by; iy++) cells.add(`${ix},${iy}`);
  }
  const dist = new Map<string, number>();
  const q: [number, number][] = [];
  for (const [sx, sy] of sources) {
    const k = `${Math.round(sx / cell)},${Math.round(sy / cell)}`;
    if (!cells.has(k) || dist.has(k)) continue;
    dist.set(k, 0);
    q.push([Math.round(sx / cell), Math.round(sy / cell)]);
  }
  for (let h = 0; h < q.length; h++) {
    const [x, y] = q[h];
    const d = dist.get(`${x},${y}`)!;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const k = `${x + dx},${y + dy}`;
      if (!cells.has(k) || dist.has(k)) continue;
      dist.set(k, d + 1);
      q.push([x + dx, y + dy]);
    }
  }
  return dist;
}

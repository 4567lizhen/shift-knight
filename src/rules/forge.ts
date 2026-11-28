/**
 * 第二关锻造室的三样机关（2026-11-28 Jacky：「会影响人物和怪物方向的地面传送带，时不时从天而降砸飞骑士和敌人的重型锻造锤，
 * 从天花板喷射会遮挡视野的泄露蒸汽炉」）。玩法细节是第二关会话的提议，Jacky 没点头前都算假设；数值在 src/data/forge.ts。
 * 纯规则，不 import Phaser：这里只管「什么时候、在哪儿、多大」，画和伤害结算在游戏那边。
 */
import type { Rng } from './rng';

// ---------- 传送带 ----------

export type BeltDir = 'E' | 'W' | 'N' | 'S';

export interface BeltDef {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  dir: BeltDir;
}

export const BELT_VEC: Record<BeltDir, readonly [number, number]> = { E: [1, 0], W: [-1, 0], N: [0, -1], S: [0, 1] };

/**
 * 站在 (x, y) 的东西被传送带带着走的速度（px/s）。只加速度、不改朝向；
 * 叠在一起的传送带速度相加（布局里不叠，以防万一）。不在传送带上返回 0
 */
export function beltPush(belts: readonly BeltDef[], x: number, y: number, speed: number): { vx: number; vy: number } {
  let vx = 0;
  let vy = 0;
  for (const b of belts) {
    if (x < b.x0 || x > b.x1 || y < b.y0 || y > b.y1) continue;
    const [dx, dy] = BELT_VEC[b.dir];
    vx += dx * speed;
    vy += dy * speed;
  }
  return { vx, vy };
}

// ---------- 按阶段循环的机关（锤子、蒸汽炉共用） ----------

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

// ---------- 蒸汽炉 ----------

export interface SteamDef {
  x: number;
  y: number;
}

export interface SteamCfg extends CycleCfg {
  /** 喷之前嘶嘶响、冒小股汽多久 */
  hissSec: number;
  /** 喷：一团汽从小涨到满 */
  burstSec: number;
  /** 满着停多久 */
  lingerSec: number;
  /** 散掉多久 */
  fadeSec: number;
  /** 满的时候半径（px） */
  radius: number;
}

export type SteamPhase = 'hiss' | 'burst' | 'linger' | 'fade';

export class SteamVent {
  readonly cycle: PhaseCycle<SteamPhase>;
  constructor(readonly def: SteamDef, readonly cfg: SteamCfg, rng: Rng) {
    this.cycle = new PhaseCycle<SteamPhase>(
      [
        { name: 'hiss', sec: cfg.hissSec },
        { name: 'burst', sec: cfg.burstSec },
        { name: 'linger', sec: cfg.lingerSec },
        { name: 'fade', sec: cfg.fadeSec },
      ],
      cfg,
      rng,
    );
  }

  /** 这一刻这团汽多大、多浓：r = 半径 px，a = 浓度 0–1（1 = 完全挡住） */
  get cloud(): { r: number; a: number } {
    const { phase, k } = this.cycle;
    const R = this.cfg.radius;
    if (phase === 'burst') {
      const e = 1 - (1 - k) * (1 - k);
      return { r: R * (0.3 + 0.7 * e), a: e };
    }
    if (phase === 'linger') return { r: R, a: 1 };
    if (phase === 'fade') return { r: R * (1 + 0.15 * k), a: 1 - k };
    return { r: 0, a: 0 };
  }

  /** 往前走 dt 秒，返回这一帧刚进入的阶段（'hiss' 时放嘶嘶声，'burst' 时放喷汽声） */
  update(dt: number): (SteamPhase | 'idle')[] {
    return this.cycle.update(dt);
  }
}

/** 一点在不在这团汽里、被挡了几成（0–1）：中间全挡，最外一圈往外淡 */
export function steamCover(v: SteamVent, x: number, y: number, edge = 0.25): number {
  const { r, a } = v.cloud;
  if (r <= 0 || a <= 0) return 0;
  const d = Math.hypot(x - v.def.x, y - v.def.y) / r;
  if (d >= 1) return 0;
  return d <= 1 - edge ? a : (a * (1 - d)) / edge;
}

// ---------- 熔炼槽（BOSS 进场时灌铁水） ----------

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

// ---------- 满地低雾（偶尔出现的「蒸汽弥漫」） ----------

export type FloodPhase = 'hiss' | 'rise' | 'hold' | 'fade';

export interface FloodCfg extends CycleCfg {
  hissSec: number;
  riseSec: number;
  holdSec: number;
  fadeSec: number;
}

/**
 * 「蒸汽弥漫」（2026-11-28 Jacky：「蒸汽就是偶尔会喷发……第三种那种只是就是偶尔会出现的情况」）：
 * 隔很久来一次：嘶嘶响 → 低雾涨起来 → 满着 → 散掉。level 0–1 = 现在雾有多浓（画面按几档浓度一格格换，不淡入）
 */
export class SteamFlood {
  readonly cycle: PhaseCycle<FloodPhase>;
  constructor(readonly cfg: FloodCfg, rng: Rng) {
    this.cycle = new PhaseCycle<FloodPhase>(
      [
        { name: 'hiss', sec: cfg.hissSec },
        { name: 'rise', sec: cfg.riseSec },
        { name: 'hold', sec: cfg.holdSec },
        { name: 'fade', sec: cfg.fadeSec },
      ],
      cfg,
      rng,
    );
  }

  get level(): number {
    const { phase, k } = this.cycle;
    if (phase === 'rise') return k;
    if (phase === 'hold') return 1;
    if (phase === 'fade') return 1 - k;
    return 0;
  }

  /** 马上开始（开关触发、调试用）：下一帧进入嘶嘶响；已经在进行就不理 */
  start(): void {
    this.cycle.startNow();
  }

  update(dt: number): (FloodPhase | 'idle')[] {
    return this.cycle.update(dt);
  }
}

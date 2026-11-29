/**
 * 锻造室的机关井口（2026-11-29 Jacky：「我以后会在这个游戏的场景中设计很多从地面上升起的机械和机关……
 * 和地面的材质不冲突，并且美观」）：机关平时收在地板下面，井口盖着就是地板的一格；
 * 要出来时：预警 → 盖板滑开 → 机关站在托板上升起来 → 立着；收回去倒着来。
 * 这里只管阶段和进度（纯规则，不碰画面）；画面在 src/game/forgeSockets.ts，数在 FORGE.socket。
 */
export type SocketPhase = 'closed' | 'warn' | 'opening' | 'rising' | 'up' | 'lowering' | 'closing';

export interface SocketSpec {
  /** 预警多久（秒）：盖着不动，只亮预警 */
  warnSec: number;
  /** 盖板滑开 / 机关升起 / 机关降下 / 盖板合上各多久（秒） */
  openSec: number;
  riseSec: number;
  lowerSec: number;
  closeSec: number;
}

const NEXT: Record<SocketPhase, SocketPhase | null> = {
  closed: null,
  warn: 'opening',
  opening: 'rising',
  rising: 'up',
  up: null,
  lowering: 'closing',
  closing: 'closed',
};

export class FloorSocket {
  phase: SocketPhase = 'closed';
  /** 这一阶段过了多久（秒） */
  t = 0;

  constructor(readonly x: number, readonly y: number, private readonly spec: SocketSpec) {}

  private dur(p: SocketPhase): number {
    const S = this.spec;
    return p === 'warn' ? S.warnSec : p === 'opening' ? S.openSec : p === 'rising' ? S.riseSec : p === 'lowering' ? S.lowerSec : p === 'closing' ? S.closeSec : 0;
  }

  /** 这一阶段走了多少（0–1）；盖着、立着时是 0 */
  get k(): number {
    const d = this.dur(this.phase);
    return d > 0 ? Math.min(1, this.t / d) : 0;
  }

  /** 盖板开了多少（0 = 盖严，1 = 全开） */
  get open(): number {
    const p = this.phase;
    if (p === 'closed' || p === 'warn') return 0;
    if (p === 'opening') return this.k;
    if (p === 'closing') return 1 - this.k;
    return 1;
  }

  /** 机关升了多少（0 = 还在井底，1 = 完全升起、托板和井口齐平） */
  get lift(): number {
    const p = this.phase;
    if (p === 'up') return 1;
    if (p === 'rising') return this.k;
    if (p === 'lowering') return 1 - this.k;
    return 0;
  }

  /** 叫它升起来：只有盖着的时候管用 */
  raise(): boolean {
    if (this.phase !== 'closed') return false;
    this.phase = 'warn';
    this.t = 0;
    return true;
  }

  /** 叫它收回去：只有立着的时候管用 */
  lower(): boolean {
    if (this.phase !== 'up') return false;
    this.phase = 'lowering';
    this.t = 0;
    return true;
  }

  /** 走 dt 秒；返回这一帧刚进入的阶段（给声音、震屏用），一帧可能跨过不止一个阶段 */
  update(dt: number): SocketPhase[] {
    const entered: SocketPhase[] = [];
    this.t += dt;
    for (;;) {
      const d = this.dur(this.phase);
      const next = NEXT[this.phase];
      if (!next || this.t < d) break;
      this.t -= d;
      this.phase = next;
      entered.push(next);
      if (!NEXT[next]) this.t = 0;
    }
    return entered;
  }
}

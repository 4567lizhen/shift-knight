/**
 * 第二关开局浇铁水（2026-11-29 Jacky 定，原话在共享笔记「第二关完整说明-Jacky口述」）：
 * 「开局就浇，而且玩家出生在铁水罐的下方，也就是说玩家开局静默一段时间，看着铁水浇下来」「等铁水灌满之后，中间池子一直是满的。
 * 然后铁水水渠在一开始被水灌满之后也一直是满的」；只浇一轮，桶浇完吊上去不再下来。
 *
 * 阶段：wait（静一会儿）→ lower（吊桶从画面上方降到圆池正上方）→ tilt（慢慢倾斜）→ pour（浇，圆池一点点满）
 * → untilt（回正）→ raise（吊上去出画）→ done。圆池满了（pour 结束）以后水渠开始往外流，flowT = 流了多久。
 * 纯规则，不 import Phaser；数在 FORGE.pour，画面在 src/game/forgeLevel.ts
 */

export type PourPhase = 'wait' | 'lower' | 'tilt' | 'pour' | 'untilt' | 'raise' | 'done';

export interface PourSpec {
  waitSec: number;
  lowerSec: number;
  tiltSec: number;
  pourSec: number;
  untiltSec: number;
  raiseSec: number;
}

const ORDER: readonly PourPhase[] = ['wait', 'lower', 'tilt', 'pour', 'untilt', 'raise', 'done'];
/** 圆池满了以后的阶段（水渠在流） */
const AFTER: ReadonlySet<PourPhase> = new Set(['untilt', 'raise', 'done']);

const ease = (k: number): number => k * k * (3 - 2 * k);

export class MoltenPour {
  phase: PourPhase = 'wait';
  /** 这一阶段走了多久（秒） */
  t = 0;
  /** 圆池满了以后过了多久（秒）：水渠的前沿按它往外走 */
  flowT = 0;

  constructor(private readonly spec: PourSpec) {}

  private len(p: PourPhase): number {
    const S = this.spec;
    return p === 'wait' ? S.waitSec : p === 'lower' ? S.lowerSec : p === 'tilt' ? S.tiltSec : p === 'pour' ? S.pourSec : p === 'untilt' ? S.untiltSec : p === 'raise' ? S.raiseSec : Infinity;
  }

  /** 这一阶段走了几成（0–1；done 一直是 1） */
  get k(): number {
    const l = this.len(this.phase);
    return l === Infinity ? 1 : l <= 0 ? 1 : Math.min(1, this.t / l);
  }

  /** 往前走 dt 秒；返回这一帧进入的阶段（一帧可能跨好几个） */
  update(dt: number): PourPhase[] {
    const entered: PourPhase[] = [];
    let left = dt;
    while (left > 0) {
      const room = this.len(this.phase) - this.t;
      const step = Math.min(left, room);
      this.t += step;
      if (AFTER.has(this.phase)) this.flowT += step;
      left -= step;
      if (this.phase === 'done' || this.t < this.len(this.phase)) break;
      this.t = 0;
      this.phase = ORDER[ORDER.indexOf(this.phase) + 1];
      entered.push(this.phase);
    }
    return entered;
  }

  /** 桶降下来多少：0 = 在画面上方看不到，1 = 停在圆池正上方 */
  get drop(): number {
    const p = this.phase;
    if (p === 'lower') return ease(this.k);
    if (p === 'tilt' || p === 'pour' || p === 'untilt') return 1;
    if (p === 'raise') return 1 - ease(this.k);
    return 0;
  }

  /** 桶倾斜多少：0 = 正着，1 = 倒到底 */
  get tilt(): number {
    const p = this.phase;
    if (p === 'tilt') return ease(this.k);
    if (p === 'pour') return 1;
    if (p === 'untilt') return 1 - ease(this.k);
    return 0;
  }

  /** 正在往下浇（那股铁水流在不在） */
  get pouring(): boolean {
    return this.phase === 'pour' || (this.phase === 'tilt' && this.k > 0.6);
  }

  /** 圆池满了几成 */
  get poolFill(): number {
    if (this.phase === 'pour') return this.k;
    return AFTER.has(this.phase) ? 1 : 0;
  }

  /** 骑士还得站着看（浇完才能动） */
  get holdKnight(): boolean {
    return !AFTER.has(this.phase);
  }

  /** 一下浇完、水渠也流满（调试跳时间、BOSS 试打：不看开局） */
  skip(): void {
    this.phase = 'done';
    this.t = 0;
    this.flowT = 1e6;
  }
}

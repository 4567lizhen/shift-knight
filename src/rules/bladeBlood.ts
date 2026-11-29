import { splatCells } from './blood';
import { bayer } from './groundMarks';

/**
 * 档位表那把剑上的血（2026-11-29 Jacky：「随着这个角色连杀数不断变多……左下角那个档位图的那个剑上，能不能就是越来越积累越来越多的血渍，
 * 就是绿的或者红的血都可以。在不影响我们目前素材的情况下去做」）。
 * 纯规则，按美术像素算：剑身那张图不动，血是一层盖在上面的格子。查到的做法（docs/调研/档位表剑上的血.md）：
 * 兵器上的血都是一张「只在兵器身上」的遮罩，按击杀数一级级往上加，早先溅上去的留着不动。这里照这个来——
 * 每杀一只溅上去一块（用地上血迹同一套形状，rules/blood.ts 的 splatCells），沾血的面积跟着连杀数涨到一个上限；
 * 血是谁的就是什么颜色；刚溅上去是湿的（亮一点），过一会儿变暗；连杀一断，血分几步一格格掉干净。
 * 画在 src/game/shiftGauge.ts，数在 UI.gauge.blood。
 */
export interface BladeBloodSpec {
  /** 沾血的面积占剑身多少：maxFrac × (1 − e^(−连杀数 / halfAt))。连杀越多越满，但不会盖满 */
  maxFrac: number;
  halfAt: number;
  /** 每杀一只溅上去的一块多大（格，范围） */
  size: readonly [number, number];
  /** 顺着剑身甩出去的快慢（范围）→ 拖痕多长；streakPer：每多少速度多拖一格 */
  streak: readonly [number, number];
  streakPer: number;
  /** 一帧最多溅几块（一刀砍死一片时分几帧补上） */
  perFrame: number;
  /** 湿多久（秒）、多久以后变暗 */
  wetSec: number;
  darkSec: number;
  /** 连杀断了：几秒掉干净、分几步 */
  clearSec: number;
  clearSteps: number;
}

/** 连杀到 combo 时，剑身上该有多大一部分沾了血（0–1） */
export function bloodTarget(combo: number, S: BladeBloodSpec): number {
  return combo <= 0 ? 0 : S.maxFrac * (1 - Math.exp(-combo / S.halfAt));
}

export class BladeBlood {
  /** 每格是哪种血：0 = 干净；n = 第 n − 1 种 */
  readonly kind: Uint8Array;
  /** 每格溅上去多久了（秒） */
  readonly age: Float32Array;
  /** 湿的时候亮一点的那几格 */
  readonly hi: Uint8Array;
  /** 剑身一共多少格、能溅的格子（下标） */
  readonly total: number;
  private readonly spots: number[] = [];
  private covered = 0;
  private lastCombo = 0;
  /** 还欠几块没溅 */
  private debt = 0;
  /** 连杀断了以后过了多久（< 0 = 没在掉） */
  private clearT = -1;
  private clearStep = 0;

  /** mask：w × h，1 = 剑身上能沾血的格子（不算黑描边） */
  constructor(readonly mask: Uint8Array, readonly w: number, readonly h: number, private readonly S: BladeBloodSpec) {
    this.kind = new Uint8Array(w * h);
    this.age = new Float32Array(w * h);
    this.hi = new Uint8Array(w * h);
    for (let i = 0; i < mask.length; i++) if (mask[i]) this.spots.push(i);
    this.total = this.spots.length;
  }

  /** 沾了血的面积占剑身多少 */
  get frac(): number {
    return this.total > 0 ? this.covered / this.total : 0;
  }

  /** 正在往下掉（连杀刚断） */
  get clearing(): boolean {
    return this.clearT >= 0;
  }

  /**
   * 每帧：combo = 现在的连杀数，kind = 最近杀的那只流第几种血，rand = 0–1 随机数。返回这一帧新溅了几块
   */
  update(dt: number, combo: number, kind: number, rand: () => number): number {
    const S = this.S;
    if (combo > this.lastCombo) {
      // 又杀了：不掉了，欠的块数记上
      this.debt += combo - this.lastCombo;
      this.clearT = -1;
    } else if (combo < this.lastCombo && combo === 0) {
      // 连杀断了：开始往下掉
      this.debt = 0;
      if (this.covered > 0) {
        this.clearT = 0;
        this.clearStep = 0;
      }
    }
    this.lastCombo = combo;
    if (this.covered > 0) for (const i of this.spots) if (this.kind[i]) this.age[i] += dt;
    if (this.clearT >= 0) {
      this.clearT += dt;
      const step = Math.min(S.clearSteps, Math.floor((this.clearT / S.clearSec) * S.clearSteps) + 1);
      if (step !== this.clearStep) {
        this.clearStep = step;
        const cut = step / S.clearSteps;
        for (const i of this.spots) {
          if (this.kind[i] && bayer(i % this.w, Math.floor(i / this.w)) <= cut) {
            this.kind[i] = 0;
            this.covered--;
          }
        }
      }
      if (step >= S.clearSteps) this.clearT = -1;
      return 0;
    }
    if (this.total === 0) return 0;
    const want = bloodTarget(combo, S) * this.total;
    let made = 0;
    // 面积还没跟上连杀数：接着往干净的地方溅，一帧最多 perFrame 块（一块几格，剑身大的时候一只要溅好几块才跟得上）
    while (this.covered < want && made < S.perFrame) {
      this.splat(kind, rand, true);
      this.debt = Math.max(0, this.debt - 1);
      made++;
    }
    // 面积够了、但刚又杀了：不再加面积，只把旧的血重新弄湿、换成这一只的颜色（还是看得出刚杀过）
    while (this.debt > 0 && made < S.perFrame) {
      this.debt--;
      this.splat(kind, rand, false);
      made++;
    }
    // 一刀砍死几十只：欠的不用一块块全补
    this.debt = Math.min(this.debt, S.perFrame * 4);
    return made;
  }

  /** 溅一块：落在剑身上随机一格，顺着剑身（左右）拖开。grow = 能不能沾到还干净的格子上 */
  private splat(kind: number, rand: () => number, grow: boolean): void {
    const S = this.S;
    const at = this.spots[Math.min(this.spots.length - 1, Math.floor(rand() * this.spots.length))];
    const x0 = at % this.w;
    const y0 = Math.floor(at / this.w);
    const size = S.size[0] + Math.floor(rand() * (S.size[1] - S.size[0] + 1));
    const sp = S.streak[0] + (S.streak[1] - S.streak[0]) * rand();
    const dir = rand() < 0.5 ? -1 : 1;
    for (const c of splatCells(rand, size, sp * dir, (rand() * 2 - 1) * sp * 0.25, S.streakPer)) {
      const x = x0 + c.dx;
      const y = y0 + c.dy;
      if (x < 0 || y < 0 || x >= this.w || y >= this.h) continue;
      const i = y * this.w + x;
      if (!this.mask[i]) continue;
      if (!this.kind[i]) {
        if (!grow) continue;
        this.covered++;
      }
      this.kind[i] = kind + 1;
      this.age[i] = 0;
      this.hi[i] = c.hi ? 1 : 0;
    }
  }

  /**
   * 现在该画的格子：kind = 第几种血，tone = 0 湿的亮格 / 1 本色 / 2 暗了。
   * show = 只画这些格子（剑变成枪以后形状变了：只画现在这一帧有图的地方）
   */
  each(fn: (x: number, y: number, kind: number, tone: 0 | 1 | 2) => void, show?: Uint8Array): void {
    if (this.covered <= 0) return;
    const S = this.S;
    for (const i of this.spots) {
      const k = this.kind[i];
      if (!k || (show && !show[i])) continue;
      const a = this.age[i];
      const tone = a < S.wetSec && this.hi[i] ? 0 : a < S.darkSec ? 1 : 2;
      fn(i % this.w, Math.floor(i / this.w), k - 1, tone);
    }
  }
}

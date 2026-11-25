import { wrapAngle } from './geometry';

/**
 * 转弯分级（2026-11-25 Jacky：「角色在转身、小范围转身、大范围转身的时候，应该带有不同的这个动作……急转弯和缓慢转弯，所进行的动作衔接应该是不一样的」）。
 * 只管「现在算哪一种转弯、往哪边、画面上身体该超前多少」，不改骑士实际怎么走（手感不变），不依赖 Phaser。
 *
 * 按「还差多少度才转到目标方向」分四级：
 * - none：基本直行；
 * - gentle：缓转，身体往弯里倾；
 * - sharp：急转，甩尾漂移；
 * - uturn：接近掉头，急刹回旋。
 * 规则：只升级不降级——一次 90° 的急转，转到只剩 20° 时仍然算急转，直到转完（剩余角度 < done）并且这一级至少保持了 minHold 秒才结束，
 * 这样姿势不会在门槛附近来回闪。转弯中途玩家反向打方向，算一次新的转弯。
 * lead：画面上身体朝向比实际行进方向超前多少（弧度，带符号）——急转时身体先转过去、脚下还在往原方向滑，看着像甩尾。
 * 超前量永远不超过剩余转角，转完自然归零。
 */
export type TurnKind = 'none' | 'gentle' | 'sharp' | 'uturn';

export interface TurnConfig {
  /** 进入各级的门槛（弧度） */
  gentleFrom: number;
  sharpFrom: number;
  uturnFrom: number;
  /** 剩余转角小于这个算转完 */
  done: number;
  /** 每一级至少保持多久（秒） */
  minHold: Record<Exclude<TurnKind, 'none'>, number>;
  /** 每一级画面超前多少（弧度） */
  lead: Record<Exclude<TurnKind, 'none'>, number>;
  /** 超前量跟过去的快慢（每秒，指数趋近） */
  leadRate: number;
}

export interface TurnSnapshot {
  kind: TurnKind;
  /** +1 = 顺时针（屏幕上往骑士自己的右手边），−1 = 逆时针，0 = 没在转 */
  side: -1 | 0 | 1;
  /** 画面朝向超前量（弧度，带符号） */
  lead: number;
  /** 这一帧刚进入或升级到这一级 */
  entered: boolean;
  /** 在这一级待了多久（秒） */
  t: number;
  /** 进入这一级时的行进方向（给刹车火花、扬尘定方向用） */
  fromHeading: number;
}

const RANK: Record<TurnKind, number> = { none: 0, gentle: 1, sharp: 2, uturn: 3 };

export class TurnTracker {
  private kind: TurnKind = 'none';
  private side: -1 | 0 | 1 = 0;
  private t = 0;
  private lead = 0;
  private fromHeading = 0;

  constructor(private readonly cfg: TurnConfig) {}

  /** heading：这一帧转向之前的行进方向；target：玩家想去的方向，null = 没有输入 */
  update(dt: number, heading: number, target: number | null): TurnSnapshot {
    const c = this.cfg;
    const delta = target === null ? 0 : wrapAngle(target - heading);
    const mag = Math.abs(delta);
    const want: TurnKind = mag >= c.uturnFrom ? 'uturn' : mag >= c.sharpFrom ? 'sharp' : mag >= c.gentleFrom ? 'gentle' : 'none';
    const dir: -1 | 0 | 1 = delta > 0 ? 1 : delta < 0 ? -1 : 0;
    let entered = false;
    this.t += dt;

    const reversed = this.kind !== 'none' && dir !== 0 && dir !== this.side && want !== 'none';
    if (RANK[want] > RANK[this.kind] || reversed) {
      // 升级，或者中途反向：算一次新的转弯
      this.kind = want;
      this.side = dir;
      this.t = 0;
      this.fromHeading = heading;
      entered = true;
    } else if (this.kind !== 'none') {
      const held = this.t >= c.minHold[this.kind];
      const finished = this.kind === 'gentle' ? want === 'none' : mag < c.done;
      if (held && finished) {
        this.kind = 'none';
        this.side = 0;
        this.t = 0;
      }
    }

    // 画面超前：朝这一级的超前量趋近，但不超过剩余转角
    const goal = this.kind === 'none' ? 0 : this.side * Math.min(c.lead[this.kind], mag);
    this.lead += (goal - this.lead) * (1 - Math.exp(-dt * c.leadRate));
    if (Math.abs(this.lead) > mag) this.lead = Math.sign(this.lead) * mag;
    if (Math.abs(this.lead) < 1e-4) this.lead = 0;

    return { kind: this.kind, side: this.side, lead: this.lead, entered, t: this.t, fromHeading: this.fromHeading };
  }

  reset(): void {
    this.kind = 'none';
    this.side = 0;
    this.t = 0;
    this.lead = 0;
  }
}

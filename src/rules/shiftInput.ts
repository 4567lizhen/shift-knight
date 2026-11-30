/**
 * 把一个键的按下 / 松开翻译成换挡指令：
 * - 按住到阈值时立刻触发「升档」（不等松手，手感更跟手），一次按住只升一档；
 * - 在阈值之前松手 =「降档」。
 * 时间单位：秒。
 */
export type ShiftCommand = 'up' | 'down';

export class ShiftInput {
  private downAt: number | null = null;
  private fired = false;
  /** 这次按住已经用掉了（连锁斩击在升档之前先放了）：松手不算降档 */
  private spent = false;

  constructor(private readonly threshold: () => number) {}

  get holding(): boolean {
    return this.downAt !== null;
  }

  /** 按下了、还没到升档的时长、也没用掉：松手就是一次降档 */
  get pendingTap(): boolean {
    return this.downAt !== null && !this.fired && !this.spent;
  }

  /** 已经按住多久（秒）；没按住 = 0 */
  heldSec(now: number): number {
    return this.downAt === null ? 0 : now - this.downAt;
  }

  /**
   * 这次按住先用掉（2026-11-30 连锁斩击改成「按住 Shift 一小会儿就放」）：松手不再算降档；
   * 继续按到阈值照样升档（一次按住还是最多升一档）
   */
  spend(): void {
    if (this.downAt !== null) this.spent = true;
  }

  /** 当前按住进度 0..1（给 UI 画蓄力环用） */
  progress(now: number): number {
    if (this.downAt === null || this.fired) return 0;
    return Math.min(1, (now - this.downAt) / this.threshold());
  }

  press(now: number): void {
    if (this.downAt !== null) return; // 系统按键连发，忽略
    this.downAt = now;
    this.fired = false;
    this.spent = false;
  }

  release(now: number): ShiftCommand | null {
    if (this.downAt === null) return null;
    const short = !this.fired && !this.spent && now - this.downAt < this.threshold();
    this.downAt = null;
    this.fired = false;
    this.spent = false;
    return short ? 'down' : null;
  }

  update(now: number): ShiftCommand | null {
    if (this.downAt !== null && !this.fired && now - this.downAt >= this.threshold()) {
      this.fired = true;
      return 'up';
    }
    return null;
  }

  /** 暂停、升级弹窗时清掉按住状态 */
  cancel(): void {
    this.downAt = null;
    this.fired = false;
    this.spent = false;
  }
}

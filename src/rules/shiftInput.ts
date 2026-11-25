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

  constructor(private readonly threshold: () => number) {}

  get holding(): boolean {
    return this.downAt !== null;
  }

  /** 按下了、还没到升档的时长：松手就是一次降档 */
  get pendingTap(): boolean {
    return this.downAt !== null && !this.fired;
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
  }

  release(now: number): ShiftCommand | null {
    if (this.downAt === null) return null;
    const short = !this.fired && now - this.downAt < this.threshold();
    this.downAt = null;
    this.fired = false;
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
  }
}

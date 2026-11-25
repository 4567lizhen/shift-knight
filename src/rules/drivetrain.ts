import { GEARS, HEAT } from '../data/balance';
import type { PlayerStats } from './stats';

/** 降档保护时热量停在离上限多远 */
const GRACE_MARGIN = 0.01;

export type DrivetrainEvent =
  | { type: 'overheat'; gear: number }
  | { type: 'unlocked' }
  | { type: 'warn'; on: boolean };

/**
 * 档位与热量。热量只由档位决定：
 * - 每档每秒固定升温（1 档是负数 = 散热），升级可以改倍率；
 * - 到上限就过热：发出 overheat 事件，强制回 1 档并锁档，降到 0 才解锁；
 * - 降档保护：手动降档后 HEAT.downshiftGraceSec 秒内不会过热（热量停在快满的地方），每降一档重新算，升档立刻取消。
 *   这样从最高档一路点 Shift 降回 1 档的路上不会炸（2026-11-25 Jacky）。升档取消是为了堵住「降一档、升一档」来回刷保护的打法。
 *   降档是松手才算的（按住久了是升档），所以「已经按下、还没到升档时长」的那一小段（bracing）也算在保护里：
 *   玩家按下去的时候没炸，就不会在手指抬起来之前炸。按住到了升档时长就不再算（最高档一直按着也刷不了保护）。
 */
export class Drivetrain {
  gear = 1;
  heat = 0;
  locked = false;
  private warned = false;
  /** 降档保护还剩几秒 */
  private graceT = 0;

  constructor(private readonly stats: () => PlayerStats) {}

  get heatFrac(): number {
    return this.heat / HEAT.max;
  }

  /** 正在降档保护里（刚手动降过档） */
  get protected(): boolean {
    return this.graceT > 0;
  }

  /** bracing：Shift 已经按下、还没到升档时长（松手就会降档），这一帧也不会过热 */
  canShiftUp(): boolean {
    return !this.locked && this.gear < this.stats().maxGear;
  }

  shiftUp(): boolean {
    if (!this.canShiftUp()) return false;
    this.gear += 1;
    this.graceT = 0;
    return true;
  }

  shiftDown(): boolean {
    if (this.locked || this.gear <= 1) return false;
    this.gear -= 1;
    this.graceT = HEAT.downshiftGraceSec;
    return true;
  }

  update(dt: number, bracing = false): DrivetrainEvent[] {
    const s = this.stats();
    const events: DrivetrainEvent[] = [];
    this.graceT = Math.max(0, this.graceT - dt);

    if (this.locked) {
      this.heat -= HEAT.lockedCoolPerSec * s.lockCoolMul * dt;
      if (this.heat <= 0) {
        this.heat = 0;
        this.locked = false;
        events.push({ type: 'unlocked' });
      }
    } else {
      const base = GEARS[this.gear - 1].heatPerSec;
      const rate = base >= 0 ? base * s.heatMul : base * (this.gear === 1 ? s.gear1CoolMul : 1);
      this.heat = Math.max(0, this.heat + rate * dt);
      // 降档保护：停在快满的地方，不爆
      if (this.heat >= HEAT.max && (this.graceT > 0 || (bracing && this.gear > 1))) this.heat = HEAT.max - GRACE_MARGIN;
      if (this.heat >= HEAT.max) {
        const gear = this.gear;
        this.heat = HEAT.max;
        this.gear = 1;
        this.locked = true;
        events.push({ type: 'overheat', gear });
      }
    }

    const warn = !this.locked && this.heat >= HEAT.warnAt;
    if (warn !== this.warned) {
      this.warned = warn;
      events.push({ type: 'warn', on: warn });
    }
    return events;
  }
}

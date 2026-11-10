import { GEARS, HEAT } from '../data/balance';
import type { PlayerStats } from './stats';

export type DrivetrainEvent =
  | { type: 'overheat'; gear: number }
  | { type: 'unlocked' }
  | { type: 'warn'; on: boolean };

/**
 * 档位与热量。热量只由档位决定：
 * - 每档每秒固定升温（1 档是负数 = 散热），升级可以改倍率；
 * - 到上限就过热：发出 overheat 事件，强制回 1 档并锁档，降到 0 才解锁。
 */
export class Drivetrain {
  gear = 1;
  heat = 0;
  locked = false;
  private warned = false;

  constructor(private readonly stats: () => PlayerStats) {}

  get heatFrac(): number {
    return this.heat / HEAT.max;
  }

  canShiftUp(): boolean {
    return !this.locked && this.gear < this.stats().maxGear;
  }

  shiftUp(): boolean {
    if (!this.canShiftUp()) return false;
    this.gear += 1;
    return true;
  }

  shiftDown(): boolean {
    if (this.locked || this.gear <= 1) return false;
    this.gear -= 1;
    return true;
  }

  update(dt: number): DrivetrainEvent[] {
    const s = this.stats();
    const events: DrivetrainEvent[] = [];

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

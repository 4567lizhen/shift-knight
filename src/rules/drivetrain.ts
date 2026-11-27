import { HEAT, MODS, gearSpec } from '../data/balance';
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
 * - 导弹冲刺：热量到了过热提醒时升档 = launch()，冲刺期间热量停在快满、不会自己炸，冲完由 detonate() 引爆（等于一次过热）。
 */
export class Drivetrain {
  gear = 1;
  heat = 0;
  locked = false;
  private warned = false;
  /** 降档保护还剩几秒 */
  private graceT = 0;
  /** 导弹冲刺中（launch 到 detonate 之间） */
  missile = false;
  /** 零档射击冷却还剩几秒（打完一整轮后 MODS.zero.cooldownSec；冷却中 1 档降不到 0 档） */
  zeroCd = 0;
  /** 零档正在扫射：0 档不散热，热量只靠每发往上加（2026-11-27 Jacky：「射击时积累的热量值增加」） */
  zeroFiring = false;
  /** 进 0 档的急冷：每秒降多少（0 = 没在急冷） */
  private quenchRate = 0;

  constructor(private readonly stats: () => PlayerStats) {}

  get heatFrac(): number {
    return this.heat / HEAT.max;
  }

  /** 正在降档保护里（刚手动降过档） */
  get protected(): boolean {
    return this.graceT > 0;
  }

  /** 能不能发射导弹冲刺：没锁档、没在冲、热量到了过热提醒 */
  canLaunch(): boolean {
    return !this.locked && !this.missile && this.heat >= HEAT.warnAt;
  }

  /** 发射：能升就顺手升一档（伤害按档位算），然后进入冲刺；冲刺期间不会自己过热 */
  launch(): boolean {
    if (!this.canLaunch()) return false;
    if (this.canShiftUp()) this.gear += 1;
    this.missile = true;
    this.graceT = 0;
    return true;
  }

  /** 冲完引爆：等于一次过热（报出引爆时的档位，强制 1 档并锁档；冲击波回收改造：锁在 3 档） */
  detonate(): DrivetrainEvent {
    const gear = this.gear;
    const s = this.stats();
    this.missile = false;
    this.heat = HEAT.max;
    this.gear = s.rocketLv >= 3 ? Math.min(s.maxGear, MODS.rocket.recall.lockGear) : 1;
    this.locked = true;
    this.warned = false;
    return { type: 'overheat', gear };
  }

  canShiftUp(): boolean {
    return !this.locked && this.gear < this.stats().maxGear;
  }

  shiftUp(): boolean {
    if (!this.canShiftUp() || this.missile) return false;
    this.gear += 1;
    this.graceT = 0;
    this.quenchRate = 0;
    this.zeroFiring = false;
    return true;
  }

  /** 想从 1 档降到 0 档，但零档射击还在冷却（场景用来抖档位表、放提示音） */
  zeroDenied(): boolean {
    return !this.locked && !this.missile && this.gear === 1 && this.minGear === 0 && this.zeroCd > 0;
  }

  /** 打完一整轮零档射击：开始冷却 */
  startZeroCooldown(): void {
    this.zeroCd = MODS.zero.cooldownSec;
    this.zeroFiring = false;
  }

  /**
   * 零档的计时（按真实时间走：3 级子弹时间只慢别人）：冷却倒数、进 0 档的急冷。
   * 返回 true = 冷却这一下刚好结束（场景放「上膛」提示）
   */
  tickZero(rdt: number): boolean {
    if (this.quenchRate > 0) {
      this.heat = Math.max(0, this.heat - this.quenchRate * rdt);
      if (this.heat <= 0 || this.gear !== 0) this.quenchRate = 0;
    }
    if (this.zeroCd <= 0) return false;
    this.zeroCd = Math.max(0, this.zeroCd - rdt);
    return this.zeroCd === 0;
  }

  /** 最低几档：零档射击改造才有 0 档 */
  get minGear(): number {
    return this.stats().zeroLv >= 1 ? 0 : 1;
  }

  shiftDown(): boolean {
    if (this.locked || this.missile || this.gear <= this.minGear) return false;
    if (this.gear === 1 && this.zeroCd > 0) return false;
    this.gear -= 1;
    this.graceT = HEAT.downshiftGraceSec * this.stats().graceMul;
    // 进 0 档：急冷，quenchSec 秒内把热量降到 0（2026-11-27 Jacky）
    if (this.gear === 0) this.quenchRate = MODS.zero.quenchSec > 0 ? this.heat / MODS.zero.quenchSec : 0;
    if (this.gear === 0 && MODS.zero.quenchSec <= 0) this.heat = 0;
    return true;
  }

  /** bracing：Shift 已经按下、还没到升档时长（松手就会降档），这一帧也不会过热 */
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
      const base = gearSpec(this.gear).heatPerSec;
      // 零档扫射期间不散热（热量靠每发往上加）
      const rate = this.gear === 0 && this.zeroFiring ? 0 : base >= 0 ? base * s.heatMul : base * (this.gear <= 1 ? s.gear1CoolMul : 1);
      this.heat = Math.max(0, this.heat + rate * dt);
      // 降档保护：停在快满的地方，不爆
      if (this.heat >= HEAT.max && (this.missile || this.graceT > 0 || (bracing && this.gear > 1))) this.heat = HEAT.max - GRACE_MARGIN;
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

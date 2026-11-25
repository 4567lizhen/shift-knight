import { LEVELING } from '../data/balance';

/** 能量条与等级。add 返回这次升了几级（一次吃大能量可能连升）。 */
export class Progression {
  level = 1;
  energy = 0;

  needed(level = this.level): number {
    const k = level - 1;
    return Math.round(LEVELING.first + LEVELING.step * k + LEVELING.curve * k * k);
  }

  get frac(): number {
    return this.energy / this.needed();
  }

  add(amount: number): number {
    this.energy += amount;
    let gained = 0;
    while (this.energy >= this.needed()) {
      this.energy -= this.needed();
      this.level += 1;
      gained += 1;
    }
    return gained;
  }
}

/**
 * 连击：每杀一只 +1。windowSec = null 时不会自己断，只有挨打（reset）才清零
 * （2026-11-25 Jacky：「玩家受到伤害之后连击数清零」）；给了秒数就是老规矩：这么久没杀到就断。返回到达的报数里程碑。
 */
export class Combo {
  count = 0;
  private timer = 0;
  static readonly MILESTONES = [10, 25, 50, 100, 200];

  constructor(private readonly windowSec: number | null) {}

  kill(): number | null {
    this.count += 1;
    this.timer = this.windowSec ?? 0;
    return Combo.MILESTONES.includes(this.count) ? this.count : null;
  }

  /** 挨打：清零，返回断掉前是多少 */
  reset(): number {
    const was = this.count;
    this.count = 0;
    this.timer = 0;
    return was;
  }

  update(dt: number): void {
    if (this.count === 0 || this.windowSec === null) return;
    this.timer -= dt;
    if (this.timer <= 0) this.count = 0;
  }

  get remainingFrac(): number {
    if (this.count === 0) return 0;
    return this.windowSec === null ? 1 : Math.max(0, this.timer / this.windowSec);
  }
}

/** 连击到了第几档：thresholds 从小到大，够到第几道就是第几档（0 = 一道都没够到） */
export function comboTier(count: number, thresholds: readonly number[]): number {
  let t = 0;
  for (const th of thresholds) if (count >= th) t++;
  return t;
}

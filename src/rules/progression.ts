import { LEVELING } from '../data/balance';

/** 能量条与等级。add 返回这次升了几级（一次吃大能量可能连升）。 */
export class Progression {
  level = 1;
  energy = 0;

  needed(level = this.level): number {
    return LEVELING.first + LEVELING.step * (level - 1);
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

/** 连击：窗口内持续击杀就累加，断了归零。返回到达的报数里程碑。 */
export class Combo {
  count = 0;
  private timer = 0;
  static readonly MILESTONES = [10, 25, 50, 100, 200];

  constructor(private readonly windowSec: number) {}

  kill(): number | null {
    this.count += 1;
    this.timer = this.windowSec;
    return Combo.MILESTONES.includes(this.count) ? this.count : null;
  }

  update(dt: number): void {
    if (this.count === 0) return;
    this.timer -= dt;
    if (this.timer <= 0) this.count = 0;
  }

  get remainingFrac(): number {
    return this.count === 0 ? 0 : Math.max(0, this.timer / this.windowSec);
  }
}

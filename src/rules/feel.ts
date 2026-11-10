/**
 * 打击感的底层数学，不依赖 Phaser，可测。
 *
 * Trauma（创伤值）震屏：每次事件往 trauma 里加一点（0..1），震动强度 = trauma²，
 * 位移和旋转用平滑噪声而不是纯随机（不发抖、像真的镜头在晃），trauma 每秒线性衰减。
 * 出处：Squirrel Eiserloh, GDC 2016 "Math for Game Programmers: Juicing Your Cameras With Math"。
 */

/** 一维平滑值噪声，返回 -1..1。seed 不同的通道互不相关。 */
export function smoothNoise(t: number, seed: number): number {
  const i = Math.floor(t);
  const f = t - i;
  const u = f * f * (3 - 2 * f);
  const a = hash(i, seed);
  const b = hash(i + 1, seed);
  return a + (b - a) * u;
}

function hash(i: number, seed: number): number {
  let h = Math.imul(i ^ Math.imul(seed, 0x9e3779b1), 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return ((h >>> 0) / 4294967295) * 2 - 1;
}

export interface ShakeConfig {
  /** 最大位移 px */
  maxOffset: number;
  /** 最大旋转（弧度） */
  maxAngle: number;
  /** 噪声频率（每秒） */
  frequency: number;
  /** trauma 每秒衰减 */
  decayPerSec: number;
}

export class TraumaShake {
  trauma = 0;
  private t = 0;
  /** 方向性的一次性推镜（攻击方向上的小冲击），会快速回弹 */
  private kickX = 0;
  private kickY = 0;

  constructor(private readonly cfg: ShakeConfig) {}

  add(amount: number): void {
    this.trauma = Math.min(1, this.trauma + amount);
  }

  /** 朝某方向推一下镜头（px） */
  kick(dir: number, px: number): void {
    this.kickX += Math.cos(dir) * px;
    this.kickY += Math.sin(dir) * px;
  }

  update(dt: number): { x: number; y: number; angle: number } {
    this.t += dt;
    this.trauma = Math.max(0, this.trauma - this.cfg.decayPerSec * dt);
    const s = this.trauma * this.trauma;
    const ft = this.t * this.cfg.frequency;
    const k = Math.exp(-dt * 18);
    this.kickX *= k;
    this.kickY *= k;
    return {
      x: this.cfg.maxOffset * s * smoothNoise(ft, 1) + this.kickX,
      y: this.cfg.maxOffset * s * smoothNoise(ft, 2) + this.kickY,
      angle: this.cfg.maxAngle * s * smoothNoise(ft, 3),
    };
  }
}

/**
 * 顿帧（hitstop）：命中瞬间整个世界停几帧。
 * 多次请求取最大值而不是叠加，避免一刀打中几十只怪时卡死。
 */
export class Hitstop {
  private remaining = 0;

  request(seconds: number): void {
    this.remaining = Math.max(this.remaining, seconds);
  }

  get active(): boolean {
    return this.remaining > 1e-6;
  }

  /** 传入真实 dt，返回世界应当前进的 dt（顿帧期间几乎为 0） */
  scale(dt: number, slowFactor = 0): number {
    if (!this.active) return dt;
    const used = Math.min(dt, this.remaining);
    this.remaining -= used;
    return (dt - used) + used * slowFactor;
  }
}

/** 慢动作（例如击杀 BOSS、一刀多杀）：在 duration 内把时间缩放到 factor，结束时平滑恢复 */
export class SlowMo {
  private t = 0;
  private dur = 0;
  private factor = 1;

  trigger(factor: number, duration: number): void {
    if (factor < this.current() || this.t <= 0) {
      this.factor = factor;
      this.dur = duration;
      this.t = duration;
    }
  }

  current(): number {
    if (this.t <= 0) return 1;
    const p = this.t / this.dur; // 1 → 0
    // 最后 30% 时间平滑回到 1
    const ease = p > 0.3 ? 1 : p / 0.3;
    return 1 + (this.factor - 1) * ease;
  }

  /** 用真实 dt 推进，返回缩放后的 dt */
  scale(dt: number): number {
    const s = this.current();
    this.t = Math.max(0, this.t - dt);
    return dt * s;
  }
}

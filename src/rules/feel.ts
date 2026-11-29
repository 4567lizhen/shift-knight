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

/**
 * 推镜（2026-11-24「打击感」，调研 04 号笔记 B 项）：完美像素下镜头只能按整格（美术像素）动，
 * 连续公式算出来的零点几像素一取整就是 0（实测日常命中、击杀、升档的震屏全是 0）。
 * 所以小事件直接写成「推几格 × 几帧」：沿一个方向推 cells 格，停 frames 帧，最后一帧退一半。
 * 同时来的几次只取最大的那次（打中 20 只和打中 1 只是同一次推镜，只是格数按档封顶），不叠加。
 */
export interface Punch {
  cells: number;
  frames: number;
}

export class PunchCam {
  private x = 0;
  private y = 0;
  private cells = 0;
  private f = 0;
  private total = 0;

  /** shape：推镜的形状（从头到尾采样，1 = 推满、负数 = 往回弹过头）。不给 = 推满几帧、最后一帧退一半（老做法） */
  constructor(private readonly shape: readonly number[] | null = null) {}

  /** 朝 dir（弧度）推 cells 格、持续 frames 帧；比正在推的小就忽略 */
  punch(dir: number, p: Punch): void {
    if (p.cells <= 0 || p.frames <= 0) return;
    if (this.f < this.total && p.cells < this.cells) return;
    this.cells = p.cells;
    this.x = Math.cos(dir) * p.cells;
    this.y = Math.sin(dir) * p.cells;
    this.f = 0;
    this.total = p.frames;
  }

  /** 每帧调用一次，返回这一帧的整格偏移（格数，不是像素） */
  step(): { x: number; y: number } {
    if (this.f >= this.total) return { x: 0, y: 0 };
    const f = this.f++;
    let k: number;
    if (this.shape && this.shape.length > 1) {
      // 按形状采样（线性插值），斜向推时两个方向各自取整
      const u = this.total > 1 ? (f / (this.total - 1)) * (this.shape.length - 1) : 0;
      const a = Math.floor(u);
      const b = Math.min(this.shape.length - 1, a + 1);
      k = this.shape[a] + (this.shape[b] - this.shape[a]) * (u - a);
      const q = (v: number) => {
        const r = Math.round(Math.abs(v * k));
        return r === 0 ? 0 : Math.sign(v * k) * r;
      };
      return { x: q(this.x), y: q(this.y) };
    }
    const last = f === this.total - 1 && this.total > 1;
    k = last ? 0.5 : 1;
    // 往零取整：最后一帧退一半（1 格就直接回 0），斜向推时两个方向各自取整
    const q = (v: number) => Math.trunc(v * k + Math.sign(v) * 0.5 * (last ? 0 : 1));
    return { x: q(this.x), y: q(this.y) };
  }
}

export class TraumaShake {
  trauma = 0;
  private t = 0;
  /** 方向性的一次性推镜（攻击方向上的小冲击），会快速回弹 */
  private kickX = 0;
  private kickY = 0;

  constructor(private readonly cfg: ShakeConfig) {}

  add(amount: number): void {
    // 普通事件加到 1 为止；已经被 hold 托到 1 以上的不往回压
    this.trauma = Math.max(this.trauma, Math.min(1, this.trauma + amount));
  }

  /** 托底：这一刻至少震这么强。可以超过平时的上限 1（BOSS 破土这种大场面，位移 = maxOffset × trauma²） */
  hold(level: number): void {
    if (level > this.trauma) this.trauma = level;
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

/**
 * 慢动作（例如击杀 BOSS、一刀多杀）：一下子慢到 factor，duration 内回到正常。
 * 后面 returnFrac 那一段（占总时长）平滑加速回来（smoothstep），前面一直是最慢 —— 慢镜头「慢下来、再一点点追上」
 */
export class SlowMo {
  private t = 0;
  private dur = 0;
  private factor = 1;

  constructor(private readonly returnFrac = 0.3) {}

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
    const q = Math.min(1, p / Math.max(1e-6, this.returnFrac));
    const ease = q * q * (3 - 2 * q);
    return 1 + (this.factor - 1) * ease;
  }

  /** 用真实 dt 推进，返回缩放后的 dt */
  scale(dt: number): number {
    const s = this.current();
    this.t = Math.max(0, this.t - dt);
    return dt * s;
  }
}

export interface MassKillTier {
  /** 这一下杀够几只、慢到多少、多久回到正常（秒，真实时间） */
  kills: number;
  factor: number;
  duration: number;
}

/** 一刀 / 一炸杀了 kills 只，该给哪一档慢镜头（取够得着的最高一档；一档都不够返回 null） */
export function massKillTier(kills: number, tiers: readonly MassKillTier[]): MassKillTier | null {
  let best: MassKillTier | null = null;
  for (const t of tiers) if (kills >= t.kills && (!best || t.kills > best.kills)) best = t;
  return best;
}

/**
 * 挨一刀被推多远、踉跄多久（打击感第三轮，2026-11-29 Jacky 点头）：原来击退初速 90，比怪追骑士的速度（72–105）大不了多少，
 * 定格一结束两边一抵，实测挨刀后十几帧一点没往后退。现在：初速 knock × 体重系数 weight（轻的鼠、蝙蝠 1，野猪、甲虫 0.35），
 * 精英再 × eliteMul；踉跄 staggerSec × 体重系数 × 精英系数秒内不追骑士，只被击退推着走（重的几乎不踉跄）。knock 是 0 的（爆炸等）不推也不踉跄
 */
export function hitPush(knock: number, weight: number, elite: boolean, staggerSec: number, eliteMul: number): { speed: number; stagger: number } {
  if (knock <= 0) return { speed: 0, stagger: 0 };
  const m = weight * (elite ? eliteMul : 1);
  return { speed: knock * m, stagger: staggerSec * m };
}

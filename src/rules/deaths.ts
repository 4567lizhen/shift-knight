/**
 * 敌人倒下的规则（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。
 * 只管时间和位置，不依赖 Phaser：
 * - 什么时候开始倒：被爆炸炸死的按离爆心的远近依次倒（像冲击波一圈圈推过去）；被刀砍死的随机晚 0–几帧，同一刀砍倒的一排不会整齐划一；
 * - 倒的时候顺着被打的方向滑多远（先快后慢，停住）；
 * - 尸体留多久、怎么一步步消失（不是平滑淡出）；
 * - 被爆炸炸死的不是原地倒，而是被冲击波掀飞（2026-11-25 Jacky：「被过热爆炸或者是火箭冲刺这样爆炸影响的敌人，应该实体受到冲击波的影响，
 *   向爆炸源的反方向飞出去」；刀和枪杀的照旧原地倒）：离爆心越近飞得越远、越高，画面上是一条抛物线，落地停住。
 * - 没炸死的也被冲击波推开（2026-11-25 Jacky：「未被爆炸击杀的敌人也应该会被击退」）：背离爆心贴地滑出去、小跳一下，停住后愣一会儿才接着走。
 */

export interface DeathTiming {
  /** 冲击波每秒推多远（屏幕像素）、最多晚多少秒 */
  waveSpeed: number;
  maxWaveDelay: number;
  /** 被砍死的随机晚几个游戏帧（0 到这个数） */
  staggerFrames: number;
}

/** 这只什么时候开始倒（秒）。wave：爆炸中心；没有就是被砍死的，rand 给 0–1 */
export function deathDelay(x: number, y: number, wave: { x: number; y: number } | null, rand: number, t: DeathTiming): number {
  if (wave) return Math.min(t.maxWaveDelay, Math.hypot(x - wave.x, y - wave.y) / t.waveSpeed);
  return (Math.floor(rand * (t.staggerFrames + 1)) / 60);
}

/** 倒下时滑了多远（0 到 dist）：先快后慢，sec 秒时停住 */
export function slideAt(t: number, dist: number, sec: number): number {
  if (t <= 0) return 0;
  if (t >= sec) return dist;
  const k = t / sec;
  return dist * (1 - (1 - k) * (1 - k) * (1 - k));
}

export interface CorpseLook {
  /** 尸体完整地留多少秒；之后分几步消失、每步多少秒；每一步的不透明度 */
  stay: number;
  stepSec: number;
  steps: readonly number[];
}

/** 尸体倒地后过了 t 秒的不透明度；返回 0 表示该收走了 */
export function corpseAlpha(t: number, look: CorpseLook): number {
  if (t < look.stay) return 1;
  const i = Math.floor((t - look.stay) / look.stepSec);
  return i < look.steps.length ? look.steps[i] : 0;
}

export interface LaunchLook {
  /** 离爆心最近（0）、最远（爆炸半径处）各飞多远、多高（屏幕像素）、在空中多久（秒） */
  dist: [number, number];
  height: [number, number];
  sec: [number, number];
  /** 精英重，飞的距离和高度乘这个 */
  eliteMul: number;
}

export interface Launch {
  dist: number;
  height: number;
  sec: number;
}

/** 被炸飞多远多高：near = 离爆心的距离 / 爆炸半径（0–1），power = 这次爆炸的力度倍数（导弹冲刺更猛） */
export function launchFor(near: number, power: number, elite: boolean, look: LaunchLook): Launch {
  const k = Math.max(0, Math.min(1, near));
  const m = power * (elite ? look.eliteMul : 1);
  return {
    dist: (look.dist[0] + (look.dist[1] - look.dist[0]) * k) * m,
    height: (look.height[0] + (look.height[1] - look.height[0]) * k) * m,
    sec: look.sec[0] + (look.sec[1] - look.sec[0]) * k,
  };
}

/** 飞了 t 秒：沿地面走了多远（先快后慢）、离地多高（抛物线，起飞和落地是 0） */
export function launchAt(t: number, l: Launch): { d: number; h: number; landed: boolean } {
  if (t >= l.sec) return { d: l.dist, h: 0, landed: true };
  const k = Math.max(0, t / l.sec);
  return { d: l.dist * (1 - (1 - k) * (1 - k)), h: l.height * 4 * k * (1 - k), landed: false };
}

export interface ShoveLook {
  /** 离爆心最近（0）、最远（爆炸半径处）各被推多远、跳多高（屏幕像素）、滑多久（秒） */
  dist: [number, number];
  hop: [number, number];
  sec: [number, number];
  /** 滑停以后愣多久（不走、不打）；精英重，距离和高度乘 eliteMul */
  stunSec: number;
  eliteMul: number;
}

export interface Shove {
  dist: number;
  hop: number;
  sec: number;
  stun: number;
}

/** 没炸死的被推多远：near = 离爆心的距离 / 爆炸半径（0–1），power = 这次爆炸的力度倍数 */
export function shoveFor(near: number, power: number, elite: boolean, look: ShoveLook): Shove {
  const k = Math.max(0, Math.min(1, near));
  const m = power * (elite ? look.eliteMul : 1);
  return {
    dist: (look.dist[0] + (look.dist[1] - look.dist[0]) * k) * m,
    hop: (look.hop[0] + (look.hop[1] - look.hop[0]) * k) * m,
    sec: look.sec[0] + (look.sec[1] - look.sec[0]) * k,
    stun: look.stunSec,
  };
}

/** 被推了 t 秒：滑了多远（先快后慢）、离地多高（一个小抛物线）、是不是还愣着、是不是全结束了 */
export function shoveAt(t: number, s: Shove): { d: number; h: number; stunned: boolean; done: boolean } {
  if (t >= s.sec + s.stun) return { d: s.dist, h: 0, stunned: false, done: true };
  if (t >= s.sec) return { d: s.dist, h: 0, stunned: true, done: false };
  const k = Math.max(0, t / s.sec);
  return { d: s.dist * (1 - (1 - k) * (1 - k) * (1 - k)), h: s.hop * 4 * k * (1 - k), stunned: false, done: false };
}

/**
 * 同一种怪有几种死法（2026-11-25 Jacky：「每个怪物至少有五种死亡姿态……所有怪物倒地姿势是一模一样的话，有点很奇怪的感觉」）。
 * 第几种：随机挑，但不和这种怪上一次挑的一样（一片怪倒下时相邻两只不会总是同一个姿势）。rand 给 0–1；last = -1 表示还没挑过
 */
export function pickVariant(count: number, last: number, rand: number): number {
  if (count <= 1) return 0;
  if (last < 0 || last >= count) return Math.min(count - 1, Math.floor(rand * count));
  const i = Math.min(count - 2, Math.floor(rand * (count - 1)));
  return i >= last ? i + 1 : i;
}

/** 第 i 种死法的图编号：第 0 种 = <走路图编号>_death（原来那张），之后 _death2、_death3…… */
export function variantId(base: string, suffix: string, i: number): string {
  return i === 0 ? base + suffix : `${base}${suffix}${i + 1}`;
}

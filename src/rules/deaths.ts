/**
 * 敌人倒下的规则（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。
 * 只管时间和位置，不依赖 Phaser：
 * - 什么时候开始倒：被爆炸炸死的在画面上那道冲击环扫到它的那一刻动（ringArrival，按真实时间；2026-11-25 Jacky：「受冲击响应可以再快一点，
 *   现在感觉响应慢半拍」——原来按游戏时间算，过热先卡 12 帧、再慢放 0.4 秒，环早扫过去了怪还要半秒才动）；
 *   被刀砍死的随机晚 0–几帧，同一刀砍倒的一排不会整齐划一；
 * - 倒的时候顺着被打的方向滑多远（先快后慢，停住）；
 * - 尸体留多久、怎么一步步消失（不是平滑淡出）；
 * - 倒地以后几帧内变灰、压暗（greyStep / greyPixel；2026-11-25 Jacky：「死亡倒下的敌人动画结束之后身体应该迅速呈灰色，
 *   这样才能不影响玩家对于场上存活敌人的判断」）；
 * - 被爆炸炸死的不是原地倒，而是被冲击波掀飞（2026-11-25 Jacky：「被过热爆炸或者是火箭冲刺这样爆炸影响的敌人，应该实体受到冲击波的影响，
 *   向爆炸源的反方向飞出去」；刀和枪杀的照旧原地倒）：离爆心越近飞得越远、越高，画面上是一条抛物线，落地停住。
 * - 没炸死的也被冲击波推开（2026-11-25 Jacky：「未被爆炸击杀的敌人也应该会被击退」）：背离爆心贴地滑出去、小跳一下，停住后愣一会儿才接着走。
 */

/** 被砍死的随机晚几个游戏帧才倒（0 到 frames，整帧整帧地晚；秒）。rand 给 0–1 */
export function staggerDelay(rand: number, frames: number): number {
  return Math.floor(rand * (frames + 1)) / 60;
}

/**
 * 冲击环的前沿什么时候扫到 near（离爆心的距离 / 爆炸半径）：按冲击环的帧表算（秒，真实时间），和画面上那道环同步。
 * 环先晚 delayFrames 帧出来，之后第 i 帧的半径是 frames[i].r（占爆炸半径），中间按直线插；超过最后一帧的半径就算最后一帧
 */
export function ringArrival(near: number, frames: readonly { hold: number; r: number }[], delayFrames: number): number {
  const k = Math.max(0, near);
  let t = delayFrames;
  let pt = 0;
  let pr = 0;
  for (const f of frames) {
    if (k <= f.r) return (pt + ((t - pt) * (k - pr)) / Math.max(1e-6, f.r - pr)) / 60;
    pt = t;
    pr = f.r;
    t += f.hold;
  }
  return pt / 60;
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

export interface GreyLook {
  /** 每一步多灰（0 = 原色，1 = 全灰），一步停 stepSec 秒；最后一步一直留着 */
  steps: readonly number[];
  stepSec: number;
  /** 全灰时的亮度 = 原亮度 × bright；contrast < 1 把明暗拉平（往 mid 靠），尸体不抢眼 */
  bright: number;
  contrast: number;
  mid: number;
}

/** 成了尸体以后过了 t 秒，该用第几步灰（-1 = 还是原色） */
export function greyStep(t: number, look: GreyLook): number {
  if (t < 0 || look.steps.length === 0) return -1;
  return Math.min(look.steps.length - 1, Math.floor(t / look.stepSec));
}

/** 一个像素变灰：k = 这一步多灰（0–1）。灰的是亮度（按人眼的权重），再压暗、拉平明暗；k 介于中间就在原色和灰之间插 */
export function greyPixel(r: number, g: number, b: number, k: number, look: GreyLook): [number, number, number] {
  const lum = 0.299 * r + 0.587 * g + 0.114 * b;
  const grey = (look.mid + (lum - look.mid) * look.contrast) * look.bright;
  const v = Math.max(0, Math.min(255, grey));
  return [Math.round(r + (v - r) * k), Math.round(g + (v - g) * k), Math.round(b + (v - b) * k)];
}

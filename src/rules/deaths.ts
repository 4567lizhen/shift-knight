/**
 * 敌人倒下的规则（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。
 * 只管时间和位置，不依赖 Phaser：
 * - 什么时候开始倒：被爆炸炸死的按离爆心的远近依次倒（像冲击波一圈圈推过去）；被刀砍死的随机晚 0–几帧，同一刀砍倒的一排不会整齐划一；
 * - 倒的时候顺着被打的方向滑多远（先快后慢，停住）；
 * - 尸体留多久、怎么一步步消失（不是平滑淡出）。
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

import { hash } from './pixelNoise';
import type { PixelRun } from './pixelNoise';
import { slashRuns, type SlashLook } from './slashRaster';

/**
 * 旋风斩的像素画法（第二版，2026-11-27 Jacky：原来那版「太粗糙……没有细碎的这种特效……太粗了……颜色分的还是太简单，可能这只有五种颜色。
 * 如果说加入更多的颜色，然后更杂乱一点，可能会更好一点」）。不依赖 Phaser，按美术像素一格格算：
 * - 刀：几道细月牙（和普通刀光同一套画法 slashRuns），半径从 rMin 到 rMax 一道道错开（漩涡，外圈不是一个正圆），
 *   每帧整体转 rotDeg[帧] 度（往 side 那边转）；
 * - 风线：刀后面几条 1 像素宽的细弧，每帧换一批，像被刀带起来的气流；
 * - 颜色打散：普通刀光每道只有 5 个色阶、一条条整齐的色带。这里每个格子按位置噪声在相邻两级之间抖开，
 *   色板扩成 (5 − 1) × split + 1 级，还有少量格子再往旁边跳一级、极少数直接变成最亮的闪点。
 * 返回的色阶下标对应 palette（从最亮到最暗），调用方按下标上色。
 */

export interface SpinBladeSpec {
  /** 刀几道、每道半张角（弧度）、粗细（美术像素）、半径范围（美术像素；第 0 道在 rMin，最后一道在 rMax） */
  blades: number;
  half: number;
  width: number;
  rMin: number;
  rMax: number;
  /** 起手朝向（弧度）、往哪边转（1 / −1）、每一帧累计转了多少（弧度，长度 = 帧数） */
  dir: number;
  side: 1 | -1;
  rot: readonly number[];
  seed: number;
}

export interface SpinScatter {
  /** 每两级之间插几级（2 = 色板翻倍） */
  split: number;
  /** 再往旁边跳一级的格子占多少 */
  jitter: number;
  /** 变成最亮闪点的格子占多少 */
  sparkle: number;
}

export interface SpinStreaks {
  /** 每帧几条、半径范围（占 rMax 的比例）、每条多长（弧度）、用第几到第几级颜色（色板下标） */
  perFrame: number;
  rMin: number;
  rMax: number;
  span: readonly [number, number];
  tone: readonly [number, number];
}

/** 旋风斩的细碎粒子怎么喷（FEEL.spin.variants[档].particles） */
export interface SpinParticleSpec {
  /** 每道刀每个游戏帧从刀头喷几颗（可以是小数，攒着） */
  perFrame: number;
  /** 顺着转的方向飞多快、往外甩多少（美术像素 / 秒；outward 占速度的比例）、飞多远就停（阻力，每秒衰减多少倍） */
  speed: readonly [number, number];
  outward: number;
  drag: number;
  life: readonly [number, number];
  /** 从色板第几级开始（越小越亮），按寿命往暗里走 */
  startTone: readonly [number, number];
  /** 漩涡里一闪就没的亮点：每个游戏帧几颗、活多久 */
  twinkles: number;
  twinkleLife: number;
  /** 亮点用色板第几到第几级（第一版全是最亮的白，满屏白点像雪） */
  twinkleTone: readonly [number, number];
  /** 刀尾冒的烟（5 档的黑烟）：每道刀每个游戏帧几团、活多久、每秒往上飘多远（美术像素）、用色板第几到第几级、每团多大（美术像素） */
  smoke?: { perFrame: number; life: readonly [number, number]; rise: number; tone: readonly [number, number]; size: number };
}

/** 色板一共几级：刀光的 5 级每两级之间插 split − 1 级 */
export function spinPaletteSize(look: SlashLook, scatter: SpinScatter): number {
  return look.bands.length * scatter.split + 1;
}

/**
 * 把刀光的色阶打散到更细的色板上：tone（0…bands）→ tone × split + 抖动，按格子位置的噪声决定，
 * 同一刀同一帧每次算出来一样
 */
export function scatterRuns(runs: readonly PixelRun[], scatter: SpinScatter, maxTone: number, seed: number): PixelRun[] {
  const out: PixelRun[] = [];
  for (const r of runs) {
    let cur = -1;
    let start = r.x;
    for (let i = 0; i <= r.len; i++) {
      let t = -1;
      if (i < r.len) {
        const x = r.x + i;
        const n = hash(x, r.y, seed);
        t = r.tone * scatter.split + Math.floor(hash(x, r.y, seed + 7) * scatter.split);
        if (n < scatter.jitter) t += n < scatter.jitter / 2 ? -1 : 1;
        if (hash(x, r.y, seed + 13) < scatter.sparkle) t = 0;
        t = Math.max(0, Math.min(maxTone, t));
      }
      if (t !== cur) {
        if (cur >= 0) out.push({ x: start, y: r.y, len: r.x + i - start, tone: cur });
        cur = t;
        start = r.x + i;
      }
    }
  }
  return out;
}

/** 一条 1 像素宽的细弧（风线），按角度一格格走，同一格不重复 */
function arcLine(r: number, a0: number, a1: number, tone: number): PixelRun[] {
  const out: PixelRun[] = [];
  const seen = new Set<number>();
  const steps = Math.max(2, Math.ceil(Math.abs(a1 - a0) * r * 1.5));
  for (let i = 0; i <= steps; i++) {
    const a = a0 + ((a1 - a0) * i) / steps;
    const x = Math.round(Math.cos(a) * r);
    const y = Math.round(Math.sin(a) * r);
    const k = (y + 4096) * 8192 + (x + 4096);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push({ x, y, len: 1, tone });
  }
  return out;
}

/** 第 frame 帧：所有刀（打散过色阶）+ 风线 */
export function spinRuns(spec: SpinBladeSpec, frame: number, look: SlashLook, scatter: SpinScatter, streaks: SpinStreaks): PixelRun[] {
  const F = look.frames[frame];
  if (!F) return [];
  const maxTone = spinPaletteSize(look, scatter) - 1;
  const rot = spec.rot[Math.min(spec.rot.length - 1, frame)] * spec.side;
  const runs: PixelRun[] = [];
  for (let i = 0; i < spec.blades; i++) {
    const k = spec.blades > 1 ? i / (spec.blades - 1) : 1;
    const r = spec.rMin + (spec.rMax - spec.rMin) * k;
    const dir = spec.dir + (i * Math.PI * 2) / spec.blades + rot;
    // 里圈的刀细一点
    const width = spec.width * (0.7 + 0.3 * k);
    const blade = slashRuns({ kind: 'arc', dir, r, half: spec.half, side: spec.side, width, start: 0, seed: spec.seed + i * 97 }, frame, look);
    runs.push(...scatterRuns(blade, scatter, maxTone, spec.seed + i * 31 + frame * 7));
  }
  // 风线：跟在刀后面（逆着转的方向偏一点），刀消散得越多风线越少
  const n = Math.round(streaks.perFrame * (1 - F.erode));
  for (let j = 0; j < n; j++) {
    const h = (q: number) => hash(j, frame * 13 + q, spec.seed + 501);
    const bi = Math.floor(h(1) * spec.blades);
    const r = spec.rMax * (streaks.rMin + (streaks.rMax - streaks.rMin) * h(2));
    const span = streaks.span[0] + (streaks.span[1] - streaks.span[0]) * h(3);
    const back = spec.dir + (bi * Math.PI * 2) / spec.blades + rot - spec.side * (spec.half + span * h(4));
    const tone = Math.round(streaks.tone[0] + (streaks.tone[1] - streaks.tone[0]) * h(5));
    runs.push(...arcLine(r, back, back + spec.side * span, Math.min(maxTone, tone)));
  }
  return runs;
}

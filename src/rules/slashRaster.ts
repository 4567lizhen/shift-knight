import { wrapAngle } from './geometry';

/**
 * 刀光的像素画法（2026-11-25 Jacky：「刀光留在屏幕上的时间太久了，而且色彩的分层太单调……像是把一个色块铺在了屏幕上」，
 * 要「瞬间闪出又瞬间消失」「粒子消散」的感觉）。
 * 这里只管「这一帧，哪些美术像素亮、各用第几个色阶」，按像素一格格算出来，不依赖 Phaser：
 * - 形状：月牙（挥砍）或矛头（突刺），尾端尖、前端粗；内缘是火舌一样的锯齿，不是光滑的弧；
 * - 色阶：刀锋那一侧（挥砍的外弧 / 突刺的中线）最热，往内、往尾端、随时间一级级变冷；色阶之间的分界也是锯齿；
 * - 消散：后几帧按一张固定的碎块噪声把形状「吃掉」，先吃尾端和内侧，剩下几块越来越小的碎片，然后没了。
 *   噪声每一刀固定（seed），所以碎片是同一批在缩小，不是每帧乱闪。
 * 单位都是美术像素；返回的是一行行的横条（同一色阶连续的像素并成一条），调用方按色阶上色。
 */

/** 一帧的画法 */
export interface SlashFrameLook {
  /** 这一帧停几个游戏帧（1 游戏帧 = 1/60 秒） */
  hold: number;
  /** 露出的那一段：0 = 起手 / 根部，1 = 挥到头 / 矛尖 */
  u0: number;
  u1: number;
  /** 粗细倍率 */
  w: number;
  /** 整体变冷多少（0 = 不变，1 = 所有像素冷一整级色带） */
  cool: number;
  /** 被吃掉多少（0 = 完整，1 = 几乎全没） */
  erode: number;
}

export interface SlashLook {
  frames: readonly SlashFrameLook[];
  /** 色带分界：离刀锋多远（占粗细的比例）换下一个色阶。n 个分界 = n + 1 个色阶 */
  bands: readonly number[];
  /** 往尾端每走完整条，色带变冷多少（尾巴上没有白） */
  tailCool: number;
  /** 最热那一级至少多粗（美术像素）：细的地方也留一条亮边 */
  minHot: number;
  /** 最粗处在露出那一段的哪里（0–1）；前面收成头，后面拖成尾 */
  peakAt: number;
  /** 内缘锯齿：一整道刀光上有几个齿、齿有多深（占粗细的比例）、消散时再加深多少 */
  teeth: number;
  teethDepth: number;
  teethGrow: number;
  /** 色带分界的抖动（占粗细的比例） */
  bandJitter: number;
  /**
   * 消散时怎么碎：主要碎成顺着挥砍方向的细条（像干笔刷的笔触收尾），再掺一点成块的碎。
   * streaks = 整道刀光顺着方向分成几段，streakThick = 每根细条多粗（美术像素），shardCell = 碎块多大，blockMix = 碎块占多少（0–1）
   */
  streaks: number;
  streakThick: number;
  shardCell: number;
  blockMix: number;
  /** 消散的帧里不用最冷的那几级（暗色碎点在暗地面上只显脏）：最多用到第几级 */
  erodeMaxTone: number;
}

export interface SlashSpec {
  kind: 'arc' | 'thrust';
  /** 朝向（弧度，屏幕 y 朝下） */
  dir: number;
  /** 挥砍：半径；突刺：矛尖离中心多远 */
  r: number;
  /** 挥砍：半张角（弧度） */
  half: number;
  /** 挥砍：从哪一侧挥向哪一侧 */
  side: 1 | -1;
  /** 挥砍：最粗处；突刺：最宽处 */
  width: number;
  /** 突刺：从中心往前多远开始 */
  start: number;
  /** 每一刀不同，决定锯齿和碎块长什么样 */
  seed: number;
}

/** 一条横条：相对中心的美术像素坐标，连续 len 个像素，色阶 tone（0 = 最热） */
export interface SlashRun {
  x: number;
  y: number;
  len: number;
  tone: number;
}

function hash(ix: number, iy: number, seed: number): number {
  let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

const smooth = (t: number): number => t * t * (3 - 2 * t);

/** 一维平滑噪声，0–1 */
function noise1(x: number, seed: number): number {
  const i = Math.floor(x);
  const f = smooth(x - i);
  return hash(i, 0, seed) * (1 - f) + hash(i + 1, 0, seed) * f;
}

/** 二维平滑噪声，0–1 */
function noise2(x: number, y: number, seed: number): number {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = smooth(x - ix);
  const fy = smooth(y - iy);
  const a = hash(ix, iy, seed) * (1 - fx) + hash(ix + 1, iy, seed) * fx;
  const b = hash(ix, iy + 1, seed) * (1 - fx) + hash(ix + 1, iy + 1, seed) * fx;
  return a * (1 - fy) + b * fy;
}

/** 粗细沿露出那一段怎么变：v = 0 尾端（尖），peak 处最粗，v = 1 前端（收成钝头） */
function profile(v: number, peak: number): number {
  if (v <= 0 || v >= 1) return 0;
  if (v <= peak) return Math.pow(v / peak, 0.8);
  const t = (v - peak) / (1 - peak);
  return Math.sqrt(Math.max(0, 1 - t * t));
}

/** 总共几个游戏帧 */
export function slashTotalFrames(look: SlashLook): number {
  let n = 0;
  for (const f of look.frames) n += f.hold;
  return n;
}

/** 过了 elapsed 个游戏帧，现在是第几帧画法；播完返回 -1 */
export function slashFrameAt(look: SlashLook, elapsed: number): number {
  let n = 0;
  for (let i = 0; i < look.frames.length; i++) {
    n += look.frames[i].hold;
    if (elapsed < n) return i;
  }
  return -1;
}

/**
 * 算出一帧刀光的全部横条。
 * 一个像素算不算、算第几级，都由它在刀光里的位置决定：u = 沿挥砍方向走到哪，d = 离刀锋多远（占粗细的比例）。
 */
export function slashRuns(spec: SlashSpec, frameIndex: number, look: SlashLook): SlashRun[] {
  const F = look.frames[frameIndex];
  const runs: SlashRun[] = [];
  if (!F || F.u1 <= F.u0) return runs;
  const nTones = look.bands.length + 1;
  const R = spec.r;
  const cosD = Math.cos(spec.dir);
  const sinD = Math.sin(spec.dir);
  const arc = spec.kind === 'arc';
  const W = spec.width * F.w;
  // 包围盒：整个刀光都在半径 R + 1 的圆里
  const ext = Math.ceil(R) + 2;
  const jag = look.teethDepth + look.teethGrow * F.erode;

  for (let py = -ext; py < ext; py++) {
    let runTone = -1;
    let runX = 0;
    let runLen = 0;
    for (let px = -ext; px <= ext; px++) {
      let tone = -1;
      if (px < ext) {
        const x = px + 0.5;
        const y = py + 0.5;
        // u：沿挥砍方向的位置；edge：离刀锋的距离（美术像素）；thick：这里有多粗
        let u: number;
        let edge: number;
        if (arc) {
          const rho = Math.hypot(x, y);
          const da = wrapAngle(Math.atan2(y, x) - spec.dir) * spec.side;
          u = (da + spec.half) / (2 * spec.half);
          edge = R - rho;
        } else {
          const along = x * cosD + y * sinD;
          u = (along - spec.start) / Math.max(1, R - spec.start);
          edge = Math.abs(-x * sinD + y * cosD);
        }
        if (u > F.u0 && u < F.u1 && edge >= 0) {
          const v = (u - F.u0) / (F.u1 - F.u0);
          // 锯齿：挥砍只在内缘（刀锋那条外弧要干净）；突刺两侧各一套
          const toothSeed = arc ? spec.seed : spec.seed + (-x * sinD + y * cosD > 0 ? 17 : 31);
          const tooth = 1 + jag * (noise1(u * look.teeth, toothSeed) * 2 - 1);
          const thick = (arc ? W : W / 2) * profile(v, look.peakAt) * tooth;
          if (thick > 0.35 && edge <= thick) {
            const d = edge / thick;
            // 碎块：先吃尾端和内侧（突刺是外侧）
            let keep = true;
            if (F.erode > 0) {
              const streak = noise2(u * look.streaks, edge / look.streakThick, spec.seed + 101);
              const block = noise2(x / look.shardCell, y / look.shardCell, spec.seed + 211);
              // 刀锋那条边最后才碎，内侧和尾端先被撕成细条
              keep = streak * (1 - look.blockMix) + block * look.blockMix > F.erode * (0.9 - 0.45 * v + 0.9 * d);
            }
            if (keep) {
              const jit = look.bandJitter * (noise1(u * look.teeth * 1.7, spec.seed + 53) * 2 - 1);
              const heat = d + (1 - v) * look.tailCool + F.cool + jit;
              tone = 0;
              while (tone < nTones - 1 && heat > look.bands[tone]) tone++;
              // 细的地方也留一条最热的边（消散、变冷之前）
              if (edge < look.minHot && F.cool <= 0 && (1 - v) * look.tailCool < look.bands[0]) tone = 0;
              if (F.erode > 0 && tone > look.erodeMaxTone) tone = look.erodeMaxTone;
            }
          }
        }
      }
      if (tone !== runTone) {
        if (runTone >= 0) runs.push({ x: runX, y: py, len: runLen, tone: runTone });
        runTone = tone;
        runX = px;
        runLen = 0;
      }
      runLen++;
    }
  }
  return runs;
}

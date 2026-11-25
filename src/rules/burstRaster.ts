import { band, hash, noise2, noiseLoop, rasterize, type PixelRun } from './pixelNoise';

/**
 * 升档和过热爆炸的像素画法（2026-11-25 Jacky：「玩家升档和过热爆炸的特效重做。根据我们最新的这个特效的制作等级来重新制作，然后一定要炫酷」）。
 * 和刀光（slashRaster.ts）同一套做法：每一帧按美术像素一格格算出来，多个色阶，第一帧最大最亮，之后靠变细、碎裂、变冷消失，不淡出。
 * 节奏参考拆过的 Hyper Light Drifter 爆炸（_reference/，只在本机）：第一帧是最大的浅色实心形，第二帧同形换成很深的颜色，
 * 然后是一团团圆的火球，白芯、彩边、外面一圈暗烟，越来越小、碎成点，大形状一拍一换，尾巴停得久一点。
 * 这里有五样：冲击环（ringRuns）、火球（blastRuns）、地上的焦痕（scorchRuns）、焦痕上的余烬（emberRuns）、烧地的火（groundFireRuns）。
 * 单位都是美术像素；返回横条，调用方按色阶上色。不依赖 Phaser。
 */

// ———————————————————————— 冲击环 ————————————————————————

export interface RingFrame {
  /** 停几个游戏帧 */
  hold: number;
  /** 外沿半径（占最大半径的比例）、环有多粗（占最大半径的比例） */
  r: number;
  w: number;
  /** 整体变冷多少（负数 = 更热）、被吃掉多少（0–1） */
  cool: number;
  erode: number;
}

export interface RingLook {
  frames: readonly RingFrame[];
  /** 离外沿多远（占环粗的比例）换下一个色阶 */
  bands: readonly number[];
  /** 碎的时候大概碎成几段弧 */
  arcs: number;
  /** 外沿的起伏（占半径的比例） */
  jag: number;
}

export interface RingSpec {
  /** 最大半径（美术像素） */
  r: number;
  seed: number;
  /** 上下压扁多少（1 = 正圆；0.6 = 贴在地上的扁圆） */
  squash?: number;
}

/** 一帧冲击环：外沿最亮，往里一级级变冷；碎的时候先碎成几段弧，再碎成点 */
export function ringRuns(spec: RingSpec, frame: number, look: RingLook): PixelRun[] {
  const F = look.frames[frame];
  if (!F) return [];
  const sq = spec.squash ?? 1;
  const R = spec.r * F.r;
  const W = Math.max(1.2, spec.r * F.w);
  return rasterize(spec.r * Math.max(1, F.r) + 2, (x, y) => {
    const yy = y / sq;
    const rho = Math.hypot(x, yy);
    const a = (Math.atan2(yy, x) / (Math.PI * 2) + 1) % 1;
    const outer = R * (1 + look.jag * (noiseLoop(a * look.arcs * 2, look.arcs * 2, spec.seed + 3) * 2 - 1));
    const edge = outer - rho;
    if (edge < 0 || edge > W) return -1;
    const d = edge / W;
    if (F.erode > 0) {
      const arc = noiseLoop(a * look.arcs, look.arcs, spec.seed + 7);
      const grain = noise2(x / 2.2, y / 2.2, spec.seed + 11);
      if (arc * 0.65 + grain * 0.35 < F.erode * (0.8 + 0.6 * d)) return -1;
    }
    const jit = (hash(Math.floor(x), Math.floor(y), spec.seed + 13) - 0.5) * 0.12;
    return band(d + F.cool + jit, look.bands);
  });
}

// ———————————————————————— 火球 ————————————————————————

export interface BlastFrame {
  hold: number;
  /** flash：整块浅色实心圆；dark：同样大的深色实心圆；fire：火球 */
  kind: 'flash' | 'dark' | 'fire';
  /** 火球多大（每一团的半径乘这个）、往上飘了多少（占半径的比例） */
  grow: number;
  rise: number;
  cool: number;
  erode: number;
}

export interface BlastLook {
  frames: readonly BlastFrame[];
  /**
   * 从热到冷的分界，(1 − 热度) + cool 落在第几段就是第几个色阶：前 5 段是火（白 → 黄 → 橙 → 红 → 暗红），
   * 后面是烟（几段就几级烟）。超过最后一道不画
   */
  bands: readonly number[];
  /** 几团（含正中那一团）、外圈几团离中心多远、半径范围（都占最大半径的比例）、正中那团多大 */
  puffs: number;
  spread: number;
  puffR: [number, number];
  core: number;
  /** 边的起伏、实心圆占最大半径的比例 */
  jag: number;
  flashR: number;
  /** 热度里「离正中多远」占多少（其余看鼓包）、白芯能伸到多远（占火球半径的比例） */
  coreMix: number;
  coreReach: number;
}

export interface BlastSpec {
  r: number;
  seed: number;
}

/** 实心圆那两帧用的色阶编号：浅色实心 = 0（最热那一级），深色实心 = DARK_TONE（调用方的色板要多给一个深色） */
export const DARK_TONE = 7;

interface Puff {
  x: number;
  y: number;
  r: number;
  w: number;
}

/** 火球由几团圆组成：正中一团最大最热，其余绕在四周，位置只跟种子有关 */
export function blastPuffs(spec: BlastSpec, look: BlastLook): Puff[] {
  const out: Puff[] = [{ x: 0, y: 0, r: look.core, w: 1 }];
  for (let i = 1; i < look.puffs; i++) {
    const a = ((i - 1) / (look.puffs - 1)) * Math.PI * 2 + (hash(i, 1, spec.seed) - 0.5) * 0.9;
    const d = look.spread * (0.55 + 0.45 * hash(i, 2, spec.seed));
    const [r0, r1] = look.puffR;
    out.push({ x: Math.cos(a) * d, y: Math.sin(a) * d, r: r0 + (r1 - r0) * hash(i, 3, spec.seed), w: 0.72 + 0.25 * hash(i, 4, spec.seed) });
  }
  return out;
}

export function blastRuns(spec: BlastSpec, frame: number, look: BlastLook): PixelRun[] {
  const F = look.frames[frame];
  if (!F) return [];
  const R = spec.r;
  if (F.kind !== 'fire') {
    const rr = R * look.flashR * F.grow;
    const tone = F.kind === 'flash' ? 0 : DARK_TONE;
    return rasterize(rr * 1.2 + 2, (x, y) => {
      const a = (Math.atan2(y, x) / (Math.PI * 2) + 1) % 1;
      const edge = rr * (1 + look.jag * 0.5 * (noiseLoop(a * 10, 10, spec.seed + 1) * 2 - 1));
      return Math.hypot(x, y) <= edge ? tone : -1;
    });
  }
  const puffs = blastPuffs(spec, look);
  const lift = F.rise * R;
  const reach = R * F.grow;
  return rasterize(R * 1.25 + 2, (x, y) => {
    const yy = y + lift;
    const wob = 1 + look.jag * (noise2(x / 5, yy / 5, spec.seed + 2) * 2 - 1);
    // 轮廓：几团圆拼起来的疙瘩边
    let shape = 0;
    for (const p of puffs) {
      const pr = p.r * reach;
      const d = (Math.hypot(x - p.x * reach, yy - p.y * reach) / pr) * wob;
      const v = (1 - d) * p.w;
      if (v > shape) shape = v;
    }
    if (shape <= 0) return -1;
    // 热度：整个火球一个白芯在正中，往外变冷；每一团的鼓包让边上多一点热，不是每团各有一个白芯
    const core = Math.max(0, 1 - Math.hypot(x, yy) / (reach * look.coreReach));
    const h = core * look.coreMix + shape * (1 - look.coreMix);
    if (F.erode > 0 && noise2(x / 3.2, y / 3.2, spec.seed + 5) < F.erode * (1.25 - h)) return -1;
    const jit = (noise2(x / 2.5, y / 2.5, spec.seed + 9) - 0.5) * 0.14;
    return band(1 - h + F.cool + jit, look.bands);
  });
}

// ———————————————————————— 焦痕和余烬 ————————————————————————

export interface ScorchLook {
  /** 中间到外缘：热度（1 − 离中心多远）过了这些门槛分别是第 0、1、2 级（越往里越黑） */
  levels: readonly number[];
  /** 外缘的起伏、外缘那一圈只留多少比例的斑点 */
  jag: number;
  speckle: number;
  squash: number;
}

/** 爆炸在地上留下的焦黑痕迹。fade 0–1：消失时一块块被吃掉 */
export function scorchRuns(spec: BlastSpec, fade: number, look: ScorchLook): PixelRun[] {
  const R = spec.r;
  return rasterize(R + 2, (x, y) => {
    const yy = y / look.squash;
    const a = (Math.atan2(yy, x) / (Math.PI * 2) + 1) % 1;
    const edge = R * (1 + look.jag * (noiseLoop(a * 9, 9, spec.seed + 21) * 2 - 1));
    const h = 1 - Math.hypot(x, yy) / edge;
    if (h <= 0) return -1;
    const n = noise2(x / 2.6, y / 2.6, spec.seed + 23);
    // 外缘一圈只是零星的斑点
    if (h < look.levels[look.levels.length - 1] && n < 1 - look.speckle) return -1;
    if (fade > 0 && n < fade * (1.3 - h)) return -1;
    for (let i = 0; i < look.levels.length; i++) if (h >= look.levels[i]) return i;
    return look.levels.length - 1;
  });
}

export interface Ember {
  x: number;
  y: number;
  /** 什么时候灭（占余烬总时长的比例） */
  dieAt: number;
}

/** 焦痕上散着的余烬：位置和熄灭时刻只跟种子有关 */
export function emberPoints(spec: BlastSpec, count: number, squash: number): Ember[] {
  const out: Ember[] = [];
  for (let i = 0; i < count; i++) {
    const a = hash(i, 31, spec.seed) * Math.PI * 2;
    const d = Math.sqrt(hash(i, 32, spec.seed)) * spec.r;
    out.push({ x: Math.round(Math.cos(a) * d), y: Math.round(Math.sin(a) * d * squash), dieAt: 0.2 + 0.8 * hash(i, 33, spec.seed) });
  }
  return out;
}

/** 余烬这一刻的样子：t 0–1；还亮的是色阶 0，快灭的是 1，灭了不画。一颗一颗地灭，不是一起变淡 */
export function emberRuns(embers: readonly Ember[], t: number): PixelRun[] {
  const out: PixelRun[] = [];
  for (const e of embers) {
    if (t >= e.dieAt) continue;
    out.push({ x: e.x, y: e.y, len: 1, tone: t < e.dieAt * 0.55 ? 0 : 1 });
  }
  return out;
}

// ———————————————————————— 烧地的火 ————————————————————————

export interface GroundFireLook {
  /** 一片地上有几根火舌（按面积算：每 perArea 平方美术像素一根）、火舌多宽、多高（美术像素）、往两边摆多少 */
  perArea: number;
  width: number;
  height: number;
  sway: number;
  /** 火舌从根到尖：高度比例过了这些门槛换下一个色阶（根部最热） */
  bands: readonly number[];
  squash: number;
  /** 地上一直亮着的余烬多密（0–1） */
  embers: number;
}

/**
 * 一片烧着的地（过热的「烧地」升级、油桶爆炸）：地上散着一根根火舌，根部白热、往上变红，每一步高矮左右都在变，
 * 再加一层零星的余烬。step 是第几步（每一步一张新画），fade 0–1 是快烧完了多少（火舌变矮、变少）。
 * 火舌的位置只跟种子有关，高矮按「种子 + 第几步」算，所以每一步是一张新画，但不会乱闪成雪花。
 */
export function groundFireRuns(spec: BlastSpec, step: number, fade: number, look: GroundFireLook): PixelRun[] {
  const R = spec.r;
  const n = Math.max(3, Math.round((Math.PI * R * R) / look.perArea));
  const tongues: { x: number; y: number; h: number; w: number; s: number }[] = [];
  for (let i = 0; i < n; i++) {
    if (hash(i, 51, spec.seed) < fade * 0.8) continue;
    const a = hash(i, 52, spec.seed) * Math.PI * 2;
    const d = Math.sqrt(hash(i, 53, spec.seed)) * R * 0.92;
    const flick = noise1Step(step, i, spec.seed);
    const near = 1 - d / R;
    tongues.push({
      x: Math.cos(a) * d,
      y: Math.sin(a) * d * look.squash,
      h: look.height * (0.45 + 0.55 * near) * (0.55 + 0.6 * flick) * (1 - fade * 0.7),
      w: look.width * (0.7 + 0.5 * hash(i, 54, spec.seed)),
      s: (noise1Step(step + 37, i, spec.seed + 1) - 0.5) * look.sway,
    });
  }
  // 每根火舌只扫它自己那一小块（整片逐像素问每根火舌太慢），画进一张小格子，同一格取最热的色阶
  const ext = Math.ceil(R + look.height + 2);
  const size = ext * 2;
  const grid = new Int8Array(size * size).fill(-1);
  const put = (px: number, py: number, tone: number): void => {
    const gx = px + ext;
    const gy = py + ext;
    if (gx < 0 || gy < 0 || gx >= size || gy >= size) return;
    const o = gy * size + gx;
    if (grid[o] < 0 || tone < grid[o]) grid[o] = tone;
  };
  for (const t of tongues) {
    const top = Math.floor(t.y - t.h);
    const bottom = Math.ceil(t.y) + 1;
    const left = Math.floor(t.x - t.w - Math.abs(t.s)) - 1;
    const right = Math.ceil(t.x + t.w + Math.abs(t.s)) + 1;
    for (let py = top; py < bottom; py++) {
      const up = t.y - (py + 0.5);
      if (up < -1 || up > t.h) continue;
      const k = Math.max(0, up) / t.h;
      const half = t.w * 0.5 * Math.pow(1 - k, 0.7);
      const cx = t.x + t.s * k * k;
      const tone = band(k, look.bands);
      if (tone < 0) continue;
      for (let px = left; px < right; px++) if (Math.abs(px + 0.5 - cx) <= half) put(px, py, tone);
    }
  }
  // 余烬：地上零星的暗红点（最后一个色阶），每 3 步换一批
  const count = Math.round(Math.PI * R * R * look.embers * (1 - fade));
  const batch = Math.floor(step / 3);
  for (let i = 0; i < count; i++) {
    const a = hash(i, batch, spec.seed + 57) * Math.PI * 2;
    const d = Math.sqrt(hash(i, batch, spec.seed + 58)) * R;
    put(Math.floor(Math.cos(a) * d), Math.floor(Math.sin(a) * d * look.squash), look.bands.length - 1);
  }
  const runs: PixelRun[] = [];
  for (let gy = 0; gy < size; gy++) {
    let runTone = -1;
    let runX = 0;
    let runLen = 0;
    for (let gx = 0; gx <= size; gx++) {
      const tone = gx < size ? grid[gy * size + gx] : -1;
      if (tone !== runTone) {
        if (runTone >= 0) runs.push({ x: runX - ext, y: gy - ext, len: runLen, tone: runTone });
        runTone = tone;
        runX = gx;
        runLen = 0;
      }
      runLen++;
    }
  }
  return runs;
}

/** 按步数抖的随机（0–1）：每一步一个值，相邻两步平滑过渡一点，火舌不会一帧一跳地乱窜 */
function noise1Step(step: number, i: number, seed: number): number {
  const a = hash(Math.floor(step / 2), i, seed + 61);
  const b = hash(Math.floor(step / 2) + 1, i, seed + 61);
  const f = (step % 2) / 2;
  return a * (1 - f) + b * f;
}

/** 一串帧一共停几个游戏帧 */
export function totalHold(frames: readonly { hold: number }[]): number {
  let n = 0;
  for (const f of frames) n += f.hold;
  return n;
}

/** 过了 elapsed 个游戏帧，现在是第几帧；播完返回 -1 */
export function frameAt(frames: readonly { hold: number }[], elapsed: number): number {
  let n = 0;
  for (let i = 0; i < frames.length; i++) {
    n += frames[i].hold;
    if (elapsed < n) return i;
  }
  return -1;
}

/**
 * 按像素算特效用的随机和噪声（刀光、冲击环、火球、焦痕、地火共用）。只跟输入有关，同样的输入永远得到同样的值，
 * 所以同一个特效的同一帧每次算出来一样，不会每帧乱闪。不依赖 Phaser。
 */

export function hash(ix: number, iy: number, seed: number): number {
  let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

const smooth = (t: number): number => t * t * (3 - 2 * t);

/** 一维平滑噪声，0–1 */
export function noise1(x: number, seed: number): number {
  const i = Math.floor(x);
  const f = smooth(x - i);
  return hash(i, 0, seed) * (1 - f) + hash(i + 1, 0, seed) * f;
}

/** 一维平滑噪声，首尾接上（周期 period，给绕一圈的东西用，比如环的缺口、火球的边） */
export function noiseLoop(x: number, period: number, seed: number): number {
  const p = Math.max(1, Math.round(period));
  const i = Math.floor(x);
  const f = smooth(x - i);
  const a = ((i % p) + p) % p;
  const b = (a + 1) % p;
  return hash(a, 0, seed) * (1 - f) + hash(b, 0, seed) * f;
}

/** 二维平滑噪声，0–1 */
export function noise2(x: number, y: number, seed: number): number {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = smooth(x - ix);
  const fy = smooth(y - iy);
  const a = hash(ix, iy, seed) * (1 - fx) + hash(ix + 1, iy, seed) * fx;
  const b = hash(ix, iy + 1, seed) * (1 - fx) + hash(ix + 1, iy + 1, seed) * fx;
  return a * (1 - fy) + b * fy;
}

/** 一条按像素的横条：相对中心的美术像素坐标，连续 len 个像素，色阶 tone（0 = 最热 / 最亮） */
export interface PixelRun {
  x: number;
  y: number;
  len: number;
  tone: number;
}

/**
 * 把横条裁在一个范围里：逐个像素问 inside(x, y)（x、y 是像素中心，和横条同一套坐标），不在里面的去掉，一条可能被切成几段。
 * 爆炸留在地上的痕迹用它裁在场地里（2026-11-29 Jacky：「如果说我在地图的边缘爆炸的话，有一半的痕迹是在地图外面的。
 * 不要让这个地图外面会有爆炸的痕迹」）
 */
export function clipRuns(runs: readonly PixelRun[], inside: (x: number, y: number) => boolean): PixelRun[] {
  const out: PixelRun[] = [];
  for (const r of runs) {
    let start = -1;
    for (let i = 0; i <= r.len; i++) {
      const ok = i < r.len && inside(r.x + i + 0.5, r.y + 0.5);
      if (ok) {
        if (start < 0) start = i;
      } else if (start >= 0) {
        out.push({ x: r.x + start, y: r.y, len: i - start, tone: r.tone });
        start = -1;
      }
    }
  }
  return out;
}

/**
 * 在 [-ext, ext) 见方的格子里逐像素问 toneAt(x, y)（x、y 是像素中心），把同一行里连续同色阶的像素并成横条。
 * toneAt 返回 -1 = 不画。
 */
export function rasterize(ext: number, toneAt: (x: number, y: number) => number): PixelRun[] {
  const runs: PixelRun[] = [];
  const e = Math.ceil(ext);
  for (let py = -e; py < e; py++) {
    let runTone = -1;
    let runX = 0;
    let runLen = 0;
    for (let px = -e; px <= e; px++) {
      const tone = px < e ? toneAt(px + 0.5, py + 0.5) : -1;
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

/** heat 越大越热；bands 从热到冷的分界（升序）。返回第几个色阶，超过最后一道分界返回 -1 */
export function band(value: number, bands: readonly number[]): number {
  for (let i = 0; i < bands.length; i++) if (value < bands[i]) return i;
  return -1;
}

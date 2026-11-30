import Phaser from 'phaser';

/**
 * 在游戏里按像素改出一张图的几个变体（2026-11-30，巨蛇毒液池变干、腐蚀痕淡掉，铁人砸地的缝里铁水变凉）。
 * 都是逐格改像素（Jacky：动效要逐帧、在像素上变，不要整块挪 / 转 / 缩放），改出来的图建成新贴图、按编号缓存，同一张图只算一次。
 */

/** 取出一帧的像素（RGBA，宽 × 高 × 4） */
function framePixels(scene: Phaser.Scene, key: string, frame: string | number): { w: number; h: number; data: Uint8ClampedArray<ArrayBuffer> } | null {
  if (!scene.textures.exists(key)) return null;
  const f = scene.textures.getFrame(key, frame);
  if (!f) return null;
  const src = f.source.image as CanvasImageSource;
  const w = f.cutWidth;
  const h = f.cutHeight;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  if (!ctx) return null;
  ctx.drawImage(src, f.cutX, f.cutY, w, h, 0, 0, w, h);
  return { w, h, data: new Uint8ClampedArray(ctx.getImageData(0, 0, w, h).data) };
}

function addTexture(scene: Phaser.Scene, key: string, w: number, h: number, data: Uint8ClampedArray<ArrayBuffer>): void {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) return;
  ctx.putImageData(new ImageData(data, w, h), 0, 0);
  scene.textures.addCanvas(key, c);
}

/** 整数哈希成 0~1（同一格每次一样） */
function hash01(x: number, y: number, seed: number): number {
  let h = (x * 374761393 + y * 668265263 + seed * 1442695041) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

/**
 * 从边上往里一格格吃掉（液体变干、痕迹淡掉）：每个不透明的格按「离透明的地方多远」（越靠边越先没）掺一点噪声（noise 0~1，边才是参差的）排先后，
 * 第 i 张（0 起）吃掉 (i + 1) / (steps + 1)。返回 steps 张贴图的编号；源图不在 = 空数组
 */
export function erodeSteps(scene: Phaser.Scene, key: string, frame: number, steps: number, noise: number, seed: number): string[] {
  const keys = Array.from({ length: steps }, (_, i) => `${key}#erode${frame}_${i}_${steps}_${Math.round(noise * 100)}_${seed}`);
  if (keys.every((k) => scene.textures.exists(k))) return keys;
  const px = framePixels(scene, key, frame);
  if (!px) return [];
  const { w, h, data } = px;
  // 离透明多远（两遍 chamfer 距离，横竖 1、斜 1.4）
  const INF = 1e9;
  const dist = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) dist[i] = data[i * 4 + 3] > 0 ? INF : 0;
  const at = (x: number, y: number): number => (x < 0 || y < 0 || x >= w || y >= h ? 0 : dist[y * w + x]);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      if (dist[i] === 0) continue;
      dist[i] = Math.min(dist[i], at(x - 1, y) + 1, at(x, y - 1) + 1, at(x - 1, y - 1) + 1.4, at(x + 1, y - 1) + 1.4);
    }
  }
  let maxD = 1;
  for (let y = h - 1; y >= 0; y--) {
    for (let x = w - 1; x >= 0; x--) {
      const i = y * w + x;
      if (dist[i] === 0) continue;
      dist[i] = Math.min(dist[i], at(x + 1, y) + 1, at(x, y + 1) + 1, at(x + 1, y + 1) + 1.4, at(x - 1, y + 1) + 1.4);
      if (dist[i] > maxD) maxD = dist[i];
    }
  }
  const score = new Float32Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      score[i] = (dist[i] / maxD) * (1 - noise) + hash01(x, y, seed) * noise;
    }
  }
  for (let s = 0; s < steps; s++) {
    const cut = (s + 1) / (steps + 1);
    const out = new Uint8ClampedArray(data);
    for (let i = 0; i < w * h; i++) if (out[i * 4 + 3] > 0 && score[i] <= cut) out[i * 4 + 3] = 0;
    if (!scene.textures.exists(keys[s])) addTexture(scene, keys[s], w, h, out);
  }
  return keys;
}

/**
 * 缝里的铁水变凉（铁人砸地，SLAM_CRACK）：palette = 这层图用的几个颜色（从凉到热），每个像素按离 (cx, cy) 多远定什么时候开始凉——
 * 离中心 hotR 以内一直热到 hold 秒，往外越远越早（按距离的平方往前提，最外圈 0 秒就开始），开始以后每 stepSec 秒降一档，降到最凉那档以下就透明。
 * 不在色板里的颜色按最近的那档算。按 dt 一张算到全凉为止，返回 { keys, dt }（第 k 张 = 第 k × dt 秒的样子）；源图不在 = 空
 */
export function heatSteps(
  scene: Phaser.Scene,
  key: string,
  frame: number,
  palette: readonly number[],
  cx: number,
  cy: number,
  o: { hotR: number; hold: number; stepSec: number; dt: number },
): { keys: string[]; dt: number } {
  const n = palette.length;
  const count = Math.ceil((o.hold + n * o.stepSec) / o.dt) + 1;
  const tag = `${frame}_${Math.round(cx)}_${Math.round(cy)}_${Math.round(o.hold * 100)}`;
  const keys = Array.from({ length: count }, (_, i) => `${key}#heat${tag}_${i}`);
  if (keys.every((k) => scene.textures.exists(k))) return { keys, dt: o.dt };
  const px = framePixels(scene, key, frame);
  if (!px) return { keys: [], dt: o.dt };
  const { w, h, data } = px;
  const pr = palette.map((c) => [(c >> 16) & 0xff, (c >> 8) & 0xff, c & 0xff]);
  // 每个不透明像素：原来热到第几档、从第几秒开始凉
  const lvl = new Int8Array(w * h).fill(-1);
  const t0 = new Float32Array(w * h);
  let rMax = o.hotR + 1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (data[(y * w + x) * 4 + 3] > 0) rMax = Math.max(rMax, Math.hypot(x + 0.5 - cx, y + 0.5 - cy));
    }
  }
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      const q = i * 4;
      if (data[q + 3] === 0) continue;
      let best = 0;
      let bd = Infinity;
      for (let k = 0; k < n; k++) {
        const d = (data[q] - pr[k][0]) ** 2 + (data[q + 1] - pr[k][1]) ** 2 + (data[q + 2] - pr[k][2]) ** 2;
        if (d < bd) {
          bd = d;
          best = k;
        }
      }
      lvl[i] = best;
      const d = Math.hypot(x + 0.5 - cx, y + 0.5 - cy);
      // 往外越远越早开始凉，按平方下降：一半半径以外的细缝砸完不到一秒就开始凉
      t0[i] = d <= o.hotR ? o.hold : o.hold * Math.max(0, 1 - (d - o.hotR) / Math.max(1, rMax - o.hotR)) ** 2;
    }
  }
  for (let s = 0; s < count; s++) {
    if (scene.textures.exists(keys[s])) continue;
    const t = s * o.dt;
    const out = new Uint8ClampedArray(data);
    for (let i = 0; i < w * h; i++) {
      if (lvl[i] < 0) continue;
      const cooled = t < t0[i] ? 0 : 1 + Math.floor((t - t0[i]) / o.stepSec);
      const L = lvl[i] - cooled;
      const q = i * 4;
      if (L < 0) {
        out[q + 3] = 0;
        continue;
      }
      out[q] = pr[L][0];
      out[q + 1] = pr[L][1];
      out[q + 2] = pr[L][2];
    }
    addTexture(scene, keys[s], w, h, out);
  }
  return { keys, dt: o.dt };
}

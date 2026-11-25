// 爆炸坑、物件接地影子的对照图（不开游戏就能看画法）。用法：
//   npx esbuild tools/preview-ground.ts --bundle --platform=node --outfile=<临时目录>/preview-ground.cjs
//   node <临时目录>/preview-ground.cjs <输出.ppm>
// 第 1 行：6 个种子的过热爆炸坑（一样大，看每次是不是不一样）；第 2 行：同一个坑消失的几步 + 发红的裂缝；第 3 行：几种宽度的接地影子；
// 第 4 行：被炸飞的怪落地扬起的土，左边 5 格是一团土的 5 帧（往右滑），最右是精英那么大的第 3 帧。放大 3 倍
import { writeFileSync } from 'node:fs';
import { OVERHEAT } from '../src/data/balance';
import { FEEL } from '../src/data/feel';
import { PIXEL, PROPS } from '../src/data/pixel';
import { craterGlowRuns, craterRuns, dustRuns, groundingRuns } from '../src/rules/groundMarks';
import type { PixelRun } from '../src/rules/pixelNoise';

const out = process.argv[2] ?? 'preview-ground.ppm';
const ZOOM = 3;
const CELL = 170;
const COLS = 6;
const ROWS = 4;
const W = CELL * COLS * ZOOM;
const H = CELL * ROWS * ZOOM;
const buf = Buffer.alloc(W * H * 3);
// 地面：棕色石板，带深色缝，像游戏里那样
for (let y = 0; y < H / ZOOM; y++) for (let x = 0; x < W / ZOOM; x++) {
  const seam = (x % 23 === 0) || (y % 17 === 0);
  const c = seam ? [0x2c, 0x20, 0x16] : [0x5a, 0x40, 0x2c];
  for (let dy = 0; dy < ZOOM; dy++) for (let dx = 0; dx < ZOOM; dx++) {
    const o = ((y * ZOOM + dy) * W + x * ZOOM + dx) * 3;
    buf[o] = c[0]; buf[o + 1] = c[1]; buf[o + 2] = c[2];
  }
}
const blend = (ax: number, ay: number, c: number, a: number): void => {
  for (let dy = 0; dy < ZOOM; dy++) for (let dx = 0; dx < ZOOM; dx++) {
    const x = ax * ZOOM + dx; const y = ay * ZOOM + dy;
    if (x < 0 || y < 0 || x >= W || y >= H) continue;
    const o = (y * W + x) * 3;
    buf[o] = Math.round(buf[o] * (1 - a) + ((c >> 16) & 255) * a);
    buf[o + 1] = Math.round(buf[o + 1] * (1 - a) + ((c >> 8) & 255) * a);
    buf[o + 2] = Math.round(buf[o + 2] * (1 - a) + (c & 255) * a);
  }
};
const draw = (runs: PixelRun[], cx: number, cy: number, color: (t: number) => [number, number]): void => {
  for (const r of runs) { const [c, a] = color(r.tone); for (let i = 0; i < r.len; i++) blend(cx + r.x + i, cy + r.y, c, a); }
};
const SC = FEEL.overheatFx.scorch;
const R = (OVERHEAT.radius / PIXEL.scale) * SC.rMul;
for (let i = 0; i < 6; i++) {
  draw(craterRuns(R, 11 + i * 7, 0, SC.look), i * CELL + CELL / 2, CELL / 2, (t) => [SC.tones[t], 1]);
}
for (let i = 0; i < 6; i++) {
  const cx = i * CELL + CELL / 2;
  const cy = CELL + CELL / 2;
  draw(craterRuns(R, 25, [0, 0, 0.3, 0.55, 0.8, 0.95][i], SC.look), cx, cy, (t) => [SC.tones[t], 1]);
  if (i < 3) draw(craterGlowRuns(R, 25, [0, 0.4, 0.8][i], SC.look), cx, cy, (t) => [SC.glow.tones[t], 1]);
}
const G = PROPS.grounding;
[20, 21, 25, 32, 40, 60].forEach((w, i) => {
  const cx = i * CELL + CELL / 2;
  const cy = 2 * CELL + CELL / 2;
  draw(groundingRuns(w, 3 + i, G.look), cx, cy, (t) => [G.colors[t][0], G.colors[t][1]]);
  // 物件的大概位置（底边在 cy）
  for (let y = -Math.round(w * 1.1); y < 0; y++) for (let x = -Math.floor(w / 2); x < Math.ceil(w / 2); x++) blend(cx + x, cy + y, 0x8a5a30, 1);
});
const LD = FEEL.landDust;
for (let i = 0; i < 6; i++) {
  const cx = i * CELL + CELL / 2;
  const cy = 3 * CELL + CELL / 2;
  const r = ((i < 5 ? 16 : 40) * LD.rMul) / PIXEL.scale;
  draw(dustRuns(r, 0, 9, i < 5 ? i : 2, LD.look), cx, cy, (t) => [LD.tones[t], 1]);
}
writeFileSync(out, Buffer.concat([Buffer.from(`P6\n${W} ${H}\n255\n`), buf]));
console.log(out, W, H);

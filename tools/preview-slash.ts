// 把刀光每一帧画成一张对照图（不开游戏就能看画法）。用法：
//   npx esbuild tools/preview-slash.ts --bundle --platform=node --outfile=<临时目录>/preview-slash.cjs
//   node <临时目录>/preview-slash.cjs <输出.ppm>
// 每行一个档位（用那一档真实的攻击范围），每列一帧，放大 4 倍。
import { writeFileSync } from 'node:fs';
import { GEARS } from '../src/data/balance';
import { FEEL } from '../src/data/feel';
import { slashRuns, type SlashSpec } from '../src/rules/slashRaster';

const out = process.argv[2] ?? 'preview-slash.ppm';
const SL = FEEL.slash;
const DEG = Math.PI / 180;
const ZOOM = 4;
const CELL = 150; // 美术像素
const frames = SL.look.frames.length;
const rows = GEARS.length + 1;
const W = CELL * frames * ZOOM;
const H = CELL * rows * ZOOM;
const buf = Buffer.alloc(W * H * 3);
const BG = [0x3a, 0x2e, 0x22];
for (let i = 0; i < W * H; i++) { buf[i * 3] = BG[0]; buf[i * 3 + 1] = BG[1]; buf[i * 3 + 2] = BG[2]; }
const put = (ax: number, ay: number, c: number): void => {
  for (let dy = 0; dy < ZOOM; dy++) for (let dx = 0; dx < ZOOM; dx++) {
    const x = ax * ZOOM + dx; const y = ay * ZOOM + dy;
    if (x < 0 || y < 0 || x >= W || y >= H) continue;
    const o = (y * W + x) * 3;
    buf[o] = (c >> 16) & 255; buf[o + 1] = (c >> 8) & 255; buf[o + 2] = c & 255;
  }
};
for (let row = 0; row < rows; row++) {
  const wave = row === GEARS.length;
  const gi = Math.min(row, GEARS.length - 1);
  const atk = GEARS[gi].attack;
  const thrust = atk.kind === 'thrust' || wave;
  const reach = (wave ? atk.radius * 1.6 : atk.radius) / 2;
  const spec: SlashSpec = {
    kind: thrust ? 'thrust' : 'arc', dir: thrust ? 0 : -20 * DEG, r: reach * SL.radiusMul, half: Math.min((atk.arcDeg / 2) * DEG, 80 * DEG),
    side: row % 2 === 0 ? 1 : -1, width: thrust ? (wave ? SL.waveWidth : SL.thrustWidth[Math.min(1, Math.max(0, gi - 3))]) / 2 : reach * SL.widthMul,
    start: SL.thrustStartPx / 2, seed: 7 + row * 13,
  };
  const tones = wave ? SL.waveTones : SL.tones[gi];
  for (let f = 0; f < frames; f++) {
    const cx = f * CELL + (thrust ? 12 : CELL / 2 - 10);
    const cy = row * CELL + CELL / 2;
    // 骑士大概的位置和大小（22 × 44 美术像素），给比例用
    for (let y = -30; y < 14; y++) for (let x = -11; x < 11; x++) put(cx + x, cy + y, 0x241c16);
    for (const r of slashRuns(spec, f, SL.look)) for (let i = 0; i < r.len; i++) put(cx + r.x + i, cy - SL.liftPx / 2 + r.y, tones[r.tone]);
  }
}
writeFileSync(out, Buffer.concat([Buffer.from(`P6\n${W} ${H}\n255\n`), buf]));
console.log(out, W, H);

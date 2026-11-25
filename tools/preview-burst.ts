// 把升档、过热爆炸、焦痕、烧地的每一帧画成一张对照图（不开游戏就能看画法）。用法：
//   npx esbuild tools/preview-burst.ts --bundle --platform=node --outfile=<临时目录>/preview-burst.cjs
//   node <临时目录>/preview-burst.cjs <输出.ppm>
// 第 1–5 行：1–5 档升档（冲击环 + 背后喷火，往右跑）；第 6 行：过热火球；第 7 行：过热冲击环；第 8 行：焦痕、余烬、烧地。放大 3 倍。
import { writeFileSync } from 'node:fs';
import { OVERHEAT } from '../src/data/balance';
import { FEEL } from '../src/data/feel';
import { PIXEL } from '../src/data/pixel';
import { blastRuns, emberPoints, emberRuns, groundFireRuns, ringRuns, scorchRuns, DARK_TONE } from '../src/rules/burstRaster';
import type { PixelRun } from '../src/rules/pixelNoise';
import { slashRuns } from '../src/rules/slashRaster';

const out = process.argv[2] ?? 'preview-burst.ppm';
const ZOOM = 3;
const CELL = 250;
const COLS = 12;
const ROWS = 8;
const W = CELL * COLS * ZOOM;
const H = CELL * ROWS * ZOOM;
const buf = Buffer.alloc(W * H * 3);
const BG = [0x2a, 0x22, 0x1c];
for (let i = 0; i < W * H; i++) { buf[i * 3] = BG[0]; buf[i * 3 + 1] = BG[1]; buf[i * 3 + 2] = BG[2]; }
const put = (ax: number, ay: number, c: number): void => {
  for (let dy = 0; dy < ZOOM; dy++) for (let dx = 0; dx < ZOOM; dx++) {
    const x = ax * ZOOM + dx; const y = ay * ZOOM + dy;
    if (x < 0 || y < 0 || x >= W || y >= H) continue;
    const o = (y * W + x) * 3;
    buf[o] = (c >> 16) & 255; buf[o + 1] = (c >> 8) & 255; buf[o + 2] = c & 255;
  }
};
const draw = (runs: PixelRun[], cx: number, cy: number, tones: readonly number[]): void => {
  for (const r of runs) for (let i = 0; i < r.len; i++) put(cx + r.x + i, cy + r.y, tones[Math.min(tones.length - 1, r.tone)]);
};
const knight = (cx: number, cy: number): void => { for (let y = -30; y < 0; y++) for (let x = -8; x < 8; x++) put(cx + x, cy + y, 0x14100c); };
const S = PIXEL.scale;

// 升档
const U = FEEL.upshiftFx;
for (let g = 1; g <= 5; g++) {
  const tones = FEEL.slash.tones[g - 1];
  const ringR = U.ring.rBase + U.ring.rPerGear * g;
  const len = U.jet.lenBase + U.jet.lenPerGear * g;
  const n = Math.max(U.ring.look.frames.length, U.jet.look.frames.length);
  for (let f = 0; f < n; f++) {
    const cx = f * CELL + CELL / 2 + 20;
    const cy = (g - 1) * CELL + CELL / 2;
    knight(cx, cy + 4);
    if (f < U.ring.look.frames.length) draw(ringRuns({ r: ringR, seed: 3 + g }, f, U.ring.look), cx, cy, tones);
    if (f < U.jet.look.frames.length) {
      draw(slashRuns({ kind: 'thrust', dir: Math.PI, r: U.jet.start + len, half: 0, side: 1, width: U.jet.widthBase + U.jet.widthPerGear * g, start: U.jet.start, seed: 9 + g }, f, U.jet.look), cx, cy - 6, tones);
    }
    if (g === 5 && f >= U.top.delay / 2) {
      const tf = f - Math.round(U.top.delay / 2);
      if (tf < U.ring.look.frames.length) draw(ringRuns({ r: ringR * U.top.scale, seed: 99 }, tf, U.ring.look), cx, cy, tones);
    }
  }
}

// 过热：伤害半径 230 屏幕像素 = 115 美术像素；格子放不下整圈，火球按真实大小、冲击环按真实大小画在两行（会被裁掉一部分）
const O = FEEL.overheatFx;
const R = OVERHEAT.radius / S;
const blastR = R * O.blast.rMul;
for (let f = 0; f < O.blast.look.frames.length; f++) {
  const cx = f * CELL + CELL / 2;
  const cy = 5 * CELL + CELL / 2 + 20;
  draw(blastRuns({ r: blastR, seed: 5 }, f, O.blast.look), cx, cy, O.blast.tones);
  void DARK_TONE;
}
for (let f = 0; f < O.ring.look.frames.length; f++) {
  const cx = f * CELL * 2 + CELL;
  const cy = 6 * CELL + CELL / 2;
  draw(ringRuns({ r: Math.min(R, CELL / 2 - 2), seed: 6 }, f, O.ring.look), cx, cy, O.ring.tones);
}
// 焦痕 + 余烬、烧地
const scR = R * O.scorch.rMul;
const embers = emberPoints({ r: R * O.embers.rMul, seed: 8 }, O.embers.count, 1);
for (let i = 0; i < 4; i++) {
  const cx = i * CELL + CELL / 2;
  const cy = 7 * CELL + CELL / 2;
  draw(scorchRuns({ r: scR, seed: 8 }, [0, 0, 0.4, 0.8][i], O.scorch.look), cx, cy, O.scorch.tones);
  draw(emberRuns(embers, [0, 0.3, 0.6, 0.9][i]), cx, cy, O.embers.tones);
}
const GF = FEEL.groundFire;
for (let i = 0; i < 6; i++) {
  const cx = (6 + i) * CELL + CELL / 2;
  const cy = 7 * CELL + CELL / 2;
  draw(groundFireRuns({ r: (OVERHEAT.radius * OVERHEAT.burnRadiusFrac) / S, seed: 4 }, i * 2, i >= 5 ? 0.6 : 0, GF.look), cx, cy, GF.tones);
}
writeFileSync(out, Buffer.concat([Buffer.from(`P6\n${W} ${H}\n255\n`), buf]));
console.log(out, W, H);

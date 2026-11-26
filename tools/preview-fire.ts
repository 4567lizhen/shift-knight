// 把档位表顶上的火（原来的 PixelFire 和新的 NoiseFire）按档位、逐帧画成对照图（不开游戏就能看）。用法：
//   npx esbuild tools/preview-fire.ts --bundle --platform=node --outfile=<临时目录>/preview-fire.cjs
//   node <临时目录>/preview-fire.cjs <输出.ppm> [old|new]
// 每行一个档位（3、4、5 档），每列一帧（隔 2 步取一帧），放大 4 倍，暗底。
import { writeFileSync } from 'node:fs';
import { UI } from '../src/data/hud';
import { FEEL } from '../src/data/feel';
import { PixelFire, fireTone } from '../src/rules/pixelFire';
import { NoiseFire } from '../src/rules/noiseFire';

const out = process.argv[2] ?? 'preview-fire.ppm';
const which = process.argv[3] ?? 'new';
const FI = UI.gauge.fire;
const ZOOM = 4;
const COLS = 10;
const gears = [2, 3, 4];
const CW = FI.w + 4;
const CH = FI.h + 4;
const W = CW * COLS * ZOOM;
const H = CH * gears.length * ZOOM;
const buf = Buffer.alloc(W * H * 3);
for (let i = 0; i < W * H; i++) { buf[i * 3] = 0x22; buf[i * 3 + 1] = 0x1a; buf[i * 3 + 2] = 0x18; }
const put = (ax: number, ay: number, c: number): void => {
  for (let dy = 0; dy < ZOOM; dy++) for (let dx = 0; dx < ZOOM; dx++) {
    const x = ax * ZOOM + dx; const y = ay * ZOOM + dy;
    if (x < 0 || y < 0 || x >= W || y >= H) continue;
    const o = (y * W + x) * 3;
    buf[o] = (c >> 16) & 255; buf[o + 1] = (c >> 8) & 255; buf[o + 2] = c & 255;
  }
};
gears.forEach((gi, row) => {
  const fire = which === 'old' ? new PixelFire(FI.w, FI.h, 7) : new NoiseFire(FI.w, FI.h, 7);
  for (let i = 0; i < 40; i++) fire.step(FI.source[gi], FI.sourceWidth[gi], FI.decay[gi], FI.taper);
  const tones = FEEL.slash.tones[Math.min(FEEL.slash.tones.length - 1, gi + 1)];
  for (let col = 0; col < COLS; col++) {
    for (let i = 0; i < 2; i++) fire.step(FI.source[gi], FI.sourceWidth[gi], FI.decay[gi], FI.taper);
    for (let y = 0; y < FI.h; y++) for (let x = 0; x < FI.w; x++) {
      const tone = fireTone(fire.at(x, y), FI.levels);
      if (tone >= 0) put(col * CW + 2 + x, row * CH + 2 + y, tones[Math.min(tones.length - 1, tone)]);
    }
  }
});
writeFileSync(out, Buffer.concat([Buffer.from(`P6\n${W} ${H}\n255\n`), buf]));

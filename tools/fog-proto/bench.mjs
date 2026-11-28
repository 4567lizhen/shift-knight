// 测速：每帧 = 1 个骑士 + 200 只怪搅动 + 镜头挪一格 + 刷新 base + 解一步。报中位数 / 95 分位 / 最慢。
import { FogFluid, makeNoise, fillBase } from './fogfluid.mjs';

const noise = makeNoise(128, 7);
const cases = [
  { name: '每格 4 美术像素（8 屏幕像素）', w: 176, h: 106 },
  { name: '每格 5 美术像素（10 屏幕像素）', w: 144, h: 88 },
  { name: '每格 6 美术像素（12 屏幕像素）', w: 123, h: 76 },
  { name: '每格 8 美术像素（16 屏幕像素）', w: 96, h: 61 },
];
const out = [];
for (const c of cases) {
  for (const iters of [6, 10, 20]) {
    for (const vort of [0, 6]) {
      const f = new FogFluid(c.w, c.h, { iters, vort });
      let seed = 1;
      const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
      const mobs = Array.from({ length: 200 }, () => ({ x: rnd() * c.w, y: rnd() * c.h, vx: rnd() * 8 - 4, vy: rnd() * 8 - 4 }));
      const dt = 1 / 60;
      const times = [];
      for (let n = 0; n < 1500; n++) {
        const t0 = performance.now();
        if (n % 2 === 0) f.shift(1, 0);
        fillBase(f, noise, 128, n * 0.5, n * 0.02, 0.35, 0.75);
        f.dragAlong(c.w / 2, c.h / 2, 3, 35, 0, 0.6);
        f.clear(c.w / 2, c.h / 2, 3, 0.2);
        for (const m of mobs) {
          m.x += m.vx * dt;
          m.y += m.vy * dt;
          if (m.x < 2 || m.x > c.w - 3) m.vx = -m.vx;
          if (m.y < 2 || m.y > c.h - 3) m.vy = -m.vy;
          f.dragAlong(m.x, m.y, 1.6, m.vx, m.vy, 0.35);
        }
        if (n % 90 === 0) {
          f.burst(rnd() * c.w, rnd() * c.h, 12, 40);
          f.clear(c.w / 2, c.h / 2, 12, 0.9);
        }
        f.step(dt);
        const t1 = performance.now();
        if (n >= 300) times.push(t1 - t0);
      }
      times.sort((a, b) => a - b);
      const med = times[times.length >> 1];
      const p95 = times[Math.floor(times.length * 0.95)];
      out.push({ grid: `${c.w}×${c.h}`, cells: c.w * c.h, name: c.name, iters, vort, med: +med.toFixed(3), p95: +p95.toFixed(3), max: +times[times.length - 1].toFixed(3), sum: f.d.reduce((a, b) => a + b, 0).toFixed(1) });
    }
  }
}
console.log(JSON.stringify(out));

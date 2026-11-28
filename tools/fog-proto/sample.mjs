// 离线小样：按一个固定剧本跑流体雾，把每一帧的浓淡存下来，交给 render.py 画成像素图。
// 画面 480×270 美术像素；网格每格 CELL 个美术像素，四边各多 MARGIN 格。
import fs from 'node:fs';
import { FogFluid, makeNoise, fillBase } from './fogfluid.mjs';

const CELL = Number(process.argv[2] ?? 4);
const OUT = process.argv[3] ?? 'frames';
const VW = 480;
const VH = 270;
const MARGIN = 8;
const W = Math.ceil(VW / CELL) + MARGIN * 2;
const H = Math.ceil(VH / CELL) + MARGIN * 2;
const FPS = 60;
const SECONDS = 7.2;
const P = { iters: 10, drag: 1.4, regen: 0.22, vort: 5, srcDecay: 7, kKnight: 0.7, clearRate: 9, clearR: 1.15, bodyR: 13, lo: 0.3, hi: 0.72, kRat: 0.5, slashV: 150, slashClear: 0.5, boomRate: 90, boomClear: 0.8, inrush: 0.3, ...JSON.parse(process.argv[4] ?? '{}') };
const f = new FogFluid(W, H, { iters: P.iters, drag: P.drag, regen: P.regen, vort: P.vort, srcDecay: P.srcDecay });
const noise = makeNoise(128, 11);
const toCell = (px) => px / CELL + MARGIN;

// 剧本（美术像素 / 秒）：骑士从左往右跑（3 档 140）→ 刹停 → 横扫一刀 → 过热爆炸 → 雾慢慢流回来
const knight = { x: 50, y: 150, vx: 140, vy: 0 };
const rats = [
  { x: 470, y: 60, alive: true },
  { x: 500, y: 200, alive: true },
  { x: 380, y: 290, alive: true },
  { x: 120, y: -20, alive: true },
  { x: 520, y: 130, alive: true },
];
const RAT_SPEED = 52;
const T_STOP = 1.9;
const T_SLASH = 2.75;
const T_BOOM = 3.7;
const events = [];
const frames = [];
const dens = [];
const dt = 1 / FPS;
fillBase(f, noise, 128, 0, 0, P.lo, P.hi);
f.d.set(f.base);
for (let n = 0; n < Math.round(SECONDS * FPS); n++) {
  const t = n * dt;
  // 雾的原始浓淡慢慢飘
  fillBase(f, noise, 128, t * 1.1, t * 0.35, P.lo, P.hi);
  // 骑士
  if (t >= T_STOP) {
    knight.vx *= Math.exp(-5 * dt);
    if (knight.vx < 2) knight.vx = 0;
  }
  knight.x += knight.vx * dt;
  const sp = Math.hypot(knight.vx, knight.vy);
  const kx = toCell(knight.x);
  const ky = toCell(knight.y);
  const kr = P.bodyR / CELL;
  f.dragAlong(kx, ky, kr, knight.vx / CELL, knight.vy / CELL, P.kKnight);
  if (sp > 5) f.clear(kx, ky, kr * P.clearR, 1 - Math.exp(-(sp / 140) * P.clearRate * dt));
  // 老鼠朝骑士走
  for (const r of rats) {
    if (!r.alive) continue;
    const dx = knight.x - r.x;
    const dy = knight.y - r.y;
    const d = Math.hypot(dx, dy) || 1;
    if (d > 26) {
      r.vx = (dx / d) * RAT_SPEED;
      r.vy = (dy / d) * RAT_SPEED;
      r.x += r.vx * dt;
      r.y += r.vy * dt;
      f.dragAlong(toCell(r.x), toCell(r.y), 7 / CELL, r.vx / CELL, r.vy / CELL, P.kRat);
      f.clear(toCell(r.x), toCell(r.y), 7 / CELL, 1 - Math.exp(-3 * dt));
    } else {
      r.vx = 0;
      r.vy = 0;
    }
  }
  // 横扫：身前 150° 的扇形里，雾被往外扫（分三帧扫完）
  const nSlash = Math.round(T_SLASH * FPS);
  if (n >= nSlash && n < nSlash + 3) {
    const k = n - nSlash;
    const R = 58;
    for (let a = -75 + k * 50; a <= -75 + k * 50 + 50; a += 12) {
      const rad = (a * Math.PI) / 180;
      for (const rr of [0.45, 0.8]) {
        const px = knight.x + Math.cos(rad) * R * rr;
        const py = knight.y + Math.sin(rad) * R * rr * 0.8;
        f.impulse(toCell(px), toCell(py), 12 / CELL, (Math.cos(rad) * P.slashV) / CELL, (Math.sin(rad) * P.slashV) / CELL);
        f.clear(toCell(px), toCell(py), 13 / CELL, P.slashClear);
      }
    }
    if (k === 0) events.push({ t, kind: 'slash' });
  }
  // 过热爆炸：中间直接吹空，外圈往外推
  if (n === Math.round(T_BOOM * FPS)) {
    const R = 115;
    f.clear(kx, ky, (R * P.boomClear) / CELL, 1);
    f.burst(kx, ky, (R * 0.45) / CELL, P.boomRate);
    // 圈边不那么圆：一圈上随机几股强弱不一的气流
    let sd = 12345;
    const rnd = () => ((sd = (sd * 1664525 + 1013904223) >>> 0) / 4294967296);
    for (let a = 0; a < 14; a++) {
      const rad = (a / 14) * Math.PI * 2 + rnd() * 0.3;
      const m = (60 + rnd() * 160) / CELL;
      const rr = R * (0.55 + rnd() * 0.25);
      f.impulse(toCell(knight.x + Math.cos(rad) * rr), toCell(knight.y + Math.sin(rad) * rr), 14 / CELL, Math.cos(rad) * m, Math.sin(rad) * m);
    }
    for (const r of rats) if (Math.hypot(r.x - knight.x, r.y - knight.y) < R) r.alive = false;
    events.push({ t, kind: 'boom' });
  }
  // 爆炸过后空气往回吸一下：雾打着旋流回来
  if (n === Math.round((T_BOOM + 0.45) * FPS)) f.burst(kx, ky, 70 / CELL, -P.boomRate * P.inrush);
  f.step(dt);
  // 每秒存 30 帧（裁掉四边多出来的格子）
  if (n % 2 === 0) {
    const vw = W - MARGIN * 2;
    const vh = H - MARGIN * 2;
    const a = new Float32Array(vw * vh * 3);
    for (let y = 0; y < vh; y++) {
      for (let x = 0; x < vw; x++) {
        const i = (y + MARGIN) * W + x + MARGIN;
        const o = (y * vw + x) * 3;
        a[o] = f.d[i];
        a[o + 1] = f.u[i];
        a[o + 2] = f.v[i];
      }
    }
    dens.push(Buffer.from(a.buffer));
    frames.push({
      t: +t.toFixed(3),
      knight: { x: +knight.x.toFixed(1), y: knight.y, speed: +sp.toFixed(1) },
      rats: rats.map((r) => ({ x: +r.x.toFixed(1), y: +r.y.toFixed(1), alive: r.alive, vx: r.vx ?? 0 })),
      boom: t >= T_BOOM ? +(t - T_BOOM).toFixed(3) : -1,
      slash: t >= T_SLASH ? +(t - T_SLASH).toFixed(3) : -1,
    });
  }
}
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(`${OUT}/dens.bin`, Buffer.concat(dens));
fs.writeFileSync(`${OUT}/meta.json`, JSON.stringify({ cell: CELL, vw: W - MARGIN * 2, vh: H - MARGIN * 2, VW, VH, fps: 30, frames, events }));
console.log('frames', frames.length, 'grid', W, H, 'cell', CELL);

import type Phaser from 'phaser';
import { PIXEL } from '../data/pixel';

/**
 * 代码画的小件（灯、表针、引线）按美术像素一格格涂。坐标都是美术像素；圆心按像素的角算（第 x 格占 [x, x+1)），
 * 所以偶数宽的东西圆心落在两格中间（x.0），奇数宽的落在格子正中（x.5）。升级卡、暂停、结算共用。
 */

export const mixColor = (a: number, b: number, k: number): number => {
  const ar = (a >> 16) & 255;
  const ag = (a >> 8) & 255;
  const ab = a & 255;
  const br = (b >> 16) & 255;
  const bg = (b >> 8) & 255;
  const bb = b & 255;
  return (Math.round(ar + (br - ar) * k) << 16) | (Math.round(ag + (bg - ag) * k) << 8) | Math.round(ab + (bb - ab) * k);
};

/** 第 (x, y) 格涂一个美术像素 */
export function dot(g: Phaser.GameObjects.Graphics, x: number, y: number, color: number, alpha = 1): void {
  const s = PIXEL.scale;
  g.fillStyle(color, alpha).fillRect(Math.floor(x) * s, Math.floor(y) * s, s, s);
}

/** 实心圆：格子中心落在圆里就涂；color 拿到格子中心离圆心的 (dx, dy)，返回 null 不涂 */
export function disc(g: Phaser.GameObjects.Graphics, cx: number, cy: number, r: number, color: (dx: number, dy: number) => number | null): void {
  for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++) {
    for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) {
      const dx = x + 0.5 - cx;
      const dy = y + 0.5 - cy;
      if (dx * dx + dy * dy > r * r + 0.01) continue;
      const c = color(dx, dy);
      if (c !== null) dot(g, x, y, c);
    }
  }
}

/** 一颗等级灯：外圈黑灯座（ring = true 时），里面亮 / 灭；亮的左上一点高光、右下压暗 */
export function lamp(g: Phaser.GameObjects.Graphics, cx: number, cy: number, r: number, body: number, lit: boolean, ring = true): void {
  if (ring) disc(g, cx, cy, r + 1, () => 0x0c080a);
  disc(g, cx, cy, r, (dx, dy) => {
    if (lit && dx < -0.4 && dy < -0.4 && dx + dy > -2.2) return mixColor(body, 0xffffff, 0.6);
    if (dx + dy > r * 0.7) return mixColor(body, 0x000000, 0.35);
    return body;
  });
}

/** 一条直线（按格子走，每格涂一个），返回涂过的格子 */
export function line(g: Phaser.GameObjects.Graphics, x0: number, y0: number, x1: number, y1: number, color: number): [number, number][] {
  const out: [number, number][] = [];
  const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), 1);
  let px = NaN;
  let py = NaN;
  for (let i = 0; i <= n; i++) {
    const x = Math.floor(x0 + ((x1 - x0) * i) / n);
    const y = Math.floor(y0 + ((y1 - y0) * i) / n);
    if (x === px && y === py) continue;
    px = x;
    py = y;
    dot(g, x, y, color);
    out.push([x, y]);
  }
  return out;
}

/** 表针：从轴心 (px, py) 朝 deg 度（0 朝右、90 朝下）画 len 格，末两格换 tip 色；轴心一颗 2×2 的黄铜钉 */
export function needle(g: Phaser.GameObjects.Graphics, px: number, py: number, len: number, deg: number, color: number, tip: number, cap: number): void {
  const r = (deg * Math.PI) / 180;
  const seen = new Set<number>();
  for (let k = 0; k <= len; k += 0.4) {
    const x = Math.floor(px + Math.cos(r) * k);
    const y = Math.floor(py + Math.sin(r) * k);
    const key = y * 4096 + x;
    if (seen.has(key)) continue;
    seen.add(key);
    dot(g, x, y, k > len - 2 ? tip : color);
  }
  disc(g, px, py, 1.6, (dx, dy) => (Math.abs(dx) < 1 && Math.abs(dy) < 1 ? cap : color));
}

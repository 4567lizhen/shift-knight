import { describe, expect, it } from 'vitest';
import { maskAt, poolsFromMask, type AlphaMask } from '../src/rules/acid';

/** 40×40 的图（每格 2 世界像素，左上角在世界 (100, 200)），在里面填几个矩形 */
function mask(rects: [number, number, number, number][]): AlphaMask {
  const w = 40;
  const h = 40;
  const data = new Uint8Array(w * h);
  for (const [x0, y0, x1, y1] of rects) {
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) data[y * w + x] = 255;
  }
  return { w, h, data, x0: 100, y0: 200, scale: 2 };
}

describe('poolsFromMask：按液体图找出一摊摊液体', () => {
  it('两块分开的液体是两摊，中心在各自的正中', () => {
    const m = mask([[2, 2, 10, 8], [20, 24, 36, 32]]);
    const pools = poolsFromMask(m, 2, 2);
    expect(pools).toHaveLength(2);
    const [a, b] = pools;
    // 第一块图像素 x 2..10、y 2..8 → 世界 x 104..120、y 204..216
    expect(a.x).toBeCloseTo(112, 5);
    expect(a.y).toBeCloseTo(210, 5);
    expect(b.x).toBeCloseTo(100 + 28 * 2, 5);
    expect(b.y).toBeCloseTo(200 + 28 * 2, 5);
  });

  it('外接圆包得住整摊液体，外框椭圆就是外框', () => {
    const m = mask([[4, 6, 30, 14]]);
    const [p] = poolsFromMask(m, 2, 1);
    for (let y = 0; y < m.h; y++) {
      for (let x = 0; x < m.w; x++) {
        const wx = m.x0 + (x + 0.5) * m.scale;
        const wy = m.y0 + (y + 0.5) * m.scale;
        if (maskAt(m, wx, wy)) expect(Math.hypot(wx - p.x, wy - p.y)).toBeLessThanOrEqual(p.reach);
      }
    }
    const [blob] = p.blobs;
    expect(blob.x - blob.rx).toBeCloseTo(100 + 4 * 2, 5);
    expect(blob.x + blob.rx).toBeCloseTo(100 + 30 * 2, 5);
    expect(blob.y - blob.ry).toBeCloseTo(200 + 6 * 2, 5);
    expect(blob.y + blob.ry).toBeCloseTo(200 + 14 * 2, 5);
  });

  it('斜着挨在一起也算同一摊（8 连通）', () => {
    const m = mask([[2, 2, 6, 6], [6, 6, 10, 10]]);
    expect(poolsFromMask(m, 2, 1)).toHaveLength(1);
  });

  it('太小的碎点不算一摊；没有液体就是空的', () => {
    const m = mask([[2, 2, 12, 12], [30, 30, 32, 32]]);
    // 小块只有 1 个取样点
    expect(poolsFromMask(m, 2, 2)).toHaveLength(1);
    expect(poolsFromMask(m, 2, 1)).toHaveLength(2);
    expect(poolsFromMask(mask([]), 2, 1)).toHaveLength(0);
  });

  it('不透明度不到一半的像素不算液体（和 maskAt 一样）', () => {
    const m = mask([]);
    for (let y = 4; y < 12; y++) for (let x = 4; x < 12; x++) m.data[y * m.w + x] = 127;
    expect(poolsFromMask(m, 2, 1)).toHaveLength(0);
    for (let y = 4; y < 12; y++) for (let x = 4; x < 12; x++) m.data[y * m.w + x] = 128;
    expect(poolsFromMask(m, 2, 1)).toHaveLength(1);
  });
});

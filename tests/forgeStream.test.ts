import { describe, expect, it } from 'vitest';
import { streamHalf, streamSlices, type StreamCfg, type StreamRect } from '../src/rules/forgeStream';

const C: StreamCfg = { full: 10, thin: 4, lead: 48, taper: 110, nose: 6, wobble: 2, meander: 2, wobScale: 14, wobDrift: 1.2 };

describe('铁水往前流：细流在前、后面慢慢变宽', () => {
  it('头最窄，往后不变窄，taper 以外满宽，都落在 2 像素格子上', () => {
    expect(streamHalf(0, C)).toBe(2);
    let last = 0;
    for (let d = 0; d <= 140; d += 1) {
      const h = streamHalf(d, C);
      expect(h % 2).toBe(0);
      expect(h).toBeGreaterThanOrEqual(last);
      expect(h).toBeLessThanOrEqual(C.full);
      last = h;
    }
    expect(streamHalf(C.nose, C)).toBe(C.thin);
    // 细流先保持一段同样粗细，再变宽
    expect(streamHalf(C.lead - 1, C)).toBe(C.thin);
    expect(streamHalf((C.lead + C.taper) / 2, C)).toBeGreaterThan(C.thin);
    expect(streamHalf(C.taper, C)).toBe(C.full);
  });

  it('往右流的一段：头前面不画，切片首尾相接，离头远的满宽、靠头的窄，坐标都是偶数', () => {
    for (const t of [0, 0.37, 1.9]) {
      const out: StreamRect[] = [];
      const head = 150;
      const tip = streamSlices(out, 100, 200, 1, 0, 0, 200, 0, head, t, C);
      expect(tip).not.toBeNull();
      expect(tip!.x).toBeCloseTo(250);
      const maxX = Math.max(...out.map((r) => r.x1));
      expect(maxX).toBeLessThanOrEqual(100 + head);
      expect(maxX).toBeGreaterThan(100 + head - 4);
      for (const r of out) for (const v of [r.x0, r.y0, r.x1, r.y1]) expect(v % 2).toBe(0);
      // 从起点到头，沿路径每 2 像素都有铁水（没断开）
      for (let x = 100; x < maxX; x += 2) expect(out.some((r) => r.x0 <= x && r.x1 >= x + 2)).toBe(true);
      // 离头 taper 以外满宽；靠头最后一片窄（细流 + 起伏 + 晃动以内）
      expect(out.some((r) => r.x0 === 100 && r.y0 === 200 - C.full && r.y1 === 200 + C.full)).toBe(true);
      const last = out.filter((r) => r.x1 === maxX);
      for (const r of last) expect(r.y1 - r.y0).toBeLessThanOrEqual(2 * (C.thin + C.wobble + C.meander));
      // 都在渠里
      for (const r of out) {
        expect(r.y0).toBeGreaterThanOrEqual(200 - C.full);
        expect(r.y1).toBeLessThanOrEqual(200 + C.full);
      }
    }
  });

  it('头还没到这一段：什么都不画；头早就过去了：整段满宽一块', () => {
    const a: StreamRect[] = [];
    expect(streamSlices(a, 0, 0, 0, 1, 0, 64, 300, 280, 0, C)).toBeNull();
    expect(a.length).toBe(0);
    const b: StreamRect[] = [];
    expect(streamSlices(b, 0, 0, 0, -1, -10, 32, 0, 500, 0, C)).toBeNull();
    expect(b).toEqual([{ x0: -10, y0: -32, x1: 10, y1: 10 }]);
  });
});

import { describe, expect, it } from 'vitest';
import { lightFalloff, quantizeLight } from '../src/rules/lightBands';

describe('像素台阶光', () => {
  it('中心最亮、边上和外面是 0，往外不变亮', () => {
    expect(lightFalloff(0)).toBe(1);
    expect(lightFalloff(1)).toBe(0);
    expect(lightFalloff(1.5)).toBe(0);
    let prev = 2;
    for (let d = 0; d <= 1; d += 0.01) {
      const v = lightFalloff(d);
      expect(v).toBeLessThanOrEqual(prev + 1e-9);
      prev = v;
    }
  });

  it('只出 bands 档里的值：0、1/N … 1', () => {
    const N = 5;
    for (let f = 0; f <= 1; f += 0.013) {
      for (let y = 0; y < 4; y++) {
        for (let x = 0; x < 4; x++) {
          const q = quantizeLight(f, N, 0.7, x, y);
          expect(Math.abs(q * N - Math.round(q * N))).toBeLessThan(1e-9);
          expect(q).toBeGreaterThanOrEqual(0);
          expect(q).toBeLessThanOrEqual(1);
        }
      }
    }
  });

  it('dither 0 是硬台阶（四舍五入），抖点的 4×4 平均接近原亮度', () => {
    expect(quantizeLight(0.31, 5, 0, 0, 0)).toBeCloseTo(0.4);
    expect(quantizeLight(0.29, 5, 0, 3, 2)).toBeCloseTo(0.2);
    for (const f of [0.12, 0.33, 0.5, 0.77]) {
      let sum = 0;
      for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) sum += quantizeLight(f, 5, 1, x, y);
      expect(Math.abs(sum / 16 - f)).toBeLessThan(0.1);
    }
  });

  it('灯外面一格不亮（不会在光圈外撒出抖点）', () => {
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) expect(quantizeLight(lightFalloff(1.01), 5, 1, x, y)).toBe(0);
  });
});

import { describe, expect, it } from 'vitest';
import { eggReach, lightDirAngle, lightDirIndex, lightFalloff, quantizeLight, torchFlicker } from '../src/rules/lightBands';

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

describe('骑士的光：朝向蛋形 + 火把闪烁', () => {
  it('朝向那边照得最远、正后方最短、两侧居中', () => {
    const dir = Math.PI / 3;
    expect(eggReach(dir, dir, 1.4, 0.6)).toBeCloseTo(1.4);
    expect(eggReach(dir + Math.PI, dir, 1.4, 0.6)).toBeCloseTo(0.6);
    expect(eggReach(dir + Math.PI / 2, dir, 1.4, 0.6)).toBeCloseTo(1);
    expect(eggReach(dir - Math.PI / 2, dir, 1.4, 0.6)).toBeCloseTo(1);
  });

  it('朝向取整到 16 个方向，绕一圈回到 0', () => {
    expect(lightDirIndex(0, 16)).toBe(0);
    expect(lightDirIndex(Math.PI / 2, 16)).toBe(4);
    expect(lightDirIndex(-Math.PI / 2, 16)).toBe(12);
    expect(lightDirIndex(Math.PI * 2 - 0.01, 16)).toBe(0);
    for (let i = 0; i < 16; i++) expect(lightDirIndex(lightDirAngle(i, 16), 16)).toBe(i);
  });

  it('闪烁：同一时间结果一样；一步之内不变；亮度不超过 1、明暗差得出来；光圈会扩也会缩', () => {
    const F = { hz: 9, amount: 0.22, dipChance: 0.08, dip: 0.15, rStepAt: 0.35, jitterChance: 0.35 };
    expect(torchFlicker(3.21, F)).toEqual(torchFlicker(3.21, F));
    expect(torchFlicker(1.001, F)).toEqual(torchFlicker(1.1, F));
    const ks: number[] = [];
    const steps = new Set<number>();
    let jits = 0;
    for (let i = 0; i < 900; i++) {
      const r = torchFlicker(i / 9 + 0.01, F);
      ks.push(r.k);
      steps.add(r.rStep);
      if (r.jx || r.jy) jits++;
      expect(r.k).toBeGreaterThanOrEqual(1 - F.amount - F.dip - 1e-9);
      expect(r.k).toBeLessThanOrEqual(1 + 1e-9);
      expect(Math.abs(r.jx) + Math.abs(r.jy)).toBeLessThanOrEqual(1);
    }
    expect(Math.max(...ks) - Math.min(...ks)).toBeGreaterThan(0.2);
    expect([...steps].sort()).toEqual([-1, 0, 1]);
    expect(jits).toBeGreaterThan(150);
  });
});

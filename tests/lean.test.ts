import { describe, expect, it } from 'vitest';
import { leanStep, leanTarget } from '../src/rules/lean';
import { FEEL } from '../src/data/feel';

const C = FEEL.lean;

describe('骑士贴图倾斜', () => {
  it('往东跑往右（顺时针）前倾，往西跑往左倾，档位越高倾得越多', () => {
    expect(leanTarget(0, 0, 1, C)).toBeGreaterThan(0);
    expect(leanTarget(Math.PI, 0, 1, C)).toBeLessThan(0);
    expect(Math.abs(leanTarget(0, 0, 1, C))).toBeGreaterThan(Math.abs(leanTarget(0, 0, 0.2, C)));
  });

  it('朝北、朝南直跑不倾（前后倾在屏幕上看不出来）', () => {
    expect(Math.abs(leanTarget(-Math.PI / 2, 0, 1, C))).toBeLessThan(1e-9);
    expect(Math.abs(leanTarget(Math.PI / 2, 0, 1, C))).toBeLessThan(1e-9);
  });

  it('转弯往弯心倒：朝北往右转（顺时针）倒向右，朝南往右转倒向左', () => {
    expect(leanTarget(-Math.PI / 2, 4, 1, C)).toBeGreaterThan(0);
    expect(leanTarget(Math.PI / 2, 4, 1, C)).toBeLessThan(0);
    expect(leanTarget(-Math.PI / 2, -4, 1, C)).toBeLessThan(0);
  });

  it('不会超过上限', () => {
    expect(Math.abs(leanTarget(-Math.PI / 2, 100, 1, C))).toBeLessThanOrEqual(C.max + 1e-9);
    expect(Math.abs(leanTarget(0, 100, 1, C))).toBeLessThanOrEqual(C.max + 1e-9);
  });

  it('弹簧会冲过头再回到目标（重心晃一下）', () => {
    const s = { a: 0, v: 0 };
    let peak = 0;
    for (let i = 0; i < 120; i++) {
      leanStep(s, 0.1, 1 / 60, C);
      peak = Math.max(peak, s.a);
    }
    expect(peak).toBeGreaterThan(0.1);
    expect(Math.abs(s.a - 0.1)).toBeLessThan(0.005);
  });
});

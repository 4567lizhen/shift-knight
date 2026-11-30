import { describe, expect, it } from 'vitest';
import { bumpPeak, ringSpring } from '../src/rules/ringSpring';
import { UI } from '../src/data/hud';

const UP = UI.steerRing.shift.up;
const DOWN = UI.steerRing.shift.down;
const sample = (from: number, to: number, o: typeof UP | typeof DOWN): number[] =>
  Array.from({ length: 201 }, (_, i) => ringSpring(i / 200, from, to, o));

describe('方向圈换挡弹簧', () => {
  it('从换挡那一刻的大小开始，最后停在新一档的大小', () => {
    expect(ringSpring(0, 95, 120, UP)).toBeCloseTo(95, 5);
    expect(Math.abs(ringSpring(1, 95, 120, UP) - 120)).toBeLessThan(120 * 0.02);
    expect(ringSpring(0, 120, 95, DOWN)).toBeCloseTo(120, 5);
    expect(Math.abs(ringSpring(1, 120, 95, DOWN) - 95)).toBeLessThan(95 * 0.02);
  });

  it('升档：冲过新的大小大约 kick 那么多（弹开），然后回来', () => {
    const v = sample(95, 120, UP);
    const peak = Math.max(...v);
    expect(peak).toBeGreaterThan(120 * (1 + UP.kick * 0.6));
    expect(peak).toBeLessThan(120 * (1 + UP.kick * 1.3));
  });

  it('降档：缩过头（比新的大小还小）再回来', () => {
    const v = sample(120, 95, DOWN);
    expect(Math.min(...v)).toBeLessThan(95 * (1 + DOWN.kick * 0.5));
    expect(Math.min(...v)).toBeGreaterThan(95 * (1 + DOWN.kick * 1.6));
  });

  it('来回的第一个峰归一到 1', () => {
    const f = 3;
    const d = 4.5;
    let best = 0;
    for (let i = 1; i <= 2000; i++) {
      const k = i / 2000;
      best = Math.max(best, Math.exp(-d * k) * Math.sin(Math.PI * f * k));
    }
    expect(bumpPeak(f, d)).toBeCloseTo(best, 3);
  });
});

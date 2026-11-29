import { describe, expect, it } from 'vitest';
import { stretchPeriods } from '../src/rules/boardFit';

describe('教学木牌放不下字就拉长（2026-11-29）', () => {
  it('放得下（两边留够边）就不拉长', () => {
    expect(stretchPeriods(200, 310, 14, 20)).toBe(0);
    expect(stretchPeriods(282, 310, 14, 20)).toBe(0);
  });

  it('差多少补多少段：两边各插一段，一段 20 屏幕像素 → 一次多 40', () => {
    expect(stretchPeriods(283, 310, 14, 20)).toBe(1);
    expect(stretchPeriods(322, 310, 14, 20)).toBe(1);
    expect(stretchPeriods(323, 310, 14, 20)).toBe(2);
  });
});

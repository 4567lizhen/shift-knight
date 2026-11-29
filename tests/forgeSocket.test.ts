import { describe, expect, it } from 'vitest';
import { FloorSocket } from '../src/rules/forgeSocket';

const SPEC = { warnSec: 1, openSec: 0.5, riseSec: 1, lowerSec: 0.8, closeSec: 0.4 };

describe('机关井口', () => {
  it('盖着时不动，叫了才开始预警', () => {
    const s = new FloorSocket(0, 0, SPEC);
    expect(s.update(5)).toEqual([]);
    expect(s.phase).toBe('closed');
    expect(s.raise()).toBe(true);
    expect(s.phase).toBe('warn');
    expect(s.raise()).toBe(false);
  });

  it('预警 → 盖板滑开 → 升起 → 立着，按顺序报进入的阶段', () => {
    const s = new FloorSocket(0, 0, SPEC);
    s.raise();
    expect(s.update(0.5)).toEqual([]);
    expect(s.open).toBe(0);
    expect(s.update(0.5)).toEqual(['opening']);
    s.update(0.25);
    expect(s.open).toBeCloseTo(0.5);
    expect(s.lift).toBe(0);
    expect(s.update(0.25)).toEqual(['rising']);
    s.update(0.5);
    expect(s.open).toBe(1);
    expect(s.lift).toBeCloseTo(0.5);
    expect(s.update(0.5)).toEqual(['up']);
    expect(s.lift).toBe(1);
    // 立着就一直立着
    expect(s.update(10)).toEqual([]);
    expect(s.phase).toBe('up');
  });

  it('收回去倒着来：降下 → 盖板合上 → 盖着', () => {
    const s = new FloorSocket(0, 0, SPEC);
    s.raise();
    s.update(2.5);
    expect(s.phase).toBe('up');
    expect(s.lower()).toBe(true);
    expect(s.lower()).toBe(false);
    s.update(0.4);
    expect(s.lift).toBeCloseTo(0.5);
    expect(s.update(0.4)).toEqual(['closing']);
    expect(s.lift).toBe(0);
    s.update(0.2);
    expect(s.open).toBeCloseTo(0.5);
    expect(s.update(0.2)).toEqual(['closed']);
    expect(s.open).toBe(0);
    expect(s.raise()).toBe(true);
  });

  it('一帧很长时可以连跨几个阶段', () => {
    const s = new FloorSocket(0, 0, SPEC);
    s.raise();
    expect(s.update(3)).toEqual(['opening', 'rising', 'up']);
    expect(s.lift).toBe(1);
  });
});

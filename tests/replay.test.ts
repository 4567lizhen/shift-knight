import { describe, expect, it } from 'vitest';
import { firstDiff, hashSeed, hold, mulberry32, steerSpin, tap } from '../src/rules/replay';
import { REPLAYS } from '../src/data/replays';

describe('回放对照的规则（模块化改造第 1 步，2026-12-01）', () => {
  it('同一个种子每次出同一串随机数，不同种子不一样', () => {
    const a = mulberry32(hashSeed('l1_basic'));
    const b = mulberry32(hashSeed('l1_basic'));
    const c = mulberry32(hashSeed('l1_mods'));
    const sa = Array.from({ length: 5 }, a);
    expect(Array.from({ length: 5 }, b)).toEqual(sa);
    expect(Array.from({ length: 5 }, c)).not.toEqual(sa);
    for (const v of sa) expect(v >= 0 && v < 1).toBe(true);
  });

  it('长按、短按、绕圈的展开', () => {
    expect(hold(2, 0.5)).toEqual([{ t: 2, shift: 'press' }, { t: 2.5, shift: 'release' }]);
    expect(tap(3)[1].t).toBeCloseTo(3.08);
    expect(steerSpin(0, 3, 1, 90, 0).map((e) => e.aim)).toEqual([0, 90, 180]);
  });

  it('比对：一样返回 null，不一样说出第一处', () => {
    const a = [{ f: 60, gear: 1, hp: 100 }, { f: 120, gear: 2, hp: 90 }];
    expect(firstDiff(a, a.map((x) => ({ ...x })))).toBeNull();
    expect(firstDiff(a, [{ f: 60, gear: 1, hp: 100 }, { f: 120, gear: 2, hp: 80 }])).toContain('hp：90 → 80');
    expect(firstDiff(a, [a[0]])).toContain('检查点数量不同');
  });

  it('每份脚本：名字和键一致，网址参数里有种子，事件在时长以内', () => {
    for (const [key, s] of Object.entries(REPLAYS)) {
      expect(s.name).toBe(key);
      expect(s.params).toMatch(/seed=\d+/);
      for (const e of s.events) expect(e.t).toBeLessThanOrEqual(s.seconds);
    }
  });
});

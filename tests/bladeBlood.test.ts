import { describe, expect, it } from 'vitest';
import { UI } from '../src/data/hud';
import { BladeBlood, bloodTarget } from '../src/rules/bladeBlood';
import { Rng } from '../src/rules/rng';

const S = UI.gauge.blood;
const W = 60;
const H = 20;

/** 一把横着的剑：中间一长条能沾血，四周一圈（描边、图外面）不能 */
const blade = (): Uint8Array => {
  const m = new Uint8Array(W * H);
  for (let y = 6; y < 14; y++) for (let x = 3; x < 57; x++) m[y * W + x] = 1;
  return m;
};
const rnd = (seed = 3): (() => number) => {
  const r = new Rng(seed);
  return () => r.next();
};
const count = (b: BladeBlood, show?: Uint8Array): number => {
  let n = 0;
  b.each(() => n++, show);
  return n;
};

describe('档位表剑上的血（2026-11-29）', () => {
  it('该沾多少：没连杀是 0，连杀越多越多，但不会盖满', () => {
    expect(bloodTarget(0, S)).toBe(0);
    let prev = 0;
    for (const c of [1, 5, 10, 25, 50, 100, 200, 500]) {
      const t = bloodTarget(c, S);
      expect(t).toBeGreaterThan(prev);
      expect(t).toBeLessThan(S.maxFrac);
      prev = t;
    }
    // 连杀 10 已经看得出来，连杀 100 沾了一大半
    expect(bloodTarget(10, S)).toBeGreaterThan(0.1);
    expect(bloodTarget(100, S)).toBeGreaterThan(0.55);
  });

  it('一只一只杀下去：血越来越多，跟着连杀数走，只落在剑身上', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd();
    expect(b.frac).toBe(0);
    const at: Record<number, number> = {};
    for (let combo = 1; combo <= 100; combo++) {
      // 每 0.2 秒杀一只
      for (let f = 0; f < 12; f++) b.update(1 / 60, combo, 0, r);
      if ([10, 25, 50, 100].includes(combo)) at[combo] = b.frac;
      // 跟着该有的量走：不会多出一块以上，也不会落下一截
      expect(b.frac).toBeLessThanOrEqual(bloodTarget(combo, S) + 0.06);
      expect(b.frac).toBeGreaterThanOrEqual(bloodTarget(combo, S) - 0.02);
    }
    expect(at[10]).toBeGreaterThan(0.1);
    expect(at[25]).toBeGreaterThan(at[10]);
    expect(at[50]).toBeGreaterThan(at[25]);
    expect(at[100]).toBeGreaterThan(at[50]);
    expect(at[100]).toBeGreaterThan(0.55);
    // 每一格都在剑身上
    const m = blade();
    b.each((x, y) => expect(m[y * W + x]).toBe(1));
    expect(count(b)).toBe(Math.round(b.frac * b.total));
  });

  it('一刀砍死一片：分几帧补上，一帧最多 perFrame 块', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd();
    const made = b.update(1 / 60, 30, 0, r);
    expect(made).toBe(S.perFrame);
    // 第一帧只溅了 perFrame 块，离该有的量还差得远
    expect(b.frac).toBeLessThan(bloodTarget(30, S) * 0.5);
    for (let i = 0; i < 120; i++) expect(b.update(1 / 60, 30, 0, r)).toBeLessThanOrEqual(S.perFrame);
    expect(b.frac).toBeGreaterThanOrEqual(bloodTarget(30, S) - 0.02);
    expect(b.frac).toBeLessThanOrEqual(bloodTarget(30, S) + 0.06);
    // 补够以后不再动
    const n = count(b);
    for (let i = 0; i < 60; i++) expect(b.update(1 / 60, 30, 0, r)).toBe(0);
    expect(count(b)).toBe(n);
  });

  it('沾够了以后再杀：面积不再涨，旧的血重新变湿、换成新杀的那只的颜色', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd(5);
    // 连杀停在 20，一直用第 0 种血补到够
    for (let i = 0; i < 400; i++) b.update(1 / 60, 20, 0, r);
    for (let combo = 1; combo <= 20; combo++) for (let f = 0; f < 6; f++) b.update(1 / 60, combo, 0, r);
    const b2 = new BladeBlood(blade(), W, H, S);
    const r2 = rnd(5);
    // 很慢地杀到 400：早就到上限了
    let top = 0;
    for (let combo = 1; combo <= 400; combo++) {
      for (let f = 0; f < 2; f++) b2.update(1 / 60, combo, combo > 300 ? 1 : 0, r2);
      top = Math.max(top, b2.frac);
    }
    expect(top).toBeLessThanOrEqual(S.maxFrac + 0.03);
    // 最后 100 只流的是第 1 种：剑上已经有它的颜色了，而且有刚溅上去的湿格子
    const kinds = new Set<number>();
    const tones = new Set<number>();
    b2.each((_x, _y, k, t) => {
      kinds.add(k);
      tones.add(t);
    });
    expect(kinds.has(1)).toBe(true);
    expect(tones.has(0)).toBe(true);
  });

  it('连杀断了：分几步一格格掉干净；掉到一半又杀了一只就不掉了', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd();
    for (let combo = 1; combo <= 60; combo++) for (let f = 0; f < 6; f++) b.update(1 / 60, combo, 0, r);
    const full = count(b);
    expect(full).toBeGreaterThan(100);
    // 断了
    b.update(1 / 60, 0, 0, r);
    expect(b.clearing).toBe(true);
    const seen = new Set<number>([count(b)]);
    let prev = count(b);
    for (let t = 0; t < S.clearSec + 0.1; t += 1 / 60) {
      b.update(1 / 60, 0, 0, r);
      const n = count(b);
      expect(n).toBeLessThanOrEqual(prev);
      prev = n;
      seen.add(n);
    }
    expect(count(b)).toBe(0);
    expect(b.frac).toBe(0);
    expect(b.clearing).toBe(false);
    // 是一步一步掉的，不是一下子没了，也不是每帧都在变
    expect(seen.size).toBeGreaterThanOrEqual(S.clearSteps);
    expect(seen.size).toBeLessThanOrEqual(S.clearSteps + 2);

    // 再来一遍，掉到一半又杀了
    for (let combo = 1; combo <= 60; combo++) for (let f = 0; f < 6; f++) b.update(1 / 60, combo, 0, r);
    b.update(1 / 60, 0, 0, r);
    for (let t = 0; t < S.clearSec * 0.4; t += 1 / 60) b.update(1 / 60, 0, 0, r);
    const half = count(b);
    expect(half).toBeGreaterThan(0);
    expect(half).toBeLessThan(full);
    b.update(1 / 60, 1, 0, r);
    expect(b.clearing).toBe(false);
    for (let i = 0; i < 120; i++) b.update(1 / 60, 1, 0, r);
    expect(count(b)).toBeGreaterThanOrEqual(half);
  });

  it('血是谁的就是什么颜色；刚溅上去有几格湿的，过一会儿变暗', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd(9);
    // 第一只流第 1 种（绿），后面流第 2 种（黑油）
    b.update(1 / 60, 1, 1, r);
    const kinds = new Set<number>();
    const tones = new Set<number>();
    b.each((_x, _y, k, t) => {
      kinds.add(k);
      tones.add(t);
    });
    expect([...kinds]).toEqual([1]);
    // 刚溅上去：有亮的（湿）也有本色，没有暗的
    expect(tones.has(2)).toBe(false);
    for (let combo = 2; combo <= 12; combo++) for (let f = 0; f < 3; f++) b.update(1 / 60, combo, 2, r);
    kinds.clear();
    b.each((_x, _y, k) => kinds.add(k));
    expect(kinds.has(2)).toBe(true);
    // 过了 wetSec：没有亮格了；过了 darkSec：全是暗的
    for (let t = 0; t < S.wetSec + 0.1; t += 1 / 60) b.update(1 / 60, 12, 2, r);
    tones.clear();
    b.each((_x, _y, _k, t) => tones.add(t));
    expect(tones.has(0)).toBe(false);
    for (let t = 0; t < S.darkSec; t += 1 / 30) b.update(1 / 30, 12, 2, r);
    tones.clear();
    b.each((_x, _y, _k, t) => tones.add(t));
    expect([...tones]).toEqual([2]);
  });

  it('剑变成枪以后形状变了：只画现在这一帧有图的地方', () => {
    const b = new BladeBlood(blade(), W, H, S);
    const r = rnd();
    for (let combo = 1; combo <= 80; combo++) for (let f = 0; f < 6; f++) b.update(1 / 60, combo, 0, r);
    // 这一帧只有左半边有图
    const left = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W / 2; x++) left[y * W + x] = 1;
    const all = count(b);
    const shown = count(b, left);
    expect(shown).toBeGreaterThan(0);
    expect(shown).toBeLessThan(all);
    b.each((x) => expect(x).toBeLessThan(W / 2), left);
  });
});

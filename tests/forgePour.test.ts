import { describe, expect, it } from 'vitest';
import { MoltenPour } from '../src/rules/forgePour';

const S = { waitSec: 1, lowerSec: 2, tiltSec: 1, pourSec: 4, untiltSec: 1, raiseSec: 2 };

describe('锻造室：开局浇铁水', () => {
  it('按顺序走：静 → 降 → 倾斜 → 浇 → 回正 → 吊上去 → 完', () => {
    const p = new MoltenPour(S);
    const seen: string[] = [];
    for (let i = 0; i < 200; i++) seen.push(...p.update(0.1));
    expect(seen).toEqual(['lower', 'tilt', 'pour', 'untilt', 'raise', 'done']);
    expect(p.phase).toBe('done');
  });

  it('圆池在浇的时候一点点满，浇完一直是满的；浇完之前骑士不能动', () => {
    const p = new MoltenPour(S);
    p.update(1 + 2 + 1);
    expect(p.phase).toBe('pour');
    expect(p.poolFill).toBe(0);
    expect(p.holdKnight).toBe(true);
    p.update(2);
    expect(p.poolFill).toBeCloseTo(0.5);
    p.update(2.01);
    expect(p.poolFill).toBe(1);
    expect(p.holdKnight).toBe(false);
    p.update(100);
    expect(p.poolFill).toBe(1);
  });

  it('水渠从圆池满了那一刻才开始流，之后一直往外走', () => {
    const p = new MoltenPour(S);
    p.update(7.9);
    expect(p.flowT).toBe(0);
    p.update(0.6);
    expect(p.flowT).toBeCloseTo(0.5);
    p.update(30);
    expect(p.flowT).toBeCloseTo(30.5);
  });

  it('桶：降下来、倾斜、回正、吊上去；一帧跨好几段也不漏', () => {
    const p = new MoltenPour(S);
    expect(p.drop).toBe(0);
    p.update(2);
    expect(p.drop).toBeCloseTo(0.5);
    p.update(1.5);
    expect(p.drop).toBe(1);
    expect(p.tilt).toBeCloseTo(0.5);
    p.update(3);
    expect(p.tilt).toBe(1);
    expect(p.pouring).toBe(true);
    const e = p.update(5);
    expect(e).toEqual(['untilt', 'raise', 'done']);
    expect(p.drop).toBe(0);
    expect(p.tilt).toBe(0);
  });

  it('skip：直接浇完', () => {
    const p = new MoltenPour(S);
    p.skip();
    expect(p.holdKnight).toBe(false);
    expect(p.poolFill).toBe(1);
    expect(p.flowT).toBeGreaterThan(1000);
  });
});

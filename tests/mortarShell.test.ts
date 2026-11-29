import { describe, expect, it } from 'vitest';
import { shellAt } from '../src/rules/mortarShell';

describe('迫击炮弹的飞行路线（2026-11-29）', () => {
  const s = { x: 300, y: 100, ox: 0, oy: 0, lift: 86, arc: 200 };

  it('出膛在炮口，落地正好在落点、高度 0', () => {
    expect(shellAt(s, 0)).toEqual({ gx: 0, gy: 0, h: 86 });
    const end = shellAt(s, 1);
    expect(end.gx).toBe(300);
    expect(end.gy).toBe(100);
    expect(end.h).toBe(0);
  });

  it('中间最高：炮口高度降了一半，再加整道弧', () => {
    const mid = shellAt(s, 0.5);
    expect(mid.gx).toBe(150);
    expect(mid.gy).toBe(50);
    expect(mid.h).toBeCloseTo(43 + 200);
    expect(shellAt(s, 0.3).h).toBeLessThan(mid.h);
    expect(shellAt(s, 0.7).h).toBeLessThan(mid.h);
  });

  it('p 超出 0–1 夹住（倒计时多走一帧也不会钻到地下）', () => {
    expect(shellAt(s, 1.2)).toEqual(shellAt(s, 1));
    expect(shellAt(s, -0.1)).toEqual(shellAt(s, 0));
  });
});

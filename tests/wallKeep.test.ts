import { describe, expect, it } from 'vitest';
import { keepOffWall, shouldFlipOrbit, wallAllowance } from '../src/rules/wallKeep';
import { CircleShape, RectShape, inwardNormal } from '../src/rules/arenaShape';

const S = { keep: 160, near: 160, fade: 240, push: 1.5 };

describe('蝙蝠离墙保持距离（2026-11-29）', () => {
  it('离骑士远：一律离墙 keep', () => {
    expect(wallAllowance(S, 2000)).toBe(160);
    expect(wallAllowance(S, 400)).toBe(160);
  });

  it('到骑士身边就不管墙（他在墙边也扑得到），中间慢慢放开', () => {
    expect(wallAllowance(S, 100)).toBe(0);
    expect(wallAllowance(S, 160)).toBe(0);
    expect(wallAllowance(S, 280)).toBeCloseTo(80);
  });

  it('离墙够远：速度不动', () => {
    expect(keepOffWall(-100, 0, 200, 1, 0, 160, 150, 1.5)).toEqual({ vx: -100, vy: 0 });
    expect(keepOffWall(-100, 0, 10, 1, 0, 0, 150, 1.5)).toEqual({ vx: -100, vy: 0 });
  });

  it('太靠墙：朝墙那一份去掉、顺墙那一份留着，再往里推；越靠墙推得越狠', () => {
    // 墙在左边（往里 = +x），蝙蝠想往左下飞
    const a = keepOffWall(-100, 50, 80, 1, 0, 160, 150, 1.5);
    expect(a.vy).toBe(50);
    expect(a.vx).toBeCloseTo(1.5 * 150 * 0.5);
    const b = keepOffWall(-100, 50, 0, 1, 0, 160, 150, 1.5);
    expect(b.vx).toBeCloseTo(1.5 * 150);
    // 本来就往里飞的不减速，只多推一把
    const c = keepOffWall(40, 0, 80, 1, 0, 160, 150, 1.5);
    expect(c.vx).toBeCloseTo(40 + 1.5 * 150 * 0.5);
  });

  it('绕圈的那一偏把它往墙里带、反着绕不会：换方向；本来就不往墙里去：不换', () => {
    // 墙在右边（往里 = −x），骑士在正下方（toK = π/2）
    expect(shouldFlipOrbit(Math.PI / 2, -1.2, -1, 0)).toBe(true); // 往右下偏 = 往墙里
    expect(shouldFlipOrbit(Math.PI / 2, 1.2, -1, 0)).toBe(false); // 往左下偏 = 离墙
    expect(shouldFlipOrbit(Math.PI / 2, 0, -1, 0)).toBe(false);
  });

  it('离墙往里的方向：圆指向圆心，长方形指向离得最近那面墙的里侧', () => {
    const circle = new CircleShape(0, 0, 1000);
    const n1 = inwardNormal(circle, 900, 0);
    expect(n1.nx).toBeCloseTo(-1);
    expect(n1.ny).toBeCloseTo(0);
    const room = new RectShape([{ x0: 0, y0: 0, x1: 1000, y1: 600 }]);
    const n2 = inwardNormal(room, 500, 30);
    expect(n2.nx).toBeCloseTo(0);
    expect(n2.ny).toBeCloseTo(1);
    const n3 = inwardNormal(room, 980, 300);
    expect(n3.nx).toBeCloseTo(-1);
  });
});

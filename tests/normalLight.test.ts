import { describe, expect, it } from 'vitest';
import { falloff, pickLights, shadeFactor, type ShadeLight } from '../src/rules/normalLight';

describe('人物法线打光（2026-11-29）', () => {
  it('挑灯：主光放第一个，身上的灯不算，按照到身上的多少从大到小，最多 max 盏', () => {
    const key: ShadeLight = { x: 100, y: 0, z: 70, r: 330, w: 1 };
    const lights = [
      { x: 0, y: 10, r: 300, a: 1 },       // 在身上：不算
      { x: 200, y: 0, r: 300, a: 1 },      // 近
      { x: 250, y: 0, r: 300, a: 1 },      // 远一点
      { x: 2000, y: 0, r: 300, a: 1 },     // 照不到
    ];
    const got = pickLights(lights, 0, 0, key, { max: 2, height: 36, skipNear: 40 });
    expect(got).toHaveLength(2);
    expect(got[0]).toBe(key);
    expect(got[1].x).toBe(200);
    expect(got[1].z).toBe(36);
  });

  it('衰减：灯心 1，半径处 0', () => {
    expect(falloff(0, 100)).toBe(1);
    expect(falloff(100, 100)).toBe(0);
    expect(falloff(50, 100)).toBeCloseTo(0.25);
  });

  it('亮度倍数：正对镜头的面 = 1（和现在一样）；朝灯的面更亮，背灯的面更暗；没灯时都是 1', () => {
    const light: ShadeLight[] = [{ x: 100, y: 0, z: 36, r: 400, w: 1 }];   // 灯在右边
    const face = shadeFactor([0, 0, 1], 0, 0, light, 0.12, 0.4, 1.7, 1);
    const right = shadeFactor([1, 0, 0], 0, 0, light, 0.12, 0.4, 1.7, 1);
    const left = shadeFactor([-1, 0, 0], 0, 0, light, 0.12, 0.4, 1.7, 1);
    expect(face).toBeCloseTo(1);
    expect(right).toBeGreaterThan(1.2);
    expect(left).toBeLessThan(0.8);
    expect(shadeFactor([1, 0, 0], 0, 0, [], 0.12, 0.4, 1.7, 1)).toBe(1);
    // strength 0 = 完全不变
    expect(shadeFactor([1, 0, 0], 0, 0, light, 0.12, 0.4, 1.7, 0)).toBe(1);
    // 灯在上面（屏幕 y 小）：朝上的面（法线 y 正）亮
    const up: ShadeLight[] = [{ x: 0, y: -100, z: 36, r: 400, w: 1 }];
    expect(shadeFactor([0, 1, 0], 0, 0, up, 0.12, 0.4, 1.7, 1)).toBeGreaterThan(1.2);
  });
});

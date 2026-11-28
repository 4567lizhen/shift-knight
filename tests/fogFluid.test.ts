import { describe, expect, it } from 'vitest';
import { FOG_FLUID } from '../src/data/fog';
import { FogFluid, fillFogBase, makeFogNoise } from '../src/rules/fogFluid';
import { Rng } from '../src/rules/rng';

const CFG = FOG_FLUID.sim;
const make = (w = 48, h = 40, base = 0.6): FogFluid => {
  const f = new FogFluid(w, h, CFG);
  f.base.fill(base);
  f.reset();
  return f;
};
const dt = 1 / 60;

describe('贴地流体雾（2026-11-28）', () => {
  it('怎么折腾都不会算炸：乱加风、爆炸、挪窗口跑 600 步，浓淡和速度都是有限的数、浓淡不超出 0~1', () => {
    const f = make();
    const rng = new Rng(9);
    for (let n = 0; n < 600; n++) {
      f.dragAlong(rng.range(2, 46), rng.range(2, 38), 3, rng.range(-60, 60), rng.range(-60, 60), 0.9);
      if (n % 40 === 0) {
        f.burst(rng.range(5, 43), rng.range(5, 35), 8, rng.range(-30, 90));
        f.clear(rng.range(5, 43), rng.range(5, 35), 8, 1);
      }
      if (n % 7 === 0) f.shift(n % 14 === 0 ? 1 : -1, n % 21 === 0 ? 1 : 0);
      f.step(dt);
    }
    for (let i = 0; i < f.d.length; i++) {
      expect(Number.isFinite(f.d[i]) && Number.isFinite(f.u[i]) && Number.isFinite(f.v[i])).toBe(true);
      expect(f.d[i]).toBeGreaterThanOrEqual(-1e-6);
      expect(f.d[i]).toBeLessThanOrEqual(1 + 1e-6);
    }
  });

  it('一个东西在雾里走：脚边的雾被往它走的方向带，走过的地方变薄，之后慢慢长回来', () => {
    const f = make();
    for (let n = 0; n < 40; n++) {
      const x = 10 + n * 0.6;
      f.dragAlong(x, 20, 3, 36, 0, 0.9);
      f.clear(x, 20, 4, 0.5);
      f.step(dt);
    }
    const at = (x: number, y: number): number => f.d[y * f.w + x];
    // 身后那一格的风朝右（它走的方向）
    expect(f.u[20 * f.w + 30]).toBeGreaterThan(1);
    // 走过的路比远处薄（风会把旁边的雾带进来一些，所以不是全空）
    const thin = at(24, 20);
    expect(thin).toBeLessThan(0.45);
    expect(at(24, 34)).toBeGreaterThan(0.55);
    // 过 3 / regen 秒（约回九成五）：基本长回原来的浓淡
    for (let n = 0; n < Math.ceil((3 / CFG.regen) * 60); n++) f.step(dt);
    expect(at(24, 20)).toBeGreaterThan(thin + 0.1);
    expect(at(24, 20)).toBeGreaterThan(0.55);
  });

  it('爆炸：往外冒的地方，周围的风朝外；回吸（负数）时朝里', () => {
    const f = make();
    f.burst(24, 20, 6, 40);
    for (let n = 0; n < 6; n++) f.step(dt);
    expect(f.u[20 * f.w + 34]).toBeGreaterThan(0.2);
    expect(f.u[20 * f.w + 14]).toBeLessThan(-0.2);
    expect(f.v[30 * f.w + 24]).toBeGreaterThan(0.2);
    const g = make();
    g.burst(24, 20, 6, -40);
    for (let n = 0; n < 6; n++) g.step(dt);
    expect(g.u[20 * g.w + 34]).toBeLessThan(-0.2);
  });

  it('压力投影（算法本身，迭代给足 20 次）：没有爆炸时，一股乱风算过一步以后「流进流出不平衡」的量明显变小', () => {
    const f = new FogFluid(48, 40, { ...CFG, iters: 20 });
    f.base.fill(0.6);
    f.reset();
    const rng = new Rng(4);
    for (let i = 0; i < 12; i++) f.impulse(rng.range(8, 40), rng.range(8, 32), 5, rng.range(-40, 40), rng.range(-40, 40));
    const divSum = (): number => {
      let s = 0;
      for (let y = 2; y < f.h - 2; y++) for (let x = 2; x < f.w - 2; x++) {
        const i = y * f.w + x;
        s += Math.abs(f.u[i + 1] - f.u[i - 1] + f.v[i + f.w] - f.v[i - f.w]);
      }
      return s;
    };
    const before = divSum();
    f.step(1e-4);
    expect(divSum()).toBeLessThan(before * 0.6);
  });

  it('窗口跟着镜头挪：里面的雾留在世界上原来的位置，新露出来的边是原始浓淡', () => {
    const f = make();
    f.clear(20, 20, 3, 1);
    const hole = f.d[20 * f.w + 20];
    expect(hole).toBeLessThan(0.05);
    f.shift(5, -3);
    expect(f.d[23 * f.w + 15]).toBeCloseTo(hole, 5);
    expect(f.d[20 * f.w + 20]).toBeGreaterThan(0.5);
    // 一下子挪出整个窗口：全部重来
    f.shift(100, 0);
    expect(f.d[23 * f.w + 15]).toBeCloseTo(0.6, 5);
  });

  it('原始浓淡：噪声可以无缝平铺，飘起来是连续的；填出来在 0~1 之间', () => {
    const noise = makeFogNoise(64, new Rng(11));
    expect(noise.length).toBe(64 * 64);
    const f = new FogFluid(40, 30, CFG);
    fillFogBase(f, noise, 64, 0, 0, 0.05, 0.7);
    const a = f.base[10 * 40 + 10];
    fillFogBase(f, noise, 64, 64, 128, 0.05, 0.7);
    expect(f.base[10 * 40 + 10]).toBeCloseTo(a, 6);
    fillFogBase(f, noise, 64, 0.01, 0, 0.05, 0.7);
    expect(Math.abs(f.base[10 * 40 + 10] - a)).toBeLessThan(0.02);
    for (const v of f.base) {
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
    // 负的位置（世界左上方）也能填
    fillFogBase(f, noise, 64, -500.5, -77.25, 0.05, 0.7);
    for (const v of f.base) expect(Number.isFinite(v)).toBe(true);
  });

  it('第二版：搅动只影响附近（Jacky：「整个屏幕的雾都开始疯狂的震动」）——一处挥刀，二十格外的风几乎是 0', () => {
    const f = new FogFluid(100, 70, { ...CFG, wind: [] });
    f.base.fill(0.6);
    f.reset();
    for (let n = 0; n < 3; n++) {
      f.impulse(30, 35, 4, 30, 0);
      f.step(dt);
    }
    let far = 0;
    let near = 0;
    for (let y = 1; y < 69; y++) for (let x = 1; x < 99; x++) {
      const sp = Math.hypot(f.u[y * 100 + x], f.v[y * 100 + x]);
      if (Math.hypot(x - 30, y - 35) > 20) far = Math.max(far, sp);
      else near = Math.max(near, sp);
    }
    expect(near).toBeGreaterThan(5);
    expect(far).toBeLessThan(near * 0.03);
    // 半秒后风基本停了
    for (let n = 0; n < 30; n++) f.step(dt);
    let left = 0;
    for (let i = 0; i < f.u.length; i++) left = Math.max(left, Math.hypot(f.u[i], f.v[i]));
    expect(left).toBeLessThan(near * 0.1);
  });

  it('第二版：雾自己的气流——没人碰时一片一片的雾也在慢慢流动、变形，浓淡不出 0~1', () => {
    const f = new FogFluid(80, 60, CFG);
    const noise = makeFogNoise(64, new Rng(3));
    fillFogBase(f, noise, 64, 0, 0, 0.3, 0.8);
    f.reset();
    const before = Float32Array.from(f.d);
    for (let n = 0; n < 180; n++) {
      fillFogBase(f, noise, 64, 0, 0, 0.3, 0.8);
      f.step(dt, { ox: 0, oy: 0, t: n * dt });
    }
    let moved = 0;
    for (let i = 0; i < f.d.length; i++) {
      moved += Math.abs(f.d[i] - before[i]);
      expect(f.d[i]).toBeGreaterThanOrEqual(-1e-6);
      expect(f.d[i]).toBeLessThanOrEqual(1 + 1e-6);
    }
    expect(moved / f.d.length).toBeGreaterThan(0.01);
    // 不给世界位置（at）就没有自己的气流：浓淡不动
    const g = new FogFluid(80, 60, CFG);
    fillFogBase(g, noise, 64, 0, 0, 0.3, 0.8);
    g.reset();
    const b2 = Float32Array.from(g.d);
    for (let n = 0; n < 60; n++) g.step(dt);
    let still = 0;
    for (let i = 0; i < g.d.length; i++) still += Math.abs(g.d[i] - b2[i]);
    expect(still / g.d.length).toBeLessThan(1e-4);
  });

  it('打包给画面：浓淡 0~255，速度 128 = 不动', () => {
    const f = make(8, 8, 0.5);
    f.u[9] = 32;
    f.v[9] = -64;
    const out = new Uint8Array(8 * 8 * 4);
    f.pack(out, 64);
    expect(out[0]).toBe(127);
    expect(out[1]).toBe(128);
    expect(out[3]).toBe(255);
    expect(out[9 * 4 + 1]).toBe(191);
    // 往左 / 往上撑满是 1（0 留着不用）
    expect(out[9 * 4 + 2]).toBe(1);
  });
});

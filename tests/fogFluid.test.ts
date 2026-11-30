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
  it('怎么折腾都不会算炸：乱加风、推、掀、爆炸、挪窗口跑 600 步，浓淡和速度都是有限的数、浓淡不是负的、不会越堆越多', () => {
    const f = make();
    const rng = new Rng(9);
    for (let n = 0; n < 600; n++) {
      const a = rng.range(0, Math.PI * 2);
      f.dragAlong(rng.range(2, 46), rng.range(2, 38), 3, rng.range(-60, 60), rng.range(-60, 60), 0.9);
      f.shove(rng.range(2, 46), rng.range(2, 38), 4, Math.cos(a), Math.sin(a), rng.range(0, 60), 0.5, 0.8);
      if (n % 40 === 0) {
        f.burst(rng.range(5, 43), rng.range(5, 35), 8, rng.range(-30, 90));
        f.pushOut(rng.range(5, 43), rng.range(5, 35), 8, rng.range(20, 200), 1);
        f.push(rng.range(5, 43), rng.range(5, 35), 4, rng.range(-90, 90), rng.range(-90, 90), 1);
      }
      if (n % 7 === 0) f.shift(n % 14 === 0 ? 1 : -1, n % 21 === 0 ? 1 : 0);
      f.step(n % 5 === 0 ? 1 / 30 : dt);
    }
    for (let i = 0; i < f.d.length; i++) {
      expect(Number.isFinite(f.d[i]) && Number.isFinite(f.u[i]) && Number.isFinite(f.v[i])).toBe(true);
      expect(f.d[i]).toBeGreaterThanOrEqual(-1e-6);
      expect(f.d[i]).toBeLessThan(4);
    }
    expect(f.total()).toBeLessThan(0.6 * (f.w - 2) * (f.h - 2) * 1.2);
  });

  it('第四版：雾量守恒——推、掀、搅、回流都只是把雾挪地方，窗口里的雾一点都不凭空多出来或少掉', () => {
    const f = new FogFluid(60, 40, { ...CFG, regen: 0, wind: [] });
    f.base.fill(0.6);
    f.reset();
    const m0 = f.total();
    for (let n = 0; n < 30; n++) {
      f.dragAlong(15 + n * 0.5, 20, 2, 30, 0, 0.3);
      f.shove(15 + n * 0.5, 20, 3, 1, 0, 20, 0.4, 0.5);
      if (n === 10) f.pushOut(35, 20, 5, 40, 1);
      f.step(dt);
    }
    for (let n = 0; n < 60; n++) f.step(dt);
    expect(Math.abs(f.total() / m0 - 1)).toBeLessThan(0.001);
  });

  it('第四版：一个东西在雾里走——身体把雾挤到两边（两边比原来浓），走过的路变空；之后两边的雾流回来，很快填上、再慢慢铺平', () => {
    const f = new FogFluid(80, 40, { ...CFG, wind: [] });
    f.base.fill(0.7);
    f.reset();
    // 骑士 3 档（280 像素 / 秒 ≈ 23 格 / 秒），用游戏里的数
    const K = FOG_FLUID.knight;
    const S = K.shove;
    const c = FOG_FLUID.cellArt * 2;
    const v = 280 / c;
    let x = 6;
    while (x < 60) {
      f.dragAlong(x, 20, K.radius / c, v, 0, K.k);
      f.shove(x, 20, (K.radius / c) * S.radiusMul, 1, 0, Math.min(S.sideMax, 280 * S.side) / c, S.fwd, S.k);
      f.step(dt);
      x += v * dt;
    }
    const col = Math.round(x - v * 0.1);
    const at = (y: number): number => f.d[y * f.w + col];
    // 0.1 秒前走过的地方：路中间快空了，两边堆得比原来浓（第二轮：「两边浓度可以堆的再多一点」）
    expect(at(20)).toBeLessThan(0.1);
    const bank = Math.max(at(16), at(17), at(18));
    const bank2 = Math.max(at(22), at(23), at(24));
    expect(bank).toBeGreaterThan(1);
    expect(bank2).toBeGreaterThan(1);
    // 没停下来往前推着走：它前面没有一路越积越浓
    let ahead = 0;
    for (let k = 1; k < 8; k++) ahead = Math.max(ahead, f.d[20 * f.w + Math.round(x) + k]);
    expect(ahead).toBeLessThan(1);
    // 半秒：路中间开始回来，两边也落下去了（第二轮回得慢一点：「回流稍微有点快」）
    for (let n = 0; n < 30; n++) f.step(dt);
    expect(at(20)).toBeGreaterThan(0.12);
    expect(at(20)).toBeLessThan(0.35);
    expect(Math.max(at(17), at(23))).toBeLessThan(bank);
    // 三秒：基本铺平
    for (let n = 0; n < 150; n++) f.step(dt);
    for (let y = 14; y <= 26; y++) expect(Math.abs(at(y) - 0.7)).toBeLessThan(0.06);
  });

  it('第四版：回流是周围的雾流进来，不是原地长出来——填洞的时候旁边一圈先变稀；交替的花纹会被抹平', () => {
    const f = new FogFluid(40, 40, { ...CFG, regen: 0, wind: [] });
    f.base.fill(0.6);
    f.reset();
    for (let y = 17; y <= 23; y++) for (let x = 17; x <= 23; x++) f.d[y * 40 + x] = 0;
    const m0 = f.total();
    for (let n = 0; n < 20; n++) f.step(dt);
    // 洞边上的雾流进洞里：洞里多了，紧挨着洞的外圈比原来稀
    expect(f.d[20 * 40 + 17]).toBeGreaterThan(0.05);
    expect(f.d[20 * 40 + 15]).toBeLessThan(0.59);
    expect(Math.abs(f.total() / m0 - 1)).toBeLessThan(0.001);
    // 一格浓一格稀的竖条纹：一秒以后差不多平了
    const g = new FogFluid(40, 40, { ...CFG, regen: 0, wind: [] });
    g.base.fill(0.6);
    g.reset();
    for (let y = 1; y < 39; y++) for (let x = 1; x < 39; x++) g.d[y * 40 + x] = x % 2 ? 0.8 : 0.4;
    for (let n = 0; n < 60; n++) g.step(dt);
    expect(Math.abs(g.d[20 * 40 + 20] - g.d[20 * 40 + 21])).toBeLessThan(0.05);
  });

  it('第三轮：被推过的雾记上「搅过」，跟着雾挪到路两边、慢慢淡掉；怪走路推得慢，不记', () => {
    const run = (sp: number, side: number, k: number): FogFluid => {
      const f = new FogFluid(80, 40, { ...CFG, wind: [] });
      f.base.fill(0.5);
      f.reset();
      const v = sp / 12;
      for (let x = 6; x < 50; x += v * dt) {
        f.shove(x, 20, 3, 1, 0, Math.min(30, (sp * side) / 12), 0.4, k);
        f.step(dt);
      }
      return f;
    };
    // 骑士（1 档 150 像素 / 秒）
    const K = FOG_FLUID.knight.shove;
    const f = run(150, K.side, K.k);
    let marked = 0;
    let bankMarked = 0;
    for (let i = 0; i < f.d.length; i++) {
      expect(f.s[i]).toBeGreaterThanOrEqual(0);
      expect(f.s[i]).toBeLessThanOrEqual(f.d[i] + 1e-6);
      marked += f.s[i];
    }
    for (let x = 30; x < 45; x++) for (const y of [16, 17, 23, 24]) bankMarked += f.s[y * 80 + x];
    expect(marked).toBeGreaterThan(5);
    // 搅过的雾在路两边（被挤过去的那些）
    expect(bankMarked).toBeGreaterThan(1);
    // 约 3 秒以后基本淡掉
    for (let n = 0; n < 180; n++) f.step(dt);
    let left = 0;
    for (let i = 0; i < f.s.length; i++) left += f.s[i];
    expect(left).toBeLessThan(marked * 0.2);
    // 怪（105 像素 / 秒，挤得轻）：不记
    const M = FOG_FLUID.mover.shove;
    const e = run(105, M.side, M.k);
    let em = 0;
    for (let i = 0; i < e.s.length; i++) em = Math.max(em, e.s[i]);
    expect(em).toBe(0);
  });

  it('第四版：爆炸把中间的雾掀到圈外，堆成一圈浓雾，过后流回来', () => {
    const f = new FogFluid(60, 50, { ...CFG, wind: [] });
    f.base.fill(0.7);
    f.reset();
    f.pushOut(30, 25, 8, 0.7 * 13 * (CFG.pushDecay ?? 8), 1);
    for (let n = 0; n < 8; n++) f.step(dt);
    const d = (x: number): number => f.d[25 * 60 + x];
    expect(d(30)).toBeLessThan(0.1);
    let ring = 0;
    for (let x = 36; x < 50; x++) ring = Math.max(ring, d(x));
    expect(ring).toBeGreaterThan(0.95);
    for (let n = 0; n < 240; n++) f.step(dt);
    expect(d(30)).toBeGreaterThan(0.3);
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
    f.d[20 * f.w + 20] = 0.01;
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

  it('第二版：雾自己的气流——没人碰时一片一片的雾也在慢慢流动、变形；光靠这股风挤不出第五档那么浓的雾（第四版守恒以后会有一点点挤压）', () => {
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
      expect(f.d[i]).toBeLessThan(FOG_FLUID.look.top.gate);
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

  it('打包给画面：浓淡、其中搅过的有多少，都按 dMax 撑满（挤堆起来的能比 1 浓）', () => {
    const f = make(8, 8, 0.5);
    f.d[9] = 1.5;
    f.s[9] = 1;
    f.d[10] = 2.5;
    const out = new Uint8Array(8 * 8 * 4);
    f.pack(out, 2);
    expect(out[0]).toBe(63);
    expect(out[1]).toBe(0);
    expect(out[3]).toBe(255);
    expect(out[9 * 4]).toBe(191);
    expect(out[9 * 4 + 1]).toBe(127);
    expect(out[10 * 4]).toBe(255);
  });
});

describe('毒气（流体雾里另一份浓淡，2026-11-30）', () => {
  const still = { ...CFG, regen: 0, wind: [] as const };
  const sumX = (f: FogFluid): number => {
    let s = 0;
    for (let i = 0; i < f.g.length; i++) s += f.g[i] * (i % f.w);
    return s / Math.max(1e-9, f.gasTotal());
  };

  it('不扩散、不变淡时毒气守恒：被推着走只是挪地方，一点不多不少', () => {
    const f = new FogFluid(60, 40, { ...still, gas: { decay: 0, spread: 0 } });
    f.base.fill(0.5);
    f.reset();
    f.addGas(30, 20, 4, 1);
    const g0 = f.gasTotal();
    for (let n = 0; n < 60; n++) {
      f.push(30, 20, 6, 8, 3, 0.5);
      f.step(dt);
    }
    expect(f.gasTotal()).toBeCloseTo(g0, 3);
  });

  it('跟着气流走：往右推，毒气的重心往右挪', () => {
    const f = new FogFluid(60, 40, { ...still, gas: { decay: 0, spread: 0 } });
    f.addGas(20, 20, 3, 1);
    const x0 = sumX(f);
    for (let n = 0; n < 30; n++) {
      f.push(20, 20, 8, 12, 0, 0.6);
      f.step(dt);
    }
    expect(sumX(f)).toBeGreaterThan(x0 + 2);
  });

  it('往四周铺开：最浓的一格变淡、旁边变浓，总量不变', () => {
    const f = new FogFluid(40, 40, { ...still, gas: { decay: 0, spread: 2 } });
    f.addGas(20, 20, 1.5, 1);
    const peak0 = Math.max(...f.g);
    const g0 = f.gasTotal();
    const far0 = f.g[20 * 40 + 25];
    for (let n = 0; n < 60; n++) f.step(dt);
    expect(Math.max(...f.g)).toBeLessThan(peak0 * 0.5);
    expect(f.g[20 * 40 + 25]).toBeGreaterThan(far0);
    expect(f.gasTotal()).toBeCloseTo(g0, 3);
  });

  it('每秒按 decay 淡掉；淡到看不出来就整份清零，打包时第三个字节回到 0', () => {
    const f = new FogFluid(40, 30, { ...still, gas: { decay: 0.5, spread: 0 } });
    f.addGas(20, 15, 3, 1);
    const g0 = f.gasTotal();
    for (let n = 0; n < 60; n++) f.step(dt);
    expect(f.gasTotal()).toBeCloseTo(g0 * Math.exp(-0.5), 2);
    for (let n = 0; n < 60 * 30; n++) f.step(dt);
    expect(f.gasTotal()).toBe(0);
    const out = new Uint8Array(40 * 30 * 4);
    f.pack(out, 2, 1);
    for (let i = 2; i < out.length; i += 4) expect(out[i]).toBe(0);
  });

  it('毒气不动雾：同样折腾，加不加毒气，雾的浓淡一模一样', () => {
    const run = (gas: boolean): Float32Array => {
      const f = new FogFluid(48, 40, { ...CFG, gas: { decay: 0.3, spread: 0.6 } });
      f.base.fill(0.6);
      f.reset();
      for (let n = 0; n < 120; n++) {
        if (gas) f.addGas(24, 20, 4, 0.05);
        f.shove(10 + n * 0.2, 20, 4, 1, 0, 30, 0.5, 0.8);
        f.step(dt, { ox: 0, oy: 0, t: n * dt });
      }
      return f.d;
    };
    const a = run(false);
    const b = run(true);
    for (let i = 0; i < a.length; i++) expect(b[i]).toBe(a[i]);
  });

  it('往上升：没有风也会往 −y 飘，重心往上挪，总量不变', () => {
    const f = new FogFluid(40, 40, { ...still, gas: { decay: 0, spread: 0, rise: 2 } });
    f.addGas(20, 25, 2, 1);
    const sumY = (): number => {
      let q = 0;
      for (let i = 0; i < f.g.length; i++) q += f.g[i] * Math.floor(i / f.w);
      return q / f.gasTotal();
    };
    const y0 = sumY();
    const g0 = f.gasTotal();
    for (let n = 0; n < 60; n++) f.step(dt);
    expect(sumY()).toBeLessThan(y0 - 1.5);
    expect(f.gasTotal()).toBeCloseTo(g0, 3);
  });

  it('挪窗口时毒气跟着世界走，新露出来的边没有毒气', () => {
    const f = new FogFluid(40, 30, { ...still, gas: { decay: 0, spread: 0 } });
    f.addGas(20, 15, 2, 1);
    const at = f.g[15 * 40 + 20];
    f.shift(3, 0);
    expect(f.g[15 * 40 + 17]).toBeCloseTo(at, 6);
    for (let y = 0; y < 30; y++) expect(f.g[y * 40 + 39]).toBe(0);
  });
});

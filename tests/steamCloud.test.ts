import { describe, expect, it } from 'vitest';
import { FogFluid, makeFogNoise } from '../src/rules/fogFluid';
import { Rng } from '../src/rules/rng';
import { cloudDensity, cloudDone, cloudRadius, cloudReach, cloudRelax, cloudStrength, stampCloud, type SteamCloud, type SteamCloudCfg } from '../src/rules/steamCloud';

const C: SteamCloudCfg = {
  radius: 750, peak: 1.3, growSec: 2.5, fadeSec: 7, brokenFadeSec: 1.5, linger: 1.5,
  edge: 0.4, lumps: 0.45, inner: 0.2, noisePx: 16, noiseDrift: 1.5, relax: 1.2, fadeRelax: 3.5,
  hold: 0.3, holdAfter: 1, nozzleR: 160,
};
const cloud = (o: Partial<SteamCloud> = {}): SteamCloud => ({ x: 600, y: 600, age: 10, fade: null, fadeDur: C.fadeSec, seed: 3, ...o });

describe('蒸汽陷阱的蒸汽团：钉在世界上，长大、停住、散掉', () => {
  it('从喷开始往外长，越长越慢，growSec 长满，之后不变', () => {
    let last = -1;
    for (let t = 0; t <= 3; t += 0.1) {
      const r = cloudRadius(cloud({ age: t }), C);
      expect(r).toBeGreaterThanOrEqual(last);
      last = r;
    }
    expect(cloudRadius(cloud({ age: 0 }), C)).toBe(0);
    // 前一半时间就长到八成以上
    expect(cloudRadius(cloud({ age: C.growSec / 2 }), C)).toBeGreaterThan(0.8 * C.radius);
    expect(cloudRadius(cloud({ age: C.growSec }), C)).toBe(C.radius);
    expect(cloudRadius(cloud({ age: 99 }), C)).toBe(C.radius);
  });

  it('长的时候快快往蒸汽靠，长满一会儿以后慢下来（推开的地方慢慢流回来），喷嘴周围一直快；散的时候整团一起快散', () => {
    expect(cloudRelax(cloud({ age: 1 }), C)).toEqual({ rate: C.relax, nozzle: C.relax });
    expect(cloudRelax(cloud({ age: C.growSec + C.holdAfter - 0.01 }), C).rate).toBe(C.relax);
    expect(cloudRelax(cloud({ age: C.growSec + C.holdAfter }), C)).toEqual({ rate: C.hold, nozzle: C.relax });
    expect(cloudRelax(cloud({ fade: 0.5 }), C)).toEqual({ rate: C.fadeRelax, nozzle: 0 });
  });

  it('机关立着时一直满浓；开始散以后 fadeDur 淡到 0，再过 linger 才拿掉', () => {
    expect(cloudStrength(cloud())).toBe(1);
    expect(cloudStrength(cloud({ fade: 0, fadeDur: 7 }))).toBe(1);
    expect(cloudStrength(cloud({ fade: 3.5, fadeDur: 7 }))).toBeCloseTo(0.5);
    expect(cloudStrength(cloud({ fade: 7, fadeDur: 7 }))).toBe(0);
    expect(cloudDone(cloud({ fade: 7, fadeDur: 7 }), C)).toBe(false);
    expect(cloudDone(cloud({ fade: 7 + C.linger, fadeDur: 7 }), C)).toBe(true);
    expect(cloudDone(cloud(), C)).toBe(false);
  });

  it('中间最浓（peak 上下 inner 成），边上起伏，reach 以外一点都没有', () => {
    const c = cloud();
    for (const n of [0, 0.5, 1]) {
      const v = cloudDensity(c, C, c.x, c.y, n);
      expect(v).toBeGreaterThanOrEqual(C.peak * (1 - C.inner) - 1e-9);
      expect(v).toBeLessThanOrEqual(C.peak * (1 + C.inner) + 1e-9);
    }
    const reach = cloudReach(c, C);
    for (const n of [0, 0.5, 1]) expect(cloudDensity(c, C, c.x + reach + 1, c.y, n)).toBe(0);
    // 同一个距离，噪声不同边就不一样远（不是正圆）
    const at = c.x + C.radius * 0.95;
    expect(cloudDensity(c, C, at, c.y, 0)).toBeGreaterThan(cloudDensity(c, C, at, c.y, 1));
  });

  it('加进原始浓淡取大的那个，不压低原来的；圈外的格子不动', () => {
    const w = 160;
    const h = 120;
    const cell = 12;
    const base = new Float32Array(w * h).fill(0.1);
    base[0] = 5;
    const noise = makeFogNoise(128, new Rng(4242));
    const c = cloud({ x: 80 * cell, y: 60 * cell });
    stampCloud(base, w, h, 0, 0, cell, c, C, noise, 128, 0);
    const mid = base[60 * w + 80];
    expect(mid).toBeGreaterThan(C.peak * (1 - C.inner) - 0.01);
    expect(base[0]).toBe(5);
    // 离中心比 reach 还远的格子还是原样
    const far = Math.ceil(cloudReach(c, C) / cell) + 2;
    expect(base[60 * w + Math.max(0, 80 - far)]).toBeCloseTo(0.1);
    // 散完的蒸汽团什么都不加
    const b2 = new Float32Array(w * h);
    stampCloud(b2, w, h, 0, 0, cell, cloud({ x: 80 * cell, y: 60 * cell, fade: 9, fadeDur: 7 }), C, noise, 128, 0);
    expect(b2.every((v) => v === 0)).toBe(true);
  });

  it('FogFluid.relax：圈里的浓淡往原始浓淡靠，圈外不动', () => {
    const f = new FogFluid(40, 30, { iters: 1, drag: 1, regen: 0, vort: 0, srcDecay: 1 });
    f.base.fill(1);
    f.d.fill(0);
    f.relax(20, 15, 6, 0.5);
    expect(f.d[15 * 40 + 20]).toBeCloseTo(0.5);
    expect(f.d[15 * 40 + 2]).toBe(0);
    // 浓过原始浓淡的也往下拉
    f.d.fill(3);
    f.relax(20, 15, 6, 0.5);
    expect(f.d[15 * 40 + 20]).toBeCloseTo(2);
  });
});

import { describe, expect, it } from 'vitest';
import { FORGE } from '../src/data/forge';
import { Pillar, PillarDropper, pickPillarSpot } from '../src/rules/forgePillars';
import { Rng } from '../src/rules/rng';

const C = FORGE.pillar;

describe('锻造室落锤：随机落的方形铁柱（2026-11-28）', () => {
  it('阶段按时间走：阴影预警 → 砸下来 → 压 2 秒 → 升回去 → 没了；砸到地那一帧报出来', () => {
    const p = new Pillar(0, 0, C);
    expect(p.phase).toBe('warn');
    expect(p.lift).toBe(1);
    expect(p.update(C.warnSec + C.dropSec + 0.01)).toEqual(['drop', 'down']);
    expect(p.lift).toBe(0);
    expect(p.solid).toBe(true);
    p.update(C.holdSec);
    expect(p.phase).toBe('rise');
    p.update(C.riseSec);
    expect(p.phase).toBe('gone');
    expect(p.solid).toBe(false);
  });

  it('阴影：预警时从小长到满，升起来时缩回去', () => {
    const p = new Pillar(0, 0, C);
    const s0 = p.shadow(C.shadowFrom);
    p.update(C.warnSec * 0.5);
    const s1 = p.shadow(C.shadowFrom);
    expect(s0).toBeCloseTo(C.shadowFrom);
    expect(s1).toBeGreaterThan(s0);
    p.update(C.warnSec * 0.5 + C.dropSec + C.holdSec + C.riseSec * 0.5);
    expect(p.phase).toBe('rise');
    expect(p.shadow(C.shadowFrom)).toBeLessThan(1);
  });

  it('推出脚印：外面贴着的、里面的都推到边外', () => {
    const p = new Pillar(0, 0, C);
    const h = C.half;
    expect(p.pushOut(h + 30, 0, 22)).toBeNull();
    const a = p.pushOut(h + 10, 0, 22);
    expect(a!.x).toBeCloseTo(h + 22);
    const b = p.pushOut(0, h - 5, 22);
    expect(b!.y).toBeCloseTo(h + 22);
  });

  it('落点在骑士周围那一圈里，多半在前进方向上；不能落的地方不落', () => {
    const rng = new Rng(7);
    let ahead = 0;
    for (let i = 0; i < 200; i++) {
      const s = pickPillarSpot(0, 0, 0, rng, C, () => true)!;
      const d = Math.hypot(s.x, s.y);
      expect(d).toBeGreaterThanOrEqual(C.ring[0] - 1e-6);
      expect(d).toBeLessThanOrEqual(C.ring[1] + 1e-6);
      if (Math.abs(Math.atan2(s.y, s.x)) <= (C.aheadDeg * Math.PI) / 180) ahead++;
    }
    expect(ahead / 200).toBeGreaterThan(0.6);
    expect(pickPillarSpot(0, 0, 0, rng, C, () => false)).toBeNull();
  });

  it('到点才落第一根；BOSS 战（active = false）不落新的', () => {
    const d = new PillarDropper(C);
    const rng = new Rng(3);
    let warns = 0;
    for (let t = 0; t < C.firstSec - 0.5; t += 0.1) warns += d.update(0.1, true, 0, 0, 0, rng, () => true).warns.length;
    expect(warns).toBe(0);
    for (let t = 0; t < 1; t += 0.1) warns += d.update(0.1, true, 0, 0, 0, rng, () => true).warns.length;
    expect(warns).toBe(1);
    const idle = new PillarDropper(C);
    let none = 0;
    for (let t = 0; t < 60; t += 0.1) none += idle.update(0.1, false, 0, 0, 0, rng, () => true).warns.length;
    expect(none).toBe(0);
  });
});

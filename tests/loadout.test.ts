import { describe, expect, it } from 'vitest';
import { UpgradeBook, statsFor, upgradePool } from '../src/rules/upgrades';
import { BOILER } from '../src/rules/backpack/boiler';

/** 锅炉背包（背包一号）一局能拿的升级 */
const UPGRADES = upgradePool(BOILER);
import { baseStats } from '../src/rules/stats';
import { Rng } from '../src/rules/rng';

describe('练武场改装台：任意调等级，从零重算属性（2026-11-28）', () => {
  it('从零重算的结果和一级级拿出来的一样', () => {
    const rng = new Rng(7);
    const a = new UpgradeBook(UPGRADES);
    const sa = baseStats();
    for (let n = 0; n < 40; n++) {
      const pick = a.roll(rng, 1, rng.next() < 0.3)[0] ?? a.roll(rng, 1, false)[0];
      if (!pick) break;
      a.take(pick.id, sa);
    }
    const b = new UpgradeBook(UPGRADES);
    for (const [id, lv] of Object.entries(a.levels())) b.set(id, lv);
    expect(statsFor(b)).toEqual(sa);
  });

  it('往下调就把那一级的效果去掉；调到 0 回到基础属性', () => {
    const b = new UpgradeBook(UPGRADES);
    b.set('gearbox', 1);
    b.set('damage', 3);
    const up = statsFor(b);
    expect(up.maxGear).toBe(5);
    expect(up.damageMul).toBeCloseTo(1.36, 6);
    b.set('gearbox', 0);
    b.set('damage', 1);
    const down = statsFor(b);
    expect(down.maxGear).toBe(baseStats().maxGear);
    expect(down.damageMul).toBeCloseTo(1.12, 6);
    for (const u of UPGRADES) b.set(u.id, 0);
    expect(statsFor(b)).toEqual(baseStats());
  });

  it('调的等级夹在 0 ~ 满级；全满就是每条都满', () => {
    const b = new UpgradeBook(UPGRADES);
    b.set('rocket', 9);
    b.set('cooler', -3);
    b.set('nope', 2);
    expect(b.levelOf('rocket')).toBe(3);
    expect(b.levelOf('cooler')).toBe(0);
    expect(b.levels().nope).toBeUndefined();
    for (const u of UPGRADES) b.set(u.id, u.levels.length);
    expect(b.hasLeft(false)).toBe(false);
    expect(b.hasLeft(true)).toBe(false);
    const s = statsFor(b);
    expect(s.rocketLv).toBe(3);
    expect(s.zeroLv).toBe(3);
    expect(s.slashLv).toBe(3);
  });
});

describe('攻速升级（2026-11-30 Jacky：每级 +15%）', () => {
  it('普通升级里有攻速，5 级，每级攻速倍数 +0.15，满级 1.75 倍', () => {
    const u = UPGRADES.find((x) => x.id === 'atkspeed');
    expect(u?.route).toBe('base');
    expect(u?.levels.length).toBe(5);
    const b = new UpgradeBook(UPGRADES);
    const s = baseStats();
    expect(s.attackSpeedMul).toBe(1);
    b.take('atkspeed', s);
    expect(s.attackSpeedMul).toBeCloseTo(1.15, 6);
    for (let i = 0; i < 4; i++) b.take('atkspeed', s);
    expect(s.attackSpeedMul).toBeCloseTo(1.75, 6);
    expect(b.take('atkspeed', s)).toBe(false);
    expect(statsFor(b).attackSpeedMul).toBeCloseTo(1.75, 6);
  });
});

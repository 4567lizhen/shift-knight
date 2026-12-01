import { describe, expect, it } from 'vitest';
import { BACKPACKS, DEFAULT_BACKPACK, backpackById, packStatDefaults } from '../src/rules/backpack';
import { BASE_UPGRADES, upgradePool } from '../src/rules/upgrades';
import { baseStats } from '../src/rules/stats';
import { BACKPACK_LOOK } from '../src/data/backpacks';

describe('背包注册表', () => {
  it('不认识的编号、没给编号都退回默认背包（锅炉）', () => {
    expect(DEFAULT_BACKPACK).toBe('boiler');
    expect(backpackById('nope').id).toBe('boiler');
    expect(backpackById(undefined).id).toBe('boiler');
    expect(backpackById('boiler')).toBe(BACKPACKS.boiler);
  });

  it('锅炉的升级池和拆分前那张表的顺序一模一样（抽卡按这个顺序，变了同一个种子抽出来的卡就变了）', () => {
    expect(upgradePool(backpackById('boiler')).map((u) => u.id)).toEqual([
      'gearbox', 'cooler', 'blast', 'rocket', 'zero', 'slash',
      'damage', 'range', 'atkspeed', 'maxhp', 'pickup', 'regen',
    ]);
  });

  it('共用属性只有 6 项、都是 base；背包的路线不是 base / mod，改造都是 mod', () => {
    expect(BASE_UPGRADES.map((u) => u.id)).toEqual(['damage', 'range', 'atkspeed', 'maxhp', 'pickup', 'regen']);
    expect(BASE_UPGRADES.every((u) => u.route === 'base')).toBe(true);
    for (const p of Object.values(BACKPACKS)) {
      expect(p.routes.every((u) => u.route !== 'base' && u.route !== 'mod')).toBe(true);
      expect(p.mods.every((u) => u.route === 'mod')).toBe(true);
    }
  });

  it('同一个编号不会在池里出现两次（背包的升级不能和共用属性撞名）', () => {
    for (const p of Object.values(BACKPACKS)) {
      const ids = upgradePool(p).map((u) => u.id);
      expect(new Set(ids).size).toBe(ids.length);
    }
  });

  it('每个背包的每条路线都有界面上的样子（BACKPACK_LOOK）', () => {
    for (const p of Object.values(BACKPACKS)) {
      const look = BACKPACK_LOOK[p.id];
      expect(look).toBeDefined();
      for (const u of p.routes) expect(look.routes[u.route]).toBeDefined();
    }
  });

  it('基础属性里有各背包自己属性的默认值', () => {
    const s = baseStats();
    for (const [k, v] of Object.entries(packStatDefaults())) expect((s as unknown as Record<string, unknown>)[k]).toBe(v);
    expect(s.heatMul).toBe(1);
    expect(s.rocketLv).toBe(0);
    expect(s.burnZone).toBe(false);
  });
});

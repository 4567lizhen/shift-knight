import { describe, expect, it } from 'vitest';
import { BACKPACKS, BACKPACK_SLOTS, DEFAULT_BACKPACK, backpackById, equippedPack, packStatDefaults, packUnlocked, packWearable } from '../src/rules/backpack';
import { PROGRESS_VERSION, emptyProgress, sanitizeProgress } from '../src/rules/levels';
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

describe('存档 v2（背包）', () => {
  it('比赛版的 v1 老存档读进来：原来的进度一样不丢，补上背包（锅炉、背着锅炉）和货币 0', () => {
    const v1 = { v: 1, entered: [0, 1], cleared: [0, 1], kills: { rat: 12 }, best: { '1:normal': 500 }, comics: [1], name: 'JACKY' };
    const p = sanitizeProgress(v1);
    expect(p.v).toBe(PROGRESS_VERSION);
    expect(p.cleared).toEqual([0, 1]);
    expect(p.kills).toEqual({ rat: 12 });
    expect(p.best).toEqual({ '1:normal': 500 });
    expect(p.name).toBe('JACKY');
    expect(p.packs).toEqual({ owned: ['boiler'], equipped: 'boiler', levels: {} });
    expect(p.currency).toBe(0);
  });

  it('v2 存档原样读回；坏掉的字段补成默认', () => {
    const p = sanitizeProgress({ v: 2, packs: { owned: ['boiler', 'pack2', 7], equipped: 'pack2', levels: { boiler: { a: 2, b: -1, c: 1.5 } } }, currency: 42.7 });
    expect(p.packs.owned).toEqual(['boiler', 'pack2']);
    expect(p.packs.equipped).toBe('pack2');
    expect(p.packs.levels).toEqual({ boiler: { a: 2 } });
    expect(p.currency).toBe(42);
    expect(sanitizeProgress({ packs: 'x', currency: -3 }).packs.equipped).toBe('boiler');
    expect(sanitizeProgress({ packs: 'x', currency: -3 }).currency).toBe(0);
  });

  it('背包二打通第一关解锁；内容没做出来之前背不上，背着它的存档退回锅炉', () => {
    const p = emptyProgress();
    expect(packUnlocked('boiler', p)).toBe(true);
    expect(packUnlocked('pack2', p)).toBe(false);
    p.cleared.push(1);
    expect(packUnlocked('pack2', p)).toBe(true);
    expect(packWearable('pack2', p)).toBe('pack2' in BACKPACKS);
    p.packs.equipped = 'pack2';
    expect(equippedPack(p)).toBe('pack2' in BACKPACKS ? 'pack2' : 'boiler');
    p.packs.equipped = 'nope';
    expect(equippedPack(p)).toBe('boiler');
  });

  it('背包界面上的每个背包都有样子（名字）', () => {
    for (const s of BACKPACK_SLOTS) expect(BACKPACK_LOOK[s.id]?.name).toBeTruthy();
  });
});

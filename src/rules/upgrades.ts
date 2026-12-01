import { baseStats, type PlayerStats } from './stats';
import type { Rng } from './rng';
import type { BackpackDef } from './backpack/types';

/**
 * 升级属于哪一类：'base' = 所有背包共用的 6 项属性，'mod' = 背包的机械改造，其余 = 背包自己的升级路线编号
 * （锅炉：'gearbox' / 'cooler' / 'blast'）。界面按这个找颜色、类别名、徽章（src/game/backpacks/look.ts）
 */
export type UpgradeRoute = string;

export interface UpgradeDef {
  id: string;
  route: UpgradeRoute;
  /** 每一级的英文标题和说明（游戏内文本全英文） */
  levels: { title: string; desc: string; apply: (s: PlayerStats) => void }[];
}

// 背包的路线每级效果不同（在各背包的文件里，src/rules/backpack/）；基础属性每级效果相同、可重复选。数值都是「假设」。
const repeat = (n: number, title: string, desc: string, apply: (s: PlayerStats) => void) =>
  Array.from({ length: n }, () => ({ title, desc, apply }));

/** 所有背包共用的 6 项属性升级 */
export const BASE_UPGRADES: readonly UpgradeDef[] = [
  { id: 'damage', route: 'base', levels: repeat(5, 'Sharpened Edge', 'Damage +12%', (s) => { s.damageMul += 0.12; }) },
  { id: 'range', route: 'base', levels: repeat(5, 'Long Reach', 'Attack range +10%', (s) => { s.rangeMul += 0.1; }) },
  // 2026-11-30 Jacky：「给人物加一个技能升级选项，就是升那个攻速，然后每一级升百分之十五的攻速」。几级照伤害、范围给 5 级（假设）
  { id: 'atkspeed', route: 'base', levels: repeat(5, 'Swift Blade', 'Attack speed +15%', (s) => { s.attackSpeedMul += 0.15; }) },
  { id: 'maxhp', route: 'base', levels: repeat(5, 'Reinforced Plate', 'Max HP +20 (and heal 20)', (s) => { s.maxHp += 20; }) },
  { id: 'pickup', route: 'base', levels: repeat(3, 'Energy Magnet', 'Pickup radius +30%', (s) => { s.pickupMul *= 1.3; }) },
  { id: 'regen', route: 'base', levels: repeat(3, 'Field Repairs', 'Regenerate 0.5 HP per second', (s) => { s.regenPerSec += 0.5; }) },
];

/**
 * 装着这个背包时一局里能拿的全部升级：背包的路线、背包的改造、共用属性，按这个顺序
 * （抽卡按这个顺序在没满级的里面抽，顺序变了同一个种子抽出来的卡就变了）
 */
export function upgradePool(pack: BackpackDef): readonly UpgradeDef[] {
  return [...pack.routes, ...pack.mods, ...BASE_UPGRADES];
}

export interface UpgradeChoice {
  id: string;
  /** 选了之后到第几级（从 1 开始） */
  nextLevel: number;
  /** 一共几级（升级卡上的等级灯数） */
  maxLevel: number;
  route: UpgradeRoute;
  title: string;
  desc: string;
}

/**
 * 升到第 level 级要选几次、各选哪一类（2026-11-27 Jacky：「玩到第三级、第六级，它是既可以升级一个基础的数值，也可以升级机械改造。
 * 机械改造是在升级数值之后蹦出来的」；原来这几级只出机械改造、顶掉普通升级）。普通的全满了就不出普通的，改造全满了就不出改造
 */
export function picksForLevel(level: number, everyLevels: number, baseLeft: boolean, modsLeft: boolean): ('base' | 'mod')[] {
  const out: ('base' | 'mod')[] = [];
  if (baseLeft) out.push('base');
  if (modsLeft && everyLevels > 0 && level % everyLevels === 0) out.push('mod');
  return out;
}

/** 记录每个升级当前几级，并负责出三选一。pool = 这一局能拿的升级（upgradePool(背包)） */
export class UpgradeBook {
  private readonly owned = new Map<string, number>();

  constructor(readonly pool: readonly UpgradeDef[]) {}

  levelOf(id: string): number {
    return this.owned.get(id) ?? 0;
  }

  /** 这一类（mods = 机械改造 / 其余）还有没满级的吗 */
  hasLeft(mods: boolean): boolean {
    return this.pool.some((u) => (u.route === 'mod') === mods && this.levelOf(u.id) < u.levels.length);
  }

  /** 从还没满级的升级里不重复地抽 count 个。mods = true 只抽机械改造，否则不抽机械改造 */
  roll(rng: Rng, count = 3, mods = false): UpgradeChoice[] {
    const pool = this.pool.filter((u) => this.levelOf(u.id) < u.levels.length && (u.route === 'mod') === mods);
    const picks: UpgradeChoice[] = [];
    const bag = [...pool];
    while (picks.length < count && bag.length > 0) {
      const i = Math.floor(rng.next() * bag.length);
      const u = bag.splice(i, 1)[0];
      const lv = this.levelOf(u.id);
      const def = u.levels[lv];
      picks.push({ id: u.id, nextLevel: lv + 1, maxLevel: u.levels.length, route: u.route, title: def.title, desc: def.desc });
    }
    return picks;
  }

  /** 每一条现在几级（没拿过的是 0） */
  levels(): Record<string, number> {
    return Object.fromEntries(this.pool.map((u) => [u.id, this.levelOf(u.id)]));
  }

  /**
   * 直接把一条调到 lv 级（夹在 0 ~ 满级），不改属性——改完用 statsFor 从零重算。
   * 练武场的改装台用（2026-11-28 Jacky：「玩家可以在这个控制台上自由改装自己的背包，包括所有的技能和升级」）
   */
  set(id: string, lv: number): void {
    const u = this.pool.find((x) => x.id === id);
    if (!u) return;
    const v = Math.max(0, Math.min(u.levels.length, Math.round(lv)));
    if (v === 0) this.owned.delete(id);
    else this.owned.set(id, v);
  }

  /** 选中一个升级，改写属性。返回是否成功。 */
  take(id: string, stats: PlayerStats): boolean {
    const u = this.pool.find((x) => x.id === id);
    if (!u) return false;
    const lv = this.levelOf(id);
    if (lv >= u.levels.length) return false;
    u.levels[lv].apply(stats);
    this.owned.set(id, lv + 1);
    return true;
  }
}

/**
 * 按现在每条几级，从基础属性重新算一遍（每一级的效果按顺序叠上去）。升级卡是一级级往上叠的，
 * 改装台能往下调，所以不能在旧属性上减，只能从零重算；和一级级 take 出来的结果一样
 */
export function statsFor(book: UpgradeBook): PlayerStats {
  const s = baseStats();
  for (const u of book.pool) {
    const lv = book.levelOf(u.id);
    for (let i = 0; i < lv; i++) u.levels[i].apply(s);
  }
  return s;
}

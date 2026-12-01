import { baseStats, type PlayerStats } from './stats';
import type { Rng } from './rng';

export type UpgradeRoute = 'gearbox' | 'cooler' | 'blast' | 'base' | 'mod';

export interface UpgradeDef {
  id: string;
  route: UpgradeRoute;
  /** 每一级的英文标题和说明（游戏内文本全英文） */
  levels: { title: string; desc: string; apply: (s: PlayerStats) => void }[];
}

// 三条 Shift 路线每级效果不同；基础属性每级效果相同、可重复选。数值都是「假设」。
const repeat = (n: number, title: string, desc: string, apply: (s: PlayerStats) => void) =>
  Array.from({ length: n }, () => ({ title, desc, apply }));

export const UPGRADES: readonly UpgradeDef[] = [
  {
    id: 'gearbox',
    route: 'gearbox',
    // 2026-11-27 Jacky：「改成变速箱第一级就解锁五档」（原来五档是第 3 级，要连拿三次变速箱，经常整局都拿不到）
    levels: [
      { title: 'Fifth Gear', desc: 'Unlocks gear 5: fastest, with a forward shockwave', apply: (s) => { s.maxGear = 5; } },
      { title: 'Quick Clutch', desc: 'Upshift hold time -40%', apply: (s) => { s.holdThresholdSec *= 0.6; } },
      { title: 'Rev Buffer', desc: 'Downshift overheat protection lasts twice as long', apply: (s) => { s.graceMul = 2; } },
    ],
  },
  {
    id: 'cooler',
    route: 'cooler',
    levels: [
      { title: 'Heat Sinks', desc: 'Heat build-up -20%', apply: (s) => { s.heatMul *= 0.8; } },
      { title: 'Idle Vent', desc: 'Gear 1 cools 60% faster', apply: (s) => { s.gear1CoolMul *= 1.6; } },
      { title: 'Emergency Purge', desc: 'Overheat lock time halved', apply: (s) => { s.lockCoolMul *= 2; } },
    ],
  },
  {
    id: 'blast',
    route: 'blast',
    levels: [
      { title: 'Bigger Bang', desc: 'Overheat blast radius +30%', apply: (s) => { s.blastRadiusMul *= 1.3; } },
      { title: 'Blast Shield', desc: 'Overheat self-damage -50%', apply: (s) => { s.selfDamageMul *= 0.5; } },
      { title: 'Scorched Earth', desc: 'Overheat leaves a burning zone for 3s', apply: (s) => { s.burnZone = true; } },
    ],
  },
  // 机械改造（每升 MODS.everyLevels 级出一次，只从这三条里抽）
  {
    id: 'rocket',
    route: 'mod',
    levels: [
      { title: 'Rocket Dash', desc: 'Upshift at the heat warning: launch like a missile, then explode bigger and harder', apply: (s) => { s.rocketLv = 1; } },
      { title: 'Magnet Bomb', desc: 'Parts from missile kills fly back to you after the blast. Each one heals', apply: (s) => { s.rocketLv = 2; } },
      { title: 'Shockwave Recall', desc: 'The missile blast sends a second wave back to you. Stay in gear 3 while overheated', apply: (s) => { s.rocketLv = 3; } },
    ],
  },
  {
    id: 'zero',
    route: 'mod',
    levels: [
      { title: 'Zero Gear', desc: 'Tap Shift in gear 1 to coast into gear 0: it charges for 1.2s, then fires at everything nearby', apply: (s) => { s.zeroLv = 1; } },
      { title: 'Spreading Fire', desc: 'Zero Gear range keeps growing while you fire, up to double', apply: (s) => { s.zeroLv = 2; } },
      { title: 'Bullet Time', desc: 'While Zero Gear charges and fires, everything but you slows down 5x', apply: (s) => { s.zeroLv = 3; } },
    ],
  },
  {
    id: 'slash',
    route: 'mod',
    levels: [
      // 2026-11-27 Jacky 重做：原来是「升到 4、5 档往前冲一段砍过去」
      { title: 'Whirlwind Slash', desc: 'Every upshift unleashes a 360 spin slash around you', apply: (s) => { s.slashLv = 1; } },
      { title: 'Overheat Frenzy', desc: 'The hotter you run, the faster you attack. Fastest while overheated', apply: (s) => { s.slashLv = 2; } },
      { title: 'Chain Slash', desc: 'Hold Shift with enemies ahead: leap foe to foe, untouchable, then a 360 slash', apply: (s) => { s.slashLv = 3; } },
    ],
  },
  { id: 'damage', route: 'base', levels: repeat(5, 'Sharpened Edge', 'Damage +12%', (s) => { s.damageMul += 0.12; }) },
  { id: 'range', route: 'base', levels: repeat(5, 'Long Reach', 'Attack range +10%', (s) => { s.rangeMul += 0.1; }) },
  // 2026-11-30 Jacky：「给人物加一个技能升级选项，就是升那个攻速，然后每一级升百分之十五的攻速」。几级照伤害、范围给 5 级（假设）
  { id: 'atkspeed', route: 'base', levels: repeat(5, 'Swift Blade', 'Attack speed +15%', (s) => { s.attackSpeedMul += 0.15; }) },
  { id: 'maxhp', route: 'base', levels: repeat(5, 'Reinforced Plate', 'Max HP +20 (and heal 20)', (s) => { s.maxHp += 20; }) },
  { id: 'pickup', route: 'base', levels: repeat(3, 'Energy Magnet', 'Pickup radius +30%', (s) => { s.pickupMul *= 1.3; }) },
  { id: 'regen', route: 'base', levels: repeat(3, 'Field Repairs', 'Regenerate 0.5 HP per second', (s) => { s.regenPerSec += 0.5; }) },
];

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

/** 记录每个升级当前几级，并负责出三选一。 */
export class UpgradeBook {
  private readonly owned = new Map<string, number>();

  levelOf(id: string): number {
    return this.owned.get(id) ?? 0;
  }

  /** 这一类（mods = 机械改造 / 其余）还有没满级的吗 */
  hasLeft(mods: boolean): boolean {
    return UPGRADES.some((u) => (u.route === 'mod') === mods && this.levelOf(u.id) < u.levels.length);
  }

  /** 从还没满级的升级里不重复地抽 count 个。mods = true 只抽机械改造，否则不抽机械改造 */
  roll(rng: Rng, count = 3, mods = false): UpgradeChoice[] {
    const pool = UPGRADES.filter((u) => this.levelOf(u.id) < u.levels.length && (u.route === 'mod') === mods);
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
    return Object.fromEntries(UPGRADES.map((u) => [u.id, this.levelOf(u.id)]));
  }

  /**
   * 直接把一条调到 lv 级（夹在 0 ~ 满级），不改属性——改完用 statsFor 从零重算。
   * 练武场的改装台用（2026-11-28 Jacky：「玩家可以在这个控制台上自由改装自己的背包，包括所有的技能和升级」）
   */
  set(id: string, lv: number): void {
    const u = UPGRADES.find((x) => x.id === id);
    if (!u) return;
    const v = Math.max(0, Math.min(u.levels.length, Math.round(lv)));
    if (v === 0) this.owned.delete(id);
    else this.owned.set(id, v);
  }

  /** 选中一个升级，改写属性。返回是否成功。 */
  take(id: string, stats: PlayerStats): boolean {
    const u = UPGRADES.find((x) => x.id === id);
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
  for (const u of UPGRADES) {
    const lv = book.levelOf(u.id);
    for (let i = 0; i < lv; i++) u.levels[i].apply(s);
  }
  return s;
}

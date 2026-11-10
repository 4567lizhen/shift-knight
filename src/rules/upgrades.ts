import type { PlayerStats } from './stats';
import type { Rng } from './rng';

export type UpgradeRoute = 'gearbox' | 'cooler' | 'blast' | 'base';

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
    levels: [
      { title: 'Quick Clutch', desc: 'Upshift hold time -40%', apply: (s) => { s.holdThresholdSec *= 0.6; } },
      { title: 'Launch Shift', desc: 'Every upshift dashes forward and damages enemies in the path', apply: (s) => { s.upshiftDash = true; } },
      { title: 'Fifth Gear', desc: 'Unlocks gear 5: fastest, with a forward shockwave', apply: (s) => { s.maxGear = 5; } },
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
  { id: 'damage', route: 'base', levels: repeat(5, 'Sharpened Edge', 'Damage +12%', (s) => { s.damageMul += 0.12; }) },
  { id: 'range', route: 'base', levels: repeat(5, 'Long Reach', 'Attack range +10%', (s) => { s.rangeMul += 0.1; }) },
  { id: 'maxhp', route: 'base', levels: repeat(5, 'Reinforced Plate', 'Max HP +20 (and heal 20)', (s) => { s.maxHp += 20; }) },
  { id: 'pickup', route: 'base', levels: repeat(3, 'Energy Magnet', 'Pickup radius +30%', (s) => { s.pickupRadius *= 1.3; }) },
  { id: 'regen', route: 'base', levels: repeat(3, 'Field Repairs', 'Regenerate 0.5 HP per second', (s) => { s.regenPerSec += 0.5; }) },
];

export interface UpgradeChoice {
  id: string;
  /** 选了之后到第几级（从 1 开始） */
  nextLevel: number;
  route: UpgradeRoute;
  title: string;
  desc: string;
}

/** 记录每个升级当前几级，并负责出三选一。 */
export class UpgradeBook {
  private readonly owned = new Map<string, number>();

  levelOf(id: string): number {
    return this.owned.get(id) ?? 0;
  }

  /** 从还没满级的升级里不重复地抽 count 个 */
  roll(rng: Rng, count = 3): UpgradeChoice[] {
    const pool = UPGRADES.filter((u) => this.levelOf(u.id) < u.levels.length);
    const picks: UpgradeChoice[] = [];
    const bag = [...pool];
    while (picks.length < count && bag.length > 0) {
      const i = Math.floor(rng.next() * bag.length);
      const u = bag.splice(i, 1)[0];
      const lv = this.levelOf(u.id);
      const def = u.levels[lv];
      picks.push({ id: u.id, nextLevel: lv + 1, route: u.route, title: def.title, desc: def.desc });
    }
    return picks;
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

import { BOILER, type BoilerStats } from './boiler';
import type { BackpackDef } from './types';
import type { ProgressData } from '../levels';

export type { BackpackDef } from './types';

/**
 * 背包注册表：加一个背包就在这里登记一行（BACKPACKS 一项 + PackStats 交一个它的属性类型）。
 * 界面上的样子在 src/data/backpacks.ts 的 BACKPACK_LOOK。
 */
export const BACKPACKS: Readonly<Record<string, BackpackDef>> = {
  boiler: BOILER,
};

/** 所有背包自己的属性合在一起（属性表是平的：没装的背包的属性停在默认值，不会被用到） */
export type PackStats = BoilerStats;

/** 默认背包（新存档、网址没指定、编号不认识时用） */
export const DEFAULT_BACKPACK = 'boiler';

/** 按编号取背包；不认识的编号退回默认背包 */
export function backpackById(id?: string | null): BackpackDef {
  return (id && BACKPACKS[id]) || BACKPACKS[DEFAULT_BACKPACK];
}

/** 所有背包自己属性的默认值合在一起（stats.ts 的 baseStats 用） */
export function packStatDefaults(): PackStats {
  return Object.assign({}, ...Object.values(BACKPACKS).map((p) => p.stats())) as PackStats;
}

/**
 * 背包界面上排的背包（按这个顺序）和怎么解锁（2026-12-01 Jacky：「新的背包就靠闯关来解锁……每打过一关就解锁一个新的背包」，
 * 「先只做背包二」）。clearLevel = 打通第几关解锁；null = 一开始就有。还没做出来的背包也在这里占位（BACKPACKS 里没有它），
 * 界面上照样显示，解锁了也背不上（等内容做出来）。
 */
export const BACKPACK_SLOTS: readonly { id: string; clearLevel: number | null }[] = [
  { id: 'boiler', clearLevel: null },
  // 背包二：内容等 Jacky 的设计档案
  { id: 'pack2', clearLevel: 1 },
];

/** 这个背包解锁没：一开始就有、打通了它要的那一关、或者存档里记着拥有（以后买的、送的） */
export function packUnlocked(id: string, p: ProgressData): boolean {
  const slot = BACKPACK_SLOTS.find((s) => s.id === id);
  if (p.packs.owned.includes(id)) return true;
  if (!slot) return false;
  return slot.clearLevel === null || p.cleared.includes(slot.clearLevel);
}

/** 能不能背上：解锁了、而且内容做出来了（注册表里有） */
export function packWearable(id: string, p: ProgressData): boolean {
  return id in BACKPACKS && packUnlocked(id, p);
}

/** 存档里正在背的背包；背不上（没解锁、内容没了）就退回默认背包 */
export function equippedPack(p: ProgressData): string {
  return packWearable(p.packs.equipped, p) ? p.packs.equipped : DEFAULT_BACKPACK;
}

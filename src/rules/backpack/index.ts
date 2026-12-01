import { BOILER, type BoilerStats } from './boiler';
import type { BackpackDef } from './types';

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

/**
 * 各背包在界面上的样子（规则在 src/rules/backpack/，这里只有名字、颜色、图）。和关卡的 LEVEL_LOOK 一样：加一个背包就加一项。
 * 共用属性（'base'）和机械改造（'mod'）的颜色、类别名在 UI.card（src/data/hud.ts），所有背包一样。
 */

/** 一条升级路线的样子 */
export interface RouteLook {
  /** 类别色（升级卡的宝石、等级灯、类别名；改装台、暂停菜单的等级灯） */
  color: number;
  /** 升级卡上的类别名 */
  label: string;
  /** 升级卡徽章：ui_card_glyphs 第几帧 */
  glyph: number;
  /** 徽章图里还没有这一帧时，退回背包剖面 ui_card_backpack 第几帧（按类别点亮那一块） */
  cutaway: number;
}

export interface BackpackLook {
  /** 背包名（英文，游戏里显示） */
  name: string;
  /** 背包界面上的一句话介绍（英文） */
  blurb: string;
  /** 背包界面上的图：[贴图编号, 帧]；没有就画剪影 */
  icon: [string, number] | null;
  /** 路线编号 → 样子 */
  routes: Record<string, RouteLook>;
}

export const BACKPACK_LOOK: Record<string, BackpackLook> = {
  boiler: {
    name: 'BOILER',
    blurb: 'Shifting up builds heat. Run hot, hit harder, and blow up when it overheats.',
    icon: ['ui_card_backpack', 0],
    // 背包剖面图的帧：0 全暗、1 变速箱齿轮（金）、2 冷却散热片（蓝）、3 爆破阀门烟囱（红）、4 核心（琥珀）。
    // 徽章 6–8 是三条路线（2026-11-30 Jacky：「也换成徽章」）
    routes: {
      gearbox: { color: 0xe8a93a, label: 'GEARBOX', glyph: 6, cutaway: 1 },
      cooler: { color: 0x5fb8ff, label: 'COOLER', glyph: 7, cutaway: 2 },
      blast: { color: 0xff4a1c, label: 'BLAST', glyph: 8, cutaway: 3 },
    },
  },
  // 背包二：名字、介绍、图等 Jacky 的设计档案（现在是占位）
  pack2: {
    name: 'BACKPACK II',
    blurb: 'Coming soon.',
    icon: null,
    routes: {},
  },
};

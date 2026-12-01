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
  /** 背包界面上的图：大图（放进右边大舷窗）、小图（放进列表那一行的小舷窗）；没有就用没解锁的剪影（BACKPACK_PAGE.locked） */
  art: { big: string; small: string } | null;
  /** 路线编号 → 样子 */
  routes: Record<string, RouteLook>;
}

export const BACKPACK_LOOK: Record<string, BackpackLook> = {
  boiler: {
    name: 'BOILER',
    blurb: 'Shifting up builds heat. Run hot, hit harder, and blow up when it overheats.',
    art: { big: 'ui_bp_pack_boiler', small: 'ui_bp_pack_boiler_s' },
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
    art: null,
    routes: {},
  },
};

/**
 * 背包界面（src/game/backpackPage.ts）的图、位置和颜色，单位美术像素。2026-12-01 Jacky 选 A「舷窗铭牌」，美术会话出的正式图 ui_bp_*
 * （行框 / 大舷窗 / 升级槽 / 等级灯 / 入口按钮 / 背包大小图 / 没解锁剪影；行框里放图、写字的空位，大舷窗、升级槽的窗口都记在 manifest 里）。
 * 钢板、标题牌、返回键、EQUIP 按钮沿用关卡选择那一套。素材缺一张就退回代码画的方块。
 * list：左边一列（每行 = 行框的高，gap 行距；行框 0 平常 / 1 选中 / 2 没解锁）。detail：右边大舷窗的位置、它和字之间的空、按钮离舷窗底多远；
 * upgrades：每个背包自己的局外升级（还没定内容，先画 slots 个空槽，每槽下面 lamps 颗灯，全灭）。entry：关卡选择右下角的入口（和左下返回键对称）
 */
export const BACKPACK_PAGE = {
  sheetId: 'ui_lvl_sheet',
  titleId: 'ui_lvl_title',
  backId: 'ui_lvl_back',
  buttonId: 'ui_menu_button',
  rowId: 'ui_bp_row',
  portholeId: 'ui_bp_porthole',
  slotId: 'ui_bp_slot',
  lampId: 'ui_bp_lamp',
  entryId: 'ui_bp_entry',
  /** 没解锁 / 还没做出来的背包用的剪影 */
  locked: { big: 'ui_bp_pack_locked', small: 'ui_bp_pack_locked_s' },
  dim: 0.82,
  sheetY: 44,
  titleDy: -22,
  back: [6, -24] as [number, number],
  /** 没有行框图时的行高、宽（代码画方块用） */
  list: { y: 4, gap: 8, w: 171, rowH: 63 },
  detail: { x: 184, y: 2, gap: 10, blurbDy: 22, buttonUp: 4 },
  upgrades: { gapY: 8, headH: 14, slots: 5, slotGap: 14, lamps: 3, lampGap: 12, lampDy: 2 },
  entry: { right: 8, bottom: 8 },
  rowColor: 0x1c1416,
  rowSel: 0x2c1e18,
  rowEdge: 0x5a4030,
  selEdge: 0xe8a93a,
  nameColor: 0xf0e2c0,
  textColor: 0xe6e1d8,
  dimColor: 0x8a7a68,
  headColor: 0x8a7a68,
  equipColor: 0xffd25a,
};

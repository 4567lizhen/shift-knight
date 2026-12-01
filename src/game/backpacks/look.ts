import { BACKPACK_LOOK } from '../../data/backpacks';
import { UI } from '../../data/hud';

/** 一条升级在界面上怎么画：类别色、类别名、徽章（ui_card_glyphs 第几帧；机械改造没有，用改造图标）、退回用的背包剖面帧 */
export interface UpgradeLook {
  color: number;
  label: string;
  glyph?: number;
  cutaway?: number;
}

/**
 * 按背包找一条升级的样子：共用属性、机械改造所有背包一样（UI.card）；背包自己的路线在 BACKPACK_LOOK。
 * 升级卡、改装台、暂停菜单都从这里拿，不再自己写路线编号
 */
export function upgradeLook(packId: string, route: string, id: string): UpgradeLook {
  const C = UI.card;
  if (route === 'base') return { color: C.color.base, label: C.label.base, glyph: C.glyphFrame[id], cutaway: C.backpackFrame.base };
  if (route === 'mod') return { color: C.color.mod, label: C.label.mod };
  const r = BACKPACK_LOOK[packId]?.routes[route];
  return r ? { color: r.color, label: r.label, glyph: r.glyph, cutaway: r.cutaway } : { color: 0xffffff, label: route.toUpperCase() };
}

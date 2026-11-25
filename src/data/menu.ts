// 主菜单（2026-11-25 Jacky：「去掉所有的这些操作提示，然后按照正常的开始游戏、设置、教学操作、退出游戏这四个按键来重新改一下主菜单」）。
// 背景（远处的高塔、近处骑士背影和农田庄园）和标题字等美术样图定了再换；按钮位置先放左下，样图里给按钮留的位置定了再对。
// 数都是屏幕像素（1280×720），会落在美术像素格上。假设。

export type MenuItemId = 'start' | 'settings' | 'howto' | 'quit';

export const MENU = {
  /** 按钮字用 Alagard（中世纪像素体），首字母大写比全大写好看 */
  items: [
    { id: 'start', label: 'Start' },
    { id: 'settings', label: 'Settings' },
    { id: 'howto', label: 'How to Play' },
    { id: 'quit', label: 'Quit' },
  ] as readonly { id: MenuItemId; label: string }[],
  /** 第一项的左边、竖直位置，每项间隔；字号（PxText 的 size） */
  x: 120,
  y: 430,
  gap: 62,
  size: 3,
  /** 没选中的颜色、选中的颜色（选中项左边还有一个小三角） */
  color: 0xb8b0a2,
  /** 标题（美术的标题字到了就不画这行） */
  title: { y: 150, size: 6 },
  /**
   * 背景（2026-11-25 Jacky 定「用样图 1」：远处冒黑烟的齿轮高塔、近处骑士背影举手眺望、夕阳下的农田庄园）。
   * 有 bgId 这张图就整张铺上；bgHasTitle = 图里已经画了 SHIFT KNIGHT 标题字，代码就不再画文字标题。
   * 会动的那几层（云、黑烟、齿轮、烟囱、灯光、毒液）美术拆好再接。
   */
  bg: { id: 'menu_bg', hasTitle: true },
  /**
   * Shift 也能操作菜单：短按换下一项，长按确认（和游戏里「短按降档、长按升档」同一套手感，不用写字教）。
   * 长按阈值和游戏里一样（SHIFT.holdThresholdSec）。
   */
  shiftNav: true,
  /** 「退出」：网页里浏览器不让页面自己关掉，退出 = 退出全屏 + 黑屏道别，按任意键回菜单 */
  quitText: 'THANKS FOR PLAYING',
} as const;

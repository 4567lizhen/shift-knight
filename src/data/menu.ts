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

/**
 * HOW TO PLAY 的图解页（2026-11-25 Jacky：「一页图解就够」）：2×2 四格，每格一个会动的小示意 + 键位图标 + 一行字（不超过三个词）。
 * 示意用游戏里真的骑士素材；脚跟火焰、背包核心、灰烟、爆炸环和局内一个画法。位置是屏幕像素，时间是秒，都是假设。
 */
export const HOWTO = {
  title: { y: 64, size: 3, text: 'How to Play' },
  /** 四格：左上角、宽高、间隔 */
  panel: { x: 150, y: 118, w: 476, h: 220, gapX: 28, gapY: 22, fill: 0x15121a, border: 0x3a3340 },
  /** 每格骑士站的位置（相对格子左上角）、标题字的位置 */
  knight: { x: 150, y: 150 },
  caption: { x: 300, y: 64, size: 2 },
  key: { x: 300, y: 128 },
  /** 第 1 格：每隔 stepSec 升一档，1 → 5 档后从头来 */
  gearUp: { stepSec: 0.6, text: 'Gear Up', key: 'HOLD SHIFT' },
  /** 第 2 格：每隔 stepSec 短按一下降一档，5 → 1 */
  gearDown: { stepSec: 0.7, text: 'Gear Down', key: 'TAP SHIFT' },
  /** 第 3 格：骑士每隔 stepSec 转一个方向 */
  steer: { stepSec: 0.4, text: 'Steer', key: 'MOUSE / WASD' },
  /** 第 4 格：热量 heatSec 秒涨满、闪 blinkSec 秒、炸 boomSec 秒 */
  heat: { heatSec: 2.2, blinkSec: 0.5, boomSec: 0.6, text: "Don't Overheat" },
  back: { y: 650, text: 'Back' },
} as const;

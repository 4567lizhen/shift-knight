// 主菜单（2026-11-25 Jacky：「去掉所有的这些操作提示，然后按照正常的开始游戏、设置、教学操作、退出游戏这四个按键来重新改一下主菜单」）。
// 背景（远处的高塔、近处骑士背影和农田庄园）和标题字等美术样图定了再换；按钮位置先放左下，样图里给按钮留的位置定了再对。
// 数都是屏幕像素（1280×720），会落在美术像素格上。假设。

export type MenuItemId = 'start' | 'board' | 'settings' | 'howto' | 'quit';

export const MENU = {
  /** 按钮字用 Alagard（中世纪像素体），首字母大写比全大写好看 */
  items: [
    { id: 'start', label: 'Start' },
    // 2026-11-29 Jacky：排行榜「可以直接在主菜单和结算界面进入」
    { id: 'board', label: 'Leaderboard' },
    { id: 'settings', label: 'Settings' },
    { id: 'howto', label: 'How to Play' },
    { id: 'quit', label: 'Quit' },
  ] as readonly { id: MenuItemId; label: string }[],
  /** 第一项的左边、竖直位置，每项间隔；字号（PxText 的 size） */
  x: 120,
  y: 404,
  gap: 58,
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
export type HowToPanelId = 'gearUp' | 'gearDown' | 'steer' | 'heat' | 'attack' | 'zero' | 'rocket' | 'slash';

/**
 * HOW TO PLAY 图解页（src/game/howToPage.ts）。2026-11-30 Jacky：「加入更多的详细操作方式，并将其中的美术更新到我们的最新版本」→
 * 两页：BASICS（升档、降档、转向、别过热）和 SKILLS（自动攻击 + 升级里三条改造的放法）。坐标都是屏幕像素，数都是假设
 */
export const HOWTO = {
  title: { y: 64, size: 3, text: 'How to Play' },
  /** 四格：左上角、宽高、间隔 */
  panel: { x: 150, y: 110, w: 476, h: 220, gapX: 28, gapY: 22, fill: 0x15121a, border: 0x3a3340 },
  /** 每格骑士站的位置（相对格子左上角，脚底）、标题字的位置 */
  knight: { x: 120, y: 188 },
  caption: { x: 300, y: 36, size: 2 },
  /** 三条改造的格子：左上角摆升级卡上的图标，右上角一块小牌子 skillTag（升级时选到才有） */
  icon: { x: 30, y: 30, scale: 2 },
  skillTag: 'LEVEL-UP SKILL',
  /**
   * 键位（教学关那套美术键帽）：键帽中心相对格子左上角；howDx 键帽右边写按法的字离键帽中心多远；
   * 转向那格鼠标在键位中心左边 mouseDx、WASD 倒 T 字的中间那列在右边 wasdDx
   */
  key: { x: 290, y: 80, howDx: 48, mouseDx: 70, wasdDx: 40 },
  pages: [
    ['gearUp', 'gearDown', 'steer', 'heat'],
    ['attack', 'zero', 'rocket', 'slash'],
  ] as readonly (readonly HowToPanelId[])[],
  pageNames: ['BASICS', 'SKILLS'] as readonly string[],
  cells: {
    /** 每隔 stepSec 升一档，1 → 5 档后从头来 */
    gearUp: { text: 'Gear Up', how: 'HOLD', stepSec: 0.6 },
    /** 每隔 stepSec 短按一下降一档，5 → 1 */
    gearDown: { text: 'Gear Down', how: 'TAP', stepSec: 0.7 },
    /** 骑士每隔 stepSec 转一个方向，刚转过来的 bankSec 秒换缓转倾身的图 */
    steer: { text: 'Steer', stepSec: 0.45, bankSec: 0.2, keyDy: 26 },
    /** 热量 heatSec 秒涨满、闪 blinkSec 秒、炸 boomSec 秒 */
    heat: { text: "Don't Overheat", heatSec: 2.2, blinkSec: 0.5, boomSec: 0.6 },
    /** 自动攻击：每 stepSec 升一档，圈（攻击距离）变大；够得着的木头人每秒被砍 swingsPerSec 下 */
    attack: { text: 'Auto Attack', how: 'RING = REACH', stepSec: 0.9, swingsPerSec: 2.2 },
    /** 零档射击：1 档滑 glideSec 秒 → 短按进 0 档、滑停 stopSec → 蓄力 chargeSec → 开火 fireSec */
    zero: { text: 'Zero Gear', how: 'TAP IN GEAR 1', icon: 'ui_mod_zero_1', skill: true, glideSec: 1.1, stopSec: 0.6, chargeSec: 1.0, fireSec: 1.3 },
    /** 火箭冲刺：热量涨 heatSec 秒到警戒线 → 按住 holdSec → 冲 dashSec（冲出 dashPx）→ 炸 boomSec → 歇 restSec */
    rocket: { text: 'Rocket Dash', how: 'HOLD WHEN HOT', icon: 'ui_mod_rocket_1', skill: true, heatSec: 1.6, holdSec: 0.35, dashSec: 0.4, dashPx: 120, boomSec: 0.6, restSec: 0.4 },
    /**
     * 过热斩击：前 spinSec 秒是「每次升档转一圈斩」（第 spinAt 秒按住）；后 chainSec 秒是连锁斩击：
     * 前面的指示区（半径 zoneR、半张角 zoneHalf）里有木头人，第 holdAt 秒按住 0.2 秒，一只只跳过去砍（每只 hopSec），最后转一圈
     */
    slash: {
      text: 'Overheat Slash', how: 'HOLD SHIFT', icon: 'ui_mod_slash_3', skill: true,
      spinSec: 1.8, spinAt: 0.6, chainSec: 2.4, holdAt: 0.5, hopSec: 0.22, zoneR: 150, zoneHalf: 0.5,
      howSpin: 'UPSHIFT = SPIN', howChain: 'FOES AHEAD: HOLD',
    },
  },
  /** 木头人（教学关那张图）：每格摆在骑士脚底的哪（相对，屏幕像素） */
  dummy: {
    id: 'enemy_px_dummy',
    hitId: 'enemy_px_dummy_hit',
    /** 比局内小一圈（格子里放得下） */
    scale: 0.72,
    attack: [[56, -4], [90, 10]] as readonly (readonly [number, number])[],
    zero: [[-78, -6], [92, -20], [118, 16]] as readonly (readonly [number, number])[],
    slash: [[100, 6], [165, -10], [230, 8]] as readonly (readonly [number, number])[],
  },
  /** 脚下的方向圈（局内那圈的缩小版）：半径 = r0 + perGear × 档位，上下压扁 squash，平时的透明度 alpha */
  ring: { r0: 20, perGear: 11, squash: 0.42, alpha: 0.5 },
  /** 翻页：◀ 名字 n / 2 ▶ 那一行的 y、箭头离屏幕中线多远 */
  nav: { y: 612, gap: 170 },
  back: { y: 670, text: 'Back' },
} as const;

/**
 * 主菜单背景的动画（2026-11-25，美术把样图 1 拆成 13 层，叠回去和 menu_bg 逐像素一致）。
 * Jacky 点名要动的：塔上的齿轮、烟囱、灯光、毒液，天上的云，黑暗笼罩的范围。其余不动。
 * 坐标和速度都是美术像素（1 个 = 屏幕 2 像素），动的东西都按整格走（完美像素）。数是假设。
 */
export const MENU_BACKDROP = {
  /** 有这张图（塔和地面那层）才用分层背景，没有就退回整图 menu_bg */
  sceneId: 'menu_scene',
  /** 云：往右飘（美术像素 / 秒），出了右边从左边绕回来 */
  clouds: [
    { id: 'menu_cloud_1', speed: 1.6 },
    { id: 'menu_cloud_2', speed: 1.1 },
  ],
  /** 黑暗笼罩（塔顶那团黑烟）：慢慢往右下推出去再退回来，一个来回 periodSec 秒，最多 dx / dy 格（美术会话：16 格以内不露底） */
  /**
   * 2026-11-25 Jacky 看了实际运行：「整个黑烟的那个体积晃动……搞得好像是整个天空都在晃一样」。
   * 接着纠正：「我不是让你去掉这个黑云，黑云本身看着还不错，我是让你去掉这个黑云的这个动态效果」。
   * 所以黑云照画（show），但不再整块往外推（enabled = false）
   */
  dark: { id: 'menu_dark', periodSec: 18, dx: 14, dy: 5, enabled: false, show: true },
  /**
   * 烟囱的烟。plumesId 有逐帧动画（美术在做：烟柱里的颜色往上滚，像毒液那样）就播它；只有静态图就摆静态图。
   * codePuffs：代码画像素烟团（2026-11-25 试过：圆泡泡、颜色比原画亮，看着不像烟，关掉）。
   * 黑烟 dark.enabled：第一版黑烟层底边是直角方块、混进了远处工厂烟囱的碎片，一推就露馅；2026-11-25 美术重做（654×365，放在 (-14,-5)），推到头也只露烟
   */
  plumesId: 'menu_plumes',
  codePuffs: false,
  smoke: {
    everySec: [0.45, 0.9] as [number, number],
    lifeSec: 3.2,
    rise: 46,
    drift: 14,
    /** 烟团半径从 r0 长到 r1（美术像素），分几档长，不连续缩放 */
    r0: 2,
    r1: 9,
    /** 深色底、亮边（朝夕阳那一侧）、快散时的颜色（从原画烟层里取的） */
    colors: { dark: 0x221c20, lit: 0x6f5247, fade: 0x423839 },
  },
  /**
   * 骑士的头发被风吹（2026-11-27 Jacky：「主角的头发需要有被风吹动的效果」）：美术帧条 menu_hair（16 帧，0 原样 → 15 吹到最远）。
   * 一阵风：先停在原样 restSec 秒（随机），按 fpsOut 帧 / 秒吹开，在最开处那几帧（flutter 往回 flutterBack 帧）抖 flutterTimes 下，再按 fpsBack 落回来。数是假设
   */
  hair: { id: 'menu_hair', restSec: [0.6, 2.2] as [number, number], fpsOut: 14, fpsBack: 9, flutterBack: 3, flutterTimes: 2 },
  gears: ['menu_gear_big', 'menu_gear_small'] as readonly string[],
  /** 齿轮转不转。2026-11-25 Jacky：「像齿轮那种就一定要就是避免，这做的实在是太差了」，停在第 0 帧 */
  gearsTurn: false,
  front: 'menu_front',
  /** 窗灯三批：各自亮 onSec 秒、灭 offSec 秒（随机），偶尔连闪两下 */
  lights: {
    ids: ['menu_lights_a', 'menu_lights_b', 'menu_lights_c'] as readonly string[],
    onSec: [1.5, 4.5] as [number, number],
    offSec: [0.08, 0.5] as [number, number],
    doubleChance: 0.3,
  },
  /**
   * 窗户冒火（2026-11-25 Jacky：「让那个工厂的窗户中冒出更多火焰的痕迹……像这种像素上的改动要做」）：
   * 美术逐帧画的 8 帧循环，16 扇窗，火舌从窗上沿往上舔。叠在窗灯上面、毒液下面。没有这张图就不画
   */
  fire: 'menu_fire',
  acid: 'menu_acid',
  logo: 'menu_logo',
} as const;

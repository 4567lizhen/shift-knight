// 新手教学关（2026-11-25 Jacky：「村庄我打算单独做一个场景，然后做一些木头人作为这个新手教学关卡来使用」）。
// 开新的一局先到村庄练一遍，练完进世界地图（第一次之后直接进地图，见 TUTORIAL.storageKey）。
// 不靠大段文字：屏幕上方一个键帽图标 + 一两个词（和 HOW TO PLAY 一样），地上一个一闪一闪的圈指着要去的地方。
// 坐标都是相对场地中心（骑士开局在中心、朝北），屏幕像素。数都是假设。

export type TutorialStepId = 'steer' | 'attack' | 'upshift' | 'downshift' | 'overheat' | 'exit';

export interface TutorialStep {
  id: TutorialStepId;
  /** 屏幕上方的键帽和下面的一两个词；key = null 不画键帽 */
  key: string | null;
  label: string;
}

export const TUTORIAL = {
  /** 练过一次就记在浏览器里，下次 START 直接进地图 */
  storageKey: 'sk_tutorial_done',
  // 2026-12-01 Jacky：木牌原来只写在教什么（Steer / Auto Attack…），没说玩家要做什么——很多人不知道要去碰旗、去砍稻草人。
  // 改成直接写要做的事（原来的课名：Steer / Auto Attack / Gear Up / Gear Down）。木牌按句子拉长，最宽约 600 屏幕像素，
  // 再宽左端就压到血条（血条右边到 336、右上角表盘从 1052 起）：所以句子要短，升降档不再写 Shift（左边键帽图、头顶提示都写着）
  steps: [
    { id: 'steer', key: 'MOUSE / WASD', label: 'Pass the flags' },
    { id: 'attack', key: null, label: 'Hit the dummies' },
    { id: 'upshift', key: 'HOLD SHIFT', label: 'Hold to gear up' },
    { id: 'downshift', key: 'TAP SHIFT', label: 'Tap to gear down' },
    // 2026-11-28 Jacky：过热这一步去掉（过热两遍也过不了关；过热留给正式关卡里自己体会）
    // 2026-11-28 Jacky：教完以后木牌写「准备好了就去城堡」，练武场里不停刷木头人给还不熟的人接着练（见 practice）
    // 2026-11-28 Jacky：原来那句太长，改成「Start your adventure」
    { id: 'exit', key: null, label: 'Start your adventure' },
  ] as readonly TutorialStep[],
  /**
   * 所有位置都在练武场的栅栏里（2026-11-25 Jacky：「现在场地太小了」→ 半径翻倍，内圈约 1100 屏幕像素，北边一个门口）：
   * ① 转向：依次穿过这几个圈（圈半径）。点位跟着场地放大 2 倍，三档跑一段要两三秒
   */
  waypoints: [[-520, -440], [520, -320], [0, 520]] as readonly [number, number][],
  waypointR: 70,
  /** ② 自动攻击：一排木头人，打倒 need 个；打倒的过 respawnSec 秒在原地重新立起来 */
  dummies: [[-420, -60], [-250, -160], [-85, -200], [85, -200], [250, -160], [420, -60]] as readonly [number, number][],
  attackNeed: 4,
  respawnSec: 3,
  /**
   * ③ 升到第几档算会了（从 1 档升一次）；④ 降档：升档那一步做完以后降过一次就算会了（见 village.ts 的 downDone）。
   * 2026-12-01 Jacky：「Shift Up 和 Shift Down 这两个操作只要完成一次就算完成，不要让玩家完成两次」（原来要升到 3 档、降回 1 档）
   */
  upGear: 2,
  /**
   * ⑤ 过热：一圈木头人围着 center，在这附近（near 以内）过热炸一次就算会了。这一步发热 × heatMul（不然要等十几秒）。
   * 一圈 ring 个、半径 ringR
   */
  cluster: { center: [0, 300] as [number, number], ring: 8, ringR: 110, near: 300, heatMul: 3 },
  /**
   * ⑥ 教完以后的自由练习（2026-11-28 Jacky）：练武场里随机位置不停刷木头人，场上最多 max 个；
   * 每 everySec 秒补一个，离骑士至少 awayFromKnight、两个之间至少 gap（屏幕像素），只刷在栅栏里 yardFrac 那一圈以内。数是假设
   */
  practice: { max: 15, everySec: 0.4, awayFromKnight: 180, gap: 70, yardFrac: 0.85, tries: 12 },
  /**
   * ⑦ 教完以后（最后一步 Start your adventure）地上一个白粉画的箭头，从骑士脚边指向场地正中的改装台（2026-12-01 Jacky：「在玩家完成教学之后，
   * 地面上再加一个引导箭头……指一下那个中间那个升级台，让玩家明白这游戏是可以升级的……是玩家可选的，玩家也可以直接选择离开竞技场，不要强迫玩家」）。
   * 开进过一次改装台就不再画；离台子 hideR 以内不画（已经到了）。dist：箭头尾巴离骑士脚下多远；len：整支多长；headLen / headW：箭头头部多长、半宽；
   * shaft：杆子半宽；squash：贴地压扁（和白粉圈一样）；alpha：一闪一闪的两档。屏幕像素，数是假设。
   * （2026-11-30 加的三个机械改造练习点 2026-12-01 Jacky 拿掉了：「你那个教学没有任何意义」）
   */
  benchGuide: {
    dist: 72,
    len: 180,
    headLen: 46,
    headW: 36,
    shaft: 7,
    squash: 0.8,
    hideR: 200,
    alpha: [0.75, 1] as [number, number],
    /**
     * 箭头本身就是工作台的标识（2026-12-01 Jacky 先要「箭头上面带这个工作台的这么一个小的 logo」，看了浮在空中的小图标后改成
     * 「把这个工作台的东西和箭头 UI 融合到一块儿，让箭头本身就是工作台的标识」，美术会话拼的三种摆法里选了 ①）：
     * 箭杆中间断开一段，空出来的地方画一个白粉工作台图案。图案正着放、不跟箭头转，贴地，和箭头同一档一闪一闪；
     * 断口中心在箭尾到箭颈正中，断开的长度 = 图案在箭头方向上占多长（按箭头在屏幕上的角度算，斜着时比横竖长）+ 前后各 gapPad 屏幕像素
     * （原来固定「最长边 × 1.24」，箭头斜 45° 时箭杆碰到图案的角）。
     * 图是美术会话画的 id（白粉单色，贴地不加黑边，锚点中心）；没到前画一个同样大小（placeholder 美术像素宽高）的白粉方框占位
     */
    chalk: { id: 'ui_tut_bench_chalk', gapPad: 6, placeholder: [23, 21] as [number, number] },
  },
  /** ⑥ 从练武场北门出去：目标点在圆心往北 exitY（屏幕像素） */
  exitY: -1200,
  exitR: 90,
  /** 每完成一步：停多久再出下一步（秒） */
  stepPause: 0.6,
  /**
   * 目标头顶上下跳的箭头（2026-12-01 Jacky：要有更显眼的提示告诉玩家现在该做什么）：转向那一步在现在要去的红旗上方，
   * 攻击那一步在每个还站着的稻草人头上。箭尖离目标贴图顶边 gap 屏幕像素，上下跳 bob 个美术像素（bobHz 次 / 秒）。
   * 图是美术会话画的 id（朝下的箭头、带黑边、锚点底边中点 = 箭尖）；没到前代码画一个奶白箭头 + 黑边占位。数是假设
   */
  targetArrow: { id: 'ui_tut_target_arrow', gap: 6, bob: 2, bobHz: 2.5 },
  /**
   * 骑士头顶的按键提示（2026-12-01 Jacky：「教学关在每一步都在玩家的屏幕，人物头顶显示当前玩家应该按什么键，怎么按（长按，短按）」）：
   * 转向那一步画鼠标 + WASD（做完就不画了，2026-12-01 Jacky：「第一步方向操作……完成之后，就应该从骑士的头上去掉」）；
   * 升档、降档画 Shift 键帽，旁边写 HOLD / TAP；自动攻击、出口这两步头顶不画：
   * 长按 = 键帽按下去停住、下面的条灌满（玩家没在按时自己演示：按下 holdDemo[0] 秒、松开 holdDemo[1] 秒）；
   * 短按 = 键帽一下一下快点（每秒 tapHz 下，每下按住 tapDownSec 秒）。
   * gap：提示的底边离骑士贴图顶边多远（屏幕像素，负数 = 往下压，贴图上面有空白）；wordGap：键帽和字之间；barH：长按条多高；depth：世界里的层级。数是假设
   */
  head: { gap: 10, wordGap: 8, tapHz: 2.5, tapDownSec: 0.14, holdDemo: [1.1, 0.5] as [number, number], barH: 4, depth: 40, word: { hold: 'HOLD', tap: 'TAP' } },
  /** 地上的目标圈：颜色、一圈几个点、闪的频率 */
  /** 地上的目标：白灰圈的颜色、旗子（现在要去的 / 后面的）、指路箭头的颜色、闪的频率 */
  marker: { color: 0xffe6a0, chalk: 0xf4efe0, flag: 0xd8402a, flagDim: 0x7a4a3a, dots: 28, blinkHz: 3 },
} as const;

/**
 * 村庄场景（src/game/village.ts；2026-11-25 Jacky 定稿：白天、纯自然的村边练武场 = 样图 ②「风车和小溪」+ 样图 ① 的大橡树）。
 * 屏幕像素，相对练武场圆心。groundHalf：草地铺多大（半宽、半高）；depth：草地、泥地在地牢地面上面、角色下面。
 * decor：栅栏外面的景，美术的图到了按这里摆（编号没有图就跳过）。位置照定稿概念图估的，图到了再对
 */
export interface VillageDecor {
  id: string;
  x: number;
  y: number;
  depth?: number;
  on?: string;
  above?: boolean;
  ground?: boolean;
  /** 位置读 manifest：[编号, 字段]，字段是 [x, y] 美术像素（相对练武场圆心）；读不到就用 x, y */
  from?: readonly [string, string];
}

export const VILLAGE = {
  groundHalf: [2400, 2200] as [number, number],
  depth: { grass: -9.7, yard: -9.6 },
  /**
   * x, y = 锚点（茅屋、风车、树都是底边中点）；depth 不写 = 按锚点 y 和骑士比前后。
   * on：叠在另一件上（风车扇叶的轴心对准塔身 manifest 里的 hub）；above：永远在骑士上面（树冠）；ground：贴地（树荫，锚点 + manifest offset）。
   * 2026-11-25 照定稿图摆：左上两间茅屋 + 风车，右上长农舍，东北角大橡树（树荫落进练武场东北角），北门那条土路两边留空。
   */
  decor: [
    // 北边：土路（锚点 = 接练武场北口；位置读美术登记的 offsetFromYardCenter）、茅屋、风车、长农舍
    { id: 'village_px_road', x: 0, y: -790, depth: -9.58, from: ['village_px_road', 'offsetFromYardCenter'] },
    { id: 'village_px_cottage_a', x: -1320, y: -612 },
    { id: 'village_px_flowers_rose', x: -1192, y: -596 },
    { id: 'village_px_flowers_rose', x: -1464, y: -554 },
    { id: 'village_px_cottage_b', x: -826, y: -1238 },
    { id: 'village_px_windmill', x: -366, y: -1432 },
    { id: 'village_px_windmill_blades', x: 0, y: 0, on: 'village_px_windmill' },
    { id: 'village_px_cottage_c', x: 668, y: -1396 },
    { id: 'village_px_firewood', x: 406, y: -1368 },
    // 东北：大橡树（树荫落进练武场东北角）
    { id: 'village_px_oak_shade', x: 1178, y: -672, ground: true },
    { id: 'village_px_oak_trunk', x: 1178, y: -672 },
    { id: 'village_px_oak_canopy', x: 1178, y: -672, above: true },
    // 东边：小溪（位置读美术登记的 at = 图左上相对圆心）+ 流动层 + 木桥（stream 的 bridgeAt）、干草捆
    { id: 'village_px_stream', x: 330, y: -1280, depth: -9.565, from: ['village_px_stream', 'at'] },
    { id: 'village_px_stream_flow', x: 330, y: -1280, depth: -9.56, from: ['village_px_stream', 'at'] },
    { id: 'village_px_bridge', x: 812, y: 550, from: ['village_px_stream', 'bridgeAt'] },
    { id: 'village_px_haybale', x: 1176, y: 428 },
    { id: 'village_px_haybale', x: 1104, y: 542 },
    // 西边：练武用的草靶和木剑架挨着栅栏外面，井
    { id: 'village_px_target', x: -1140, y: 228 },
    { id: 'village_px_swordrack', x: -1094, y: -416 },
    { id: 'village_px_well', x: -1442, y: 256 },
    // 南边：长凳和水桶（照定稿在西南）、石头、野花
    { id: 'village_px_bench', x: -1016, y: 982 },
    { id: 'village_px_barrel', x: -838, y: 1074 },
    { id: 'village_px_rock_big', x: -1568, y: 452 },
    { id: 'village_px_rock_flat', x: -880, y: 1226 },
    { id: 'village_px_rock_pebbles', x: -636, y: 1206 },
    { id: 'village_px_rock_jag', x: 534, y: 1266 },
    { id: 'village_px_rock_big', x: 1504, y: -1032 },
    { id: 'village_px_flowers_lupin', x: -1038, y: 1100 },
    { id: 'village_px_flowers_lupin', x: -486, y: 1200 },
    { id: 'village_px_flowers_daisy', x: 316, y: 1232 },
    { id: 'village_px_flowers_daisy', x: -1546, y: -186 },
    { id: 'village_px_flowers_buttercup', x: 922, y: 1054 },
    { id: 'village_px_flowers_buttercup', x: -1618, y: 752 },
    { id: 'village_px_flowers_buttercup', x: 1602, y: -272 },
    // 北边远景（天、远山、很远的城堡、山丘、一排树）：锚点 = 树根那一行，放在圆心往北 795 美术像素（栅栏外 245）；画在地面上面、物件下面，土路钻进树排后面
    { id: 'village_px_backdrop', x: 0, y: -1590, depth: -9.52 },
  ] as readonly VillageDecor[],
  /**
   * 彩旗：两根细木杆（village_px_bunting_pole）中间挂一串（gate / mid / long，两头挂点相距 76 / 120 / 168 美术像素）。
   * left = 左边那根杆的杆脚（美术像素，相对练武场圆心）；右杆在左杆往右一个跨度。杆都立在栅栏外面
   */
  bunting: [
    { id: 'village_px_bunting_gate', left: [-38, -565] },
    { id: 'village_px_bunting_long', left: [-84, 572] },
    { id: 'village_px_bunting_mid', left: [-450, -460] },
    { id: 'village_px_bunting_mid', left: [330, 460] },
  ] as readonly { id: string; left: [number, number] }[],
  /** 贴地的（树荫、小溪）、在骑士上面的（树冠）放哪一层 */
  layers: { ground: -9.55, above: 18 },
} as const;

/**
 * 村庄白天的「活气」（src/game/villageFx.ts；2026-11-25 Jacky：教学关「根本没法看……多用多维度的提升一下这个质感，别随便做几个敷衍了事」）。
 * 参考：Sea of Stars / Eastward 白天的村子——暖光、地上掠过的云影、风吹草、蝴蝶、鸟影、空中的光尘，都让画面「活」起来。
 * area：铺多大（相对练武场圆心的半宽、半高，屏幕像素）。数都是假设
 */
export const VILLAGE_FX = {
  area: [2300, 2100] as [number, number],
  depth: { flowers: -9.45, clouds: -9.3, tufts: -9.4, air: 19, warm: 14.95 },
  /** 整屏乘一层很淡的暖色（白天的阳光） */
  warm: { color: 0xfff6ea },
  /** 云影：几团、每团多大（美术像素）、多淡、每秒飘多远 */
  clouds: { count: 6, size: [420, 190] as [number, number], color: 0x2a3a5a, alpha: 0.09, speed: 16 },
  /** 草丛：多少丛、练武场里离栅栏多近才长（像素）、几种颜色（深 → 浅）、草尖颜色、风每秒几阵 */
  tufts: { count: 2400, yard: 0, edge: 70, colors: [0x2f5a24, 0x3f7a2c, 0x56923a] as readonly number[], tip: 0x9acb5a, windHz: 0.35 },
  /** 练武场泥地上的小石子：多少颗、颜色（暗边、本体、亮面）。2026-11-25 美术重出的泥地图里已经画了草丛和石子，这里和 tufts.yard 都设 0 */
  pebbles: { count: 0, colors: [0x6a4a2c, 0xb89a74, 0xe8d8b8] as readonly number[] },
  /**
   * 栅栏上挂的彩色三角旗（照定稿：东北、东南、西北各一串）：挂在第几段栅栏（manifest layout 的段号）、桩顶离地多高、
   * 绳子往下垂多少、旗子间距、颜色（美术像素）。美术的彩旗（village_px_bunting_*，见 VILLAGE.bunting）到了就不画这个
   */
  bunting: { segments: [[1, 2], [14, 16], [33, 35]] as readonly [number, number][], postH: 22, sag: 7, gap: 8, rope: 0x4a3420, colors: [0xd8402a, 0xf2a23a, 0xf2d04a, 0xf4ecd8, 0x4a8ad8, 0x6ab04a] as readonly number[] },
  flowers: { clusters: 380, colors: [0xf2c84a, 0xe86a6a, 0xf4f0e6, 0xb48ae0] as readonly number[], stem: 0x2f5a24, center: 0xfff4c8 },
  /** 光尘：同时几颗、往上飘多快、活多久、亮 / 暗两档颜色 */
  motes: { count: 36, rise: 10, life: [2.5, 5] as [number, number], colors: [0xfff4c8, 0xd8c890] as readonly number[] },
  butterflies: { count: 12, speed: 46, height: 18, colors: [0xf8f4e8, 0xf2c84a, 0xe8a0c8] as readonly number[], body: 0x3a2a20 },
  /** 鸟影：每隔多少秒一群、飞多快、影子多深 */
  /** 鸟群：每隔多少秒一群、飞多快、影子多深；lift = 鸟画在影子左上多远（鸟在高处） */
  birds: { everySec: [9, 16] as [number, number], speed: 320, alpha: 0.22, lift: [70, 150] as [number, number] },
  /**
   * 橡树落叶：多久掉一片、同时最多几片、落在哪一片（相对橡树锚点：左右半宽、往前 [近, 远]，屏幕像素；落叶从落点正上方 height 高处开始飘）、
   * 从多高落下、每秒落多少、左右荡多远多快、落地后留几秒
   */
  leaves: { ids: ['village_px_leaf_green', 'village_px_leaf_yellow'] as readonly string[], everySec: [0.5, 1.4] as [number, number], max: 14, spread: [240, [16, 110]] as [number, [number, number]], height: [220, 360] as [number, number], fall: 38, sway: 40, swayHz: 0.45, stay: 2.5 },
} as const;

/** 教学关屏幕上方的木牌（src/game/tutorialBoard.ts）。屏幕像素。颜色：木头深浅、黄铜、键帽。数都是假设 */
export const TUTORIAL_UI = {
  y: 40,
  h: 72,
  minW: 300,
  dropSec: 0.25,
  text: 0xf3e6c8,
  wood: { base: 0x7a4a24, base2: 0x6e4220, light: 0x9a6a3a, seam: 0x3a2412, grain: 0x5a3418, outline: 0x1e120a, brass: 0xc8a050, brassDark: 0x7a5a28, rivet: 0xf0d890, wood: 0x6e4220 },
  key: { face: 0xece4d2, down: 0xf3d9a4, side: 0x4a4038, light: 0xffffff },
  pip: { done: 0xffd27a, cur: 0xfff4c8, dim: 0x4a3a2a },
  stamp: { color: 0x9ad84a, edge: 0x1e3a12 },
  /**
   * 美术木牌（ui_tut_board）一行字放不下时拉长（2026-11-29 Jacky：「Start your adventure」去掉箭头、字放正中，需要的话把框拉长）：
   * 在美术像素 insertAt 两处（冠饰左右两边的木板，都切在两颗铆钉中间）各插 n 段 period 宽的木板（整段复制前面那一段，铆钉间距 10 格接得上）。
   * pad：字离空位左右两边至少多少屏幕像素
   */
  boardStretch: { period: 10, insertAt: [64, 166] as [number, number], pad: 14 },
} as const;

/**
 * 练武场正中的改装台（2026-11-28 Jacky：「教学的场地正中央加一个控制台，玩家可以在这个控制台上自由改装自己的背包，包括所有的技能和升级」）。
 * 定了的：改装只在练武场里有效，进正式关卡从零开始；开进台子周围的圈就暂停、弹改装面板（面板见 UI.workbench、src/game/workbenchPanel.ts）；
 * 台子是铁匠工作台（美术 village_px_workbench，Jacky 选的第 2 版概念图 docs/调研/练武场控制台/concept_a_2.png；没到前代码画占位）。
 * 坐标、半径是屏幕像素，相对场地中心。数是假设
 */
export const WORKBENCH = {
  id: 'village_px_workbench',
  /** 台子脚底在场地中心；骑士开局挪到它北边 startDy（开局朝北，背对台子跑出去，不会一开场就弹） */
  startDy: -180,
  /** 开进这个圈就弹（圈画成横 1、竖 squash 的椭圆，和地上的白粉圈一样）；关掉面板后要离开到 rearmR 以外，再开进来才会再弹 */
  ringR: 96,
  squash: 0.8,
  rearmR: 140,
  /** 台子本身挡路：脚底往上 dy 处一个椭圆（半宽 rx、半高 ry），骑士和木头人绕着走 */
  solid: { dy: -10, rx: 54, ry: 20 },
  /** 地上的圈：深褐色的断续点（像用炭条画的，和教学目标的白粉圈区分开；黄铜色在沙地上看不见），一呼一吸 */
  ring: { color: 0x3a2214, alpha: [0.55, 0.9] as [number, number], breatheHz: 0.8 },
  /** 没有美术图时代码画的占位台子（美术像素：宽、台面高、工具板高） */
  placeholder: { w: 50, table: 22, board: 38 },
} as const;

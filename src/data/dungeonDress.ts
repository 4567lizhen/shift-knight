/**
 * 地牢的场景套件（2026-11-29 美术会话交接，Jacky：「小摆件库要做……固定的小灯和带形状的光要做……逐帧的小动件，比如说火盆、滴水、蒸汽口也要做」）。
 * 贴地的碎石、骨头等已经烤进整张地面；这里是要代码摆的：会动的小件（火盆、蜡烛、火把、炉栅、蒸汽口、滴水）和月光斑。
 * 位置和地面上烤的烟熏、让出来的空地是配套的（raw/art/scene/dress_dungeon.json 的 fixtures，美术会话 tools/art/px_dress.py 出的）；
 * 重新摆地面（换种子、改规则）位置会跟着变，要一起换。dx、dy = 离场地圆心多少美术像素（世界坐标 = 圆心 + PIXEL.scale ×）。
 * 灯的位置、半径、颜色、亮度在 manifest 各自的 light 里（美术像素），数是美术的提议。
 */
export const DUNGEON_DRESS = {
  /** 平贴在地上的（炉栅、蒸汽口、滴水）：地面贴花（DECALS.depth = −9）之上、毒液（ACID_LOOK.depth = −8）之下 */
  flatDepth: -8.99,
  /** 站着的（火盆、蜡烛、火把）脚下的接地影子：贴花之上、平贴件之下 */
  groundDepth: -8.995,
  /** 播一遍、停这么多秒再播（其余的一直循环、各自从随机一帧开始，免得整齐划一） */
  pause: { dungeon_px_steam_vent: [3, 6], dungeon_px_drip: [2, 5] } as Record<string, [number, number]>,
  /** 带火的：灯光亮度跟着轻轻闪（×(1 ± amount)，两个频率叠起来，各盏错开） */
  fire: ['dungeon_px_brazier', 'dungeon_px_candles', 'dungeon_px_torch', 'dungeon_px_ember_grate', 'dungeon_px_ember_ring'] as readonly string[],
  flicker: { amount: 0.12, hz: [1.7, 4.3] as [number, number] },
  /** 月光斑（天花板圆铁栅漏下来的一格格亮块）：按加亮叠在地面上，颜色、不透明度是美术的提议 */
  moon: { id: 'dungeon_px_moonpatch', tint: 0x9ab8e0, alpha: 0.3 },
  /**
   * 月光柱（丁达尔效应，2026-11-29 Jacky：「月光能不能来点丁达尔效应？……不然的话，你光贴个贴图，然后在这打个光，感觉很奇怪」；
   * src/game/lightShafts.ts）：从每块月光斑往天花板拉一道斜光柱。距离是美术像素。2026-11-29 Jacky 试玩过：「挺好的」
   */
  shafts: {
    /** 光柱多高、从多高开始淡 */
    height: 150,
    fadeFrom: 0.5,
    /**
     * 月光从哪来：往上每高 1 像素，光源那头往左 0.3、往北 0.3（光从左上方斜着照下来）。影子往反方向（右下）倒，长约身高 × 0.42。
     * 原来只往左偏（y = 0），影子会是一条横线，看不出是人影；加了往北的分量，影子才往画面下方倒得开
     */
    light: { x: -0.3, y: -0.3 },
    /**
     * 亮度分档门槛和各档不透明度（加亮叠上去）。第一版最亮一档只有 0.17，暗处几乎看不出来；
     * 铁栅横竖都有铁条，沿斜线叠起来会被抹匀，所以亮带靠 shimmer 拉开（amount 大、条带窄）——2026-11-29 实机对比三版定的
     */
    levels: [0.04, 0.1, 0.17, 0.26] as [number, number, number, number],
    alphas: [0.08, 0.15, 0.23, 0.33] as [number, number, number, number],
    color: 0xa8c4ee,
    shimmer: { amount: 0.85, speed: 0.35, scale: 0.35 },
    /** 第一关的雾是一块块的，很多月光斑上面几乎没雾（实测 8 块里 5 块平均浓度不到 0.06），所以没雾时也留 60% */
    fog: { ref: 1.0, min: 0.6 },
    dust: { cell: 9, chance: 0.45, min: 0.08, alpha: 0.6, fall: 2.2, swirl: 0.8, color: 0xe4eeff },
    /**
     * 月光影子（2026-11-29 Jacky：「人和怪物从这个光照的地方走过去，应该在地上留下影子」）：只落在亮格子上，
     * 压暗 alpha；离光斑中心 range 以内的骑士、怪才算；「挡到多高」记到 zMax 为止。2026-11-29 Jacky 试玩后定了：「影子就这样定了吧」
     */
    shadow: { alpha: 0.7, range: 90, zMax: 96 },
    depthAboveLighting: 0.1,
    max: 4,
  },
  /** 能打碎的物件（箱子、油桶）离这些东西至少多远（屏幕像素） */
  propClear: 40,
  /** 69 处：火把 13、火盆 17、蜡烛 12、圆炉栅 7、方炉栅 4、蒸汽口 2、滴水 6、月光斑 8 */
  fixtures: [
    { id: 'dungeon_px_torch', dx: 1222, dy: -596 },
    { id: 'dungeon_px_torch', dx: 1361, dy: -154 },
    { id: 'dungeon_px_torch', dx: 1299, dy: 324 },
    { id: 'dungeon_px_torch', dx: 1123, dy: 742 },
    { id: 'dungeon_px_torch', dx: 793, dy: 1082 },
    { id: 'dungeon_px_torch', dx: 376, dy: 1298 },
    { id: 'dungeon_px_torch', dx: -43, dy: 1338 },
    { id: 'dungeon_px_torch', dx: -431, dy: 1273 },
    { id: 'dungeon_px_torch', dx: -760, dy: 1134 },
    { id: 'dungeon_px_torch', dx: -1069, dy: 830 },
    { id: 'dungeon_px_torch', dx: -1251, dy: 553 },
    { id: 'dungeon_px_torch', dx: -1367, dy: 106 },
    { id: 'dungeon_px_torch', dx: -1298, dy: -365 },
    { id: 'dungeon_px_brazier', dx: -999, dy: -935 },
    { id: 'dungeon_px_brazier', dx: -672, dy: -1164 },
    { id: 'dungeon_px_brazier', dx: -440, dy: -1276 },
    { id: 'dungeon_px_brazier', dx: -183, dy: -1337 },
    { id: 'dungeon_px_brazier', dx: 105, dy: -1339 },
    { id: 'dungeon_px_brazier', dx: 342, dy: -1306 },
    { id: 'dungeon_px_brazier', dx: 620, dy: -1205 },
    { id: 'dungeon_px_brazier', dx: 897, dy: -1028 },
    { id: 'dungeon_px_ember_ring', dx: 106, dy: -156 },
    { id: 'dungeon_px_moonpatch', dx: 199, dy: -823 },
    { id: 'dungeon_px_brazier', dx: 570, dy: 172 },
    { id: 'dungeon_px_moonpatch', dx: 596, dy: -172 },
    { id: 'dungeon_px_brazier', dx: -621, dy: 802 },
    { id: 'dungeon_px_moonpatch', dx: -13, dy: -1250 },
    { id: 'dungeon_px_ember_grate', dx: 919, dy: -474 },
    { id: 'dungeon_px_drip', dx: 690, dy: 935 },
    { id: 'dungeon_px_moonpatch', dx: 86, dy: 1076 },
    { id: 'dungeon_px_moonpatch', dx: -291, dy: 156 },
    { id: 'dungeon_px_drip', dx: -937, dy: 282 },
    { id: 'dungeon_px_ember_ring', dx: -227, dy: 860 },
    { id: 'dungeon_px_moonpatch', dx: -691, dy: -708 },
    { id: 'dungeon_px_ember_ring', dx: -209, dy: -712 },
    { id: 'dungeon_px_brazier', dx: -1223, dy: 110 },
    { id: 'dungeon_px_drip', dx: -671, dy: -204 },
    { id: 'dungeon_px_ember_ring', dx: 458, dy: -1029 },
    { id: 'dungeon_px_drip', dx: -998, dy: -556 },
    { id: 'dungeon_px_drip', dx: -435, dy: -1023 },
    { id: 'dungeon_px_moonpatch', dx: 928, dy: 250 },
    { id: 'dungeon_px_brazier', dx: 48, dy: 322 },
    { id: 'dungeon_px_ember_grate', dx: -612, dy: 414 },
    { id: 'dungeon_px_ember_grate', dx: 856, dy: 580 },
    { id: 'dungeon_px_brazier', dx: 1223, dy: -328 },
    { id: 'dungeon_px_ember_ring', dx: -1103, dy: 614 },
    { id: 'dungeon_px_brazier', dx: -331, dy: 1193 },
    { id: 'dungeon_px_ember_grate', dx: 452, dy: 505 },
    { id: 'dungeon_px_brazier', dx: -230, dy: -338 },
    { id: 'dungeon_px_steam_vent', dx: 180, dy: 753 },
    { id: 'dungeon_px_moonpatch', dx: 863, dy: -825 },
    { id: 'dungeon_px_brazier', dx: 1225, dy: 39 },
    { id: 'dungeon_px_ember_ring', dx: -1161, dy: -222 },
    { id: 'dungeon_px_ember_ring', dx: 353, dy: -442 },
    { id: 'dungeon_px_steam_vent', dx: 440, dy: 1178 },
    { id: 'dungeon_px_drip', dx: -252, dy: 503 },
    { id: 'dungeon_px_brazier', dx: 927, dy: -124 },
    { id: 'dungeon_px_candles', dx: 598, dy: 1029 },
    { id: 'dungeon_px_candles', dx: -1030, dy: -3 },
    { id: 'dungeon_px_candles', dx: -400, dy: -150 },
    { id: 'dungeon_px_candles', dx: 33, dy: 101 },
    { id: 'dungeon_px_candles', dx: -809, dy: -981 },
    { id: 'dungeon_px_candles', dx: 1113, dy: -569 },
    { id: 'dungeon_px_candles', dx: -302, dy: 90 },
    { id: 'dungeon_px_candles', dx: 637, dy: -2 },
    { id: 'dungeon_px_candles', dx: -851, dy: 189 },
    { id: 'dungeon_px_candles', dx: -251, dy: 486 },
    { id: 'dungeon_px_candles', dx: -568, dy: 619 },
    { id: 'dungeon_px_candles', dx: 869, dy: 49 },
  ] as readonly { id: string; dx: number; dy: number }[],
};

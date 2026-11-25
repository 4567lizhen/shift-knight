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
  steps: [
    { id: 'steer', key: 'MOUSE / WASD', label: 'Steer' },
    { id: 'attack', key: null, label: 'Auto Attack' },
    { id: 'upshift', key: 'HOLD SHIFT', label: 'Gear Up' },
    { id: 'downshift', key: 'TAP SHIFT', label: 'Gear Down' },
    { id: 'overheat', key: 'HOLD SHIFT', label: 'Overheat!' },
    { id: 'exit', key: null, label: 'To the Castle' },
  ] as readonly TutorialStep[],
  /**
   * 2026-11-25 村庄美术到了以后，所有位置都收进练武场的栅栏里（内圈半径约 520 屏幕像素，北边一个门口）：
   * ① 转向：依次穿过这几个圈（圈半径）
   */
  waypoints: [[-260, -220], [260, -160], [0, 260]] as readonly [number, number][],
  waypointR: 70,
  /** ② 自动攻击：一排木头人，打倒 need 个；打倒的过 respawnSec 秒在原地重新立起来 */
  dummies: [[-300, -40], [-180, -110], [-60, -140], [60, -140], [180, -110], [300, -40]] as readonly [number, number][],
  attackNeed: 4,
  respawnSec: 3,
  /** ③ 升到第几档算会了；④ 降回第几档 */
  upGear: 3,
  downGear: 1,
  /**
   * ⑤ 过热：一圈木头人围着 center，在这附近（near 以内）过热炸一次就算会了。这一步发热 × heatMul（不然要等十几秒）。
   * 一圈 ring 个、半径 ringR
   */
  cluster: { center: [0, 160] as [number, number], ring: 8, ringR: 110, near: 300, heatMul: 3 },
  /** ⑥ 从练武场北门出去：目标点在圆心往北 exitY（屏幕像素） */
  exitY: -600,
  exitR: 90,
  /** 每完成一步：停多久再出下一步（秒） */
  stepPause: 0.6,
  /** 地上的目标圈：颜色、一圈几个点、闪的频率 */
  marker: { color: 0xffe6a0, dots: 28, blinkHz: 3 },
} as const;

/**
 * 村庄场景（src/game/village.ts；2026-11-25 Jacky 定稿：白天、纯自然的村边练武场 = 样图 ②「风车和小溪」+ 样图 ① 的大橡树）。
 * 屏幕像素，相对练武场圆心。groundHalf：草地铺多大（半宽、半高）；depth：草地、泥地在地牢地面上面、角色下面。
 * decor：栅栏外面的景，美术的图到了按这里摆（编号没有图就跳过）。位置照定稿概念图估的，图到了再对
 */
export const VILLAGE = {
  groundHalf: [1600, 1300] as [number, number],
  depth: { grass: -9.7, yard: -9.6 },
  decor: [
    { id: 'village_px_cottage_1', x: -820, y: -520 },
    { id: 'village_px_cottage_2', x: -560, y: -760 },
    { id: 'village_px_cottage_3', x: 640, y: -760 },
    { id: 'village_px_windmill', x: -180, y: -900 },
    { id: 'village_px_windmill_blades', x: -180, y: -1000, depth: 6 },
    { id: 'village_px_oak_trunk', x: 860, y: -260 },
    { id: 'village_px_oak_canopy', x: 860, y: -420, depth: 30 },
    { id: 'village_px_well', x: -760, y: 260 },
    { id: 'village_px_haystack', x: 720, y: 380 },
    { id: 'village_px_bench', x: -620, y: 560 },
    { id: 'village_px_barrel', x: -700, y: 520 },
    { id: 'village_px_creek', x: 820, y: 700, depth: -9.5 },
    { id: 'village_px_bridge', x: 820, y: 700 },
    { id: 'village_px_backdrop', x: 0, y: -1150, depth: -9.65 },
  ] as readonly { id: string; x: number; y: number; depth?: number }[],
} as const;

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
  /** ① 转向：依次穿过这几个圈（圈半径） */
  waypoints: [[0, -380], [320, -660], [-260, -920]] as readonly [number, number][],
  waypointR: 70,
  /** ② 自动攻击：一排木头人，打倒 need 个；打倒的过 respawnSec 秒在原地重新立起来 */
  dummies: [[-320, -1180], [-200, -1260], [-80, -1300], [40, -1300], [160, -1260], [280, -1180]] as readonly [number, number][],
  attackNeed: 4,
  respawnSec: 3,
  /** ③ 升到第几档算会了；④ 降回第几档 */
  upGear: 3,
  downGear: 1,
  /**
   * ⑤ 过热：一圈木头人围着 center，在这附近（near 以内）过热炸一次就算会了。这一步发热 × heatMul（不然要等十几秒）。
   * 一圈 ring 个、半径 ringR
   */
  cluster: { center: [0, -1750] as [number, number], ring: 8, ringR: 120, near: 300, heatMul: 3 },
  /** ⑥ 走到北边的城门（场地正上方的出入口） */
  exitR: 120,
  /** 每完成一步：停多久再出下一步（秒） */
  stepPause: 0.6,
  /** 地上的目标圈：颜色、一圈几个点、闪的频率 */
  marker: { color: 0xffe6a0, dots: 28, blinkHz: 3 },
} as const;

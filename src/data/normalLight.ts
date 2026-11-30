/**
 * 人物法线打光（2026-11-29，Jacky：「给人物上像素的法线贴图……区分出人物身上的阴影结构，增加人物的立体感」，点头「先接骑士试」）。
 * 法线图是 PixelLab 出的（tools/art/px_normals.py，清单 src/data/normalMaps.ts）；规则 src/rules/normalLight.ts；着色器 src/game/normalLight.ts。
 * 只在有光照的关（村庄是白天、没开光照，不打）。数都是假设，Jacky 看了定。
 */
export const NORMAL_LIGHT = {
  enabled: true,
  /** 一次最多算几盏灯（含骑士自己的主光） */
  maxLights: 6,
  /** 法线光占多少：0 = 和现在一样的平光，1 = 全按法线 */
  strength: 0.9,
  /**
   * 明暗拉开多少：亮度倍数再取这个次方。半兰伯特很柔，原样（1）在游戏里几乎看不出来（2026-11-29 实测：朝灯的面只亮两成、背灯的暗三成）
   */
  gamma: 2.2,
  /** 亮度倍数夹在这之间（背灯那面最暗压到几成、朝灯那面最亮提到几倍） */
  lo: 0.4,
  hi: 1.7,
  /**
   * 对比用的几档强度（网址 ?nlight=a / d / c；不写 = 上面的 lo / hi，也就是 a）。2026-11-29 夜里实测骑士身上的平均亮度（平光 = 100%）：
   * a 85%（5 档时比周围地面还暗）、d 94–95%、c 102–103%（只提亮不压暗，和平光几乎看不出差别）。详见 docs/调研/骑士动作与打光/结论.md
   */
  presets: { a: [0.4, 1.7], d: [0.8, 1.6], c: [1.0, 1.7] } as Record<string, readonly [number, number]>,
  /** 环境（不看方向的那部分）的权重：越大越接近平光 */
  ambient: 0.12,
  /** 场景里的灯离地多高（屏幕像素）：越低越像从侧面照，明暗越重 */
  height: 36,
  /**
   * 骑士自己的灯（LIGHTING.knight）：灯心在他身上，照不出方向。当成一盏「在他前方 fwd、离地 height」的主光，
   * 权重 = 灯的亮度 × weight（会跟着闪烁一起变）
   */
  keyLamp: { fwd: 90, height: 70, weight: 0.9 },
  /** 灯心离骑士脚底这么近的不算方向光（热量灯、升档光、过热闪光，都从身上照出来） */
  skipNear: 40,
  /** 按美术像素算（一格 = PIXEL.scale 个屏幕像素），不出现比一格还细的明暗 */
  snapToArt: true,
} as const;

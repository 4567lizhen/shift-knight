// 像素版画面参数（2026-11-23 起全游戏改原生像素画，参照 Eastward 的方向）。
// 规格见 docs/规范/美术规范.md「像素版规格」。下面的数都是样板间用的初值（假设），要在样板间上看了再调。

/** 1 个美术像素 = 屏幕 scale×scale。位置、镜头都对齐到这个格子 */
export const PIXEL = {
  scale: 2,
} as const;

/**
 * 站在地上的东西（骑士、怪、BOSS、道具）按脚底的 y 排前后：越靠下越在前面。
 * 深度 = actors + y / 世界高度，落在 [actors, actors + 1) 之间；地面层、光照图、特效层都在这个区间外面。
 */
export const DEPTH = {
  actors: 5,
} as const;

/**
 * 围墙和出入口的像素素材。有 gateId 就在每个出入口两侧摆门柱（带警示灯），不再画几何门柱；
 * useBlocks 为 true 且有 blockId，就沿圆周摆墙段代替几何墙（第一版墙段像一排柱子，见美术记录）。
 */
export const WALL = {
  gateId: 'gate_px',
  blockId: 'wall_px_block',
  /** 第一版墙段（一排独立方柱）关过；2026-11-23 第二版是能无缝拼接的矮墙，打开试 */
  useBlocks: true,
  seed: 5,
  /** 墙段脚底离圆心：场地半径 + 墙厚 × 这个比例 */
  footFrac: 0.35,
  /** 墙画在站立物体下面一点（矮墙，不挡人） */
  depthBelowActors: 0.5,
  /**
   * 出入口两侧摆不摆门柱。2026-11-24 关：现在的门柱顶上带灯，看着像路灯，
   * Jacky 要的是昏暗地牢、「不要出现路灯这种不合时宜的场景设计」。出入口靠墙上的缺口和地上的毒绿光认。
   * 美术会话重做地牢版出入口后再打开。
   */
  gatePosts: false,
} as const;

/** 地砖：tile_px_ground 是一张精灵条，每帧一种变体，随机铺 */
export const GROUND = {
  tileId: 'tile_px_ground',
  tileSize: 32,
  seed: 11,
  /** 第 0 帧（最素的那块）的权重，其余每种 1 */
  baseWeight: 4,
} as const;

/** 场景道具：manifest 里编号以 prefix 开头的都会被散放进场地。样板间里只是装饰，不挡路 */
export const PROPS = {
  prefix: 'prop_px_',
  seed: 7,
  count: 40,
  /** 两个道具之间至少隔这么远（屏幕像素） */
  minGap: 150,
  /** 开局位置附近留空 */
  centerClear: 420,
  /** 出入口两侧留空（度） */
  gateClearDeg: 16,
  /** 只摆在离圆心 [内, 外] × 场地半径 的环带里 */
  ring: [0.3, 0.93] as [number, number],
  /** 不摆的道具。路灯：Jacky 2026-11-24 说地牢里不该有路灯 */
  exclude: ['prop_px_lamp'] as readonly string[],
  /** 离腐蚀液边缘至少这么远（屏幕像素），道具不泡在液里 */
  acidClear: 50,
} as const;

/**
 * 腐蚀液的样子（玩法数值在 balance.ts 的 ACID）。现在是代码画的占位，美术会话出了地牢版的图再换。
 * 颜色用毒绿：跟怪身上的改造件、出入口来怪的光是同一种东西（提议，待 Jacky 确认）。
 */
export const ACID_LOOK = {
  /** 地砖（-10）之上、地面图层（-5）和怪物残骸之下 */
  depth: -8,
  /** 都是不透明色（叠在一起的椭圆不会叠深）：外圈暗边 → 液面 → 中间亮的一块 → 左上一点反光（光从左上来） */
  rimColor: 0x16290f,
  rimWidth: 8,
  bodyColor: 0x2c6e1d,
  coreColor: 0x4fb52f,
  coreScale: 0.45,
  glintColor: 0xd8ffc8,
  /** 一摊发一盏绿光：半径 = 外接圆 × radiusMul，亮度带一点慢慢的起伏 */
  light: { radiusMul: 1.6, intensity: 0.55, flicker: 0.15, flickerHz: 0.35 },
  /** 冒泡：每摊每隔这么多秒冒一个，泡的半径 */
  bubbleEverySec: [0.35, 1.1] as [number, number],
  bubbleRadius: [5, 12] as [number, number],
  bubbleLife: 0.5,
  /** 骑士站在里面：脚下每秒冒几缕烟；踩进去那一下溅多少 */
  fizzPerSec: 30,
  splash: 10,
  /** 站在里面时骑士身上的绿色闪烁（每秒几次） */
  tint: 0x9cff7a,
  tintHz: 8,
} as const;

/**
 * 灯光：整屏先铺一层环境色（乘法，压暗），再在光源处叠亮。
 * 光照图用半分辨率画，放大 2 倍后正好对齐美术像素。
 * 光照图之上的东西（刀光、火花、命中星、能量球、骑士核心）不受影响，看起来就是自己在发光。
 */
export const LIGHTING = {
  enabled: true,
  /**
   * 环境色：越暗越有氛围，但小怪和地面预警要看得清。
   * 2026-11-24 Jacky：「整体环境压暗」，第一关是昏暗地牢。从 0x8c8095（约 55% 亮）压到约 28%（假设，等地牢目标画面定了再对）
   */
  ambient: 0x48424f,
  depth: 15,
  /** offsetY：光心离骑士脚底多高（屏幕像素，负数朝上） */
  knight: { radius: 300, color: 0xffe2b0, intensity: 0.9, offsetY: -30 },
  /** 骑士身上的热量光：半径和亮度随热量变大，颜色跟热量色 */
  heat: { radiusMin: 90, radiusMax: 220, intensityMin: 0.25, intensityMax: 0.9, offsetY: -44 },
  gate: { radius: 260, intensity: 0.9 },
  shell: { radiusMul: 1.6, intensity: 0.8 },
  burn: { radiusMul: 1.3, intensity: 0.6 },
  /** 过热爆炸的闪光，按剩余时间衰减 */
  overheat: { radius: 520, intensity: 1, sec: 0.35 },
  /** 离镜头中心超过这么远的光源不画 */
  cullDistance: 1100,
} as const;

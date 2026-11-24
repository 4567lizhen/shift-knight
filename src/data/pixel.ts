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

/**
 * 地砖：一张精灵条，每帧一种变体，随机铺。
 * 2026-11-24 换成地牢石板 tile_px_dungeon_floor（12 种 64×64，每格随机挑一种，平均分配）。
 * 美术会话说**不要翻转**：石缝只画在每块的右边和下边，翻了会双缝或没缝。旧的 tile_px_ground 留在 manifest 里没删。
 */
export const GROUND = {
  tileId: 'tile_px_dungeon_floor',
  /** 帧大小以 manifest 的 frameWidth 为准；这个只是没写时的退路 */
  tileSize: 64,
  seed: 11,
  /** 第 0 帧的权重，其余每种 1（旧地砖第 0 帧最素，给 4；地牢石板平均分配，给 1） */
  baseWeight: 1,
  /** 每块随机水平 / 垂直翻转。地牢石板不能翻（见上） */
  flip: false,
} as const;

/**
 * 地面零碎：manifest 里 decal_px_ 开头的图（碎石、废铁、苔藓斑、排水格……），平贴在地上，
 * 在所有站立的东西下面、不排前后，随机翻转，同一张撒很多次。避开腐蚀液。
 * 每种撒几张 = counts 里写的，没写就 countEach（数量是假设）。
 */
export const DECALS = {
  prefix: 'decal_px_',
  seed: 13,
  countEach: 25,
  /** 排水格这种显眼的少放 */
  counts: { decal_px_drain: 8 } as Record<string, number>,
  minGap: 70,
  /** 只撒在离圆心 [0, 外] × 场地半径 以内 */
  outer: 0.95,
  acidClear: 20,
  /** 地砖（-10）之上、腐蚀液（-8）之下 */
  depth: -9,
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
 * 地牢的空气（2026-11-24 按目标画面 A）：雾 + 暗角。数都是假设，对着 A 看过一眼，没试玩。
 */
export const ATMOSPHERE = {
  fog: {
    enabled: true,
    /** 生成的噪声图边长（格），每格画成 texelArtPx 个美术像素 */
    textureSize: 128,
    texelArtPx: 2,
    color: 0xc8d2c0,
    /** 比屏幕四边多铺这么多，震屏时不露边 */
    pad: 64,
    /** 两层：跟地面滚动的比例（>1 显得更近）、每秒飘多远、透明度 */
    layers: [
      { seed: 31, parallax: 1, driftX: 7, driftY: -2, alpha: 0.6 },
      { seed: 47, parallax: 1.12, driftX: -5, driftY: 1.5, alpha: 0.4 },
    ],
  },
  /** 暗角：边缘最暗处的不透明度，inner = 从中心多大范围开始变暗（相对半屏高） */
  vignette: { enabled: true, strength: 0.6, inner: 0.55 },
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
  ambient: 0x444650,
  depth: 15,
  /** offsetY：光心离骑士脚底多高（屏幕像素，负数朝上） */
  /** 2026-11-24 按目标画面 A：骑士的光更暖、更小、更弱（原来 300 / 0xffe2b0 / 0.9，看着像打了一盏白灯） */
  knight: { radius: 260, color: 0xffc890, intensity: 0.6, offsetY: -30 },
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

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
  /**
   * 平躺在地上的东西（能量球、打碎的箱子残骸、倒下的怪）：地面光照图（actors − 0.01）之上、贴地流体雾（actors − 0.008）之下——
   * 雾会盖住它们（2026-11-28 Jacky：「它不会知道其他的东西……地上的这些残骸……掉落物、这些经验值，它都不会遮挡」）。
   * 原来分别在 actors − 0.007 / − 0.005 / − 0.003，都在雾上面
   */
  onGround: 5 - 0.009,
} as const;

/**
 * 围墙和出入口的像素素材。墙段沿圆周排、转到切线方向、墙面朝场内；出入口的拱门同样转向场内，罩在墙的缺口上。
 * 2026-11-24 换成地牢版（美术会话）：墙段 wall_px_dungeon（4 种，24×27，任意顺序都接得上），拱门 gate_px_dungeon（86×86，锚点在底边中间，洞里黑、带一盏毒绿光）。
 * 旧的 wall_px_block、gate_px（顶上带灯，像路灯）留在 manifest 里，不再用。
 */
export const WALL = {
  gateId: 'gate_px_dungeon',
  blockId: 'wall_px_dungeon',
  useBlocks: true,
  seed: 5,
  /** 墙段脚底离圆心：场地半径 + 墙厚 × 这个比例 */
  footFrac: 0.35,
  /** 墙画在站立物体下面一点（矮墙，不挡人） */
  depthBelowActors: 0.5,
  /** 每个出入口摆一座拱门（有 gateId 的图才摆）。2026-11-27 出入口去掉了，不再用 */
  gateArches: true,
} as const;

/**
 * 北半圈的高墙（风格定稿 A3，2026-11-24 美术会话出的图）：墙面 wall_px_high 竖直摆、不转，
 * 一段段沿圆弧排，每段底边贴着圆，越往两侧越往下错开（台阶式），看得出场地是圆的。南半圈墙在镜头和场地之间，只露矮墙顶（WALL.blockId）。
 * 北边的出入口是嵌在墙上的下水道出口，南边的是地上的圆形下水道口。数是假设，对着截图调。
 */
export const HIGH_WALL = {
  /**
   * 整条北墙（2026-11-24 Jacky 点头的改版）：wall_px_full，墙脚在图的底边；第 x 列对应墙脚圆弧上的弧长 x − fullCenterCol（美术像素，中间那列是正北），
   * 墙脚半径 fullArcRadiusArt 美术像素，正好盖住 ±55°。一列一列沿圆弧往下错开整数像素贴，不分段、不平铺；墙一直通到镜头顶上，不再要后墙砖和墙后机械。
   * 有它就用它；没有才退回下面一段段的墙面 faceId。
   */
  fullId: 'wall_px_full',
  fullArcRadiusArt: 1403,
  fullCenterCol: 1351,
  /**
   * 砌进墙里的齿轮（2026-11-24 Jacky 点头的样张 2，美术会话给的接法）：每组一张「床」（拱石 + 齿槽，锚点 = 大齿轮轴心）、
   * 一个大齿轮、一个中齿轮（倒着播，齿正好咬合），都竖直贴、不跟墙的列错开。
   * 按墙脚弧长 s（美术像素，正北 0）放，大齿轮轴心比墙脚高 lift；火花在两轴连线上、离大齿轮轴心 sparkR 的地方。
   */
  gearGroups: [
    { s: -640, bed: 'wall_px_gearbed_l' },
    { s: -215, bed: 'wall_px_gearbed_l' },
    { s: 215, bed: 'wall_px_gearbed_r' },
    { s: 640, bed: 'wall_px_gearbed_r' },
  ] as readonly { s: number; bed: string }[],
  gearBigId: 'mach_px_gear_solid_huge',
  gearMidId: 'mach_px_gear_solid_mid',
  gearLiftArt: 92,
  gearSparkArt: 79,
  faceId: 'wall_px_high',
  /**
   * 从正上方往两边多少度以内用高墙。72° 时 −30° / −150° 两个出入口那里墙太陡、只剩一条窄柱（美术会话截图看的），
   * 改成 55°：只有正上方的出入口是墙上的下水道出口，−30° / −150° 改用地上的下水道口（出入口位置不动，不改玩法）。
   */
  spanDeg: 55,
  /** 墙脚离圆心 = 场地半径 + footOut（贴着地面的圆边，中间不露出场外的地） */
  footOut: 6,
  /** 墙面各帧的权重（素墙 / 中间竖管 / 铆钉铁板 = 2:1:1，美术会话建议） */
  frameWeights: [2, 1, 1] as readonly number[],
  /** 相邻两段最多往下错开多少屏幕像素；太陡的地方段距自动变窄，段和段叠一点 */
  maxStep: 40,
  /**
   * 墙上的下水道出口：有新版（砌进墙的拱石 + 原来的铆钉铜环 + 涌出的毒液，8 帧动画）就用新版。
   * 2026-11-27 下水道（墙上的出口、地上的口子）全部去掉，下面这几项不再用（Jacky：「下水道在游戏中融合的极其的差劲」）
   */
  outletIds: ['gate_px_sewer_wall2', 'gate_px_sewer_wall'] as readonly string[],
  outletId: 'gate_px_sewer_wall',
  holeId: 'gate_px_sewer_floor',
  /** 地上的下水道口（锚点在图中间）离场地边缘往里多远 */
  holeInset: 80,
  /** 下水道口贴在地上：地砖、零碎、腐蚀液之上，地面图层之下 */
  holeDepth: -7.5,
  /**
   * 骑士靠近北墙时镜头往上抬，墙和墙后机械整个进画面（A3 里墙加机械占屏幕上面约四成）。
   * 离北边墙脚 range 以内开始抬，贴墙时抬 max（屏幕像素）。假设，对着截图调
   */
  cameraLift: { max: 120, range: 650 },
} as const;

/**
 * 墙后的大机械：左右两组镜像，摆在顶上出入口两边，从墙顶露出来（被墙挡住下半截）。
 * x 是离场地中心线的水平距离（屏幕像素，左边那组；右边那组自动镜像），dy 是相对那个位置墙顶的上下偏移（正数往下 = 埋得更深）。
 * 大齿轮和中齿轮咬在一起：中齿轮在大齿轮靠里那侧，倒着转、按半径比转得快；咬合点在大齿轮外缘，那里时不时崩火花、响一声。
 */
export const MACHINERY = {
  hugeId: 'mach_px_gear_huge',
  midId: 'mach_px_gear_mid',
  /** 齿尖半径（美术像素，美术会话量的）和两个齿轮的齿咬进去多少 */
  hugeR: 79,
  midR: 53,
  meshArt: 4,
  huge: { x: 520, dy: -24 },
  statics: [
    { id: 'mach_px_pipe_tall', x: 330, dy: 30 },
    { id: 'mach_px_pipe_tall', x: 640, dy: 60 },
    { id: 'mach_px_pipe_v', x: 130, dy: 40 },
    { id: 'mach_px_chain', x: 700, dy: -60 },
    { id: 'mach_px_box', x: 760, dy: 30 },
    { id: 'mach_px_piston', x: 880, dy: 50 },
    { id: 'mach_px_pipe_elbow', x: 990, dy: 20 },
  ] as readonly { id: string; x: number; dy: number }[],
} as const;

/**
 * 北边高墙和机械后面的后墙砖（wall_px_back，横竖都能无缝平铺，比墙面暗一档）：填满墙后那条黑带，一直往上铺。
 * 底边藏在高墙后面（离墙脚往上 hideAbove），画在机械后面。
 */
export const BACK_WALL = {
  id: 'wall_px_back',
  /** 从墙脚往上铺多高（屏幕像素） */
  height: 1100,
  hideAbove: 40,
} as const;

/**
 * 天花板水管（ceil_px_long，近景剪影，画在最上层）：每根挂在场地里某一点 F 的正上方 heightPx 处，
 * 按 parallax 倍率跟镜头走（越靠近镜头动得越快），所以屏幕上看起来比 F 更靠外；漏液从破口落到 F（地面层）上，下落轨迹往那里收。
 * 只摆在北边（墙和机械那一带的上空），A3 里水管在画面上沿。位置、高度都是假设。
 */
export const CEILING = {
  /** 2026-11-25 Jacky：「去掉场景中天花板上面的水管，现在这些水管非常的挡视野，而且没有任何意义」→ 关掉（素材留着） */
  enabled: false,
  id: 'ceil_px_long',
  parallax: 1.15,
  /** 挂多高：骑士贴着北墙（镜头上抬）时，水管落在屏幕最上面一条，不挡打斗（A3 里水管只在画面上沿） */
  heightPx: 560,
  /**
   * 压成暗剪影（素材本身偏亮）。原来乘到约 9%，地面亮回来以后成了压在战场中间的黑方块（调研 01、03、10 都点到）；
   * 2026-11-24「光」提到约 25%，剪影里还看得出管子的明暗（试过 33%，像几根棕色横梁压在战场上）。假设，对着截图调
   */
  tint: 0x403c48,
  depth: 30,
  pipes: [
    { deg: -116, inset: 150, flip: false },
    { deg: -64, inset: 150, flip: true },
    // 正上方那根横在下水道出口前面、挡住出口，2026-11-24 去掉
  ] as readonly { deg: number; inset: number; flip: boolean }[],
  /**
   * 2026-11-24 Jacky：「在这个场景中加入一些天花板上的一些细节，这样就可以显示出来我们的人物其实是在地底下」（照 A3 的样子）。
   * 美术会话出了一套（直管、双管、横梁、弯管、三通、电缆、铁链）。直管两头是平切的，不能单独一根悬在半空：
   * 按固定种子在整个场地上空摆 runs.count 排，每排是同一种直件首尾相接 lengths 节（比一屏还长，像从屏幕外伸进来），
   * 排尾有时压一个弯管或三通，横梁下面有时挂铁链或一捆电缆。数是假设。
   */
  runs: {
    count: 12,
    seed: 17,
    minGap: 1300,
    /** 2026-11-24「光」：0.05–0.88 → 0.78–0.95，挪到靠墙的外圈，不再横在战斗上空（A3 里管子只在画面上沿、贴着墙） */
    ring: [0.78, 0.95] as [number, number],
    lengths: [3, 5] as [number, number],
    straight: ['ceil_px_pipe_a', 'ceil_px_pipe_b', 'ceil_px_beam', 'ceil_px_long'] as readonly string[],
    accents: ['ceil_px_elbow', 'ceil_px_tee'] as readonly string[],
    accentChance: 0.6,
    beamHang: ['ceil_px_chain', 'ceil_px_cables'] as readonly string[],
    beamHangChance: 0.7,
  },
  /** 挡在骑士头上时变淡：离骑士（屏幕上）fadeDist 以内从 1 降到 minAlpha，不挡打斗 */
  fade: { fadeDist: 180, minAlpha: 0.18 },
  drip: {
    everySec: [0.8, 1.8] as [number, number],
    fallSec: 0.55,
    /** 液滴大小（屏幕像素）和颜色 */
    w: 4,
    h: 8,
    color: 0x7cff4f,
    splashLife: 0.35,
    splashR: 12,
  },
} as const;

/** 墙上齿轮咬合处的火花、响声和灯 */
export const WALL_GEARS = {
  /** 咬合处每隔这么多秒崩一次火花、响一声；每次多少颗 */
  sparkEverySec: [2.5, 6] as [number, number],
  sparkCount: [10, 18] as [number, number],
  /** 离骑士多远以内才放声音、震屏 */
  hearDistance: 1000,
  clankTrauma: 0.06,
  /** 每组一盏暖光（让齿轮在暗处看得见），崩火花时闪亮 */
  light: { radius: 260, intensity: 0.3, color: 0xffb46a, flash: 0.9, flashSec: 0.35 },
  /** 砌进墙里的齿轮：大齿轮轴心再一盏常亮的暖色弱光（美术会话：两次火花之间齿轮几乎看不见） */
  idle: { radius: 200, intensity: 0.32, color: 0xffa860 },
} as const;

/**
 * 地砖：一张精灵条，每帧一种变体，随机铺。
 * 2026-11-24 换成地牢石板 tile_px_dungeon_floor（12 种 64×64，每格随机挑一种，平均分配）。
 * 美术会话说**不要翻转**：石缝只画在每块的右边和下边，翻了会双缝或没缝。旧的 tile_px_ground 留在 manifest 里没删。
 */
/**
 * 墙脚暗影（2026-11-24 Jacky 要「墙和地面衔接的这个部分更加自然」，主线想的办法之一）：
 * 地面靠墙的一圈往外越来越暗，像墙挡住了光、地面贴着墙根有积灰，墙看起来是立在地上的，不是贴上去的。
 * 画进地面那张图里：从场地边缘往里 width 屏幕像素，分 steps 圈，每圈叠 alpha。假设，对着截图调。
 */
export const WALL_FOOT = { width: 90, steps: 12, alpha: 0.085, color: 0x000000 } as const;

/**
 * 按图算的液体（美术会话画的整张图，和地面同大同对齐）：毒液层 acid_px_full（伤人；判定、倒影、波纹都按它的不透明度）、
 * 积水层 water_px_full（不伤人，只做倒影和波纹；积水本身已经画在地面里）。
 */
export const LIQUID = {
  acidId: 'acid_px_full',
  waterId: 'water_px_full',
  /** 趟积水：波纹颜色、溅起的水花颜色、每次几滴 */
  waterRipple: 0xaab8c8,
  waterSplash: 0x8a9aa8,
  waterSplashN: 2,
  /**
   * 按毒液图找一摊摊毒液（poolsFromMask）：每隔 step 个图像素取一点（4 = 8 世界像素），少于 minCells 个取样点的碎点不算一摊。
   * 2880×2880 的图找出 45 摊左右，最大的外接圆半径约 130 世界像素
   */
  pools: { step: 4, minCells: 3 },
} as const;

export const GROUND = {
  /**
   * 整张地面（2026-11-24 Jacky 点头的改版）：tile_px_floor_full，2880×2880 美术像素、不重复、没有格子，场地圆心在图正中。
   * 有它就直接用它（按美术像素裁成圆），不再铺格子；没有才退回下面的地砖。
   */
  fullId: 'tile_px_floor_full',
  /**
   * 整张地面裁到多大（美术像素）。2026-11-24 美术会话把一整圈压顶石画进了地面（半径 1403–1431，两层石头、不分段，1431 以外全黑），
   * 东、西、南三面就不再摆一段段转着的矮墙 wall_px_dungeon（Jacky 说的「长方形堆起来」）；北边照旧被高墙盖住。
   */
  cutRadiusArt: 1432,
  tileId: 'tile_px_dungeon_floor',
  /** 帧大小以 manifest 的 frameWidth 为准；这个只是没写时的退路 */
  tileSize: 64,
  seed: 11,
  /** 第 0 帧的权重，其余每种 1（旧地砖第 0 帧最素，给 4；地牢石板平均分配，给 1） */
  baseWeight: 1,
  /** 每块随机水平 / 垂直翻转。地牢石板不能翻（见上） */
  flip: false,
  /**
   * 每一行整体往右错开 rowShiftArt × (0..rowShiftSteps−1) 个美术像素，像砌砖，竖缝上下不对齐（美术会话 2026-11-24 的建议）。
   * 2026-11-24 地砖换成 A3 那样的 32×32 小石板（15 种），错开改成 0/8/16/24。
   * 每块石板右边和下边都有一整条直缝，不错开就是一张明显的方格。0 = 不错开
   */
  rowShiftArt: 8,
  rowShiftSteps: 4,
} as const;

/**
 * 地面零碎：manifest 里 decal_px_ 开头的图（碎石、废铁、苔藓斑、排水格……），平贴在地上，
 * 在所有站立的东西下面、不排前后，随机翻转，同一张撒很多次。避开腐蚀液。
 * 每种撒几张 = counts 里写的，没写就 countEach（数量是假设）。
 */
export const DECALS = {
  prefix: 'decal_px_',
  seed: 13,
  /** 场地面积 ×4（2026-11-24）后跟着 ×4：25 → 100 */
  countEach: 100,
  /** 排水格这种显眼的少放 */
  counts: { decal_px_drain: 32 } as Record<string, number>,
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
  /** 场地面积 ×4（2026-11-24）后跟着 ×4：40 → 160 */
  count: 160,
  /** 两个道具之间至少隔这么远（屏幕像素） */
  minGap: 150,
  /** 开局位置附近留空 */
  centerClear: 420,
  /** 出入口两侧留空（度） */
  gateClearDeg: 16,
  /** 只摆在离圆心 [内, 外] × 场地半径 的环带里 */
  ring: [0.3, 0.93] as [number, number],
  /** 以这个结尾的编号是物件的碎裂动画，不摆（2026-11-25：碎裂图一登记就被当成物件摆了出来，满场发白的箱子） */
  breakSuffix: '_break',
  /**
   * 不摆的道具。路灯：Jacky 2026-11-24 说地牢里不该有路灯；墙上齿轮另外摆（WALL_GEARS）；
   * 水管：2026-11-25 Jacky「移除掉这个场景内没有实际作用的一些物品」——只有水管打不碎、没有作用
   */
  exclude: ['prop_px_lamp', 'prop_px_gear_big', 'prop_px_gear_small', 'prop_px_pipe'] as readonly string[],
  /** 离腐蚀液边缘至少这么远（屏幕像素），道具不泡在液里 */
  acidClear: 50,
  /**
   * 接地影子（rules/groundMarks.ts 的 groundingRuns）。2026-11-25 Jacky：物件「太突兀了，就感觉好像是直接用 Photoshop 贴上去的一样」。
   * 落影半宽、半高、往右下偏多少（占物件宽的比例），贴底边最深的一条多宽多高，四周碎土撒多远多密；
   * colors：每一级的颜色和不透明度（0 最深、1 落影是半透明的黑；2 碎土、3 小石子是不透明的土色）。数都是假设
   */
  grounding: {
    /**
     * 2026-11-25 Jacky：物件「阴影让它们看起来像是浮在空中，而不是接触在地面……这阴影离这些物品太远了」。
     * 原来落影中心在底边往下 0.12 个物件宽、半高 0.2 宽，整块影子落在物件前面一截。物件是斜俯视画的，图的最下沿是前脚，
     * 贴地的一圈在前脚往上：现在落影中心收到底边往上 0.1 宽（大半藏在物件后面），只在前脚和两侧露出 2–3 格；接触线压到 1 格贴着底边
     */
    /**
     * coreRx 0 = 不画贴底边那条最深的接触线。2026-11-26 Jacky：「所有场景物体的阴影正下方有一条颜色非常深的黑色线条，
     * 这个黑色线条导致所有物品看起来像是漂浮在空中一样」（原来 coreRx 0.5、coreH 1：底边下面一行 50% 黑）
     */
    look: { footGrow: 1.15, rx: 0.6, ry: 0.22, dx: 0.06, dy: -0.1, coreRx: 0, coreH: 1, dirtReach: 1.2, dirt: 0.35 },
    /**
     * 往背光的一边拖出去的落影（rules/groundMarks.ts 的 castFrom）。2026-11-29 Jacky：「现在游戏内大部分环境物体的实时阴影都有问题」——
     * 查下来环境物体脚下只有上面那一圈很细的月牙，没有任何带方向的影子：火盆就在旁边，箱子身后却没有影子。
     * 他点头的改法：按离它最近的固定灯（火盆、火把、蜡烛）算一次，倒向背光的一边；骑士身上的灯不参与（11-28 影子「到处乱飞」就是它引起的）；
     * 没有灯照到的、自己会发光的，只留脚下那一圈。数是假设
     */
    cast: { minStrength: 0.1, selfDist: 40, lenMin: 0.7, lenMax: 1.4, squash: 0.7, taper: 0.35, fade: 0.7 },
    /** 第 5 级（下标 4）= 往背光那边拖出去的落影：比脚下那一圈（26%）深一点，和骑士、怪的实时投影差不多 */
    colors: [[0x000000, 0.5], [0x000000, 0.26], [0x2a1e16, 1], [0x7a6a58, 1], [0x000000, 0.4]] as readonly (readonly [number, number])[],
  },
} as const;

/**
 * 腐蚀液的样子（玩法数值在 balance.ts 的 ACID）。现在是代码画的占位，美术会话出了地牢版的图再换。
 * 颜色用毒绿：跟怪身上的改造件、出入口来怪的光是同一种东西（提议，待 Jacky 确认）。
 */
export const ACID_LOOK = {
  /** 地砖（-10）之上、地面图层（-5）和怪物残骸之下 */
  depth: -8,
  /** 颜色对到色板的 acid 一条（tools/art/px_palette.json，美术会话 2026-11-24）。美术会话试过液面纹理，平铺像地毯，不用了，一直用代码画。
   *  都是不透明色（叠在一起的椭圆不会叠深）：外圈暗边 → 液面 → 中间亮的一块 → 左上一点反光（光从左上来） */
  rimColor: 0x13240f,
  rimWidth: 8,
  bodyColor: 0x2b5e22,
  coreColor: 0x5fd13a,
  coreScale: 0.45,
  glintColor: 0xc8ff9e,
  /**
   * 一摊发一盏绿光：半径 = 外接圆 × radiusMul，亮度带一点慢慢的起伏。
   * 外接圆半径不到 minReach（世界像素）的小碎滴不发光（毒液图里大摊旁边常带几滴，各发一盏会糊成一团绿）
   */
  light: { radiusMul: 2.4, intensity: 1, flicker: 0.15, flickerHz: 0.35, minReach: 40 },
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
  /**
   * 2026-11-24 Jacky：「毒液池需要增加水面反射和一些波纹，人物路过时也会溅起水花」。数都是假设。
   * wade：骑士在液里跑，每隔 everySec 脚下荡开一圈波纹（radius 屏幕像素、life 秒），溅 splash 滴液（往上，落回去）。
   */
  wade: { everySec: 0.09, radius: 46, life: 0.7, splash: 3, enterSplash: 14 },
  /**
   * 液面倒影：骑士的光在液面上映出一道竖着的光带（从脚下往下 length，越远越窄越淡、一行行轻轻晃），裁在液面里。
   * 离池子 near 以内才画。
   */
  /**
   * 2026-11-25 关掉（enabled: false）。Jacky：「为什么人物在水中的倒影会有这些橙色的横线在上面？」——这条光带是每 4 像素一条 2 像素高的橙线，
   * 正好压在骑士的倒影（reflections.ts）上，看着像倒影被划花了。骑士的倒影本身保留。
   */
  reflect: { enabled: false, near: 260, length: 150, width: 18, rowStep: 4, alpha: 0.55, wobble: 5 },
} as const;

/**
 * 液面待机动效（2026-11-29 Jacky：「水面水体太平静了……没有产生任何交互的时候，稍微产生点那种表面的涟漪……被小风吹动或者是流动那种感觉」）。
 * 一遍着色器（src/game/liquidIdle.ts）按美术像素画在毒液图上面，只换颜色、不挪形状：判定、倒影、血落液面都不受影响。
 * 原来每摊 6 条慢慢游走的淡反光短线（shimmer）由这里的涟漪代替。风向跟地上的雾一致（雾往 −FOG_FLUID.base.drift 那边飘）。
 * 距离、速度都是美术像素（1 美术像素 = 2 屏幕像素）。2026-11-29 Jacky 看过，强弱「合适」。
 */
export const LIQUID_IDLE = {
  /** 毒液图（ACID_LOOK.depth = −8）之上一点；倒影（−6.5）、地面图层（−5）之下 */
  depth: -7.99,
  /** 平铺的平滑噪声：边长、种子（起伏和岸边轻拍共用） */
  noise: { size: 64, seed: 29 },
  /** 毒液图里原有的颜色（美术会话的色板 acid 一条）：中间那圈、液面、亮边、闪点 */
  acid: { mid: 0x3d8f2a, body: 0x5fd13a, bright: 0x7cff4f, glint: 0xc8ff9e },
  /**
   * ① 起伏：两层噪声（a 顺风、b 偏 turnDeg 度）各自按 speed 漂，scale = 噪声一格放大成几个美术像素
   * （噪声图 64 格、三层细节 16 / 8 / 4 格一起伏，scale 1.8 ≈ 一块起伏 30 像素、细碎处 7 像素）。
   * 叠起来高过 up 的换亮一档（约 14%）、低过 down 的换暗一档（约 7%；两层叠起来的分布中间多两头少，2026-11-29 实测分位数），
   * 档边用 4×4 网点（幅度 dither）。离岸 inset 格以内不起伏（留给岸边轻拍）
   */
  swell: {
    a: { scale: 1.8, speed: 3, turnDeg: 0 },
    b: { scale: 3.2, speed: 1.6, turnDeg: 40 },
    up: 0.66,
    down: 0.31,
    dither: 0.08,
    inset: 2,
  },
  /**
   * ② 涟漪：液面切成 cell 大小的格子，整格整格顺风挪（speed）；chance 比例的格子里每隔 period 秒冒一道 1 像素高的亮短线，
   * 一个周期里前 on 那么长亮着：长到 len 那么长再缩回去，过了 split 从中间断开；glint 这段时间线正中闪一下。离岸 inset 格以内不画
   */
  lines: {
    cell: [20, 7] as [number, number],
    chance: 0.55,
    len: [4, 10] as [number, number],
    period: [2.2, 3.8] as [number, number],
    on: 0.65,
    split: 0.6,
    glint: [0.35, 0.55] as [number, number],
    speed: 4.5,
    inset: 2,
  },
  /**
   * ③ 岸边轻拍：离岸 2～depth 格的边带一格一格进退；每秒 hz 拍，thresh 越大进退的时间越短。
   * 每处的节拍错开多少看噪声（scale 2.5 ≈ 沿岸 40 像素左右一段一个节拍，一波波沿岸走；太大整圈岸会同时一进一退）
   */
  shore: { scale: 2.5, hz: 0.45, thresh: 0.5, depth: 6 },
  /** 墙脚积水（颜色画在地面里，这里只叠半透明）：亮档颜色和不透明度、暗档不透明度、涟漪线颜色和不透明度；离边 inset 格以内不画 */
  water: { hi: 0xaab8c8, hiAlpha: 0.12, lowAlpha: 0.16, line: 0xc8d4de, lineAlpha: 0.35, inset: 2 },
} as const;

/**
 * 地牢的空气（2026-11-24 按目标画面 A）：雾 + 暗角。数都是假设，对着 A 看过一眼，没试玩。
 */
export const ATMOSPHERE = {
  fog: {
    enabled: true,
    /** 生成的噪声图边长（格），每格画成 texelArtPx 个美术像素（完美像素：1 格 = 1 个美术像素，飘动也按整格走） */
    textureSize: 256,
    texelArtPx: 1,
    /**
     * 2026-11-24 雾要会被吹开，原来太淡（骑士周围只差 6/255）看不出来，调浓到 1/0.8；
     * 换了整张深色地面以后整个画面像蒙了层灰，再收回到 0.65/0.45（假设，要试玩看）
     */
    color: 0xd8ded2,
    /** 比屏幕四边多铺这么多，震屏时不露边 */
    pad: 64,
    /** 两层：跟地面滚动的比例（>1 显得更近）、每秒飘多远、透明度 */
    layers: [
      { seed: 31, parallax: 1, driftX: 7, driftY: -2, alpha: 0.45 },
      { seed: 47, parallax: 1.12, driftX: -5, driftY: 1.5, alpha: 0.3 },
    ],
    /**
     * 雾会被吹开（2026-11-24 Jacky：「飘荡的雾气，会反应人物的动作，人物的速度的提升也会加大吹开雾气的程度」）。
     * 骑士跑过的地方每隔 everySec 在雾里留一个洞，洞的半径和深浅随速度变大，life 秒内慢慢合上；
     * 挥刀在刀光那里吹开一块，过热爆炸吹开一大片。数是假设，要试玩调。
     */
    wake: { everySec: 0.05, life: 1.6, radiusBase: 50, radiusPerSpeed: 0.35, strengthBase: 0.18, strengthPerSpeed: 0.0012 },
    slash: { radiusMul: 0.55, strength: 0.55, life: 0.9 },
    /**
     * 骑士被灯照亮的那一圈不盖雾（美术会话对照 A3：雾只在暗处飘几缕）：每帧在骑士身上擦一个洞，半径 = 骑士灯光 × radiusMul
     * 2026-11-24 同时把雾调淡（0.65/0.45 → 0.45/0.3）、噪声的门槛提高，一团一团的，中间留空
     */
    knightClear: { radiusMul: 0.6, strength: 0.8 },
    /** 噪声变成雾的门槛（越高雾越碎、空隙越多），原来 0.3 */
    threshold: 0.42,
    overheat: { radiusMul: 1.3, strength: 1, life: 2.6 },
    /**
     * 2026-11-24「光」：雾被光照亮才看得见（Animal Well、Graveyard Keeper；调研 03）。雾的形状 × 光晕图的颜色，以加法叠在光照上面：
     * 毒液旁边的雾是绿的、骑士身边是橙的、没灯的地方几乎没有。骑士身上那个常驻的大洞（knightClear）不再擦，
     * 尾迹、刀光、爆炸吹开的洞才看得见。alpha = 整层的浓度；levels = 噪声分档的门槛（硬边两三档，不是连续的灰团）。数是假设。
     */
    lit: { alpha: 0.5, depth: 15.15, levels: [0.25, 0.6] as [number, number] },
  },
  /** 暗角：边缘最暗处的不透明度，inner = 从中心多大范围开始变暗（相对半屏高） */
  /** 2026-11-24「光」：0.95 / 0.45 → 0.5 / 0.7，只压最外一圈（调研 03：四周 ÷ 中间要 ≥ 0.5，原来 0.2–0.37）。原值在 LIGHTING.old */
  vignette: { enabled: true, strength: 0.5, inner: 0.7 },
} as const;

/**
 * 液面实时倒影（src/game/reflections.ts）：站在液面附近的角色上下翻过来画在脚下，带液体颜色、半透明、轻轻晃，只留液面里的部分。
 * 离液面多近才倒映：横向 near 以内，往上 above 以内（倒影从脚底往下伸）。数是假设。
 */
export const REFLECT = {
  alpha: 0.65,
  tint: 0xb8e8a0,
  /** 左右晃：每秒几次、最多几个美术像素 */
  wobbleHz: 1.2,
  wobbleArt: 1,
  near: 60,
  above: 220,
  /** 液体之上、地面图层（波纹、反光）之下 */
  depth: -6.5,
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
   * 2026-11-24 Jacky：「整体环境压暗」，第一关是昏暗地牢。从 0x8c8095（约 55% 亮）压到约 28%（0x444650）。
   * 同天第二次：「继续压暗场景的整体亮度，让整个场景的照明由实时光源提供」，再压到约 17%。
   * 风格定稿 A3（2026-11-24）：对比度更高，暗处接近黑、光源更亮更饱和，压到约 15%；骑士的光改成暖橙、范围收小（四周很快压黑，美术会话对照 A3 的意见），绿液和出入口的光更大更亮，暗角更深（对着 A3 量过亮度分布，假设）
   */
  ambient: 0x8c8ea0,
  depth: 15,
  /**
   * 2026-11-24「光」这一包（Jacky：「先做光」；依据 docs/调研 03、10 号笔记）。三份笔记各自量图：画面中间已经和 A3 一样亮，
   * 但约六成画面是近黑（A3 约四成），因为地面、怪、骑士吃同一个 15% 的环境光。改成两张乘法图相乘：
   * 上面的 ambient（约 56%）管全部，地面再多乘一张 ground.ambient（约 45%），地面最后约 25%、怪和骑士约 56%。
   * 冷色：暗处偏蓝而不是乘黑（Graveyard Keeper）。数是假设，对着 A3 量图调。
   */
  /**
   * lightMul：地面那张图只吃这么多灯（灯下的地面也别比东西亮、别把石缝照成一片灰白；A3 里灯下的地面是暗的、带暖色）。
   * pale：地面用的灯色淡多少——地面吃浓的暖光（A3 里骑士脚下是橙的），角色吃淡的（LIGHTING.pale，保住怪的颜色）
   */
  ground: { ambient: 0x70737a, depth: DEPTH.actors - 0.01, lightMul: 0.4, pale: 0.1 },
  /** 乘法用的灯色往白色拉多少（骑士的 0xff9440 → 约 0xffcaa0，绿 ≥ 79%、蓝 ≥ 62%；Dwerve 的火把是 #FFAF64）。浓颜色交给 glow */
  pale: 0.5,
  /** 加法光晕：同一批灯的浓颜色、黑底，叠在主图上面（Dwerve 的加法光晕；抖点光照着色器按 0.15 加回光色）。假设 */
  glow: { alpha: 0.13, depth: 15.1 },
  /** 场地圆以外的光晕（和按它染色的雾）擦黑：整张地面裁到 GROUND.cutRadiusArt，再多留一点给压顶石 */
  clip: { radiusArt: 1440 },
  /** 改版前的数（网址带 ?oldlight 时用，只给前后对比） */
  old: { ambient: 0x26262f, vignette: { strength: 0.95, inner: 0.45 } },
  /** offsetY：光心离骑士脚底多高（屏幕像素，负数朝上） */
  /** 2026-11-24 按目标画面 A：骑士的光更暖、更弱（原来 300 / 0xffe2b0 / 0.9，看着像打了一盏白灯）。环境光再压暗后半径放回 300、亮度 0.7，骑士身边还看得清 */
  /** 2026-11-24 第二次（Jacky：「光源稍微有点弱……可见度有点不太够」）：250/0.9 → 330/1 */
  knight: {
    radius: 330,
    color: 0xff9440,
    intensity: 1,
    offsetY: -30,
    /**
     * 跟着朝向（2026-11-27 Jacky：「人物朝向哪里，哪里就照得更亮一点，然后人物身后就适当的压暗」）：
     * 蛋形，朝向那边照到 front 倍半径、正后方 back 倍、两侧居中（rules/lightBands.ts eggReach）；朝向取整到 dirs 个方向，一格一格转。假设
     */
    dir: { front: 1.4, back: 0.6, dirs: 16 },
    /**
     * 骑士身上的灯（主灯、热量灯、升档闪光、脚跟火光、火带的光）用平滑渐变（2026-11-27 Jacky 全屏玩：骑士的光「非常的辣眼睛……改成平滑光照……不要像素的光照了」）；
     * 场景里别的灯照旧是像素台阶光。flickerFollow：平滑时明暗往闪烁目标值追的快慢（每秒）；radiusFlicker：闪烁「扩一档」换成半径变多少（比例）。数是假设
     */
    smooth: true,
    flickerFollow: 10,
    radiusFlicker: 0.04,
    /**
     * 火把式一明一暗（2026-11-27 Jacky：光「不会动……还是一张贴图贴在上面……做点一明一暗的那种效果，不然的话就是感觉很假」）：
     * 每秒 hz 步，亮度在 1 − amount 到 1 之间跳（灯亮度封顶 1，只能往暗里闪）；随机值过了 ±rStepAt 光圈扩 / 缩一档（LIGHTING.pixel.stepArt，
     * 亮时大、暗时小）；dipChance 的概率猛暗 dip 并缩一档；jitterChance 的概率光心挪一个美术像素（抖点花纹跟着动）。
     * rules/lightBands.ts torchFlicker。第一版 amount 0.1 + 只扩不缩，实测亮度只在 0.97–1 之间，看不出来闪。假设，要试玩看
     */
    flicker: { hz: 9, amount: 0.22, dipChance: 0.08, dip: 0.15, rStepAt: 0.35, jitterChance: 0.35 },
  },
  /** 骑士身上的热量光：半径和亮度随热量变大，颜色跟热量色 */
  heat: { radiusMin: 90, radiusMax: 220, intensityMin: 0.25, intensityMax: 0.9, offsetY: -44 },
  gate: { radius: 380, intensity: 1 },
  shell: { radiusMul: 1.6, intensity: 0.8 },
  burn: { radiusMul: 1.3, intensity: 0.6 },
  /** 过热爆炸的闪光，按剩余时间衰减 */
  overheat: { radius: 520, intensity: 1, sec: 0.35 },
  /**
   * 场地边缘的暗光：东、西、南几面矮墙在暗处几乎看不见，看不出场地是圆的，沿边缘每隔 everyDeg 放一盏很暗的冷光
   * （北边高墙范围内不放）。假设
   */
  /**
   * 2026-11-27 关掉（enabled: false）。Jacky：「地图上这些灰蓝色的小方块……还有一些好像是水体一样的东西，也是这个颜色，看着很不自然，把它们去掉」——
   * 灰蓝小方块就是这圈冷光的抖点台阶，「水体」是被它染成灰蓝的雾团（雾按光晕图染色，见 ATMOSPHERE.fog.lit）。
   */
  rim: { enabled: false, everyDeg: 9, inset: 40, radius: 280, intensity: 0.32, color: 0x8a9ab4 },
  /** 离镜头中心超过这么远的光源不画 */
  cullDistance: 1100,
  /**
   * 像素台阶光（2026-11-26 Jacky：全局实时光影「类似 Core Keeper……用像素的亮度来表示」；分三步做的第一步）。
   * 每盏灯不再是平滑渐变的圆，而是 bands 档亮度一圈圈往外落，档与档之间按 4×4 有序抖点过渡（dither：0 = 硬台阶，1 = 整段抖点），
   * 按美术像素画（一盏灯一张图、1 格 = 1 个美术像素）。灯的半径按 stepArt 个美术像素取整，同样大的灯共用一张图。
   * 几盏灯叠起来还是台阶。网址带 ?smoothlight 换回平滑光圈对比。数都是假设
   */
  pixel: { bands: 5, dither: 0.7, stepArt: 4 },
  /**
   * 会动的影子（光影第二步，game/castShadows.ts）：每个东西挑身边最亮的 maxPerCaster 盏灯，往背光方向投自己的剪影。
   * 只有半径 ≥ minRadius、亮度 ≥ minIntensity 的灯投影子（火星这种小灯不投）；离灯 < selfDist 的算这个东西自己的灯，不投；
   * 灯照到它的亮度（落到它身上的那一档 × 灯亮度）< minStrength 不投。影子最深 alpha，亮度 × strengthGain 后封顶；
   * 长度：贴着灯时 lenMin 倍身高，在灯边上 lenMax 倍。margin：镜头外多远以内的也画（影子会伸进画面）。数都是假设。
   * 2026-11-28 Jacky 试玩：「箱子的阴影会直接脱离主体，到处乱飞，非常不真实」。原因是骑士的灯跟着人走，灯在东西正上方时影子是整个东西倒过来贴在地上，
   * 两盏灯就两道，转得又快。Jacky 选「留投影改短」：长度压一半（0.35~0.95 → 0.18~0.48）、每个东西只投最亮那一盏（2 → 1），
   * 方向每秒往目标转 turnRate、深浅每秒 fadeRate 地平滑追（不再一帧一跳，进出 selfDist 也是淡入淡出）；影子从这一帧画出来的脚底投（game/frameFeet.ts）。
   * 2026-11-28 再改：环境物（箱子、油桶……）不再投（「实在是太难看了，而且有特别多逻辑上的问题」），只剩骑士和地上的怪；物件的接地影子（PROPS.grounding）照留
   */
  shadows: {
    enabled: true,
    maxPerCaster: 1,
    turnRate: 6,
    fadeRate: 6,
    minRadius: 120,
    minIntensity: 0.3,
    selfDist: 60,
    minStrength: 0.08,
    alpha: 0.6,
    strengthGain: 2,
    lenMin: 0.18,
    lenMax: 0.48,
    margin: 120,
    /**
     * 骑士自己的影子（2026-11-30 Jacky：「人物的动作幅度很大，现在的阴影很多时候起到了反作用，我想去掉人物的固定阴影，换为实时阴影」）。
     * 原来脚下一个固定的黑椭圆（46×16）不管人怎么动都不变，去掉；骑士一直投这一帧图的剪影，形状跟着动作走：
     * - 附近有大灯：照上面那套，朝背光的方向倒；
     * - 没有大灯（村庄没开光照也一样）：当成左上方来的光（和图里画死的光同一个方向），影子往 sunAng（弧度，屏幕坐标，
     *   0 = 朝右、往下为正）倒，长 sunLen（占身高）。
     *   第一版有光照的关是「被他自己的灯照着、往身后倒」，结果影子正好落在靴子喷出的火带底下，看着像没有影子，改掉。
     * 不管哪种，影子至少 alpha 这么深（和怪脚下的接地影子一样）。网址加 ?oldshadow 换回原来的椭圆（对比用）。数都是假设
     */
    knight: { alpha: 0.4, sunAng: Math.PI / 4, sunLen: 0.3 },
  },
  /**
   * 粒子发光（第一步的另一半）：火星、齿轮火花、腐蚀液绿烟每颗是一盏小灯，越到寿命末尾越暗；刀光、零档曳光也照亮周围。
   * 每帧最多 max 盏粒子灯（最亮的优先）。radius 屏幕像素；intensity 刚冒出来时的亮度。数都是假设
   */
  particles: {
    max: 90,
    spark: { radius: 40, intensity: 0.55 },
    gear: { radius: 34, intensity: 0.45 },
    fizz: { radius: 46, intensity: 0.3 },
    /** 刀光：光心在刀光弧的 along 处，半径 = 刀光半径 × radiusMul */
    slash: { along: 0.6, radiusMul: 1.1, intensity: 0.7 },
    /**
     * 按像素算的发光特效（rasterFx 光照上面那层：刀光、升档火、爆炸、余烬、零档光束）：光心在亮格子的中心，
     * 半径 = 特效伸多远 × radiusMul（至少 minRadius），亮格子到 fullAt 个才算满亮，播到最后一帧落到 0
     */
    raster: { radiusMul: 1.3, minRadius: 36, intensity: 0.65, fullAt: 60 },
  },
} as const;

/** 怪的发光件（毒绿眼睛、管线）：<怪的图编号>_glow，和本体同帧同锚点，画在光照图上面，黑暗里也看得见 */
export const ENEMY_GLOW = {
  suffix: '_glow',
  /** 光照图（LIGHTING.depth）之上、暗角之下 */
  depthAboveLighting: 0.2,
} as const;

/**
 * 巨蛇吐的毒液池（2026-11-30 Jacky：「它的毒液池最好能融入环境，然后它的毒液最好能释放出绿色的这个雾气，就是毒气」；
 * 画法 src/game/levels/venomPools.ts，由第一关 dungeon.ts 接手）。和地上原本的毒池是同一种液体，所以一个样、一个规矩：
 * 同样冒泡（ACID_LOOK.bubble*）、同样发一盏绿光（ACID_LOOK.light）、踩进去同样溅水、冒烟、掉血不断连击（ACID.dps；Jacky 11-27：地上的毒液不断连击）。
 * puddleId：一摊的样子，每帧一种形状（美术会话出，没到之前画椭圆占位）；scarId：同形状的腐蚀焦痕，比毒池大一圈，落地就在底下、毒池干了以后留 scarHoldSec 秒再淡掉。
 * drySec：最后几秒从边上一格格干掉（分 drySteps 张）；scarFadeSec / scarSteps 同样。
 * gas：毒气（FOG_FLUID.gas）——落地一下冒一团（burst，往外推 burstSpeed），活着时每秒冒 rate（半径 r × rMul），每个泡破了再冒一小团（bubble）；
 * levelBubble = 地上原本的毒池每个泡冒多少（同一种液体，也冒，少一点）。数是假设，没试玩
 */
export const VENOM_POOL = {
  puddleId: 'fx_px_acid_puddle',
  scarId: 'fx_px_acid_scar',
  drySec: 0.8,
  drySteps: 5,
  scarHoldSec: 5,
  scarFadeSec: 1.5,
  scarSteps: 5,
  /** 干掉时边上参差多少（0~1）。0.45 时干到一半散成满地绿点（11-30 游戏里看过），0.15 是从边上往里收、边是毛的 */
  erodeNoise: 0.15,
  gas: { burst: 1.4, burstSpeed: 120, rate: 0.9, rMul: 0.75, bubble: 0.35, bubbleR: 18, levelBubble: 0.22, pustule: 1.8, pustuleSpeed: 160, pustuleRMul: 0.6 },
  /** 巨蛇身上鼓包爆开（SERPENT.pustule）：一股酸喷起来四散落下的图；没到之前照旧一圈绿环 */
  sprayId: 'fx_px_acid_spray',
} as const;

/**
 * 第一关猛犬群袭的出口（2026-12-02 Jacky：「地上突然裂开了一个口子，里面突然喷出了许多绿色的毒泥，这些毒泥一边被喷发，一边在地上慢慢张开，
 * 然后摊开，然后咕噜咕噜冒着泡，这样的话就是大家就知道狗是从这个裂缝里面出来的」）。画面在 src/game/rushExit.ts，图由美术会话出。
 * 地上那张（ground）按 manifest 的 phases 播：open 裂开摊开 → bubble 冒泡循环 → dry 渗回缝里干掉；喷发那张（gush）从裂缝里喷起来、塌回去。
 * 不伤人。图没到就不画，狗照旧原地显形窜出来
 */
export const HOUND_EXIT = {
  groundId: 'fx_px_hound_sludge',
  gushId: 'fx_px_hound_gush',
  /** 地上那张播到第几帧开始喷（裂缝先亮一下） */
  gushAtFrame: 3,
  /** 喷发第几帧炸得最高：第一只狗这时窜出来（群袭的出口按这个提前裂开） */
  peakFrame: 3,
  /** 最后一只窜出来以后再冒几秒泡，冒完这一圈就渗回去干掉 */
  bubbleAfterSec: 1,
  /** 贴地：巨蛇吐的毒液池（ACID_LOOK.depth + 0.02）上面一点，所有怪下面 */
  depth: ACID_LOOK.depth + 0.03,
  /** 裂缝中心离能打碎的物件、地上的腐蚀液、场景小件至少多远（px，物件自己的半径另算）：不让狗像是从石灯、铁桶里钻出来（2026-12-02 实拍里裂开在一盏石灯上） */
  clearPx: 64,
  /**
   * 裂缝上的一盏绿光（2026-12-02 Jacky：「两种一起做，发光层和绿光都加」——实拍里裂缝在灯照不到的暗处，泥身看不出来）。
   * 颜色是巨蛇毒液池那盏（COLORS.toxic）；半径和泥摊差不多大（泥摊约 140×76 屏幕像素），太大会把旁边的狗也照亮。
   * 跟着出口走：裂开时亮起来，喷得最高时最亮（peakMul 倍），冒泡时稳住、慢慢一闪一闪（flicker / flickerHz，和毒液池一样），干的时候跟着淡掉。数是假设
   */
  light: { color: 0x7cff4f, radius: 80, intensity: 1, peakMul: 1.6, flicker: 0.15, flickerHz: 0.35 },
} as const;

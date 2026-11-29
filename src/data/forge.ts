// 第二关锻造室 THE FORGE（2026-11-28 Jacky：「地形：由长方形拼接而成的钢铁锻造室，四周重型机器一直在工作，生产改造怪物的各种材料和部件。
// 特色：会影响人物和怪物方向的地面传送带，时不时从天而降砸飞骑士和敌人的重型锻造锤，从天花板喷射会遮挡视野的泄露蒸汽炉」）。
// 规则在 src/rules/forge.ts、src/rules/arenaShape.ts、src/rules/flowField.ts。数全是假设，没试玩。
// 坐标：世界像素，相对场地中心（游戏里加上 WORLD.cx / cy），y 向下。示意图在 review/美术样张/锻造室/锻造室_场地布局_三选一.png。
import type { Rect } from '../rules/arenaShape';
import type { BeltDef, FloodCfg, HammerCfg, HammerDef, SteamCfg, SteamDef, TroughSeg } from '../rules/forge';
import type { FloorCfg, Lever } from '../rules/forgeFloor';

type ZoneRect = Rect & { id: string };
const R = (id: string, x0: number, y0: number, x1: number, y1: number): ZoneRect => ({ id, x0, y0, x1, y1 });

export interface ForgeLayout {
  /** 区域（能走的长方形，并集）：每块有编号，地板升降按区域开关 */
  rects: readonly ZoneRect[];
  /** 挖掉、不能走的块 */
  holes: readonly Rect[];
  /** 骑士开局站哪儿 */
  start: readonly [number, number];
  belts: readonly BeltDef[];
  hammers: readonly HammerDef[];
  steam: readonly SteamDef[];
  /** 拉杆：骑士撞一下，让它管的那块区域沉下去 */
  levers: readonly Lever[];
  /** 按时间轮流沉的顺序（空 = 不沉） */
  sinkOrder: readonly string[];
  /** 地上预留的熔炼槽（平时空的、冷的，BOSS 进场时铁水从 troughSources 灌进来）；坐标对齐到 FORGE.molten.cell */
  troughs: readonly TroughSeg[];
  troughSources: readonly (readonly [number, number])[];
}

/**
 * 布局（2026-11-28 提给 Jacky 三选一；面积都和第一关的圆差不多，约 2400 万平方像素）。
 * **用 B 十字形**（2026-11-28 Jacky 拿十字形举例：「把这个整个房间分成五个区域，然后每个区域在一定时间的时候会动」，主线按 B 定）：
 * 中厅 c + 北 n、东 e、南 s、西 w 四个工段。三样机关按区域分（第二关会话的提议，Jacky 没细看）：
 * 中厅安全区（不沉，2 个蒸汽炉，四个角各一根拉杆）；北「熔炉工段」3 个蒸汽炉；东「冲压工段」3 台锤；西「传送工段」两条反向传送带；
 * 南「流水线」传送带把怪送到锤底下 + 旁边一台锤。
 * A 风车形、C 回字形留着备用（Jacky 想换再用，网址 ?forge=A / C），没有拉杆、不沉。
 */
export const FORGE_LAYOUTS: Record<'A' | 'B' | 'C', ForgeLayout> = {
  A: {
    rects: [R('c', -2000, -1400, 2000, 1400), R('n', -2000, -2600, 400, -1400), R('e', 2000, -1400, 3400, 1200), R('s', -400, 1400, 2000, 2600), R('w', -3400, -1200, -2000, 1400)],
    holes: [],
    start: [0, 300],
    levers: [],
    sinkOrder: [],
    troughs: [],
    troughSources: [],
    belts: [
      { x0: -1700, y0: -2100, x1: 0, y1: -1910, dir: 'E' },
      { x0: 2600, y0: -1100, x1: 2790, y1: 500, dir: 'S' },
      { x0: 0, y0: 1910, x1: 1700, y1: 2100, dir: 'W' },
      { x0: -2790, y0: -500, x1: -2600, y1: 1100, dir: 'N' },
    ],
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
    steam: [
      { x: -1600, y: -1000 }, { x: 1600, y: 1000 }, { x: 1500, y: -1050 }, { x: -1500, y: 1050 },
      { x: 3000, y: -1100 }, { x: -3000, y: 1100 }, { x: 1500, y: 2300 }, { x: -1500, y: -2300 },
    ],
  },
  B: {
    rects: [R('c', -1300, -1300, 1300, 1300), R('n', -1100, -3300, 1100, -1300), R('e', 1300, -1000, 3500, 1000), R('s', -1100, 1300, 1100, 3300), R('w', -3500, -1000, -1300, 1000)],
    holes: [],
    start: [0, 300],
    belts: [
      // 西「传送工段」：上面一条往中厅送、下面一条往外送。宽度 = 传送带图的整数倍（横带一条 74 像素，两条并排 148）
      { x0: -3300, y0: -520, x1: -1500, y1: -372, dir: 'E' },
      { x0: -3300, y0: 372, x1: -1500, y1: 520, dir: 'W' },
      // 南「流水线」：从工段尽头往北，把怪送到工段口那台锤底下（竖带一条 100 像素，两条并排 200）
      { x0: -100, y0: 1720, x1: 100, y1: 3100, dir: 'N' },
    ],
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
    steam: [
      // 北「熔炉工段」三个
      { x: -600, y: -2950 }, { x: 550, y: -2450 }, { x: -450, y: -1850 },
      // 中厅两个
      { x: -700, y: 650 }, { x: 750, y: -700 },
    ],
    // 中厅四个角各一根，顺时针管：西北 → 北、东北 → 东、东南 → 南、西南 → 西
    levers: [
      { x: -1200, y: -1180, zone: 'n' }, { x: 1200, y: -1180, zone: 'e' },
      { x: 1200, y: 1180, zone: 's' }, { x: -1200, y: 1180, zone: 'w' },
    ],
    sinkOrder: ['n', 'e', 's', 'w'],
    // 熔炼槽：中厅一圈方环，四条支沟从各工段尽头（熔炉那头）通进来；南边那条让开传送带
    troughs: [
      { x0: -768, y0: -768, x1: 768, y1: -768 }, { x0: -768, y0: 768, x1: 768, y1: 768 },
      { x0: -768, y0: -768, x1: -768, y1: 768 }, { x0: 768, y0: -768, x1: 768, y1: 768 },
      { x0: 0, y0: -3072, x1: 0, y1: -768 }, { x0: 512, y0: 768, x1: 512, y1: 3072 },
      { x0: -3264, y0: 0, x1: -768, y1: 0 }, { x0: 768, y0: 0, x1: 3264, y1: 0 },
    ],
    troughSources: [[0, -3072], [512, 3072], [-3264, 0], [3264, 0]],
  },
  C: {
    rects: [R('n', -3000, -2200, 3000, -600), R('s', -3000, 600, 3000, 2200), R('w', -3000, -600, -1000, 600), R('e', 1000, -600, 3000, 600)],
    holes: [],
    start: [-1300, 1500],
    levers: [],
    sinkOrder: [],
    troughs: [],
    troughSources: [],
    belts: [
      { x0: -95, y0: -2000, x1: 95, y1: -800, dir: 'S' },
      { x0: -95, y0: 800, x1: 95, y1: 2000, dir: 'N' },
      { x0: -2800, y0: -95, x1: -1200, y1: 95, dir: 'E' },
      { x0: 1200, y0: -95, x1: 2800, y1: 95, dir: 'W' },
    ],
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
    steam: [{ x: -2500, y: -1700 }, { x: 2500, y: -1700 }, { x: -2500, y: 1700 }, { x: 2500, y: 1700 }, { x: -600, y: -1500 }, { x: 600, y: 1500 }],
  },
};

export const FORGE = {
  /**
   * 地图外的铁水湖和平台的边（2026-11-29 Jacky 看了三张概念图选「A 为主」：场地是铁水湖上的钢平台；又定「对，不要墙」——
   * 「我们这是一个沿江海上的平台，请问这样的平台需要墙吗？」。北墙、墙顶、炉口、墙后的机器都拿掉了。
   * 美术会话的摆法写在共享笔记「美术-2026-11-29-地图外铁水-交接.md」；画面在 src/game/forgeSea.ts（铁水面、暗壳）和 forgeLevel.ts（平台的边）。
   * - parallax：铁水面跟着镜头动多少（1 = 和场地一起动；小于 1 看着在平台下面很远）。depth：铁水面垫在地板烤图（−10）下面。
   * - flow：铁水面原地一格格换色（只用 forge_px_molten 原有的三档颜色；Jacky 否过整层平移）。两层噪声（noise 格平铺）各自顺着 wind 慢慢飘
   *   （scale = 噪声一格放大成几个美术像素，speed = 每秒飘几个美术像素）：wobble 高过 up 的地方取上面一格的颜色、低过 down 的取下面一格的（亮波纹一格格拱起塌下）；
   *   breaks 低过 below 的地方亮线断开、高过 darkAbove 的地方暗纹变淡。
   * - crust：漂着的暗壳（forge_px_crust）每 every × every 屏幕像素一片，格子里随机偏 jitter 格。
   * - outsideLight：场地外光照图的颜色（主图约七成亮、偏暖，不压黑；地面图白 = 不再多乘一次）；lit：各面往外多少还按场地打光（护栏、南边的侧面）。
   * - edgeLight：沿每条朝外的边每隔 every 一盏暖光，放在边外 out（北边 outN）；当固定灯，物件的落影背着它倒。
   * - edge：南边平台侧面多高（faceH）、护栏底边比边沿往下多少（railDrop，北边 railDropN）、高 railH；东西两边护栏条宽 railW；
   *   南边侧面底下每隔 pierEvery 一根墩子，墩子底边在边沿往下 pierDrop；外转角的柱子底边在边沿往下 postDrop。都是屏幕像素
   * 亮度七成、视差 0.6、暖光间距都是美术看着定的，假设，要 Jacky 看
   */
  sea: {
    parallax: 0.6,
    depth: -11,
    flow: {
      noise: 64, seed: 41, wind: [1, 0.3] as [number, number],
      wobble: { scale: 2.5, speed: 2.5, turnDeg: 0, up: 0.6, down: 0.4 },
      breaks: { scale: 1.6, speed: 3.5, turnDeg: 30, below: 0.36, darkAbove: 0.62 },
    },
    crust: { every: 260, jitter: 0.8, seed: 23 },
    outsideLight: { main: 0xb4845e, ground: 0xffffff },
    lit: { side: 20, north: 52, south: 80 },
    edgeLight: { every: 300, out: 70, outN: 90, radius: 330, color: 0x9a2a14, k: 0.55, flicker: 0.1 },
    edge: { faceH: 80, railDrop: 4, railDropN: 6, railH: 50, railW: 20, pierEvery: 260, pierDrop: 160, postDrop: 8 },
  },
  /** 用哪个布局（2026-11-28 定 B 十字形；网址 ?forge=A / C 临时换） */
  layout: 'B' as 'A' | 'B' | 'C',
  /**
   * 传送带：站上去的骑士和怪都被往箭头方向带，只加速度、不改朝向。
   * speed 定在 1 档（150）和 2 档（210）之间：1 档逆着走只剩 30、几乎走不动；4 档（360）逆着走只慢三分之一。boss：BOSS 带不带
   */
  belt: { speed: 120, boss: false },
  /**
   * 锻造锤：固定落点（地上一块铁砧），平时吊在半空。每台各自等 idle 秒 → 预警 warnSec（洋红虚线圈 + 链条声）→ 砸下 dropSec → 停 holdSec → 升回 riseSec。
   * 砸到底那一刻：半径 radius 内骑士吃 knightDamage（照常有受伤后的无敌时间）、怪吃 enemyDamage，都按爆炸的方式掀飞（launchMul 乘在爆炸力度上）。
   * hang：吊在最高处时锤头在铁砧上方多少屏幕像素（画的时候往上挪）。
   * ceiling：天花板在铁砧上方多少屏幕像素（连杆画到这里为止）。
   * knightKnock：骑士被砸飞的初速（px/s，背离锤心），knockDecay：每秒衰减（越大停得越快；初速 / 衰减 ≈ 飞多远，约 190 px）
   */
  /**
   * 落锤 → 随机落的方形铁柱（2026-11-28 Jacky：「它不是在固定位置落下来，它是随机去落，而且是挑玩家周围的位置随机去落，对玩家的走位产生影响」，
   * 规则在 src/rules/forgePillars.ts，画在 src/game/forgePillars.ts）。上面的 hammer 和三种布局的 hammers 列表不再用（列表清空了）。
   * firstSec 开打后第几秒落第一根，之后每 every 秒（随机）一根；落在离骑士 ring 的一圈里，aheadChance 的概率挑在前进方向 ±aheadDeg 度里；
   * 脚印是边长 2 × half 的方块（世界像素）。阶段：阴影从 shadowFrom 倍慢慢长到满、越来越深（warnSec）→ 砸下来 dropSec → 压在地上 holdSec（实心，人和怪都过不去）
   * → 缓缓升回去 riseSec（前 solidRise 那一段还算实心）。
   * 砸下来那一刻：脚印里的怪直接压死（BOSS 不算），骑士在脚印里吃 crushKnight 并被推出去；脚印外 shockR 以内（从柱子中心量）是冲击波：
   * 骑士吃 shockKnight、怪吃 shockEnemy，都被推开（knightKnock 骑士被推开的初速）。fallPx：柱子在天上时比落地位置高多少（画面外）。
   * seeThrough：柱子挡住骑士时，骑士身边半径 r（美术像素）的那一圈柱子挖空，边上 dither 格用网点过渡。
   * BOSS 战不落新的。数都是假设
   */
  pillar: {
    firstSec: 12, every: [6, 9] as [number, number], ring: [260, 560] as [number, number], aheadDeg: 70, aheadChance: 0.75, tries: 14,
    // half：正式图（Jacky 2026-11-28 选的正对机位那张，72×142 美术像素）底下那圈铁箍宽 72 格 = 144 屏幕像素，阴影和压人的范围跟它一样宽（原来 80）
    half: 72, warnSec: 1.4, dropSec: 0.14, holdSec: 2, riseSec: 1.2, solidRise: 0.25,
    shadowFrom: 0.3, shadowAlpha: [0.25, 0.65] as [number, number], wallPad: 30,
    crushKnight: 40, shockR: 160, shockKnight: 10, shockEnemy: 60, knightKnock: 950, fallPx: 900,
    seeThrough: { r: 26, dither: 6, liftPx: 30 },
  },
  hammer: {
    idle: [5, 9], first: [2, 8], warnSec: 1.0, dropSec: 0.12, holdSec: 0.45, riseSec: 1.1,
    radius: 150, knightDamage: 20, enemyDamage: 90, launchMul: 0.9, hang: 220, knightKnock: 1150, knockDecay: 6, ceiling: 640,
  } satisfies HammerCfg & Record<string, unknown>,
  /**
   * 蒸汽炉：天花板上固定几处。每处等 idle 秒 → 嘶嘶响、冒小股汽 hissSec → 喷 burstSec（一团汽从三成大涨满）→ 满着 lingerSec → 散 fadeSec。
   * 只挡视线、不掉血；骑士冲过去吹开（复用雾的吹开），怪身上的毒绿灯透得过（提议）
   */
  steam: {
    idle: [7, 13], first: [3, 12], hissSec: 1.0, burstSec: 0.5, lingerSec: 4, fadeSec: 1.5, radius: 280,
  } satisfies SteamCfg,
  /**
   * 升降地板（2026-11-28 Jacky：「可以，升降不错，而且可以和最后的 BOSS 战有联动」；数是第二关会话定的假设）：
   * 预警 warnSec（抖 + 边缘洋红，留时间逃）→ 沉 sunkSec → 升回 riseSec。开打 firstAt 秒后每 everySec 秒按 sinkOrder 轮流沉一块；
   * 拉杆冷却 leverCooldownSec。沉下去那一刻：那块上的怪烧死（BOSS 另算）；骑士掉 knightDamage、被弹回最近的地板（bounce = 弹出去的初速）。
   * 一个工段 2000 像素长，1 档 3 秒只跑 450，深处多半跑不掉——所以没跑掉不致命，只是扣一口血换位置。leverRadius：撞到拉杆的距离
   */
  floor: {
    warnSec: 3, sunkSec: 8, riseSec: 2, firstAt: 45, everySec: 30, leverCooldownSec: 20,
    knightDamage: 25, bounce: 900, leverRadius: 46,
  } satisfies Omit<FloorCfg, 'order'> & Record<string, unknown>,
  /**
   * 熔炼槽（2026-11-28 Jacky：「BOSS 出场的时候就可以转成第二种的暖色的地板……等 BOSS 出场的时候，这些熔炼液直接进场」）：
   * 平时空槽；BOSS 进场那一刻铁水从源头往里流，前沿每秒走 flowSpeed 像素，走到的格子灌满。cell：槽宽 = 格子边长。
   * 灌满的槽每 lightEvery 格一盏暖光；整个中厅再铺几盏大而淡的暖光（warm），地面整体变暖但压在骑士的热量光下面。
   * 铁水槽在 BOSS 战里烫不烫，等 MK II 方案（现在只是画面）
   */
  molten: { cell: 64, flowSpeed: 700, lightEvery: 3, lightRadius: 220, lightK: 0.45, warm: { radius: 900, k: 0.22, every: 1100 } },
  /**
   * 满地低雾（「蒸汽弥漫」，偶尔出现）：每隔 idle 秒一次（开局第一次在 first 秒），嘶嘶 hissSec → 涨 riseSec → 满 holdSec → 散 fadeSec。
   * steps：雾有几档浓度（按档换图，一格格多出雾，不整体淡入）
   */
  flood: { idle: [80, 120], first: [70, 110], hissSec: 1.5, riseSec: 2.5, holdSec: 8, fadeSec: 3, steps: 4 } satisfies FloodCfg & Record<string, unknown>,
  /**
   * 环境光（2026-11-28 概念图 1「冷钢地、热四周」比地牢亮一档、偏冷）：main = 全部、ground = 地面再多乘的那张。
   * 地牢是 0x8c8ea0 / 0x70737a（src/data/pixel.ts 的 LIGHTING）。假设，要 Jacky 看
   */
  ambient: { main: 0x9ea2b4, ground: 0x80848e },
  /** 地面零碎（油污、焦痕、地格栅、补丁板）撒多少张 */
  /** 2026-11-29 美术会话把地面零碎从 4 帧加到 58 帧，建议撒 300 以上（原来 90，一屏不到一件） */
  /** deckSkip：铺了整张钢板地面（forge_px_deck）时不用的帧——第 2、3 帧是按旧小方砖的平色画的整块地格栅和补丁板，放在新地面上是一块色差 */
  decals: { count: 320, deckSkip: [2, 3] },
  /**
   * 整张钢板地面（2026-11-29 Jacky：「地板完全不合格，要做出复杂的地面，金属材质的地板……」；为什么、怎么做见 docs/调研/锻造室-地板.md）：
   * 一格 = bayW × bayH 屏幕像素的一块嵌板（forge_px_deck 每帧一种；四边自带半根铆接压条，两块挨着就是一根铁梁）。
   * 一行行铺，隔行整体错开 stagger（像砌砖，竖梁不上下对齐，看不出方格）。grateChance：这一格换成铁格栅的概率；
   * grateLight：格栅底下透上来的那点暗红光（半径是屏幕像素）。
   * 有这张图就不再铺 forge_px_floor 的小方砖；地面零碎照撒（FORGE.decals，跳过 deckSkip 那两帧）
   */
  deck: { bayW: 256, bayH: 192, stagger: 128, grateChance: 0.06, seed: 11, grateLight: { radius: 150, color: 0x9a2a14, k: 0.5 } },
  /**
   * 地上固定机关的铁框（forge_px_frame，和井口同一种暗铁框 + 铜铆钉）：传送带四周一圈，框外沿比传送带往外多 beltEnd（两头，要把滚筒框进去）/
   * beltSide（两侧）屏幕像素（含框自己 16 厚），框里垫暗色的槽床 bed；拉杆底下一块 leverW × leverH 的带框钢板，中心比拉杆脚往上 leverDy。数都是假设
   */
  frames: { beltEnd: 44, beltSide: 24, bed: 0x14151b, leverW: 88, leverH: 64, leverDy: -6 },
  /**
   * 机关井口（2026-11-29 Jacky：以后会有很多从地面升起来的机关，「和地面的材质不冲突，并且美观」；规则 src/rules/forgeSocket.ts，画面 src/game/forgeSockets.ts）：
   * 平时盖着（就是地板的一格）；预警 warnSec → 盖板滑开 openSec → 机关站在托板上升起 riseSec → 立着；收回去 lowerSec、closeSec。
   * open：井口那个洞在井口图里的位置 [x0, y0, x1, y1]（美术像素；图的 manifest 里写了 open 就用图的）；
   * light：井口开着时井里那点暗红的光（半径是屏幕像素）。loads：升起来的东西各自的顶面高度（美术像素，图的最上面这么多行是顶面）。
   * 数都是假设；现在只有网址带 ?socket 时在开局位置旁边摆一个演示用的，正常游戏里还没有
   */
  socket: {
    warnSec: 0.9, openSec: 0.6, riseSec: 1.1, lowerSec: 0.9, closeSec: 0.6, demoHoldSec: 2.4, demoIdleSec: 1.6,
    open: [10, 6, 87, 59] as [number, number, number, number],
    light: { radius: 170, color: 0xc8481a, k: 0.45 },
    loads: { forge_px_pillar: { top: 49 } } as Record<string, { top: number }>,
  },
  /** 能打碎的物件：会沉的工段里不摆（沉下去会悬在坑上），只摆在中厅，所以数量乘 propsMul（不然挤满中厅） */
  propsMul: 0.35,
  /** 怪绕路的流场：格子边长、格子中心离墙至少多远算能走、多久按骑士位置重算一次（秒） */
  flow: { cell: 64, clearance: 24, updateSec: 0.25 },
};

/** 三个布局里离中心最远的那条边（世界像素）：WORLD 要装得下（src/data/balance.ts） */
export const FORGE_HALF_EXTENT = Math.max(
  ...Object.values(FORGE_LAYOUTS).flatMap((l) => l.rects.flatMap((r) => [Math.abs(r.x0), Math.abs(r.x1), Math.abs(r.y0), Math.abs(r.y1)])),
);

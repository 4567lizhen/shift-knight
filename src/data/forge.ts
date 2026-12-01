// 第二关锻造室 THE FORGE（2026-11-28 Jacky：「地形：由长方形拼接而成的钢铁锻造室，四周重型机器一直在工作，生产改造怪物的各种材料和部件。
// 特色：会影响人物和怪物方向的地面传送带，时不时从天而降砸飞骑士和敌人的重型锻造锤，从天花板喷射会遮挡视野的泄露蒸汽炉」）。
// 规则在 src/rules/forge.ts、src/rules/arenaShape.ts、src/rules/flowField.ts。数全是假设，没试玩。
// 坐标：世界像素，相对场地中心（游戏里加上 WORLD.cx / cy），y 向下。示意图在 review/美术样张/锻造室/锻造室_场地布局_三选一.png。
import type { Rect } from '../rules/arenaShape';
import type { HammerCfg, HammerDef, TroughSeg } from '../rules/forge';
import type { FloorCfg, Lever } from '../rules/forgeFloor';
import type { SteamCloudCfg } from '../rules/steamCloud';
import type { FogLook } from './fog';
import { LIGHTING } from './pixel';

type ZoneRect = Rect & { id: string };
const R = (id: string, x0: number, y0: number, x1: number, y1: number): ZoneRect => ({ id, x0, y0, x1, y1 });

export interface ForgeLayout {
  /** 区域（能走的长方形，并集）：每块有编号，地板升降按区域开关 */
  rects: readonly ZoneRect[];
  /** 挖掉、不能走的块 */
  holes: readonly Rect[];
  /** 骑士开局站哪儿 */
  start: readonly [number, number];
  hammers: readonly HammerDef[];
  /** 拉杆：骑士撞一下，让它管的那块区域沉下去 */
  levers: readonly Lever[];
  /** 按时间轮流沉的顺序（空 = 不沉） */
  sinkOrder: readonly string[];
  /**
   * 铁水渠（坐标对齐到 FORGE.molten.cell）：开局铁水桶浇满中间的圆池（pool）以后，铁水从 troughSources（挨着圆池的那几格）沿渠往外流，
   * 之后一直满着（2026-11-29 Jacky 定）。没有圆池的布局（A、C）没有渠
   */
  troughs: readonly TroughSeg[];
  troughSources: readonly (readonly [number, number])[];
  /** 中间的圆形铁水池：圆心、半径（世界像素，相对场地中心）。只有它烫骑士 */
  pool?: { x: number; y: number; r: number };
  /** 制造仓的位子（井口中心，相对场地中心）：支渠的尽头接在井口正面底下 */
  fabSpots?: readonly (readonly [number, number])[];
}

/**
 * 布局（2026-11-28 提给 Jacky 三选一；面积都和第一关的圆差不多，约 2400 万平方像素）。
 * **用 B 十字形**（2026-11-28 Jacky 拿十字形举例：「把这个整个房间分成五个区域，然后每个区域在一定时间的时候会动」，主线按 B 定）：
 * 中厅 c + 北 n、东 e、南 s、西 w 四个工段。三样机关按区域分（第二关会话的提议，Jacky 没细看）：
 * 中厅安全区（不沉，2 个蒸汽炉，四个角各一根拉杆）；北「熔炉工段」3 个蒸汽炉；东「冲压工段」3 台锤；西、南工段原来各有传送带
 * （2026-11-29 Jacky：「把第二关传送带去掉，把这个元素去掉，我认为不太好」，拿掉了）。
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
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
  },
  B: {
    rects: [R('c', -1300, -1300, 1300, 1300), R('n', -1100, -3300, 1100, -1300), R('e', 1300, -1000, 3500, 1000), R('s', -1100, 1300, 1100, 3300), R('w', -3500, -1000, -1300, 1000)],
    holes: [],
    // 骑士出生在圆池正下方（Jacky：「玩家出生在铁水罐的下方」），站在往南那条渠上（渠不伤人），侧身朝西；浇完往西跑
    start: [0, 352],
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
    // 中厅四个角各一根，顺时针管：西北 → 北、东北 → 东、东南 → 南、西南 → 西
    levers: [
      { x: -1200, y: -1180, zone: 'n' }, { x: 1200, y: -1180, zone: 'e' },
      { x: 1200, y: 1180, zone: 's' }, { x: -1200, y: 1180, zone: 'w' },
    ],
    sinkOrder: ['n', 'e', 's', 'w'],
    // 新布局（2026-11-29 Jacky：「可以，就这样」，图 review/美术样张/锻造室/第二关_新布局提议_圆池水渠井口.png）：
    // 圆池在中厅正中；四条主渠沿十字四条臂一直走到平台边（铁水从边上流进铁水海），每条臂跨一次「中厅 / 工段」交界；
    // 每个工段两段短支渠，尽头是制造仓的位子（井口 96×64 = 屏幕 192×128，渠接在它正面底下）
    // r = 铁水面半径（美术的 forge_px_pool：bed.r 99 × 2；Jacky 认的布局写的直径约 450，美术按它出图后铁水面是 396、框外沿约 508）
    pool: { x: 0, y: 0, r: 198 },
    troughs: [
      { x0: 0, y0: -256, x1: 0, y1: -3264 }, { x0: 256, y0: 0, x1: 3456, y1: 0 },
      { x0: -256, y0: 0, x1: -3456, y1: 0 }, { x0: 0, y0: 256, x1: 0, y1: 3264 },
      { x0: 0, y0: -2240, x1: -576, y1: -2240 }, { x0: 0, y0: -2816, x1: 576, y1: -2816 },
      { x0: 2240, y0: 0, x1: 2240, y1: -384 }, { x0: 3008, y0: 0, x1: 3008, y1: -384 },
      { x0: -2240, y0: 0, x1: -2240, y1: -384 }, { x0: -3008, y0: 0, x1: -3008, y1: -384 },
      { x0: 0, y0: 2432, x1: 576, y1: 2432 }, { x0: 0, y0: 3008, x1: -576, y1: 3008 },
    ],
    troughSources: [[0, -256], [256, 0], [-256, 0], [0, 256]],
    // 支渠尽头那一格的正上方（井口 192×128 的底边压在渠上）
    fabSpots: [[-576, -2320], [576, -2896], [2240, -464], [3008, -464], [-2240, -464], [-3008, -464], [576, 2352], [-576, 2928]],
  },
  C: {
    rects: [R('n', -3000, -2200, 3000, -600), R('s', -3000, 600, 3000, 2200), R('w', -3000, -600, -1000, 600), R('e', 1000, -600, 3000, 600)],
    holes: [],
    start: [-1300, 1500],
    levers: [],
    sinkOrder: [],
    troughs: [],
    troughSources: [],
    hammers: [], // 2026-11-28 固定锤子去掉了，改成随机落的铁柱（FORGE.pillar）
  },
};

export const FORGE = {
  /**
   * 地图外的铁水湖和平台的边（2026-11-29 Jacky 看了三张概念图选「A 为主」：场地是铁水湖上的钢平台；又定「对，不要墙」——
   * 「我们这是一个沿江海上的平台，请问这样的平台需要墙吗？」。北墙、墙顶、炉口、墙后的机器都拿掉了。
   * 美术会话的摆法写在共享笔记「美术-2026-11-29-地图外铁水-交接.md」；画面在 src/game/forgeSea.ts（铁水面、暗壳）和 forgeLevel.ts（平台的边）。
   * - parallax：铁水面跟着镜头动多少（1 = 和场地一起动；小于 1 看着在平台下面很远）。depth：铁水面垫在地板烤图（−10）下面。
   * - 铁水面怎么画见 FORGE.melt（2026-11-29 重做；原来的三色铁水图原地换色、漂的暗壳精灵都拿掉了）。
   * - outsideLight：场地外光照图的颜色（主图约七成亮、偏暖，不压黑；地面图白 = 不再多乘一次）；lit：各面往外多少还按场地打光（护栏、南边的侧面）。
   * - edgeLight：沿每条朝外的边每隔 every 一盏暖光，放在边外 out（北边 outN）；当固定灯，物件的落影背着它倒。
   * - edge：南边平台侧面多高（faceH）、护栏底边比边沿往下多少（railDrop，北边 railDropN）、高 railH；东西两边护栏条宽 railW；
   *   南边侧面底下每隔 pierEvery 一根墩子，墩子底边在边沿往下 pierDrop；外转角的柱子底边在边沿往下 postDrop。都是屏幕像素
   * 亮度七成、视差 0.6、暖光间距都是美术看着定的，假设，要 Jacky 看
   */
  /**
   * 铁水（2026-11-29 重做，Jacky：「现在的铁水非常不真实……能不能把它做成像第一关毒液那种，稍微带点泡，然后有流动效果……范围面积要大得多」；
   * 主线调研和样张 docs/调研/铁水重做.md、docs/看图/铁水重做_方案.jpg，他回「照这个改」，渣块顺流慢慢漂也认了）。画面在 src/game/forgeSea.ts：
   * 着色器按美术像素直接算——① 液面：顺着流向拉长、扭过的噪声做冷热起伏 + 一丝丝亮流纹；② 渣块：两种大小的 Voronoi 格里一部分结壳，
   * 壳比格子缩一圈（缩多少随处变：块边参差、块之间露铁水），近黑，块边最外一格烧亮，随液面一起顺流漂；③ 8 档颜色、档边 4×4 网点（和第一关毒液同一种画法）；
   * ④ 冒泡：鼓起亮包（外圈一圈暗）→ 破开荡一圈亮环 → 中间亮一下暗回去，破开时崩几颗火星、打一下暖光。
   * - tones：8 档颜色（冷壳黑褐 → 暗红 → 红 → 原铁水图三档 → 白热）；edges：热度落在哪一档的分界，档边 ±dither 之内用网点。
   * - temp：多烫（湖凉、渣多；水渠中间；圆池刚浇、几乎没渣）——同一种东西同一种画法，只差这一个数。
   * - flow：顺流漂多快（美术像素 / 秒）：湖按 lake 的方向；水渠顺着渠往外流（每格的方向按铁水从圆池流出去的先后算）；圆池慢慢往 pool 的方向转。
   * - noise：噪声图边长、一张图里几个起伏（bumps）、种子。raftScale：水渠里渣块缩成几成大。
   * - bubbles：每秒冒几个（rate = 整屏都是这种铁水时一秒几个；实际按画面里露出来多少算），同一层最多 max 个；半径 r（美术像素）、寿命 life（秒），
   *   第 pop 成时破开；破开崩 sparks 颗火星、打一盏 light（半径、亮度、几秒灭）。只在镜头里冒。
   * 大小、快慢、渣有多少、亮度都是样张的假设，实机看过再调
   */
  melt: {
    tones: ['#160a08', '#2a110c', '#4e170d', '#8a240f', '#c8481a', '#f08a2a', '#ffd27a', '#fff3c8'],
    edges: [0.12, 0.22, 0.34, 0.48, 0.62, 0.76, 0.9],
    dither: 0.025,
    temp: { lake: 0.3, channel: 0.5, pool: 0.9 },
    flow: { lake: [7, 1.8] as [number, number], channel: 10, pool: [2, 0.6] as [number, number] },
    noise: { size: 256, bumps: 32, seed: 77 },
    // 渣块多大（样张的两种格子 30、13 美术像素乘这个）：水渠很窄，渣块缩一半；
    // channelSlag：水渠里的渣块最长不超过渠宽的几成（2026-11-29 Jacky：「最长的不应该超过这个铁水水渠的这个宽度」）
    raftScale: { channel: 0.5 },
    channelSlag: 0.8,
    /**
     * 圆池沸腾、翻滚（2026-11-29 Jacky：「大锅里面的这个特效做的再多一点，可以加点什么那种冒泡、沸腾、翻滚的那种特效和感觉」）：
     * - 小泡：池里每 cell × cell 美术像素一格，每格平均 every 秒一个周期、dense 成的周期在格子里随机一点冒一个半径 r 的小泡，泡占周期的 life 成（鼓起 → 破开荡一圈）；不冒在渣块上；
     * - 翻滚：液面绕池心来回晃 swirl 弧度（每秒 swirlSpeed 弧度地晃，越往外每美术像素晚 ripple 拍），池里的液面扭得快 warp 倍；
     * - 大泡：每 every 秒（随机）在池里冒一个半径 r 的大泡，活 life 秒（鼓起时把旁边的渣块、流纹往外顶，破开崩更多火星、溅一把铁水滴）。
     * 都是假设，看过再调
     */
    /**
     * 圆池定期喷发（2026-11-29 Jacky：「再加一条要定期猛烈喷发」；第一版代码画的大球、铁水柱他嫌难看、不合物理，按真实熔岩湖冒大泡重做，
     * 方案「可以，按这个做」；画面在 src/game/forgeErupt.ts）。池满了以后 first 秒第一次，之后每 every 秒（随机）一次：
     * - 憋 warnSec 秒：翻滚、沸腾越来越凶；池心一片（heave.r 美术像素，边上不规则）往上拱、发白，把旁边的液面往外顶 heave.push；
     *   液面一圈圈往外推（waves：间隔 len、每秒 speed 美术像素、推到池子半径的 reach 成）；地面轻震 warnTrauma、一声闷响。
     * - 爆：美术的逐帧图 sprite（spriteFps）；崩 sparks 颗火星、镜头震 trauma、闪光 light、炸响；池面荡开 ripple.rings 圈涟漪
     *   （每秒 speed 美术像素、一圈比一圈晚 gap 秒、life 秒）。
     * - 铁水滴（drops，世界像素）：冠 = 池心四周 r 远一圈往外 speed、往上 up 甩（有图时只甩 withArt 颗飞出画框的）；喷流 = 头 sec 秒每秒 perSec 颗
     *   从池心往上冲，一开始冲 up[1] 高、越往后越低（图没到时才有）；flat = 地面方向的速度在纵向压扁多少（俯角）；gravity 重力；size 几个美术像素；
     *   飞 coolSec 秒从白热凉到暗红（colors：描边 + 由热到凉）；落回池子 poolSplash 成冒一个小泡；落在地板上留一块斑，spotSec 秒冷掉、fadeSec 秒淡掉。
     * - calmSec 秒平息。只是画面，不伤人（2026-11-29 Jacky 定：「只是画面」）。数都是假设
     */
    erupt: {
      first: 10, every: [16, 24] as [number, number], warnSec: 1.8, burstSec: 1.6, calmSec: 2.0,
      sparks: 50, trauma: 0.45, warnTrauma: 0.3,
      light: { radius: 760, k: 1.1 },
      heave: { r: 30, push: 10, waves: { len: 13, speed: 24, reach: 0.92 } },
      ripple: { rings: 3, speed: 60, gap: 0.22, life: 1.7 },
      // 美术的逐帧图（2026-11-29，交接笔记「美术-2026-11-29-圆池喷发逐帧图-交接.md」）：12 帧 12 fps，第 popFrame 帧（冠撕开冲到最高那下）
      // 闪光、震屏、炸响、甩出画框的铁水滴；第 rippleFrame 帧起池面的大涟漪从 rippleFrom 美术像素（图里最后那圈涟漪的边）接着往外荡；
      // 放完 fade 秒淡掉（最后一帧还悬着几颗铁水滴）。图已经调亮过一档，代码不再提亮
      sprite: 'forge_px_erupt',
      spriteFps: 12,
      popFrame: 2.5,
      rippleFrame: 9,
      // 第二版（正圆涟漪、画布加高到 160×208）第 9–12 帧最外圈半径 55 / 55 / 62 / 56 格：大涟漪从 56 格接
      rippleFrom: 56,
      fade: 0.18,
      flash: { radius: 820, k: 1.3, sec: 0.45 },
      drops: {
        max: 260, gravity: 900, flat: 0.55, size: [1, 3] as [number, number], coolSec: 0.9,
        crown: { n: 90, withArt: 30, r: [14, 40] as [number, number], speed: [80, 320] as [number, number], up: [260, 560] as [number, number] },
        jet: { sec: 0.6, perSec: 90, speed: [0, 45] as [number, number], up: [360, 820] as [number, number] },
        poolSplash: 0.35, spotSec: 3, fadeSec: 2, maxSpots: 60,
        colors: [0x2a110c, 0xfff3c8, 0xffd27a, 0xf08a2a, 0xc8481a, 0x8a240f] as number[],
      },
    },
    boil: {
      cell: 9, every: 1.6, life: 0.4, dense: 0.35, r: [1, 2.6] as [number, number],
      swirl: 0.12, swirlSpeed: 1.6, ripple: 0.06, warp: 4,
      big: { every: [0.9, 2.0] as [number, number], r: [11, 16] as [number, number], life: [1.4, 1.9] as [number, number] },
    },
    bubbles: {
      max: 12,
      rate: { lake: 4, pool: 24, channel: 10 },
      r: { lake: [5, 8] as [number, number], pool: [4, 9] as [number, number], channel: [2, 3] as [number, number] },
      life: [1.0, 1.3] as [number, number],
      pop: 0.45,
      sparks: 5,
      // 大泡破开溅几颗铁水滴（按泡多大乘）
      drops: 12,
      light: { radius: 120, k: 0.55, sec: 0.35, color: 0xffb060 },
    },
  },
  sea: {
    parallax: 0.6,
    depth: -11,
    /**
     * 铁水海里漂的尸体（2026-11-29 Jacky：「下方的铁水海应该偶尔会飘过去一些我们现在这些怪物的尸体」；图是美术会话的 forge_px_float_*，各 2 帧）。
     * 第一版每 15～35 秒才从画面边外刷一具、一秒漂 34 像素，镜头一跑就被甩出画面收掉，实际上几乎看不到（Jacky：「我没有看到……为什么没有？」）。
     * 现在：画面里露出铁水湖、看得到的漂尸又不到 visible 具时，隔 every 秒在露出来的湖面上浮上来一具（fade 秒慢慢显形），跟着湖面的铁水一起漂，
     * 漂够 life 秒或者离镜头很远了就沉下去；同时最多 max 具。底下一圈亮铁水（不然暗的铁块混在黑渣里看不出来）。和铁水同一个视差、被平台挡住
     */
    corpses: {
      visible: 2, max: 8, every: [2, 5] as [number, number], life: [25, 45] as [number, number], fade: 1.5,
      keys: ['forge_px_float_iron_half', 'forge_px_float_iron_fist', 'forge_px_float_welder', 'forge_px_float_roller', 'forge_px_float_ramcart', 'forge_px_float_mk2_leg', 'forge_px_float_mk2_plate'],
    },
    outsideLight: { main: 0xb4845e, ground: 0xffffff },
    lit: { side: 20, north: 52, south: 80 },
    edgeLight: { every: 300, out: 70, outN: 90, radius: 330, color: 0x9a2a14, k: 0.55, flicker: 0.1 },
    // pierClear：水渠从南边流出平台的地方左右这么远不放墩子。
    // 出水口（2026-11-30 Jacky：「那个地方不应该有栅栏，应该有一个铁水的出口」）：南北两边护栏在渠中线左右 mouthHalf 处断开，
    // 断口两头各立一根端头柱（forge_px_post，柱子宽 32，中间净空 2 × 44 − 32 = 56，渠里铁水宽 20、北边翻边那一卷宽 42）；
    // 东西两边的护栏条在渠中线上下 mouthHalfV 处断开，正好断在护栏条自己的柱子上（每 66 一根，断口净空 54），不另立柱子——
    // 立着的柱子在渠南边会挡住往外流的铁水
    edge: { faceH: 80, railDrop: 4, railDropN: 6, railH: 50, railW: 20, pierEvery: 260, pierDrop: 160, postDrop: 8, pierClear: 70, mouthHalf: 44, mouthHalfV: 27 },
  },
  /**
   * 危险提示（2026-11-29 Jacky：落铁柱、地板往下沉「一定一定要给会被影响到区域一个很明显的……粉色感叹号的一个提示，并且高频的震动」，
   * 画面在 src/game/forgeWarn.ts）。都画在光照图上面。
   * icon：警示图标（ui_px_warn_pop / _pulse / _out，美术会话出的）中心在出事的地方上方 lift 屏幕像素；弹出来以后上下浮 bob（每秒 bobHz 下，美术建议周期约 0.6 秒），
   *   每秒换 jitterHz 次随机偏移，幅度从 jitter[0] 涨到 jitter[1] 个美术像素（美术建议 ±3 屏幕像素）。zoneEvery：要沉的工段里每隔多少屏幕像素放一个（整块都看得到）。
   * area：整块受影响的区域——一层洋红（不亮 / 亮两档透明度 fill），一明一暗的快慢从 pulseHz[0] 涨到 pulseHz[1]；一圈 border 宽的洋红实线框，跟着抖 jitter 格。
   * 数都是假设
   */
  warn: {
    icon: { depth: 20.5, lift: 120, bob: 6, bobHz: 1.7, jitterHz: 30, jitter: [1, 2] as [number, number] },
    zoneEvery: 480,
    /**
     * 要沉的工段只露出一部分在画面里、网格上的图标都不在画面里时，在露出来的部分上补放一个：中心离工段边至少 viewInset；
     * iconW × iconH = 图标在屏幕上多大（让它整个留在画面里）
     */
    viewInset: 16,
    iconW: 116,
    iconH: 120,
    area: { fill: [0.04, 0.16] as [number, number], pulseHz: [3, 10] as [number, number], border: 6, jitter: 1 },
  },
  /** 用哪个布局（2026-11-28 定 B 十字形；网址 ?forge=A / C 临时换） */
  layout: 'B' as 'A' | 'B' | 'C',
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
   * 升降地板（2026-11-28 Jacky：「可以，升降不错，而且可以和最后的 BOSS 战有联动」；数是第二关会话定的假设）：
   * 预警 warnSec（抖 + 边缘洋红，留时间逃）→ 沉 sunkSec → 升回 riseSec。开打 firstAt 秒后每 everySec 秒按 sinkOrder 轮流沉一块；
   * 拉杆冷却 leverCooldownSec。沉下去那一刻：那块上的怪烧死（BOSS 另算）；骑士掉 knightDamage、被弹回最近的地板（bounce = 弹出去的初速）。
   * 一个工段 2000 像素长，1 档 3 秒只跑 450，深处多半跑不掉——所以没跑掉不致命，只是扣一口血换位置。leverRadius：撞到拉杆的距离
   */
  // sinkingSec：预警完慢慢沉多久（2026-11-29 Jacky：平台「开始疯狂的震动，然后缓缓的沉到铁水湖里面」，这段时间骑士还能站在上面、能走开）
  // 预警提前 2 秒（2026-11-29 Jacky：「第二关平台下降提示提前2秒」）：warnSec 3 → 5、firstAt 45 → 43，按时间轮流的那几块开始往下沉的时刻不变
  // （第 48 秒，之后每 30 秒）。拉杆、MK II 撞塌是拉 / 撞那一下才开始预警，没法再早，所以它们沉下去比原来晚 2 秒
  floor: {
    warnSec: 5, sinkingSec: 3, sunkSec: 8, riseSec: 2, firstAt: 43, everySec: 30, leverCooldownSec: 20,
    knightDamage: 25, bounce: 900, leverRadius: 46,
  } satisfies Omit<FloorCfg, 'order'> & Record<string, unknown>,
  /**
   * 工段沉 / 升的画面（2026-11-29 Jacky：平台「开始疯狂的震动，然后缓缓的沉到铁水湖里面，并且有铁水慢慢漫过这个平台」；
   * 原来一预警完整块瞬间变成坑、护栏还留在原地）。这块地板、它的护栏 / 侧面 / 墩子 / 柱子是一起的：
   * - 预警：整块乱抖，幅度从 shake[0] 涨到 shake[1] 像素，每秒换 shakeHz 次；
   * - 慢慢沉：往下沉到 drop 像素、越来越暗（tint 到 dark），抖得越来越小；铁水从四边往中间漫上来（前沿不齐，jag 美术像素），
   *   护栏、侧面这些在后六成里淡掉；沉到底整块看不见、全是铁水；
   * - 升：从 drop 升回来，刚出铁水时烧得发红（hot），慢慢凉回去；铁水从中间往四边退。
   * plunge：骑士没走开、跟着沉下去（Jacky：「随着平台一一点点落入铁水当中。然后扣除玩家一半的血量，再将玩家传送到地图中间，给予玩家三秒的无敌帧。
   * 如果玩家低于半血，则直接判定玩家死亡」）——扣 loss 成最大血量（不够扣就死），传回开局的地方（圆池正南；地图正中是圆池），无敌 invulnSec 秒；
   * 沉的时候骑士跟着往下沉、身子从脚开始被铁水吞掉（最多吞到 under 成）。数都是假设
   */
  sinkLook: { shake: [2, 8] as [number, number], shakeHz: 24, drop: 24, dark: 0x5a2416, hot: 0xffa070, jag: 8, under: 0.85 },
  plunge: { loss: 0.5, invulnSec: 3 },
  /**
   * 铁水渠（2026-11-29 改：开局浇满圆池以后从圆池往外流，之后一直满着；原来是 BOSS 进场才从各工段尽头往中厅灌，拿掉了）：
   * 前沿每秒走 flowSpeed 像素，走到的格子灌满。cell：渠宽 = 格子边长。
   * 灌满的渠每 lightEvery 格一盏暖光；整个中厅再铺几盏大而淡的暖光（warm），地面整体变暖但压在骑士的热量光下面。
   * 水渠不伤人（Jacky：「只有圆池伤人」）
   */
  // surfaceDepth：圆池、水渠里的铁水画在哪一层——地面光照图（actors − 0.01）上面一点、地上的零件（actors − 0.009）下面：只被主光照图乘一次，和铁水湖一样亮
  /**
   * 热浪（2026-11-29 Jacky「接着做热浪」，src/game/forgeHeat.ts；数都是假设）：
   * amp 最热的地方画面最多错开几个美术像素；min 错开不到这么多格的不错（大部分地方不动，一缕一缕地抖）；
   * scale 噪声一格多少美术像素（越大扭得越宽缓）；speed 往上飘多快（美术像素/秒）；fps 一秒换几次（像素动画那样一帧一帧跳，不是平滑滑动）；
   * pool / channel / edge 三处多热（0–1）：圆池最热，水渠弱一点，平台外面那一圈铁水湖；soft 圆池边往外淡出几圈、每圈多宽（世界像素）；
   * noise 噪声图边长、octaves 噪声的倍频、seed
   */
  heat: {
    amp: 4,
    min: 0.5,
    scale: 1,
    speed: 16,
    fps: 12,
    pool: 1,
    channel: 0.5,
    edge: 0.55,
    soft: { steps: 2, step: 28 },
    noise: 128,
    octaves: [
      [8, 0.5],
      [16, 0.35],
      [32, 0.15],
    ] as [number, number][],
    seed: 7,
  },
  molten: {
    cell: 64, flowSpeed: 110, lightEvery: 3, lightRadius: 220, lightK: 0.45, warm: { radius: 900, k: 0.22, every: 1100 }, surfaceDepth: 4.9905,
    /**
     * 往前流的样子（2026-11-30 Jacky：「一个细的水先流过去，然后后面的水再蔓延上」，src/rules/forgeStream.ts）：最前面半宽 thin 的一股细流
     * （渠里铁水半宽 10），头往后 lead 那么长都是细流（最前 nose 是圆头），再往后到 taper 慢慢变宽到满渠；变宽那段两边起伏最多 wobble
     * （一个包 wobScale 长、每秒往前爬 wobDrift 个包），细流中线左右晃最多 meander。瀑布照同样的规矩（翻过边沿时先一股细的，按瀑布流得快的倍数往下走）。
     * hot：头那里多大一片（美术像素）最亮（和工段沉下去时漫进来的那条前沿一样亮）。世界像素，数是假设
     */
    stream: { thin: 4, lead: 48, taper: 110, nose: 6, wobble: 2, meander: 2, wobScale: 14, wobDrift: 1.2, hot: 9 },
  },
  /**
   * 开局浇铁水（2026-11-29 Jacky 定；规则 src/rules/forgePour.ts）：骑士站起来以后先静 waitSec → 桶降 lowerSec → 倾斜 tiltSec → 浇 pourSec（圆池一点点满）
   * → 回正 untiltSec（这时骑士能动了）→ 吊上去 raiseSec。浇的时候镜头往上抬 cameraLift，圆池和桶都在画面里。
   * 桶停在圆池圆心上方 hang 屏幕像素（桶底），从画面上方 fromAbove 降下来；桶身 bucketW × bucketH（占位）。网址带 ?t= / ?boss / ?bossonly 直接浇完
   */
  pour: {
    // tiltSec / untiltSec 跟着桶的逐帧走（tilt 9 帧 8 帧/秒、back 8 帧 8 帧/秒）
    waitSec: 0.6, lowerSec: 2.2, tiltSec: 1.15, pourSec: 4.5, untiltSec: 1.0, raiseSec: 2.0,
    cameraLift: 300, hang: 110, fromAbove: 760, bucketW: 160, bucketH: 128,
  },
  /**
   * 制造仓（2026-11-29 Jacky 定，数「可以，按这组数做」；规则 src/rules/forgeFabs.ts，画面 src/game/forgeFabs.ts）：圆池浇满后 firstSec 秒升第一个，
   * 场上不到 max 个时每 every 秒补一个（BOSS 来了不升）；升起来 buildFirst 秒后造第一个铁人、之后每 buildEvery 秒一个，自己造的同时最多 ownMax 个活着。
   * 血、体型在 FORGE_ENEMIES.forge_fab。打坏 / 所在工段沉下去：炸开，原地淌一摊半径 puddleR 的铁水烧 puddleSec 秒。
   * 离骑士不到 awayFromKnight 的位子不升（别在脚底下冒出来）；铁人从井口正面往前 exitDy 的地方走出来
   */
  // 正式图（美术会话）：开门那段第 releaseFrame 帧铁人走出来、开完停 openHold 秒；炸开那段播完停 burstHold 秒再沉回井里
  fab: { firstSec: 15, every: 35, max: 3, buildFirst: 5, buildEvery: 14, ownMax: 3, puddleR: 80, puddleSec: 4, awayFromKnight: 300, exitDy: 40, releaseFrame: 6, openHold: 0.3, burstHold: 1.0 },
  /**
   * 蒸汽陷阱（2026-11-29 Jacky 定，数「可以，按这组数做」；画面 src/game/forgeTraps.ts，血在 FORGE_ENEMIES.steam_trap）：
   * 圆池浇满后 firstSec 秒开始，同时最多 max 台；在离骑士 ring 的一圈里挑空地升起来（离边 / 圆池 / 水渠 / 拉杆 / 制造仓的位子 / 别的陷阱至少 clear）。
   * 升到头等 waitSec → 憋气 windupSec（锅身抖、冒小股气 puff）→ 喷 sprayDur 秒（每秒往四周喷 spray.amount 的浓雾，半径 spray.radius、往外推 spray.speed 像素 / 秒，
   * 雾是第一关那种流体雾、只挡视线）→ 停 holdSec → 缩回去；again 秒（随机）以后在别处再升一台。nozzleY = 喷嘴在脚底往上多高。BOSS 战不升新的
   */
  trap: {
    firstSec: 20, max: 2, waitSec: 1.5, windupSec: 1.5, sprayDur: 1.2, holdSec: 2, again: [6, 12] as [number, number], ring: [300, 800] as [number, number],
    // nozzleY：喷嘴那一圈在脚底往上多高（正式图 74×63，喷嘴在最上面十来行）；sprayFrom：喷那段第几帧开始放雾
    // 2026-11-30 蒸汽三倍大以后：喷那一下（spray）只管看得见的「往外冲」那股气，蒸汽团本身见 cloud
    nozzleY: 112, sprayFrom: 2, spray: { radius: 220, amount: 1.5, speed: 300 }, puff: { amount: 0.6, speed: 90 },
    // 锅膛里的火光（2026-11-30 蒸汽能把机关整个盖住以后加的：不然玩家在蒸汽里找不到它，「摧毁其中的蒸汽装置」做不到）：
    // 机关立着时在锅身中间（脚底往上 y）亮一盏暖光，憋气时更亮、跳得快；蒸汽在灯下更亮，隔着蒸汽看得到一团亮处就是机关
    light: { y: 56, radius: 260, color: 0xff8a3c, k: 0.5, windupK: 0.85, flicker: 0.12 },
    // 光只照亮蒸汽还不够显眼（和骑士自己那盏灯分不出来），再画一团橙色的光晕（美术像素半径 r，三档网点，加法叠），
    // 画在蒸汽和进蒸汽后屏幕那层的上面（灯光穿得透雾：骑士在蒸汽里也找得到机关）。
    // 机关周围 sample 像素以内的蒸汽浓到 full 时最亮（没有蒸汽就不画），憋气时亮到 windupAlpha
    halo: { r: 44, color: 0xff9a4a, alpha: 0.75, windupAlpha: 1, sample: 70, full: 0.8 },
    clear: { edge: 40, pool: 180, trough: 110, lever: 170, fab: 230, trap: 320 },
    /**
     * 喷出来的那团蒸汽（2026-11-30 Jacky：「蒸汽陷阱的蒸汽扩大到三倍，然后蒸汽浓度进一步提升」；规则 src/rules/steamCloud.ts）。
     * 改之前实测（?level=2&seed=1，喷完 1 秒）：浓度过 0.4 的地方最远离喷嘴 250 像素，喷完 7 秒左右淡到看不清。
     * radius 750 = 250 的三倍（按半径）；peak = 中间多浓（平常的雾最浓 0.7）。机关立着时一直在，自己缩回去以后 fadeSec 秒散完（和原来差不多），
     * 被打坏 brokenFadeSec 秒散完。边按噪声起伏 lumps 倍（噪声一格 noisePx 像素，最大的起伏约 32 格）。
     * relax：雾往这团蒸汽靠多快（长、被推开后补回来）；散的时候换成 fadeRelax（快一点跟上，不然打坏以后还要多等一秒多才散）。数都是假设
     * 第二版（2026-11-30 Jacky：「蒸汽机关的雾气应该受到角色的影响，和第一关的雾气一样和角色，场景产生互动」，看了原因和改法回「可以，这么改」）：
     *   实测第一版骑士一档跑过长满的蒸汽（浓 1.43），身后 0.1 秒压到 0.45、0.5 秒就补回 1.05（过了画面最浓那档 0.95，看着跟没推一样）。
     *   peak 1.3 → 1.0：别远远浓过画面最浓那档，推薄的、堆起来的才分得出；
     *   长满 holdAfter 秒以后整团只按 hold 往回靠（推开的地方主要靠两边堆起来的雾流回来，和第一关一样一两秒），喷嘴周围 nozzleR 以内照旧 relax
     */
    cloud: {
      radius: 750, peak: 1.0, growSec: 2.5, fadeSec: 7, brokenFadeSec: 1.5, linger: 1.5,
      edge: 0.4, lumps: 0.45, inner: 0.2, noisePx: 16, noiseDrift: 1.5, relax: 1.2, fadeRelax: 3.5,
      hold: 0.25, holdAfter: 1, nozzleR: 160,
    } satisfies SteamCloudCfg,
  },
  /**
   * 蒸汽的样子（2026-11-30 Jacky：「蒸汽的高度的话，需要漫过所有的敌人和主角本身，而且当玩家的角色进入到烟雾范围之内之后，
   * 要给玩家的屏幕上加一层被烟雾遮盖的效果……目的就是要为了遮挡玩家的视线，让玩家远离这个区域，或者是摧毁其中的蒸汽装置」）。
   * look：这一关的流体雾整套换掉（src/data/levels.ts 的 fogLook）——画在所有角色上面，按谁在前谁在后盖（occlude：人背后的蒸汽不盖他）；
   *   depth 在光照图和怪的发光层上面（第一版画在光照图下面，骑士那盏灯一乘，蒸汽成了一团发黄的光球）：明暗、灯色都由雾自己的着色器读光照图算（lit）；
   *   地上的蒸汽往上盖 rise.height 个美术像素（120 = 240 屏幕像素：最高的制造仓 196、骑士 102，再留出骑士跑过推开的那一圈），越往上越淡到 rise.top；
   *   第二版 rise.front：这一列一路叠起来（原来只看最浓的一点，前面一堵没被推的蒸汽把推开的沟整个挡住）；stir：推开的范围、刀扇出去的距离放大（蒸汽一人多高）；
   *   比第一关的雾浓得多（alphas、封顶 maxAlpha 0.88：最浓的地方还隐约看得到骑士的影子），暗处也不怎么变淡（darkMul）；灯下偏白（color）、暗处灰（dark），灯色染一点（glowTint）。
   *   颜色都是调色之前的：第二关的调色表（forge_lut）很暖，中灰 0x808080 调完是 #ac936f（沙色），所以这里挑偏蓝的，调完才是偏暖的白灰
   *   （0xa0b4d8 → #c9c5bc、0x687484 → #7f7c71；遮盖三档调完是 #afaa9e / #c9c5bc / #ded8ca，2026-11-30 按调色表算的）。
   * veil：骑士进了蒸汽，整个屏幕盖一层蒸汽（调研见 docs/调研/锻造室-蒸汽遮挡视线.md；画面 src/game/forgeSteamVeil.ts）：
   *   骑士脚边 sample 像素以内蒸汽本来有多浓（原始浓淡，第二版起不算骑士自己推开的那一圈，不然一跑起来遮盖就退了）从 enter[0] 到 enter[1]，遮盖从 0 到满；进去每秒 rateIn、出来每秒 rateOut 往目标靠。
   *   满的时候：离骑士 clear 像素以内只盖 near，到 far 像素盖到 alpha（再往外不变），屏幕四边再加 edge；
   *   没满的时候不是整屏一起变淡（第一版那样，淡到一半满屏都是稀稀拉拉的网点），而是看得见的那一圈从屏幕外缩进来 / 退出去（像视野变小、变大）；
   *   三档颜色（薄到厚）colors，档和档之间 4×4 网点；纹路钉在世界上、按 drift（美术像素 / 秒）慢慢飘。
   *   fog（第二版，Jacky 要蒸汽和角色、场景互动）：每一点还要看那里地上的蒸汽有多浓——浓淡 fog[0] 以下不盖、fog[1] 以上盖满：
   *   骑士跑过、挥刀扇开、爆炸掀开的地方，屏幕上这层也跟着开，过一两秒蒸汽流回来又合上；蒸汽团外面也不盖。
   *   depth：光照和暗角上面、靴子火和方向圈下面（玩家还能看到自己在哪、往哪跑）。数都是假设
   */
  steam: {
    look: {
      color: 0xa0b4d8,
      levels: [0.25, 0.45, 0.7, 0.95] as [number, number, number, number],
      alphas: [0.22, 0.5, 0.74, 0.86] as [number, number, number, number],
      dither: 0.75,
      detail: {
        seed: 5, size: 128, octaves: [[4, 0.4], [8, 0.33], [16, 0.27]] as readonly (readonly [number, number])[],
        base: 0.45, amount: 1.1, drift1: [3.2, -4.1] as [number, number], drift2: [-1.9, -3.4] as [number, number], scale2: 0.71,
      },
      dMax: 2,
      markBoost: 0,
      thick: { knee: 1.0, room: 0.5, maxAlpha: 0.88, grain: 0.15, grainFrom: 0.6, grainFull: 1.4 },
      top: { level: 1.1, alpha: 0.88, gate: 1.0 },
      depth: LIGHTING.depth + 0.25,
      lit: { ambient: 0x8c8ea0, darkMul: 1.0, litMul: 0.15, glowTint: 0.12, dark: 0x687484, flipY: false },
      rise: { height: 120, steps: 16, top: 0.45, front: 3 },
      stir: { radiusMul: 3, travelMul: 2 },
      whiten: { from: 1.15, full: 1.6, k: 0.55, color: 0xd0dcf8 },
      occlude: true,
    } satisfies FogLook,
    veil: {
      sample: 80, enter: [0.25, 0.75] as [number, number], rateIn: 3, rateOut: 1.6,
      clear: 70, near: 0.2, far: 280, alpha: 0.9, edge: 0.06,
      colors: [0x8c9cb8, 0xa0b4d8, 0xb0c4e8] as [number, number, number],
      drift: [6, -9] as [number, number],
      fog: [0.3, 0.9] as [number, number],
      depth: LIGHTING.depth + 0.8,
    },
  },
  /** 圆池：骑士中心进到圆里（再往里 inset）每 tick 秒掉 dps × tick 血（只烫骑士，不烫怪——照第一关毒液）；圆池上不落铁柱、不摆物件。数是假设 */
  // enemyOverlap：怪的身子最多压到圆池铁水边上几成（怪不踩铁水，被打进去的推回池边）
  pool: { dps: 16, tick: 0.5, inset: 12, glow: { radius: 420, k: 0.55 }, enemyOverlap: 0.5 },
  /**
   * 铁水往下淌（正式图 forge_px_spill 竖着接 + 底下 forge_px_ladle_splash 一朵水花；没图时 edge / joint 是占位那截的长度）。屏幕像素：
   * edgeSouth = 南边从平台边一直淌到铁水海（侧面 80 再往下一点）；edgeSide = 东西边在边外面往下淌多长、sideOut 离开边多远、sideUp 从渠中线往上提多少；
   * joint = 工段沉下去时渠口往坑里淌多长；behind = 朝北的流到后面看不见，只在边外这么远冒一朵水花。scroll：贴图每秒往下走几个美术像素（美术建议往下滚，快慢等 Jacky 看，假设）
   */
  pourFall: { edge: 70, joint: 90, edgeSouth: 112, edgeSide: 72, sideOut: 26, sideUp: 10, behind: 26, scroll: 30 },
  /**
   * 铁水从平台边流进湖的地方，湖面的反应（2026-11-29 Jacky：「这些铁水流到铁水湖当中的时候，也应该溅一点水花。所以说铁水湖应该也有反应」）：
   * 落点那一小片被冲得翻亮（churn 美术像素）、一圈圈往外荡的涟漪（rings 圈，每秒荡 speed 美术像素，荡到 reach 美术像素淡掉；俯角压扁 flat），
   * 落点附近每秒多冒 bubbles 个泡。同时最多 max 个落点（离镜头近的）。数是假设
   */
  pourImpact: { max: 8, churn: 7, rings: 2, speed: 22, reach: 30, flat: 1.7, bubbles: 2.5 },
  /**
   * 平台边铁水的逐帧图（美术会话 2026-11-29，交接笔记「美术-2026-11-29-平台边铁水流进湖-交接.md」；都是 8 帧 12 fps 循环，锚点在 manifest）：
   * 南 forge_px_pour_s（锚点 = 渠中线 × 南沿，到侧面底为止）+ 底下 forge_px_pour_splash（锚点放在南沿往下 splashDrop 像素）；
   * 东 forge_px_pour_side（锚点 = 东沿 × 渠中线，整段带水花，西边左右翻）；北 forge_px_pour_n（锚点 = 渠中线 × 北沿，画在护栏后面）。
   * impact：铁水落进湖的地方（湖面翻亮、涟漪、冒泡）离锚点多远（世界像素；东边的 x 往外，西边翻过来）
   */
  pourArt: {
    fps: 12, splashDrop: 78,
    /**
     * 南、东、西的瀑布改用水渠同一个着色器画（2026-11-29 Jacky：美术那张「铁水瀑布比水渠宽」「没有废铁渣」，回「可以，这么改」）：
     * 宽度、渣块、颜色都和水渠一样，往下流得快 speed 倍。南：从渠口顺着侧面往下 southLen；东西：在边外 sideOut 处往下落 sideLen。
     * 底下接美术的水花 forge_px_pour_splash。北边那一卷照旧用美术的 forge_px_pour_n（在护栏后面）
     */
    // railOut：东西两边护栏条伸出平台边多宽——东西的水花伸到这条线里面的那半截裁掉（湖在平台下面，那部分被平台挡住）
    fall: { southLen: 78, sideOut: 30, sideLen: 96, speed: 4, railOut: 20 },
    /**
     * 水花画在光照层上面多少（LIGHTING.depth + 这个；暗角在 +0.5，要在它下面）。2026-11-29 Jacky：「涟漪一半黄色，一半红色」——
     * 南边那朵正好跨在平台光照（平台往外 FORGE.sea.lit）和铁水湖光照（压到七成、偏红）的分界线上；铁水自己发光，画在光照上面三处一个颜色。
     * 瀑布那几条（ForgeLevel.fallRects）在主光照图上算进平台的范围，整条和水渠同一套光照
     */
    splashAboveLight: 0.2,
    impact: { s: [0, 82] as [number, number], side: [30, 100] as [number, number], n: [0, -80] as [number, number] },
  },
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
   * 地上固定机关的铁框（forge_px_frame，和井口同一种暗铁框 + 铜铆钉）：拉杆底下一块 leverW × leverH 的带框钢板，中心比拉杆脚往上 leverDy。
   * （传送带原来坐在带框的暗色槽床里，2026-11-29 传送带拿掉了。）数都是假设
   */
  frames: { leverW: 88, leverH: 64, leverDy: -6 },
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
    loads: { forge_px_pillar: { top: 49 }, enemy_forge_fab: { top: 22 }, enemy_forge_fab_burst: { top: 22 }, enemy_steam_trap: { top: 20 }, forge_px_trap: { top: 22 }, forge_px_trap_broken: { top: 22 } } as Record<string, { top: number }>,
  },
  /** 能打碎的物件：会沉的工段里不摆（沉下去会悬在坑上），只摆在中厅，所以数量乘 propsMul（不然挤满中厅） */
  propsMul: 0.35,
  /**
   * 第二关自己的四件物件（2026-11-29 Jacky：「油桶啊、箱子……换个样子，就是像一模一样特效」，美术会话出的图）：
   * 小推车替木箱、小坩埚替油桶（带一盏小灯）、砂箱替齿轮箱、压力罐替小锅炉罐；效果照替的那件（manifest 的 replaces）
   */
  props: ['forge_prop_px_cart', 'forge_prop_px_crucible', 'forge_prop_px_flask', 'forge_prop_px_tank'] as readonly string[],
  /** 怪绕路的流场：格子边长、格子中心离墙至少多远算能走、多久按骑士位置重算一次（秒） */
  // poolPad：流场里圆池往外多少也算走不通（格子中心离池心 < 铁水面半径 + poolPad；怪绕开圆池走）
  flow: { cell: 64, clearance: 24, updateSec: 0.25, poolPad: 24 },
};

/** 三个布局里离中心最远的那条边（世界像素）：WORLD 要装得下（src/data/balance.ts） */
export const FORGE_HALF_EXTENT = Math.max(
  ...Object.values(FORGE_LAYOUTS).flatMap((l) => l.rects.flatMap((r) => [Math.abs(r.x0), Math.abs(r.x1), Math.abs(r.y0), Math.abs(r.y1)])),
);

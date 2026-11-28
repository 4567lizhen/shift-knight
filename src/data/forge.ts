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
    hammers: [{ x: 250, y: -2005 }, { x: 2695, y: 760 }, { x: -250, y: 2005 }, { x: -2695, y: -760 }, { x: 900, y: -500 }, { x: -900, y: 500 }],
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
    hammers: [
      // 东「冲压工段」：三台错开排
      { x: 1900, y: -350 }, { x: 2550, y: 350 }, { x: 3150, y: -350 },
      // 南「流水线」：传送带尽头一台、旁边一台
      { x: 0, y: 1580 }, { x: -650, y: 2550 },
    ],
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
    hammers: [{ x: -1550, y: -1150 }, { x: 1550, y: -1150 }, { x: -1550, y: 1150 }, { x: 1550, y: 1150 }],
    steam: [{ x: -2500, y: -1700 }, { x: 2500, y: -1700 }, { x: -2500, y: 1700 }, { x: 2500, y: 1700 }, { x: -600, y: -1500 }, { x: 600, y: 1500 }],
  },
};

export const FORGE = {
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
  /**
   * 六种机械敌人的动法参数（生命、速度、出场时间在 src/data/balance.ts 的 ENEMIES；规则 src/rules/forgeEnemies.ts；数全是假设）：
   * roller：accel 每秒追上目标速度的比例（越小越像惯性大、转得慢）。
   * welder：range 内停下、aimSec 焊枪变亮、fireSec 喷火（火长 len、半宽角 halfDeg，伤 damage）、recoverSec 缓一下。
   * drone：pickR 飞过零件多近能抓、maxCarry 最多抓几颗、dropMul 打下来掉多少倍。
   * ram：撞墙愣 wallStunSec 秒。
   * bomb：range 内开始升压、fuseSec 后炸（半径 radius、伤骑士 damage、伤怪 enemyDamage）；先被打死就原地泄压爆一下（只伤怪 popDamage、半径 popRadius）。
   * slag：炉渣弹落地留一摊铁水（puddleR、puddleSec 秒、每秒 puddleDps）
   */
  enemies: {
    roller: { accel: 2.2 },
    welder: { range: 80, aimSec: 0.5, fireSec: 0.25, recoverSec: 0.6, len: 78, halfDeg: 22, damage: 12 },
    drone: { pickR: 34, maxCarry: 5, dropMul: 1.5 },
    ram: { wallStunSec: 1.0 },
    bomb: { range: 120, fuseSec: 1.0, radius: 110, damage: 25, enemyDamage: 60, popRadius: 90, popDamage: 45 },
    slag: { puddleR: 46, puddleSec: 2, puddleDps: 12 },
  },
  /** 靠近北墙时镜头往上抬多少（屏幕像素）、离墙多远开始抬：看得到墙后面露出来的机器（地牢是 120 / 650） */
  cameraLift: { max: 200, range: 700 },
  /** 地面零碎（油污、焦痕、地格栅、补丁板）撒多少张 */
  decals: { count: 90 },
  /** 能打碎的物件：会沉的工段里不摆（沉下去会悬在坑上），只摆在中厅，所以数量乘 propsMul（不然挤满中厅） */
  propsMul: 0.35,
  /** 怪绕路的流场：格子边长、格子中心离墙至少多远算能走、多久按骑士位置重算一次（秒） */
  flow: { cell: 64, clearance: 24, updateSec: 0.25 },
};

/** 三个布局里离中心最远的那条边（世界像素）：WORLD 要装得下（src/data/balance.ts） */
export const FORGE_HALF_EXTENT = Math.max(
  ...Object.values(FORGE_LAYOUTS).flatMap((l) => l.rects.flatMap((r) => [Math.abs(r.x0), Math.abs(r.x1), Math.abs(r.y0), Math.abs(r.y1)])),
);

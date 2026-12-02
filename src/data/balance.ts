// 全部数值的唯一来源。标「假设」的都还没试玩过（见 docs/规范/设计规范.md）。

import type { BreakableSpec } from '../rules/breakables';
import type { HoundRules, RushRules } from '../rules/rush';
import { FORGE_HALF_EXTENT } from './forge';

export type AttackKind = 'slash' | 'sweep' | 'combo' | 'thrust';

export interface AttackSpec {
  kind: AttackKind;
  /** 判定扇形半径 px */
  radius: number;
  /** 扇形张角（度） */
  arcDeg: number;
  damage: number;
  /** 两次出手间隔 s */
  interval: number;
  /** 一次出手打几下（连斩 = 2） */
  hits: number;
  /** 前方额外冲击波（5 档） */
  wave: boolean;
}

export interface GearSpec {
  /** 前进速度 px/s */
  speed: number;
  /** 最大转向角速度 °/s */
  turnDegPerSec: number;
  /** 每秒热量变化，负数 = 散热 */
  heatPerSec: number;
  attack: AttackSpec;
}

/**
 * 下标 0 = 1 档。第 5 档要靠升级解锁。
 * 2026-11-25 升温速度全部减半（2–5 档原来 +5 / +11 / +20 / +32）。Jacky：「这个热度条太容易被填满，然后爆炸……甚至说可能刚玩的玩家
 * 都没搞清楚游戏的机制，就直接被爆死了」，要热度条大约是原来的两倍。1 档散热、过热后的冷却没动。
 * 现在一直挂着不降档，从 0 到过热：3 档 18 秒、4 档 10 秒、5 档 6 秒多（原来一半）。
 * 2 档不升不降（2026-11-25 Jacky：「二档应该是一个维持当前热度，就是不上涨也不下降的一个档位，而不是说除了一档之外，其他所有的档位都在上涨。
 * 这样的话玩起来的话难度有点高，而且上手难度有点高」）：1 档散热、2 档保持、3 档起升温。
 */
export const GEARS: readonly GearSpec[] = [
  { speed: 150, turnDegPerSec: 330, heatPerSec: -18, attack: { kind: 'slash', radius: 95, arcDeg: 90, damage: 10, interval: 0.55, hits: 1, wave: false } },
  { speed: 210, turnDegPerSec: 280, heatPerSec: 0, attack: { kind: 'sweep', radius: 115, arcDeg: 150, damage: 12, interval: 0.5, hits: 1, wave: false } },
  { speed: 280, turnDegPerSec: 220, heatPerSec: 5.5, attack: { kind: 'combo', radius: 125, arcDeg: 120, damage: 14, interval: 0.45, hits: 2, wave: false } },
  { speed: 360, turnDegPerSec: 160, heatPerSec: 10, attack: { kind: 'thrust', radius: 220, arcDeg: 35, damage: 22, interval: 0.4, hits: 1, wave: false } },
  { speed: 440, turnDegPerSec: 120, heatPerSec: 16, attack: { kind: 'thrust', radius: 240, arcDeg: 35, damage: 28, interval: 0.35, hits: 1, wave: true } },
];

export const BASE_MAX_GEAR = 4;

/**
 * 零档（零档射击改造才有，2026-11-25 Jacky：「解锁此技能后玩家可以手动切换至一档之下的零档，在此挡位下人物会逐渐停止移动，停留在原地」）：
 * 不出刀（要出就蓄力扫射），散热比 1 档快一点。速度在 MODS.zero.slideSec 秒里滑到 0（2026-11-27 改成 1.5 秒）
 */
export const GEAR0: GearSpec = { speed: 0, turnDegPerSec: 360, heatPerSec: -22, attack: { kind: 'slash', radius: 0, arcDeg: 0, damage: 0, interval: 0.5, hits: 1, wave: false } };

/** 第几档的参数：0 档是 GEAR0，其余是 GEARS[gear − 1] */
export function gearSpec(gear: number): GearSpec {
  return gear <= 0 ? GEAR0 : GEARS[Math.min(GEARS.length, gear) - 1];
}

/**
 * 机械改造的数（规则在 src/rules/mods.ts）。Jacky 只给了玩法，数由我定，基准：每一级大致等于一张普通升级卡的强度，三级满了是一套打法的核心，
 * 不能比过热爆炸本身还强。全部是假设，要试玩。
 */
export const MODS = {
  /** 每升几级给一次改造选择（Jacky：「人物每升3级」） */
  everyLevels: 3,
  rocket: {
    /** ②磁力炸弹：导弹炸死的怪掉的零件，炸完 delaySec 秒后以 speed 飞回骑士；每 1 点能量回 healPerEnergy 血 */
    magnet: { delaySec: 0.45, speed: 1500, healPerEnergy: 0.3 },
    /**
     * ③冲击波回收：导弹引爆时多一道冲击波，先扩到爆炸半径 × expandMul，停一下，再缩回骑士身上；缩回来的路上扫到的怪吃 damageMul × 过热伤害、
     * 往骑士这边拽 pullPx。过热锁档期间停在 lockGear 档（不是 1 档）
     */
    recall: { expandMul: 1.35, expandSec: 0.16, holdSec: 0.22, returnSec: 0.3, damageMul: 0.5, pullPx: 70, lockGear: 3 },
  },
  zero: {
    /**
     * 降到 0 档后往前滑 slideSec 秒，速度从降档那一刻的速度按 (1 − t / slideSec)^slideEase 降到 0（越大越早慢下来）；速度 < stopSpeed 算停稳（换刹停姿势）。
     * 2026-11-27 Jacky：「玩家切到零档之后，有一点五秒的时间向前滑行，速度逐渐放缓」（原来每秒减速 520，1 档的 150 不到 0.3 秒就停）。slideEase 是假设
     */
    slideSec: 1.5,
    slideEase: 1.5,
    stopSpeed: 4,
    /**
     * ①一切到 0 档就开始蓄力（2026-11-27 Jacky：「只要当玩家切到零档的时候，射击倒计时就开始」，原来要等停稳），chargeSec 秒后开火（2.5 → 2）；
     * 最多扫多久；每秒几发；每发伤害按 4 档；射程；每发加多少热；每发把怪推多远
     */
    /**
     * 蓄力几秒，按等级（1 / 2 / 3 级）。2026-11-30 Jacky：「一级技能的蓄力时间缩短，从 2 秒钟改为 1.2 秒……二级和三级技能的蓄力时间改为 1.5 秒」
     */
    chargeSec: [1.2, 1.5, 1.5] as readonly number[],
    fireSec: 3,
    /**
     * 2026-11-27 Jacky：「三级射出的子弹总数分别为 40/60/100，在 3 秒钟内完成射击，射击的速度线性提升，让玩家感受到射速逐渐飙升的快感」。
     * shots：1 / 2 / 3 级这一轮一共打几发（fireSec 秒内打完）；rampMul：最后一刻的射速是开头的几倍（射速从开头线性涨到这么多，规则在 rules/mods.ts 的 zeroShotsDue）。
     * 原来是固定每秒 24 发（2026-11-25「再翻三倍」）。每发画成 4 档那种粗的突刺光；射程圈里没怪那一发不打、不加热（2026-11-28 Jacky：只打射程内的）
     */
    // 2026-11-30 Jacky：一级蓄力缩短到 1.2 秒，「但是射击出的子弹减少 25%」：40 → 30
    shots: [30, 60, 100] as readonly number[],
    rampMul: 3,
    damageGear: 4,
    /**
     * 打 BOSS（巨蛇、MK II 的部位、机械狂人）每发伤害再乘这个（2026-11-29 Jacky：「零档射击对boss的伤害减半」→ 0.5；
     * 同一天又说「零档射击对全部boss伤害降低75%」→ 0.25）
     */
    bossDamageMul: 0.25,
    range: 260,
    /**
     * 射程不超出屏幕（2026-11-30 Jacky：「射击的最大范围现在不会超过玩家的屏幕视野」）：射程（含火力倾斜撑大的）
     * 封顶到骑士离画面最近那条边的距离再减 screenMargin（世界像素），方向圈和能打到的怪都按这个。假设
     */
    screenMargin: 24,
    /** 每发加多少热：2026-11-27 Jacky「100 发子弹会增加 75% 的热力值」（HEAT.max 100）；扫射期间 0 档不散热（drivetrain.zeroFiring） */
    heatPerShot: 0.75,
    /**
     * 2026-11-27 Jacky：打完一整轮进冷却 cooldownSec 秒，期间进不了 0 档（试图降档：档位表抖一下 + 音效）；中途取消不算。
     * 「玩家在进入零档时会急速冷却并伴有冷却音效」：进 0 档那一下 quenchSec 秒内把热量降到 0，背包喷一大团蒸汽（quenchPuff 团）
     */
    // 2026-11-30 Jacky：冷却「改为 8 秒钟」（原来 6）
    cooldownSec: 8,
    /** 零档枪声两声之间至少隔几秒（射速最快每秒 50 发，每发都响会糊成一团） */
    shotSfxGap: 0.06,
    quenchSec: 0.5,
    quenchPuff: 26,
    /**
     * 冷却圈（Jacky：「在玩家脚下出现一圈虚线，中间画有换弹的表示，提醒玩家目前零档射击的冷却进度」）：画在骑士脚下往下 dy 的地上，
     * 半径 r（美术像素），dashes 段虚线、每段占一份的 fill，冷却过去多少就点亮多少段（从正上方顺时针）；中间放换弹图标 iconId（没图就只有圈）。
     * 冷却好了整圈闪 readyBlinks 下（每下 blinkSec 秒）再消失；冷却中想进 0 档：整圈变 denyColor 闪 denySec 秒。数是假设
     */
    cdRing: {
      dy: 22, r: 13, dashes: 12, fill: 0.55,
      dim: 0x6a5a48, dimAlpha: 0.55, lit: 0xffb040, litAlpha: 0.95, ready: 0xfff2c8,
      denyColor: 0xff3a2a, denySec: 0.35, readyBlinks: 3, blinkSec: 0.08,
      iconId: 'ui_zero_reload', iconAlpha: 0.85,
    },
    /** 一发光束多粗（屏幕像素） */
    beamWidth: 22,
    /** 扫完直接挂到几档冲出去（Jacky：「在射击完成之后，让人物直接加速到二档」） */
    afterGear: 2,
    knockback: 120,
    /** ②火力倾斜：射程在 fireSec 秒内涨到 × maxRangeMul */
    maxRangeMul: 2,
    /** ③子弹时间：骑士以外的东西慢到 1 / 5 */
    bulletTime: 0.2,
  },
  slash: {
    /**
     * ①旋风斩（2026-11-27 Jacky 重做；原来是「升到 4、5 档往前冲一段砍过去」）：每次升档（0→1 到 4→5 都算）在骑士身边一圈 360° 大斩，
     * 半径 spinR + spinRPerGear × 新档位（再乘攻击范围加成；普通攻击挥砍 95–125、突刺 220–240 但很窄），
     * 伤害 spinDamage + spinDamagePerGear × 新档位（再乘伤害加成；普通攻击 10–28），砍不死的推开。
     * 导弹冲刺优先；连锁斩击（③）触发时不放（它收尾自己有一圈大斩）。数是假设
     */
    // 2026-11-27 Jacky：「有点太强了……把每个档位的这个范围再往下削一下」（低档削得多）：170 + 15 × 档（185–245）→ 95 + 22 × 档（117–205）
    spinR: 95,
    spinRPerGear: 22,
    spinDamage: 24,
    spinDamagePerGear: 6,
    /** ②过热斩击：出刀间隔 × (1 − (1 − hotMul) × 热量比例)，锁档时 × lockedMul */
    hotMul: 0.65,
    lockedMul: 0.55,
    /**
     * ③连锁斩击：身前的指示区（半径 zoneRange、左右各 zoneHalfDeg）里有怪、自己不在无敌帧里时按住 Shift 到 chainHoldSec → 冲到最近那只砍一刀，
     * 再找它身后 hopRange 以内（顺着冲的方向左右 hopConeDeg 以内）最近的一只，一跳 hopSec 秒，最多 maxHops 跳；
     * 每刀 hopDamage；砍完停 pauseSec，然后 360° 一圈大斩（半径 finisherR、伤害 finisherDamage）并把圈里的怪推开。全程无敌
     */
    /** 2026-11-25 Jacky：「过热斩击的判定距离给的太远了，应该再缩近一点儿，不然玩家可以无限使用」：210 → 140、跳的距离 170 → 125、最多 14 → 8 跳 */
    zoneRange: 140,
    zoneHalfDeg: 32,
    /**
     * 按住 Shift 多久放连锁斩击（2026-11-30 Jacky：原来是指示区里有怪时升档才放，可升档会先放旋风斩、把指示区里的怪砍死了，
     * 连斩用不出来 →「只要有敌人在识别的区域里面，玩家按住 Shift 0.2 秒就可以释放斩击，永远比升档快一下」）。
     * 升档要按 SHIFT.holdThresholdSec（0.35）；快速离合升级把升档时长 × 0.6 时这个也一起 × 0.6，永远比升档早。
     * 放了以后这次按住算用掉：松手不降档；手不松、按到升档时长照样升档（等连斩砍完再升，不放旋风斩——连斩收尾自己有一圈大斩）。假设
     */
    chainHoldSec: 0.2,
    hopRange: 125,
    hopConeDeg: 70,
    hopSec: 0.1,
    maxHops: 8,
    /**
     * 冷却（Jacky：「每三秒只能使用一次。这个冷却的表现方式就体现在玩家面前的虚线上，虚线当做一个这个冷却 CD 的充能条，虚线充能满的时候会闪几下」）：
     * 指示区那圈点线按冷却进度一格格亮起来，满了闪 readyBlinks 下（每下 blinkSec 秒）
     */
    cooldownSec: 3,
    readyBlinks: 3,
    blinkSec: 0.12,
    /**
     * 连锁过程里时停（Jacky：「在触发这个连斩的过程中，应该添加一些时停。并且让玩家在怪物的群中显得更加可见」）：
     * 骑士以外的世界慢到 worldScale（几乎停住，被砍飞的也停在半空），画面压暗 dim，骑士画到最上层、不受光照压暗
     */
    worldScale: 0.04,
    dim: 0.45,
    hopDamage: 60,
    pauseSec: 0.16,
    finisherR: 180,
    finisherDamage: 55,
  },
};

export const SHIFT = {
  /**
   * 长按多久算升档 s（假设）。2026-11-30 Jacky：「升档按住 Shift 的时间要增长一点」→ 0.25 改 0.35，
   * 按住这段时间方向圈在蓄力抖动（UI.steerRing.shift.charge）。菜单里的长按确认也用这个数
   */
  holdThresholdSec: 0.35,
  /** 升档瞬间速度加成 */
  upshiftBoost: 0.3,
  upshiftBoostSec: 0.2,
  dashRadius: 40,
};

export const HEAT = {
  max: 100,
  warnAt: 85,
  /**
   * 降档保护：手动降档后这么多秒内不会过热（热量顶到快满就停住，不爆）；每降一档重新算，升档立刻取消。
   * 2026-11-25 Jacky：「只要玩家手动降档的一秒钟之内不会爆缸，不然的话，现在如果开到最高档，玩家根本没有时间手动降到一档去散热」。
   * 1 秒是他给的数
   */
  downshiftGraceSec: 1,
  /** 过热锁档时每秒降温 */
  lockedCoolPerSec: 25,
};

/**
 * 导弹冲刺（2026-11-25 Jacky：「在玩家马上要过热，就比如说过热提醒的时候，玩家升档的话，玩家不是直接原地爆炸，而是先冲出去，
 * 然后再原地爆炸。也就是说，玩家像一个导弹一样飞出去，然后在原地爆炸，然后这样的爆炸范围会更大一点，伤害也会更高」）。
 * 热量到了过热提醒（HEAT.warnAt）时按住 Shift 升档（最高档也算）：骑士以 speed 冲 sec 秒，只能稍微拐一点（turnDegPerSec），
 * 路上不挨打、不出刀；冲完（或撞墙）就地引爆：爆炸半径 × radiusMul、伤害 × damageMul，之后照常过热锁档。数都是假设
 */
export const MISSILE = {
  speed: 980,
  sec: 0.42,
  turnDegPerSec: 70,
  radiusMul: 1.45,
  damageMul: 1.6,
};

/**
 * 爆炸冲击波把没炸死的怪推开（过热、导弹冲刺、油桶；2026-11-25 Jacky：「未被爆炸击杀的敌人也应该会被击退」）。
 * 原来是给一个 420 / 380 的击退速度，按指数衰减，总共推 50 像素左右，还被怪自己往回走抵掉大半，精英只有三成，几乎看不出来。
 * 现在背离爆心贴地滑一段（离爆心最近 / 在爆炸半径边上，屏幕像素）、小跳一下，滑停后愣 stunSec 秒不走不打；
 * 跟死了的一样等冲击波推到才动（ENEMY_DEATH.timing）。力度倍数和掀飞共用（导弹冲刺 ENEMY_DEATH.missilePower、油桶 barrelPower）。BOSS 不推。数都是假设
 */
export const SHOVE = {
  dist: [190, 70] as [number, number],
  hop: [22, 8] as [number, number],
  sec: [0.38, 0.26] as [number, number],
  stunSec: 0.35,
  eliteMul: 0.45,
};

export const OVERHEAT = {
  radius: 230,
  damagePerGear: 30,
  /** 自伤 = 最大生命 × 这个比例 */
  selfDamageFrac: 0.2,
  burnSec: 3,
  burnDps: 20,
  burnRadiusFrac: 0.6,
};

/**
 * 能打碎的场景物件（规则在 src/rules/breakables.ts）。2026-11-25 Jacky：「场景中的这些物品，比如说这些油罐和箱子，没有任何意义……
 * 角色靠近的时候会攻击这些箱子，这些箱子有他们自己的被击碎的动画……会掉一些机械齿轮这些的」。
 * 编号 = 场景物件的美术编号；这里没有的（水管）只是摆设。hits 挨几下碎，radius 判定半径（屏幕像素），parts 掉几颗零件，
 * bigChance 出一颗大零件的概率，explodes 会不会炸。数都是假设，Jacky 试玩定。
 */
export const BREAKABLES: Record<string, BreakableSpec> = {
  prop_px_crate: { hits: 1, radius: 22, parts: [3, 5], bigChance: 0, explodes: false },
  prop_px_gearbox: { hits: 2, radius: 18, parts: [6, 9], bigChance: 0.3, explodes: false },
  prop_px_barrel: { hits: 1, radius: 16, parts: [1, 2], bigChance: 0, explodes: true },
  prop_px_boiler: { hits: 2, radius: 18, parts: [2, 3], bigChance: 0, explodes: true },
};

export const BREAK = {
  /** 碎了以后多久在原地刷新回来；骑士离它至少这么远才刷（不在眼前冒出来）。「固定刷新」是 Jacky 的要求，时间是假设 */
  respawnSec: 45,
  respawnAwayPx: 900,
  /** 没碎的那一下闪白多久（秒） */
  flashSec: 0.07,
  /** 零件洒在物件周围多远以内（屏幕像素） */
  scatterPx: 34,
  /**
   * 油桶、铁罐爆炸：只伤怪、不伤骑士（骑士靠近会自动砍它，伤到自己就成了陷阱；假设）。
   * 会把范围内别的物件也炸一下（油桶连着炸）。烧一小片地，烧怪不烧骑士。
   */
  explosion: { radius: 130, damage: 45, ringDelay: 1, burnSec: 2.5, burnDps: 12, burnRadiusFrac: 0.55, chainDelaySec: 0.12, lightSec: 0.35 },
};

export const PLAYER = {
  maxHp: 100,
  iframesSec: 0.6,
  radius: 22,
  // 拾取范围（原来固定 70）：2026-11-27 Jacky「人物的基础拾取范围应该和这个鼠标的那个光圈一样大」→ 等于方向圈的半径（这一档的普攻距离，
  // 零档开火时是射程），见 GameScene.ringTarget；拾取升级是在这上面再乘（PlayerStats.pickupMul）
  orbMagnetSpeed: 560,
  /**
   * 零件进了拾取范围先「蹦起来顿一下」再被吸走（2026-11-27 Jacky：直接吸太快，「玩家还没来得及反应，这个东西就已经飞到玩家身上了」）：
   * 进圈那一下整颗闪白 flashSec 秒，同时往上飘 lift（世界像素，2 = 1 美术像素），riseSec 秒飘到顶（先快后慢），在空中停 hangSec 秒，然后才开始飞向骑士。
   * 飘着的时候骑士碰到也不收，等它飞过来。数是假设
   */
  orbPop: { lift: 18, riseSec: 0.12, hangSec: 0.16, flashSec: 0.05 },
  /** 连击断开时间 s */
  /** 连击多久没杀到就断；null = 不会自己断，只有挨打才清零（2026-11-25 Jacky：「玩家受到伤害之后连击数清零」） */
  comboWindowSec: null as number | null,
};

/**
 * 圆形竞技场。2026-11-27 去掉了所有出入口（下水道），怪从场地边缘冒出来（rules/arena.ts edgeSpawnPoint、SPAWN.appear）；
 * gates / gateWidth / spawnOutside / gateReleaseSec / gateWarnSec 只剩规则层的老函数和测试在用
 */
export const ARENA = {
  /** 场地内圈半径 px（墙的内侧）。2026-11-24 Jacky：「场地要增大一些，现在场地完全不够」，选了 2 倍：1400 → 2800 */
  radius: 2800,
  /** 墙厚 */
  wallThickness: 70,
  /** 出入口数量，均匀分布，第 0 个在正上方（BOSS 从这里进） */
  gates: 6,
  /** 出入口宽度 px */
  gateWidth: 150,
  /** 怪在墙外多远的地方生成，再走进来 */
  spawnOutside: 160,
  /** 同一个出入口连续放怪的间隔 s */
  gateReleaseSec: 0.12,
  /** 出入口亮起预警多久后开始放怪 s */
  gateWarnSec: 0.6,
  /** 离玩家这么近的地方不刷怪 */
  avoidNearPlayer: 380,
  /** 怪在墙内侧往里多远的那一圈冒出来（px） */
  edgeInset: 60,
};

// 2026-11-28 第二关锻造室的长方形场地比第一关的圆宽（src/data/forge.ts），世界取两者里大的（所有东西都按 WORLD.cx / cy 相对摆，第一关只是整体平移）
const WORLD_SIZE = Math.max((ARENA.radius + ARENA.wallThickness + ARENA.spawnOutside + 200) * 2, (FORGE_HALF_EXTENT + 600) * 2);

export const WORLD = {
  width: WORLD_SIZE,
  height: WORLD_SIZE,
  cx: WORLD_SIZE / 2,
  cy: WORLD_SIZE / 2,
  /** 网格分区格子边长 px */
  gridCell: 128,
};

export type EnemyId = 'cog_rat' | 'goblin_wild' | 'rivet_goblin' | 'steel_bat' | 'iron_boar' | 'mortar_beetle' | 'hound' | 'dummy';
/** level：这一关的模块自己管怎么走（Level.moveEnemy；锻造室的滚轮、焊工、无人机、锅炉，2026-11-28）；hound：成群冲刺、跑累了变慢（HOUND） */
export type EnemyMove = 'chase' | 'wobble' | 'orbit' | 'charger' | 'ranged' | 'still' | 'level' | 'hound';

export interface EnemySpec {
  hp: number;
  speed: number;
  radius: number;
  contactDamage: number;
  move: EnemyMove;
  /** 掉落能量 */
  energy: number;
  /** 第几秒开始出现 */
  appearAt: number;
  /** 刷怪权重 */
  weight: number;
  /** 逐渐退场：从 fadeFrom 秒起权重线性降到 fadeTo 秒时为 0（不写就一直刷） */
  fadeFrom?: number;
  fadeTo?: number;
  /** 普通模式场上同时最多几只（大怪用，2026-11-28 Jacky：「野猪、甲虫这种高级的怪刷的数量一定要少」）；不写不限 */
  maxAlive?: number;
  /** 体重系数：挨刀推多远、踉跄多久（1 = 最轻；不写按 FEEL.target.knockDefault）。2026-11-29 打击感第三轮，假设 */
  knockMul?: number;
  /** 命中音是肉还是铁（FEEL.target.hitSfx）；不写看血：黑油 = 铁，其余 = 肉 */
  hitSound?: 'flesh' | 'metal';
  /** 只成群来（群袭，Level.rush）：平时的刷怪不刷它（weight 0），关卡选择照样列出来；appearAt 是第一群在 10 分钟时间线上的位置（排序用） */
  rushOnly?: boolean;
}

export const ENEMIES: Record<EnemyId, EnemySpec> = {
  /** 教学关的木头人（src/data/tutorial.ts）：不动、不伤人，刷怪表里永远不出（appearAt 很大、权重 0） */
  dummy: { hp: 20, speed: 0, radius: 18, contactDamage: 0, move: 'still', energy: 2, appearAt: 1e9, weight: 0 },
  cog_rat: { hp: 8, speed: 105, radius: 14, contactDamage: 5, move: 'chase', energy: 1, appearAt: 0, weight: 10, knockMul: 1, hitSound: 'flesh' },
  // 自然哥布林（Jacky 2026-11-23 加的：没改造过的普通哥布林）。定位 Jacky 2026-11-23 定了：
  // 开局的弱哥布林，0:30 起；4:00 起逐渐被改造哥布林取代，6:00 后不再出现。具体数值和权重是假设，没试玩过。
  // 2026-11-28 Jacky 试玩打不过第一关：「一开始多刷点小蝙蝠、小老鼠啥的，这种一刀能砍死的小怪」「野猪、甲虫这种高级的怪刷的数量一定要少」→
  // 蝙蝠开局就出、血 12 → 10（1 档一刀）；哥布林往后推（野哥布林 30 → 60、铆钉 60 → 120）；野猪 240 → 300、权重 2 → 1、同时最多 4 只；
  // 甲虫 360 → 420、权重 1.5 → 0.8、同时最多 3 只。出场时间是 10 分钟时间线上的秒数，普通模式 × 1/2。数是假设
  goblin_wild: { hp: 16, speed: 72, radius: 20, contactDamage: 6, move: 'wobble', energy: 1, appearAt: 60, weight: 6, fadeFrom: 240, fadeTo: 360, knockMul: 0.8, hitSound: 'flesh' },
  rivet_goblin: { hp: 25, speed: 76, radius: 22, contactDamage: 8, move: 'wobble', energy: 2, appearAt: 120, weight: 6, knockMul: 0.6, hitSound: 'metal' },
  steel_bat: { hp: 10, speed: 150, radius: 14, contactDamage: 6, move: 'orbit', energy: 1, appearAt: 0, weight: 5, knockMul: 1, hitSound: 'metal' },
  iron_boar: { hp: 70, speed: 80, radius: 32, contactDamage: 15, move: 'charger', energy: 5, appearAt: 300, weight: 1, maxAlive: 4, knockMul: 0.35, hitSound: 'metal' },
  mortar_beetle: { hp: 90, speed: 50, radius: 32, contactDamage: 6, move: 'ranged', energy: 6, appearAt: 420, weight: 0.8, maxAlive: 3, knockMul: 0.35, hitSound: 'metal' },
  // 猛犬（2026-12-02 Jacky 定：第一关加一只逼玩家升档的快怪，做成「一群猛犬」）：只成群来（HOUND_RUSH），平时不刷。
  // 14 血：2 档两刀、3 档一轮连斩、4 档一下突刺；咬一口 8（第一关 × 1.4 ≈ 11）；每只 1 点能量。速度在 HOUND 里（speed 只是冲刺的标称值）。造型没定，先画占位。数是假设
  hound: { hp: 14, speed: 270, radius: 14, contactDamage: 8, move: 'hound', energy: 1, appearAt: 90, weight: 0, rushOnly: true, knockMul: 0.9, hitSound: 'flesh' },
};

/**
 * 猛犬怎么跑（src/rules/rush.ts houndStep）：冲刺 sprintSec 秒、每秒 sprintSpeed px（2 档 210 和 3 档 280 之间：挂 2 档甩不掉，3 档慢慢拉开，4 档很快甩掉），
 * 冲刺时每秒最多转 sprintTurn 弧度（比骑士 2 档的 280°/s 慢：骑士急拐弯会有几只冲过头）；跑累了每秒 tiredSpeed、转弯不受限，变成普通追兵。
 * 每只速度上下浮动 speedJitter（拉成一串）。数是假设，没试玩
 */
export const HOUND: HoundRules = { sprintSec: 7, sprintSpeed: 270, sprintTurn: (150 * Math.PI) / 180, tiredSpeed: 120, tiredTurn: Math.PI * 4, speedJitter: 0.06 };

/**
 * 第一关的群袭（src/rules/rush.ts、src/game/rush.ts；2026-12-02 Jacky 点头「照这个做」）：
 * 普通模式 0:45、1:45、2:45、3:45 各一群（错开整点的精英和新怪登场），无尽模式之后每 60 秒一群、每群多 2 只、最多 16 只。
 * 先在骑士身后那一边嚎一声（左右声道偏过去），warnSec 秒后从骑士身后 dist px 的地方一只接一只窜出来。不加文字、不加箭头。数是假设，没试玩
 */
export const HOUND_RUSH: RushRules = {
  enemy: 'hound',
  at: [45, 105, 165, 225],
  endlessEvery: 60,
  size: 8,
  endlessGrow: 2,
  endlessMax: 16,
  warnSec: 1.5,
  dist: 380,
  behindSpread: (50 * Math.PI) / 180,
  wallMargin: 120,
  gapSec: 0.06,
  scatter: 26,
  appearSec: 0.3,
};

/**
 * 第一关 BOSS「污泥巨蛇」SLUDGE SERPENT（2026-11-27 Jacky：「一直盘踞在这个山洞中的蛇，它通过下水道中的这个辐射变异了之后，成为了第一关的 BOSS」，
 * 机制、数值、美术让主线定）。规则在 src/rules/serpent.ts，接进游戏在 GameScene「巨蛇」那一节。都是世界像素 / 秒；数都是假设，没试玩。
 * segs 节身体，每节 segHp 血（× 这一层的 hpMul），蛇头 headHp（节全打爆前刀枪不入）；加起来约等于原来第一关 BOSS（3000 × 0.5）。
 * spacing 相邻两节距离、headGap 蛇头到第一节；closeRate 打爆一节后后面的每秒往前补多少（比例）。
 * speed / phase2Speed / finalSpeed：平时 / 剩一半以后 / 只剩蛇头；lostSpeedMul 每少一节快多少。turnDeg 每秒最多转几度；wiggle 左右扭。
 * orbitNear 以内偏 orbitBias 弧度绕着走（biasFlipSec 秒换一边）；edgeMargin 离场地边多近往回拐；emergeSpeed 钻出来时的速度。
 * contactHead / contactSeg 撞到蛇头 / 身体掉多少血；rumbleSec 钻出来前地面震多久；holeDy 从骑士往前多远钻出来（不在骑士脚下，免得一出来就撞）。
 * 招式：lunge 扑咬（aimSec 往后缩预警，dashSpeed × dashSec 冲出去，伤害 damage）；spit 吐酸（落点预警 flightSec 秒，炸开 radius / damage，留一滩 puddleR 的酸 puddleSec 秒、每秒 puddleDps）；
 * coil 盘绕（狂暴后，sec 秒内绕着骑士半径 r0 → r1）；pustule 鼓包（狂暴后，warnSec 秒预警，炸开 radius / damage）
 */
/**
 * 2026-11-28 Jacky 看了放大预览定「三倍」：「放大之后，它的体节都合在一块儿嘛……记得都到时候把那个身体的这个各个部分分开点儿」。
 * 判定圈、节距、出洞、绕圈、扑咬这些距离跟着放大；体型大了转弯半径也要大，turnDeg 调小；整条蛇三千多像素长，出洞要快。
 * 放大后的数都是假设，等 Jacky 试玩
 */
export const SERPENT = {
  segs: 14,
  segHp: 90,
  headHp: 300,
  headR: 108,
  segR: 78,
  /**
   * 节距：一节身体画出来约 166 屏幕像素宽（图里 83 美术像素 × 2）。2026-11-28 先拉到 215 留缝，Jacky 试玩：「离得太远了……像是一个一个手串……
   * 按理说它们应该是连在一块儿的」→ 150，相邻两节叠上一小条（约 16 像素），转弯时外侧也不露缝。原来 50 是叠成一团
   */
  spacing: 150,
  /** 蛇头（约 250 宽）中心到第一节中心：贴上、略叠（原来 270） */
  headGap: 195,
  /** 尾巴尖（只做样子，打不到）跟在最后一节后面多远（尾巴约 120 宽，贴上，原来 170）；张嘴吐完酸后嘴再张多久 */
  tailGap: 130,
  /**
   * 画多大（美术像素，正式图按这个尺寸画）：蛇头一帧、身体一节、尾巴一帧。图比这个小（3 倍重画的图没到之前的旧图）就按比例放大显示，
   * 到了就按原尺寸显示
   */
  drawPx: { head: 192, seg: 108, tail: 96 },
  mouthHoldSec: 0.35,
  closeRate: 4,
  speed: 210,
  phase2Speed: 265,
  finalSpeed: 350,
  lostSpeedMul: 0.02,
  turnDeg: 75,
  wiggleDeg: 26,
  wiggleHz: 1.3,
  orbitNear: 520,
  orbitBias: 0.7,
  biasFlipSec: 4,
  edgeMargin: 600,
  emergeSpeed: 420,
  /**
   * 出场先绕整个场地一圈（2026-11-29 Jacky：「出场的时候不要直接冲向玩家，而是围绕着场地先转一圈」）。
   * 第一版我嫌整个场地太大，做成绕骑士出场位置一屏大小的一圈，蛇身正好把他围死。他：「是在整个场地上绕一圈，不是绕骑士一圈。
   * 永远不要绕骑士一圈，你绕骑士一圈，他根本就出不去，他不死了吗？」
   * 现在：出洞后往外斜着游（两个斜向里挑离骑士远的那个），贴到离场地边 margin 的圈上绕一整圈（从出洞那一刻的方位绕回同一个方位），
   * 再朝骑士回来，离他 backDist 时开打。整条出洞以前照 emergeSpeed 游（破土那几秒的样子不变），出完加速到 speed：
   * 圈长约 14000 像素，照出洞的速度要 33 秒，所以绕圈时快。出场全程照旧无敌。数是假设，等 Jacky 试玩
   */
  /**
   * 整条蛇脚下的影子（2026-11-29 Jacky：「巨蛇的阴影有很大的问题」）。原来每个部件用小怪那一套：宽 = 判定半径 × 1.6 × 2，
   * 体节 250 × 85（球只有 168 宽）、有一半露在球前面；一节一个、互相叠着越叠越黑；打废的空壳和尾巴没有影子；
   * 每节还各挑各的灯投一块实时剪影，同一条蛇上朝向不一样。
   * 现在整条蛇合成一片：每个部件一个扁圆，宽 = 判定半径 × 2 × widthMul、高 = 宽 × hMul，压在球底下、只往球前面露 peek 像素，
   * 全部画进一层再整层按 alpha 压暗一次（叠的地方不再变黑）；空壳、尾巴（半径 tailR）也算；巨蛇不再投实时剪影。数是假设
   */
  bodyShadow: { widthMul: 0.95, hMul: 0.36, peek: 8, alpha: 0.4, tailR: 52, depth: -4.96 },
  lap: { margin: 500, spiralDeg: 45, blend: 400, speed: 1500, accel: 900, laps: 1, backDist: 700, brakeDist: 700, turnMul: 2, maxSec: 40 },
  contactHead: 20,
  contactSeg: 8,
  rumbleSec: 2,
  /** 洞口在骑士前方多远（屏幕像素）。地面震的那两秒洞口跟着骑士走，钻出来时一定在画面里（700 时实测破土在画面外，只看到一个角尖） */
  holeDy: 380,
  lunge: { everySec: 6, finalEverySec: 3, aimSec: 0.8, aimSpeedMul: 0.25, dashSpeed: 760, dashSec: 0.8, damage: 22 },
  /** arc：酸团飞的弧顶比直线高多少（屏幕像素） */
  spit: { everySec: 7, aimSec: 0.5, count: 3, countP2: 5, spread: 140, flightSec: 1.0, radius: 60, damage: 12, puddleR: 52, puddleSec: 4, puddleDps: 10, arc: 160 },
  /**
   * 盘绕转完要松开（release）：蛇头背着骑士往外游到离他 dist（最多 maxSec 秒），回头以后至少 attackDelaySec 秒不扑咬、不吐酸。
   * 2026-11-29 Jacky：「巨蛇缠绕的问题就是在结束之后巨蛇没有给玩家让出一条冲出的道路」。数是假设
   */
  coil: { everySec: 12, sec: 4.5, r0: 760, r1: 400, angSpeed: 0.9, turnMul: 2.5, release: { dist: 900, maxSec: 3, turnMul: 2.5, attackDelaySec: 1 } },
  /** 鼓包预警 0.88 秒：鼓包音效 sfx_serpent_pustule 正好在第 0.88 秒爆开，预警一开始就放，声音和画面一起炸 */
  pustule: { everySec: 3, warnSec: 0.88, radius: 160, damage: 10 },
  /**
   * 身体每节三种样子（Jacky：「身体的每个体节最好有三个状态，就是满血、百分之五十血和被打废之后的零血」）：
   * 血量 ≤ half 换半血图；打爆了换打废的空壳留在身上（不补位、打不到、不伤人）。图没到之前半血压暗一点、空壳压暗变半透明
   */
  segStates: { half: 0.5, halfTint: 0xb8b0a8, deadTint: 0x4a4440, deadAlpha: 0.85 },
};

export const CHARGER = { triggerRange: 380, aimSec: 0.6, chargeSpeed: 420, chargeSec: 0.9, recoverSec: 0.6 };

/**
 * 绕着飞的怪（蝙蝠）离墙保持距离（2026-11-29 Jacky：「让蝙蝠就是永远不会靠在墙上，就会它会隔着墙一段距离飞行。
 * 当然，如果主角在墙的话，它还是会往墙上飞的」）。规则见 src/rules/wallKeep.ts：
 * 离骑士 near + fade 以外离墙至少 keep；离骑士 near 以内不管墙（他贴墙时照样扑过去），中间慢慢放开；push = 往里推的速度倍数。数是假设
 */
export const ORBIT_WALL = { keep: 160, near: 160, fade: 240, push: 1.5 };
export const RANGED = { keepDistance: 320, fireEverySec: 3, telegraphSec: 1.0, blastRadius: 60, blastDamage: 12 };

/**
 * 一种怪的炮弹长什么样：飞行图、它的发光层、落地爆炸图；muzzle = 炮口离怪锚点多远（屏幕像素，朝右为 +）；
 * eliteMuzzle = 精英的（精英是另画的大图，炮管位置不是普通的等比放大；不写就用 muzzle × ELITE.scale）
 */
export interface ShellLook {
  shellId: string;
  glowId: string;
  blastId: string;
  muzzle: readonly [number, number];
  eliteMuzzle?: readonly [number, number];
}

/**
 * 看得见的迫击炮弹（2026-11-29 Jacky：甲虫「没有发射的炮弹……让玩家能看到这个炮弹，然后以及这个炮弹落在地上爆炸的这么一个动画」）。
 * 表里有的怪打出的炮弹，从炮口沿抛物线飞到预警圈中心（飞 RANGED.telegraphSec 秒），落地播爆炸图；表里没有的（炉渣炮）照旧只有预警圈。
 * 甲虫的 muzzle 是在游戏里从开炮图第 7 帧（炮口冒绿光那一帧，正是出膛的时刻）量的，放在炮口外一点、火光正中；精英的同样从它开炮图第 7 帧量。
 * arc：弧顶比直线高多少；shadow：地上一块影子（w、h 是贴地时的宽高，越高越小，离地 fadeH 时小到 minMul）；
 * light：飞着的炮弹往正下方的地上打一点绿光（越高越暗，离地 fadeH 时只剩 highMul）；blastLight：落地那一下的绿光（sec 秒内衰减）。数是假设
 */
export const MORTAR_SHELL: Partial<Record<string, ShellLook>> = {
  mortar_beetle: { shellId: 'fx_px_mortar_shell', glowId: 'fx_px_mortar_shell_glow', blastId: 'fx_px_mortar_blast', muzzle: [20, -86], eliteMuzzle: [22, -132] },
  /**
   * 巨蛇吐的酸团（2026-11-30 Jacky：攻击特效「就是最普通、最简陋的那种圆形」，要用 PixelLab 重出）：飞的时候一团会晃、往下滴的酸，落地播溅开。
   * 从蛇头位置（GameScene 的 spit 事件 from）出，不用 muzzle；图没到之前照旧画三个叠的绿圆
   */
  serpent: { shellId: 'fx_px_acid_glob', glowId: 'fx_px_acid_glob_glow', blastId: 'fx_px_acid_splash', muzzle: [0, 0] },
};
export const SHELL_FLIGHT = {
  arc: 200,
  shadow: { w: 34, h: 12, alpha: 0.55, minMul: 0.6, fadeH: 300 },
  light: { radius: 60, intensity: 0.45, highMul: 0.3 },
  blastLight: { radius: 110, intensity: 0.9, sec: 0.35 },
};

/**
 * scale：判定半径的倍数；没有原生大图时也是把普通图放大的倍数（2 × 1.5 = 3，2026-11-23 从 1.6 改成 1.5，否则像素忽大忽小，但和别的怪像素不一样大）。
 * texSuffix：精英怪原生大图 = 普通图编号 + 这个后缀（动作、发光照旧接在后面，如 enemy_iron_boar_elite_charge_glow），
 * 有就按普通倍率原样显示（完美像素），判定半径照旧 × scale。2026-11-24 Jacky：「精英怪的大图可以开始做了」「精英怪不放特殊提示」（脚下黄圈已删）。
 */
export const ELITE = { scale: 1.5, hpMul: 5, energyMul: 8, everySec: 60, texSuffix: '_elite' };

/**
 * 2026-11-24 Jacky：「怪物密度要更大」。刷怪速度和同屏上限都提到 1.5 倍左右（原值：maxAlive 400，baseRate 1.4，perMinute 1.8，maxRate 18）。
 * 同一天场地放大 2 倍（半径 1400 → 2800）：怪从更远的出入口走过来，路上的多、屏幕上的少。实测（?god&seed=1，骑士绕圈，看屏幕里有几只）：
 *   场地 1400、600/2.1/2.7/27：每段平均 29 / 98 / 197 / 279 / 267（0–1 / 1–2 / 2–4 / 4–6 / 6–8 分钟）
 *   场地 2800、同样的数：        18 / 73 / 173 / 223 / 225
 * 所以把刷怪速度和上限再往上提，让屏幕里的怪和场地放大前差不多（下面的数是按这个实测调的，手感没试玩过）。
 */
export const SPAWN = {
  maxAlive: 760,
  /** 每秒刷怪数 = base + perMinute × 分钟数，封顶 max */
  baseRate: 3.4,
  perMinute: 3.2,
  maxRate: 32,
  /**
   * 普通模式的刷怪（2026-11-28 Jacky 试玩：「我自己都打不过第一关」「把刷怪的速度降下来，尤其是一开始刷怪的速度」，同屏上限「降低到四百个」）：
   * 每秒 = (base + perMinute × 这一关开打后的分钟数) × 这一层的 rateMul（MAP.difficulty），封顶 max；同屏最多 maxAlive。
   * 每关都从 base 起刷（原来第二关开局就按第 3 分钟的密度、每秒 13 只）。上面的 baseRate / perMinute / maxRate / maxAlive 只给无尽模式用，节奏不动。数是假设
   */
  normal: { base: 1.5, perMinute: 1.6, max: 20, maxAlive: 400 },
  /** 刷在镜头外这么远的一圈 */
  ringPadding: 80,
  /**
   * 怪在场地边缘「慢慢出现」（2026-11-27 Jacky）：sec 秒内一格格显形（steps 档不透明度，像素画不做平滑淡入），
   * 同时以自己速度的 speedMul 倍往场内走；显形完之前碰不到骑士、也打不到它。BOSS 用 bossSec。数是假设，没试玩
   */
  appear: { sec: 0.9, bossSec: 1.6, steps: 4, speedMul: 0.5 },
};

/**
 * 地上的绿色腐蚀液（Jacky 2026-11-24：地牢地板上有绿色腐蚀液、散发幽光；问他会不会伤人，答「会」）。
 * 只伤骑士，怪不受影响（提议：怪身上的改造件也是这种毒绿，是同一种东西，待 Jacky 确认）。
 * 用固定种子，每局同一个布局，像关卡地形。下面的数全是假设，没试玩过。
 */
export const ACID = {
  seed: 21,
  /** 场地面积变 4 倍（2026-11-24）：10 → 36（×4 是 40，但留空规则下随机摆只放得下三十多摊，取 36、间距 260 → 220） */
  count: 36,
  ring: [0.3, 0.85] as [number, number],
  centerClear: 450,
  wallClear: 120,
  gateClearDeg: 18,
  minGap: 220,
  /** 主椭圆横向半径 px */
  size: [70, 130] as [number, number],
  squash: 0.55,
  blobs: [1, 3] as [number, number],
  /** 站在里面每秒掉多少血：1 档横穿一大摊约 1.5 秒 ≈ 15 血，4 档约 0.6 秒 ≈ 6 血（档位高 = 过得快 = 伤得少） */
  dps: 10,
  /** 边缘往里缩这么多才算踩进去：擦边不扣血 */
  edgeInset: 10,
};

export const BOSS = {
  /** 调试直接开局（没有关卡）时 BOSS 第几秒进场；和关卡一起改（2026-11-28 Jacky：先两分钟、后五分钟，原来 540） */
  appearAt: 300,
  hp: 3000,
  radius: 90,
  speed: 70,
  phase2Speed: 110,
  contactDamage: 20,
  coneEverySec: 5,
  coneTelegraphSec: 0.8,
  coneRadius: 320,
  coneArcDeg: 70,
  coneDamage: 18,
  summonEverySec: 10,
  summonCount: 12,
  chargeEverySec: 6,
  chargeTelegraphSec: 0.9,
  chargeSpeed: 520,
  chargeSec: 1.0,
};

/**
 * 升到下一级要多少能量：first + step × (等级 − 1) + curve × (等级 − 1)²，一级比一级多、越往后多得越快。
 * 2026-11-25 Jacky：「玩家的升级速度太快了，应该每一级需要比上一级更多的经验值」。原来是 5 + 4 × (等级 − 1)，地图模式实测
 * （自动绕圈、2 档）去掉清场掉落后四关打完到 21 级；按每关捡到的能量 146 / 223 / 238 / 306 重定成这条曲线：
 * 同样的打法约 5 / 8 / 9 / 11 级（再加精英关的奖励级），机械改造在第 3、6、9、12 级。真人杀得多会快一些。数是假设
 */
export const LEVELING = {
  /**
   * 2026-11-28 Jacky：「让玩家前面几级的经验值稍微低一点，让玩家前面快速升级」→ 原来 12 / 8 / 1.2（升 2 级要 12、3 级 21、4 级 33……），
   * 改成 5 / 5 / 1.4：5、11、21、33、47、65、85、109……前四级要的能量少了四成，后面几级和原来差不多。假设
   */
  first: 5,
  step: 5,
  curve: 1.4,
};

/**
 * 血瓶（2026-11-28 Jacky：「骑士要有回复型的技能……有一些怪会掉血瓶，然后捡到这个血瓶会回血，但是这个血瓶的概率不能太高，不然的话就是在玩无双，
 * 但也不能太低，不然的话玩家前期或者后期很难活下来」）。怪死时按它掉多少能量算概率：perEnergy × 能量（齿轮鼠 1 → 1.5%，野猪 5 → 7.5%，甲虫 6 → 9%），
 * 精英按 eliteChance 的概率掉（原来必掉）。一瓶回 healFrac × 最大生命；满血捡不起来（留在地上）；lifeSec 秒后消失，最后 blinkSec 秒一闪一闪；
 * 骑士离它 pickR 以内捡起（× 拾取范围加成）。图编号 id（美术会话出），没到前画占位块（placeholderColor）；脚下一盏小灯 light。
 * 按一关 5 分钟约收 600 能量估，一关约 14 瓶（含精英 5 瓶）。数是假设
 */
export const POTION = {
  id: 'pickup_potion',
  /**
   * 2026-11-28 Jacky 看了实测（4 分钟 2 瓶）：「血瓶的数量应该稍微加多一点，四分钟两瓶肯定不够」→ 0.006 → 0.015。
   * 2026-11-29 Jacky：「减少血瓶掉落率」→ 0.01；精英从必掉改成 eliteChance 的概率（规则 src/rules/potion.ts）。
   * 按上面的估法一关约 14 瓶 → 约 9 瓶（假设）
   */
  perEnergy: 0.01,
  eliteChance: 0.6,
  healFrac: 0.2,
  lifeSec: 30,
  blinkSec: 5,
  pickR: 40,
  placeholderColor: 0xd8384a,
  light: { radius: 56, intensity: 0.45 },
};

/** 一局总长（秒），超过 BOSS 出现时间后由 BOSS 战决定结束 */
export const RUN = {
  bossAt: BOSS.appearAt,
};

/**
 * 第二关 BOSS：步行机器人-战斗型 MK II（方案 docs/调研/锻造室-MKII.md 第二版，2026-11-28 Jacky：「可以，就这么做」）。
 * 三个阶段：① 双足（只能打左脚、右脚）→ ② 六足驾驶舱（撞墙把工段撞塌，打碎 4 片护甲）→ ③ 内核（只剩中厅，向四周扫激光）。
 * 规则 src/rules/mk2.ts，接进游戏 src/game/levels/mk2.ts（锻造室模块调用）。长度是世界像素、时间是秒。数全是假设，没试玩。
 */
export const MK2 = {
  name: 'MK II',
  /** 从北墙熔炉口走出来：走多久、走多远（这段时间打不到、也不出招） */
  intro: { sec: 2.2, walk: 420 },
  /** 生命再乘这一层的 MAP.difficulty bossHpMul */
  p1: {
    /** 走得慢、转身慢（方案：绕着它跑躲得开） */
    speed: 55,
    turnRate: 0.9,
    /**
     * 身子（打不动，冒火星）：判定半径、撞到伤害。撞到不伤人：骑士得贴在脚边砍，脚离身子很近，
     * 站对了位置还挨撞不合理（2026-11-28 实测：贴着脚转 8 秒挨了两下撞）；威胁只来自踩踏、锤扫、导弹、子弹
     */
    bodyR: 78,
    contact: 0,
    /**
     * 两只脚：离身子中心左右多远、往下多远，判定半径，各多少血。
     * 位置量自像素图站定的姿势（踩、扫、导弹、架枪、跪下几段里两只靴子在 -70 / +80、靴底 +68 ~ +84）；走路那段腿会交叉，判定不跟着晃
     */
    foot: { dx: 76, dy: 56, r: 40, hp: 500 },
    /** 踩踏：骑士在多近才踩；抬脚预警多久；落点往骑士那边迈多远；砸下的半径、伤害、把骑士推多远；踩完钉住多久 */
    stomp: { range: 300, warn: 0.8, step: 120, radius: 130, damage: 20, push: 700, plant: 1.0, cd: 2.2 },
    /** 锤扫：身前扇形（半径、半角），预警、伤害 */
    sweep: { range: 240, warn: 0.7, radius: 220, halfDeg: 60, damage: 18, cd: 4 },
    /**
     * 整舱导弹（只在骑士进了工段才用；骑士在中厅时不放这一招——2026-11-28 Jacky：「只在工段里用」）：
     * 预警 warn 秒，然后 spread 秒内落 count 发，每发砸 blastR 那么大一圈；骑士被圈砸到挨 damage（一轮最多一下）。
     * 2026-11-30 Jacky：「不应该让整个平台全部显示攻击范围，而是只显示它导弹落点的范围，不然的话，现在好像像平台要掉下去一样」（看了方案回「可以，这么改」）——
     * 原来整个工段（2200 × 2000，比一屏大得多）铺一层洋红闪、人在工段里就扣血，导弹只是画面、撒满整个工段（一屏只看得到五发左右）；
     * 现在只画每发的落点圈（真实半径），被圈砸到才扣血，落点在骑士周围 2·halfW × 2·halfH 里（挪进工段里），前 aimed 发对准骑士（± jitter）。
     * 这么大的一块，一屏里大约六成被圈盖住（tests/mk2.test.ts 算的），有空当能躲。数是假设
     */
    missiles: { warn: 2.5, count: 24, spread: 1.0, blastR: 120, damage: 15, cd: 10, area: { halfW: 1000, halfH: 650, aimed: 2, jitter: 40 } },
    /**
     * 架枪扫射：大步走进一个工段（walk 速度，最多走 walkSec 秒）站定，机枪亮 windup 秒，然后 hold 秒里每秒 rate 发直线子弹；
     * 每 burstSec 秒换一次弹（停 reloadSec）。子弹被墙挡
     */
    gun: { windup: 1.0, hold: 6, rate: 8, burstSec: 2.4, reloadSec: 1.5, speed: 520, bulletR: 9, damage: 5, cd: 14, spreadDeg: 6, walk: 220, walkSec: 12 },
    /** 两只脚都打空：跪下多久，然后双腿炸开（半径、伤害） */
    kneelSec: 2,
    legBlast: { radius: 260, damage: 25 },
  },
  p2: {
    /**
     * 驾驶舱（步行机的上半身贴地爬）：判定半径、撞到伤害；4 片护甲每片多少血（打碎完进第三阶段）。
     * 半径按 2026-11-30 的新图：躯干约 170 宽，圈心在躯干中心往下 40（art.cockpitFootY），盖住躯干下半和腿根（原来小圆球 56）。假设
     */
    r: 84,
    contact: 15,
    plates: 4,
    plateHp: 220,
    /** 冲刺之间爬着追骑士的速度 */
    crawl: 150,
    /** 撞墙冲刺：瞄准（洋红虚线箭头）多久、冲多快、最多冲多久（够从中厅冲到工段尽头：一冲就撞墙）、撞到骑士的伤害；撞墙后愣多久 */
    dash: { aim: 0.6, speed: 1200, maxSec: 4, damage: 22, stun: 1.2, cd: 1.6 },
    /** 同一个工段被撞几次就塌（预警照沉降地板的 warnSec） */
    ramsToCollapse: 2,
    /** 火箭弹：背上发射口打开多久；几发（护甲剩一半以后多少发）；飞多快；落点半径、伤害 */
    rocket: { windup: 0.5, count: 3, countLate: 5, speed: 300, blastR: 90, damage: 15, cd: 5 },
    /** 子弹扇射：预警多久；几发、扇形多宽；多快；伤害 */
    fan: { warn: 0.4, count: 7, spreadDeg: 60, speed: 600, bulletR: 8, damage: 6, cd: 3.5 },
  },
  p3: {
    /** 内核：判定半径、撞到伤害、血；慢慢往骑士那边挪。半径按 2026-11-30 的新图：罐身约 124 宽（原来小绿球 46）。假设 */
    r: 62,
    contact: 12,
    hp: 700,
    speed: 40,
    /** 转圈激光：几道（血剩一半以后几道）；预警（洋红细线 + 转向箭头）；转多久、多快（弧度 / 秒）；宽度；每隔几秒伤一次、伤多少；激光长度 */
    spin: { beams: 4, beamsLate: 6, warn: 1.0, sec: 5, speed: 0.55, width: 16, tick: 0.3, damage: 8, len: 2400 },
    /** 八向爆射：几道、预警、亮多久、伤害、第二轮错开多少度 */
    burst: { beams: 8, warn: 0.8, flash: 0.3, damage: 15, offsetDeg: 22.5, rounds: 2 },
    /** 内核脉冲：预警、扩到多大、伤害、把骑士推多远 */
    pulse: { warn: 1.0, radius: 300, damage: 12, push: 600, sec: 0.35 },
    /** 招与招之间歇多久 */
    gap: 1.2,
  },
  /** 护甲碎完：剩下还没塌的工段每隔几秒塌一块（发疯撞墙） */
  finalCollapseEvery: 0.8,
  /**
   * 别进中厅的圆池（2026-11-29：第二关改成圆池在中厅正中以后，冲刺会直线冲过圆池、架枪先走到中厅正中＝池心；Jacky「可以，这么改」）：
   * 各形态的「脚底中心」在身子中心往下 foot，离池心至少「池半径 + clear」（步行机两只脚在 ±76、判定半径 40，clear 取两只脚都在池外）。
   * 驾驶舱、内核按 2026-11-30 的新图：驾驶舱六条腿落地的那片在锚点往上 0～90、左右伸到约 ±120；内核底下的肋骨脚在锚点往上 0～50、约 ±60。
   * 不管怎么走，碰到就沿池边推开；往别处走时绕着池边走；二阶段冲刺撞到池边停住、愣 p2.dash.stun 秒（不算撞工段，不会撞塌）。数是假设
   */
  pool: {
    walker: { foot: 56, clear: 116 },
    crawler: { foot: 72, clear: 110 },
    core: { foot: 75, clear: 70 },
  },
  /**
   * 像素图摆放：图的锚点（导出时几段动作共用的底线）放在身子中心往下多少。
   * 步行机：图里脚底比锚点高 12 格（= 24 世界像素）；放在 86 时站定的两只靴子底在身子下面 +68 ~ +84，盖住脚的判定圈（圈心 foot.dy）
   */
  art: {
    walkerFootY: 86,
    /**
     * 驾驶舱、内核（2026-11-30 美术重画的新图）：躯干中心在锚点往上 157、罐子中心在锚点往上约 132（美术交接时量的）。
     * 锚点放在身子中心往下 117 / 100：躯干中心正好在身子中心往上 40、罐子中心在往上 32——和代码里扇射子弹、炉心光、激光出手的位置
     * （身子中心往上 20～40）对上，从步行机到驾驶舱到内核，绿光的位置差不多不跳
     */
    cockpitFootY: 117,
    coreFootY: 100,
    /** 驾驶舱火箭弹从哪飞出来：背上两根烟囱的顶（世界像素，相对锚点，朝右时；朝左 x 取反），开火那段图在这里喷火 */
    rocketFrom: [-12, -226] as [number, number],
    /**
     * 反应罐（三阶段激光从它身上射出去，2026-11-30 按 mk2_core 第 0 帧量的；世界像素，相对激光原点 = 身子中心往上 30）：
     * 罐身半宽 rx，在激光那个高度的一圈截面压扁成 ry（45° 俯角）；罐身在屏幕上从 top 到 bottom。
     * 往画面上方（sinBack 以下）射的光束从罐子背面出来，被罐身挡住，出了罐身的轮廓才看得到
     */
    jar: { rx: 46, ry: 23, top: -92, bottom: 88, sinBack: -0.15 },
    /** 整舱导弹从哪升空：左肩发射筒口（相对步行机锚点，朝右时；朝左 x 取反；发射那段图第 0–4 帧筒口往外喷火，2026-11-30 按图量的） */
    missileFrom: [-70, -296] as [number, number],
    /**
     * 阶段二 4 片护甲叠图的中心（世界像素，相对驾驶舱图的锚点，朝右时；朝左 x 取反）：左肩甲、右肩甲、胸甲、背甲（叠图 plate1..4 的顺序）。
     * 美术会话 2026-11-30 在爬第 0 帧量的；挑「离骑士最近的那片先碎」、碎片从哪崩出来用
     */
    plateCenters: [[-49, -149], [67, -176], [-6, -106], [10, -187]] as [number, number][],
  },
  /**
   * 专属血条（src/game/levels/mk2Bar.ts；图 tools/art/px_mk2_bar.py，2026-11-28 Jacky：「可以，出正式图」）。单位美术像素。
   * bottom：框底离屏幕底；window：框里的窗（左、上、宽、高，导出时量的）；liquidInset：液体比窗上下各缩几格；
   * clampW / clampTop：铜箍宽、离框顶；plateW：护甲片宽；plateCrackAt：正在打的那块护甲掉到几成换成裂的；
   * nameOverlap：铭牌压住框顶几格；nameTextY：字的中线离铭牌顶几格。液体颜色是假设
   */
  bar: {
    bottom: 10,
    window: { walker: [22, 11, 212, 18], cockpit: [22, 11, 212, 18], core: [41, 11, 179, 18] } as Record<'walker' | 'cockpit' | 'core', [number, number, number, number]>,
    liquidInset: 1,
    clampW: 9,
    clampTop: 1,
    plateW: 48,
    plateCrackAt: 0.5,
    nameOverlap: 4,
    nameTextY: 12,
    nameColor: 0x2a1a10,
    molten: {
      liquid: { hi: 0xffd27a, body: 0xf08a2a, lo: 0xc0481a, edge: 0xfff0c0 },
      ghost: { color: 0xffe6b0, delay: 0.35, drainPerSec: 0.35 },
      specks: { count: 4, speed: 12, color: 0xffd27a },
    },
    core: {
      liquid: { hi: 0xc8ff6a, body: 0x6ad020, lo: 0x2e7a10, edge: 0xe8ffb0 },
      ghost: { color: 0xd8e8a8, delay: 0.35, drainPerSec: 0.35 },
      specks: { count: 7, speed: 16, color: 0xe0ff9a },
    },
  },
  /** 骑士走到 BOSS 身后被挡住时，BOSS 半透明到多少 */
  behindAlpha: 0.45,
  /**
   * 弹药和爆炸的正式图（2026-11-30 美术会话第一批，交接「美术-2026-11-30-MKII弹药第一批-交接.md」；Jacky 定颜色「用铁水橙」、看样图「可以，出全套」）。
   * 没有哪张图，那一样就照原来代码画的占位。
   * launch：整舱导弹在这段时间（秒，从放招开始）里从发射筒口（art.missileFrom）一发发升空；升空每发从 upSpeed 起往上加速 upAccel（像素 / 秒²），
   *   横着随机偏 upJitter 像素 / 秒，飞出镜头上沿再往上 upOff 就拿掉。
   * fallSec / fallH：落地前多久出现、从落点正上方多高掉下来（导弹图锚点在弹头尖，落到落点正好扎地上）。
   * smokeEvery / smokeBack：火箭每飞多少秒在尾巴后面（离火箭中心多远）放一朵煤烟
   */
  fx: {
    missileUp: 'mk2_fx_missile_up', missileDown: 'mk2_fx_missile_down', missileBlast: 'mk2_fx_missile_blast',
    bullet: 'mk2_fx_bullet', rocket: 'mk2_fx_rocket', rocketSmoke: 'mk2_fx_rocket_smoke', rocketBlast: 'mk2_fx_rocket_blast',
    launch: [0.05, 0.7] as [number, number], upSpeed: 260, upAccel: 2600, upJitter: 150, upOff: 120,
    fallSec: 0.6, fallH: 500,
    smokeEvery: 0.045, smokeBack: 22,
    /**
     * 第二批小的三样（2026-11-30）：子弹打中骑士 / 墙时的火花；激光从反应罐中间出手的枪口、光束到头的那一摊（光束画到场地边上为止）。
     * beam：光束本身按美术给的横截面一格格画（8 格 = 宽 16 世界像素，两边那格是黑边），三种配色按 order 轮着换、每秒 fps 次
     */
    hitSpark: 'mk2_fx_hit_spark', laserMuzzle: 'mk2_fx_laser_muzzle', laserEnd: 'mk2_fx_laser_end',
    beam: {
      rows: [
        [0x000000, 0x3d8f2a, 0x7cff4f, 0xc8ff9e, 0xc8ff9e, 0x7cff4f, 0x3d8f2a, 0x000000],
        [0x000000, 0x5fd13a, 0x7cff4f, 0xc8ff9e, 0xc8ff9e, 0x7cff4f, 0x5fd13a, 0x000000],
        [0x000000, 0x2b5e22, 0x5fd13a, 0x7cff4f, 0x7cff4f, 0x5fd13a, 0x2b5e22, 0x000000],
      ] as readonly (readonly number[])[],
      order: [0, 1, 0, 2] as readonly number[],
      fps: 12,
      /** 找光束到头（出场地）的地方时一步走多远 */
      step: 12,
      /**
       * 激光的样子（2026-11-30 Jacky：「十字图层……在这个 boss 的中间发射出去，一点也不自然」，看了方案回「可以，这么改」）：
       * spin / burst：开火后 extendSec 从罐子边上的出口伸到头，头 widenSec 是细的（thin 格）再满宽（full 格），最后 endSec 一档档收细（规则 beamShape）。
       * 伤害跟着伸到哪算。light：沿光束每隔 every 一盏绿光（半径 r、亮度 k，跟着粗细变），到头的地方一盏更亮的，出口一盏；
       * 预警时反应罐的光从 1.1 慢慢加到 1.1 + chargeK、出口的枪口光慢慢亮起来
       */
      spin: { extendSec: 0.12, widenSec: 0.1, endSec: 0.15, thin: 4, full: 8 },
      burst: { extendSec: 0.07, widenSec: 0.06, endSec: 0.1, thin: 4, full: 8 },
      light: { every: 260, r: 200, k: 0.55, endR: 170, endK: 0.95, muzzleR: 130, muzzleK: 0.85, chargeK: 0.7 },
    },
    /**
     * 第二批大的三样（2026-11-30，交接「美术-2026-11-30-MKII弹药第二批-交接.md」）：
     * stomp：踩踏落地的裂纹（照铁人砸地那套逐色冷却，slamCrack.ts）+ 一圈灰尘（贴地，叠在裂纹上面）；脚印中间 hotR 以内热 hold 秒才开始凉；
     * legBlast：跪下炸腿，两条腿各放一团大爆炸，第二团晚 legDelay 秒；
     * pulseFlash：内核脉冲时反应罐中间的绿色爆闪。
     * legRing / pulseRing：冲击圈用代码按像素画——半径从 0 长到 r（世界像素），rows 每一帧从里到外每格的颜色（头尾黑边），
     *   跪下炸腿的圈 sec 秒播完；内核脉冲的圈跟着伤害的那一圈一起长（MK2.p3.pulse.sec）
     */
    stompCrack: 'mk2_fx_stomp_crack', stompDust: 'mk2_fx_stomp_dust', legBlast: 'mk2_fx_leg_blast', pulseFlash: 'mk2_fx_pulse_flash',
    stomp: { hotR: 40, hold: 0.6, light: { radius: 260, intensity: 1.2 }, fog: 0.8 },
    legDelay: 0.12,
    legRing: {
      r: 260, sec: 0.5,
      rows: [
        [0x000000, 0xc8481a, 0xf08a2a, 0xffd27a, 0xffd27a, 0xf08a2a, 0xc8481a, 0x000000],
        [0x000000, 0xc8481a, 0xf08a2a, 0xffd27a, 0xf08a2a, 0xc8481a, 0x000000],
        [0x000000, 0x7a1e08, 0xc8481a, 0xf08a2a, 0xc8481a, 0x000000],
        [0x000000, 0x7a1e08, 0xc8481a, 0x7a1e08, 0x000000],
        [0x000000, 0x7a1e08, 0x7a1e08, 0x000000],
        [0x4a1206, 0x4a1206],
      ] as readonly (readonly number[])[],
    },
    pulseRing: {
      r: 300,
      rows: [
        [0x000000, 0x3d8f2a, 0x7cff4f, 0xc8ff9e, 0xc8ff9e, 0x7cff4f, 0x3d8f2a, 0x000000],
        [0x000000, 0x3d8f2a, 0x7cff4f, 0xc8ff9e, 0x7cff4f, 0x3d8f2a, 0x000000],
        [0x000000, 0x2b5e22, 0x5fd13a, 0x7cff4f, 0x5fd13a, 0x000000],
        [0x000000, 0x2b5e22, 0x5fd13a, 0x2b5e22, 0x000000],
        [0x000000, 0x1f3d1a, 0x3d8f2a, 0x000000],
        [0x1f3d1a, 0x1f3d1a],
      ] as readonly (readonly number[])[],
    },
  },
} as const;

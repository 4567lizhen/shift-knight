// 打击感参数。依据：docs/调研/打击感.md（Eiserloh GDC 2016、Vlambeer、格斗游戏卡帧统计、樱井政博）。
// 标了「惯例」的是行业常见值，不是查到的数据；全部要靠试玩调。帧数按 60fps 换算成秒。

const F = 1 / 60;

export const FEEL = {
  shake: {
    /** 最大平移 px（1280×720 下；调研给的 480×270 下 8px 换算过来约 20px） */
    maxOffset: 20,
    /** 最大旋转。像素版（2026-11-23）关掉：旋转会把像素格拉斜。原值 2.5° */
    maxAngle: 0,
    frequency: 20,
    decayPerSec: 1.2,
    /** 每帧普通事件累计的 trauma 上限，防止上百只怪同时挨打把屏幕震满 */
    perFrameCap: 0.15,
  },
  trauma: {
    hit: 0.03,
    kill: 0.06,
    eliteKill: 0.3,
    playerHurt: 0.35,
    upshift: 0.12,
    overheat: 0.85,
    bossHit: 0.05,
    bossDeath: 1,
    /** 踩进腐蚀液那一下（假设） */
    acidEnter: 0.12,
  },
  /** 方向性推镜 px */
  kick: {
    strike: 5,
    upshift: 14,
    overheat: 0,
  },
  hitstop: {
    /** 普通命中：2 帧，150ms 冷却内不重复 */
    hit: 2 * F,
    kill: 3 * F,
    eliteKill: 7 * F,
    bossHit: 3 * F,
    overheat: 12 * F,
    playerHurt: 4 * F,
    bossDeath: 18 * F,
    /** 普通命中 / 击杀卡帧的冷却。实测 0.15 时割草约 1/3 的帧在卡，太碎，改 0.4 */
    cooldown: 0.4,
  },
  slowmo: {
    /** 0.3 秒内杀够这么多只触发慢动作 */
    multiKillCount: 10,
    multiKillWindow: 0.3,
    multiKill: { factor: 0.3, duration: 0.3 },
    eliteKill: { factor: 0.4, duration: 0.2 },
    overheat: { factor: 0.3, duration: 0.4 },
    bossDeath: { factor: 0.15, duration: 1.2 },
    /** 两次慢动作之间至少隔这么久，免得玩家麻木 */
    cooldown: 2.5,
  },
  target: {
    /** 闪白 2 帧 */
    flash: 2 * F,
    /**
     * 挤压：x 1.25 / y 0.8，100ms 弹回。2026-11-24 Jacky 定了「完美像素」（全游戏像素一样大），素材不能缩放显示，
     * 挤压关掉（squash: false）；受击靠闪白 + 击退 + 抖动（抖动按整格）。
     */
    squash: false,
    squashX: 1.25,
    squashY: 0.8,
    squashSec: 0.1,
    /** 卡帧期间受击方横向抖动幅度 px（樱井：受击方抖得比攻击方多，逐渐衰减） */
    jitter: 4,
    /** 击退初速度 px/s；按 e^-8t 衰减，总位移约为它的 1/8 */
    knockback: 90,
  },
  particles: {
    /** 每帧新粒子预算 */
    perFrameBudget: 60,
    /**
     * 2026-11-24 Jacky：「人物击中怪物时不要出现太多机械元素，也要加一些生物体液」。火花和机械碎片减到四成左右，改出血（见 blood）。
     * 原值：hitSparks 4–7，deathDebris 6–10，eliteDebris 24。
     */
    hitSparks: [2, 3] as [number, number],
    deathDebris: [2, 4] as [number, number],
    eliteDebris: 10,
    overheatSparks: 70,
  },
  hitmark: {
    /** 命中星是美漫效果，Jacky 2026-11-24 定了全游戏去掉美漫风格，关掉。命中反馈靠火花、卡帧、受击闪白和抖动 */
    enabled: false,
    life: 4 * F,
    /** 一次挥刀最多画几个命中星 */
    maxPerStrike: 6,
  },
  decals: {
    /** 残骸贴图的分辨率比例（0.5 = 半分辨率，省显存） */
    scale: 0.5,
    /** 地上残骸里的金属碎片个数（2026-11-24 少出机械元素：3 → 0，只留暗色印子）。血印留不留等第二版目标画面 */
    scraps: 0,
  },
  /**
   * 生物体液（2026-11-24 Jacky：「也要加一些生物体液，比如哥布林的绿色血液」）。
   * 命中溅几滴、击杀溅一摊，往打击方向喷、落地就没。血色只有哥布林是 Jacky 说的（绿），其余是假设，
   * 每种怪各用什么颜色、地上留不留血印，等第二版目标画面再定。
   */
  blood: {
    hit: [2, 4] as [number, number],
    kill: [10, 16] as [number, number],
    eliteKill: 30,
    /** 哥布林绿：比毒绿（改造件、绿液、出入口）暗、偏橄榄，免得和危险的东西混 */
    colors: { goblin_wild: 0x6f9e2a, rivet_goblin: 0x6f9e2a } as Record<string, number>,
    /** 其余的怪（假设）：暗红 */
    defaultColor: 0x8f1c1c,
  },
  /**
   * 敌人攻击预警（洋红）。2026-11-24 Jacky：「怪物的攻击预览可以再淡一些」→ 透明度 × alphaMul、预警光 × lightMul。
   * 风格定稿 A3：预警画成虚线——炮弹落点是虚线圈（里面一圈细实线随时间长大，表示快落了），野猪冲锋是虚线箭头。
   * dash / gap 是屏幕像素（会落在美术像素格上），width 是线宽。数是假设。
   */
  telegraph: { alphaMul: 0.55, lightMul: 0.5, dash: 12, gap: 8, width: 4, arrowHead: 22 },
  /** 野猪冲锋时脚下扬起的烟尘（Jacky 看 A3 时点名说好）：每秒几团、团的颜色 */
  chargeDust: { perSec: 40, tint: 0x9c958a, alpha: 0.4 },
  speed: {
    /**
     * 2 档起出残影，档位越高残影越多（2026-11-24：去掉档位格以后，档位靠脚跟火焰和残影数看出来）。
     * 残影寿命 = afterimageLifePerGear × (档位 − afterimageFromGear + 1)：2 档约 1 个，4 档 3–4 个，5 档约 5 个。原来 3 档起、固定 0.18 秒。
     */
    /** 2026-11-24 Jacky：「人物先不要有移动留下的虚影」，关掉。档位现在只靠脚跟火焰看 */
    afterimages: false,
    afterimageFromGear: 2,
    afterimageEvery: 3 * F,
    afterimageLifePerGear: 0.06,
    afterimageAlpha: 0.45,
    /** 镜头前置：每档 px */
    lookAheadPerGear: 34,
    /** 档位越高镜头越远。像素版（2026-11-23）关掉：非整数倍缩放会让像素忽大忽小。原值 0.025（最高档缩到 0.9） */
    zoomPerGear: 0,
    dustEvery: 5 * F,
  },
  /**
   * 屏幕边缘的速度线（漫画手法）。Jacky 2026-11-24 定了去掉美漫风格，关掉；档位改由脚跟火焰和残影表现。
   * 下面是原来的数，留着方便对比。
   */
  speedLines: {
    enabled: false,
    fromGear: 3,
    /** 每高一档多几条 */
    perGear: 6,
    length: 70,
    alpha: 0.18,
    /** 离屏幕边缘往里最多多远（px） */
    inset: 140,
  },
  /**
   * 脚后跟喷火（Jacky 2026-11-23：骑士一直在滑行，滑轮带着前进，带火焰特效）。
   * 颜色跟热量色；数都是假设，要试玩调。距离单位是屏幕像素。
   */
  /**
   * 档位和热量画在骑士身上（2026-11-24 按地牢目标画面 A，代替原来的档位格和热量条）。数都是假设，要试玩调。
   * 距离单位是屏幕像素。
   */
  body: {
    /** 背包核心：离脚底往上多高、往身后多远、边长。往下跑（面朝镜头）时背包在身后被挡住，sin(朝向) 超过 hideFacingDown 就不画 */
    core: { lift: -50, back: 9, size: 6, hideFacingDown: 0.45 },
    /** 热量到 fromHeat 开始从背包冒蒸汽，每秒团数随热量从 perSecMin 涨到 perSecMax；锁档时每秒 lockedPerSec 团 */
    steam: { fromHeat: 0.55, perSecMin: 3, perSecMax: 14, lockedPerSec: 18 },
    /** 过热预警（热量 ≥ HEAT.warnAt）：核心闪白、背包往外崩火花 */
    warn: { blinkHz: 8, sparksPerSec: 16 },
    /** 按住 Shift 蓄力时脚跟火焰变旺：喷射量和速度最多加这么多倍 */
    holdFlameBoost: 1.2,
    /** 降档：脚跟喷一团灰烟（团数） */
    downshiftPuff: 8,
    /** 锁档解除（又能换挡了）：背包崩一圈火花 */
    readySparks: 16,
  },
  flame: {
    /** 两只脚的喷口：离脚底锚点往后多远、左右分开多远、往上抬多高 */
    back: 8,
    side: 7,
    lift: -4,
    /** 每只脚每秒喷多少颗，按档位 1–5 */
    ratePerGear: [30, 45, 65, 90, 120],
    /** 喷出速度：基数 + 每档加多少 */
    speedBase: 50,
    speedPerGear: 40,
    /** 喷射张角（度，单边） */
    spreadDeg: 14,
    lifeBaseMs: 110,
    lifePerGearMs: 28,
    /** 粒子大小（px 贴图是 4×4，1 = 两个美术像素见方），从 start 缩到 end */
    scaleStart: 1.5,
    scaleEnd: 0.5,
    /** 锁档时：火很小，颜色发灰（冒烟） */
    lockedRate: 10,
    lockedTint: 0x6f6a66,
    /** 脚下的火光 */
    lightRadiusBase: 50,
    lightRadiusPerGear: 22,
    lightIntensity: 0.55,
  },
};

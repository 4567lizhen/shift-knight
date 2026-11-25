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
  /**
   * trauma 震屏只留给稀有的重事件（位移 = maxOffset × trauma²，再按整格取）。
   * 2026-11-24「打击感」：实测命中 0.03、击杀 0.06、升档 0.12、踩酸 0.12 取整后全是 0（日常战斗里看不见震屏），
   * 这些小事件改走下面的 punch 表；精英击杀 0.3 → 0.63（约 4 格，原来只有 1 格），受伤 0.35 → 0.5（约 2–3 格）。
   */
  trauma: {
    eliteKill: 0.63,
    playerHurt: 0.5,
    overheat: 0.85,
    bossHit: 0.05,
    bossDeath: 1,
  },
  /**
   * 推镜表：事件 → 沿一个方向推几格（美术像素，1 格 = 屏幕 2 像素）× 几帧。调研 04 号笔记第七节的起点：
   * 轻 = 1 格 2–3 帧，中 = 2 格 4–6 帧。一刀打中几只只决定用哪一档（封顶 3 格），不叠加，防止震屏随怪物密度涨（两个差评样本都出在这上面）。
   * 全部是假设，Jacky 试玩定。
   */
  punch: {
    /** 打中了、没打死 */
    hit: { cells: 1, frames: 3 },
    /** 这一刀杀 1 只 / 2–4 只 / 5 只以上 */
    kill1: { cells: 1, frames: 4 },
    kill2: { cells: 2, frames: 4 },
    kill5: { cells: 3, frames: 5 },
    /** 升档：镜头往身后一推（像被推了一下）；到最高档那一下更大 */
    upshift: { cells: 2, frames: 5 },
    upshiftTop: { cells: 3, frames: 6 },
    /** 降档：往前轻轻一顿 */
    downshift: { cells: 1, frames: 3 },
    /** 踩进腐蚀液那一下 */
    acidEnter: { cells: 1, frames: 3 },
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
    /** 升档那一下整个世界顿 2 帧（换挡的「咔」），不受普通命中的冷却限制。假设 */
    upshift: 2 * F,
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
    /**
     * 受击闪白（2026-11-24「打击感」，调研 12 号笔记：被打中的怪整只变成纯白剪影，是像素游戏最常见的命中反馈）：
     * 我们不显示伤害数字，「这一刀打中了几只」只能靠白剪影的数量说。每刀离骑士最近的 whiteCount 只闪纯白，
     * 其余闪 dimFill（半亮的剪影），免得大群同时纯白闪逼近光敏安全线（每秒 3 次、约两成屏幕）；设置里关掉闪烁时全部用 dimFill。
     * 2 帧 → 3 帧。都是假设
     */
    flash: 3 * F,
    whiteCount: 6,
    dimFill: 0x9a9488,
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
  /** 2026-11-24「打击感」减半（调研 12：怪多的游戏不留尸体，满屏的血点等于满屏的迷你尸体）。原值 hit 2–4、kill 10–16、eliteKill 30 */
  blood: {
    hit: [1, 2] as [number, number],
    kill: [5, 8] as [number, number],
    eliteKill: 18,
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
  /**
   * 刀光（2026-11-24「打击感」，调研 12 号笔记看了 13 道参考刀光）：月牙形、前粗后尖、不透明硬边，
   * 三个平涂色阶——刀锋一侧近白、身体暖色、内缘深色；大小取判定范围本身（1 档约骑士高的 1.5 倍，2–3 档约 2.5 倍）。
   * 5 帧、每帧 2 个游戏帧（共约 0.17 秒）：起手一小片 → 长满扫过去（第 2–3 帧最大最亮）→ 收细 → 只剩刀尖一小块。
   * 档位越高颜色越热：1 档奶白 + 琥珀 … 5 档白 + 橙红。不用洋红（洋红只给敌人的危险）。
   * 突刺（4、5 档）画成矛头形：中间一条白芯、两边暖色、外缘深色，最宽处靠近刀尖。数都是假设，Jacky 看了定。
   */
  slash: {
    frames: 5,
    frameSec: 2 * F,
    /** 弧形刀光的半径 = 判定半径 × radiusMul；最粗处 = 半径 × widthMul */
    radiusMul: 1,
    widthMul: 0.38,
    /** 刀锋近白那条、内缘深色那条的宽度（屏幕像素，会落在美术像素格上） */
    edgePx: 4,
    innerPx: 6,
    /** 刀光画在骑士身体的高度（判定还是按脚底算）：离脚底往上多少屏幕像素。原来画在脚底，矛像是从脚下戳出去的 */
    liftPx: 26,
    /** 突刺：从骑士身前 startPx 开始；最宽处（屏幕像素） */
    thrustStartPx: 26,
    thrustWidth: [32, 36] as [number, number],
    /** 每档的颜色：刀锋、身体、内缘 */
    tones: [
      [0xfff1d6, 0xe6b04a, 0x6a3a16],
      [0xfff4dc, 0xeea03c, 0x6c3212],
      [0xffffff, 0xf2872c, 0x6e2a0e],
      [0xffffff, 0xf2672a, 0x66200c],
      [0xffffff, 0xe84a1e, 0x5a160a],
    ] as readonly (readonly [number, number, number])[],
  },
  /**
   * 换挡的招牌节拍（2026-11-24「打击感」）：升档 = 光圈瞬间撑大再回落 + 一圈雾被吹开 + 世界顿 2 帧 + 镜头往后推，档位越高越猛；
   * 降档 = 光圈收一下 + 喷灰烟。引擎声跟着档位升降（data/audio.ts 的 ENGINE）。数都是假设
   */
  shiftBeat: {
    /** 光圈：多一盏热量色的灯，半径 = 骑士灯 × (1 + radiusPerGear × 档位)，亮度 intensity，sec 秒内回落 */
    pulse: { radiusPerGear: 0.12, intensity: 0.9, sec: 0.28 },
    /** 降档：骑士灯暗一下（乘 1 − dip），sec 秒回来 */
    dip: { amount: 0.35, sec: 0.25 },
    /** 吹雾：半径 = base + perGear × 档位（屏幕像素） */
    fog: { base: 180, perGear: 40, strength: 0.95, life: 1.3 },
  },
  /**
   * 转弯的动作分级（2026-11-25 Jacky：「急转弯和缓慢转弯，所进行的动作衔接应该是不一样的」；规则在 src/rules/turning.ts）。
   * 只改画面，不改骑士实际怎么走。角度是「还差多少度转到目标方向」。数都是假设，Jacky 看了定。
   * - 缓转（gentleDeg 起）：换成往弯里倾身的姿势（knight_px_bank_l/r_*）；
   * - 急转（sharpDeg 起）：漂移姿势（knight_px_drift_l/r_*），身体朝向超前 leadDeg 度（脚下还往原方向滑，像甩尾），
   *   外侧滑轮蹭地崩火花、地上留擦痕；
   * - 掉头（uturnDeg 起）：同样用漂移姿势，超前更多，进入时一大片火花 + 往原来前进的方向扬一团尘 + 镜头往前顿一下。
   * 没有对应姿势的图时自动退回普通滑行图，火花、擦痕、超前照样有。
   */
  /**
   * 2026-11-25 按调研改（docs/调研/research_notes/骑士动作/01）：
   * - 大动作按速度设门槛（Celeste、Sonic 的刹车动作都只在够快时才播）：1–2 档转得快（90° 只要 0.27 秒）、跑得慢，
   *   急转也只倾身；3 档起才甩尾（漂移姿势 + 超前 + 火花 + 擦痕）；掉头的重头戏（一大片火花、扬尘、镜头一顿）4 档起才有。
   * - 迟滞：缓转 15° 进、8° 出；急转 50° 进、15° 出。急转 / 掉头结束后有 0.15 秒恢复，姿势先退回倾身再回正。
   * - 超前量：查得到的是 15°–30°，急转用 28°；掉头只在开头 0.25 秒用 45°，之后降到 28°（5 档掉头是一段 1.5 秒的大弧线）。
   * - 擦痕：每 50 毫秒记一个点，头几段很淡，5 秒后分三档淡掉（Pixel Wheels 是 10 秒线性淡出）。扬尘只在进弯和出弯各一下。
   */
  turn: {
    gentleDeg: 15,
    gentleOutDeg: 8,
    sharpDeg: 50,
    uturnDeg: 120,
    doneDeg: 15,
    minHold: { gentle: 0.12, sharp: 0.25, uturn: 0.25 },
    leadDeg: { gentle: 0, sharp: 28, uturn: 45 },
    leadRate: 12,
    uturnLeadSec: 0.25,
    recoverSec: 0.15,
    releaseSec: 0.07,
    driftFromGear: 3,
    uturnAccentFromGear: 4,
    /** 外侧滑轮蹭地的火花：每隔 everySec 崩一次；进入急转 / 掉头那一下额外崩几次 */
    sparks: { everySec: 0.04, enterSharp: 2, enterUturn: 6 },
    /**
     * 地上的擦痕：两只滑轮各一道，宽 width 屏幕像素。每 everySec 记一个点；一次甩尾的头 rampPoints 段从 alphaFrom 慢慢加深到 alpha；
     * lifeSec 秒后消失，最后 40% 的寿命分两档变淡
     */
    skid: { width: 4, color: 0x120f0d, alpha: 0.5, alphaFrom: 0.15, rampPoints: 6, everySec: 0.05, lifeSec: 5, max: 500, side: 7, back: 6 },
    /** 进弯、出弯各扬几团尘；掉头（够快时）扬更多，镜头往原方向顿几格 × 几帧 */
    enterDust: 3,
    exitDust: 3,
    uturnDust: 10,
    uturnPunch: { cells: 1, frames: 4 },
    /** 急转 / 掉头时的滑轮摩擦声（循环音；音频会话还没做，没有就静音） */
    sfx: 'sfx_skid',
  },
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
    /**
     * 朝屏幕下方跑（朝向的 sin 大于这个值，约等于贴图用南 / 东南 / 西南那三张）时，火是往屏幕上方喷的，本该被身体挡住：
     * 这时新喷的火画在骑士下面。2026-11-25 查出来的：5 档朝下冲时火星盖在骑士脸上。0.38 ≈ sin 22.5°
     */
    behindFromSin: 0.38,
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

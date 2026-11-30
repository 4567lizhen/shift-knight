import type { SlashLook } from '../rules/slashRaster';
import type { SpinParticleSpec, SpinScatter, SpinStreaks } from '../rules/spinRaster';
// 打击感参数。依据：docs/调研/打击感.md（Eiserloh GDC 2016、Vlambeer、格斗游戏卡帧统计、樱井政博）。
// 标了「惯例」的是行业常见值，不是查到的数据；全部要靠试玩调。帧数按 60fps 换算成秒。

const F = 1 / 60;

/** 旋风斩第二版的刀逐帧怎么画（每档共用；和普通刀光同一套字段）：一出来就是整道月牙，亮 4 帧，再一点点碎掉，一共 20 个游戏帧 */
const SPIN_FRAMES = [
  { hold: 2, u0: 0, u1: 0.7, w: 0.8, cool: -0.3, erode: 0 },
  { hold: 2, u0: 0, u1: 1, w: 1, cool: -0.3, erode: 0 },
  { hold: 2, u0: 0, u1: 1, w: 1, cool: -0.16, erode: 0 },
  { hold: 2, u0: 0, u1: 1, w: 1, cool: -0.06, erode: 0 },
  { hold: 2, u0: 0.05, u1: 1, w: 0.96, cool: 0.04, erode: 0.12 },
  { hold: 2, u0: 0.14, u1: 1, w: 0.92, cool: 0.12, erode: 0.28 },
  { hold: 2, u0: 0.28, u1: 1, w: 0.86, cool: 0.2, erode: 0.44 },
  { hold: 2, u0: 0.42, u1: 1, w: 0.8, cool: 0.28, erode: 0.58 },
  { hold: 3, u0: 0.58, u1: 1, w: 0.7, cool: 0.36, erode: 0.7 },
] as const;

/** 旋风斩第二版的一档（FEEL.spin.variants） */
export interface SpinVariant {
  blades: number;
  halfDeg: number;
  widthMul: number;
  rMin: number;
  rotDeg: readonly number[];
  look: Partial<SlashLook>;
  scatter: SpinScatter;
  palette: readonly number[];
  streaks: SpinStreaks;
  particles: SpinParticleSpec;
}

export const FEEL = {
  /**
   * 2026-11-28 Jacky 试玩：「咱们这个游戏现在好像没有屏幕震动」。实测第一关打 40 秒，镜头偏过 1 格的帧只有 2.6%，最大 6 像素——
   * 等于没有。原因是 11-24 怕怪多震得人晕，日常命中只给 1 格推镜、trauma 只给稀有事件。这次整体加大一档：
   * 日常推镜 2–4 格并且带回弹（像被撞了一下再弹回来，不是平移一下），trauma 上限 20 → 32 像素，多杀、精英、受伤、过热、BOSS 各自加量。
   * 仍然不随怪物数量涨（同时来的推镜只取最大的、trauma 每帧有上限），设置里的 SCREEN SHAKE 滑块照旧能调小或关掉。数都是假设，Jacky 试玩定
   */
  shake: {
    /** 最大平移 px（1280×720 下）。位移 = maxOffset × trauma²，再按整格取 */
    maxOffset: 32,
    /** 最大旋转。像素版（2026-11-23）关掉：旋转会把像素格拉斜。原值 2.5° */
    maxAngle: 0,
    frequency: 20,
    decayPerSec: 1.2,
    /** 每帧普通事件累计的 trauma 上限，防止上百只怪同时挨打把屏幕震满 */
    perFrameCap: 0.3,
  },
  /**
   * trauma 震屏只留给稀有的重事件（位移 = maxOffset × trauma²，再按整格取）。
   * 2026-11-24「打击感」：实测命中 0.03、击杀 0.06、升档 0.12、踩酸 0.12 取整后全是 0（日常战斗里看不见震屏），
   * 这些小事件改走下面的 punch 表；精英击杀 0.3 → 0.63（约 4 格，原来只有 1 格），受伤 0.35 → 0.5（约 2–3 格）。
   */
  trauma: {
    eliteKill: 0.75,
    playerHurt: 0.6,
    overheat: 1,
    bossHit: 0.12,
    bossDeath: 1,
  },
  /**
   * 推镜的形状：按推镜的帧数从头到尾采样，乘上格数再取整。先顶满两成时间，再弹回去、往反方向过冲一点、回零——
   * 像被撞了一下再弹回来（原来是平移几帧再直接回零，看着像镜头挪了一下，不像震）
   */
  punchShape: [1, 1, 0.55, 0.05, -0.4, -0.35, -0.12, 0] as readonly number[],
  /**
   * 推镜表：事件 → 沿一个方向推几格（美术像素，1 格 = 屏幕 2 像素）× 几帧。调研 04 号笔记第七节的起点：
   * 轻 = 1 格 2–3 帧，中 = 2 格 4–6 帧。一刀打中几只只决定用哪一档（封顶 3 格），不叠加，防止震屏随怪物密度涨（两个差评样本都出在这上面）。
   * 全部是假设，Jacky 试玩定。
   */
  punch: {
    /** 打中了、没打死 */
    hit: { cells: 2, frames: 6 },
    /** 这一刀杀 1 只 / 2–4 只 / 5 只以上 */
    kill1: { cells: 2, frames: 7 },
    kill2: { cells: 3, frames: 8 },
    kill5: { cells: 4, frames: 9 },
    /** 升档：镜头往身后一推（像被推了一下）；到最高档那一下更大 */
    upshift: { cells: 3, frames: 8 },
    upshiftTop: { cells: 4, frames: 9 },
    /** 降档：往前一顿 */
    downshift: { cells: 2, frames: 6 },
    /** 踩进腐蚀液那一下 */
    acidEnter: { cells: 2, frames: 6 },
  },

  /**
   * 打击感第二轮（2026-11-28 Jacky 点头「先做前 7 项」，依据 docs/调研/打击感改版/05_震屏以外的打击感手段.md）。数都是假设，Jacky 试玩定。
   * - victim：被砍的怪自己定格（不占全局卡帧、也不吃它的 0.4 秒冷却），抖动逐帧变小；刀光打中东西时在第 slashHoldAt 秒那一刻（最亮）多停 slashHold 秒。
   *   刀光只多停 2 帧：11-25 Jacky 嫌刀光留太久，那时是全局卡帧把刀光拖了 4–5 帧
   * - killHold：砍死的怪先保持白闪停 sec 秒再倒；一帧最多 maxPerFrame 只白（一刀砍死一片时不整片发白，爆炸炸死的不白）
   * - impact：精英、BOSS 挨打时先变黑剪影 sec 秒再闪白；全局每 minGap 秒最多一次（每秒两次以内，守光敏线）；设置里关了闪烁就不做
   * - recoil：fromGear 档起，砍中东西时骑士的图往反方向挪 cells 格、frames 帧（只改画面，不影响位置和判定）
   * - charge：长按 Shift 蓄力进度过 from 时骑士压低 cells 格（松手升档时弹回来，配合引擎声渐升、手柄渐强）
   * - duck：大事件（过热、精英、BOSS、自己受伤）时音乐压低到 mul 倍、sec 秒
   */
  juice: {
    victim: { hit: 3 * F, slashHoldAt: 3 * F, slashHold: 2 * F },
    killHold: { sec: 3 * F, maxPerFrame: 6 },
    impact: { sec: 1 * F, minGap: 0.5, color: 0x000000 },
    recoil: { fromGear: 3, cells: 1, frames: 2 },
    charge: { from: 0.35, cells: 1 },
    duck: { mul: 0.5, sec: 0.15 },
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
    /** 巨蛇破土那一下（2026-11-29）：整个世界顿 7 帧，让这一下有分量。假设 */
    burrow: 7 * F,
    /** 升档那一下整个世界顿 2 帧（换挡的「咔」），不受普通命中的冷却限制。假设 */
    upshift: 2 * F,
    /** 普通命中 / 击杀卡帧的冷却。实测 0.15 时割草约 1/3 的帧在卡，太碎，改 0.4 */
    cooldown: 0.4,
  },
  /**
   * 骑士死的那一段（2026-11-25 Jacky：「玩家在死亡的时候游戏不会立刻显示结束，而是播放一段玩家朝着死亡时的方向摔倒，
   * 然后在地上打几个滚，最后彻底咽气儿的动画之后再蹦出玩家死亡游戏结束的界面」）。秒都是世界时间（开头有一段慢镜头）。
   * - 顺着死的那一刻的行进方向往前扑、滑 slidePx 屏幕像素，slideSec 秒停住（先快后慢）；
   * - 有美术的倒地图（knight_px_death_<朝向>）就播图；没有就用现在这张图按 90° 一格格翻 rolls 圈（像素不会被转花），最后侧躺；
   * - breathAt 秒咽气：背包冒最后一口烟、引擎熄火的声音、身体变暗；endAt 秒弹结算。数都是假设
   */
  playerDeath: {
    slidePx: 150,
    slideSec: 0.9,
    rolls: 2,
    rollSec: 0.75,
    breathAt: 1.25,
    endAt: 2.3,
    puff: 14,
    tint: 0x555555,
    trauma: 0.6,
  },

  slowmo: {
    /**
     * 0.3 秒内杀够这么多只喊一声 MULTI KILL!，两次之间至少隔 multiKillCooldown 秒。
     * 原来同时给慢动作；2026-11-25 慢动作改成按「这一刀 / 这一炸杀了几只」分档（massKill）
     */
    multiKillCount: 10,
    multiKillWindow: 0.3,
    multiKillCooldown: 2.5,
    /**
     * 一刀 / 一炸杀很多只就慢一下（2026-11-25 Jacky：「当玩家一次斩击斩杀大量敌人，或者说一次爆炸击杀大量敌人的时候，
     * 这时候可以稍微给一个慢镜头的动作，这和打击感是一个道理」）。按这一下杀了几只取够得着的最高一档。
     * 门槛按实测定（t=380、开局刷 150、2–5 档各跑 12 秒）：一刀多半杀 1–4 只，九成在 8 只以下、最多 10 只；
     * 一次过热 6–40 只、油桶 2 只左右。所以刀要 8 只起，爆炸 8 / 18 / 32 只三档。过热、导弹冲刺、油桶都算爆炸。数都是假设
     */
    massKill: {
      // trauma：这一档同时震一下屏（2026-11-28 加：一刀 / 一炸杀一大片时原来只有慢动作没有震）
      slash: [
        { kills: 8, factor: 0.5, duration: 0.3, trauma: 0.4 },
        { kills: 11, factor: 0.38, duration: 0.45, trauma: 0.5 },
      ],
      blast: [
        { kills: 8, factor: 0.5, duration: 0.35, trauma: 0.45 },
        { kills: 18, factor: 0.38, duration: 0.5, trauma: 0.6 },
        { kills: 32, factor: 0.28, duration: 0.7, trauma: 0.75 },
      ],
    },
    eliteKill: { factor: 0.4, duration: 0.2 },
    /** 旋风斩（MODS.slash ①，每次升档都放）：短一点，不然升档一多就老在慢 */
    spinSlash: { factor: 0.35, duration: 0.22 },
    bossDeath: { factor: 0.15, duration: 1.2 },
    playerDeath: { factor: 0.35, duration: 1.1 },
    /** 后面这一段（占总时长）平滑加速回到正常，前面一直最慢 */
    returnFrac: 0.55,
    /** 两次慢动作之间至少隔这么久，免得玩家麻木；隔不够时只有更慢的一档能顶掉（BOSS 不受限） */
    cooldown: 1.5,
  },
  target: {
    /**
     * 受击闪白（2026-11-24「打击感」，调研 12 号笔记：被打中的怪整只变成纯白剪影，是像素游戏最常见的命中反馈）：
     * 我们不显示伤害数字，「这一刀打中了几只」只能靠白剪影的数量说。每刀离骑士最近的 whiteCount 只闪纯白，
     * 其余闪 dimFill（半亮的剪影），免得大群同时纯白闪逼近光敏安全线（每秒 3 次、约两成屏幕）；设置里关掉闪烁时全部用 dimFill。
     * 2 帧 → 3 帧。都是假设
     * 2026-11-29 打击感第三轮（Jacky：「攻击打在敌人身上的确认感有待提升」；逐帧看图 docs/看图/打击感_现状逐帧.jpg）：
     * 3 帧正好是刀光最亮的那 3 帧、又叠在同一处，白剪影和刀光糊成一片，刀光一散白闪也没了 → 6 帧，刀光散了怪还白着
     */
    flash: 6 * F,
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
    /**
     * 击退初速度 px/s；按 e^-8t 衰减，总位移约为它的 1/8。
     * 2026-11-29 打击感第三轮：90 比怪追骑士的速度大不了多少，挨刀后实测一点没退 → 280 试了只推开 14 像素（哥布林）→ 360，踉跄 0.12 → 0.16 秒；
     * 再乘怪的体重系数（ENEMIES 的 knockMul，没写的按 knockDefault），精英 × eliteKnock。规则 src/rules/feel.ts 的 hitPush
     */
    knockback: 360,
    knockDefault: 0.6,
    eliteKnock: 0.3,
    /** 挨刀踉跄：这么多秒 × 体重系数内不追骑士，只被击退推着走（冲锋中的野猪不停）。假设 */
    staggerSec: 0.16,
    /**
     * 命中音分材质（2026-11-29）：一刀按离骑士最近的那只算肉还是铁（ENEMIES 的 hitSound；没写的看血：黑油 = 铁，其余 = 肉），
     * 音效是音频会话出；没到之前照旧用 fallback
     */
    hitSfx: { flesh: 'sfx_hit_flesh', metal: 'sfx_hit_metal', fallback: 'sfx_hit' },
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
    /** 油桶、铁罐爆炸崩的火星（比过热的少） */
    propBlastSparks: 14,
  },
  hitmark: {
    /** 命中星是美漫效果，Jacky 2026-11-24 定了全游戏去掉美漫风格，关掉。命中反馈靠火花、卡帧、受击闪白和抖动 */
    enabled: false,
    life: 4 * F,
    /** 一次挥刀最多画几个命中星 */
    maxPerStrike: 6,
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
    colors: { goblin_wild: 0x6f9e2a, rivet_goblin: 0x6f9e2a, dummy: 0xd8b45a } as Record<string, number>,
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
  /**
   * 升档的特效（画法在 src/rules/burstRaster.ts 和 slashRaster.ts，2026-11-25 重做）。Jacky：「玩家升档和过热爆炸的特效重做。
   * 根据我们最新的这个特效的制作等级来重新制作，然后一定要炫酷」。和刀光同一个等级：按像素算、多个色阶、第一帧最大最亮、碎裂消失。
   * 两样：脚下一圈冲击环往外扩（外沿最亮，碎成几段弧再碎成点），背后喷一股火（白芯，越远越细）。档位越高越大、越白越红。
   * 升到最高档时多一圈更大的环，晚 3 帧出。颜色用刀光那五档。单位：美术像素 / 游戏帧。数都是假设
   */
  upshiftFx: {
    ring: {
      rBase: 26,
      rPerGear: 7,
      /** 上下压扁：贴在地上的一圈 */
      squash: 0.6,
      look: {
        frames: [
          { hold: 2, r: 0.32, w: 0.15, cool: -0.3, erode: 0 },
          { hold: 2, r: 0.58, w: 0.12, cool: -0.08, erode: 0 },
          { hold: 2, r: 0.77, w: 0.09, cool: 0.08, erode: 0.22 },
          { hold: 2, r: 0.9, w: 0.07, cool: 0.22, erode: 0.45 },
          { hold: 3, r: 1, w: 0.05, cool: 0.38, erode: 0.66 },
        ],
        bands: [0.22, 0.45, 0.68, 0.9] as readonly number[],
        arcs: 7,
        jag: 0.03,
      },
    },
    /** 最高档多出来的那一圈：半径 × scale，晚 delay 个游戏帧 */
    top: { scale: 1.45, delay: 3 },
    /** 往身后崩的火星：base + perGear × 档位 颗 */
    sparks: { base: 4, perGear: 3 },
    /** 背后喷的火：离身体 start 开始，长 lenBase + lenPerGear × 档位，最宽 widthBase + widthPerGear × 档位（都是美术像素） */
    jet: {
      /** 从脚底往上抬多少美术像素（滑轮的高度） */
      lift: 3,
      start: 5,
      lenBase: 16,
      lenPerGear: 7,
      widthBase: 6,
      widthPerGear: 1.5,
      look: {
        frames: [
          { hold: 2, u0: 0, u1: 1, w: 1, cool: -0.3, erode: 0 },
          { hold: 2, u0: 0.04, u1: 1, w: 0.85, cool: -0.08, erode: 0.12 },
          { hold: 2, u0: 0.25, u1: 1, w: 0.7, cool: 0.12, erode: 0.38 },
          { hold: 2, u0: 0.5, u1: 1, w: 0.5, cool: 0.28, erode: 0.62 },
        ],
        bands: [0.22, 0.45, 0.68, 0.9] as readonly number[],
        tailCool: -0.2,
        minHot: 1,
        peakAt: 0.3,
        teeth: 7,
        teethDepth: 0.25,
        teethGrow: 0.3,
        bandJitter: 0.12,
        streaks: 3,
        streakThick: 1.5,
        shardCell: 2.5,
        blockMix: 0.35,
        erodeMaxTone: 3,
      },
    },
  },
  /**
   * 过热爆炸的特效（画法在 src/rules/burstRaster.ts，2026-11-25 重做，同上）。分几层，同时出：
   * - 火球：第 1 帧一整块浅色实心圆（最大最亮），第 2 帧同样大小的深色实心圆，然后一团团圆的火球长出来、往上飘、
   *   从白变黄变橙变红、外面一圈暗烟，越来越碎，最后剩几点；
   * - 冲击环：晚 2 帧从中间扩到爆炸的伤害半径（玩家看得出炸到多远），外沿白、往里变红，碎成弧再碎成点；
   * - 地上一块焦黑的痕迹，上面散着一颗颗灭掉的余烬，几秒后一块块消失。
   * 关掉闪烁时不画第 1、2 帧的实心圆（设置里的「闪烁」）。半径按爆炸伤害半径算；单位：美术像素 / 游戏帧。数都是假设
   */
  /** 导弹冲刺路上的样子（玩法数值在 balance.ts 的 MISSILE）：每 jetEverySec 秒往身后喷一股火（长、宽是美术像素）、崩几颗火星。假设 */
  missileFx: { jetEverySec: 0.05, jetLen: 46, jetWidth: 14, sparks: 2 },
  /**
   * 零档射击每一发的像素特效（2026-11-30 Jacky：「子弹打到这个人身上的时候，它这个特效还是不够。再加一点子弹射击的这个特效」）。
   * 原来只有：一道突刺光 + 命中火花 + 枪口两颗火星 + 怪闪白、被击退。现在加：
   * - impact：命中点一团小火球（和过热爆炸同一种画法，半径 r 个美术像素）：第 1 帧白色实心，再长成火、变冷、碎掉；
   * - ring：命中点一圈小冲击环，晚 1 帧出，扩到 r；
   * - muzzle：枪口一团更小的火（枪口火光），2 帧亮；
   * - spall：命中点往回（朝骑士那边）崩几颗火星，spallDeg 度的扇形里（金属怪多 metalExtra 颗）。
   * 每秒最多 50 发，都是很小的格子图，开销小。设置里关了闪烁就不画白色实心那一帧。数都是假设
   * （第一版命中火球 5、环 9、枪口 3.5 格，实测在怪身上只有一小点，调大到 7 / 13 / 5）
   */
  shotFx: {
    impact: {
      r: 7,
      look: {
        frames: [
          { hold: 2, kind: 'flash' as const, grow: 1, rise: 0, cool: 0, erode: 0 },
          { hold: 2, kind: 'fire' as const, grow: 0.8, rise: 0, cool: -0.3, erode: 0 },
          { hold: 2, kind: 'fire' as const, grow: 1, rise: 0.04, cool: -0.05, erode: 0.08 },
          { hold: 2, kind: 'fire' as const, grow: 1, rise: 0.1, cool: 0.25, erode: 0.3 },
          { hold: 3, kind: 'fire' as const, grow: 0.92, rise: 0.16, cool: 0.5, erode: 0.55 },
        ],
        bands: [0.16, 0.3, 0.44, 0.58, 0.7, 0.86, 1.0] as readonly number[],
        puffs: 4,
        spread: 0.42,
        puffR: [0.3, 0.5] as [number, number],
        core: 0.62,
        jag: 0.2,
        flashR: 0.8,
        coreMix: 0.6,
        coreReach: 0.85,
      },
    },
    ring: {
      r: 13,
      delay: 1,
      look: {
        frames: [
          { hold: 1, r: 0.45, w: 0.3, cool: -0.3, erode: 0 },
          { hold: 2, r: 0.72, w: 0.2, cool: 0, erode: 0.05 },
          { hold: 2, r: 1, w: 0.13, cool: 0.3, erode: 0.45 },
        ],
        bands: [0.22, 0.45, 0.68, 0.9] as readonly number[],
        arcs: 5,
        jag: 0.05,
      },
    },
    muzzle: {
      r: 5,
      /** 枪口离骑士（脚底往上 FEEL.slash.liftPx）多远，屏幕像素 */
      fwd: 14,
      look: {
        frames: [
          { hold: 2, kind: 'flash' as const, grow: 1, rise: 0, cool: 0, erode: 0 },
          { hold: 2, kind: 'fire' as const, grow: 1, rise: 0, cool: -0.1, erode: 0.1 },
          { hold: 2, kind: 'fire' as const, grow: 0.9, rise: 0.08, cool: 0.35, erode: 0.5 },
        ],
        bands: [0.16, 0.3, 0.44, 0.58, 0.7, 0.86, 1.0] as readonly number[],
        puffs: 3,
        spread: 0.4,
        puffR: [0.3, 0.5] as [number, number],
        core: 0.65,
        jag: 0.2,
        flashR: 0.85,
        coreMix: 0.6,
        coreReach: 0.85,
      },
    },
    spall: 3,
    metalExtra: 2,
    spallDeg: 50,
    /** 色板和过热爆炸一样：5 级火（白 → 暗红）+ 2 级烟 + 深色 */
    tones: [0xffffff, 0xffe6a0, 0xffb040, 0xf0601e, 0xa82814, 0x4a3a34, 0x2c2220, 0x140a08] as readonly number[],
  },
  overheatFx: {
    /** 往四面八方崩的火星颗数 */
    sparks: 40,
    blast: {
      /** 火球最大半径 = 伤害半径 × rMul；中心从脚底往上抬 lift 个美术像素（骑士身体中间） */
      rMul: 0.56,
      lift: 10,
      look: {
        frames: [
          { hold: 3, kind: 'flash' as const, grow: 1, rise: 0, cool: 0, erode: 0 },
          { hold: 2, kind: 'dark' as const, grow: 1, rise: 0, cool: 0, erode: 0 },
          { hold: 3, kind: 'fire' as const, grow: 0.62, rise: 0, cool: -0.32, erode: 0 },
          { hold: 3, kind: 'fire' as const, grow: 0.82, rise: 0.02, cool: -0.16, erode: 0 },
          { hold: 3, kind: 'fire' as const, grow: 0.96, rise: 0.05, cool: -0.02, erode: 0 },
          { hold: 3, kind: 'fire' as const, grow: 1, rise: 0.09, cool: 0.1, erode: 0.08 },
          { hold: 3, kind: 'fire' as const, grow: 1, rise: 0.13, cool: 0.22, erode: 0.18 },
          { hold: 4, kind: 'fire' as const, grow: 0.98, rise: 0.17, cool: 0.34, erode: 0.3 },
          { hold: 4, kind: 'fire' as const, grow: 0.95, rise: 0.21, cool: 0.46, erode: 0.42 },
          { hold: 5, kind: 'fire' as const, grow: 0.92, rise: 0.25, cool: 0.58, erode: 0.55 },
          { hold: 6, kind: 'fire' as const, grow: 0.88, rise: 0.29, cool: 0.7, erode: 0.68 },
          { hold: 8, kind: 'fire' as const, grow: 0.84, rise: 0.33, cool: 0.8, erode: 0.8 },
        ],
        /** 前 5 段是火，后 2 段是烟 */
        bands: [0.16, 0.3, 0.44, 0.58, 0.7, 0.86, 1.0] as readonly number[],
        puffs: 8,
        spread: 0.46,
        puffR: [0.26, 0.42] as [number, number],
        core: 0.55,
        jag: 0.14,
        flashR: 0.7,
        coreMix: 0.6,
        coreReach: 0.85,
      },
      /** 色板：5 级火（白 → 暗红）+ 2 级烟 + 第 2 帧的深色实心 */
      tones: [0xffffff, 0xffe6a0, 0xffb040, 0xf0601e, 0xa82814, 0x4a3a34, 0x2c2220, 0x140a08] as readonly number[],
    },
    ring: {
      delay: 2,
      look: {
        frames: [
          { hold: 2, r: 0.3, w: 0.16, cool: -0.3, erode: 0 },
          { hold: 2, r: 0.5, w: 0.12, cool: -0.15, erode: 0 },
          { hold: 2, r: 0.66, w: 0.09, cool: 0, erode: 0.12 },
          { hold: 3, r: 0.8, w: 0.07, cool: 0.12, erode: 0.3 },
          { hold: 3, r: 0.91, w: 0.05, cool: 0.26, erode: 0.5 },
          { hold: 4, r: 1, w: 0.04, cool: 0.42, erode: 0.7 },
        ],
        bands: [0.22, 0.45, 0.68, 0.9] as readonly number[],
        arcs: 11,
        jag: 0.02,
      },
      tones: [0xffffff, 0xffe6a0, 0xffb040, 0xf0601e, 0xa82814] as readonly number[],
    },
    /**
     * 爆炸坑（rules/groundMarks.ts 的 craterRuns；2026-11-25 Jacky：「这个坑里面可以多做点细节……让每次炸出来的坑都不太一样……
     * 随机的这种纹理的堆叠」，原来的三圈平涂像大色块）。每次的轮廓瓣数、拉伸、裂缝数和走向、焦黑条纹、碎块都按种子随机；
     * 色阶之间用抖点过渡。sec 留多久、最后 fadeSec 秒一块块消失；glow：坑里的裂缝先发红 sec 秒、从外往里一截截灭。数都是假设
     */
    scorch: {
      rMul: 0.42,
      sec: 7,
      fadeSec: 1.6,
      look: {
        lobes: [3, 6] as [number, number],
        lobeAmp: 0.13,
        stretch: [1, 1.3] as [number, number],
        bowl: 0.36,
        rim: 0.72,
        cracks: [4, 8] as [number, number],
        crackLen: [0.7, 1.3] as [number, number],
        rays: 9,
        rayReach: 1.5,
        rubble: 0.55,
        rockCell: 4.5,
        ash: 0.035,
        dither: 1,
        tones: 6,
      },
      /** 从最暗到最亮：焦黑 → 炭 → 焦褐 → 灰土 → 碎石 → 碎石亮面 */
      tones: [0x0b0807, 0x161009, 0x241912, 0x33271d, 0x4a3c2f, 0x645444] as readonly number[],
      glow: { sec: 1.8, tones: [0xffa040, 0xa82814] as readonly number[] },
    },
    embers: {
      count: 54,
      rMul: 0.5,
      sec: 3.8,
      tones: [0xffb040, 0xa82814] as readonly number[],
    },
  },
  /**
   * 烧着的地（过热的「烧地」升级、油桶爆炸烧地）：一条条火舌往上舔（rules/burstRaster.ts 的 groundFireRuns）。
   * 原来是一个半透明的圆在闪，2026-11-25 跟着爆炸一起改成按像素画。每秒换 stepsPerSec 张新画；最后 fadeSec 秒火势减弱
   */
  groundFire: {
    stepsPerSec: 12,
    fadeSec: 0.8,
    /** 这片地自己的光：半径 = 火的半径 × radiusMul */
    light: { radiusMul: 1.6, intensity: 0.55 },
    look: { perArea: 260, width: 5, height: 16, sway: 4, bands: [0.18, 0.42, 0.7, 1.01] as readonly number[], squash: 1, embers: 0.05 },
    tones: [0xfff2c8, 0xffc050, 0xf0701e, 0xa83016] as readonly number[],
  },
  /**
   * 降档时脚跟喷出的散热蒸汽（rules/steamPuff.ts；2026-11-29 Jacky：原来「还是非常规矩的圆形，非常的不美观。按照我们现有的美术标准……重新做一遍」）。
   * 和落地扬土同一套逐像素画法：一串主烟团各长几个小鼓包（菜花云）、每个鼓包左上亮右下暗、四档冷白灰，往身后喷、往上飘，散的时候鼓包一个个缩没（不淡出）。
   * r = 基准半径（美术像素）；画在角色下面、地面上面（被光照压暗）。帧、大小、颜色都是假设
   */
  downshiftSteam: {
    r: 7,
    look: {
      frames: [
        { hold: 2, grow: 0.45, drift: 0.25, rise: 0, erode: 0 },
        { hold: 3, grow: 0.7, drift: 0.5, rise: 0.15, erode: 0 },
        { hold: 4, grow: 0.88, drift: 0.72, rise: 0.35, erode: 0 },
        { hold: 5, grow: 1, drift: 0.88, rise: 0.6, erode: 0.08 },
        { hold: 5, grow: 1.08, drift: 1, rise: 0.85, erode: 0.2 },
        { hold: 6, grow: 1.14, drift: 1.08, rise: 1.1, erode: 0.38 },
        { hold: 6, grow: 1.18, drift: 1.14, rise: 1.35, erode: 0.58 },
        { hold: 6, grow: 1.21, drift: 1.18, rise: 1.6, erode: 0.78 },
        { hold: 6, grow: 1.23, drift: 1.21, rise: 1.85, erode: 0.95 },
      ],
      puffs: 5,
      bumps: 3,
      len: 3.2,
      squash: 0.6,
      round: 0.9,
      wobble: 0.08,
      bands: [0.3, 0.5, 0.68, 1.01] as readonly number[],
    },
    tones: [0xeef1f3, 0xc8ced5, 0x949eaa, 0x5f6875] as readonly number[],
  },
  /**
   * 被炸飞的怪落地扬起的土（rules/groundMarks.ts 的 dustRuns）：半径 = 这只怪的半径 × rMul（换成美术像素）。
   * 画在角色下面、地面上面（被光照压暗，像地上的土，不发光）。帧和色阶都是假设
   */
  landDust: {
    rMul: 1.9,
    look: {
      frames: [
        { hold: 3, grow: 0.6, rise: 0, erode: 0 },
        { hold: 4, grow: 0.85, rise: 0.1, erode: 0 },
        { hold: 5, grow: 1, rise: 0.2, erode: 0.25 },
        { hold: 6, grow: 1.1, rise: 0.3, erode: 0.5 },
        { hold: 7, grow: 1.18, rise: 0.38, erode: 0.78 },
      ],
      puffs: 4,
      spread: 0.7,
      squash: 0.6,
      lead: 0.35,
      bands: [0.42, 0.68, 1.01] as readonly number[],
    },
    tones: [0xb3a184, 0x857559, 0x55493a] as readonly number[],
  },
  /**
   * 旋风斩的刀光（2026-11-27 Jacky：「刀光的特效要重做，要比普通攻击的频率更快，范围更大，并且形状也要不一样，并且伴有大量的特效，
   * 而且最好是在斩击的时候加一点慢动作」）。和普通刀光同一套按像素算的画法（rules/slashRaster.ts），区别：
   * - 形状：一整圈（半张角 180°），刀头最粗、拖一条长尾巴绕满一圈；外圈一道、里圈 innerR 倍半径再一道反着转（细一些，innerW）；
   * - 甩：从刀头开始一段段甩满一整圈（普通刀光一出来就是整道月牙），整圈发白亮一下再撕碎；
   *   按真实时间播，慢动作时世界慢下来、刀光照样快，反差更大；
   * - 特效：冲击环、往外崩的火星、圈上一圈火花、震屏、吹开雾、灯光一亮（整屏白闪试过，盖住了刀光的形状，去掉了）。
   * widthMul：外圈最粗处 = 半径 × widthMul。数是假设
   */
  spin: {
    widthMul: 0.3,
    innerR: 0.62,
    innerW: 0.65,
    look: {
      // 2026-11-27 Jacky：「旋风斩太快了……根本看不清」→ 放慢：原来 3 个游戏帧甩满一圈、一共 9 帧（0.15 秒），
      // 现在 8 帧甩满（每 2 帧多甩四分之一圈）、整圈亮 4 帧、再 10 帧撕碎，一共 22 帧（约 0.37 秒）
      frames: [
        { hold: 2, u0: 0, u1: 0.25, w: 1, cool: -0.3, erode: 0 },
        { hold: 2, u0: 0, u1: 0.5, w: 1, cool: -0.28, erode: 0 },
        { hold: 2, u0: 0, u1: 0.75, w: 1, cool: -0.26, erode: 0 },
        { hold: 2, u0: 0, u1: 1, w: 1.05, cool: -0.32, erode: 0 },
        { hold: 2, u0: 0.03, u1: 1, w: 1.03, cool: -0.14, erode: 0 },
        { hold: 2, u0: 0.08, u1: 1, w: 1, cool: 0, erode: 0.18 },
        { hold: 2, u0: 0.2, u1: 1, w: 0.92, cool: 0.12, erode: 0.36 },
        { hold: 3, u0: 0.38, u1: 1, w: 0.82, cool: 0.24, erode: 0.54 },
        { hold: 3, u0: 0.6, u1: 1, w: 0.68, cool: 0.36, erode: 0.72 },
      ],
      /** 刀头偏后：最粗处在露出那段的 85%，前面一小截收尖，后面拖长尾 */
      peakAt: 0.85,
      teeth: 34,
    },
    /**
     * 颜色按升到的档位（2026-11-27 Jacky：连着升档「感觉就是都是一个颜色……一级的比较偏白色，然后越往上面越红，甚至四档升五档时候红的发黑」；
     * 原来借普通刀光那套色，五档都是白芯，看不出区别）。每档 5 个色阶，从刀锋（最热）到尾巴；冲击环也用同一套。
     * 1 档白银、2 档淡金、3 档橙、4 档红、5 档红到发黑（刀锋留一条红，不然暗地面上看不见）。
     * 第一版 4 档刀锋是粉橙、5 档刀锋亮红：刀光最亮那一帧大半是前两个色阶，看着还是亮红，不黑——前两个色阶往暗里压了
     */
    tones: [
      [0xffffff, 0xf4f1ea, 0xd8d2c6, 0xaea698, 0x7c7468],
      [0xffffff, 0xfff0c4, 0xffd27a, 0xe0a048, 0x9a6228],
      [0xfff0cc, 0xffb456, 0xf6782a, 0xc8461a, 0x7a2210],
      [0xff7448, 0xe8301e, 0xb01810, 0x700c08, 0x3a0404],
      [0xd82a1e, 0x8c0c0c, 0x520606, 0x2a0303, 0x120101],
    ] as readonly (readonly number[])[],
    /**
     * 第二版（2026-11-27 Jacky：「不够细节有几个原因，一个就是没有细碎的这种特效，粒子特效……第二点……太粗了。
     * 第三点……颜色分的还是太简单……加入更多的颜色，然后更杂乱一点」，先改一档看）。按升到的档位各一套，有的档用新画法
     * （刀：rules/spinRaster.ts；粒子：game/spinFx.ts），没有的档还用上面的老画法。先做了 3 档，Jacky 点头后五档都做了，每档不一样：
     * 1 档两道银白细风刃（风线最多）、2 档两道金刀带金粉闪点、3 档三道橙刀、4 档四道红刀排成螺旋（火舌锯齿）、5 档五道血红到发黑的刀加黑烟；
     * 刀越多、越粗、转得越快、火星越多。
     * - blades 几道细月牙，每道半张角 halfDeg、粗细 = 半径 × widthMul，半径从 rMin × R 到 R 一道道错开（漩涡）；
     *   每帧整体转 rotDeg[帧]（累计度数）；look 是刀的逐帧画法（同普通刀光那套字段，没写的用普通刀光的）；
     * - palette 色板从最亮到最暗，级数 = 4 × scatter.split + 1；scatter：每个格子在相邻两级之间按噪声抖开，jitter 的格子再跳一级，sparkle 的格子变成闪点；
     * - streaks 风线：每帧几条 1 像素细弧，半径占比、长度（弧度）、用色板第几到第几级；
     * - particles 粒子（见 game/spinFx.ts 的 SpinParticleSpec）。数都是假设
     */
    variants: {
      // 1 档「清风」：两道最细的银白风刃，风线最多，火星少而淡，干净利落；转得最慢
      1: {
        blades: 2,
        halfDeg: 58,
        widthMul: 0.08,
        rMin: 0.72,
        rotDeg: [0, 30, 60, 90, 120, 150, 180, 212, 245, 270, 290],
        look: { frames: SPIN_FRAMES, peakAt: 0.72, teeth: 10, teethDepth: 0.18, minHot: 1 },
        scatter: { split: 2, jitter: 0.1, sparkle: 0.015 },
        palette: [0xffffff, 0xf6f7fa, 0xe4e7ee, 0xc9ced8, 0xa9b0be, 0x8890a2, 0x687184, 0x4a5164, 0x2c3140] as readonly number[],
        streaks: { perFrame: 11, rMin: 0.3, rMax: 1.06, span: [0.3, 0.85] as [number, number], tone: [1, 4] as [number, number] },
        particles: {
          perFrame: 0.8,
          speed: [25, 70] as [number, number],
          outward: 0.3,
          drag: 3.2,
          life: [0.15, 0.4] as [number, number],
          startTone: [0, 2] as [number, number],
          twinkles: 0.5,
          twinkleLife: 0.07,
          twinkleTone: [0, 1] as [number, number],
        },
      },
      // 2 档「金」：两道淡金刀，刀身闪点多、漩涡里金色亮点一闪一闪（像金粉）
      2: {
        blades: 2,
        halfDeg: 60,
        widthMul: 0.1,
        rMin: 0.66,
        rotDeg: [0, 35, 70, 105, 140, 175, 210, 248, 288, 315, 340],
        look: { frames: SPIN_FRAMES, peakAt: 0.72, teeth: 12, teethDepth: 0.24, minHot: 1 },
        scatter: { split: 2, jitter: 0.14, sparkle: 0.05 },
        palette: [0xffffff, 0xfffbe0, 0xfff0a8, 0xffdc6c, 0xf2bc3c, 0xd6962a, 0xa86e1e, 0x744816, 0x40260c] as readonly number[],
        streaks: { perFrame: 6, rMin: 0.35, rMax: 1.04, span: [0.25, 0.7] as [number, number], tone: [1, 5] as [number, number] },
        particles: {
          perFrame: 1.1,
          speed: [30, 85] as [number, number],
          outward: 0.35,
          drag: 3,
          life: [0.18, 0.48] as [number, number],
          startTone: [0, 3] as [number, number],
          twinkles: 2.4,
          twinkleLife: 0.1,
          twinkleTone: [0, 2] as [number, number],
        },
      },
      // 3 档「火」：三道橙刀（第一版，Jacky 看过点头）
      3: {
        blades: 3,
        halfDeg: 62,
        widthMul: 0.11,
        rMin: 0.6,
        rotDeg: [0, 40, 80, 120, 160, 200, 240, 285, 330, 360, 385],
        look: { frames: SPIN_FRAMES, peakAt: 0.72, teeth: 14, teethDepth: 0.3, minHot: 1 },
        scatter: { split: 2, jitter: 0.16, sparkle: 0.025 },
        palette: [0xffffff, 0xfff2c4, 0xffd878, 0xffb040, 0xff8a26, 0xf0601c, 0xc83c16, 0x8a2410, 0x4a1208] as readonly number[],
        streaks: { perFrame: 7, rMin: 0.35, rMax: 1.04, span: [0.25, 0.7] as [number, number], tone: [2, 6] as [number, number] },
        particles: {
          perFrame: 1.4,
          speed: [30, 95] as [number, number],
          outward: 0.35,
          drag: 3,
          life: [0.18, 0.5] as [number, number],
          startTone: [0, 3] as [number, number],
          twinkles: 0.8,
          twinkleLife: 0.08,
          twinkleTone: [1, 3] as [number, number],
        },
      },
      // 4 档「烈焰」：四道红刀排成螺旋（半径拉得更开），内缘锯齿加深像火舌，火星更多更远
      4: {
        blades: 4,
        halfDeg: 56,
        widthMul: 0.12,
        rMin: 0.5,
        rotDeg: [0, 45, 90, 135, 180, 225, 270, 318, 368, 400, 430],
        look: { frames: SPIN_FRAMES, peakAt: 0.7, teeth: 16, teethDepth: 0.42, minHot: 1 },
        scatter: { split: 2, jitter: 0.2, sparkle: 0.02 },
        palette: [0xfff0d8, 0xffc08a, 0xff8a52, 0xff5a34, 0xe8341e, 0xb81e14, 0x82120c, 0x4e0a08, 0x260404] as readonly number[],
        streaks: { perFrame: 8, rMin: 0.3, rMax: 1.05, span: [0.25, 0.75] as [number, number], tone: [2, 6] as [number, number] },
        particles: {
          perFrame: 1.9,
          speed: [40, 120] as [number, number],
          outward: 0.45,
          drag: 2.8,
          life: [0.2, 0.55] as [number, number],
          startTone: [0, 3] as [number, number],
          twinkles: 0.8,
          twinkleLife: 0.08,
          twinkleTone: [1, 3] as [number, number],
        },
      },
      // 5 档「血红黑」：五道深红到发黑的刀，转得最快、最乱；红火星最多，刀尾冒黑烟
      5: {
        blades: 5,
        halfDeg: 50,
        widthMul: 0.13,
        rMin: 0.42,
        rotDeg: [0, 52, 104, 156, 208, 260, 312, 368, 425, 460, 490],
        look: { frames: SPIN_FRAMES, peakAt: 0.7, teeth: 18, teethDepth: 0.38, minHot: 1 },
        scatter: { split: 2, jitter: 0.24, sparkle: 0.012 },
        palette: [0xff6a52, 0xe83a2a, 0xb81c18, 0x8a0e10, 0x600808, 0x3e0506, 0x260304, 0x140102, 0x080000] as readonly number[],
        streaks: { perFrame: 9, rMin: 0.3, rMax: 1.06, span: [0.25, 0.8] as [number, number], tone: [2, 7] as [number, number] },
        particles: {
          perFrame: 2.3,
          speed: [45, 140] as [number, number],
          outward: 0.5,
          drag: 2.6,
          life: [0.22, 0.6] as [number, number],
          startTone: [0, 3] as [number, number],
          twinkles: 0.6,
          twinkleLife: 0.08,
          twinkleTone: [0, 2] as [number, number],
          smoke: { perFrame: 0.9, life: [0.4, 0.8] as [number, number], rise: 18, tone: [5, 8] as [number, number], size: 2 },
        },
      },
    } as Record<number, SpinVariant>,
    /** 圈上一圈火花：几颗、往外飞；往外崩的火星：几颗（+ 每档几颗） */
    ringSparks: 28,
    burst: 26,
    burstPerGear: 6,
  },
  slash: {
    /** 弧形刀光的半径 = 判定半径 × radiusMul；最粗处 = 半径 × widthMul */
    radiusMul: 1,
    widthMul: 0.42,
    /** 刀光画在骑士身体的高度（判定还是按脚底算）：离脚底往上多少屏幕像素。原来画在脚底，矛像是从脚下戳出去的 */
    liftPx: 26,
    /** 突刺：从骑士身前 startPx 开始；最宽处（屏幕像素） */
    thrustStartPx: 26,
    thrustWidth: [34, 40] as [number, number],
    /** 5 档的冲击波：比突刺细长 */
    waveWidth: 18,
    /**
     * 画法（规则在 src/rules/slashRaster.ts，按美术像素一格格算）。2026-11-25 重做，Jacky：原来「留在屏幕上的时间太久」「像一个色块铺在屏幕上」。
     * 每帧：hold 停几个游戏帧、[u0, u1] 露出哪一段（0 起手，1 挥完）、w 粗细、cool 整体变冷多少、erode 被吃掉多少。
     * cool 是负数 = 整体更热（白的那一条更宽）。
     * 现在一共 5 个游戏帧（0.083 秒，原来 0.17 秒）：第 1 帧就是整道月牙、发白（最大最亮）→ 1 帧整道月牙、正常色 → 3 帧撕成细条散掉。
     * 依据（2026-11-25 拆解，笔记在 _reference/）：Hyper Light Drifter 的刀光只有 3 张画，第一张就最大，之后面积掉到 15–45%、1–13%，靠变细消失，不淡出；
     * Children of Morta 是 5 张画：实心月牙 → 裂开 → 只剩轮廓线 → 碎点，同样没有起手、没有渐隐。
     * 两家都没有「先出一条细线」这一步，所以原来的起手白线去掉了。数是假设，Jacky 看了定
     */
    look: {
      frames: [
        { hold: 1, u0: 0, u1: 1, w: 1, cool: -0.22, erode: 0 },
        { hold: 1, u0: 0.04, u1: 1, w: 1, cool: 0, erode: 0 },
        { hold: 1, u0: 0.15, u1: 1, w: 0.95, cool: 0.08, erode: 0.34 },
        { hold: 1, u0: 0.4, u1: 1, w: 0.85, cool: 0.2, erode: 0.52 },
        { hold: 1, u0: 0.62, u1: 1, w: 0.7, cool: 0.34, erode: 0.68 },
      ],
      /** 5 个色阶：离刀锋 26% 以内最热（近白），然后一级级变冷 */
      bands: [0.26, 0.5, 0.76, 0.93] as readonly number[],
      tailCool: 0.42,
      minHot: 1.2,
      peakAt: 0.7,
      teeth: 9,
      teethDepth: 0.22,
      teethGrow: 0.3,
      bandJitter: 0.1,
      streaks: 3.5,
      streakThick: 1.7,
      shardCell: 3.2,
      blockMix: 0.3,
      erodeMaxTone: 3,
    },
    /** 刀光开始碎的那一帧崩火星：base + 每档 perGear 颗，从刀头那一段（from–1）崩出来，速度（屏幕像素 / 秒）、寿命、张角、大小。假设 */
    embers: { base: 3, perGear: 1, from: 0.45, speed: [90, 300] as [number, number], lifeMs: [110, 240] as [number, number], spreadDeg: 22, scale: 0.6 },
    /** 最亮的那几帧刀光跟着骑士走（高档时骑士 0.1 秒能跑出 40 多像素，刀光留在原地会掉到身后）；之后的碎片留在原地散掉 */
    followFrames: 2,
    /** 每档的 5 个色阶，从最热到最冷：档位越高越白、越红 */
    tones: [
      [0xffffff, 0xffeaa4, 0xf4b446, 0xc07a24, 0x6a3c14],
      [0xffffff, 0xffe290, 0xf6a238, 0xc0621e, 0x66300f],
      [0xffffff, 0xffd878, 0xf8882c, 0xbe481a, 0x5e200c],
      [0xffffff, 0xffca68, 0xf66a28, 0xb83018, 0x56160a],
      [0xffffff, 0xffbc5c, 0xee4c1e, 0xae2014, 0x4e0e08],
    ] as readonly (readonly number[])[],
    /** 冲击波的色阶（热量色那一路） */
    waveTones: [0xffffff, 0xffe6a8, 0xffb238, 0xc8741c, 0x6a3410] as readonly number[],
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
  /**
   * 骑士贴图倾斜（2026-11-30 Jacky：「按照人物目前行进的角度，去稍微倾斜一下这个人物的贴图，然后加上一点那种人物在转向时重心偏移的那种感觉。
   * 这样的话，不需要做任何新的图片，就可以增加更多的这个动感」；规则 rules/lean.ts）。以脚底为轴转贴图，只改画面，网址 ?nolean 关掉对比。
   * - forward：最高档往前倾多少（弧度；朝东往右倾、朝西往左倾，按档位比例缩，朝南北直跑不倾）；
   * - perRad：转弯往弯心倒，每 1 弧度 / 秒的转向倒多少（再乘速度比例，至少 turnFloor），限在 turnMax 以内；总共不超过 max；
   * - omega、zeta：弹簧，omega 越大跟得越快，zeta < 1 会冲过头再回来（转完弯身子晃一下回正，重心偏移的感觉）。数都是假设
   */
  lean: {
    enabled: true,
    forward: (4 * Math.PI) / 180,
    perRad: 0.035,
    turnFloor: 0.3,
    turnMax: (10 * Math.PI) / 180,
    max: (12 * Math.PI) / 180,
    omega: 14,
    zeta: 0.55,
  },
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
    /**
     * 背包核心的位置（蒸汽、火花从这里冒）：离脚底往上多高、往身后多远。往下跑（面朝镜头）时背包在身后被挡住，sin(朝向) 超过 hideFacingDown 算看不见。
     * 原来这里还画一颗跟热量变色的小方块，2026-11-27 Jacky 嫌不好看，删了
     */
    core: { lift: -50, back: 9, hideFacingDown: 0.45 },
    /** 热量到 fromHeat 开始从背包冒蒸汽，每秒团数随热量从 perSecMin 涨到 perSecMax；锁档时每秒 lockedPerSec 团 */
    steam: { fromHeat: 0.55, perSecMin: 3, perSecMax: 14, lockedPerSec: 18 },
    /** 过热预警（热量 ≥ HEAT.warnAt）：核心闪白、背包往外崩火花 */
    warn: { blinkHz: 8, sparksPerSec: 16 },
    /** 按住 Shift 蓄力时脚跟火焰变旺：喷射量和速度最多加这么多倍 */
    holdFlameBoost: 1.2,
    /** 锁档解除（又能换挡了）：背包崩一圈火花 */
    readySparks: 16,
  },
  /**
   * 滑轮身后的火带（规则在 src/rules/skateTrail.ts，2026-11-25 重做）。Jacky：脚下火花要随档位变——
   * 低档「只在地上留下一点点的痕迹，然后慢慢消失」，高档「更长、更劲爆的痕迹」。
   * 每档：fireSec 烧多久（× 这一档的速度 = 火带多长）、width 最粗处直径（美术像素）、tongues 火舌多不多、
   * emberSec 地上的余烬留多久、emberDensity 余烬多密。数都是假设，Jacky 看了定。
   * 按现在的速度算，火带长度约为：1 档 12、2 档 29、3 档 62、4 档 115、5 档 194 屏幕像素
   */
  trail: {
    gears: [
      { fireSec: 0.08, width: 2, tongues: 0, emberSec: 1.1, emberDensity: 0.3 },
      { fireSec: 0.14, width: 3, tongues: 0.2, emberSec: 1.5, emberDensity: 0.34 },
      { fireSec: 0.22, width: 4, tongues: 0.45, emberSec: 2, emberDensity: 0.38 },
      { fireSec: 0.32, width: 5, tongues: 0.7, emberSec: 2.6, emberDensity: 0.42 },
      { fireSec: 0.44, width: 6, tongues: 1, emberSec: 3.2, emberDensity: 0.46 },
    ],
    /** 边缘每秒跳几次、跳多大 */
    flickerHz: 20,
    flicker: 0.28,
    /** 从里到外 4 级各占多粗：刚喷出来时白芯占 4 成；烧到头时只剩最外两级（负数 = 没烧到头就已经没了：白芯只在前三分之一，黄到七成） */
    coreStart: [0.4, 0.62, 0.84, 1] as readonly number[],
    coreEnd: [-0.5, -0.1, 0.4, 0.9] as readonly number[],
    breakFrom: 0.55,
    breakMax: 0.75,
    tongueRise: 3,
    /** 火带上的灯：每隔几个点一盏（1 点 = 1 个美术像素），半径 = base + perGear × 档位（屏幕像素），亮度 × 还剩多少火 */
    light: { everyPts: 22, base: 34, perGear: 8, intensity: 0.5, fromGear: 2 },
  },
  /** 滑轮崩出来的火星（粒子）：比火带少得多，是点缀 */
  flame: {
    /** 两只脚的喷口：离脚底锚点往后多远、左右分开多远、往上抬多高（这一帧没有靴底数据时用，比如 ?oldknight 的旧图） */
    back: 8,
    side: 7,
    lift: -4,
    /**
     * 有靴底数据（src/data/knightBoots.ts，tools/art/px_knight_boots.py 估的）时：火从两只靴底冒
     * （2026-11-30 Jacky：「让骑士脚下的火花的痕迹从它的鞋上冒出，而不是在永远固定位置出现」）。
     * bootBack：从靴底再往身后挪几像素（喷口在鞋跟）；bootLift：往上抬几像素（负 = 往上）；
     * bootEase：靴子位置每秒往这一帧的位置靠多快（换帧时不一格格跳）；两只脚估到同一点上（贴地甩尾两条腿叠着）时左右各让开 bootSplit 像素。数是假设
     */
    bootBack: 3,
    bootLift: -2,
    bootEase: 30,
    bootSplit: 3,
    /**
     * 朝屏幕下方跑（朝向的 sin 大于这个值，约等于贴图用南 / 东南 / 西南那三张）时，火星是往屏幕上方崩的，本该被身体挡住：
     * 这时新崩的火星画在骑士下面。2026-11-25 查出来的：5 档朝下冲时火星盖在骑士脸上。0.38 ≈ sin 22.5°
     */
    behindFromSin: 0.38,
    /** 每只脚每秒崩多少颗，按档位 1–5 */
    ratePerGear: [4, 8, 14, 24, 38],
    /** 崩出速度：基数 + 每档加多少 */
    speedBase: 70,
    speedPerGear: 50,
    /** 张角（度，单边） */
    spreadDeg: 34,
    lifeBaseMs: 140,
    lifePerGearMs: 45,
    /** 粒子大小（px 贴图是 4×4，0.5 = 一个美术像素见方），从 start 缩到 end */
    scaleStart: 0.75,
    scaleEnd: 0.4,
    /** 一颗火星一辈子的颜色：白 → 黄 → 橙 → 暗红 */
    colors: [0xffffff, 0xffe27a, 0xff9a3c, 0xb8401a],
    /** 锁档时：火很小，颜色发灰（冒烟） */
    lockedRate: 10,
    lockedTint: 0x6f6a66,
    /** 脚下的火光 */
    lightRadiusBase: 50,
    lightRadiusPerGear: 22,
    lightIntensity: 0.55,
  },
};

/**
 * 手柄震动（2026-11-28 打击感第二轮 ②，src/game/rumble.ts）：每个事件 = 几段震动（at 毫秒后开始、ms 长、强 / 弱两个马达 0–1）、优先级（正在震更高的时不打断）。
 * 升档是两段「咔哒」；过热一次长震。时长分级参考战神（2018）设计师的分享（调研 05 第 6 节）。强度跟设置里的 SCREEN SHAKE 一起调。数都是假设
 */
/**
 * 血（2026-11-28 重做，Jacky：「怪物被击中时的血液不真实，最好重做，加上更真实和暴力的血液粒子特效」；方案他点了头）。
 * 规则 src/rules/blood.ts，画面 src/game/bloodFx.ts。原来是每刀 1～2、击杀 5～8 颗 1～2 像素的点，往屏幕下方掉、半秒就没、地上不留。
 * 现在：顺着刀砍过去的方向喷——一股血线（越往前越大越快）+ 散开的血滴 + 一团血雾；血滴从怪身体的高度飞出去、按抛物线落到地上对应的点、
 * 溅开留迹；击杀在倒下的地方洇开一摊。地上的血先湿（本色 + 几格亮的）、再变暗、再干（发褐），然后分几档淡掉。
 * 血画在光照下面（暗处就暗），任何时候不比怪亮（调研 04：装饰性粒子永远不许比怪亮）。颜色还是 FEEL.blood.colors（哥布林绿、其他暗红）。
 * 速度单位：世界像素 / 秒；格子：美术像素。数都是假设，等 Jacky 看。
 */
export type BloodKind = 'red' | 'goblin' | 'oil' | 'venom';

export const BLOOD = {
  /**
   * 流什么（2026-11-28 Jacky：「机械怪改成喷黑油，然后哥布林改成喷绿血」）。每种四个颜色：亮（湿的反光）、本色、暗（快干了）、干。
   * red 不写 tones = 按本色自动算（干了发褐，真实的血就是这样）；绿血、黑油自己写，老了也还是绿的 / 黑的
   * （原来绿血按红血的算法，干了也发褐，一秒以后看不出是绿的）。
   * 哥布林绿比毒绿（改造件、毒液、危险）暗、偏橄榄（FEEL.blood 的老规矩），亮的那几格提一点，看得出是绿的。
   * 黑油：近黑，湿的时候几格冷灰的油光；不会干成褐色。哪一关的怪流什么：先问关卡（Level.bloodOf，锻造室全是机械 → 黑油），再按 kinds，都没有就是红
   */
  palettes: {
    red: { base: 0x8f1c1c },
    goblin: { base: 0x6f9e2a, tones: [0xa6d04e, 0x6f9e2a, 0x4a6e1c, 0x3a5618] as [number, number, number, number] },
    oil: { base: 0x1d1b1f, tones: [0x6a7282, 0x1d1b1f, 0x141316, 0x1a1817] as [number, number, number, number] },
    /** 毒绿（2026-11-30 Jacky：「巨蛇 Boss 的血液应该是绿色的」）：和它吐的毒液、地上的毒池同一组色（ACID_LOOK），干了也还是暗绿 */
    venom: { base: 0x5fd13a, tones: [0xc8ff9e, 0x5fd13a, 0x2b5e22, 0x1f3a16] as [number, number, number, number] },
  } as Record<BloodKind, { base: number; tones?: [number, number, number, number] }>,
  /** 按怪的种类（巨蛇的部件按记分种类：serpent_seg 体节、serpent 蛇头） */
  kinds: { goblin_wild: 'goblin', rivet_goblin: 'goblin', serpent_seg: 'venom', serpent: 'venom' } as Record<string, BloodKind>,
  /** 往下拉高度的重力、水平速度每秒的空气阻力 */
  gravity: 1100,
  drag: 1.6,
  /** 从多高喷出来：怪的半径 × bodyZ，夹在 zRange 之间 */
  bodyZ: 0.9,
  zRange: [10, 40] as [number, number],
  /** 普通一刀 */
  // 2026-11-29 打击感第三轮：每刀看得见的只有五六滴（绿血压在褐地上更不显）→ 血线 4 → 6、血滴 5 → 8、血雾 6 → 9。假设
  hit: {
    jet: { n: 6, speed: [160, 330] as [number, number], spreadDeg: 6, up: [40, 120] as [number, number] },
    spray: { n: 8, speed: [70, 240] as [number, number], spreadDeg: 38, up: [60, 190] as [number, number] },
    mist: { n: 9, speed: [120, 300] as [number, number], spreadDeg: 30, life: [0.07, 0.14] as [number, number] },
    sizeWeights: [5, 3, 1] as [number, number, number],
  },
  /** 击杀（和最后那一刀的喷血叠在一起） */
  kill: {
    jet: { n: 7, speed: [200, 460] as [number, number], spreadDeg: 6, up: [60, 170] as [number, number] },
    spray: { n: 12, speed: [80, 320] as [number, number], spreadDeg: 50, up: [80, 260] as [number, number] },
    mist: { n: 12, speed: [140, 380] as [number, number], spreadDeg: 40, life: [0.08, 0.18] as [number, number] },
    sizeWeights: [4, 4, 2] as [number, number, number],
  },
  /** 精英：喷的数量 × eliteMul，那一摊 × elitePool；4、5 档（突刺）喷得更远：速度 × heavyMul */
  eliteMul: 1.8,
  elitePool: 1.35,
  heavyMul: 1.25,
  heavyGear: 4,
  /** 击杀那一摊：半径 = 怪的半径（世界像素）× poolPerR 格，夹在 poolRange；grow 秒内从中间洇开 */
  poolPerR: 0.22,
  poolRange: [3, 9] as [number, number],
  poolGrow: 0.35,
  /** 落地拖长：落地时水平速度每 streakPer 多拖一格 */
  streakPer: 90,
  /** 地上的血：wet 秒内是湿的、到 dry 秒变暗、再停 hold 秒、fade 秒内分 steps 档淡掉 */
  stain: { wet: 1.2, dry: 3.5, hold: 7, fade: 2.5, steps: 3 },
  /** 血雾的不透明度；在空中的大滴（2 格以上、离地 shadowZ 以上）地上一格小影子 */
  mistAlpha: 0.7,
  shadowAlpha: 0.3,
  shadowZ: 6,
  /**
   * 满屏血太多时：在飞的超过 softDrops 开始按比例减量（最少 minCount），到 maxDrops 不再加；地上的血超过 maxCells 格，最老的先没。
   * 实测（500 只怪、一下砍死 150 只）：在飞的顶到 900、地上 6000 格时，血画一帧 0.15 毫秒；6000 一下就满了，放到 9000
   */
  softDrops: 450,
  maxDrops: 900,
  minCount: 0.3,
  maxCells: 9000,
} as const;

export const RUMBLE = {
  hit: { pri: 1, pulses: [{ ms: 40, strong: 0, weak: 0.25 }] },
  kill: { pri: 2, pulses: [{ ms: 60, strong: 0.25, weak: 0.35 }] },
  massKill: { pri: 3, pulses: [{ ms: 160, strong: 0.6, weak: 0.5 }] },
  upshift: { pri: 3, pulses: [{ ms: 35, strong: 0.45, weak: 0.2 }, { at: 70, ms: 45, strong: 0.7, weak: 0.3 }] },
  upshiftTop: { pri: 4, pulses: [{ ms: 40, strong: 0.6, weak: 0.3 }, { at: 80, ms: 90, strong: 0.9, weak: 0.5 }] },
  downshift: { pri: 2, pulses: [{ ms: 40, strong: 0.3, weak: 0.15 }] },
  charge: { pri: 1, pulses: [{ ms: 60, strong: 0, weak: 0.18 }] },
  hurt: { pri: 5, pulses: [{ ms: 200, strong: 0.8, weak: 0.6 }] },
  eliteKill: { pri: 4, pulses: [{ ms: 180, strong: 0.7, weak: 0.5 }] },
  overheat: { pri: 6, pulses: [{ ms: 650, strong: 1, weak: 0.7 }] },
  bossEmerge: { pri: 6, pulses: [{ ms: 800, strong: 0.9, weak: 0.9 }] },
  bossDeath: { pri: 7, pulses: [{ ms: 900, strong: 1, weak: 1 }] },
} satisfies Record<string, { pri: number; pulses: readonly { at?: number; ms: number; strong: number; weak: number }[] }>;

export type RumbleEvent = keyof typeof RUMBLE;

/**
 * BOSS 出场镜头（2026-11-30 Jacky：「所有的 BOSS 出场的时候，强制玩家现在的动作，让玩家停在原地，然后把玩家的镜头移动到 BOSS 身上」；
 * 巨蛇跟多久他选了「看它整条钻出来」）。画法在 GameScene「BOSS 出场镜头」那一节。
 * BOSS 一到点（BOSS INCOMING）骑士就停在原地换站姿：档位、热量都冻住，按 Shift 没反应，这段时间不挨打（地上的毒液也不烫）。
 * 镜头移到 BOSS 身上（移多久按距离：距离 ÷ panSpeed，夹在 panMin ~ panMax 秒；第二关 BOSS 在三千多像素外，0.8 秒甩过去太快），跟着它：巨蛇先看地面震的洞口，钻出来以后看洞口和蛇头之间（离洞口最多 lead 像素，洞口一直在画面里），
 * 整条身子都出了洞再看 hold 秒；第二关的步行机看它走进来（出场那段走完）再看 hold 秒。之后同样按距离移回骑士，交还操作。
 * follow：镜头跟 BOSS 的快慢（越大跟得越紧）；maxSec：最长不超过这么久（防卡住）。
 * 正在连锁斩击、火箭冲刺的时候 BOSS 到点，等这一招放完再开始。数是假设，没试玩
 */
export const BOSS_CAM = { panSpeed: 2400, panMin: 0.6, panMax: 1.4, hold: 0.6, follow: 5, lead: 300, maxSec: 12 };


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
    /** 挤压：x 1.25 / y 0.8，100ms 弹回 */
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
    hitSparks: [4, 7] as [number, number],
    deathDebris: [6, 10] as [number, number],
    eliteDebris: 24,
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
  },
  speed: {
    /** 3 档起出残影 */
    afterimageFromGear: 3,
    afterimageEvery: 3 * F,
    afterimageLife: 0.18,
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

/** 精灵怎么选图。素材本身的尺寸、锚点、帧率在 manifest.art.json 里。 */

/**
 * 8 朝向的像素骑士：编号 = 前缀 + 朝向名。前缀按顺序找，第一个有 east 的那套就用它。
 * 骑士是一直在滑行（Jacky 2026-11-23：「脚下的滑轮在带着他前进」），所以优先用 glide，没有再用 run。
 * 顺序对应 facingSector 的扇区号：0 正右，往下顺时针（屏幕 y 朝下）。
 * 两套都没有就退回旧的单张 + 左右翻转。
 */
export const KNIGHT_DIRS = {
  prefixes: ['knight_px_glide_', 'knight_px_run_'],
  names: ['east', 'south_east', 'south', 'south_west', 'west', 'north_west', 'north', 'north_east'],
  /** 朝向离开当前扇区中心超过 22.5° + 这么多度才换图 */
  hysteresisDeg: 6,
  /** 脚下阴影离锚点多远（屏幕像素）。像素骑士锚点在脚底；旧的灰盒骑士锚点在身体中心，用 18 */
  shadowOffsetY: 2,
  greyboxShadowOffsetY: 18,
  /**
   * 滑行素材只有 1 帧时，由代码做起伏：上下各 artPx 个美术像素，每秒 hz 次（假设）。
   * 有多帧循环时（2026-11-23 起是 9 帧，身体自带起伏）自动不做，免得两层起伏叠在一起。
   */
  glideBob: { prefix: 'knight_px_glide_', artPx: 1, hz: 1.2 },
  /**
   * 滑行时不播 9 帧动画，每个朝向固定用第 frame 帧（2026-11-25 Jacky：「角色是疯狂的抽搐的，我没有看到角色一帧是稳定的……绝对不能接受」）。
   * 量过：那 9 帧是 PixelLab 每帧重画的「迈步跑」，相邻两帧有 19%–66% 的像素在变、重心前后晃 3 个像素，一秒 12 帧看着就是在抽。
   * 骑士本来就是踩着滑轮滑行，身体稳住，速度靠脚跟火焰和地面滚动表现，再加上面那个很慢的 1 像素起伏。
   */
  glideStill: { enabled: true, frame: 0 },
  /**
   * 骑士按状态选姿势（2026-11-25，美术在出图；编号 = 前缀 + 朝向名）。从前往后找第一个有图的，都没有就用上面的滑行图。
   * 直行按档位：dash（4–5 档深蹲冲刺）→ sprint（3 档前探）→ skate（滑轮滑行循环）。
   * 转弯：bank = 缓转倾身，drift = 急转 / 掉头的漂移；l / r = 往骑士自己的左 / 右手边转。
   */
  poses: {
    /**
     * 正式的移动循环（2026-11-29 Jacky 看了调研和两套试用，定了「换成试用套」；先选「跑步」，进游戏看了说「跑步还是太诡异了」，
     * 改成「滑行」；结论 docs/调研/骑士动作与打光/结论.md）。2026-11-30 Jacky：「滑行的话脚就不要乱动了……头发没有任何被风吹过的感觉」，
     * 重出成「两脚钉住、略迎风前倾，只有头发被风吹着往后飘」（tools/art/px_knight_glide.py）：
     * 所有档位和直行都用 prefix 这一套 8 帧循环，八个朝向各出各的。档位越高播得越快，头发也飘得越快。
     * 不再换前探 / 冲刺的图，也不播换挡过渡；档位靠播放倍率 rate（1–5 档）、脚下的火和火带区分。
     * 转弯照样换下面的 bank（缓转倾身）/ drift（急转贴地滑铲、手撑地），2026-11-30 这两套、开场起身、倒地都照新滑行重出
     * （tools/art/px_knight_glide_moves.py），编号没变。
     * 零档停稳用 stand（角色的站立基础图）。下面那几套旧姿势只在网址带 ?oldknight 时用（对比用）。rate 是假设
     */
    move: { prefix: 'knight_px_stride_', stand: 'knight_px_stand_', rate: [0.9, 1, 1.2, 1.45, 1.7] as readonly number[] },
    skate: 'knight_px_skate_',
    sprint: 'knight_px_sprint_',
    dash: 'knight_px_dash_',
    bank: { l: 'knight_px_bank_l_', r: 'knight_px_bank_r_' },
    drift: { l: 'knight_px_drift_l_', r: 'knight_px_drift_r_' },
    sprintFromGear: 3,
    dashFromGear: 4,
    /**
     * 一次性的过渡和挥刀（美术 2026-11-25，新造型；最后一帧等于要接上的那一套的第 0 帧）：
     * 滑行 → 前探 up1、前探 → 冲刺 up2、冲刺 / 前探 → 滑行 down；挥刀 slash（出刀那一下播，上一刀没播完不重播）
     */
    shiftUp1: 'knight_px_shift_up1_',
    shiftUp2: 'knight_px_shift_up2_',
    shiftDown: 'knight_px_shift_down_',
    slash: 'knight_px_slash_',
    /**
     * 出刀时骑士播不播挥刀动作（slash）。2026-11-26 Jacky：「取消所有的挥刀动作，人物就保持最简单的移动动画，不要攻击动画」。
     * 只关骑士身上的挥刀动作；刀光、判定、音效照旧。
     */
    playSlash: false as boolean,
    /**
     * 出刀时身上的短动作（2026-11-30 Jacky：「做短的」）：照新滑行重出，每次出刀只换 2–3 帧（不要起手的预备帧），播一遍回到滑行。
     * 横砍（1–3 档的单斩、横扫、连斩）跟着刀光左右交替：正手 fore（剑从身前横到自己的左手边）、反手 back（倒过来）；突刺（4–5 档）thrust。
     * 转弯（换缓转 / 急转姿势时）、零档停住、上一下没播完时不播。网址加 ?nostrike 关掉（前后对比用）。tools/art/px_knight_attack.py
     */
    strike: {
      fore: 'knight_px_cut_f_',
      back: 'knight_px_cut_b_',
      thrust: 'knight_px_stab_',
      /**
       * 出刀是冲着最近的怪去的，不一定是骑士面朝的方向。刀的方向离面朝的朝向不超过 maxTurn 个朝向（一个朝向 45°）时，
       * 这一下身子转到刀的那个朝向播；再偏（怪在侧面、身后）就不播身上的动作，只有刀光：一秒好几刀都往身后转的话骑士会来回闪。假设
       */
      maxTurn: 1,
    },
    /**
     * 零档停稳时的静止姿势：借「冲刺 → 滑行」刹车过渡的第 frame 帧（直身、两手撑开、脚往前蹬住），整个停着都是这一帧。
     * 2026-11-26 Jacky：「进入零档的时候应该有一个专属的停止动作，而不是现在的原地踏步」
     */
    stop: { prefix: 'knight_px_shift_down_', frame: 1 },
    /**
     * 滑行循环的播放倍率，按档位（1 档、2 档）。美术的图是「滑 240 毫秒、蹬 120 毫秒」，每 0.36 秒蹬一下（一秒 2.8 下），
     * 像小跑；轮滑一秒蹬一两下才对（调研：重心一个来回约 0.8 秒），而且 Jacky 对抖动很敏感，慢一点稳。假设，他看了定
     */
    skateRate: [0.6, 0.75] as readonly number[],
  },
} as const;

/**
 * 怪脚下的接地影子（2026-11-26 Jacky：「所有敌人都应该加上地面的接触阴影」）：和骑士脚下同一种黑色半透明椭圆，画在地面层。
 * 宽 = 怪的半径 × widthMul × 2，高 = 宽 × hMul，往下挪 dy（屏幕像素，怪的锚点在脚底）。
 * 飞的怪（flying）离地，影子小一圈、淡一些。数都是假设。
 * alpha 骑士脚下也用这个（人和怪的影子一样深）。原来骑士是 0.28，影子大半压在身子底下、只露脚边一圈，暗处几乎看不出来 → 0.4
 */
export const ENEMY_SHADOW = {
  widthMul: 1.6,
  hMul: 0.34,
  alpha: 0.4,
  dy: 2,
  flying: ['steel_bat'] as readonly string[],
  flyWidthMul: 1.0,
  flyAlpha: 0.18,
  /**
   * 大身子的怪（2026-11-28 Jacky：「野猪和甲虫这两个敌怪的固定阴影也非常的假……离这个本身太远了，就是导致这两个东西像是飘在空中一样」，
   * 选了「挪到身体下面」）：影子中心从画出来的最低那格脚往上挪 lift 个美术像素（四条腿 / 六条腿撑着的身子底下），宽改成 widthMul。假设
   */
  body: {
    iron_boar: { lift: 5, widthMul: 1.3 },
    mortar_beetle: { lift: 9, widthMul: 1.2 },
  } as Readonly<Record<string, { lift: number; widthMul: number }>>,
} as const;

/**
 * 能量球：价值 ≥ bigValue 的大球换成原生大图 bigId（16×16，美术会话 2026-11-24 出的；完美像素，不放大）。
 * bigScale 只在没有 orb_big 时用来放大小球。
 */
/**
 * tint：整颗压暗一档（2026-11-24「光」：怪堆里最亮的那一小撮像素有两三成是能量球的青色，美术规范要骑士最醒目；
 * 调研建议改成暗一档的两色小晶体，换图之前先用这个压）。假设
 */
export const ORB_SPRITE = { bigValue: 5, bigId: 'orb_big', bigScale: 1.5, tint: 0xa8b8b8 } as const;

/**
 * 掉落物改成机械零件（2026-11-25 Jacky：「敌人掉落的不应该是一些经验球……掉的应该都是些机械的部件」）。
 * 小零件有几种，轮着用；值 ≥ ORB_SPRITE.bigValue 的用大零件。哪张图还没有就退回原来的能量球（orb / orb_big）。
 * 玩法不变：还是靠近吸过来、攒满升级。
 */
export const PICKUPS = {
  small: ['pickup_px_gear', 'pickup_px_nut', 'pickup_px_bolt'] as readonly string[],
  big: 'pickup_px_core',
  /** 捡到的声音：没有就退回 sfx_orb */
  sfx: 'sfx_part',
  sfxBig: 'sfx_part_big',
} as const;

/**
 * 敌人倒下的动画（2026-11-25 Jacky：「给每个敌人都加入他们自己的死亡动画……玩家需要看到自己一炮下去，黑压压的敌人成片的倒下」）。
 * 死亡图编号 = 走路图编号（含 _elite）+ suffix；没有死亡图的怪照旧只溅体液和碎片。规则在 src/rules/deaths.ts，画在 src/game/deathFx.ts。
 * - 同时最多 maxBodies 只（在倒的 + 地上的尸体），满了先收走最老的尸体；
 * - flash：倒之前要不要白闪 flashSec 秒（真实时间）。默认关：命中那一下已经闪过白了，实测一炮炸死近百只时一起白闪，
 *   再碰上过热的卡帧和慢动作，整片白了好几帧；
 * - 顺着被打的方向滑 slidePx 屏幕像素（精英乘 slideEliteMul），slideSec 秒停住；
 * - 被爆炸炸死的在冲击环扫到它的那一刻被掀飞（按环的帧表算，真实时间，不被卡帧和慢动作拖住）；
 *   被砍死的随机晚 0–staggerFrames 帧；
 * - corpse：尸体留 stay 秒，再按 steps 的不透明度一步步消失（每步 stepSec 秒）；
 * - sfx：倒地那一下的声音，同一帧倒下的攒成一声。数都是假设
 */
export const ENEMY_DEATH = {
  suffix: '_death',
  /** 每种怪最多找几种死法（<编号>_death、_death2 … _death5；缺的跳过，一张都没有就不播倒下动画） */
  variants: 5,
  maxBodies: 220,
  flash: false,
  flashSec: 2 / 60,
  slidePx: 22,
  slideEliteMul: 0.4,
  slideSec: 0.22,
  staggerFrames: 3,
  /**
   * 被爆炸炸死的掀飞出去（2026-11-25 Jacky）：离爆心最近 / 在爆炸半径边上各飞多远、多高（屏幕像素）、在空中多久（秒）；
   * 精英乘 eliteMul；油桶爆炸力度 barrelPower、导弹冲刺力度 missilePower（普通过热 = 1）。落地扬的土见 FEEL.landDust。数都是假设
   */
  launch: { dist: [300, 110] as [number, number], height: [80, 34] as [number, number], sec: [0.62, 0.42] as [number, number], eliteMul: 0.55 },
  barrelPower: 0.75,
  missilePower: 1.3,
  /** 空中那段时间地上的影子：宽（屏幕像素，乘这只怪的半径倍数）、不透明度 */
  airShadow: { widthMul: 1.6, alpha: 0.35 },
  /** 2026-11-28 Jacky 试玩：一炮炸倒一大片，灰尸体在暗处像一地黑印子 → 留地 3.5 → 1.5 秒（倒下的动画不变） */
  corpse: { stay: 1.5, stepSec: 0.1, steps: [0.66, 0.33] as readonly number[] },
  /**
   * 倒地动画一停就变灰（2026-11-25 Jacky：「死亡倒下的敌人动画结束之后身体应该迅速呈灰色，这样才能不影响玩家对于场上存活敌人的判断」）：
   * 三步、每步 3 帧，0.15 秒内变成压暗、拉平明暗的灰；被光照照到会带一点暖色，但和活怪的颜色一眼分得开。数是假设
   */
  grey: { steps: [0.45, 0.8, 1] as readonly number[], stepSec: 0.05, bright: 0.6, contrast: 0.7, mid: 110 },
  sfx: { small: 'sfx_fall_small', big: 'sfx_fall_big' },
} as const;

/** 击杀碎片：vfx_px_debris 每帧一种零件，随机挑；另外带几颗毒绿火星（改造件）。数是假设 */
export const DEBRIS = {
  id: 'vfx_px_debris',
  /** 零件颗数占原来碎片数的比例，其余换成毒绿火星 */
  partsFrac: 0.7,
} as const;

/**
 * 怪的动作图：编号 = 走路图编号 + '_' + 动作名（如 enemy_iron_boar_charge），帧大小和锚点与走路图一致。
 * 找不到动作图就一直用走路图。动作结束后自动换回走路。
 */
export const ENEMY_ACTIONS = {
  charge: 'charge',
  fire: 'fire',
  breath: 'breath',
  summon: 'summon',
  /** 甲虫开炮：动画开始后多久炮弹出膛（开炮图第 6 帧最亮，12 fps → 0.5 秒） */
  fireLeadSec: 0.5,
  /** BOSS 喷火之后，喷火动作再多保持多久（秒） */
  breathAfterSec: 0.3,
  /** 动作图至少保持多久（秒）：防止单帧动作图换上去就换不回来 */
  minHoldSec: 0.5,
} as const;

// 屏幕 UI（2026-11-24 按地牢目标画面 A 减）。Jacky：「尽可能减少 ui，只显示必要的 ui，
// 如换挡和过热这种可以在视觉效果上显示的就尽可能在角色身上显示」；完全去掉美漫风格。
// A 里只有：脚下细血条、顶上细能量条、小计时（随 A 一起选的，Jacky 没单独对 UI 表态）。

// 文字一律用像素字体（src/game/pixelFont.ts，完美像素 2026-11-24），不用系统字体。

export const UI = {
  /** 强调色（选中项、标题）：骑士装甲的暖金，代替原来的漫画黄 */
  accent: 0xe8a93a,
  text: 0xe6e1d8,
  dim: 0x9aa3ae,
  track: 0x0e0c12,
  /** 顶上能量条：从左上角起，占屏宽的比例 */
  energy: { x: 18, y: 14, widthFrac: 0.45, height: 6 },
  /**
   * 四个角的 HUD（左上血条、右上连击、左下档位、右下经验罐）看得见的轮廓离屏幕边都留这么多（美术像素）；上面两件顶边对齐、下面两件底边对齐。
   * 2026-11-27 Jacky：「先调整一下现在四个 UI 的位置和大小」，选了预览 docs/调研/界面协调/布局_调整后.png（原来四个角各留 4–20 格不等）
   */
  inset: 8,
  /** 计时；分数在计时下面 scoreDy（屏幕像素），颜色 scoreColor（2026-11-27 加分数） */
  timer: { y: 18, scoreDy: 20, scoreColor: 0xffd25a },
  /**
   * BOSS 血条：屏幕底部正中，名字在条的正上方（2026-11-24 调研：原来在顶上，BOSS 名和计时器上下咬在一起；
   * 看的 8 款 BOSS 条里一半放底部，写了名字的都在条的正上方或正下方）。bottom = 条离屏幕底边多远。
   */
  /** BOSS 血条（底部中间）：总血量一条（height 高）；巨蛇上面还有一排格子（cellH 高，每节一格） */
  boss: {
    bottom: 40, width: 520, height: 8, labelGap: 12, cellH: 14,
    /** 巨蛇的专属血条框（美术会话 2026-11-28，278×26）：离屏幕底多远（美术像素）；slot = 框里画格子的槽（x, y, 宽, 高，美术像素） */
    serpentBar: {
      id: 'serpent_bar', bottom: 14, slot: [14, 10, 248, 10] as readonly [number, number, number, number],
      /**
       * 槽里的绿液（2026-11-28 Jacky：原来一节一格的绿块「太过于简陋」，要「像主角一样那种流动式的血条……绿色的那种血液，一直在流动，
       * 被角色打的话就掉血……就好像是这个水管里的水慢慢在退掉一样」）。按总血量（身体 + 蛇头）从左往右灌，画法和左上角血条一样（LiquidFill）。
       * ghost：刚掉的那截变浅、停一下再退。颜色是假设
       */
      /**
       * 前景遮挡（2026-11-28 Jacky：「血条这个素材上这个栅栏的这些元素，它是在血条之上的……这个液体是留在这个管道内的……需要有一种前景，有一种遮挡」）：
       * 框图里槽内的暗色底（interior，容差 tol）抠掉做成前景层，栅栏、铁箍留着压在绿液上面；原图照旧垫在绿液下面当空管子
       */
      interior: [30, 21, 23] as readonly [number, number, number],
      tol: 12,
      look: {
        liquid: { hi: 0xc8ff6a, body: 0x6ad020, lo: 0x2e7a10, edge: 0xe8ffb0 },
        ghost: { color: 0xd8e8a8, delay: 0.35, drainPerSec: 0.35 },
        specks: { count: 7, speed: 16, color: 0xe0ff9a },
      },
    },
  },
  /**
   * 升级三选一弹出后先锁这么多秒再收输入，而且不默认选中任何一张（2026-11-24 实测：弹出 0 帧就能按确认，连按空格时卡片只露 1 帧）。
   * 时长是假设。
   */
  cardLockSec: 0.4,
  /**
   * 右上角的连击数（2026-11-25 Jacky：「参考过热挡位条的美术风格。在屏幕右上角添加当前人物的连击数，并且在不同等级的连击数下给出逐级递增的视觉效果。
   * 玩家受到伤害之后连击数清零」）。画在 src/game/comboMeter.ts。单位：美术像素。
   * 从 showFrom 只起显示（2026-11-25 Jacky：连击数「应该就是一开始就是固定在玩家的屏幕上的」，所以是 0，开局就在）；thresholds 是 5 道档：一档比一档大、比一档热（颜色从骨白 → 黄铜 → 橙 → 红 → 白热），
   * 第 1 档起框上有铆钉，第 2 档起框后面转齿轮，第 3 档起顶上烧火、越往后火越旺、飘火星。
   * 每 +1 数字往上弹一格；升档那一下整块闪白 + sfxTier（按档升调）；挨打断了：旧数字变红、一格格往下掉、分几步消失。
   * 美术的框（hud_px_combo + 5 帧的 hud_px_combo_tier）到了自动换上；没到前代码画一块剑格风的小铭牌。数都是假设
   */
  /** 火顶上冒的烟（src/game/fireSmoke.ts）：每团活多久、每秒往上飘多远、颜色（从浓到淡，几步跳）。数都是假设 */
  fireSmoke: { life: [0.9, 1.6] as [number, number], rise: 16, colors: [0x8a7e76, 0x6e6560, 0x55504c, 0x3e3a38] as readonly number[] },
  /**
   * 游戏里的方向圈（2026-11-26 Jacky 挑了样图 A 的圈：「圈儿的话可以稍微再淡一些」，docs/调研/鼠标样图/样图A.png）。
   * 游戏进行中不显示系统鼠标，骑士身边画一圈细的黄铜表盘（每 tickDeg 度一道刻度），圈上一根发光的表针指着鼠标的方向，
   * 骑士往表针指的方向跑；键盘 / 手柄时表针指着按键的方向，没输入时指着现在的行进方向。表针两边 litDeg 度以内的刻度跟着亮。
   * 画在光照上面（暗处也看得见），落在美术像素格上。radius、offsetY 屏幕像素（圈心在骑士身体中间）。数都是假设
   */
  /**
   * 鼠标转向（2026-11-28 Jacky：「玩家的鼠标操作不应该跟随角色的攻击范围而变化，玩家控制的鼠标灵敏度和转向半径应该始终保持一致。
   * 现在角色的攻击范围扩张之后玩家会很难用鼠标操控角色，因为相同的转向角度，攻击范围扩张之后的鼠标需要移动的更多」）。
   * 鼠标锁在画面里的时候（pointerLock.ts），朝向 = 骑士指向一个看不见的瞄点；瞄点跟着鼠标移动量走，但离骑士最远 radius（屏幕像素），
   * 超出就拉回这一圈上——所以贴着圈转同样的角度，鼠标永远走同样多（radius 100：转 90 度约走 157 像素），和方向圈画多大、攻击范围多大都无关；
   * 往骑士那边一拉就能直接掉头。瞄点离骑士不到 deadZone 时不改方向。radius 取开局 1 档普攻距离（95）附近，开局的手感不变
   */
  steerMouse: { radius: 100, deadZone: 18 },
  steerRing: {
    /**
     * 圈的大小 = 现在的普攻距离（这一档的攻击半径 × 射程加成），圈心在骑士脚底（攻击就是从脚底量的）；
     * 零档蓄力、扫射时撑到射程；过热 / 导弹爆炸时一下撑到爆炸范围再快速收回来（2026-11-26 Jacky）。
     * ease：每秒往目标半径靠多快（指数趋近）；burstSec：爆炸那一下从爆炸范围收回普攻距离用多久
     */
    offsetY: 0,
    ease: 9,
    burstSec: 0.35,
    ringColor: 0xc8913a,
    /** 样图 A 的圈约 50% 不透明，Jacky 要「再淡一些」→ 0.3（试过 0.16，暗处整圈看不见）；零档显示射程时亮一些 */
    ringAlpha: 0.3,
    zeroAlpha: 0.5,
    tickDeg: 30,
    tickLen: 2,
    tickAlpha: 0.45,
    litDeg: 40,
    litColor: 0xffb040,
    litAlpha: 0.9,
    /**
     * 表针附近那段圈发光（Jacky：「靠近指针的这些边缘有一种发光的效果，让玩家更清楚自己去往的方向」）：
     * 离表针 glowDeg 度以内，颜色从黄铜渐变到 glowColor、越近越亮；haloDeg 以内圈的里外各多一圈淡光（光晕的厚度）
     */
    glowDeg: 70,
    glowColor: 0xffb040,
    glowAlpha: 1,
    haloDeg: 40,
    haloAlpha: 0.4,
    /** 表针：从圈往外伸多长、根部多宽（美术像素）；外层黄铜边、里面橙热芯、尖上最亮；根部一颗铆钉 */
    needleLen: 12,
    needleWidth: 7,
    needleEdge: 0xc8913a,
    needleCore: 0xffb040,
    needleTip: 0xffe08a,
    rivet: 0x8a5a30,
    /** 表针一呼一吸地亮（每秒几次）、外面一圈光晕；还往地上打一盏小灯（光照里，暗处也照亮表针前面一块地） */
    pulseHz: 2.2,
    needleHaloAlpha: 0.45,
    light: { radius: 70, intensity: 0.7, color: 0xffa040 },
    /**
     * 换挡时圈的动作（2026-11-30 Jacky：「按住 Shift 的时候这个圈就已经开始震动……每次升档圈都会升大，震动完之后会有一个弹开升大的感觉，
     * 一定要把这个动感给做出来。降档的时候圈突然颜色一淡，然后往回一缩，代表攻击距离也收缩了」）。圈的大小本来就是这一档的普攻距离。数都是假设
     * - charge：按住 Shift、还没到升档时长（而且这一下真能升档）：圈抖 shakePx 个美术像素，抖幅 = 按住进度的 curve 次方（越到最后抖得越凶），
     *   每秒换 hz 次位置；圈往里收 squeeze（占半径，像弹簧压紧）；颜色往发光色靠 glow、透明度升到 alpha
     * - up：升档那一下从按住时的大小弹到新一档的大小（rules/ringSpring.ts）：settle 越大越快到位，冲过头 kick（占新半径），
     *   来回 freq 个半波、damp 越大晃得越短，sec 秒收住；开头 flashSec 秒圈变白、加粗一圈；
     *   同时一圈冲击波从新半径往外扩到 waveMul 倍、waveSec 秒淡掉；刻度往外弹 tickKick 格；圈上往外崩 sparks 颗火星
     * - down：降档那一下圈褪成发灰的淡色（颜色往 dimColor 靠 dim；圈的透明度变成 alpha，看得见它在缩），发光那一段、刻度的透明度 × glowFade，
     *   表针透明度 × needleDim，sec 秒里慢慢回到黄铜色；半径猛地缩回去、缩过头 kick（负数 = 往里）再回到新一档的普攻距离；
     *   一圈收缩波从原来的大小往里收（waveSec 秒，透明度 waveAlpha）。2026-11-30 第一版 dimColor 用深色、透明度 × 0.35，圈直接看不见了、缩的动作也没了
     */
    shift: {
      charge: { shakePx: 3, curve: 1.6, hz: 30, squeeze: 0.08, glow: 0.75, alpha: 0.85 },
      up: { sec: 0.55, settle: 9, kick: 0.2, freq: 3, damp: 4.5, flashSec: 0.14, waveMul: 1.7, waveSec: 0.32, waveAlpha: 0.9, tickKick: 4, sparks: 12 },
      down: { sec: 0.5, settle: 14, kick: -0.08, freq: 2, damp: 6, dim: 0.9, dimColor: 0xa29c94, alpha: 0.6, glowFade: 0.5, needleDim: 0.55, waveSec: 0.26, waveAlpha: 0.75 },
    },
  },
  /**
   * 菜单里的鼠标指针（样图 C 的指针，docs/调研/鼠标样图/样图C.png）。2026-11-26：我手画了两版，Jacky：「用 pixel lab 吧，你以后再也不许自己画了」
   * → PixelLab 出（tools/px_cursor.py）：样图当起始帧重画、他挑 00 号，再加黑色描边重画一次。图 = manifest 的 id，
   * 游戏里放大 scale 倍当 CSS 光标用（不受游戏缩放影响）；鼠标的点 = 最上面一行最左边那一格（针尖）。停在按钮上用同一张图
   */
  cursor: {
    id: 'ui_cursor',
    /** 指针图放大几倍（图 21×26）。2026-11-27 Jacky「光标缩小」：2 → 1 */
    scale: 1,
    /**
     * 点击反馈（2026-11-27 Jacky：「点的时候这光标连动都不动一下，我怎么知道我点上了」）：
     * press：按下时换成往右下压 1 格的指针，暗 darken、针尖一点 tipGlow；按得再快也至少显示 minMs 毫秒。
     * ring：点的地方一圈像素环，ms 毫秒内半径从 r0 涨到 r1（美术像素），颜色一档档变暗，画布 size 格见方。数是假设
     */
    press: { darken: 0.22, tipGlow: '#ffe08a', minMs: 90 },
    ring: { ms: 260, r0: 2, r1: 7, size: 24, colors: ['#ffffff', '#ffe08a', '#e8a93a', '#a8642a', '#5a3418'] as readonly string[] },
  },
  combo: {
    id: 'hud_px_combo',
    margin: 6,
    /** 铭牌上面留给火的高度 */
    fireRoom: 18,
    /** 用美术框（炉门舷窗）时，框顶上留给炉顶火的高度 */
    artFireRoom: 12,
    /**
     * 美术框的位置（美术像素）：框右边离屏幕右边多远、框顶离屏幕顶多远。
     * 2026-11-25 Jacky：「这个 UI 应该再往左上方移动一些」——原来右边只留 6、顶上留 18
     */
    artRight: 16,
    artTop: 10,
    /** 用 UI.inset 统一摆（2026-11-27 起）；false = 还用上面 artRight / artTop */
    useInset: true,
    /**
     * 舷窗里的炉火（2026-11-25 Jacky：「随着击杀数上涨，里面会有火焰燃烧……现在只有数字在变，没有其他任何的这个东西在交互或者在变」）。
     * levels：第 1 下、到每个门槛时的旺度（comboHeat）；r：火画在舷窗里多大的圆里（美术像素，比 manifest window 半径小一圈，不压铆钉环）；
     * 旺度 0→1 时：火源强度、火源占圆宽的比例、每格往上凉多少（越小越高）；flare：每杀一只火猛地一窜（加多少旺度、每秒退多少）；
     * ventSparks：每杀一只从炉顶口崩几颗火星（按档）；smoke：断连击时炉火被闷灭、炉顶口冒几团烟、每团活多久。数都是假设
     */
    furnace: {
      levels: [0.25, 0.42, 0.55, 0.7, 0.85, 1] as readonly number[],
      r: 18,
      source: [0.65, 1] as [number, number],
      width: [0.4, 0.75] as [number, number],
      decay: [0.07, 0.024] as [number, number],
      taper: 0.3,
      stepsPerSec: 20,
      flare: 0.4,
      flareDecayPerSec: 1.8,
      ventSparks: [1, 2, 2, 3, 4, 5] as readonly number[],
      smoke: { puffs: 12, life: [0.7, 1.2] as [number, number], rise: 26, colors: [0xd8d0c4, 0xa8a098, 0x787270, 0x4e4a48] as readonly number[] },
    },
    showFrom: 0,
    thresholds: [25, 50, 100, 200, 500] as readonly number[],
    /** 每一档数字的字号（字的 1 点 = 几个美术像素）和颜色；下标 = 档 */
    size: [2, 2, 3, 3, 3, 3] as readonly number[],
    colors: [0xe6e1d8, 0xe8a93a, 0xffb040, 0xff7a2a, 0xff4a1c, 0xfff2c8] as readonly number[],
    /** 数字外面一圈描边的颜色和粗细（美术像素），火再旺数字也看得清。2026-11-27 Jacky「连杀数 ui 添加黑边」：1 格、近黑 → 2 格、纯黑 */
    digitOutline: 0x000000,
    digitOutlineWidth: 2,
    /**
     * 整个连杀表外面一圈黑边（框、框后面露出来的齿轮、高档的叠加图、COMBO 字）。2026-11-27 Jacky：「是给连杀这个 UI 加个黑边儿……
     * 我们现在游戏的美术标准就是所有的……人物、怪物、UI……都要加一个黑边儿」。框原图的描边是深棕（亮度约 24），压在暗地面上看不出边。
     * 不改原图，代码在图下面垫一圈黑（game/spriteOutline.ts），粗细按美术像素
     */
    frameOutline: 0x000000,
    frameOutlineWidth: 1,
    label: 'COMBO',
    labelColor: 0x9aa3ae,
    /** 铭牌：深色底 + 黄铜边，左右各多出几格 */
    plate: { padX: 6, padY: 3, fill: 0x17121a, rim: 0x8a5a30, rimHi: 0xe8a93a, outline: 0x0a0709, rivet: 0xffd27a },
    /** 框后面的齿轮（借档位表的齿轮图）每秒跳几格，按档 */
    cogStepsPerSec: [0, 0, 4, 8, 14, 24] as readonly number[],
    /** 顶上的火：每档火源强度、火源宽、往上凉多快；火星每秒几颗 */
    fire: {
      w: 30,
      h: 22,
      stepsPerSec: 20,
      source: [0, 0, 0, 0.55, 0.8, 1] as readonly number[],
      sourceWidth: [0, 0, 0, 10, 13, 16] as readonly number[],
      decay: [0.3, 0.3, 0.3, 0.022, 0.016, 0.012] as readonly number[],
      taper: 0.7,
      sparksPerSec: [0, 0, 0, 2, 5, 10] as readonly number[],
      smokePerSec: [0, 0, 0, 3, 4, 6] as readonly number[],
    },
    /** 每 +1 往上弹几格、弹多久；升档白闪多久（秒，真实时间） */
    bumpPx: 2,
    bumpSec: 0.05,
    flashSec: 0.08,
    /** 断了：旧数字变红往下掉，几步消失（每步多少秒） */
    breakColor: 0xd0302a,
    breakSteps: 4,
    breakStepSec: 0.08,
    sfxTier: 'sfx_combo_tier',
    sfxBreak: 'sfx_gauge_lock',
  },
  /**
   * 左下角的「档位 + 热量」表（2026-11-25 Jacky 明确要的，所以不受上面「尽可能减少 ui」那句管）。
   * 规则在 src/rules/gauge.ts、src/rules/pixelFire.ts，画在 src/game/shiftGauge.ts。三轮意见：
   * - 第一版右边是汽车的 H 型换挡槽，被否：「档位做的不直接。我想要的是那种，就是一条直线代表你的档位，或者说是一个单纯的数字代表档位」。
   * - 第二版是长方形底板 + 圆表 + 一排格子，被否：「我不喜欢这种就是有这种条条框框约束的这种仪表盘……这个圆形的仪表我能接受，
   *   能不能搞成再机械朋克一点，然后稍微带点中世纪的风格，然后有个什么就像哈迪斯那样有个什么很好看的框框，而不是这么一个长方形规规矩矩的框。
   *   然后稍微再狂野一点，就比如说到高档的时候，会有那种粒子的火焰特效升起来。然后低档的时候，就是可能有嘎哒嘎哒的那种背景音效，
   *   然后就有那种齿轮的旋转的那种感觉……就是做很多层，把整个系统这个视觉效果做的复杂一点」。
   * 现在（第三版）：一只圆表，分层——表后面露出来的齿轮（按档位一格一格地跳，低档每格「嘎哒」一声）、表顶的火（3 档起往上窜，越高档越旺）、
   * 表盘、外圈一圈 16 颗热量灯（琥珀 → 橙 → 红）、表心的大数字 = 档位、数字下面一排 5 颗档位小灯（一条直线）。没有底板。
   * 装饰外框的正式造型等美术出样图、Jacky 选；在那之前用代码画圆的占位版。单位：美术像素。数都是假设
   */
  gauge: {
    id: 'hud_px_gauge',
    /** 离屏幕左边、下边多远 */
    margin: 4,
    segments: 16,
    /** 一共几颗档位小灯 */
    gears: 5,
    /** 快过热时亮着的灯每秒闪几次；锁档时数字每秒闪几次 */
    warnBlinkHz: 6,
    lockBlinkHz: 3,
    /** 换挡后数字停在「两档之间」多久（秒） */
    rollSec: 0.07,
    /** 按住 Shift 蓄力时，下一颗小灯里往上涨的那块的颜色 */
    chargeColor: 0xffeaa4,
    /** 卡扣的声音：没有就不响 */
    sfxLock: 'sfx_gauge_lock',
    sfxUnlock: 'sfx_gauge_unlock',
    /** 表后面的齿轮每秒跳几格（1–5 档）：低档一格一格地跳，高档转成一片 */
    cogStepsPerSec: [3, 5, 12, 26, 44] as readonly number[],
    /**
     * 齿轮烧红（2026-11-25 Jacky：「让这个剑上面的两个齿轮在高档位下转的更快……并且逐渐的发红发热」）：
     * 热量过了 thresholds 的第几道就是第几级；每级烧红那层的不透明度 alpha。没有美术的烧红版（hud_px_gauge_cog_hot）时，
     * 用同一张齿轮叠加发光染成 glow 色，本体再乘 bodyTint 压暗压红
     */
    cogHot: {
      thresholds: [0.3, 0.5, 0.7, 0.88] as readonly number[],
      alpha: [0, 0.18, 0.3, 0.42, 0.55] as readonly number[],
      glow: 0xff2a10,
      bodyTint: [0xffffff, 0xffc8b0, 0xffa080, 0xff7c5c, 0xff5c40] as readonly number[],
    },
    /**
     * 剑变枪（2026-11-25 Jacky：4、5 档「剑两侧的剑刃突然向上和向下张开，然后中间伸出一个枪管」；挥刀时「剑上面……噌的一下亮下光」，
     * 「枪的话，就是枪开个火」）。哪一档是枪看这一档的攻击是不是突刺（balance.ts 的 GEARS）。
     * fps：变形每秒走几帧；recoilPx / recoilSec：开枪往后坐多少美术像素、坐多久。
     * fallback：还没有美术的 blade / glint / muzzle 图时代码画的占位——剑尖位置、刃的上下两条边的 y、刃从哪里开始、枪管多长、
     * 变形几帧、亮光和枪口火各多久（美术像素 / 秒）
     */
    /**
     * 剑上的血（rules/bladeBlood.ts）。2026-11-29 Jacky：「随着这个角色连杀数不断变多……那个剑上，能不能就是越来越积累越来越多的血渍，
     * 就是绿的或者红的血都可以。在不影响我们目前素材的情况下去做」——剑的图不动，血是代码画在剑身那一层上面的一层格子，只落在剑身上（不盖黑描边）。
     * 沾血的面积 = maxFrac × (1 − e^(−连杀数 / halfAt))：连杀 10 约 14%、25 约 30%、50 约 47%、100 约 62%，封顶 70%。
     * 每杀一只溅一块（size 格见方，顺着剑身拖 streak ÷ streakPer 格），一帧最多 perFrame 块；血是谁的就是什么颜色（红 / 哥布林绿 / 机械黑油）；
     * 刚溅上去 wetSec 秒是湿的（几格亮的），darkSec 秒后变暗；连杀一断，clearSec 秒里分 clearSteps 步一格格掉干净。
     * outlineLum：图里比这个还暗的像素算黑描边，不沾血。数是假设
     */
    blood: { maxFrac: 0.7, halfAt: 45, size: [2, 3] as readonly [number, number], streak: [0, 260] as readonly [number, number], streakPer: 60, perFrame: 3, wetSec: 0.5, darkSec: 8, clearSec: 1.2, clearSteps: 4, outlineLum: 40 },
    weapon: {
      fps: 24,
      recoilPx: 1,
      recoilSec: 0.05,
      fallback: { tip: [125, 40] as [number, number], edges: [33, 46] as readonly number[], from: 84, barrelLen: 12, frames: 8, glintSec: 0.12, muzzleSec: 0.12 },
    },
    /**
     * 齿轮跳一格的「嘎哒」声：只在前几档响（volume 的长度 = 响到第几档），之后引擎声接管。没有这个声音就不响。
     * 2026-11-26 Jacky：低档「很明显的时钟的滴答声……我不喜欢这个声音，把这个声音去掉」→ 空表 = 哪一档都不响（原来 [0.5, 0.32]）
     */
    tick: { id: 'sfx_gauge_tick', volume: [] as readonly number[] },
    /** 表顶的火点着的那一声 */
    sfxIgnite: 'sfx_gauge_ignite',
    /**
     * 表顶的火（规则在 rules/pixelFire.ts）。w、h：火的格子多大（美术像素）；stepsPerSec：每秒算几步（一步一张新画，20 上下是逐帧画的感觉）；
     * 按档位 1–5：source 火源强度（0 = 不烧）、sourceWidth 火源多宽、decay 每往上一格凉多少（越小火越高）。
     * taper：火苗往中间收多少（越大越尖）；dieDecay：换到低档后火按这个速度灭；warnBoost：快过热时火源再加这么多；sparksPerSec / sparkRise：火星每秒几颗、每秒往上飘多少像素；
     * levels：热量到多少换一个色阶（从最冷到最热，对应刀光那套 5 个色阶）
     */
    fire: {
      w: 34,
      h: 46,
      stepsPerSec: 20,
      source: [0, 0, 0.6, 0.82, 1] as readonly number[],
      sourceWidth: [0, 0, 8, 11, 14] as readonly number[],
      decay: [0.3, 0.3, 0.032, 0.021, 0.014] as readonly number[],
      taper: 0.9,
      dieDecay: 0.2,
      warnBoost: 0.15,
      sparksPerSec: [0, 0, 2, 5, 10] as readonly number[],
      sparkRise: 34,
      /** 火顶每秒冒几团烟（按档） */
      smokePerSec: [0, 0, 3, 4, 6] as readonly number[],
      levels: [0.06, 0.18, 0.34, 0.52, 0.72] as readonly number[],
    },
    fallback: {
      /** 占位版整块占多大（火要往上窜，所以比表高一截） */
      w: 70,
      h: 100,
      /**
       * 圆表：圆心；从外到里：黄铜外圈（半径 r）→ 一圈放热量灯的暗槽（channel）→ 表面（face）。lamps = 热量灯所在的半径、lamp = 每颗灯多大。
       * 灯从 startDeg 顺时针排到 endDeg（0° 朝右，屏幕 y 朝下）
       */
      dial: { cx: 35, cy: 65, r: 23, channel: 21, face: 16, lamps: 18.5, lamp: 3, startDeg: 135, endDeg: 405 },
      /** 前 10 颗琥珀、11–13 橙、之后红 */
      zones: [10, 13] as [number, number],
      /** 档位数字的中心 */
      digit: [35, 61] as [number, number],
      /** 5 颗档位小灯能亮的那块：[左, 上, 宽, 高]，一条直线排在数字下面 */
      bars: [[23, 72, 4, 4], [28, 72, 4, 4], [33, 72, 4, 4], [38, 72, 4, 4], [43, 72, 4, 4]] as [number, number, number, number][],
      /** 火从哪里往上窜（火的格子底边中点）：贴着表顶，火根被外圈压住一点 */
      vent: [35, 45] as [number, number],
      /** 表后面的齿轮：先借墙上的小齿轮（66×66，36 帧转一圈），左上角摆在这里（和表同心） */
      cog: { id: 'prop_px_gear_small', at: [2, 32] as [number, number] },
      colors: {
        plate: 0x16110d, rim: 0x8a6228, rimDark: 0x4a3416, channel: 0x0c0907, outline: 0x080605, groove: 0x080605, off: 0x2a211a,
        seg: [0xf4b446, 0xf8882c, 0xee4c1e] as number[], digit: 0xffeaa4,
        gear: [0xf4b446, 0xf6a238, 0xf8882c, 0xf66a28, 0xee4c1e] as number[], sealed: 0x6a5238, lock: 0xc8341c,
      },
    },
  },
  /**
   * 左下角的新换挡表「锅炉核心」（2026-11-27 Jacky 定稿：剑在后、锅炉在前挡住一半剑身，露出来那半截上 5 颗档位光点永远不被挡；
   * 锅炉按档位变形、剑按档位变长 → 劈开出炮管 → 双管炮；锅炉上一个大数字窗 = 档位；热量 = 锅炉从下往上烧红，红到哪里热量就到哪里）。
   * 有 hud_boiler 和 hud_boiler_blade 两张图就用这一套（src/game/boilerGauge.ts），没有就退回上面那只圆表。
   * 坐标都是美术像素，相对锅炉那一帧（76×80）的左上角；数是假设，等 Jacky 试玩
   */
  boiler: {
    id: 'hud_boiler',
    bladeId: 'hud_boiler_blade',
    /** 离屏幕左边、下边多远 */
    margin: 4,
    /**
     * 2026-11-27 布局调整：整套放大 1.25 倍重画（tools/gauge_big.py）——锅炉帧 103×88、剑身帧 128×48、数字 16×21，下面的坐标都按新图量的。
     * 剑身那一帧的左上角（锅炉帧坐标）
     */
    blade: [81, 29] as [number, number],
    /** 档位数字（hud_px_gauge_digit，16×21）的左上角：数字窗正中偏上一点 */
    digit: [51, 27] as [number, number],
    /** 5 颗光点座的左上角（剑身帧里，每档都一样，素材按座对齐过）：socketSize × socketSize 去掉四角 */
    sockets: [[13, 21], [20, 21], [28, 21], [35, 21], [43, 21]] as [number, number][],
    socketSize: 5,
    /** 光点颜色：第 1–5 颗琥珀 → 红；当前档那颗顶上一条白 */
    lit: [0xffc858, 0xffb040, 0xff9830, 0xff7828, 0xff5820] as readonly number[],
    current: 0xffffff,
    /**
     * 没亮的光点座也由代码画一个深色十字（颜色取自剑身图里光点座本来的颜色）：换挡过渡的中间帧（PixelLab 补间）有时把座画成灰的、白的、空心圈，
     * 盖上这一层，过渡时光点座就和关键帧一样
     */
    socket: 0x271816,
    /** 没解锁的那几颗：铁盖铆死（盖子、高光、中间的铆钉） */
    sealed: { cap: 0x4e444a, hi: 0x857a80, rivet: 0x1c1618 },
    /**
     * 热量：锅炉从 top 到 bottom 这一段按热量从下往上烧红。
     * 烧红的那段 = 同一帧的锅炉（剑柄头那几列除外）乘 bodyTint 压成暗红，再叠加发光 glow（越热越亮，按 thresholds 分级用 glowAlpha）；
     * 红的最上沿一条亮线 edge（按 edgeHz 一闪一闪，像铁水的液面）；快过热时整台锅炉按 UI.gauge.warnBlinkHz 闪 warn
     */
    heat: {
      top: 10,
      bottom: 84,
      /** 从这一列往右才烧（左边是露出来的剑柄头，不跟着锅炉红） */
      left: 24,
      bodyTint: 0xff9474,
      glow: 0xff4a1a,
      thresholds: [0.35, 0.6, 0.85] as readonly number[],
      glowAlpha: [0.14, 0.2, 0.26, 0.32] as readonly number[],
      edge: 0xffc860,
      edgeAlpha: [0.55, 0.9] as [number, number],
      edgeHz: 7,
      warn: 0xff2a10,
      warnAlpha: 0.55,
    },
    /** 挥剑时剑身上扫过去的一道亮光：从剑身哪一格扫到剑尖、扫多久、光带几格宽、颜色、不透明度 */
    glint: { from: 12, sec: 0.12, width: 5, color: 0xfff2c8, alpha: 0.85 },
    /** 开炮的火光（借圆表那套 hud_px_gauge_muzzle，26×22）摆在哪：按剑身那一帧的档位，每根炮管一朵 */
    muzzle: { 4: [[186, 42]], 5: [[187, 36], [187, 47]] } as Record<number, [number, number][]>,
    /** 过热锁死的铁链（借圆表那套 hud_px_gauge_lock，100×64）：左上角摆在哪；只露出锅炉右边那截（铁链本地 x 从 cropX 起） */
    lock: { at: [37, 10] as [number, number], cropX: 55 },
    /** 快过热 / 锁死时喷的蒸汽（借 hud_px_gauge_steam，72×26）摆在哪 */
    steam: [14, -8] as [number, number],
    /** 烟囱口（3–5 档的锅炉帧里两根短烟囱的顶）：按档位每秒冒几团烟 */
    chimneys: [[49, 10], [66, 10]] as [number, number][],
    smokePerSec: [0, 0, 0, 1.2, 2.5, 4] as readonly number[],
    /** 升到这一档时「轰」一声（UI.gauge.sfxIgnite）：炉门打开见火 */
    igniteAt: 4,
    /** 零档冷却中想进 0 档（2026-11-27 Jacky：「挡位表会振动并给出音效提示」）：猛抖 sec 秒、多 amp 格，同时闪红 */
    deny: { sec: 0.35, amp: 3 },
    /**
     * 换挡过渡（PixelLab interpolation-v2 在相邻两档之间出的中间帧，tools/gauge_boiler.py）：每段几帧、每秒放几帧。
     * 第 k 段（k → k+1 档）在过渡图里是从第 k·perStep 帧起的那几帧；升档正着放、降档倒着放；哪层没有过渡图就直接换
     */
    transition: { boilerId: 'hud_boiler_shift', bladeId: 'hud_boiler_blade_shift', perStep: 2, fps: 18 },
    /**
     * 抖（2026-11-27 Jacky：核心「应该稍微加上一些抖动……档位越高，抖动越厉害」）：锅炉连同烧红层、数字、蒸汽整体按美术像素整格跳，
     * 每秒换 hz 次位置；每次有 chance[档] 的概率偏开，偏多少格在 ±amp[档] 里随机（0–5 档）；快过热再多 warnAmp 格、每次都偏；
     * 升档那一下额外猛抖 kickSec 秒、多 kickAmp 格。剑和光点不抖（光点要读得清）；锁死时不抖（卡死了）。数是假设
     */
    shake: {
      hz: 24,
      amp: [0, 1, 1, 1, 2, 2] as readonly number[],
      chance: [0, 0.12, 0.3, 0.55, 0.75, 0.95] as readonly number[],
      warnAmp: 1,
      kickSec: 0.18,
      kickAmp: 2,
    },
    /**
     * 火星（2026-11-27 Jacky：「粒子特效……档位越高……出现的越多」）：从这一帧锅炉上发热的像素（炉门、裂缝、活塞口——按颜色 hot 认，
     * 剑柄头那几列 heat.left 以左不算）和 3 档起的烟囱口（chimneyShare 的比例）喷出来，每秒 perSec[档] 颗；
     * 往上飞 rise、左右散 spread、往下拽 gravity（美术像素 / 秒），活 life 秒，颜色按寿命一档档变暗（colors）。
     * 升档那一下多喷 burst + burstPerGear × 档位 颗；同时最多 max 颗。画在锅炉上面、数字下面（不挡数字）。
     * 第一版（每秒 0/1.5/4/8/14/24 颗、全是 1 格）在游戏里几乎看不见，调多、飞高、加大颗。数是假设
     */
    sparks: {
      perSec: [0, 2, 6, 12, 22, 36] as readonly number[],
      /** 大颗（2×2 的火团，前 bigLife 那段寿命是大的，之后缩成 1 格）的比例，按档位 */
      big: [0, 0, 0.1, 0.2, 0.3, 0.4] as readonly number[],
      bigLife: 0.4,
      chimneyShare: 0.35,
      rise: [24, 62] as [number, number],
      spread: 14,
      gravity: 38,
      life: [0.35, 0.85] as [number, number],
      colors: [0xffffff, 0xffe08a, 0xffa040, 0xe8502a, 0x8a2a1a] as readonly number[],
      burst: 6,
      burstPerGear: 3,
      hot: { minR: 220, maxB: 80, minG: 60, maxG: 200 },
      max: 160,
    },
  },
  /**
   * 练武场改装台的面板（2026-11-28 Jacky 点头的第二版样图 docs/调研/练武场控制台/panel_sample_v2.png；画在 src/game/workbenchPanel.ts）。
   * 全用现成的东西拼：暂停菜单的大黄铜框 frameId、升级卡的背包剖面 / 改造图标 / 核心徽章 / 类别色 / 等级灯。
   * 左边 SHIFT：整个背包，三个部件（齿轮 / 散热片 / 烟囱阀门）各一颗亮点 + 折线引到自己的等级灯和加减；有等级的部件在背包上亮起来。
   * 中间 MECH MOD、右边 CORE：图标 + 等级灯 + 加减。鼠标停在图标或背包部件上冒名字、几级、这一级的说明（框可以伸出面板）。
   * 底下 MAX ALL / CLEAR 在框底齿轮两边，DONE 在框下面。单位：美术像素，相对框的左上角（框 360×304，居中）
   */
  workbench: {
    frameId: 'ui_pause_showcase',
    titleY: 59,
    /** 框里能放东西的那一块（左、上、右、下）和三个区的宽（换挡区、改造区；剩下的给核心） */
    inner: [34, 88, 326, 268] as [number, number, number, number],
    shiftW: 158,
    modW: 62,
    /** 背包：离换挡区顶多远；三个部件上亮点的位置（背包图里的坐标） */
    packTop: 50,
    anchor: { gearbox: [19, 46], cooler: [61, 46], blast: [40, 5] } as Record<'gearbox' | 'cooler' | 'blast', [number, number]>,
    /** 齿轮、散热片那两组在背包下面的高度（离区顶） */
    lowerY: 138,
    /** 改造一行多高、核心一行多高 */
    modRow: 54,
    coreRow: 32,
    /** 底下的按钮：中心（相对框）、宽 */
    plates: { maxAll: [100, 290], clear: [260, 290], done: [180, 318], w: 64 },
    rule: 0x4a3a30,
    title: 0xf4e6c8,
    /** 0 级的图标压暗成这个颜色（乘上去） */
    dimTint: 0x5a5a5a,
    button: { face: 0xc8913a, hi: 0xf0c870, lo: 0x7a4a1a, sym: 0x2a1810, off: 0x5a5048, offHi: 0x6e645c, offLo: 0x40382f, offSym: 0x2e2824 },
    tipBg: 0x1a1214,
    tipText: 0xe8e2d6,
    tipW: 150,
  },
  /**
   * 升级卡（2026-11-27 Jacky 选 B 版框 + 背包剖面图标）。画在 src/game/upgradeCard.ts；三张图缺一张就退回代码画的旧卡。
   * 卡框上各个空位（窗口、说明面板、宝石座、灯座、表针轴心）记在 manifest 的 ui_card_frame 里。单位：美术像素。数是假设
   * top：卡框顶边离屏幕顶；gap：两张卡之间；headY：「LEVEL UP」那行字的中线；keyGap：卡下面 [1] [2] [3] 离卡底多远。
   * iconDy：窗口里的图标往下挪几格（给顶上的名字让地方）；titleDy / labelDy：名字离窗口顶、类别名离窗口底。
   */
  card: {
    frameId: 'ui_card_frame',
    backpackId: 'ui_card_backpack',
    glyphId: 'ui_card_glyphs',
    top: 52,
    gap: 14,
    headY: 30,
    keyGap: 8,
    iconDy: 2,
    titleDy: 3,
    labelDy: 2,
    /** 说明文字离面板左右边几格；行距收紧几格（m5x7 原生一行 11 格，收 1 格后面板正好放 5 行） */
    descPad: 2,
    descLineSpacing: -1,
    /** 机械改造图标（32×32）放大几倍 */
    modIconScale: 2,
    titleColor: 0xffffff,
    descColor: 0xe8e2d6,
    /** 背包剖面图第几帧：0 全暗、1 变速箱齿轮（金）、2 冷却散热片（蓝）、3 爆破阀门烟囱（红）、4 核心（琥珀） */
    backpackFrame: { gearbox: 1, cooler: 2, blast: 3, base: 4 },
    /**
     * 升级徽章第几帧：核心属性 0–5（攻速 atkspeed 是 2026-11-30 加的第 6 帧）；变速箱 / 冷却 / 爆破三条路线 6–8（2026-11-30 Jacky：「也换成徽章」）。
     * 图里还没有这一帧时：核心属性不画徽章，三条路线照旧画背包剖面
     */
    glyphFrame: { damage: 0, range: 1, maxhp: 2, pickup: 3, regen: 4, atkspeed: 5, gearbox: 6, cooler: 7, blast: 8 },
    /** 类别色（宝石、等级灯、类别名） */
    color: { gearbox: 0xe8a93a, cooler: 0x5fb8ff, blast: 0xff4a1c, base: 0xffb347, mod: 0x7cff4f } as Record<string, number>,
    label: { gearbox: 'GEARBOX', cooler: 'COOLER', blast: 'BLAST', base: 'CORE', mod: 'MECH MOD' } as Record<string, string>,
    /** 等级灯：已有的常亮，这次拿到的那颗闪（每秒几次，选中时快一点）；off 灭着的颜色；5 级的属性重排成 5 颗半径 smallR 的小灯，socket 是小灯的灯座圈 */
    lamp: { off: 0x2a2228, socket: 0x0c080a, blinkHz: 1.5, blinkHzSelected: 4, smallR: 1.5 },
    /**
     * 压力表表针（角度：0 朝右、90 朝下、180 朝左、270 朝上）：平时停在 rest（左边低压），选中时冲到 hot（右边红区）并以 trembleHz 抖 ±tremble 度。
     * 弹簧 stiffness / damping 决定冲过头多少
     */
    needle: { rest: 200, hot: 345, tremble: 4, trembleHz: 9, stiffness: 160, damping: 11, color: 0x15100f, tip: 0xc81e1e, cap: 0xd8a24a },
    /** 宝石上白光转一圈的速度（每秒几格） */
    gemGlintHz: 6,
    /** 选中：贴着框一圈金边（外面还有黑边），整张往上抬几格 */
    select: { ring: 0xe8a93a, lift: 3 },
  },
  /**
   * 暂停界面（2026-11-27 Jacky 选 B 版「背包工作台」，画在 src/game/pauseMenu.ts）：左边大框里是骑士背包剖面，这一局装上的部件点亮、
   * 四块引线铭牌标等级，底下一排核心属性和机械改造；右边铁板上三个按钮 + 设置。素材缺一张就退回原来的文字暂停。单位：美术像素。数是假设
   * gap：两块框之间；dim：压暗；btnGap：按钮之间；rowPitch：设置每行多高；packDy：背包离框内顶多远；stripGap：底下一排图标之间。
   * labels：设置的短名（下格只有 120 宽，一行放「名字 + 80 宽的滑条」）。fill：滑条填充的颜色（照满槽那帧的琥珀色）。
   * needle：铁板压力表的表针（角度 0 朝右、90 朝下），平时停在 rest 微微抖，改设置时往 kick 那边冲一下。
   */
  pause: {
    showcaseId: 'ui_pause_showcase',
    panelId: 'ui_pause_panel',
    packId: 'ui_pause_pack',
    litId: 'ui_pause_pack_lit',
    buttonId: 'ui_menu_button',
    plateId: 'ui_menu_plate',
    trackId: 'ui_menu_track',
    knobId: 'ui_menu_knob',
    toggleId: 'ui_menu_toggle',
    iconsId: 'ui_menu_icons',
    gap: 6,
    dim: 0.62,
    btnGap: 7,
    rowPitch: 20,
    packDy: 2,
    stripGap: 4,
    // 「MAIN MENU」用 Alagard 要 88 格，按钮两头铆钉之间只有 90 格，挤到边上（2026-11-27 Jacky：文字「飘出这个边框之外」）→ MENU
    buttons: ['RESUME', 'RESTART', 'MENU'] as readonly string[],
    labels: { master: 'MASTER', music: 'MUSIC', sfx: 'SFX', shake: 'SHAKE', flashes: 'FLASHES' } as Record<string, string>,
    titleColor: 0xffd25a,
    textColor: 0xf0e2c0,
    textSel: 0x2a1408,
    labelColor: 0xd8ccb4,
    labelSel: 0xffe08a,
    line: 0xd8a24a,
    lineDim: 0x4a3a2c,
    fill: { hi: 0xffe08a, body: 0xf0a020, lo: 0xb8650f, div: 0x7a4410 },
    needle: { rest: 205, kick: 300, tremble: 1.5, trembleHz: 6, stiffness: 120, damping: 9, color: 0x15100f, tip: 0xc81e1e, cap: 0xd8a24a },
  },
  /**
   * 主菜单的设置（2026-11-27 Jacky：「主菜单的设置界面也稍微做一下美术化调整」，和暂停界面同一套美术，画在 src/game/menuSettings.ts）：
   * dim 压暗；rowPitch 每行多高；pad 字和百分比离框内腔左右边多远；valueW 百分比那列多宽；backGap BACK 按钮离框底多远。单位：美术像素
   */
  menuSettings: { dim: 0.5, rowPitch: 30, pad: 14, valueW: 30, backGap: 4 },
  /**
   * 结算界面（2026-11-27 Jacky 选 A 版「炉门」，画在 src/game/endScreen.ts）：炉门圈里五行战绩（铜牌图标 + 机械计数轮，数字像里程表一样滚上去），
   * 失败 = 裂开的冷玻璃、王冠炉口冒冷烟；胜利 = 完好玻璃后面烧着火。门下面两个按钮。素材缺一张就退回原来的文字结算。单位：美术像素。数是假设
   * top：炉门顶边离屏幕顶；btnDy：按钮离炉门底多远；rowPitch：战绩每行多高；roll：第一行等 delay 秒开始滚，每行晚 stagger 秒，滚 sec 秒；
   * lockSec：弹出后多久才收输入（死的时候手上可能还按着键）。
   */
  end: {
    doorId: 'ui_end_door',
    glassId: 'ui_end_glass',
    statsId: 'ui_end_stats',
    counterId: 'ui_end_counter',
    buttonId: 'ui_menu_button',
    top: 6,
    btnDy: 2,
    btnGap: 12,
    dim: 0.68,
    rowPitch: 26,
    titleDefeat: 'KNIGHT DOWN',
    titleWin: 'VICTORY!',
    colorDefeat: 0xff6a2a,
    colorWin: 0xffd25a,
    buttons: ['PLAY AGAIN', 'MENU'] as readonly string[],
    roll: { delay: 0.45, stagger: 0.22, sec: 1.1, tickEvery: 0.06 },
    /** 计数轮数字：字体（title = Alagard；窗口放不下就退回 5×7）、颜色、前面补 0 的浅色 */
    digit: { font: 'title' as 'title' | 'body', color: 0x24140a, lead: 0xc8b898 },
    /**
     * 右边的分数面板（2026-11-27 分数、排行榜）：借暂停菜单的铆钉面板 panelId，放在炉门右边 gapX、往下 dy；
     * 上半格（manifest upper）里：标题、分数（字号 numberSize）、BEST、破纪录闪 NEW BEST!（这几行离上半格顶多远）。
     * 分数在五行战绩滚完后用 rollSec 秒滚上去；顶上压力表的表针按「这一局 / 最高分」从 needleFrom 度摆到 needleTo 度
     */
    /** 分数面板下半格的排行榜：标题、名字框（高 fieldH）、SUBMIT 按钮、名次 / 出错、VIEW BOARD 离下半格顶多远 */
    board: { headY: 9, fieldY: 18, fieldH: 15, btnY: 38, statusY: 75, linkY: 92, statusColor: 0xc8b898 },
    score: { panelId: 'ui_pause_panel', gapX: 6, dy: 0, labelY: 12, numberY: 38, numberSize: 3, bestY: 66, newY: 86, bestColor: 0xc8b898, rollSec: 1.2, needleFrom: 200, needleTo: 345 },
    /** 五个战绩铜牌的悬停名字 */
    statNames: ['TIME', 'KILLS', 'LEVEL', 'BEST COMBO', 'OVERHEATS'] as readonly string[],
    lockSec: 0.8,
    smokePerSec: 7,
    /** 胜利时玻璃上的火：NoiseFire 的旺度 source、底宽（× 洞半径）width、高低 decay（越小越高）、收尖 taper */
    fire: { levels: [0.2, 0.36, 0.5, 0.66, 0.82, 0.95] as readonly number[], tones: [0xfff4c8, 0xffe08a, 0xffb040, 0xf0601e, 0xa82814, 0x4a1a10] as readonly number[], stepsPerSec: 18, source: 0.95, width: 1.7, decay: 0.011, taper: 0.3 },
  },
  /**
   * 左上角血条（2026-11-27 Jacky：「左上角放血条……血条的表现形式的话，你可以自由发挥」，选样图 A：心形阀门 + 铜管里的红液）。画在 src/game/hpBar.ts。
   * left / top：框离屏幕左上角（美术像素）。liquid：红液每行的颜色（高光 / 本体 / 暗部 / 液面那一列）；ghost：掉血时先留一截浅色，delay 秒后按每秒 drainPerSec（满血的比例）退掉；
   * low：低于这个比例红液一闪一闪（每秒 lowHz 次）；specks：红液里往右流的亮点个数和速度。数是假设
   */
  hp: {
    frameId: 'hud_hp_frame',
    left: 6,
    top: 4,
    liquid: { hi: 0xff7a64, body: 0xd8202a, lo: 0x8a1018, edge: 0xffb0a0, low: 0xff3a3a },
    ghost: { color: 0xf0e2c0, delay: 0.3, drainPerSec: 0.6 },
    low: 0.3,
    lowHz: 2.5,
    specks: { count: 4, speed: 7, color: 0xff9a8a },
  },
  /**
   * 右下角经验罐（2026-11-27 Jacky：「右下角放经验条……一个竖条……每当玩家吸到这些机械零部件的时候，就……一个零件从顶上掉下去，然后积累在底下……条变满的话，玩家就可以升级」；
   * 选样图 A 的玻璃罐，要小一点）。画在 src/game/xpTube.ts。right / bottom：罐子离屏幕右下角（美术像素）。
   * 零件 11×11：pitchX / pitchY 堆放的横、竖间距（比零件小，叠着堆）；gravity 下落加速度（美术像素 / 秒²）；spawnGap 两个零件最短间隔（秒）；
   * flushSec：升级时整罐往下倒空用多久；glint：玻璃上的竖反光（透明度）。数是假设
   */
  xp: {
    frameId: 'hud_xp_tube',
    right: 6,
    bottom: 4,
    pitchX: 7,
    pitchY: 6,
    gravity: 420,
    spawnGap: 0.05,
    flushSec: 0.5,
    glint: 0.22,
  },
  /**
   * 四个角的 HUD 一起动（2026-11-27 Jacky 选的方案 C，画在 src/game/hudPulse.ts）：step 一件接一件闪的间隔（秒）。
   * 每种事：闪的颜色 color、亮度 alpha（升档按 1–5 档取）、多久 sec、闪几下 blinks；抖多少格 shake（美术像素）、抖多久 shakeSec。数是假设
   */
  pulse: {
    step: 0.06,
    up: { color: 0xffe6a0, alpha: [0.22, 0.28, 0.36, 0.44, 0.55] as readonly number[], sec: 0.32 },
    hurt: { color: 0xff2a2a, alpha: 0.55, sec: 0.3, shake: 1, shakeSec: 0.16 },
    heat: { color: 0xff7020, alpha: 0.7, sec: 0.6, blinks: 2, shake: 2, shakeSec: 0.35 },
    level: { color: 0xfff0b0, alpha: 0.6, sec: 0.45 },
  },
  /** 脚下血条（世界坐标，跟着骑士）：宽、高、离脚底多远；低于 low 变红 */
  hpBar: { width: 48, height: 4, below: 18, color: 0x6fd85a, lowColor: 0xff4a1c, low: 0.3 },
  // 开局底部那行操作提示（HOLD SHIFT: GEAR UP · TAP SHIFT: GEAR DOWN）2026-11-24 Jacky：「操作提示不保留」，已删。
  /**
   * 屏幕中间的大字播报（TOP GEAR!、OVERHEAT!、连击数、BOSS INCOMING! 等）。
   * 2026-11-24 跟着 A 关掉：换挡、过热改由骑士身上的火焰 / 背包光 / 蒸汽表现，连击和 BOSS 有旁白和音效。
   */
  announcements: false,
} as const;

/** 方向圈（UI.steerRing）里可以按关换的颜色：地面跟黄铜圈、橙色表针撞色的关在 src/data/levels.ts 的 LEVEL_LOOK.steer 里换 */
export type SteerColorKey = 'ringColor' | 'ringAlpha' | 'tickAlpha' | 'litColor' | 'glowColor' | 'haloAlpha' | 'needleEdge' | 'needleCore' | 'needleTip' | 'rivet' | 'needleHaloAlpha';
export type SteerColors = Partial<Record<SteerColorKey, number>>;

/**
 * 村庄教学关的方向圈（2026-11-29 Jacky：「新手教学的地面颜色和方向指针太相似了，几乎看不见方向指针，调色解决一下」）：
 * 地面是橙黄的沙土，黄铜圈和橙色表针一放上去就融进去了。换成黑边白芯的表针、深褐的圈、白色的亮刻度和光晕；
 * 骑士、表针都过村庄调色表（会偏暖一点），所以芯用纯白。数是假设
 */
export const STEER_ON_SAND: SteerColors = {
  ringColor: 0x2a1a12,
  ringAlpha: 0.5,
  tickAlpha: 0.6,
  litColor: 0xffffff,
  glowColor: 0xffffff,
  haloAlpha: 0.5,
  needleEdge: 0x000000,
  needleCore: 0xf2f2f2,
  needleTip: 0xffffff,
  rivet: 0x2a1a12,
  needleHaloAlpha: 0.35,
};

/**
 * BOSS 指针（2026-11-29 Jacky：「当 BOSS 存在的时候，玩家脚下永远会有一个指针，有一个 BOSS 样式的指针指向 BOSS 的位置。
 * 不然的话，现在第一张、第二张图太大，玩家有时候很可能会找不到 BOSS」）。画在 GameScene.drawBossPointer：
 * 骑士脚下方向圈（UI.steerRing）外面 gap 屏幕像素，一个朝着 BOSS 的箭头（代码画：黑边、暗红底、亮红芯，一呼一吸）；
 * 箭头根部摆一个 BOSS 记号图（iconId，美术会话出；没到之前不画，只有箭头）。BOSS 在不在屏幕里都显示。
 * len / width：箭头长、宽（美术像素），notch：尾巴中间往里凹多少（➤ 形，斜着也看得出尖朝哪边）；iconBack：记号图中心在箭头根部往骑士那边多少美术像素。数是假设（第一版 16×11 在第二关铁水上太小、红压在橙上看不清，放大一号、芯提亮）
 */
export const BOSS_POINTER = {
  gap: 18,
  len: 22,
  width: 15,
  notch: 7,
  edge: 0x000000,
  body: 0x8a1420,
  core: 0xff3b3b,
  tip: 0xffe0c8,
  glow: 0xff4a3a,
  glowAlpha: 0.45,
  pulseHz: 1.4,
  iconId: 'ui_px_boss_mark',
  iconBack: 2,
  iconDepthAbove: 0.25,
} as const;

/**
 * 开机加载画面（2026-11-30 Jacky：「制作加载界面，直接显示用户的下载进度，并且在进度条上播放我们骑士的动画」；画法 src/game/loadingScreen.ts）。
 * 进度按字节：打包版有 assets/sizes.json（tools/packAudio.ts 写的，每个文件多大），显示「已下载 / 一共 MB」；
 * 开发服务器没有这张表，按下完几个文件算百分比。
 * 骑士用正式滑行循环朝东那张，开机时以 knightKey 单独先加载一次（不和游戏里带法线图的那张撞编号；浏览器有缓存，不会多下一份），
 * 脚（帧里第 50 行 / 68 = knightFeet）踩在进度条框顶，跟着火的前沿往右滑。
 * bar：玻璃窗宽、高（美术像素），离屏幕中线往下 dy；rim 框多粗；titleDy：LOADING 字离中线；infoDy：下面那行字离进度条底。
 * fire：火的颜色（血条那套液体画法）；riseRate：火每秒最多往前涨多少（占满格的比例），下载一下跳很多时骑士不会瞬移。数是假设
 */
export const LOADING = {
  knightKey: 'boot_knight',
  knightPath: 'assets/art/characters/px/knight_px_stride_east.png',
  knightCell: 68,
  knightFrames: 8,
  knightFps: 10,
  knightFeet: 50 / 68,
  bar: { w: 200, h: 6, dy: 18 },
  rim: 3,
  rimColor: 0xc8913a,
  rimDark: 0x6a4420,
  rimHi: 0xffd890,
  glass: 0x1a1210,
  titleDy: -54,
  infoDy: 12,
  text: 0xe8a93a,
  subText: 0xd8c8a8,
  fire: { hi: 0xffe08a, body: 0xff8a2a, lo: 0xa83814, edge: 0xfff2c0 },
  specks: { count: 5, speed: 9, color: 0xffe9b0 },
  riseRate: 0.9,
};

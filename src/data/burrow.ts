/**
 * 巨蛇破土出场的画面（2026-11-29 Jacky：「巨蛇的破土出场需要增加特效以及一个在地上的洞……应该整个屏幕出现巨大的晃动，
 * 并且屏幕上会有天花板上掉下来土渣和碎砖块的那种效果」）。规则在 src/rules/burrow.ts，画在 src/game/burrowFx.ts，
 * 接在 GameScene 的「巨蛇」那一节。距离是屏幕像素、时间是秒。数都是假设，等 Jacky 试玩。
 */
export const BURROW = {
  /**
   * 预警（SERPENT.rumbleSec）的最后 lockSec 秒，洞口定下来不再跟着骑士：地面在那里裂开，裂纹不能在地上滑。
   * 定的时候往前多放「这段时间骑士会跑的路」，他一直往前跑的话破土时洞还在前方 SERPENT.holeDy 处
   */
  lockSec: 0.8,
  /** 洞的图：洞底（画在蛇下面）、前洞沿（画在刚出洞的那几节上面）、裂纹（预警时几帧）。没有图时代码画占位的 */
  art: { back: 'dungeon_px_burrow_back', front: 'dungeon_px_burrow_front', crack: 'dungeon_px_burrow_crack', debris: 'fx_px_debris' },
  /** 没有图时占位洞的洞口多大（椭圆的两个半径）；有图按 manifest 的 ground 来（美术交的洞口内沿是 236×124 屏幕像素） */
  hole: { rx: 130, ry: 72 },
  /**
   * 层次：洞底、裂纹、还沉在洞里的蛇头 / 体节、前洞沿，一层压一层，全都在地面那一层（血迹、波纹的上面，地面光照和所有站着的东西下面）；
   * 升到地面的体节回到正常的前后排序。
   * 2026-11-29 Jacky：「出口的素材好像浮在天空上一样」——原来前洞沿和洞里的蛇放在「站着的东西」那一档（DEPTH.actors − 0.003 / − 0.005），
   * 在地面光照图上面：不吃地面那一层压暗、也不被地上的雾盖，比周围的地亮一截，像悬着；洞底却在地面层，同一个洞一半亮一半暗。
   * 改成全放地面层以后他看过：「可以了」
   */
  depth: { back: -4.9, sunk: -4.895, front: -4.89 },
  /** 破土时洞口周围多大一圈里的箱子、油桶、小件拿掉：洞口椭圆的两个半径各加这么多（洞沿的石头比洞口宽出这么一圈） */
  clear: [50, 46] as [number, number],
  /**
   * 蛇头 / 体节刚出洞时沉多深（depth）、贴地的那一点走到洞口半径的几倍处升到地面（reach；先快后慢）。
   * 蛇的图锚点在球心，球底（贴地的地方）在球心下面一个半径（体节 84、蛇头约 98 屏幕像素）。洞画在「贴地点」出来的地方：
   * 蛇身的路从洞心往上（北）抬一个体节半径开始（GameScene.emergeSerpent）。
   * depth 按「刚露头时只有头顶 30 像素左右冒出前洞沿」定的：体节的图高 168、蛇头约 194，洞口前沿在洞心下面 62。
   * band：快到洞沿的最后这一圈（占洞口半径的比例），洞里那一截从「看到洞口前沿」收回「只看到地面线以上」。
   * 数是假设，等 Jacky 试玩
   */
  rise: { head: { depth: 210, reach: 1.5 }, seg: { depth: 200, reach: 1.5 }, band: 0.3 },
  /**
   * 整屏晃动（trauma：位移 = FEEL.shake.maxOffset 32 × trauma²）：预警里从 rumbleFrom 涨到 rumbleTo（连续的），
   * 破土那一下顶到 peak（平时的上限是 1 = 32 像素），之后保持 hold，holdSec 秒后用 fadeSec 秒收掉。
   * 2026-11-29 实测每 0.1 秒里最大的位移：预警 5～9 像素涨到 10～18；破土那一下 92，头半秒 52 → 33，之后 20～30 保持到 1.6 秒，3 秒收完。
   * （改之前：预警不到 2 像素，破土最大 32 像素、0.8 秒就没了）
   */
  shake: { rumbleFrom: 0.4, rumbleTo: 0.9, peak: 1.6, hold: 0.9, holdSec: 1.6, fadeSec: 2.2 },
  /** 破土那一下：往外抛多少块、怎么抛；每出一节 / 蛇头出来那一下再喷一小把；蛇往外游的时候洞口每隔 crumbleSec 掉几粒 */
  erupt: { n: 46, speed: [90, 560] as [number, number], up: [360, 900] as [number, number], from: 0.9, dustFrac: 0.35 },
  segSpray: { n: 7, speed: [60, 300] as [number, number], up: [220, 520] as [number, number], from: 0.8, dustFrac: 0.45 },
  crumble: { everySec: 0.14, n: 2, speed: [30, 150] as [number, number], up: [140, 320] as [number, number], from: 1, dustFrac: 0.6 },
  /** 尘土：破土时洞口一圈往外推多少团；每出一节几团 */
  dust: { burst: 34, seg: 5, color: 0x8a7a66 },
  /**
   * 天花板掉土渣和碎砖：预警里每秒 rumbleFrom → rumbleTo 块，破土那一下一口气 burst 块，之后每秒 after 块、fadeSec 秒减到 0
   * （差不多是整条蛇游出来的时间）。落在镜头里随机的地方（四周多出 margin），从画面上沿以外 above[0]～above[1] 的高度掉下来。
   * dustFrac = 其中多少是土渣（一小串细灰，飘着落、落地就没）；其余是砖石土块（有影子、落地弹一下、躺一会儿）
   */
  fall: { rumbleFrom: 5, rumbleTo: 22, burst: 60, after: 26, fadeSec: 4.5, margin: 80, above: [60, 520] as [number, number], dustFrac: 0.6, burstSpreadSec: 0.5 },
  /** 碎块怎么落：重力、土渣最快掉多快、落地弹多高、落地后滑多少、躺多久；最后 fadeSec 秒一档档淡掉；同时最多几块 */
  chunk: { gravity: 1700, dustMaxFall: 520, bounce: 0.32, bounceMin: 160, slide: 0.35, rest: [1.4, 2.8] as [number, number], fadeSec: 0.6, max: 260 },
  /** 影子：碎块离地 shadowFrom 以内才有，越近越深（最深 shadowAlpha） */
  shadow: { from: 420, alpha: 0.4 },
  /** 土渣：一粒几个美术像素、颜色（随机挑）；一「串」几粒、上下隔多远 */
  dustGrain: { colors: [0x8a7a66, 0x6e6052, 0xa89880, 0x55493e] as readonly number[], trail: [2, 5] as [number, number], gap: 16 },
  /** 洞口的光：裂开到破土、蛇往外游的时候洞里透毒绿光（半径、最亮多亮） */
  light: { radius: 300, intensity: 0.7, color: 0x7cff4f },
  /** 没有图时占位用的颜色：洞里、内壁、洞沿的石头（亮 / 中 / 暗）、裂纹 */
  placeholder: { pit: 0x06050a, wall: [0x2a2420, 0x1a1614] as readonly number[], stone: [0x6e6a60, 0x55514a, 0x3a3733] as readonly number[], crack: 0x0c0a10, glow: 0x7cff4f },
} as const;

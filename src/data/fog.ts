import type { FogFluidCfg } from '../rules/fogFluid';
import { DEPTH } from './pixel';

/** 流体雾的样子（FOG_FLUID.look 的形状；关卡可以整项换掉，见 src/data/levels.ts 的 fogLook） */
export interface FogLook {
  color: number;
  levels: readonly [number, number, number, number];
  alphas: readonly [number, number, number, number];
  dither: number;
  detail: {
    seed: number; size: number; octaves: readonly (readonly [number, number])[]; base: number; amount: number;
    drift1: readonly [number, number]; drift2: readonly [number, number]; scale2: number;
  };
  dMax: number;
  markBoost: number;
  thick: { knee: number; room: number; maxAlpha: number; grain: number; grainFrom: number; grainFull: number };
  top: { level: number; alpha: number; gate: number };
  depth: number;
  lit: { ambient: number; darkMul: number; litMul: number; glowTint: number; dark: number; flipY: boolean };
  /**
   * 雾有多高：地上的雾往上盖 height 个美术像素（往下看 steps 步），柱顶浓淡 × top。height 0 = 贴地（第一关）。
   * front：这一列怎么算。0 = 只看最浓的那一点（蒸汽第一版：前面一堵没被推的蒸汽就把后面推开的沟整个挡住）；
   * > 0 = 一路叠起来（按 (1 - 高度比例)^front 加权平均，越靠近脚下的那一截分量越重）：被推薄的那一截叠起来就薄，看得出一道沟
   */
  rise: { height: number; steps: number; top: number; front: number };
  /**
   * 人、怪、刀、子弹推这层雾的范围放大几倍（radiusMul）、刀把雾推出去多远放大几倍（travelMul）。第一关 1；
   * 蒸汽有一人多高，一个人推开的是整个身子那么大一块，推开的沟要比蒸汽的高度窄不了太多才看得出
   */
  stir: { radiusMul: number; travelMul: number };
  /**
   * 堆起来的雾画得更白（锻造室的蒸汽：不透明度早就封顶了，堆起来的只能靠颜色看出来）：这一点的浓淡从 from 到 full，
   * 颜色往 color 靠到 k（暗处只靠一半）。k = 0 = 不变（第一关）
   */
  whiten: { from: number; full: number; k: number; color: number };
  /** 雾画在角色上面、按谁在前谁在后盖（锻造室的蒸汽）；false = 画在角色下面，只没过小腿（第一关） */
  occlude: boolean;
}

/**
 * 贴地的流体雾（2026-11-28 Jacky：「就那种在地上没有人高，然后默默的没过小腿的位置，然后淡淡的飘荡，人走过去或者怪走过去会吹开这个烟雾。
 * 就包括主角的斩击啊，或者说射击，或者说一系列技能或爆炸，能影响到这个烟雾的效果」「稍微有那种流体模仿的那种感觉」）。
 * 规则 src/rules/fogFluid.ts，画面 src/game/fluidFog.ts，调研 docs/调研/交互式地面雾.md。哪一关用它在 src/data/levels.ts 的 LEVEL_LOOK（fog: 'fluid'）。
 * 数都是假设（照离线小样定的），等 Jacky 在游戏里看着调。距离、半径是屏幕像素，速度是屏幕像素 / 秒，带 Art 的是美术像素。
 */
export const FOG_FLUID = {
  /**
   * 网格：一格 cellArt 个美术像素见方；只算镜头看得到的那一块，四边各多算 margin 格。
   * 2026-11-28 游戏里实测（Ryzen 7 9800X3D）：一格 4 时 176×106 格、每帧 1.6 毫秒，弱机器上太贵；改成 6（123×76 格）。
   * 雾的一缕一缕是着色器里的细噪声给的，网格粗一点看不出来
   */
  cellArt: 6,
  margin: 8,
  /** 一步最多算这么长（卡帧时不让雾一下子窜出去） */
  maxDt: 1 / 30,
  /**
   * 解算：见 FogFluidCfg。
   * 2026-11-28 第二版（Jacky 试玩第一版：「像果冻一样，我一有点什么风吹草动，整个屏幕的雾都开始疯狂的震动」「对所有的这些反应都太过于强烈了……
   * 可能只有我挥刀和周围的一些会产生气流，会扰乱这个雾，但是可能其他的地方它都压根不会有影响」）：
   * 压力迭代 8 → 3（推一下只影响附近，不再整片雾一起让位）、风停得快 2 → 6、不补漩涡 8 → 0（它会把晃动放大）、长回来慢一点 0.35 → 0.2。
   * wind：雾自己缓缓打旋的气流（「它不会自己流动」），三道长波，波长约 40～55 格，风速每道 0.3～0.5 格 / 秒
   * 第四版（Jacky：「受到玩家影响的雾气都是直接消失了，而不是……被吹到一边，和其他的雾气形成更浓的雾」
   * 「周围的雾气又会很快地回到它们原来的位置上……当气流稳定下来，雾气就又会慢慢铺开」）：雾量守恒、被推开的堆到旁边，再往稀处流回去。
   * settle 10 / settleMax 8：离线小样（骑士 280 像素 / 秒横穿浓度 0.7 的雾）身后 0.1 秒路中间 0.09、两边堆到 0.93；
   * 0.5 秒路中间回到 0.44、两边落回 0.76；1 秒 0.61；2 秒基本铺平。pushDecay 8：推完八分之一秒左右就停。
   * regen 0.2 → 0.05：原地长回来只是兜底，主要靠流回来
   * 第四版第二轮（Jacky 试玩：「回流稍微有点快，两边浓度可以堆的再多一点」）：settle 10 → 6、settleMax 8 → 5（骑士挤得更狠见 knight.shove）。
   * 同样的小样：身后 0.1 秒路中间 0.01、两边堆到 1.09；0.5 秒路中间 0.21、两边 0.84；1 秒 0.50；2 秒 0.63，3 秒基本铺平
   */
  sim: {
    iters: 3, drag: 6, regen: 0.05, vort: 0, srcDecay: 12, settle: 6, settleMax: 5, pushDecay: 8,
    /**
     * 搅过的雾（第四版第三轮，Jacky：「两边堆积的雾的那种视觉效果再弄得厚一点，这样的话挥刀才能看到挥刀的痕迹，
     * 我跑过或者是加速的时候才能看到这个雾气的互动」）：推得比 from 格 / 秒快的雾记上「搅过」，到 full 记满，每秒按 decay 淡掉（约 2 秒看不出来）；
     * 画面把搅过的那部分加厚 look.markBoost 倍。怪走路推得慢（最多 4.4 格 / 秒），不记；骑士 1 档就有 13.8 格 / 秒
     */
    mark: { from: 4.5, full: 9, decay: 0.7 },
    /**
     * 毒气每秒淡掉多少（0.45 ≈ 1.5 秒淡一半）、往四周铺开多快（格² / 秒）、往上升多快（格 / 秒；一格 12 屏幕像素，画面上往上飘 = 升起来）。
     * 见 FOG_FLUID.gas。数是假设
     */
    gas: { decay: 0.45, spread: 1.2, rise: 1.6 },
    wind: [
      [0.157, 0.06, 3.0, 0.11, 0],
      [-0.07, 0.17, 2.5, -0.08, 1.7],
      [0.11, -0.13, 1.8, 0.14, 4.1],
    ],
  } satisfies FogFluidCfg,
  /**
   * 原始浓淡：一张 size 格见方的噪声（2 的整数次幂，拉满到 0~1），低于 lo 的地方没雾、高于 hi 的最浓，整体乘 amount；
   * 每秒往左 / 往上飘 driftX / driftY 格（「淡淡的飘荡」；第四版起雾本身也跟着一起飘，不再是原地长出来）。
   * 第二版：0.4 / 0.85（原来 -0.6 / 0.9 几乎铺满整屏，Jacky：「分布的太均匀」），一片一片、中间有空地；整体飘得慢一点（1.1 → 0.5）
   * 第四版第三轮：amount 1 → 0.7（「应该把自然生成的雾的浓度调低一点」），被推开、挥刀扇开的雾才显得出来
   */
  base: { seed: 11, size: 128, lo: 0.4, hi: 0.85, amount: 0.7, driftX: 0.5, driftY: 0.18 },
  /**
   * 画面（一遍着色器，按美术像素出图）：浓淡过了 levels 的每一道门槛多一档，四档的不透明度是 alphas；
   * 档和档之间 dither 那么宽的一段用 4×4 网点过渡（0 = 硬边，1 = 整段都是网点）。color 是雾本身的颜色，画在主光照图下面，会被灯照亮、被环境光压暗。
   * 第二版 alphas 0.14～0.47 → 0.06～0.21（Jacky：「这个雾太浓了，把整个场景中所有东西都盖过去了……这个雾其实很薄的一层」）。
   * detail：两张细噪声（size 格，1 格 = 1 个美术像素）叠起来乘在浓淡上，雾才是一缕一缕的：浓淡 ×（base + amount × 细噪声）。
   *   两张各自按 drift1 / drift2（美术像素 / 秒）慢慢飘，第二张放大 1 / scale2 倍，叠出来的纹路会慢慢变形。
   *   第一版是让细纹顺着各处的风速滑、0.9 秒重来一轮，哪里有一点风那一片就来回晃——这是「果冻」的主要原因，第二版不再跟风速走
   * depth：地面光照图之上、火带和所有角色之下
   * 第四版：被挤堆起来的雾要看得出更浓（「和其他的雾气形成更浓的雾」）——
   *   dMax：打包时浓淡按 dMax 撑满（雾被挤到一起会比 1 浓）；
   *   markBoost：刚被推过的雾（sim.mark）画的时候加厚这么多倍——跑过的路两边、刀光扇出去的一弧、爆炸掀出的一圈都比平常的雾厚得多；
   *   top：在最浓那一档上面再加一档（level 以上、不透明度 alpha，第三轮 0.36 → 0.42），只有网格上的浓度（含加厚）过了 gate 的地方才到得了。
   *   平常的雾最浓是 amount（0.7），离线小样里光靠雾自己的气流 90 秒最多再浓 7%，所以 gate 1.1 只有被挤堆起来、被推过的雾才过得去
   *   （「比原始浓淡多出多少」分不出来：雾自己的气流把雾挪开，也能多出 0.26，和骑士挤出来的差不多）
   */
  look: {
    color: 0x8e9aa6,
    levels: [0.2, 0.4, 0.6, 0.8] as [number, number, number, number],
    alphas: [0.05, 0.11, 0.18, 0.27] as [number, number, number, number],
    dither: 0.75,
    detail: {
      seed: 5, size: 128, octaves: [[4, 0.4], [8, 0.33], [16, 0.27]] as readonly (readonly [number, number])[],
      base: 0.2, amount: 1.6, drift1: [3.2, 1.1] as [number, number], drift2: [-1.9, 2.4] as [number, number], scale2: 0.71,
    },
    dMax: 2,
    markBoost: 2,
    /**
     * 厚雾（2026-11-28 Jacky：「高浓度区域的雾气……在光照的反应上，显得过于平，显得不像是粒子雾了」「高密度雾气的不正常反光会极大影响玩家的视野」）。
     * 原因：最浓一档在骑士灯下不透明度 0.42 × 1.7 = 0.71；浓度远超最浓一档以后细纹怎么起伏都还在那一档，网点没了，成了平涂；灯光每个像素一样亮。
     *   knee / room：浓度 knee 以下照旧，往上越涨越慢、最多到 knee + room——再浓的雾也会被细纹切成几档，有网点、有缝隙；
     *   maxAlpha：不透明度封顶（含灯下加厚），厚雾始终透得出地面和怪；
     *   grain：颗粒（封顶之后再乘）——细纹拉开对比分三档（网点过渡），雾丝多接光、多一点不透明，缝隙少接光、透一点（± grain 倍）；
     *     浓度 grainFrom 以下没有、到 grainFull 加满（平常的薄雾基本不变，越厚越像一粒一粒的）
     */
    thick: { knee: 0.7, room: 0.35, maxAlpha: 0.32, grain: 0.5, grainFrom: 0.4, grainFull: 1.3 },
    top: { level: 1.2, alpha: 0.42, gate: 1.1 },
    depth: DEPTH.actors - 0.008,
    /**
     * 被光照亮（2026-11-28 Jacky 试玩第二版：「这个雾现在就是有点不太可见，有点太淡了……最主要的问题就是它对游戏内的光源没有反应……
     * 玩家几乎看不到这个雾，可能只以为那是一片白色的东西，甚至以为我们游戏的 shader 出问题了。能不能让这个雾和环境当中的光源产生反应？」）。
     * 着色器读同一个像素的主光照图：lit = 这里的光比环境光（ambient，和 LIGHTING.ambient 一样）亮多少，0~1。
     * 不透明度 ×（darkMul + litMul × √lit）：暗处淡、灯下浓；颜色从 dark（暗处，暗蓝灰）渐变到 color（灯下），再加 glowTint × 光晕图的灯色
     * （骑士旁边偏橙、毒液旁边偏绿）。之后还会被主光照图乘一遍（雾画在光照图下面），所以灯下又亮又暖、暗处暗。
     * flipY：光照图上下颠倒时翻过来（实测定）
     * 第三版调暗（Jacky：「这个感觉对了，但是暗一点儿这个雾」）：浓淡和分布不动，只压颜色——
     * 灯下 0xb4c2cc → 0x8e9aa6，暗处 0x5a6878 → 0x3c4652，灯色 glowTint 0.6 → 0.45
     */
    lit: { ambient: 0x8c8ea0, darkMul: 0.45, litMul: 1.25, glowTint: 0.45, dark: 0x3c4652, flipY: false },
    rise: { height: 0, steps: 0, top: 1, front: 0 },
    stir: { radiusMul: 1, travelMul: 1 },
    whiten: { from: 1, full: 2, k: 0, color: 0xffffff },
    occlude: false,
  } satisfies FogLook,
  /**
   * 毒气（2026-11-30 Jacky：巨蛇的毒液「最好能释放出绿色的这个雾气，就是毒气，增加视觉效果」）：流体雾里另一份浓淡（规则 FogFluid.addGas），
   * 跟着同一股气流走——骑士开过去犁开、刀扇开、爆炸掀开，和灰雾一个规矩；只是好看，不伤人（伤害照旧只在毒池里）。
   * 画法和雾一样（乘细纹、分四档、网点过渡、没过小腿），颜色单独一套：灯下 color、暗处 dark（色板 acid 那一条），
   * 不透明度 ×（darkMul + litMul × √lit），selfLit = 暗处也留几成颜色（有点自己发亮），glowTint = 染多少灯色（比雾少：
   * 第一版照雾的 0.45，骑士身上的橙光一照毒气发黄发白，不像毒气）；打包按 max 撑满。
   * 谁在冒：巨蛇吐出的毒液池（GameScene）、第一关地上原本的毒池（dungeon.ts，同一种液体，冒得少一点）。数是假设，没试玩
   */
  gas: {
    max: 2.5,
    color: 0x5fd13a,
    dark: 0x1f4a18,
    levels: [0.12, 0.35, 0.7, 1.2] as [number, number, number, number],
    alphas: [0.13, 0.24, 0.35, 0.46] as [number, number, number, number],
    darkMul: 0.9,
    litMul: 0.35,
    selfLit: 0.35,
    glowTint: 0.12,
  },
  /**
   * 没过小腿（Jacky：「这个雾只存在于这个角色和敌人，或者说一些场景环境物的一定的这个像素之下，在这个像素高度之上，它就不会遮挡」）：
   * 雾画在地面上、所有角色下面；每个站着的东西只有最下面 kneeArt 个美术像素那一截再盖一层雾（和地上的雾同一张图，所以浓淡、网点都接得上），
   * 再往上一点都不遮。靠上的 upperFrac 那一段只盖 upperAlpha（越往上越淡）；passes = 盖几遍。
   * 原来脚下的雾比 minDensity（0.08）淡就不盖，2026-11-28 去掉了：按它开关会一帧有一帧没有（见 fluidFog.wade）。
   * depth：所有角色之上、主光照图之下
   */
  legs: { kneeArt: 10, upperFrac: 0.45, upperAlpha: 0.5, passes: 1, depth: DEPTH.actors + 1.05 },
  /**
   * 骑士在雾里跑：脚边 radius 以内的雾被往他跑的方向带（k = 带得多紧，打出身后的小漩涡）；
   * shove：身体把雾往两边挤开（radius × radiusMul 以内，往两边 side × 跑的速度、最快 sideMax 像素 / 秒，前面的再往前顶 fwd 倍，k 同上），
   * 挤走的雾堆在路两边，过后流回来。第四版换掉了原来的「直接吹薄」（clearRate 那一套）；
   * 第二轮挤得更狠（「两边浓度可以堆的再多一点」）：side 0.8 → 1.1、k 0.5 → 0.6，两边从多出 0.23 变成多出 0.39
   */
  knight: { radius: 24, k: 0.3, shove: { radiusMul: 1.5, side: 1.1, sideMax: 360, fwd: 0.4, k: 0.6 } },
  /**
   * 怪在雾里走：范围 = 怪的半径 × radiusMul（最小 minRadius），其余同上。
   * 第二版起只留一点点（Jacky：别的地方「压根不会有影响」），第四版也一样挤得轻
   */
  mover: { radiusMul: 0.5, minRadius: 10, k: 0.12, shove: { radiusMul: 1.5, side: 0.5, sideMax: 120, fwd: 0.3, k: 0.25 } },
  /**
   * 挥刀：以骑士为圆心、刀光那么大的扇形里，雾被往外扇。扇形里每隔 stepDeg 度、在半径的 rings 这几圈上各加一阵风
   * （speed，往外，打旋用），每阵风的范围 radius；同时把那里的雾往外推出 travel 像素左右（堆在刀光外面，过后流回来）。
   * 第二版 300 → 170；第四版「吹薄 clear」换成 travel
   */
  slash: { speed: 170, radius: 22, travel: 40, rings: [0.45, 0.8] as readonly number[], stepDeg: 12 },
  /** 零档射击、直线的招：沿弹道每隔 stepPx 加一阵往前的风（speed），范围 radius；子弹把雾往两边分开（side 像素 / 秒，前面的往前顶 fwd 倍） */
  shot: { speed: 140, radius: 12, side: 150, fwd: 0.5, k: 0.6, stepPx: 36 },
  /**
   * 爆炸（过热、油桶、铁柱、BOSS 的招……所有原来「吹开一个洞」的地方）：半径 R、力度 s（0~1）。
   * 中间 pushFrac × R 以内的雾被往外掀出 travel × R × s 左右（第四版：原来是直接吹薄，现在掀到圈外堆成一圈浓雾，过后流回来）；
   * burstFrac × R 以内往外冒（rate × s）；一圈上随机 jets 股强弱不一的气流（jetSpeed，范围 jetRadius，
   * 落在 jetRing × R 之间），圈边才不是一个正圆；inrushSec 秒后空气回吸一下（inrush = 0 时不吸）。maxRadius：再大的也按这个算。
   * 第二版：推得轻一点（rate 45 → 18、气流 120~440 → 60~200）、去掉回吸（会来回荡，像果冻）
   */
  blast: {
    pushFrac: 0.6, travel: 0.7, burstFrac: 0.4, rate: 18, jets: 10, jetSpeed: [60, 200] as [number, number], jetRadius: 24,
    jetRing: [0.55, 0.8] as [number, number], inrushSec: 0.45, inrush: 0, inrushFrac: 0.6, maxRadius: 360,
  },
} as const;

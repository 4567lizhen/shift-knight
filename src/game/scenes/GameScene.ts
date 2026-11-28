import Phaser from 'phaser';
import {
  BREAK, MISSILE, MODS, gearSpec,
  ACID, ARENA, BOSS, CHARGER, ELITE, ENEMIES, HEAT, OVERHEAT, PLAYER, RANGED, SERPENT, SHIFT, SHOVE, SPAWN, WORLD,
  type AttackSpec, type EnemyId, type EnemySpec,
} from '../../data/balance';
import { COLORS, ENEMY_TEXTURE } from '../../data/placeholders';
import { Corrosion, acidAt, acidSpans, layoutAcid, maskAt, maskInset, maskSpans, type AcidPool, type AlphaMask } from '../../rules/acid';
import { CircleShape, type ArenaShape } from '../../rules/arenaShape';
import { ForgeLevel } from '../forgeLevel';
import { bombStep, canGrab, dropBack, inTorch, inertia, welderStep, type BombState, type WelderState } from '../../rules/forgeEnemies';
import { FORGE, FORGE_HALF_EXTENT } from '../../data/forge';
import { Drivetrain } from '../../rules/drivetrain';
import { MAP } from '../../data/map';
import { advance } from '../runState';
import { SpinFx } from '../spinFx';
import { spinRuns } from '../../rules/spinRaster';
import { pointerLock } from '../pointerLock';
import { TUTORIAL } from '../../data/tutorial';
import { LEVELS } from '../../data/levels';
import { SCORE, ENDLESS } from '../../data/score';
import { ScoreKeeper, endlessScale } from '../../rules/score';
import { Serpent } from '../../rules/serpent';
import { recordBest } from '../../rules/levels';
import { updateProgress } from '../progress';
import { Village } from '../village';
import { hash } from '../../rules/pixelNoise';
import { VillageFx } from '../villageFx';
import type { MapNode } from '../../rules/runMap';
import { attackIntervalMul, chainNext, inChainZone, recallAt, zeroRange, zeroShotsDue } from '../../rules/mods';
import { DEG, TAU, facingSector, inSector, steer, wrapAngle } from '../../rules/geometry';
import { lightDirIndex, torchFlicker } from '../../rules/lightBands';
import { Combo, Progression } from '../../rules/progression';
import { Rng } from '../../rules/rng';
import { slashFrameAt, slashRuns, slashTotalFrames, type SlashRun, type SlashSpec } from '../../rules/slashRaster';
import { SpatialGrid } from '../../rules/spatialGrid';
import { SpawnDirector } from '../../rules/spawn';
import { baseStats, type PlayerStats } from '../../rules/stats';
import { UpgradeBook, picksForLevel, type UpgradeChoice } from '../../rules/upgrades';
import { FEEL } from '../../data/feel';
import { UI } from '../../data/hud';
import { ENEMY_ACTIONS, ENEMY_DEATH, ENEMY_SHADOW, KNIGHT_DIRS, ORB_SPRITE, PICKUPS } from '../../data/sprites';
import { ACID_LOOK, ATMOSPHERE, BACK_WALL, LIQUID, REFLECT, WALL_FOOT, CEILING, DECALS, DEPTH, ENEMY_GLOW, GROUND, HIGH_WALL, LIGHTING, MACHINERY, PIXEL, PROPS, WALL, WALL_GEARS } from '../../data/pixel';
import { Lighting, OLD_LIGHT, snap, ysort } from '../lighting';
import { CastShadows, type Caster } from '../castShadows';
import { setCursorMode } from '../cursor';
import { TurnTracker, type TurnSnapshot } from '../../rules/turning';
import { BreakProps, type Prop } from '../breakProps';
import { RasterFx } from '../rasterFx';
import { DeathFx } from '../deathFx';
import { launchFor, ringArrival, shoveAt, shoveFor, staggerDelay, type Shove } from '../../rules/deaths';
import { blastRuns, emberPoints, emberRuns, groundFireRuns, ringRuns } from '../../rules/burstRaster';
import { craterGlowRuns, craterRuns, dustRuns } from '../../rules/groundMarks';
import { SkateTrailFx } from '../skateTrailFx';
import { Flames } from '../flames';
import { Atmosphere } from '../atmosphere';
import { Reflections } from '../reflections';
import { PixelLayer, bakePixel, even } from '../pixelLayer';
import { ART, AUDIO, displayScale, originOf } from '../assets';
import { AudioBus } from '../audioBus';
import { Controls } from '../controls';
import { FeelDirector } from '../feel';
import { settings } from '../settings';
import { MusicEngine } from '../music';
import { ENGINE, MUSIC_FADE, SFX_LIMIT, SLASH_SFX, VO, VO_PRIORITY, VO_RULES } from '../../data/audio';

type MoveState = 'walk' | 'aim' | 'charge' | 'recover' | 'fire' | 'fuse' | 'boom';

interface Enemy {
  x: number;
  y: number;
  r: number;
  kind: EnemyId | 'boss';
  spec: EnemySpec | null;
  sprite: Phaser.GameObjects.Sprite;
  hp: number;
  maxHp: number;
  active: boolean;
  elite: boolean;
  speed: number;
  contact: number;
  energy: number;
  kvx: number;
  kvy: number;
  state: MoveState;
  stateT: number;
  dir: number;
  phase: number;
  fireT: number;
  flashT: number;
  dashHit: number;
  baseScale: number;
  /** 正在场地边缘显形（SPAWN.appear）：往场内慢慢走，碰不到骑士、也打不到；appearT 还剩几秒，appearSec 一共几秒 */
  entering: boolean;
  enterDir: number;
  appearT: number;
  appearSec: number;
  /** 受击挤压剩余时间（真实秒） */
  squashT: number;
  /** 这只怪的走路图编号（同一种怪可能有几个外观） */
  baseTex: string;
  /** 打不动（巨蛇的头在身体打爆之前）：打上去冒火星、当一声 */
  invuln?: boolean;
  /** 记分、记图鉴按这个种类算（巨蛇的一节身体 = 'serpent_seg'，蛇头 = 'serpent'）；没有就按 kind */
  scoreKind?: string;
  /** 发光件（<图编号>_glow），没有发光图的怪是 null */
  glow: Phaser.GameObjects.Image | null;
  /** 冲锋烟尘的累计（每秒 n 团 → 每帧整数团） */
  dustT: number;
  /** 当前动作图还要保持几秒；到 0 换回走路图 */
  actionT: number;
  /** 卡帧期间受击抖动剩余时间（真实秒） */
  jitterT: number;
  /** 被爆炸冲击波推开（没炸死的）：推多远、往哪推、还要等多久冲击波才到、推了多久；hop = 现在离地多高。null = 没在被推 */
  shove: (Shove & { dir: number; wait: number; t: number }) | null;
  hop: number;
  /** 锻造室：滚轮仔带惯性的速度；钩爪无人机手里抓了几颗零件 */
  mvx?: number;
  mvy?: number;
  carried?: number;
}

interface Fx {
  kind: 'arc' | 'ring' | 'line' | 'disc' | 'smear';
  x: number;
  y: number;
  dir: number;
  r: number;
  half: number;
  t: number;
  life: number;
  color: number;
  len: number;
  /** 刀光：从哪一侧挥向哪一侧（+1 / −1），用哪一档的颜色（0–4；-1 = 冲击波那一套），突刺最宽处（屏幕像素） */
  side: number;
  tone: number;
  width: number;
  /** 刀光：这一刀的锯齿和碎块长什么样；已经算好的那一帧（按色阶分好的横条），换帧才重算 */
  seed: number;
  runsFrame: number;
  runs: SlashRun[][];
}

const PARTIAL_POSES = new URLSearchParams(window.location.search).has('partialposes');
/** 调试对比用（?dirs4）：骑士只用东、南、西、北四张朝向图，看四向和八向差多少。2026-11-25 Jacky 在考虑要不要改四向 */
const DIRS4 = new URLSearchParams(window.location.search).has('dirs4');
/** 两个颜色按 k（0–1）混合 */
function mixColor(a: number, b: number, k: number): number {
  const t = Math.max(0, Math.min(1, k));
  const ch = (sh: number): number => Math.round(((a >> sh) & 0xff) + ((((b >> sh) & 0xff) - ((a >> sh) & 0xff)) * t));
  return (ch(16) << 16) | (ch(8) << 8) | ch(0);
}
const TURN_IDLE: TurnSnapshot = { kind: 'none', side: 0, lead: 0, entered: false, t: 0, fromHeading: 0, exited: false, recover: 0, recoverSide: 0 };

interface Hazard {
  /** shell 迫击炮弹；burn 烧地；spit 巨蛇吐的酸团（从 ox, oy 飞过来，落地炸开留一滩 puddle）；puddle 酸滩（骑士站进去每 0.5 秒掉一次血） */
  kind: 'shell' | 'burn' | 'spit' | 'puddle';
  /** 锻造室炉渣炮：炮弹落地留一摊铁水（不是酸），铁水滩也画成铁水色 */
  molten?: boolean;
  ox?: number;
  oy?: number;
  tick?: number;
  x: number;
  y: number;
  r: number;
  t: number;
  life: number;
  damage: number;
}

interface Orb {
  sprite: Phaser.GameObjects.Sprite;
  x: number;
  y: number;
  value: number;
  active: boolean;
  magnet: boolean;
  speed: number;
  /** 磁力炸弹：还要等几秒才飞回来（-1 = 普通零件）；捡到回血 */
  homing: number;
  heal: boolean;
  /** 进圈后蹦起来顿一下（PLAYER.orbPop）：已经蹦了几秒（-1 = 还没进圈）；蹦之前在地上的 y；平时的染色（闪白完了换回来） */
  pop: number;
  y0: number;
  tint: number;
}

interface BossBrain {
  e: Enemy;
  phase2: boolean;
  mode: 'chase' | 'aimCone' | 'aimCharge' | 'charge';
  modeT: number;
  aimDir: number;
  coneT: number;
  summonT: number;
  chargeT: number;
}

export interface RunSummary {
  victory: boolean;
  time: number;
  kills: number;
  level: number;
  maxCombo: number;
  overheats: number;
  /** 这一局的分数、这一关这个模式的最高分、是不是破了纪录 */
  score: number;
  best: number;
  newBest: boolean;
  /** 关卡选择开的局：第几关、普通 / 无尽（null = 调试参数开的局） */
  levelId: number | null;
  mode: 'normal' | 'endless';
  /** 普通模式通关：结算界面多一个「继续无尽模式」 */
  canEndless: boolean;
}

/** 关卡选择开的一关（每关单独打，2026-11-27）：当成地图上的最后一个节点，打赢 BOSS 就算通关 */
function levelNode(level: number): MapNode {
  const L = LEVELS[Math.max(0, Math.min(LEVELS.length - 1, level))];
  return { id: `L${L.id}`, kind: L.tutorial ? 'start' : 'fight', floor: L.floor, step: L.id, lane: 0, t0: 0, t1: null, next: [], last: true };
}

const params = new URLSearchParams(window.location.search);
const DEBUG = {
  seed: Number(params.get('seed') ?? Date.now() % 100000),
  startAt: Number(params.get('t') ?? 0),
  stress: Number(params.get('stress') ?? 0),
  god: params.has('god'),
  gear5: params.has('gear5'),
  /** ?view：静态地图观察器（开发者视角看整个场地：不刷怪、不打光、骑士藏起来；滚轮缩放、拖拽 / WASD 平移、R 复位、G 网格） */
  view: params.has('view'),
  /** ?boss：每一层一开打就快到 BOSS（离 BOSS 进场还有 3 秒） */
  boss: params.has('boss'),
};

const MAX_ENEMY_R = BOSS.radius;
/** 整张液体图的不透明度，按贴图编号缓存（读一次要几十毫秒） */
const MASK_CACHE = new Map<string, Uint8Array>();

export class GameScene extends Phaser.Scene {
  // —— 规则层 ——
  stats!: PlayerStats;
  drive!: Drivetrain;
  progression!: Progression;
  combo!: Combo;
  book!: UpgradeBook;
  private rng!: Rng;
  private director!: SpawnDirector;
  private grid!: SpatialGrid<Enemy>;

  // —— 骑士 ——
  kx = 0;
  ky = 0;
  heading = 0;
  hp = PLAYER.maxHp;
  private iframes = 0;
  private boostT = 0;
  /** 换挡节拍：升档光圈还剩几秒、降档变暗还剩几秒 */
  private shiftPulseT = 0;
  private shiftDipT = 0;
  /** 刀光左右交替挥 */
  private slashSide = 1;
  /** 转弯分级（缓转 / 急转 / 掉头），只影响画面 */
  private readonly turnTracker = new TurnTracker({
    gentleFrom: FEEL.turn.gentleDeg * DEG,
    gentleOut: FEEL.turn.gentleOutDeg * DEG,
    sharpFrom: FEEL.turn.sharpDeg * DEG,
    uturnFrom: FEEL.turn.uturnDeg * DEG,
    done: FEEL.turn.doneDeg * DEG,
    minHold: FEEL.turn.minHold,
    lead: { gentle: FEEL.turn.leadDeg.gentle * DEG, sharp: FEEL.turn.leadDeg.sharp * DEG, uturn: FEEL.turn.leadDeg.uturn * DEG },
    leadRate: FEEL.turn.leadRate,
    uturnLeadSec: FEEL.turn.uturnLeadSec,
    recoverSec: FEEL.turn.recoverSec,
    releaseSec: FEEL.turn.releaseSec,
  });
  private turn: TurnSnapshot = TURN_IDLE;
  private skidSparkT = 0;
  private skidPointT = 0;
  /** 这一次甩尾已经记了几个擦痕点（头几段画淡一点） */
  private skidCount = 0;
  /** 上一个擦痕点时两只滑轮的位置，null = 没在漂 */
  private skidPrev: { lx: number; ly: number; rx: number; ry: number } | null = null;
  /** 地上的擦痕（会淡掉）：每段一条短线 */
  private skids: { x0: number; y0: number; x1: number; y1: number; born: number; a: number }[] = [];
  private readonly poseOk = new Map<string, boolean>();
  /** 骑士现在用的是哪套姿势（前缀），null = 旧的滑行图 */
  private knightPose: string | null = null;
  /** 倾身的阶段：'in' 转弯中、'out' 回正前、'' 不是倾身 */
  private knightPhase = '';
  /** 骑士现在用的图（含朝向）；换图时才 setTexture / play */
  private knightTex = '';
  /** 正在播的一次性动作（换挡过渡、挥刀）的动画编号；播完回到按朝向挑图 */
  private knightClip: string | null = null;
  private knightDirLen = 0;
  /** 这一帧死了几只（击杀声一帧只放一次，按只数选档） */
  private frameKills = { n: 0, big: false };
  private dashT = 0;
  private dashId = 0;
  private knight!: Phaser.GameObjects.Sprite;
  private knightBaseScale = 1;
  /** 有 8 朝向像素骑士时 = 当前扇区号（见 KNIGHT_DIRS）；没有时 = null，退回单张 + 左右翻转 */
  private knightFacing: number | null = null;
  private knightFacing4: number | null = null;
  /** 用的是哪一套 8 朝向素材（KNIGHT_DIRS.prefixes 之一） */
  private knightPrefix: string | null = null;
  private flames!: Flames;
  private atmosphere!: Atmosphere;
  /** 场地形状：第二关锻造室是长方形拼接（forge），其余是圆 */
  private arena!: ArenaShape;
  /** 第二关锻造室：场地、传送带、锻造锤、蒸汽（src/game/forgeLevel.ts）；别的关是 null */
  private forge: ForgeLevel | null = null;
  /** 脚下火光的半径，0 = 不发光 */
  private flameLight = 0;

  // —— 世界 ——
  private enemies: Enemy[] = [];
  private active: Enemy[] = [];
  private orbs: Orb[] = [];
  private fx: Fx[] = [];
  private hazards: Hazard[] = [];
  private boss: BossBrain | null = null;
  /** 地上的腐蚀液（固定布局）、冒的泡、每摊下一个泡的倒计时 */
  private acid: AcidPool[] = [];
  private corrosion!: Corrosion;
  private bubbles: { x: number; y: number; r: number; t: number }[] = [];
  private bubbleT: number[] = [];
  private fizzT = 0;
  /** 在液里跑：下次荡波纹的倒计时，荡开的波纹 */
  private wadeT = 0;
  private ripples: { x: number; y: number; t: number; color: number }[] = [];
  /** 天花板水管：挂在哪一点的上空、精灵、漏液点（屏幕像素偏移）、下次滴的倒计时 */
  private ceilPipes: { fx: number; fy: number; sprite: Phaser.GameObjects.Image; leaks: { ox: number; oy: number; t: number }[] }[] = [];
  /** 正在下落的液滴（起点是漏液点的屏幕偏移，终点是地面）和落地溅开的小圈 */
  private drops: { pipe: number; leak: number; tx: number; ty: number; t: number }[] = [];
  private splashes: { x: number; y: number; t: number }[] = [];
  /** 按图算的毒液、积水（有美术的整张图才有）；毒液图没有时退回椭圆 */
  private acidMask: AlphaMask | null = null;
  private waterMask: AlphaMask | null = null;
  /** 液面倒影，和要当遮罩的液体层（现在是代码烤的毒液） */
  private reflections!: Reflections;
  private liquidLayers: (Phaser.GameObjects.RenderTexture | Phaser.GameObjects.Image)[] = [];
  /** 吹雾：离上次在雾里留洞过了多久 */
  private wakeT = 0;
  /** 场地边缘的暗光（东西南几面矮墙，LIGHTING.rim） */
  private rimLights: { x: number; y: number }[] = [];
  /** 墙上齿轮的咬合点：下次崩火花的倒计时、灯闪的剩余时间 */
  private gearSpots: { x: number; y: number; t: number; flash: number }[] = [];
  /** 砌进墙里的大齿轮轴心（常亮的暖色弱光） */
  private gearAxles: { x: number; y: number }[] = [];
  /** 怪的图编号 → 发光图编号（没有就是 null），免得每帧拼字符串查 */
  private glowKeys = new Map<string, string | null>();
  /** 背包蒸汽、过热预警火花的累计（每秒 n 团 → 每帧发整数团） */
  private steamT = 0;
  private warnSparkT = 0;
  /** 代码画的图形落到像素格上（见 PixelLayer） */
  private groundLayer!: PixelLayer;
  private fxLayer!: PixelLayer;
  private flamesBehind!: PixelLayer;
  private trailFx!: SkateTrailFx;
  /** 按像素算的升档 / 爆炸 / 焦痕 / 烧地特效，和它们自己的两层（骑士正下面、角色下面） */
  private rasterFx = new RasterFx();
  /** 旋风斩第二版的细碎粒子 */
  private readonly spinFx = new SpinFx();
  /** 敌人倒下的动画；deathWave = 正在结算的爆炸中心（这一刻炸死的按离它的远近依次倒） */
  private deaths!: DeathFx;
  private deathWave: { x: number; y: number; r: number; power: number; ringDelay: number } | null = null;
  /** 倒地声：攒着的只数、上一声的时刻（毫秒） */
  private fallAcc = { small: 0, big: 0 };
  private fallAt = -1e9;
  private underG!: Phaser.GameObjects.Graphics;
  private underLayer!: PixelLayer;
  private floorG!: Phaser.GameObjects.Graphics;
  private fxSeed = 0;
  /** 导弹冲刺还剩几秒；冲刺时每隔几帧往身后喷一股火 */
  private missileT = 0;
  /**
   * 这一关（世界地图上选的节点；null = 老的「一局打到底」，带调试参数直接开局时用）。clearing：关卡打完、正在回地图；
   * intro：开场骑士站起来、起跑（MAP.intro）
   */
  stage: MapNode | null = null;
  /** 关卡选择开的局：第几关（null = 调试参数 / 旧地图开的局）、普通还是无尽（2026-11-27） */
  levelId: number | null = null;
  mode: 'normal' | 'endless' = 'normal';
  /** 这一局开始时选的模式（普通模式打通后继续无尽，「再来一局」还是从普通模式开） */
  startMode: 'normal' | 'endless' = 'normal';
  /** 分数（src/rules/score.ts）：杀怪 × 连击，普通、无尽都算 */
  score = new ScoreKeeper(SCORE);
  /** 无尽模式从第几秒开始算难度（继续无尽时 = 通关那一刻）；这一刻起小怪生命多乘几 */
  private endlessAt = 0;
  private endlessHpMul = 1;
  /** 这一局杀了哪些怪（结束时并进图鉴存档，src/game/progress.ts） */
  private killKinds: Record<string, number> = {};
  /** 第一关 BOSS 污泥巨蛇（src/rules/serpent.ts）：规则、蛇头和每一节的敌人对象；钻出来之前地面震动的那几秒（洞的位置） */
  private serpent: Serpent | null = null;
  private serpentHead: Enemy | null = null;
  private serpentSegs: Enemy[] = [];
  private serpentRumble: { t: number; x: number; y: number; dustT: number } | null = null;
  /** 打蛇头「当」一声的节流（秒，真实时间） */
  private clangAt = -1;
  /** 这一层的难度（MAP.difficulty）；null = 调试直接开局的老规矩 */
  private floorDiff: { timeOffset: number; hpMul: number; bossHpMul: number } | null = null;
  private clearing: { t: number; rewarded: boolean } | null = null;
  private intro: { t: number; dashed: boolean; art: boolean } | null = null;
  /**
   * 新手教学关（村庄，TUTORIAL）：现在第几步、这一步过了多久、完成后还要停多久；转向穿过了几个圈；打倒了几个木头人；
   * 要重新立起来的木头人；降档那一步要先升过档才算；过热那一步临时加的发热倍数（结束时还原）
   */
  private tut: { step: number; pause: number; wp: number; kills: number; respawn: { x: number; y: number; t: number }[]; savedHeatMul: number | null } | null = null;
  /** 腐蚀液关掉（教学关里没有） */
  private acidOff = false;
  /** 村庄场景（教学关）；进村时藏起来的地牢的东西（出村时再显示） */
  private village: Village | null = null;
  private villageFx: VillageFx | null = null;
  private hiddenForVillage: Phaser.GameObjects.GameObject[] = [];
  /** 零档（零档射击改造）：现在的速度（降到 0 档后慢慢停）；按住 Shift 多久了、扫射了多久（-1 = 没在扫，真实秒）；子弹时间开着没 */
  private zeroV = 0;
  /** 骑士平滑灯的闪烁（追着 torchFlicker 的目标值走，见 renderLights） */
  private lampK = 1;
  private lampR = 0;
  /** 降到 0 档那一刻的速度、降档后滑了多久（MODS.zero.slideSec） */
  private zeroV0 = 0;
  private zeroSlideT = 0;
  private zeroHoldT = 0;
  private zeroFireT = -1;
  /** 这一轮零档扫射已经打了几发（MODS.zero.shots） */
  private zeroShotsFired = 0;
  /** 零档冷却圈：冷却中想进 0 档的红闪、冷却好了的白闪还剩几秒（真实时间）；圈中间的换弹图标 */
  private zeroDenyT = 0;
  private zeroReadyT = 0;
  private zeroIcon: Phaser.GameObjects.Image | null = null;
  /** 上一声零档枪声的时刻（秒，真实时间） */
  private zeroSfxAt = -1;
  private bulletTime = false;
  private zeroCharging = false;
  /** 零档扫射的曳光（世界坐标，剩几秒，真实时间） */
  private tracers: { x0: number; y0: number; x1: number; y1: number; t: number }[] = [];
  /** 连锁斩击进行中（过热斩击 3 级） */
  private chain: { phase: 'hop' | 'pause'; t: number; fromX: number; fromY: number; target: Enemy; dir: number; hops: number; hit: Set<Enemy> } | null = null;
  /** 身前的连锁指示区里现在有没有能砍的（画指示区用）；连锁冷却还剩几秒、充满后闪的计时（真实秒） */
  private chainReady = false;
  private chainCd = 0;
  private chainBlinkT = 0;
  /** 升档斩击（过热斩击 1 级）还冲几秒 */
  /** 旋风斩这一次往哪边转（每次换一边） */
  private spinSide: 1 | -1 = 1;
  /** 磁力炸弹（火箭冲刺 2 级）：这一刻掉的零件炸完要飞回来、能回血 */
  private magnetDrops = false;
  /** 冲击波回收（火箭冲刺 3 级）的环 */
  private recalls: { x: number; y: number; r0: number; t: number; dmg: number; hit: Set<Enemy>; seed: number; back?: boolean }[] = [];
  /** 骑士正在死（FEEL.playerDeath）：往前扑、打滚、咽气，播完才真正结束这一局 */
  private dying: { t: number; x0: number; y0: number; dir: number; art: boolean; spin: number; breathed: boolean; oy: number } | null = null;
  private missileJetT = 0;
  private breakProps!: BreakProps;
  /** 爆炸的闪光：亮一下就灭 */
  private blastLights: { x: number; y: number; t: number }[] = [];
  private pickupSmall: string[] = [];
  private pickupSeq = 0;
  private slashSeed = 0;
  private groundG!: Phaser.GameObjects.Graphics;
  private fxG!: Phaser.GameObjects.Graphics;
  private feel!: FeelDirector;
  private realDt = 1 / 60;
  /** 光照图；LIGHTING.enabled 为 false 时没有 */
  private lighting: Lighting | null = null;
  /** 会动的影子（光影第二步）：跟着这一帧的灯投 */
  private castShadows: CastShadows | null = null;
  /** 方向圈现在多大（屏幕像素，慢慢靠向普攻距离 / 射程）；爆炸那一下从多大收回来；表针在哪（给地上那盏小灯） */
  private ringR = 0;
  private ringBurst: { r: number; t: number } | null = null;
  private needleAt: { x: number; y: number; k: number } | null = null;
  /** 现在用的是哪种鼠标（game = 藏起来，menu = 像素指针） */
  private cursorMode: 'game' | 'menu' | null = null;
  /** 会发光的场景道具（世界坐标） */
  private propLights: { x: number; y: number; r: number; color: number }[] = [];
  /** 过热闪光剩余秒数（真实时间） */
  private overheatFlashT = 0;
  controls!: Controls;
  audio!: AudioBus;
  music!: MusicEngine;

  // —— 计时与统计 ——
  elapsed = 0;
  kills = 0;
  maxCombo = 0;
  overheats = 0;
  private attackT = 0;
  private pendingHits: { t: number; dir: number; atk: AttackSpec; reach: number }[] = [];
  private orbStreak = 0;
  private orbStreakT = 0;
  private lastShiftVoiceAt = -999;
  private pendingLevels = 0;
  /** 这一级还要选的几次（先普通的、再机械改造），见 rules/upgrades.ts picksForLevel */
  private pickQueue: ('base' | 'mod')[] = [];
  ended = false;
  bossSpawned = false;
  /** BOSS 已倒下、等结算的那一小段：不再弹升级、骑士不再受伤 */
  private winning = false;

  constructor() {
    super('game');
  }

  create(data?: { node?: MapNode; level?: number; mode?: 'normal' | 'endless' }): void {
    this.levelId = data?.level ?? null;
    this.mode = data?.mode ?? 'normal';
    this.startMode = this.mode;
    this.stage = data?.node ?? (this.levelId !== null ? levelNode(this.levelId) : null);
    // 第二关锻造室：长方形拼接的场地 + 传送带、锻造锤、蒸汽；其余照旧是圆
    this.forge = (this.stage?.floor ?? 0) === 2 ? new ForgeLevel(this, WORLD.cx, WORLD.cy, DEBUG.seed) : null;
    this.arena = this.forge?.shape ?? new CircleShape(WORLD.cx, WORLD.cy, ARENA.radius);
    this.score = new ScoreKeeper(SCORE);
    this.killKinds = {};
    this.endlessAt = 0;
    this.endlessHpMul = 1;
    this.serpent = null;
    this.serpentHead = null;
    this.serpentSegs = [];
    this.serpentRumble = null;
    this.markEntered();
    this.clearing = null;
    this.intro = null;
    this.stats = baseStats();
    if (DEBUG.gear5) this.stats.maxGear = 5;
    this.drive = new Drivetrain(() => this.stats);
    this.progression = new Progression();
    this.combo = new Combo(PLAYER.comboWindowSec);
    this.book = new UpgradeBook();
    this.rng = new Rng(DEBUG.seed);
    this.director = new SpawnDirector(0, this.stage?.floor ?? 1);
    this.floorDiff = null;
    this.grid = new SpatialGrid<Enemy>(WORLD.width, WORLD.height, WORLD.gridCell, MAX_ENEMY_R);
    this.enemies = [];
    this.active = [];
    this.orbs = [];
    this.fx = [];
    this.hazards = [];
    this.pendingHits = [];
    this.boss = null;
    this.elapsed = DEBUG.startAt;
    this.kills = 0;
    this.maxCombo = 0;
    this.overheats = 0;
    this.attackT = 0;
    this.ended = false;
    this.dying = null;
    this.zeroV = 0;
    this.zeroV0 = 0;
    this.zeroSlideT = 0;
    this.zeroHoldT = 0;
    this.zeroFireT = -1;
    this.zeroShotsFired = 0;
    this.zeroDenyT = 0;
    this.zeroReadyT = 0;
    this.bulletTime = false;
    this.zeroCharging = false;
    this.tracers = [];
    this.chain = null;
    this.chainCd = 0;
    this.chainBlinkT = 0;
    this.magnetDrops = false;
    this.recalls = [];
    this.bossSpawned = false;
    this.winning = false;
    this.pendingLevels = 0;
    this.pickQueue = [];
    this.iframes = 0;
    this.boostT = 0;
    this.dashT = 0;
    this.hp = this.stats.maxHp;
    this.kx = this.forge?.startX ?? WORLD.cx;
    this.ky = this.forge?.startY ?? WORLD.cy;
    this.heading = -Math.PI / 2;
    this.acid = this.forge ? [] : layoutAcid(new Rng(ACID.seed), {
      cx: WORLD.cx,
      cy: WORLD.cy,
      arenaRadius: ARENA.radius,
      count: ACID.count,
      ring: ACID.ring,
      centerClear: ACID.centerClear,
      wallClear: ACID.wallClear,
      // 2026-11-27 去掉了出入口，毒液不用再给出入口让位
      gateAngles: [],
      gateClearRad: 0,
      minGap: ACID.minGap,
      size: ACID.size,
      squash: ACID.squash,
      blobs: ACID.blobs,
    });
    this.corrosion = new Corrosion(ACID.dps);
    this.bubbles = [];
    this.bubbleT = this.acid.map(() => Math.random());
    this.fizzT = 0;
    this.wadeT = 0;
    this.ripples = [];
    this.steamT = 0;
    this.warnSparkT = 0;

    // 场外：暗色碎石地；场内：石板地（圆形遮罩）
    // 场外地面往外多铺一屏：镜头前置 + 震屏时会看到世界边界以外
    const pad = Math.max(this.scale.width, this.scale.height);
    this.add.rectangle(-pad, -pad, WORLD.width + pad * 2, WORLD.height + pad * 2, COLORS.outside).setOrigin(0).setDepth(-12);
    const maskShape = this.make.graphics({ x: 0, y: 0 }, false);
    maskShape.fillStyle(0xffffff).fillCircle(WORLD.cx, WORLD.cy, ARENA.radius + 4);
    // 像素地面自己按美术像素裁成圆（完美像素）；退回旧地面时才用屏幕分辨率的遮罩
    if (this.forge) this.forge.buildStatic();
    else if (!this.makePixelFloor()) {
      this.add.tileSprite(0, 0, WORLD.width, WORLD.height, 'tile_ground_stone')
        .setOrigin(0, 0)
        .setTileScale(displayScale(this, 'tile_ground_stone'))
        .setDepth(-10)
        .setMask(maskShape.createGeometryMask());
    }
    this.liquidLayers = [];
    this.setupLiquids();
    this.reflections = new Reflections(this, REFLECT.depth);
    // 地面零碎是地牢的（排水格、苔藓），锻造室不撒
    if (!this.forge) this.scatterDecals();
    this.scatterProps();
    this.groundG = this.add.graphics().setDepth(-5);
    this.groundLayer = new PixelLayer(this, this.groundG, -5);
    // 围墙不会动：画一次，烤成像素格上的贴图
    // 锻造室的墙在 forge.buildStatic() 里画了；这些是地牢（圆）的墙、齿轮、天花板水管
    if (this.forge) {
      this.ceilPipes = [];
      this.drops = [];
      this.splashes = [];
      this.rimLights = [];
      this.gearSpots = [];
      this.gearAxles = [];
    } else {
      const wall = this.add.graphics();
      this.drawWalls(wall);
      this.placeWallSprites();
      this.placeHighWall();
      this.placeBackWall();
      this.placeGears();
      this.placeCeiling();
      this.placeRimLights();
      const ext = ARENA.radius + ARENA.wallThickness + ARENA.spawnOutside + 160 + ARENA.gateWidth;
      bakePixel(this, wall, WORLD.cx - ext, WORLD.cy - ext, ext * 2, ext * 2, 12);
    }

    this.knightPrefix = KNIGHT_DIRS.prefixes.find((p) => this.textures.exists(p + 'east')) ?? null;
    this.knightFacing = this.knightPrefix ? facingSector(this.heading, KNIGHT_DIRS.names.length, null, 0) : null;
    const kTex = this.knightPrefix ? this.knightPrefix + KNIGHT_DIRS.names[this.knightFacing!] : this.textures.exists('knight_run') ? 'knight_run' : 'knight';
    this.knight = this.add.sprite(this.kx, this.ky, kTex).setDepth(10);
    this.knightBaseScale = displayScale(this, kTex);
    this.knight.setScale(this.knightBaseScale).setOrigin(...originOf(kTex));
    if (this.knightStill()) this.knight.setFrame(KNIGHT_DIRS.glideStill.frame);
    else if (this.anims.exists(`${kTex}:loop`)) this.knight.play(`${kTex}:loop`);
    this.knightTex = kTex;
    this.knightDirLen = this.knightFacing !== null ? KNIGHT_DIRS.names[this.knightFacing].length : 0;
    this.turnTracker.reset();
    this.turn = TURN_IDLE;
    this.skidPrev = null;
    this.skids = [];

    this.fxG = this.add.graphics().setDepth(20);
    this.fxLayer = new PixelLayer(this, this.fxG, 20);
    this.lighting = LIGHTING.enabled && !DEBUG.view ? new Lighting(this) : null;
    if (this.lighting && this.forge) {
      this.lighting.noClip = true;
      this.lighting.ambient = FORGE.ambient.main;
      this.lighting.groundAmbient = FORGE.ambient.ground;
    }
    // 骑士的灯（蛋形、会扩缩一档）几种半径 × 各个朝向的图先画好，免得第一次转身时卡一下
    const KS = LIGHTING.pixel.stepArt * PIXEL.scale;
    // 平滑灯（LIGHTING.knight.smooth）用一张平滑贴图转着画，不用先画像素朝向图
    if (!LIGHTING.knight.smooth) this.lighting?.prewarmDir([-1, 0, 1].map((k) => LIGHTING.knight.radius + k * KS));
    // 会动的影子：站立物体下面、地面那张光照图下面一点（影子也被地面光照压暗）
    this.castShadows = this.lighting && !OLD_LIGHT ? new CastShadows(this, DEPTH.actors - 0.02) : null;
    this.flames = new Flames(this, LIGHTING.depth + 1);
    // 火带：地面光照图之上、所有角色之下
    this.trailFx = new SkateTrailFx(this, DEPTH.actors - 0.005);
    this.atmosphere = new Atmosphere(this, this.lighting);
    this.flameLight = 0;
    this.overheatFlashT = 0;
    this.feel = new FeelDirector(this, this.kx, this.ky, this.forge ? FORGE_HALF_EXTENT + 100 : undefined);
    this.feel.glowLayer.add(this.flames.emitter);
    // 朝屏幕下方跑时的火：画在骑士下面一点（被身体挡住），同样叠加发光。骑士的前后每帧按位置排，这一层每帧跟着（见 faceKnight 前面那行）
    this.flamesBehind = this.feel.addLayer(new PixelLayer(this, this.flames.behind, this.knight.depth).setBlendMode(Phaser.BlendModes.ADD));
    // 升档的冲击环、喷火画在骑士正下面（跟着骑士的前后）；烧地的火画在所有角色下面
    this.rasterFx = new RasterFx();
    this.deaths = new DeathFx(this);
    this.deathWave = null;
    this.missileT = 0;
    this.underG = this.add.graphics();
    this.underLayer = this.feel.addLayer(new PixelLayer(this, this.underG, this.knight.depth));
    this.floorG = this.add.graphics();
    this.feel.addLayer(new PixelLayer(this, this.floorG, DEPTH.actors - 0.004));
    this.cameras.main.centerOn(this.kx, this.ky).setZoom(1).setRotation(0);

    this.controls = new Controls(this, () => this.stats.holdThresholdSec);
    this.audio = new AudioBus(this);
    this.music = new MusicEngine(this);
    if (!this.music.start('music_main')) this.audio.playMusic('music_main');

    if (DEBUG.stress > 0) {
      for (let i = 0; i < DEBUG.stress; i++) {
        const a = this.rng.range(0, Math.PI * 2);
        const d = this.rng.range(250, 900);
        this.spawnEnemy(i % 4 === 0 ? 'rivet_goblin' : 'cog_rat', false, this.kx + Math.cos(a) * d, this.ky + Math.sin(a) * d);
      }
    }

    if (DEBUG.view) {
      this.setupViewer();
      return;
    }
    this.scene.stop('hud');
    this.scene.launch('hud');
    // 世界地图：开第一关；之后每关打完这个场景睡着，地图选好下一关再叫醒（带着节点）
    if (this.stage) this.startStage(this.stage, true);
    const onWake = (_sys: unknown, d?: { node?: MapNode }): void => {
      this.away = false;
      if (d?.node) this.startStage(d.node, false);
    };
    this.events.on('wake', onWake);
    this.events.once('shutdown', () => this.events.off('wake', onWake));
    // 鼠标：游戏进行中藏起来（方向圈代替），暂停 / 选升级 / 去地图 / 退出时换回菜单指针（2026-11-26 Jacky）
    const toMenu = (): void => this.setCursor('menu');
    const toGame = (): void => this.setCursor('game');
    this.events.on('pause', toMenu);
    this.events.on('sleep', toMenu);
    this.events.on('resume', toGame);
    this.events.on('wake', toGame);
    this.events.once('shutdown', () => {
      this.events.off('pause', toMenu);
      this.events.off('sleep', toMenu);
      this.events.off('resume', toGame);
      this.events.off('wake', toGame);
      setCursorMode(this, 'menu');
      pointerLock.setWanted(false);
    });
    this.cursorMode = null;
    this.lastShiftVoiceAt = -999;
    this.events.once('shutdown', () => {
      this.audio.destroy();
      this.music.stop();
    });
  }

  // ———————————————————————————— 主循环 ————————————————————————————

  override update(_time: number, deltaMs: number): void {
    const realDt = Math.min(deltaMs / 1000, 1 / 20);
    this.realDt = realDt;
    if (this.viewer) {
      this.updateViewer(realDt);
      return;
    }
    this.controls.tick(realDt);
    if (this.ended) {
      // 结算后镜头和残留特效继续动（BOSS 死亡的慢动作要播完）
      this.feel.frame(realDt);
      this.feel.camera(realDt, this.kx, this.ky, this.heading, 1, this.cameraLift());
      this.feel.drawMarks(realDt);
      this.feel.renderParticles();
      this.groundLayer.render();
      this.fxLayer.render();
      this.forge?.render(this.kx, this.ky);
      this.renderLights(realDt);
      return;
    }
    const dt = this.feel.frame(realDt);
    this.elapsed += dt;
    if (this.intro) this.updateIntro(dt);
    if (this.tut && !this.intro) this.updateTutorial(dt);
    this.villageFx?.update(realDt);
    if (this.stage && !this.clearing && !this.dying && this.stage.t1 !== null && this.elapsed >= this.stage.t1) this.stageClear();
    if (this.clearing) this.updateClearing(dt);

    if (this.dying) this.updateDying(dt);
    else this.updateKnight(dt);
    this.updateAcid(dt);
    if (this.ended) return;
    this.rebuildGrid();
    this.updateEnemies(dt);
    if (this.boss) this.updateBoss(dt);
    if (this.serpent || this.serpentRumble) this.updateSerpent(dt);
    if (!this.dying) this.updateAttack(dt);
    this.breakProps.update(dt, this.elapsed, this.kx, this.ky);
    this.updateHazards(dt);
    if (this.forge) this.updateForge(dt);
    this.updateGears(dt);
    if (!this.dying) this.updateOrbs(dt);
    this.updateSpawning(dt);
    this.combo.update(dt);
    this.maxCombo = Math.max(this.maxCombo, this.combo.count);
    this.draw(dt);
    this.flushKillSfx();
    const fell = this.deaths.update(dt, this.realDt, this.realDt * this.feel.slowFactor);
    this.playFallSfx(fell);
    for (const p of fell.dust) this.landDust(p.x, p.y, p.r, p.dir);
    this.flameLight = this.flames.update(dt, this.knight.x, this.knight.y, this.heading, this.drive.gear, this.drive.locked || !!this.dying || (!!this.intro && !this.intro.dashed), this.dying || this.intro ? 0 : this.holdForFlames());
    this.trailFx.update(this.elapsed, this.skatePos(), this.drive.gear, !this.drive.locked && !this.dying && !(this.intro && !this.intro.dashed));
    this.trailFx.draw(this.elapsed, this.drive.gear);
    this.updateBody(dt);
    this.feel.motion(dt, this.knight, this.drive.gear, this.heading, this.heatColor());
    this.feel.camera(realDt, this.kx, this.ky, this.heading, this.drive.gear, this.cameraLift());
    this.blowFog(dt);
    this.atmosphere.update(dt);
    this.updateCeiling(dt);
    this.reflections.render(this.reflectCandidates(), this.liquidLayers, this.elapsed);
    this.feel.drawMarks(realDt);
    this.feel.renderParticles();
    this.groundLayer.render();
    this.fxLayer.render();
    this.forge?.render(this.kx, this.ky);
    this.trailFx.layer.render();
    this.renderLights(realDt);
    this.music.apply({ gear: this.drive.gear, heatFrac: this.drive.heatFrac, locked: this.drive.locked, timeScale: this.feel.timeScale, ducked: false });
    this.updateLoops();
  }

  /** 引擎声跟着档位变调变响；过热锁档时引擎压低、叠上冷却的嘶嘶声 */
  private updateLoops(): void {
    // 刚切去地图的这一帧：loops 已经停了，别在帧尾又把引擎声打开
    if (this.away) return;
    const g = this.drive.gear - 1;
    const locked = this.drive.locked;
    this.audio.setLoop('sfx_engine_loop', true, {
      rate: locked ? ENGINE.lockedRate : ENGINE.rateBase * Math.pow(2, (ENGINE.semitonesPerGear * g) / 12) + ENGINE.holdRateBoost * this.holdForFlames(),
      volume: locked ? ENGINE.lockedVolume : ENGINE.volumeBase + ENGINE.volumePerGear * g,
    });
    this.audio.setLoop('sfx_cooldown', locked);
  }

  /** 全屏闪光（设置里可以关） */
  private flash(ms: number, r: number, g: number, b: number): void {
    if (settings().flashes) this.cameras.main.flash(ms, r, g, b);
  }

  /** 暂停、升级弹窗时压低音乐（HUD 也会调） */
  setDucked(on: boolean): void {
    if (on) this.audio.stopLoops();
    this.music.apply({ gear: this.drive.gear, heatFrac: this.drive.heatFrac, locked: this.drive.locked, timeScale: 1, ducked: on });
  }

  private heatColor(): number {
    const heat = this.drive.heatFrac;
    const C = Phaser.Display.Color;
    const c = heat < 0.5
      ? C.Interpolate.ColorWithColor(C.ValueToColor(COLORS.heat0), C.ValueToColor(COLORS.heat1), 100, heat * 200)
      : C.Interpolate.ColorWithColor(C.ValueToColor(COLORS.heat1), C.ValueToColor(COLORS.heat2), 100, (heat - 0.5) * 200);
    return C.GetColor(c.r, c.g, c.b);
  }

  // ———————————————————————————— 骑士 ————————————————————————————

  private updateKnight(dt: number): void {
    for (const cmd of this.controls.pollShift()) {
      if (cmd === 'up') {
        // 长按 Shift 在任何档位都是升档（零档射击改成停稳自动开火，不再占用长按；2026-11-26 Jacky）
        this.onUpshift();
      } else if (this.drive.gear === 0) {
        // 零档里短按：回 1 档
        this.onUpshift();
      } else if (this.drive.zeroDenied()) {
        // 零档射击还在冷却：进不去，档位表抖一下、冷却圈闪红、提示音（2026-11-27 Jacky）
        this.zeroDenyT = MODS.zero.cdRing.denySec;
        this.events.emit('gaugedeny');
        this.sfxOr('sfx_zero_denied', 'sfx_heat_warning', { volume: 0.8 });
      } else if (this.drive.shiftDown()) {
        if (this.drive.gear === 0) {
          this.sfxOr('sfx_gear_zero', 'sfx_downshift');
          // 进 0 档急冷（热量在 drivetrain 里降）：冷却音 + 背包喷一大团蒸汽
          if (this.stats.zeroLv >= 1) {
            this.sfxOr('sfx_zero_cool', 'sfx_downshift', { volume: 0.9 });
            const c = this.corePos();
            this.feel.steam(c.x, c.y, MODS.zero.quenchPuff, 14);
          }
        }
        this.audio.sfx('sfx_downshift');
        this.feel.steam(this.kx - Math.cos(this.heading) * FEEL.flame.back, this.ky + FEEL.flame.lift, FEEL.body.downshiftPuff, 10);
        // 降档：光圈收一下，镜头往前轻轻一顿
        this.shiftDipT = FEEL.shiftBeat.dip.sec;
        this.feel.punch(this.heading, FEEL.punch.downshift);
      }
    }

    this.updateZero(this.realDt);
    for (const ev of this.drive.update(dt, this.controls.pendingTap())) {
      if (ev.type === 'overheat') this.overheat(ev.gear);
      else if (ev.type === 'unlocked') {
        // 又能换挡了：背包崩一圈火花（原来是屏幕大字 SHIFT READY）
        const c = this.corePos();
        this.feel.sparkle(c.x, c.y, FEEL.body.readySparks, [0xffffff, COLORS.heat0]);
        this.announce('SHIFT READY', COLORS.heat0, 26);
      }
      else if (ev.type === 'warn' && ev.on) this.audio.sfx('sfx_heat_warning');
    }

    const gear = gearSpec(this.drive.gear);
    if (this.chain) this.updateChain(this.realDt);
    else this.moveKnight(dt, gear);
    if (this.iframes > 0) this.iframes -= dt;
    if (this.stats.regenPerSec > 0) this.hp = Math.min(this.stats.maxHp, this.hp + this.stats.regenPerSec * dt);
    // 连锁斩击的冷却（真实时间）：转满那一下点线闪几下
    if (this.chainCd > 0) {
      this.chainCd = Math.max(0, this.chainCd - this.realDt);
      if (this.chainCd === 0) this.chainBlinkT = MODS.slash.readyBlinks * 2 * MODS.slash.blinkSec;
    }
    this.chainBlinkT = Math.max(0, this.chainBlinkT - this.realDt);
    this.placeKnight(dt);
    // 连锁中：骑士画到压暗层和光照上面，在怪堆里一眼看得见
    if (this.chain) {
      this.knight.setDepth(21).setAlpha(1);
      this.flamesBehind.setDepth(20.9);
    }
  }

  private moveKnight(dt: number, gear: ReturnType<typeof gearSpec>): void {
    const target = this.controls.targetAngle(this.kx, this.ky);
    // 转弯分级要看转之前还差多少度
    this.turn = this.turnTracker.update(dt, this.heading, target);
    const turnRate = this.missileT > 0 ? MISSILE.turnDegPerSec : gear.turnDegPerSec;
    if (target !== null) this.heading = steer(this.heading, target, turnRate * DEG, dt);

    let speed = gear.speed;
    if (this.boostT > 0) {
      this.boostT -= dt;
      speed *= 1 + SHIFT.upshiftBoost;
    }
    if (this.dashT > 0) {
      this.dashT -= dt;
      speed *= 1 + SHIFT.dashBoost;
    }
    if (this.missileT > 0) speed = MISSILE.speed;
    // 零档：从降档那一刻的速度往前滑 slideSec 秒、越滑越慢。滑行按真实时间走（3 级子弹时间只慢别人，不然会滑 5 倍那么久）
    let moveDt = dt;
    if (this.drive.gear === 0) {
      const Z = MODS.zero;
      if (this.bulletTime) moveDt = this.realDt;
      this.zeroSlideT += moveDt;
      const k = Math.min(1, this.zeroSlideT / Z.slideSec);
      this.zeroV = this.zeroV0 * Math.pow(1 - k, Z.slideEase);
      speed = this.zeroV;
    } else {
      this.zeroV = speed;
      this.zeroV0 = speed;
      this.zeroSlideT = 0;
    }
    let nx = this.kx + Math.cos(this.heading) * speed * moveDt;
    let ny = this.ky + Math.sin(this.heading) * speed * moveDt;
    // 锻造室：传送带带着走、被锤子砸飞（只推着走，不改朝向）
    if (this.forge && !this.intro) {
      const f = this.forge.carry(this.kx, this.ky, moveDt);
      nx += f.x;
      ny += f.y;
    }
    const c = this.arena.clamp(nx, ny, PLAYER.radius);
    this.kx = c.x;
    this.ky = c.y;
    if (this.village) {
      const v = this.village.confine(this.kx, this.ky, PLAYER.radius);
      this.kx = v.x;
      this.ky = v.y;
    }
    if (this.missileT > 0) this.flyMissile(dt, c.hit);
  }

  private placeKnight(dt: number): void {
    // 滑行起伏：按整格上下动，像素不会被切开
    const B = KNIGHT_DIRS.glideBob;
    const bob = this.knightTex.startsWith(B.prefix) && !this.knight.anims.isPlaying ? Math.round(Math.sin(this.elapsed * Math.PI * 2 * B.hz)) * B.artPx * PIXEL.scale : 0;
    this.knight.setPosition(snap(this.kx), snap(this.ky) + bob).setDepth(ysort(this.ky));
    this.flamesBehind.setDepth(this.knight.depth - 2e-4);
    this.underLayer.setDepth(this.knight.depth - 3e-4);
    // 开场在播起身图时不换图
    if (!this.intro?.art) this.faceKnight();
    // 滑行循环按档位放慢 / 加快（别的姿势照原速）
    const SR = KNIGHT_DIRS.poses.skateRate;
    if (!this.knightClip) this.knight.anims.timeScale = this.knightPose === KNIGHT_DIRS.poses.skate ? SR[Math.max(0, Math.min(SR.length - 1, this.drive.gear - 1))] : 1;
    this.turnEffects(dt);
    this.knight.setAlpha(this.iframes > 0 && Math.floor(this.iframes * 20) % 2 === 0 ? 0.45 : 1);
  }

  /** 8 朝向素材：按朝向换图，接着当前帧号播，步子不断；没有就左右翻转 */
  /** 滑行素材用固定姿势（见 KNIGHT_DIRS.glideStill） */
  private knightStill(): boolean {
    return KNIGHT_DIRS.glideStill.enabled && this.knightPrefix === KNIGHT_DIRS.glideBob.prefix;
  }

  /** 够快才甩尾：急转 / 掉头并且档位 ≥ driftFromGear（低档转得快、跑得慢，只倾身） */
  private sliding(): boolean {
    return (this.turn.kind === 'sharp' || this.turn.kind === 'uturn') && this.drive.gear >= FEEL.turn.driftFromGear;
  }

  /**
   * 骑士这一帧用哪套姿势：按转弯分级和档位，从最合适的往下找第一个有图的前缀（见 KNIGHT_DIRS.poses）。
   * 都没有就返回 null，用原来的滑行图。
   */
  private knightPosePrefix(dirName: string): string | null {
    const P = KNIGHT_DIRS.poses;
    const list: string[] = [];
    if (this.turn.kind !== 'none') {
      const side = this.turn.side > 0 ? 'r' : 'l';
      if (this.sliding()) list.push(P.drift[side]);
      list.push(P.bank[side]);
    } else if (this.turn.recover > 0 && this.turn.recoverSide !== 0) {
      // 甩尾刚结束：先退回倾身，再回正
      list.push(P.bank[this.turn.recoverSide > 0 ? 'r' : 'l']);
    }
    if (this.drive.gear >= P.dashFromGear) list.push(P.dash, P.sprint);
    else if (this.drive.gear >= P.sprintFromGear) list.push(P.sprint);
    list.push(P.skate);
    return list.find((pre) => this.poseReady(pre) && this.textures.exists(pre + dirName)) ?? null;
  }

  /**
   * 一套姿势要 8 个朝向都有图才启用：只有几个朝向有图时，转个身就在新旧两种画法之间跳。
   * 网址带 ?partialposes 时有一张用一张（美术先出一个朝向的小样，主线接进来看的时候用）。
   */
  private poseReady(prefix: string): boolean {
    if (PARTIAL_POSES) return true;
    let ok = this.poseOk.get(prefix);
    if (ok === undefined) {
      ok = KNIGHT_DIRS.names.every((n) => this.textures.exists(prefix + n));
      this.poseOk.set(prefix, ok);
    }
    return ok;
  }

  private faceKnight(): void {
    if (this.knightFacing === null) {
      this.knight.setFlipX(Math.cos(this.heading) < 0);
      return;
    }
    const n = KNIGHT_DIRS.names.length;
    // 画面朝向 = 行进方向 + 转弯时的超前量（急转时身体先转过去）
    const face = this.heading + (this.sliding() ? this.turn.lead : 0);
    if (DIRS4) {
      this.knightFacing4 = facingSector(face, 4, this.knightFacing4, KNIGHT_DIRS.hysteresisDeg * DEG);
      this.knightFacing = this.knightFacing4 * (n / 4);
    } else {
      this.knightFacing = facingSector(face, n, this.knightFacing, KNIGHT_DIRS.hysteresisDeg * DEG);
    }
    const dirName = KNIGHT_DIRS.names[this.knightFacing];
    const pose = this.knightPosePrefix(dirName);
    // 一次性动作还在播：不换图
    if (this.knightClip) {
      if (this.knight.anims.isPlaying && this.knight.anims.currentAnim?.key === this.knightClip) return;
      this.knightClip = null;
      this.knightTex = '';
    }
    // 零档停稳：刹停的静止姿势（KNIGHT_DIRS.poses.stop），不播滑行循环（2026-11-26 Jacky：停着时不要「原地踏步」）
    const ST = KNIGHT_DIRS.poses.stop;
    if (this.zeroStopped() && this.textures.exists(ST.prefix + dirName)) {
      const tex = ST.prefix + dirName;
      if (this.knightTex !== tex || this.knightPhase !== 'stop') {
        this.knight.anims.stop();
        this.knight.setTexture(tex, ST.frame).setOrigin(...originOf(tex));
        this.knightTex = tex;
        this.knightPhase = 'stop';
        this.knightDirLen = dirName.length;
      }
      this.knightPose = null;
      return;
    }
    // 换了一套直行姿势（滑行 / 前探 / 冲刺）：先播过渡
    const P = KNIGHT_DIRS.poses;
    const fam = (p: string | null): number => (p === P.skate ? 1 : p === P.sprint ? 2 : p === P.dash ? 3 : 0);
    const from = fam(this.knightPose);
    const to = fam(pose);
    if (from && to && from !== to) {
      const clip = to > from ? (to === 2 ? P.shiftUp1 : P.shiftUp2) : to === 1 ? P.shiftDown : null;
      this.knightPose = pose;
      if (clip && this.playKnightClip(clip)) return;
    }
    const tex = `${pose ?? this.knightPrefix}${dirName}`;
    // 倾身分两段：转的时候从浅倾播到全倾并停住（in）；转完回正前退回浅倾（out）
    const isBank = pose === KNIGHT_DIRS.poses.bank.l || pose === KNIGHT_DIRS.poses.bank.r;
    const phase = !isBank ? '' : this.turn.kind !== 'none' ? 'in' : 'out';
    if ((tex === this.knightTex && phase === this.knightPhase) || !this.textures.exists(tex)) return;
    const sameFamily = this.knightTex.slice(0, this.knightTex.length - this.knightDirLen) === (pose ?? this.knightPrefix) && phase === this.knightPhase;
    this.knightTex = tex;
    this.knightPhase = phase;
    this.knightDirLen = dirName.length;
    const key = `${tex}:loop`;
    if (pose === null && this.knightStill()) {
      this.knight.anims.stop();
      this.knight.setTexture(tex, KNIGHT_DIRS.glideStill.frame);
    } else if (phase === 'out') {
      this.knight.anims.stop();
      this.knight.setTexture(tex, 0);
    } else if (this.anims.exists(key)) {
      this.knight.anims.nextAnimsQueue.length = 0;
      const intro = `${tex}:intro`;
      if (!sameFamily && this.anims.exists(intro)) {
        // 刚进入这套动作：先播一遍过渡帧（比如甩尾的「起甩」），再接循环
        this.knight.play(intro);
        this.knight.chain(key);
      } else {
        // 同一套姿势只是换朝向：接着原来的帧播，不从头来
        const cur = this.knight.anims.currentFrame;
        const total = this.anims.get(key).frames.length;
        const inLoop = this.knight.anims.currentAnim?.key.endsWith(':loop');
        this.knight.play({ key, startFrame: sameFamily && cur && inLoop ? (cur.index - 1) % total : 0 });
      }
    } else {
      this.knight.anims.stop();
      this.knight.setTexture(tex, 0);
    }
    this.knight.setOrigin(...originOf(tex));
    this.knightPose = pose;
  }

  /** 播一段一次性动作（KNIGHT_DIRS.poses 里的过渡、挥刀），朝向用现在的；没有这张图返回 false */
  private playKnightClip(prefix: string): boolean {
    if (this.knightFacing === null || this.intro || this.dying) return false;
    const tex = prefix + KNIGHT_DIRS.names[this.knightFacing];
    const key = `${tex}:loop`;
    if (!this.textures.exists(tex) || !this.anims.exists(key)) return false;
    this.knight.anims.stop();
    this.knight.setTexture(tex, 0).setOrigin(...originOf(tex));
    this.knight.play({ key, repeat: 0 });
    this.knight.anims.timeScale = 1;
    this.knightClip = key;
    this.knightTex = tex;
    return true;
  }

  /** 两只滑轮现在在哪（世界坐标）：行进方向的左、右两侧，稍微靠后 */
  private skatePos(): { lx: number; ly: number; rx: number; ry: number } {
    const K = FEEL.turn.skid;
    const fx = Math.cos(this.heading);
    const fy = Math.sin(this.heading);
    // 右手边 = 行进方向顺时针转 90°（屏幕 y 朝下）
    const rx = -fy;
    const ry = fx;
    const bx = this.kx - fx * K.back;
    const by = this.ky - fy * K.back;
    return { lx: bx - rx * K.side, ly: by - ry * K.side * 0.6, rx: bx + rx * K.side, ry: by + ry * K.side * 0.6 };
  }

  /** 甩尾的火花、擦痕、扬尘、摩擦声（都是画面和声音，不改怎么走）。只有够快（sliding）才有 */
  private turnEffects(dt: number): void {
    const T = FEEL.turn;
    const sliding = this.sliding();
    this.audio.setLoop(T.sfx, sliding && !this.ended);
    if (this.turn.exited && this.drive.gear >= T.driftFromGear) {
      // 出弯：往身后扬一小团尘
      this.feel.chargeDust(this.kx, this.ky, this.heading, T.exitDust);
    }
    if (!sliding) {
      this.skidPrev = null;
      return;
    }
    const p = this.skatePos();
    // 外侧那只滑轮蹭地：往右转（side > 0）时外侧是左脚
    const outer = this.turn.side > 0 ? { x: p.lx, y: p.ly } : { x: p.rx, y: p.ry };
    // 火花往外侧后方崩
    const out = this.heading - this.turn.side * Math.PI * 0.55;
    if (this.turn.entered || this.skidPrev === null) {
      const accent = this.turn.kind === 'uturn' && this.drive.gear >= T.uturnAccentFromGear;
      const n = accent ? T.sparks.enterUturn : T.sparks.enterSharp;
      for (let i = 0; i < n; i++) this.feel.hitSparks(outer.x, outer.y, out + this.rng.range(-0.5, 0.5), i === 0);
      this.skidSparkT = T.sparks.everySec;
      this.skidPointT = 0;
      this.skidCount = 0;
      this.skidPrev = p;
      if (accent) {
        // 掉头：往原来前进的方向扬一大团尘，镜头往那边顿一下
        this.feel.chargeDust(this.kx, this.ky, this.turn.fromHeading + Math.PI, T.uturnDust);
        this.feel.punch(this.turn.fromHeading, T.uturnPunch);
      } else {
        this.feel.chargeDust(this.kx, this.ky, this.turn.fromHeading + Math.PI, T.enterDust);
      }
    }
    this.skidSparkT -= dt;
    if (this.skidSparkT <= 0) {
      this.skidSparkT = T.sparks.everySec;
      this.feel.hitSparks(outer.x, outer.y, out + this.rng.range(-0.4, 0.4));
    }
    // 擦痕：每隔一小段时间记一个点，和上一个点连成线；头几段淡一点（一闪而过的侧滑只留下很淡的一小截）
    this.skidPointT -= dt;
    if (this.skidPointT <= 0 && this.skidPrev) {
      this.skidPointT = T.skid.everySec;
      const q = this.skidPrev;
      const a = T.skid.alphaFrom + (T.skid.alpha - T.skid.alphaFrom) * Math.min(1, this.skidCount / T.skid.rampPoints);
      this.skids.push({ x0: q.lx, y0: q.ly, x1: p.lx, y1: p.ly, born: this.elapsed, a }, { x0: q.rx, y0: q.ry, x1: p.rx, y1: p.ry, born: this.elapsed, a });
      if (this.skids.length > T.skid.max) this.skids.splice(0, this.skids.length - T.skid.max);
      this.skidCount++;
      this.skidPrev = p;
    }
  }

  /** 被炸飞的怪砸到地上扬起的一团土（FEEL.landDust，逐像素画） */
  private landDust(x: number, y: number, r: number, dir: number): void {
    const L = FEEL.landDust;
    const rr = Math.max(4, (r * L.rMul) / PIXEL.scale);
    const seed = Math.floor(Math.random() * 100000);
    this.rasterFx.add({ x, y, layer: 'floor', holds: L.look.frames, tones: L.tones, build: (f) => dustRuns(rr, dir, seed, f, L.look) });
  }

  /** 物件脚下的接地影子和碎土（PROPS.grounding；每件物件算一次存着，只画镜头里、还立着的） */
  private drawGrounding(gg: Phaser.GameObjects.Graphics): void {
    const S = PIXEL.scale;
    const C = PROPS.grounding.colors;
    const view = this.cameras.main.worldView;
    for (const p of this.breakProps.all) {
      if (!p.sprite.visible || !p.grounding) continue;
      if (p.x < view.x - 120 || p.x > view.right + 120 || p.y < view.y - 60 || p.y > view.bottom + 120) continue;
      const ox = Math.round(p.x / S) * S;
      const oy = Math.round(p.y / S) * S;
      for (let t = 0; t < p.grounding.length; t++) {
        const list = p.grounding[t];
        if (list.length === 0) continue;
        gg.fillStyle(C[t][0], C[t][1]);
        for (const r of list) gg.fillRect(ox + r.x * S, oy + r.y * S, r.len * S, S);
      }
    }
  }

  /** 画地上的擦痕：到寿命的 60% 之后分两档变淡，到时删掉（画在地面图层，落在美术像素格上） */
  private drawSkids(g: Phaser.GameObjects.Graphics): void {
    const K = FEEL.turn.skid;
    let dead = 0;
    for (const q of this.skids) {
      const u = (this.elapsed - q.born) / K.lifeSec;
      if (u >= 1) {
        dead++;
        continue;
      }
      const fade = u < 0.6 ? 1 : u < 0.8 ? 0.6 : 0.3;
      g.lineStyle(K.width, K.color, q.a * fade).lineBetween(snap(q.x0), snap(q.y0), snap(q.x1), snap(q.y1));
    }
    // 擦痕按出生先后排着，过期的都在最前面
    if (dead > 0) this.skids.splice(0, dead);
  }

  /** 要倒映的角色：看得见、在镜头里、脚底在某摊液面附近（倒影从脚底往下伸），按前后排好 */
  private reflectCandidates(): Phaser.GameObjects.Sprite[] {
    const R = REFLECT;
    const view = this.cameras.main.worldView;
    const nearAcid = (x: number, y: number) => this.acid.some((p) => Math.abs(x - p.x) < p.reach + R.near && y > p.y - p.reach - R.above && y < p.y + p.reach);
    // 积水：脚下往下几个点有没有水（倒影从脚底往下伸）
    const w = this.waterMask;
    const nearWater = (x: number, y: number) => !!w && [4, 30, 70, 120].some((d) => maskAt(w, x, y + d) || maskAt(w, x - 20, y + d) || maskAt(w, x + 20, y + d));
    const near = (x: number, y: number) => nearAcid(x, y) || nearWater(x, y);
    const out: Phaser.GameObjects.Sprite[] = [];
    if (this.knight.visible && near(this.kx, this.ky)) out.push(this.knight);
    for (const e of this.active) {
      if (!e.active || !e.sprite.visible) continue;
      if (e.x < view.x - 100 || e.x > view.right + 100 || e.y < view.y - 50 || e.y > view.bottom + 250) continue;
      if (near(e.x, e.y)) out.push(e.sprite);
    }
    out.sort((a, b) => a.y - b.y);
    return out;
  }

  /** 骑士跑过的地方把雾吹开：速度越快，洞越大越深 */
  private blowFog(dt: number): void {
    const W = ATMOSPHERE.fog.wake;
    this.wakeT += dt;
    if (this.wakeT < W.everySec) return;
    this.wakeT = 0;
    let speed = gearSpec(this.drive.gear).speed;
    if (this.boostT > 0) speed *= 1 + SHIFT.upshiftBoost;
    if (this.dashT > 0) speed *= 1 + SHIFT.dashBoost;
    this.atmosphere.blow(this.kx, this.ky - 20, W.radiusBase + speed * W.radiusPerSpeed, W.strengthBase + speed * W.strengthPerSpeed, W.life);
    // 骑士被灯照亮的那一圈不盖雾（寿命和留洞的间隔差不多，一直刷新）。改版后的雾按光染色，不再擦这个洞
    const KC = ATMOSPHERE.fog.knightClear;
    if (this.atmosphere.clearsAroundKnight) this.atmosphere.blow(this.kx, this.ky - 30, LIGHTING.knight.radius * KC.radiusMul, KC.strength, W.everySec * 1.5);
  }

  /** 按住 Shift 的蓄力进度（0–1）；锁档或已经最高档时不算 */
  private holdForFlames(): number {
    if (this.drive.locked || this.drive.gear >= this.stats.maxGear) return 0;
    return this.controls.holdProgress();
  }

  /** 背包核心的位置（世界坐标）。往下跑时背包在身后，visible = false */
  /** 背包核心的位置：以画出来的骑士为准（已对齐格子、含起伏），偏移也按整格，不会和身体错开一格来回闪 */
  private corePos(): { x: number; y: number; visible: boolean } {
    const C = FEEL.body.core;
    const art = ART.get(this.knightTex);
    if (art && art.core !== undefined) {
      // 美术在 manifest 里登记了核心在这张图上的位置（美术像素，相对帧左上角）
      if (art.core === null) return { x: this.knight.x, y: this.knight.y, visible: false };
      const k = this.knight;
      const sc = PIXEL.scale;
      return { x: k.x + (art.core[0] - k.originX * (art.frameWidth ?? k.width)) * sc, y: k.y + (art.core[1] - k.originY * (art.frameHeight ?? k.height)) * sc, visible: true };
    }
    const s = Math.sin(this.heading);
    return { x: this.knight.x + snap(-Math.cos(this.heading) * C.back), y: this.knight.y + snap(C.lift - s * C.back * 0.5), visible: s < C.hideFacingDown };
  }

  /** 热量画在骑士身上：热了背包冒蒸汽，快过热时崩火花，锁档时大团蒸汽（核心颜色在 draw 里画） */
  private updateBody(dt: number): void {
    const B = FEEL.body;
    const heat = this.drive.heatFrac;
    const c = this.corePos();
    let rate = 0;
    if (this.drive.locked) rate = B.steam.lockedPerSec;
    else if (heat >= B.steam.fromHeat) rate = B.steam.perSecMin + ((B.steam.perSecMax - B.steam.perSecMin) * (heat - B.steam.fromHeat)) / (1 - B.steam.fromHeat);
    this.steamT += rate * dt;
    const n = Math.floor(this.steamT);
    this.steamT -= n;
    if (n > 0) this.feel.steam(c.x, c.y, n);
    if (!this.drive.locked && heat >= HEAT.warnAt / HEAT.max) {
      this.warnSparkT += B.warn.sparksPerSec * dt;
      const k = Math.floor(this.warnSparkT);
      this.warnSparkT -= k;
      if (k > 0) this.feel.sparkle(c.x, c.y, k, [0xffffff, COLORS.heat0, COLORS.heat1]);
    } else {
      this.warnSparkT = 0;
    }
  }

  private onUpshift(): void {
    if (this.ended || this.winning || this.dying || this.chain) return;
    // 快过热时升档 = 导弹冲刺（火箭冲刺改造 1 级才有）：先冲出去，再就地引爆
    if (this.stats.rocketLv >= 1 && this.drive.canLaunch()) {
      this.launchMissile();
      return;
    }
    // 连锁斩击（过热斩击 3 级）：身前指示区里有怪、自己不在无敌帧里
    const first = this.stats.slashLv >= 3 && this.chainCd <= 0 && this.iframes <= 0 && !this.drive.locked && this.drive.gear >= 1 ? this.chainFirst() : null;
    const shifted = this.drive.shiftUp();
    if (first) this.startChain(first);
    if (!shifted) return;
    // 四个角的 HUD 一起闪一道光（HudScene 的 HudPulse）
    this.events.emit('hudpulse', 'up', this.drive.gear);
    this.boostT = SHIFT.upshiftBoostSec;
    this.audio.sfx('sfx_upshift', { detune: (this.drive.gear - 2) * 120 });
    // 换挡的招牌节拍：世界顿 2 帧 + 镜头往后推（像被推了一下）+ 光圈撑大再回落 + 一圈雾被吹开 + 尾部喷火花 + 冲击环。档位越高越猛
    const top = this.drive.gear === this.stats.maxGear;
    this.feel.hitstop('upshift', true);
    this.feel.punch(this.heading + Math.PI, top ? FEEL.punch.upshiftTop : FEEL.punch.upshift);
    this.shiftPulseT = FEEL.shiftBeat.pulse.sec;
    const SF = FEEL.shiftBeat.fog;
    this.atmosphere.blow(this.kx, this.ky - 20, SF.base + SF.perGear * this.drive.gear, SF.strength, SF.life);
    // 火星往身后崩（和刀光碎掉时的火星同一种：小、白 → 黄 → 橙 → 暗红；原来是一把圆圆的大光点，像泡泡）
    const back = this.heading + Math.PI;
    const sparks = FEEL.upshiftFx.sparks.base + FEEL.upshiftFx.sparks.perGear * this.drive.gear;
    for (let i = 0; i < sparks; i++) this.feel.embers(this.kx - Math.cos(this.heading) * 10, this.ky - 6 - Math.sin(this.heading) * 10, back + (this.rng.next() - 0.5) * 1.2, 1);
    this.upshiftFx(top);
    // 旋风斩（过热斩击 1 级，2026-11-27 重做）：每次升档都在身边一圈 360° 大斩；连锁斩击触发时不放（它收尾自己有一圈）
    if (this.stats.slashLv >= 1 && !this.chain) this.spinSlash();
    if (this.drive.gear === this.stats.maxGear) {
      this.announce('TOP GEAR!', COLORS.comicYellow, 40);
      this.audio.voice(VO.topGear, VO_PRIORITY.mid);
    } else if (this.elapsed - this.lastShiftVoiceAt >= VO_RULES.shiftUpCooldownSec) {
      this.lastShiftVoiceAt = this.elapsed;
      this.audio.voice(VO.shiftUp, VO_PRIORITY.low);
    }
  }

  /** 发射导弹冲刺（MISSILE）：升档的特效全上、最高档那一圈也出，然后冲 MISSILE.sec 秒 */
  private launchMissile(): void {
    if (!this.drive.launch()) return;
    this.missileT = MISSILE.sec;
    this.missileJetT = 0;
    this.attackT = Math.max(this.attackT, MISSILE.sec);
    this.pendingHits.length = 0;
    this.audio.sfx('sfx_upshift', { detune: 600 });
    this.feel.hitstop('upshift', true);
    this.feel.punch(this.heading + Math.PI, FEEL.punch.upshiftTop);
    this.shiftPulseT = FEEL.shiftBeat.pulse.sec;
    this.upshiftFx(true);
  }

  /** 冲刺中：每隔几帧往身后喷一股火；时间到或撞到场地边缘就引爆 */
  private flyMissile(dt: number, hitWall: boolean): void {
    this.missileT -= dt;
    this.missileJetT -= dt;
    if (this.missileJetT <= 0) {
      this.missileJetT = FEEL.missileFx.jetEverySec;
      const U = FEEL.upshiftFx;
      const S = PIXEL.scale;
      const tones = FEEL.slash.tones[FEEL.slash.tones.length - 1];
      const seed = ++this.fxSeed;
      const dir = this.heading + Math.PI;
      const M = FEEL.missileFx;
      this.rasterFx.add({
        x: this.kx, y: this.ky - U.jet.lift * S, layer: 'under', holds: U.jet.look.frames, tones,
        build: (f) => slashRuns({ kind: 'thrust', dir, r: U.jet.start + M.jetLen, half: 0, side: 1, width: M.jetWidth, start: U.jet.start, seed }, f, U.jet.look),
      });
      for (let i = 0; i < M.sparks; i++) this.feel.embers(this.kx - Math.cos(this.heading) * 12, this.ky - 8 - Math.sin(this.heading) * 12, dir + (Math.random() - 0.5) * 0.9, 1);
    }
    if (this.missileT <= 0 || hitWall) {
      this.missileT = 0;
      const ev = this.drive.detonate();
      if (ev.type === 'overheat') this.overheat(ev.gear, MISSILE.radiusMul, MISSILE.damageMul);
    }
  }

  /** 升档的像素特效（FEEL.upshiftFx）：脚下一圈冲击环往外扩 + 背后喷一股火；最高档多一圈更大的环 */
  private upshiftFx(top: boolean): void {
    const U = FEEL.upshiftFx;
    const S = PIXEL.scale;
    const gear = this.drive.gear;
    const tones = FEEL.slash.tones[Phaser.Math.Clamp(gear - 1, 0, FEEL.slash.tones.length - 1)];
    const r = U.ring.rBase + U.ring.rPerGear * gear;
    const ring = (radius: number, delay: number): void => {
      const seed = ++this.fxSeed;
      this.rasterFx.add({ x: this.kx, y: this.ky, layer: 'under', holds: U.ring.look.frames, tones, delay, build: (f) => ringRuns({ r: radius, seed, squash: U.ring.squash }, f, U.ring.look) });
    };
    ring(r, 0);
    if (top) ring(r * U.top.scale, U.top.delay);
    const seed = ++this.fxSeed;
    const len = U.jet.lenBase + U.jet.lenPerGear * gear;
    const dir = this.heading + Math.PI;
    this.rasterFx.add({
      x: this.kx, y: this.ky - U.jet.lift * S, layer: 'under', holds: U.jet.look.frames, tones,
      build: (f) => slashRuns({ kind: 'thrust', dir, r: U.jet.start + len, half: 0, side: 1, width: U.jet.widthBase + U.jet.widthPerGear * gear, start: U.jet.start, seed }, f, U.jet.look),
    });
  }

  /**
   * 过热爆炸的像素特效（FEEL.overheatFx）：火球（第 1 帧浅色实心、第 2 帧深色实心，然后火球长出来、往上飘、变冷、碎掉）、
   * 晚 2 帧的冲击环（扩到伤害半径）、地上的焦痕和余烬。设置里关了闪烁就不画那两帧实心圆
   */
  private overheatFx(radius: number): void {
    const O = FEEL.overheatFx;
    const S = PIXEL.scale;
    const R = radius / S;
    const x = this.kx;
    const y = this.ky;
    const seed = ++this.fxSeed;
    const blastSpec = { r: R * O.blast.rMul, seed };
    const skip = settings().flashes ? 0 : 2;
    const frames = O.blast.look.frames.slice(skip);
    // 火球和冲击环按真实时间播：过热的卡帧会让第一帧的白色实心圆停太久
    this.rasterFx.add({ x, y: y - O.blast.lift * S, layer: 'fx', holds: frames, tones: O.blast.tones, realtime: true, build: (f) => blastRuns(blastSpec, f + skip, O.blast.look) });
    this.rasterFx.add({ x, y, layer: 'fx', holds: O.ring.look.frames, tones: O.ring.tones, delay: O.ring.delay, realtime: true, build: (f) => ringRuns({ r: R, seed: seed + 1 }, f, O.ring.look) });
    // 爆炸坑（每次的形状、裂缝、碎石都不一样）：先整块留着，最后 fadeSec 秒分几步一块块消失
    const SC = O.scorch;
    const steps = 4;
    const stay = Math.round((SC.sec - SC.fadeSec) * 60);
    const fadeHold = Math.round((SC.fadeSec * 60) / steps);
    const scorchHolds = [{ hold: stay }, ...Array.from({ length: steps }, () => ({ hold: fadeHold }))];
    const craterR = R * SC.rMul;
    const craterSeed = seed + 2 + Math.floor(Math.random() * 100000);
    this.rasterFx.add({ x, y, layer: 'ground', holds: scorchHolds, tones: SC.tones, build: (f) => craterRuns(craterR, craterSeed, f / (steps + 1), SC.look) });
    // 坑里的裂缝先发红，从外往里一截截灭（画在光照上面）
    const glowN = Math.max(1, Math.round((SC.glow.sec * 60) / 6));
    this.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: glowN }, () => ({ hold: 6 })), tones: SC.glow.tones, delay: 6, build: (f) => craterGlowRuns(craterR, craterSeed, f / glowN, SC.look) });
    // 余烬：每 6 个游戏帧看一次哪些灭了
    const EM = O.embers;
    const points = emberPoints({ r: R * EM.rMul, seed: seed + 3 }, EM.count, 1);
    const n = Math.max(1, Math.round((EM.sec * 60) / 6));
    this.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: n }, () => ({ hold: 6 })), tones: EM.tones, delay: 8, build: (f) => emberRuns(points, f / n) });
  }

  /** 一片烧着的地：伤害照旧（hazards），画面是一根根往上舔的火舌（FEEL.groundFire） */
  private addBurn(x: number, y: number, r: number, sec: number, dps: number): void {
    this.hazards.push({ kind: 'burn', x, y, r, t: sec, life: sec, damage: dps });
    const GF = FEEL.groundFire;
    const S = PIXEL.scale;
    const hold = Math.max(1, Math.round(60 / GF.stepsPerSec));
    const n = Math.max(1, Math.round(sec * GF.stepsPerSec));
    const fadeSteps = Math.max(1, Math.round(GF.fadeSec * GF.stepsPerSec));
    const seed = ++this.fxSeed;
    const spec = { r: r / S, seed };
    this.rasterFx.add({
      x, y, layer: 'floor', holds: Array.from({ length: n }, () => ({ hold })), tones: GF.tones,
      build: (f) => groundFireRuns(spec, f, Math.max(0, (f - (n - fadeSteps)) / fadeSteps), GF.look),
    });
  }

  /** 过热爆炸。导弹冲刺引爆时 radiusMul / damageMul 更大（MISSILE） */
  private overheat(gear: number, radiusMul = 1, damageMul = 1): void {
    this.overheats++;
    this.events.emit('hudpulse', 'heat', gear);
    if (this.tut) this.tutorialOverheat();
    this.overheatFlashT = LIGHTING.overheat.sec;
    const radius = OVERHEAT.radius * this.stats.blastRadiusMul * radiusMul;
    const dmg = OVERHEAT.damagePerGear * gear * this.stats.damageMul * damageMul;
    this.ringBurstAt(radius);
    this.deathWave = { x: this.kx, y: this.ky, r: radius, power: radiusMul > 1 ? ENEMY_DEATH.missilePower : 1, ringDelay: FEEL.overheatFx.ring.delay };
    let kills = 0;
    const missile = radiusMul > 1;
    this.magnetDrops = missile && this.stats.rocketLv >= 2;
    this.grid.forEachNear(this.kx, this.ky, radius + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      const d = Math.hypot(e.x - this.kx, e.y - this.ky);
      if (d > radius + e.r) return;
      const dir = Math.atan2(e.y - this.ky, e.x - this.kx);
      if (this.hitEnemy(e, dmg, dir, 0)) kills++;
      else this.shoveEnemy(e);
    });
    this.deathWave = null;
    if (this.magnetDrops && kills > 0) this.time.delayedCall(MODS.rocket.magnet.delaySec * 1000, () => this.sfxOr('sfx_magnet_pull', 'sfx_orb'));
    this.magnetDrops = false;
    if (missile && this.stats.rocketLv >= 3) {
      this.recalls.push({ x: this.kx, y: this.ky, r0: radius, t: 0, dmg: dmg * MODS.rocket.recall.damageMul, hit: new Set(), seed: ++this.fxSeed });
    }
    if (!DEBUG.god && !this.winning) {
      this.hp -= this.stats.maxHp * OVERHEAT.selfDamageFrac * this.stats.selfDamageMul;
      if (this.hp <= 0) this.die();
    }
    if (this.stats.burnZone) this.addBurn(this.kx, this.ky, radius * OVERHEAT.burnRadiusFrac, OVERHEAT.burnSec, OVERHEAT.burnDps);
    this.overheatFx(radius);
    // 爆炸把周围的雾吹散一大片
    const FO = ATMOSPHERE.fog.overheat;
    this.atmosphere.blow(this.kx, this.ky, radius * FO.radiusMul, FO.strength, FO.life);
    // 火星往四面八方崩（和刀光碎掉时的火星同一种；原来是一大把圆圆的光点，慢动作里像一锅泡泡）
    for (let i = 0; i < FEEL.overheatFx.sparks; i++) this.feel.embers(this.kx, this.ky - 20, (i / FEEL.overheatFx.sparks) * TAU + this.rng.next() * 0.5, 1);
    this.feel.bigTrauma(FEEL.trauma.overheat);
    this.feel.hitstop('overheat');
    // 这一炸杀得多就慢一下（FEEL.slowmo.massKill；原来每次过热都慢 0.4 秒，不管炸死几只）
    this.feel.massKill('blast', kills);
    // 原来这里整屏闪白 90 毫秒；2026-11-25 换成火球第一帧的白色实心圆，整屏闪白去掉（实测两个叠在一起，前 10 帧整屏发白）
    this.audio.sfx('sfx_overheat_boom');
    this.audio.voice(VO.overheat, VO_PRIORITY.high);
    this.time.delayedCall(VO_RULES.coolingDelaySec * 1000, () => {
      if (this.drive.locked && !this.ended) this.audio.voice(VO.cooling, VO_PRIORITY.low);
    });
    this.announce('OVERHEAT!', COLORS.heat1, 48);
  }

  // ———————————————————————————— 新手教学关（村庄，TUTORIAL） ————————————————————————————

  /**
   * 进村 / 出村：进村时把地牢的地面、墙、机械、物件、暗光、雾、暗角藏起来，铺村庄；出村时收掉村庄、地牢的东西照原样显示。
   * 村庄是白天，不打地牢那套光
   */
  private setVillage(on: boolean): void {
    if (!on) {
      this.village?.destroy();
      this.village = null;
      this.villageFx?.destroy();
      this.villageFx = null;
      for (const o of this.hiddenForVillage) (o as unknown as { setVisible: (v: boolean) => void }).setVisible(true);
      this.hiddenForVillage = [];
      return;
    }
    if (this.village) return;
    const keep = new Set<Phaser.GameObjects.GameObject>([this.knight]);
    for (const o of this.children.list) {
      const v = o as unknown as { visible?: boolean; depth: number; scrollFactorX?: number; type: string; blendMode?: number; setVisible?: (b: boolean) => void };
      if (!v.visible || !v.setVisible || keep.has(o)) continue;
      const world = (v.scrollFactorX ?? 1) !== 0;
      const staticKind = v.type === 'Image' || v.type === 'Sprite' || v.type === 'RenderTexture' || v.type === 'Rectangle' || v.type === 'TileSprite';
      // 地牢的地面、贴花、墙和机械（世界坐标、在角色下面或墙那一层）；光照、雾、暗角（跟着屏幕、在光照那几层）
      const dungeon = world ? staticKind && v.depth < 4.9 : (v.depth >= 13.9 && v.depth <= 16.1) || v.blendMode === Phaser.BlendModes.MULTIPLY;
      if (dungeon) {
        v.setVisible(false);
        this.hiddenForVillage.push(o);
      }
    }
    for (const p of this.breakProps.all) {
      for (const o of [p.sprite, p.rubble]) {
        if (o && o.visible) {
          o.setVisible(false);
          this.hiddenForVillage.push(o);
        }
      }
    }
    this.village = new Village(this, WORLD.cx, WORLD.cy);
    this.villageFx = new VillageFx(this, WORLD.cx, WORLD.cy, this.village.innerR);
  }

  /** 村庄换村庄的曲子和环境音（鸟叫、风、远处的羊）；出村换回地牢的分层音乐。音频没到就照旧放地牢的 */
  private villageAudioOn = false;
  private setVillageAudio(on: boolean): void {
    if (on) {
      if (AUDIO.has('music_village')) {
        this.music.stop();
        this.villageAudioOn = this.audio.playMusic('music_village');
      }
      if (AUDIO.has('amb_village')) this.audio.setLoop('amb_village', true);
      return;
    }
    if (AUDIO.has('amb_village')) this.audio.setLoop('amb_village', false);
    if (this.villageAudioOn) {
      this.villageAudioOn = false;
      this.audio.stopMusic();
      if (!this.music.start('music_main')) this.audio.playMusic('music_main');
    }
  }

  private setAcidOff(off: boolean): void {
    this.acidOff = off;
    for (const l of this.liquidLayers) l.setVisible(!off);
  }

  /** 木头人的图：美术的到了用美术的；没到前画一个（木桩 + 横木 + 草袋头），2 倍像素 */
  private ensureDummyTexture(): void {
    const id = 'enemy_px_dummy';
    if (this.textures.exists(id)) return;
    const S = PIXEL.scale;
    const g = this.make.graphics({ x: 0, y: 0 }, false);
    const r = (x: number, y: number, w: number, h: number, c: number): void => {
      g.fillStyle(c, 1).fillRect(x * S, y * S, w * S, h * S);
    };
    // 底下的木桩（插在地上）、身子是捆起来的草袋、两只横木胳膊、头是倒扣的铁桶（照村庄样图）
    r(9, 26, 4, 8, 0x3a2414);
    r(10, 26, 1, 8, 0x6a4424);
    r(6, 33, 10, 1, 0x2a1a10);
    // 胳膊
    r(0, 16, 22, 3, 0x3a2414);
    r(0, 16, 22, 1, 0x8a5a30);
    r(0, 15, 2, 5, 0x3a2414);
    r(20, 15, 2, 5, 0x3a2414);
    // 草袋：暗边、亮面、两道麻绳、底下漏出来的草
    r(5, 12, 12, 15, 0x5a4428);
    r(6, 12, 10, 14, 0xb08a52);
    r(6, 12, 4, 14, 0xc8a468);
    r(5, 17, 12, 1, 0x6a4a24);
    r(5, 23, 12, 1, 0x6a4a24);
    r(6, 27, 1, 2, 0xd8b45a);
    r(9, 27, 1, 3, 0xe8c870);
    r(14, 27, 1, 2, 0xd8b45a);
    // 铁桶头：暗边、灰面、亮的一道、桶箍、提手
    r(5, 2, 12, 11, 0x2a2a30);
    r(6, 3, 10, 9, 0x8a909a);
    r(6, 3, 3, 9, 0xb8bec8);
    r(6, 6, 10, 1, 0x5a6068);
    r(6, 10, 10, 1, 0x5a6068);
    r(4, 1, 14, 2, 0x3a3a42);
    r(10, 0, 2, 1, 0x5a6068);
    g.generateTexture(id, 22 * S, 34 * S);
    g.destroy();
  }

  private startTutorial(): void {
    this.ensureDummyTexture();
    this.tut = { step: 0, pause: 0, wp: 0, kills: 0, respawn: [], savedHeatMul: null };
    this.enterTutorialStep();
  }

  private get tutStep(): (typeof TUTORIAL.steps)[number] | null {
    return this.tut ? TUTORIAL.steps[this.tut.step] ?? null : null;
  }

  /** 进入一步：摆这一步要用的木头人、告诉 HUD 画哪个键帽 */
  private enterTutorialStep(): void {
    const T = this.tut!;
    const st = this.tutStep;
    if (!st) return;
    const cx = WORLD.cx;
    const cy = WORLD.cy;
    if (st.id === 'attack') {
      for (const [dx, dy] of TUTORIAL.dummies) this.spawnEnemy('dummy', false, cx + dx, cy + dy);
    } else if (st.id === 'overheat') {
      const C = TUTORIAL.cluster;
      for (let i = 0; i < C.ring; i++) {
        const a = (i / C.ring) * Math.PI * 2;
        this.spawnEnemy('dummy', false, cx + C.center[0] + Math.cos(a) * C.ringR, cy + C.center[1] + Math.sin(a) * C.ringR);
      }
      T.savedHeatMul = this.stats.heatMul;
      this.stats.heatMul *= C.heatMul;
    }
    // 晚一点发：第一步时 HUD 刚建，发早了收不到
    const total = TUTORIAL.steps.length;
    const index = T.step;
    this.time.delayedCall(300, () => {
      if (this.tutStep === st) this.events.emit('tutorial', { ...st, index, total });
    });
  }

  /** 这一步的目标点（地上画圈、屏幕边上画箭头）；没有返回 null */
  private tutorialTarget(): { x: number; y: number; r: number } | null {
    const st = this.tutStep;
    if (!st || !this.tut) return null;
    const cx = WORLD.cx;
    const cy = WORLD.cy;
    if (st.id === 'steer') {
      const w = TUTORIAL.waypoints[Math.min(this.tut.wp, TUTORIAL.waypoints.length - 1)];
      return { x: cx + w[0], y: cy + w[1], r: TUTORIAL.waypointR };
    }
    if (st.id === 'attack') {
      const d = TUTORIAL.dummies;
      return { x: cx + d.reduce((n, p) => n + p[0], 0) / d.length, y: cy + d.reduce((n, p) => n + p[1], 0) / d.length, r: 200 };
    }
    if (st.id === 'overheat') return { x: cx + TUTORIAL.cluster.center[0], y: cy + TUTORIAL.cluster.center[1], r: TUTORIAL.cluster.ringR + 40 };
    if (st.id === 'exit') return { x: cx, y: cy + TUTORIAL.exitY, r: TUTORIAL.exitR };
    return null;
  }

  private updateTutorial(dt: number): void {
    const T = this.tut!;
    // 打倒的木头人过一会儿在原地重新立起来（只在「自动攻击」那一步）
    for (let i = T.respawn.length - 1; i >= 0; i--) {
      const r = T.respawn[i];
      r.t -= dt;
      if (r.t <= 0) {
        T.respawn.splice(i, 1);
        if (this.tutStep?.id === 'attack') {
          this.deaths.clearNear(r.x, r.y, 40);
          this.spawnEnemy('dummy', false, r.x, r.y);
        }
      }
    }
    if (T.pause > 0) {
      T.pause -= dt;
      if (T.pause <= 0) {
        T.step++;
        if (!this.tutStep) {
          this.finishTutorial();
          return;
        }
        this.enterTutorialStep();
      }
      return;
    }
    const st = this.tutStep;
    if (!st) return;
    let done = false;
    const tgt = this.tutorialTarget();
    const at = tgt ? Math.hypot(this.kx - tgt.x, this.ky - tgt.y) <= tgt.r : false;
    if (st.id === 'steer' && at) {
      T.wp++;
      this.feel.sparkle(this.kx, this.ky - 20, 10, [0xffffff, 0xffe6a0]);
      this.sfxOr('sfx_tut_flag', 'sfx_ui_move', { volume: 0.8 });
      done = T.wp >= TUTORIAL.waypoints.length;
    } else if (st.id === 'attack') done = T.kills >= TUTORIAL.attackNeed;
    else if (st.id === 'upshift') done = this.drive.gear >= TUTORIAL.upGear;
    else if (st.id === 'downshift') done = this.drive.gear <= TUTORIAL.downGear;
    else if (st.id === 'exit') done = at;
    if (done) this.completeTutorialStep();
  }

  private completeTutorialStep(): void {
    const T = this.tut!;
    if (T.pause > 0) return;
    T.pause = TUTORIAL.stepPause;
    if (T.savedHeatMul !== null) {
      this.stats.heatMul = T.savedHeatMul;
      T.savedHeatMul = null;
    }
    // 这一步摆的木头人收掉
    for (const e of this.active) {
      if (e.active && e.kind === 'dummy') {
        e.active = false;
        e.sprite.setVisible(false).setActive(false);
      }
    }
    T.respawn.length = 0;
    const c = this.corePos();
    this.feel.sparkle(c.x, c.y, 16, [0xffffff, COLORS.heat0, 0xffe6a0]);
    this.sfxOr('sfx_tut_step', 'sfx_ui_confirm');
    this.events.emit('tutorial', { done: true });
  }

  private tutorialDummyDown(e: Enemy): void {
    const T = this.tut;
    if (!T) return;
    if (this.tutStep?.id === 'attack') {
      T.kills++;
      T.respawn.push({ x: e.x, y: e.y, t: TUTORIAL.respawnSec });
    }
  }

  /** 过热那一步：在木头人那一圈附近炸了就算会了 */
  private tutorialOverheat(): void {
    if (this.tutStep?.id !== 'overheat') return;
    const C = TUTORIAL.cluster;
    if (Math.hypot(this.kx - (WORLD.cx + C.center[0]), this.ky - (WORLD.cy + C.center[1])) <= C.near) {
      this.time.delayedCall(600, () => this.completeTutorialStep());
    }
  }

  /** 练完：记下来（下次 START 直接进第一层），直接进第一层 */
  private finishTutorial(): void {
    this.tut = null;
    try {
      localStorage.setItem(TUTORIAL.storageKey, '1');
    } catch {
      // 浏览器不让存就算了，下次再练一遍
    }
    this.events.emit('tutorial', null);
    this.announce('READY!', COLORS.heat0, 48);
    this.sfxOr('sfx_tut_done', 'sfx_stage_clear');
    this.time.delayedCall(1200, () => this.nextStage());
  }

  private tutGround: Phaser.GameObjects.Graphics | null = null;
  private tutFlags: Phaser.GameObjects.Graphics | null = null;
  /** 美术的地上标记（白粉圈 + 小旗杆）：每个目标一套，穿过的旗杆倒在地上、圈变淡 */
  private tutMarks = new Map<string, { ring: Phaser.GameObjects.Image; flag: Phaser.GameObjects.Sprite | null; fallen: boolean }>();

  private clearTutMarks(): void {
    for (const m of this.tutMarks.values()) {
      m.ring.destroy();
      m.flag?.destroy();
    }
    this.tutMarks.clear();
  }

  /**
   * 用美术的标记画一个目标：白粉圈（ringAlpha）+ 圈正中的小旗杆（lit 红 / dim 暗红 / null 不插旗）。
   * fall = 骑士刚穿过：旗杆播倒下的 4 帧（骑士从右往左穿过就翻过来），停在平躺那一帧
   */
  private tutMark(key: string, x: number, y: number, exit: boolean, ringAlpha: number, flag: 'lit' | 'dim' | null, fall = false): void {
    let m = this.tutMarks.get(key);
    const ringId = exit ? 'village_px_tut_chalk_ring_exit' : 'village_px_tut_chalk_ring';
    if (!m) {
      const ring = this.add.image(snap(x), snap(y), ringId).setOrigin(...originOf(ringId)).setScale(displayScale(this, ringId)).setDepth(-9.35);
      m = { ring, flag: null, fallen: false };
      this.tutMarks.set(key, m);
    }
    m.ring.setVisible(true).setAlpha(ringAlpha);
    if (!flag) {
      m.flag?.setVisible(false);
      return;
    }
    const id = flag === 'lit' ? 'village_px_tut_flag' : 'village_px_tut_flag_dim';
    if (!m.flag) {
      m.flag = this.add.sprite(snap(x), snap(y), id).setOrigin(...originOf(id)).setScale(displayScale(this, id)).setDepth(ysort(y));
      if (this.anims.exists(`${id}:loop`)) m.flag.play({ key: `${id}:loop`, startFrame: Math.floor(hash(x, y, 3) * 6) });
    }
    m.flag.setVisible(true);
    if (fall) {
      if (!m.fallen) {
        m.fallen = true;
        const fid = `${m.flag.texture.key}_fall`;
        if (this.anims.exists(`${fid}:loop`)) m.flag.setFlipX(Math.cos(this.heading) < 0).play({ key: `${fid}:loop`, repeat: 0 });
      }
      return;
    }
    // 后面的旗变成现在要去的：换红旗（接着飘，不从头）
    if (m.flag.texture.key !== id && this.anims.exists(`${id}:loop`)) m.flag.play({ key: `${id}:loop`, startFrame: m.flag.anims.currentFrame?.index ?? 0 });
  }


  /**
   * 教学关的地上标记：目标用白灰画在泥地上的一圈（抖点断续，像手画的）；转向那几个圈各插一根小旗杆（三角旗按列一格格飘），
   * 现在要去的那根亮、后面的暗；目标在屏幕外时，骑士身边一个指路的三角
   */
  private drawTutorial(g: Phaser.GameObjects.Graphics): void {
    if (!this.tutGround) this.tutGround = this.add.graphics().setDepth(-9.35);
    if (!this.tutFlags) this.tutFlags = this.add.graphics().setDepth(5);
    const gr = this.tutGround;
    const fl = this.tutFlags;
    gr.clear();
    fl.clear();
    if (!this.tut || this.intro) {
      if (this.tutMarks.size) this.clearTutMarks();
      return;
    }
    const markArt = this.textures.exists('village_px_tut_chalk_ring') && this.textures.exists('village_px_tut_flag');
    for (const m of this.tutMarks.values()) {
      m.ring.setVisible(false);
      m.flag?.setVisible(false);
    }
    const S = PIXEL.scale;
    const M = TUTORIAL.marker;
    const st = this.tutStep;
    const tgt = this.tutorialTarget();
    const chalk = (x: number, y: number, r: number, alpha: number): void => {
      const n = Math.round((r * Math.PI * 2) / (S * 2));
      gr.fillStyle(M.chalk, alpha);
      for (let i = 0; i < n; i++) {
        if (hash(i, 1, 7) < 0.18) continue;
        const a = (i / n) * Math.PI * 2;
        const w = hash(i, 2, 7) < 0.5 ? 2 : 1;
        gr.fillRect(snap(x + Math.cos(a) * r), snap(y + Math.sin(a) * r * 0.8), S * w, S);
      }
    };
    const flag = (x: number, y: number, lit: boolean): void => {
      const px = snap(x);
      const py = snap(y);
      // 地上一点影子、杆子、三角旗（每一列按风错开一格）
      fl.fillStyle(0x000000, 0.2).fillRect(px - S * 2, py, S * 6, S);
      fl.fillStyle(0x3a2414, 1).fillRect(px, py - S * 22, S, S * 22);
      fl.fillStyle(0x8a5a30, 1).fillRect(px, py - S * 22, S, S);
      const col = lit ? M.flag : M.flagDim;
      for (let c = 0; c < 10; c++) {
        const wave = Math.round(Math.sin(this.elapsed * 6 - c * 0.7) * (c / 10) * 1.5);
        const hgt = Math.max(1, 6 - Math.floor(c * 0.6));
        fl.fillStyle(col, 1).fillRect(px + S * (1 + c), py - S * 21 + wave * S, S, hgt * S);
        if (c === 0) fl.fillStyle(0xffffff, 0.6).fillRect(px + S, py - S * 21 + wave * S, S, S);
      }
    };
    if (markArt && st?.id === 'steer') {
      // 美术的标记：现在要去的红旗 + 实的白粉圈，后面的暗红旗 + 淡圈，穿过的倒在地上、圈更淡
      TUTORIAL.waypoints.forEach((w, i) => {
        const x = WORLD.cx + w[0];
        const y = WORLD.cy + w[1];
        const wp = this.tut!.wp;
        if (i < wp) this.tutMark(`wp${i}`, x, y, false, 0.4, 'lit', true);
        else this.tutMark(`wp${i}`, x, y, false, i === wp ? 0.95 : 0.45, i === wp ? 'lit' : 'dim');
      });
    } else if (markArt && st?.id === 'exit' && tgt && this.tut.pause <= 0) {
      this.tutMark('exit', tgt.x, tgt.y, true, Math.floor(this.elapsed * M.blinkHz * 2) % 2 === 0 ? 0.95 : 0.6, 'lit');
    } else if (st?.id === 'steer') {
      TUTORIAL.waypoints.forEach((w, i) => {
        if (i < this.tut!.wp) return;
        const x = WORLD.cx + w[0];
        const y = WORLD.cy + w[1];
        chalk(x, y, TUTORIAL.waypointR, i === this.tut!.wp ? 0.95 : 0.4);
        flag(x, y, i === this.tut!.wp);
      });
    } else if (tgt && this.tut.pause <= 0) {
      chalk(tgt.x, tgt.y, tgt.r, Math.floor(this.elapsed * M.blinkHz * 2) % 2 === 0 ? 0.95 : 0.6);
      if (st?.id === 'exit') flag(tgt.x - 70, tgt.y, true);
    }
    if (!tgt || this.tut.pause > 0) return;
    const v = this.cameras.main.worldView;
    if (!v.contains(tgt.x, tgt.y)) {
      // 指路箭头：骑士身边一个实心三角，尖朝目标
      const on = Math.floor(this.elapsed * M.blinkHz * 2) % 2 === 0;
      const a = Math.atan2(tgt.y - this.ky, tgt.x - this.kx);
      const d = 80;
      g.fillStyle(M.color, on ? 1 : 0.6);
      for (let i = 0; i < 10; i++) {
        const k = d + i * S;
        const w = 9 - i;
        for (let j = -w; j <= w; j++) {
          const px = this.kx + Math.cos(a) * k - Math.sin(a) * j * S;
          const py = this.ky - 30 + Math.sin(a) * k + Math.cos(a) * j * S;
          g.fillRect(snap(px), snap(py), S, S);
        }
      }
    }
  }

  // ———————————————————————————— 静态地图观察器（?view） ————————————————————————————

  private viewer: { g: Phaser.GameObjects.Graphics; grid: boolean; drag: { x: number; y: number } | null; label: Phaser.GameObjects.Text } | null = null;

  /** 开发者视角：整个场地一屏看完，不刷怪、不打光，骑士藏起来。滚轮缩放（以鼠标为中心）、拖拽或 WASD / 方向键平移、R 复位、G 网格和标注 */
  private setupViewer(): void {
    const cam = this.cameras.main;
    this.knight.setVisible(false);
    this.controls.enabled = false;
    const fit = (): void => {
      cam.setZoom(Math.min(cam.width, cam.height) / (ARENA.radius * 2 + 300));
      cam.centerOn(WORLD.cx, WORLD.cy);
    };
    fit();
    const g = this.add.graphics().setDepth(40);
    const label = this.add.text(10, 10, '', { fontFamily: 'Consolas, monospace', fontSize: '13px', color: '#e6e1d8', backgroundColor: '#000000a0' }).setScrollFactor(0).setDepth(41);
    // 跟着屏幕走的那些层（半分辨率的特效层、雾、暗角）只对正常镜头画得对，缩放后会错位成一块暗框：观察器里关掉
    for (const o of this.children.list) {
      const so = o as unknown as { scrollFactorX?: number; setVisible?: (v: boolean) => void };
      if (o !== label && so.scrollFactorX === 0 && so.setVisible) so.setVisible(false);
    }
    // 说明文字放在一个不缩放的镜头上
    const ui = this.cameras.add(0, 0, cam.width, cam.height);
    ui.ignore(this.children.list.filter((o) => o !== label));
    cam.ignore(label);
    this.viewer = { g, grid: true, drag: null, label };
    this.input.on('wheel', (p: Phaser.Input.Pointer, _o: unknown, _dx: number, dy: number) => {
      const before = cam.getWorldPoint(p.x, p.y);
      cam.setZoom(Phaser.Math.Clamp(cam.zoom * (dy > 0 ? 1 / 1.15 : 1.15), 0.05, 4));
      const after = cam.getWorldPoint(p.x, p.y);
      cam.scrollX += before.x - after.x;
      cam.scrollY += before.y - after.y;
    });
    this.input.on('pointerdown', (p: Phaser.Input.Pointer) => { this.viewer!.drag = { x: p.x, y: p.y }; });
    this.input.on('pointerup', () => { this.viewer!.drag = null; });
    this.input.on('pointermove', (p: Phaser.Input.Pointer) => {
      const v = this.viewer!;
      if (!v.drag || !p.isDown) return;
      cam.scrollX -= (p.x - v.drag.x) / cam.zoom;
      cam.scrollY -= (p.y - v.drag.y) / cam.zoom;
      v.drag = { x: p.x, y: p.y };
    });
    const kb = this.input.keyboard!;
    kb.on('keydown-R', fit);
    kb.on('keydown-G', () => { this.viewer!.grid = !this.viewer!.grid; });
  }

  private updateViewer(realDt: number): void {
    const v = this.viewer!;
    const cam = this.cameras.main;
    const kb = this.input.keyboard!;
    const k = (code: string): boolean => kb.addKey(code).isDown;
    const sp = (900 * realDt) / cam.zoom;
    if (k('A') || k('LEFT')) cam.scrollX -= sp;
    if (k('D') || k('RIGHT')) cam.scrollX += sp;
    if (k('W') || k('UP')) cam.scrollY -= sp;
    if (k('S') || k('DOWN')) cam.scrollY += sp;
    const g = v.g;
    g.clear();
    const p = cam.getWorldPoint(this.input.activePointer.x, this.input.activePointer.y);
    v.label.setText(`VIEW  zoom ${cam.zoom.toFixed(2)}  mouse ${Math.round(p.x)}, ${Math.round(p.y)}  |  wheel zoom · drag/WASD pan · R reset · G grid`);
    if (!v.grid) return;
    const lw = 2 / cam.zoom;
    // 场地圆、中心、每 500 一条网格线
    g.lineStyle(lw, 0xffe6a0, 0.8).strokeCircle(WORLD.cx, WORLD.cy, ARENA.radius);
    g.lineStyle(lw, 0xffffff, 0.12);
    for (let x = WORLD.cx - ARENA.radius; x <= WORLD.cx + ARENA.radius; x += 500) g.lineBetween(x, WORLD.cy - ARENA.radius, x, WORLD.cy + ARENA.radius);
    for (let y = WORLD.cy - ARENA.radius; y <= WORLD.cy + ARENA.radius; y += 500) g.lineBetween(WORLD.cx - ARENA.radius, y, WORLD.cx + ARENA.radius, y);
    g.fillStyle(0xffe6a0, 1).fillCircle(WORLD.cx, WORLD.cy, 6 / cam.zoom);
  }

  // ———————————————————————————— 关卡（世界地图） ————————————————————————————

  /**
   * 开一关：第一关在 create 里开；之后从地图回来，把场上清干净、骑士放回中间，时间线跳到这一关的起点（BOSS 关跳到 BOSS 进场前几秒），
   * 然后播开场：骑士站起来、起跑（MAP.intro）。等级、升级、生命、改造都留着
   */
  startStage(node: MapNode, first: boolean): void {
    this.stage = node;
    this.clearing = null;
    if (!first) {
      for (const e of this.active) {
        e.active = false;
        e.sprite.setVisible(false).setActive(false).stop();
        e.glow?.setVisible(false);
      }
      this.active.length = 0;
      this.hazards = [];
      this.deaths.clear();
      this.rasterFx.clear();
      this.spinFx.clear();
      this.fx = [];
      this.tracers = [];
      this.recalls = [];
      this.chain = null;
      this.missileT = 0;
        this.pendingHits.length = 0;
      for (const o of this.orbs) {
        if (!o.active) continue;
        o.active = false;
        o.sprite.setVisible(false);
      }
      this.kx = WORLD.cx;
      this.ky = WORLD.cy;
      this.heading = -Math.PI / 2;
      this.drive.heat = 0;
      this.drive.locked = false;
      this.drive.gear = 1;
      this.zeroV = 0;
      this.knight.clearTint().setAngle(0).setAlpha(1);
      this.cameras.main.centerOn(this.kx, this.ky);
      this.cameras.main.fadeIn(300, 0, 0, 0);
      if (!this.music.start('music_main')) this.audio.playMusic('music_main');
    }
    // 每层从 0 计时，10:00 这一层的 BOSS 进场；刷怪时间线从这一层的 timeOffset 起
    this.floorDiff = MAP.difficulty[Math.max(0, Math.min(MAP.difficulty.length - 1, node.floor - 1))];
    this.elapsed = DEBUG.boss && node.kind !== 'start' ? MAP.floorSec - 3 : 0;
    // 计时归零了：按 elapsed 记时间的东西一起清掉（不然旧时间戳比现在大，滑轮火带一直是刚喷出来的白芯、
    // 还会从上一层最后的位置连一条线拉到这一层的起点；擦痕同理。2026-11-25 Jacky 试玩：出村进第一层「屏幕上巨大的白色条痕迹」）
    this.trailFx.reset();
    this.skids.length = 0;
    this.skidPrev = null;
    this.lastShiftVoiceAt = -999;
    this.bossSpawned = false;
    this.boss = null;
    this.winning = false;
    this.director = new SpawnDirector(this.floorDiff.timeOffset, this.stage?.floor ?? 1);
    // 村庄（起点节点）= 新手教学关：没有腐蚀液、不刷怪，摆木头人
    this.setAcidOff(node.kind === 'start' || !!this.forge);
    this.tut = null;
    this.setVillage(node.kind === 'start');
    this.setVillageAudio(node.kind === 'start');
    if (node.kind === 'start') this.startTutorial();
    // 开场：骑士躺着 → 站起来 → 起跑。这段时间不刷怪、不能操作
    this.controls.cancelHold();
    this.controls.enabled = false;
    const I = MAP.intro;
    const art = this.textures.exists(I.id) && this.anims.exists(`${I.id}:loop`);
    this.intro = { t: 0, dashed: false, art };
    if (art) {
      this.knight.anims.stop();
      this.knight.setTexture(I.id, 0).setOrigin(...originOf(I.id));
      this.knight.play({ key: `${I.id}:loop`, repeat: 0 });
    } else {
      this.knight.setTint(0x2a2530);
    }
    const floor = MAP.floors[Math.min(MAP.floors.length - 1, node.floor)];
    // 晚一点报：第一关时 HUD 刚建，事件发早了收不到
    const title = node.kind === 'start' ? 'THE VILLAGE' : `${floor.name}${node.kind === 'elite' ? '  ·  ELITE' : ''}`;
    this.time.delayedCall(300, () => this.announce(title, floor.color, 40));
    this.sfxOr('sfx_knight_standup', 'sfx_gauge_unlock', { volume: 0.8 });
  }

  /** 开场：没有美术的站起图时，用暗着一格格亮起来 + 背包冒烟当占位；到点了点火冲出去 */
  private updateIntro(dt: number): void {
    const I = MAP.intro;
    const N = this.intro!;
    N.t += dt;
    if (!N.art) {
      const k = Math.min(1, N.t / I.riseSec);
      const steps = [0x2a2530, 0x55505a, 0x8a8590, 0xc8c4cc, 0xffffff];
      const c = steps[Math.min(steps.length - 1, Math.floor(k * (steps.length - 1)))];
      if (c === 0xffffff) this.knight.clearTint();
      else this.knight.setTint(c);
      if (Math.floor((N.t - dt) * 6) !== Math.floor(N.t * 6) && N.t < I.riseSec) {
        const core = this.corePos();
        this.feel.steam(core.x, core.y, 2, 6);
      }
    }
    if (!N.dashed && N.t >= I.dashAt) {
      N.dashed = true;
      this.knight.clearTint();
      this.boostT = SHIFT.upshiftBoostSec * 2;
      this.upshiftFx(false);
      this.feel.punch(this.heading + Math.PI, FEEL.punch.upshift);
      this.sfxOr('sfx_knight_dash_off', 'sfx_upshift');
    }
    if (N.t >= I.endSec) {
      this.intro = null;
      this.controls.enabled = true;
      // 起身图播完：下一帧按朝向重新挑图
      this.knightTex = '';
    }
  }

  /** 一关打完：一圈冲击波把场上的怪全清掉，零件全吸过来；精英关多升一级；然后回地图 */
  private stageClear(): void {
    this.clearing = { t: 0, rewarded: false };
    this.setBulletTime(false);
    this.chain = null;
    this.iframes = 99;
    this.announce('FLOOR CLEARED!', COLORS.heat0, 48);
    this.sfxOr('sfx_stage_clear', 'sfx_levelup');
    const R = 1600;
    this.deathWave = { x: this.kx, y: this.ky, r: R, power: 0.7, ringDelay: 0 };
    let n = 0;
    for (const e of [...this.active]) {
      if (!e.active || e.kind === 'boss') continue;
      if (this.hitEnemy(e, 1e9, Math.atan2(e.y - this.ky, e.x - this.kx), 0)) n++;
    }
    this.deathWave = null;
    this.hazards = [];
    this.feel.massKill('blast', n);
    this.atmosphere.blow(this.kx, this.ky, 900, 1, 2);
    const RL = FEEL.overheatFx.ring;
    const seed = ++this.fxSeed;
    this.rasterFx.add({ x: this.kx, y: this.ky, layer: 'fx', holds: RL.look.frames, tones: RL.tones, realtime: true, build: (f) => ringRuns({ r: 700 / PIXEL.scale, seed }, f, RL.look) });
  }

  private updateClearing(dt: number): void {
    const C = this.clearing!;
    C.t += dt;
    if (!C.rewarded && C.t >= 1.2 && this.stage?.kind === 'elite') {
      C.rewarded = true;
      this.pendingLevels += MAP.elite.bonusLevels;
      this.openLevelUp();
      return;
    }
    if (C.t >= MAP.clearSec && this.pendingLevels <= 0) this.nextStage();
  }

  /** 已经切去世界地图（这个场景睡着），醒来前不再开循环音 */
  private away = false;

  /** 正在黑屏切到下一层（这段时间不刷怪） */
  private leaving = false;

  /**
   * 打完一层（或村庄教学关）直接进下一层（2026-11-27 Jacky：「我们这个游戏取消地图」）：停掉循环音和音乐、黑一下屏，
   * 场地清空、骑士回中间、播开场（startStage）。世界地图场景（MapScene）留着不删，只是不再进去；网址带 ?map 还能看
   */
  private nextStage(): void {
    if (this.leaving) return;
    let next: MapNode | undefined;
    if (this.levelId !== null) {
      // 关卡选择开的局：只有教学关练完会接着进第一关（和原来一样），并记下教学关通过、第一关进过
      if (this.levelId !== 0) return;
      this.flushKills(true);
      this.levelId = 1;
      next = levelNode(1);
      this.markEntered();
    } else {
      next = advance();
    }
    if (!next) return;
    this.leaving = true;
    this.clearing = null;
    this.iframes = 0;
    this.controls.cancelHold();
    this.audio.stopLoops();
    this.music.stop(MUSIC_FADE.end);
    // 村庄的曲子是单轨放的，不在分层引擎里，单独停
    if (this.villageAudioOn) this.audio.stopMusic();
    const cam = this.cameras.main;
    cam.fadeOut(260, 0, 0, 0);
    cam.once(Phaser.Cameras.Scene2D.Events.FADE_OUT_COMPLETE, () => {
      this.leaving = false;
      this.startStage(next, false);
    });
  }


  // ———————————————————————————— 机械改造 ————————————————————————————

  /** 一道固定在原地的刀光（不跟着骑士走）：按真实时间播，用刀光同一套逐像素画法。r、width 是屏幕像素 */
  private slashAt(x: number, y: number, dir: number, r: number, half: number, width: number, thrust: boolean, tone: number, side: 1 | -1 = 1): void {
    const SL = FEEL.slash;
    const S = PIXEL.scale;
    const seed = ++this.fxSeed;
    const tones = SL.tones[Phaser.Math.Clamp(tone, 0, SL.tones.length - 1)];
    const spec = { kind: (thrust ? 'thrust' : 'arc') as 'thrust' | 'arc', dir, r: r / S, half, side, width: width / S, start: thrust ? 0 : SL.thrustStartPx / S, seed };
    this.rasterFx.add({ x, y, layer: 'fx', holds: SL.look.frames, tones, realtime: true, build: (f) => slashRuns(spec, f, SL.look) });
  }

  /** 在零档、改造也有：一切到零档就开始蓄力（滑行时也算，2026-11-27 Jacky），到时间开火 */
  private zeroArmed(): boolean {
    return this.drive.gear === 0 && this.stats.zeroLv >= 1 && !this.drive.locked;
  }

  /** 零档停稳了（有没有改造都算）：骑士换成刹停的静止姿势，不再原地踏步 */
  private zeroStopped(): boolean {
    return this.drive.gear === 0 && this.zeroV <= MODS.zero.stopSpeed;
  }

  /**
   * 零档射击（MODS.zero）：一切到零档就自动蓄力（一边往前滑 slideSec 秒一边蓄），chargeSec 秒开火，每秒 shotsPerSec 发打身边的怪，扫 fireSec 秒后自动挂 afterGear 档冲出去。
   * 2026-11-27 Jacky：原来要停稳才开始蓄力、蓄 2.5 秒 → 切到零档就开始、蓄 2 秒，滑行加长到 1.5 秒。
   * 2026-11-26 Jacky：原来是「停稳后按住 Shift 蓄力」，和长按 Shift 升档冲突（不想射击的人没法正常升档）→ 改成停稳就自动打，
   * Shift 在零档里照常是升降档：长按 / 短按都挂回 1 档，蓄力、扫射跟着取消。
   * 2 级射程越扫越远；3 级蓄力和扫射期间一直是子弹时间（骑士以外慢到 1/5）。全部按真实时间算。
   */
  private updateZero(rdt: number): void {
    const Z = MODS.zero;
    // 冷却倒数、进 0 档的急冷（真实时间）；冷却刚好结束：上膛声 + 冷却圈白闪
    if (this.drive.tickZero(rdt)) {
      this.zeroReadyT = Z.cdRing.readyBlinks * 2 * Z.cdRing.blinkSec;
      this.sfxOr('sfx_zero_ready', 'sfx_orb', { volume: 0.8 });
    }
    this.zeroDenyT = Math.max(0, this.zeroDenyT - rdt);
    this.zeroReadyT = Math.max(0, this.zeroReadyT - rdt);
    const armed = this.zeroArmed();
    // 子弹时间：一进零档就开（3 级），扫完或离开零档就关
    const fireDone = this.zeroFireT >= Z.fireSec;
    this.setBulletTime(this.stats.zeroLv >= 3 && armed && !fireDone);
    if (!armed) {
      if (this.zeroCharging) this.audio.stop('sfx_zero_charge');
      this.drive.zeroFiring = false;
      this.zeroHoldT = 0;
      this.zeroFireT = -1;
      this.zeroCharging = false;
      return;
    }
    this.zeroHoldT += rdt;
    if (this.zeroFireT < 0) {
      // 蓄力：一圈光往骑士身上收，越收越亮
      if (!this.zeroCharging) {
        this.zeroCharging = true;
        this.sfxOr('sfx_zero_charge', 'sfx_heat_warning', { volume: 0.8 });
      }
      if (this.zeroHoldT >= Z.chargeSec) {
        this.zeroCharging = false;
        this.zeroFireT = 0;
        this.zeroShotsFired = 0;
        this.drive.zeroFiring = true;
        const c = this.corePos();
        this.feel.sparkle(c.x, c.y, 18, [0xffffff, COLORS.heat0, COLORS.heat1]);
        this.feel.punch(this.heading + Math.PI, FEEL.punch.upshift);
        this.announce('OPEN FIRE!', COLORS.heat0, 30);
      }
      return;
    }
    if (fireDone) return;
    // 一轮打几发看等级（40 / 60 / 100），射速线性往上涨（rules/mods.ts zeroShotsDue）
    this.zeroFireT += rdt;
    const total = Z.shots[Math.max(0, Math.min(Z.shots.length, this.stats.zeroLv) - 1)];
    const due = zeroShotsDue(this.zeroFireT, total, Z.fireSec, Z.rampMul);
    while (this.zeroShotsFired < due) {
      this.zeroShotsFired++;
      this.zeroShoot();
    }
    // 扫完：进冷却，直接挂到 afterGear 档冲出去
    if (this.zeroFireT >= Z.fireSec) {
      this.drive.startZeroCooldown();
      this.setBulletTime(false);
      while (this.drive.gear < Z.afterGear && this.drive.shiftUp()) {
        // 一档一档挂上去
      }
      // 这也是升档：有旋风斩就放一圈
      if (this.stats.slashLv >= 1) this.spinSlash();
      this.zeroCharging = false;
      this.boostT = SHIFT.upshiftBoostSec * 2;
      this.upshiftFx(false);
      this.feel.punch(this.heading + Math.PI, FEEL.punch.upshift);
      this.audio.sfx('sfx_upshift', { detune: 120 });
    }
  }

  private setBulletTime(on: boolean): void {
    if (on === this.bulletTime) return;
    this.bulletTime = on;
    this.feel.bulletScale = on ? MODS.zero.bulletTime : 1;
    this.sfxOr(on ? 'sfx_bullet_time_in' : 'sfx_bullet_time_out', 'sfx_downshift', { volume: 0.9 });
  }

  /** 一发：在射程里最近的几只里随机挑一只，直接打中（曳光 + 枪口火 + 火花），加一点热 */
  private zeroShoot(): void {
    const Z = MODS.zero;
    const range = zeroRange(Z.range * this.stats.rangeMul, this.zeroFireT, Z.fireSec, this.stats.zeroLv, Z.maxRangeMul);
    const near: Enemy[] = [];
    this.grid.forEachNear(this.kx, this.ky, range + MAX_ENEMY_R, (e) => {
      if (e.active && !e.entering && Math.hypot(e.x - this.kx, e.y - this.ky) <= range + e.r) near.push(e);
    });
    const mx = this.kx;
    const my = this.ky - FEEL.slash.liftPx;
    if (near.length === 0) {
      // 身边没怪：照样打（往前方打空），发数、热量照算
      const dir = this.heading + (Math.random() - 0.5) * 0.5;
      this.slashAt(mx, my, dir, range * (0.5 + Math.random() * 0.4), 0, Z.beamWidth, true, 3);
      this.feel.embers(mx + Math.cos(dir) * 14, my + Math.sin(dir) * 14, dir, 2);
      this.drive.heat = Math.min(HEAT.max, this.drive.heat + Z.heatPerShot);
      this.zeroShotSfx(0.45);
      this.events.emit('strike', 'thrust');
      return;
    }
    near.sort((a, b) => Math.hypot(a.x - this.kx, a.y - this.ky) - Math.hypot(b.x - this.kx, b.y - this.ky));
    const e = near[Math.floor(Math.random() * Math.min(4, near.length))];
    const dir = Math.atan2(e.y - e.r * 0.5 - my, e.x - mx);
    const hx = e.x - Math.cos(dir) * e.r * 0.4;
    const hy = e.y - e.r * 0.5 - Math.sin(dir) * e.r * 0.4;
    // 4 档那种粗的突刺光，从枪口打到怪身上
    this.slashAt(mx, my, dir, Math.hypot(hx - mx, hy - my) + 10, 0, Z.beamWidth, true, 3);
    this.feel.hitSparks(hx, hy, dir, true);
    this.feel.embers(mx + Math.cos(dir) * 14, my + Math.sin(dir) * 14, dir, 2);
    if (this.hitEnemy(e, gearSpec(Z.damageGear).attack.damage * this.stats.damageMul, dir, Z.knockback)) this.feel.punch(dir, FEEL.punch.kill1);
    this.drive.heat = Math.min(HEAT.max, this.drive.heat + Z.heatPerShot);
    this.zeroShotSfx(0.55);
    this.events.emit('strike', 'thrust');
  }

  /**
   * 零档一发的枪声：射速涨到每秒 50 发时每发只隔 20 毫秒，每声 120 毫秒会叠成一团（音频会话 2026-11-27 提醒），
   * 所以两声之间至少隔 MODS.zero.shotSfxGap 秒（真实时间），中间那几发不出声
   */
  private zeroShotSfx(volume: number): void {
    const now = this.time.now / 1000;
    if (now - this.zeroSfxAt < MODS.zero.shotSfxGap) return;
    this.zeroSfxAt = now;
    this.sfxOr('sfx_zero_shot', 'sfx_hit', { volume, detune: (Math.random() - 0.5) * 200 });
  }

  /** 连锁斩击的第一只：身前指示区里最近的 */
  private chainFirst(): Enemy | null {
    const S = MODS.slash;
    let best: Enemy | null = null;
    let bd = Infinity;
    this.grid.forEachNear(this.kx, this.ky, S.zoneRange + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering) return;
      if (!inChainZone({ x: this.kx, y: this.ky }, this.heading, e, S.zoneRange + e.r, S.zoneHalfDeg * DEG)) return;
      const d = Math.hypot(e.x - this.kx, e.y - this.ky);
      if (d < bd) {
        bd = d;
        best = e;
      }
    });
    return best;
  }

  private startChain(first: Enemy): void {
    this.chain = { phase: 'hop', t: 0, fromX: this.kx, fromY: this.ky, target: first, dir: Math.atan2(first.y - this.ky, first.x - this.kx), hops: 0, hit: new Set() };
    this.missileT = 0;
    this.pendingHits.length = 0;
    this.announce('CHAIN SLASH!', COLORS.heat0, 34);
    // 时停：骑士以外几乎停住
    this.feel.bulletScale = MODS.slash.worldScale;
  }

  /** 连锁斩击：一跳一跳冲到下一只身上砍一刀（真实时间，卡帧不拖慢），砍完停一下放 360° 大斩。全程无敌 */
  private updateChain(rdt: number): void {
    const C = this.chain!;
    const S = MODS.slash;
    this.iframes = Math.max(this.iframes, 0.2);
    C.t += rdt;
    if (C.phase === 'hop') {
      const e = C.target;
      // 目标会动：终点跟着它，停在它身前一点
      const tx = e.x - Math.cos(C.dir) * e.r * 0.5;
      const ty = e.y - Math.sin(C.dir) * e.r * 0.5;
      const k = Math.min(1, C.t / S.hopSec);
      const c = this.arena.clamp(C.fromX + (tx - C.fromX) * k, C.fromY + (ty - C.fromY) * k, PLAYER.radius);
      this.kx = c.x;
      this.ky = c.y;
      this.heading = C.dir;
      if (k < 1) return;
      // 到了：砍。冲过来的那一路留一道突刺形的残光，身上一道横斩
      const dist = Math.hypot(this.kx - C.fromX, this.ky - C.fromY);
      if (dist > 20) this.slashAt(C.fromX, C.fromY - FEEL.slash.liftPx, C.dir, dist + 20, 0, 26, true, 3);
      this.slashAt(this.kx, this.ky - FEEL.slash.liftPx, C.dir + (C.hops % 2 ? 0.6 : -0.6), 80, 70 * DEG, 30, false, 4, C.hops % 2 ? 1 : -1);
      C.hit.add(e);
      if (e.active) {
        this.feel.hitmark(e.x, e.y - e.r * 0.5, 26);
        this.feel.hitSparks(e.x, e.y - e.r * 0.5, C.dir, true);
        this.hitEnemy(e, S.hopDamage * this.stats.damageMul, C.dir, FEEL.target.knockback);
      }
      this.feel.punch(C.dir, FEEL.punch.kill2);
      this.feel.hitstop('kill', true);
      this.sfxOr('sfx_chain_slash', 'sfx_slash_3', { detune: C.hops * 60 });
      C.hops++;
      const next = C.hops < S.maxHops ? this.chainNextEnemy(e.x, e.y, C.dir, C.hit) : null;
      if (next) {
        C.fromX = this.kx;
        C.fromY = this.ky;
        C.target = next;
        C.dir = Math.atan2(next.y - this.ky, next.x - this.kx);
        C.t = 0;
      } else {
        C.phase = 'pause';
        C.t = 0;
      }
    } else if (C.t >= S.pauseSec) {
      this.chain = null;
      this.feel.bulletScale = this.bulletTime ? MODS.zero.bulletTime : 1;
      this.chainCd = S.cooldownSec;
      this.chainFinisher();
      this.iframes = Math.max(this.iframes, 0.4);
    }
  }

  private chainNextEnemy(x: number, y: number, dir: number, hit: Set<Enemy>): Enemy | null {
    const S = MODS.slash;
    const cands: Enemy[] = [];
    this.grid.forEachNear(x, y, S.hopRange + MAX_ENEMY_R, (e) => {
      if (e.active && !e.entering && !hit.has(e)) cands.push(e);
    });
    const i = chainNext({ x, y }, dir, cands, new Set<number>(), S.hopRange, S.hopConeDeg * DEG);
    return i >= 0 ? cands[i] : null;
  }

  /** 收尾：一圈 360° 大斩，砍到的推开（和爆炸的冲击波同一套），镜头狠狠震一下 */
  private chainFinisher(): void {
    const S = MODS.slash;
    const R = S.finisherR * this.stats.rangeMul;
    this.deathWave = { x: this.kx, y: this.ky, r: R, power: 0.8, ringDelay: 0 };
    let kills = 0;
    this.grid.forEachNear(this.kx, this.ky, R + MAX_ENEMY_R, (e) => {
      if (!e.active || Math.hypot(e.x - this.kx, e.y - this.ky) > R + e.r) return;
      if (this.hitEnemy(e, S.finisherDamage * this.stats.damageMul, Math.atan2(e.y - this.ky, e.x - this.kx), 0)) kills++;
      else this.shoveEnemy(e);
    });
    this.deathWave = null;
    // 一圈：四道横斩首尾相接 + 一道冲击环
    for (let i = 0; i < 4; i++) this.slashAt(this.kx, this.ky - FEEL.slash.liftPx, this.heading + (i * Math.PI) / 2, R * 0.85, 50 * DEG, 40, false, 4, 1);
    const RL = FEEL.overheatFx.ring;
    const seed = ++this.fxSeed;
    this.rasterFx.add({ x: this.kx, y: this.ky, layer: 'fx', holds: RL.look.frames, tones: RL.tones, realtime: true, build: (f) => ringRuns({ r: R / PIXEL.scale, seed }, f, RL.look) });
    this.feel.bigTrauma(FEEL.trauma.eliteKill);
    this.feel.hitstop('eliteKill', true);
    this.feel.massKill('slash', kills);
    this.atmosphere.blow(this.kx, this.ky, R * 1.4, 1, 1.2);
    this.sfxOr('sfx_chain_finisher', 'sfx_overheat_boom', { volume: 0.8 });
  }

  /**
   * 旋风斩（过热斩击 1 级；2026-11-27 Jacky：「每次升档……都会触发三百六十度范围的劈砍……刀光的特效要重做，要比普通攻击的频率更快，
   * 范围更大，并且形状也要不一样，并且伴有大量的特效，而且最好是在斩击的时候加一点慢动作」）。
   * 一圈 360° 判定（半径、伤害随档位涨，见 MODS.slash），砍不死的推开；刀光是一整圈从刀头甩满（外圈一道、里圈反着一道，FEEL.spin），
   * 再加冲击环、往外崩的火星、圈上一圈火花、震屏、吹开雾、一亮，最后慢一下（FEEL.slowmo.spinSlash）
   */
  private spinSlash(): void {
    const S = MODS.slash;
    const SP = FEEL.spin;
    const g = Math.max(1, this.drive.gear);
    const R = (S.spinR + S.spinRPerGear * g) * this.stats.rangeMul;
    const dmg = (S.spinDamage + S.spinDamagePerGear * g) * this.stats.damageMul;
    const { kx, ky } = this;
    // 判定：圈里的怪（还在场地边缘显形的不算）
    this.deathWave = { x: kx, y: ky, r: R, power: 0.6, ringDelay: 0 };
    let kills = 0;
    this.grid.forEachNear(kx, ky, R + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering || Math.hypot(e.x - kx, e.y - ky) > R + e.r) return;
      const dir = Math.atan2(e.y - ky, e.x - kx);
      this.feel.hitSparks(e.x, e.y - e.r * 0.5, dir, true);
      if (this.hitEnemy(e, dmg, dir, 0)) kills++;
      else this.shoveEnemy(e);
    });
    this.deathWave = null;
    const px = PIXEL.scale;
    this.spinSide = this.spinSide === 1 ? -1 : 1;
    const cy = ky - FEEL.slash.liftPx;
    const V = SP.variants[g];
    let tones: readonly number[];
    if (V) {
      // 第二版（FEEL.spin.variants）：几道细月牙错开半径围着转、色阶打散到更细的色板、刀后面带风线，刀头喷细碎火星
      const look = { ...FEEL.slash.look, ...V.look } as typeof FEEL.slash.look;
      const spec = {
        blades: V.blades, half: V.halfDeg * DEG, width: (R * V.widthMul) / px, rMin: (R * V.rMin) / px, rMax: R / px,
        dir: this.heading, side: this.spinSide, rot: V.rotDeg.map((d) => d * DEG), seed: ++this.fxSeed,
      };
      // 跟着骑士转（刀光放慢以后，骑士跑出去一截，旋风还留在原地）
      const follow = (): { x: number; y: number } => ({ x: this.kx, y: this.ky - FEEL.slash.liftPx });
      this.rasterFx.add({ x: kx, y: cy, layer: 'fx', holds: look.frames, tones: V.palette, realtime: true, follow, build: (f) => spinRuns(spec, f, look, V.scatter, V.streaks) });
      this.spinFx.add(kx, cy, spec, look.frames, V.palette, V.particles, follow);
      tones = [0, 2, 4, 6, 8].map((i) => V.palette[Math.min(V.palette.length - 1, i)]);
    } else {
      // 老画法：外圈一道、里圈反着转一道，每次换一边转；颜色按升到的档位（FEEL.spin.tones：1 档白 → 5 档红到发黑）
      const look = { ...FEEL.slash.look, ...SP.look };
      tones = SP.tones[Phaser.Math.Clamp(g - 1, 0, SP.tones.length - 1)];
      const rings: [number, number, 1 | -1][] = [[1, 1, this.spinSide], [SP.innerR, SP.innerW, this.spinSide === 1 ? -1 : 1]];
      for (const [rMul, wMul, side] of rings) {
        const seed = ++this.fxSeed;
        const spec = { kind: 'arc' as const, dir: this.heading, r: (R * rMul) / px, half: Math.PI, side, width: (R * SP.widthMul * wMul) / px, start: 0, seed };
        this.rasterFx.add({ x: kx, y: cy, layer: 'fx', holds: look.frames, tones, realtime: true, build: (f) => slashRuns(spec, f, look) });
      }
    }
    // 冲击环（和过热爆炸同一种按像素算的环）
    const RL = FEEL.overheatFx.ring;
    const ringSeed = ++this.fxSeed;
    this.rasterFx.add({ x: kx, y: ky, layer: 'fx', holds: RL.look.frames, tones, realtime: true, build: (f) => ringRuns({ r: R / px, seed: ringSeed }, f, RL.look) });
    // 火星：圈上一圈往外飞，再从身上往四面崩一把。第二版的刀自己一路喷细碎火星（spinFx），
    // 这圈白火星就不要了（截图里一圈白点像下雪），身上那把也减到三成
    if (!V) {
      for (let i = 0; i < SP.ringSparks; i++) {
        const a = (i / SP.ringSparks) * Math.PI * 2 + this.rng.range(-0.1, 0.1);
        this.feel.embers(kx + Math.cos(a) * R * 0.92, cy + Math.sin(a) * R * 0.92, a, 1);
      }
    }
    const n = Math.round((SP.burst + SP.burstPerGear * g) * (V ? 0.3 : 1));
    for (let i = 0; i < n; i++) this.feel.embers(kx, cy, this.rng.range(0, Math.PI * 2), 1);
    // 震屏、吹开雾、一亮、声音、慢一下（整屏白闪试过：前两帧整个画面发白，刀光的形状反而看不见，去掉了）
    this.feel.bigTrauma(FEEL.trauma.eliteKill);
    this.atmosphere.blow(kx, ky, R * 1.3, 1, 1);
    this.blastLights.push({ x: kx, y: ky, t: BREAK.explosion.lightSec });
    this.sfxOr('sfx_spin_slash', 'sfx_chain_finisher', { volume: 0.75, detune: (g - 3) * 100 });
    this.feel.slowmo('spinSlash');
    this.feel.massKill('slash', kills);
  }

  /** 冲击波回收（火箭冲刺 3 级）：环往外扩、停一下、缩回骑士身上，缩回来的路上扫到的怪挨一下并被拽过来 */
  private updateRecalls(dt: number, g: Phaser.GameObjects.Graphics): void {
    const L = MODS.rocket.recall;
    const RL = FEEL.overheatFx.ring;
    for (let i = this.recalls.length - 1; i >= 0; i--) {
      const w = this.recalls[i];
      w.t += dt;
      const at = recallAt(w.t, w.r0, L);
      if (!at) {
        this.recalls.splice(i, 1);
        continue;
      }
      // 缩回来时圆心跟着骑士
      if (at.phase === 'back') {
        if (!w.back) {
          w.back = true;
          this.sfxOr('sfx_shockwave_return', 'sfx_downshift');
        }
        const k = Math.min(1, (w.t - L.expandSec - L.holdSec) / L.returnSec);
        w.x += (this.kx - w.x) * k;
        w.y += (this.ky - w.y) * k;
        this.grid.forEachNear(w.x, w.y, at.r + MAX_ENEMY_R, (e) => {
          if (!e.active || w.hit.has(e)) return;
          const d = Math.hypot(e.x - w.x, e.y - w.y);
          if (Math.abs(d - at.r) > e.r + 14) return;
          w.hit.add(e);
          const dir = Math.atan2(w.y - e.y, w.x - e.x);
          if (!this.hitEnemy(e, w.dmg, dir + Math.PI, 0)) {
            e.x += Math.cos(dir) * L.pullPx;
            e.y += Math.sin(dir) * L.pullPx;
          }
        });
      }
      // 一道细环：往外扩时热（白黄），停住时变橙、开始碎，缩回来时又热起来
      const look = { ...RL.look, frames: [{ hold: 1, r: 1, w: at.phase === 'back' ? 0.06 : 0.045, cool: at.phase === 'hold' ? 0.25 : 0.05, erode: at.phase === 'hold' ? 0.3 : 0.1 }] };
      const runs = ringRuns({ r: at.r / PIXEL.scale, seed: w.seed + Math.floor(w.t * 20), squash: 0.92 }, 0, look);
      this.drawRuns(g, w.x, w.y, runs, RL.tones);
    }
  }

  /** 一串逐像素横条画到某个图层（相对中心的美术像素） */
  private drawRuns(g: Phaser.GameObjects.Graphics, x: number, y: number, runs: { x: number; y: number; len: number; tone: number }[], tones: readonly number[]): void {
    const S = PIXEL.scale;
    const ox = snap(x);
    const oy = snap(y);
    for (const r of runs) {
      g.fillStyle(tones[Math.min(tones.length - 1, r.tone)], 1);
      g.fillRect(ox + r.x * S, oy + r.y * S, r.len * S, S);
    }
  }

  /** 改造的画面：零档蓄力的收拢光圈、扫射曳光、连锁指示区、冲击波回收、子弹时间压暗 */
  private drawMods(dt: number, rdt: number, g: Phaser.GameObjects.Graphics): void {
    const S = PIXEL.scale;
    this.updateRecalls(dt, g);
    // 曳光：一格一格的直线，白芯黄边
    for (let i = this.tracers.length - 1; i >= 0; i--) {
      const t = this.tracers[i];
      t.t -= rdt;
      if (t.t <= 0) {
        this.tracers.splice(i, 1);
        continue;
      }
      const n = Math.max(1, Math.round(Math.hypot(t.x1 - t.x0, t.y1 - t.y0) / S));
      for (let k = 0; k <= n; k++) {
        const u = k / n;
        g.fillStyle(u > 0.75 ? 0xffffff : u > 0.3 ? 0xffe6a0 : 0xffb040, 1);
        g.fillRect(snap(t.x0 + (t.x1 - t.x0) * u), snap(t.y0 + (t.y1 - t.y0) * u), S, S);
      }
    }
    // 零档蓄力：一圈环从外往里收，收到身上就开火
    if (this.zeroCharging) {
      const k = Math.min(1, this.zeroHoldT / MODS.zero.chargeSec);
      const RL = FEEL.overheatFx.ring;
      const r = (1 - k) * 46 + 8;
      const runs = ringRuns({ r, seed: 7 + Math.floor(this.zeroHoldT * 12), squash: 0.8 }, k > 0.8 ? 0 : 1, RL.look);
      this.drawRuns(g, this.kx, this.ky - 14, runs, RL.tones);
    }
    // 连锁斩击时停：整个画面压暗（骑士画在这层上面）
    if (this.chain) {
      const v = this.cameras.main.worldView;
      g.fillStyle(0x07050a, MODS.slash.dim).fillRect(v.x, v.y, v.width, v.height);
    }
    // 零档蓄力、扫射时的射程：方向圈撑到射程来显示（drawSteerRing；原来这里画一圈点，2026-11-26 去掉，免得两圈叠着）
    // 子弹时间：画面压一层冷色
    if (this.bulletTime) {
      const v = this.cameras.main.worldView;
      g.fillStyle(0x10183a, 0.28).fillRect(v.x, v.y, v.width, v.height);
    }
    // 连锁指示区：身前一个扇形，边上一圈点线；里面有能砍的就亮、一闪一闪
    this.chainReady = false;
    if (this.stats.slashLv >= 3 && !this.chain && !this.dying && !this.drive.locked && this.drive.gear >= 1) {
      const M = MODS.slash;
      const charged = this.chainCd <= 0;
      this.chainReady = charged && this.iframes <= 0 && this.chainFirst() !== null;
      const R = M.zoneRange;
      const half = M.zoneHalfDeg * DEG;
      // 点线 = 冷却充能条：沿「左边 → 弧 → 右边」按冷却进度一格格亮起来；满了闪几下；里面有能砍的时候亮黄
      const pts: [number, number][] = [];
      for (let d = 40; d < R; d += S * 4) pts.push([this.heading - half, d]);
      const steps = Math.ceil((R * half * 2) / (S * 4));
      for (let i = 0; i <= steps; i++) pts.push([this.heading - half + (2 * half * i) / steps, R]);
      for (let d = R - S * 4; d >= 40; d -= S * 4) pts.push([this.heading + half, d]);
      const fill = charged ? pts.length : Math.floor(pts.length * (1 - this.chainCd / M.cooldownSec));
      const blinking = this.chainBlinkT > 0 && Math.floor(this.chainBlinkT / M.blinkSec) % 2 === 0;
      for (let i = 0; i < pts.length; i++) {
        const [a, d] = pts[i];
        const lit = i < fill;
        const color = blinking ? 0xffffff : this.chainReady ? 0xffe6a0 : lit ? 0xe8a93a : 0x3a2a20;
        g.fillStyle(color, lit || blinking ? 0.95 : 0.5);
        g.fillRect(snap(this.kx + Math.cos(a) * d), snap(this.ky + Math.sin(a) * d * 0.8), S, S);
      }
    }
  }

  /** 生命归零：先播倒下（往前扑、打滚、咽气），播完再弹结算（FEEL.playerDeath） */
  private die(): void {
    if (this.dying || this.ended || this.winning) return;
    const P = FEEL.playerDeath;
    this.controls.enabled = false;
    this.missileT = 0;
    this.pendingHits.length = 0;
    this.setBulletTime(false);
    this.audio.stopLoops();
    this.audio.sfx(this.audio.has('sfx_player_down') ? 'sfx_player_down' : 'sfx_player_hurt');
    this.feel.slowmo('playerDeath');
    this.feel.bigTrauma(P.trauma);
    // 有美术的倒地图就播图（朝向同骑士现在的朝向），没有就按 90° 一格格翻
    const dirName = this.knightFacing !== null ? KNIGHT_DIRS.names[this.knightFacing] : null;
    const tex = dirName ? `knight_px_death_${dirName}` : '';
    const art = !!dirName && this.textures.exists(tex) && this.anims.exists(`${tex}:loop`);
    if (art) {
      this.knight.anims.stop();
      this.knight.setTexture(tex, 0).setOrigin(...originOf(tex));
      this.knight.play({ key: `${tex}:loop`, repeat: 0 });
    } else {
      // 绕身体中间翻：锚点从脚底挪到中间，位置跟着补
      this.knight.anims.stop();
      const oy = this.knight.originY;
      this.knight.setOrigin(0.5, 0.5);
      this.dying = null;
      this.knight.setData('deathOy', (oy - 0.5) * this.knight.displayHeight);
    }
    this.dying = {
      t: 0, x0: this.kx, y0: this.ky, dir: this.heading, art, spin: Math.cos(this.heading) >= 0 ? 1 : -1, breathed: false,
      oy: art ? 0 : (this.knight.getData('deathOy') as number) ?? 0,
    };
  }

  /** 倒下那一段：往前扑、滑一段停住，打滚（没图时 90° 一格格翻），咽气，最后弹结算 */
  private updateDying(dt: number): void {
    const D = this.dying!;
    const P = FEEL.playerDeath;
    D.t += dt;
    const k = Math.min(1, D.t / P.slideSec);
    const dist = P.slidePx * (1 - (1 - k) * (1 - k));
    const c = this.arena.clamp(D.x0 + Math.cos(D.dir) * dist, D.y0 + Math.sin(D.dir) * dist, PLAYER.radius);
    this.kx = c.x;
    this.ky = c.y;
    if (!D.art) {
      // 一格 90°：滚 rolls 圈，停在侧躺（再多翻一格）
      const quarters = Math.min(P.rolls * 4 + 1, Math.floor((D.t / P.rollSec) * (P.rolls * 4 + 1)));
      // 每翻满一圈（和刚着地那一下）磕一声
      const prevQ = Math.round(this.knight.angle / 90) * D.spin;
      if (quarters !== prevQ && quarters % 4 === 1 && quarters > 1) this.sfxOr('sfx_player_roll', 'sfx_hit', { volume: 0.7 });
      this.knight.setAngle(D.spin * quarters * 90);
    }
    this.knight.setPosition(snap(this.kx), snap(this.ky - D.oy)).setDepth(ysort(this.ky));
    this.flamesBehind.setDepth(this.knight.depth - 2e-4);
    this.underLayer.setDepth(this.knight.depth - 3e-4);
    this.knight.setAlpha(1);
    if (!D.breathed && D.t >= P.breathAt) {
      // 咽气：背包冒最后一口烟，引擎熄火，身体暗下去
      D.breathed = true;
      const core = this.corePos();
      this.feel.steam(core.x, core.y, P.puff, 10);
      this.audio.sfx(this.audio.has('sfx_player_last_breath') ? 'sfx_player_last_breath' : 'sfx_downshift');
      this.knight.setTint(P.tint);
    }
    if (D.t >= P.endAt) this.endRun(false);
  }

  private damageKnight(amount: number): void {
    if (this.iframes > 0 || this.missileT > 0 || this.ended || this.dying || this.winning || DEBUG.god) return;
    this.hp -= amount;
    this.events.emit('hudpulse', 'hurt', 0);
    // 挨打：连击清零（2026-11-25 Jacky：「玩家受到伤害之后连击数清零」；过热炸到自己不算）
    this.combo.reset();
    this.iframes = PLAYER.iframesSec;
    this.feel.bigTrauma(FEEL.trauma.playerHurt);
    this.feel.hitstop('playerHurt', true);
    this.flash(60, 255, 60, 60);
    this.audio.sfx('sfx_player_hurt');
    if (this.hp <= 0) this.die();
  }

  // ———————————————————————————— 敌人 ————————————————————————————

  private rebuildGrid(): void {
    this.grid.clear();
    const act = this.active;
    let w = 0;
    for (let i = 0; i < act.length; i++) {
      const e = act[i];
      if (!e.active) continue;
      act[w++] = e;
      this.grid.insert(e);
    }
    act.length = w;
  }

  /** 同一种怪有几个外观时随机挑一个已加载的；都没加载就用第一个（会画占位块） */
  private pickEnemyTexture(id: EnemyId): string {
    const t = ENEMY_TEXTURE[id];
    if (typeof t === 'string') return t;
    const ok = t.filter((k) => this.textures.exists(k));
    // 外观只是好看，用独立的随机数，不占玩法的固定种子序列（?seed 复现时刷怪不受影响）
    return ok.length > 0 ? ok[Math.floor(Math.random() * ok.length)] : t[0];
  }

  private spawnEnemy(id: EnemyId | 'boss', elite: boolean, x: number, y: number): Enemy {
    let e = this.enemies.find((x) => !x.active);
    const plain = id === 'boss' ? 'boss_malvex' : this.pickEnemyTexture(id);
    // 精英怪有原生大图（<编号>_elite，动作和发光照旧接在后面）就原样显示；没有才把普通图放大 ELITE.scale 倍
    const native = elite && this.textures.exists(plain + ELITE.texSuffix);
    const tex = native ? plain + ELITE.texSuffix : plain;
    if (!e) {
      const sprite = this.add.sprite(x, y, tex).setDepth(5);
      e = {
        x, y, r: 10, kind: id, spec: null, sprite, hp: 1, maxHp: 1, active: true, elite, speed: 0, contact: 0, energy: 0,
        kvx: 0, kvy: 0, state: 'walk', stateT: 0, dir: 0, phase: 0, fireT: 0, flashT: 0, dashHit: -1, baseScale: 1,
        entering: false, enterDir: 0, appearT: 0, appearSec: 0, squashT: 0, jitterT: 0, actionT: 0, shove: null, hop: 0, baseTex: tex, glow: null, dustT: 0,
      };
      this.enemies.push(e);
    }
    const spec = id === 'boss' ? null : ENEMIES[id];
    const scaleMul = elite ? ELITE.scale : 1;
    e.x = x;
    e.y = y;
    e.kind = id;
    e.spec = spec;
    e.elite = elite;
    e.active = true;
    e.r = (spec ? spec.radius : BOSS.radius) * scaleMul;
    e.maxHp = e.hp = (spec ? spec.hp * (this.floorDiff?.hpMul ?? 1) * this.endlessHpMul : BOSS.hp * (this.floorDiff?.bossHpMul ?? 1)) * (elite ? ELITE.hpMul : 1);
    e.speed = spec ? spec.speed : BOSS.speed;
    e.contact = spec ? spec.contactDamage : BOSS.contactDamage;
    e.energy = (spec ? spec.energy : 0) * (elite ? ELITE.energyMul : 1);
    e.kvx = e.kvy = 0;
    e.shove = null;
    e.hop = 0;
    e.state = 'walk';
    e.stateT = 0;
    e.phase = this.rng.range(0, Math.PI * 2);
    e.fireT = RANGED.fireEverySec * this.rng.range(0.4, 1);
    e.flashT = 0;
    e.dashHit = -1;
    e.entering = false;
    e.enterDir = 0;
    e.appearT = 0;
    e.appearSec = 0;
    e.sprite.setAlpha(1);
    e.squashT = 0;
    e.jitterT = 0;
    e.actionT = 0;
    e.dustT = 0;
    e.mvx = 0;
    e.mvy = 0;
    e.carried = 0;
    e.baseTex = tex;
    e.sprite.anims.timeScale = 1;
    e.sprite.setTexture(tex).setVisible(true).setActive(true).clearTint();
    e.baseScale = displayScale(this, tex) * (native ? 1 : scaleMul);
    e.sprite.setScale(e.baseScale).setOrigin(...originOf(tex)).setPosition(x, y).setDepth(ysort(y));
    if (this.anims.exists(`${tex}:loop`)) e.sprite.play(`${tex}:loop`);
    this.active.push(e);
    return e;
  }

  /**
   * 换怪的动作图（冲锋、开炮、喷火、召唤）；action 为 null 时换回走路图。
   * 没有这张动作图就什么都不做。只播一遍的动作至少保持到播完。
   */
  private enemyAction(e: Enemy, action: string | null, holdSec = 0): void {
    const base = e.baseTex;
    const tex = action ? `${base}_${action}` : base;
    if (!this.textures.exists(tex)) return;
    const key = `${tex}:loop`;
    const anim = this.anims.exists(key) ? this.anims.get(key) : null;
    if (anim) e.sprite.play(key);
    else e.sprite.setTexture(tex);
    e.actionT = action ? Math.max(holdSec, anim && anim.repeat === 0 ? anim.duration / 1000 : ENEMY_ACTIONS.minHoldSec) : 0;
  }

  private updateEnemies(dt: number): void {
    const kx = this.kx;
    const ky = this.ky;
    const t = this.elapsed;
    for (const e of this.active) {
      if (!e.active || e.kind === 'boss') continue;
      if (e.entering) {
        this.moveEntering(e, dt);
        continue;
      }
      if (this.updateShove(e, this.realDt, this.realDt * this.feel.slowFactor)) {
        // 被推着 / 愣着：不走，击退速度照常衰减
        e.kvx *= Math.exp(-dt * 8);
        e.kvy *= Math.exp(-dt * 8);
        e.x += e.kvx * dt;
        e.y += e.kvy * dt;
        continue;
      }
      const spec = e.spec!;
      const dx = kx - e.x;
      const dy = ky - e.y;
      const d = Math.hypot(dx, dy) || 1;
      // 锻造室：看不到骑士（隔着拐角）就先往拐角走（流场，src/rules/flowField.ts）；d 照旧是到骑士的直线距离
      const st = this.forge?.steer(e.x, e.y) ?? null;
      const toK = st && !st.direct ? Math.atan2(st.y - e.y, st.x - e.x) : Math.atan2(dy, dx);
      let vx = 0;
      let vy = 0;
      switch (spec.move) {
        case 'chase':
          vx = Math.cos(toK) * e.speed;
          vy = Math.sin(toK) * e.speed;
          break;
        case 'wobble': {
          const a = toK + Math.sin(t * 3 + e.phase) * 0.6;
          vx = Math.cos(a) * e.speed;
          vy = Math.sin(a) * e.speed;
          break;
        }
        case 'orbit': {
          // 锻造室绕路时（看不到骑士）不侧着绕圈，免得被侧偏推进墙里
          const off = st && !st.direct ? 0 : Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1);
          const a = toK + off;
          const s = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
          // 忽快忽慢：扇翅膀的快慢跟着飞行速度
          e.sprite.anims.timeScale = s / e.speed;
          vx = Math.cos(a) * s;
          vy = Math.sin(a) * s;
          break;
        }
        case 'charger':
          e.stateT -= dt;
          if (e.state === 'walk') {
            vx = Math.cos(toK) * e.speed;
            vy = Math.sin(toK) * e.speed;
            if (d < CHARGER.triggerRange && (!st || st.direct)) {
              e.state = 'aim';
              e.stateT = CHARGER.aimSec;
              e.dir = toK;
            }
          } else if (e.state === 'aim') {
            e.dir = toK; // 瞄准期间一直跟着转，冲锋那一刻锁定
            if (e.stateT <= 0) {
              e.state = 'charge';
              e.stateT = CHARGER.chargeSec;
              this.enemyAction(e, ENEMY_ACTIONS.charge, CHARGER.chargeSec);
              this.audio.sfx('sfx_boar_charge');
            }
          } else if (e.state === 'charge') {
            vx = Math.cos(e.dir) * CHARGER.chargeSpeed;
            vy = Math.sin(e.dir) * CHARGER.chargeSpeed;
            // 冲锋烟尘：从后脚往身后散
            e.dustT += FEEL.chargeDust.perSec * dt;
            const puffs = Math.floor(e.dustT);
            e.dustT -= puffs;
            if (puffs > 0) this.feel.chargeDust(e.x - Math.cos(e.dir) * e.r * 0.6, e.y + e.r * 0.3, e.dir, puffs);
            if (e.stateT <= 0) {
              e.state = 'recover';
              e.stateT = CHARGER.recoverSec;
            }
          } else if (e.stateT <= 0) {
            e.state = 'walk';
          }
          break;
        case 'roll': {
          // 锻造室滚轮仔：带惯性直冲（转得慢、冲过头要兜回来）
          const r = inertia(e.mvx ?? 0, e.mvy ?? 0, Math.cos(toK), Math.sin(toK), e.speed, FORGE.enemies.roller.accel, dt);
          e.mvx = r.vx;
          e.mvy = r.vy;
          vx = r.vx;
          vy = r.vy;
          break;
        }
        case 'welder': {
          // 锻造室焊工：晃着追；贴近先停下、焊枪变亮（洋红扇形预警），再往前喷一小股火
          const W = FORGE.enemies.welder;
          const prev = e.state;
          const ws = welderStep(e.state as WelderState, e.stateT, d, dt, W);
          e.state = ws.state;
          e.stateT = ws.t;
          if (ws.state === 'walk') {
            const a = toK + Math.sin(t * 3 + e.phase) * 0.5;
            vx = Math.cos(a) * e.speed;
            vy = Math.sin(a) * e.speed;
          } else if (ws.state === 'aim') {
            e.dir = toK;
            if (prev === 'walk') this.enemyAction(e, 'torch', W.aimSec + W.fireSec);
          }
          if (ws.flare) this.welderFlare(e);
          break;
        }
        case 'drone': {
          // 锻造室钩爪无人机：和钢翼蝙蝠一样绕圈接近、忽快忽慢；飞过地上的零件会抓走
          const off = st && !st.direct ? 0 : Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1);
          const a = toK + off;
          const sp = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
          vx = Math.cos(a) * sp;
          vy = Math.sin(a) * sp;
          this.droneGrab(e);
          break;
        }
        case 'bomber': {
          // 锻造室锅炉炸弹：晃着冲骑士，靠近开始升压（停下、洋红圈），fuseSec 后炸
          const B = FORGE.enemies.bomb;
          const prev = e.state;
          const bs = bombStep(e.state as BombState, e.stateT, d, dt, B);
          e.state = bs.state;
          e.stateT = bs.t;
          if (bs.state === 'walk') {
            const a = toK + Math.sin(t * 5 + e.phase) * 0.35;
            vx = Math.cos(a) * e.speed;
            vy = Math.sin(a) * e.speed;
          } else if (prev === 'walk') {
            this.enemyAction(e, 'fuse', B.fuseSec + 0.2);
            if (this.nearCamera(e.x, e.y)) this.sfxOr('sfx_forge_bomb_fuse', 'sfx_cooldown', { volume: 0.7 });
          }
          if (bs.boom) this.bombBlast(e);
          break;
        }
        case 'still':
          break;
        case 'ranged': {
          const want = d > RANGED.keepDistance + 40 ? 1 : d < RANGED.keepDistance - 40 ? -1 : 0;
          const side = toK + Math.PI / 2;
          vx = Math.cos(toK) * e.speed * want + Math.cos(side) * e.speed * 0.4;
          vy = Math.sin(toK) * e.speed * want + Math.sin(side) * e.speed * 0.4;
          e.fireT -= dt;
          // 开炮动画提前开始，炮弹在动画最亮的那一帧出膛
          if (e.fireT <= ENEMY_ACTIONS.fireLeadSec && e.fireT + dt > ENEMY_ACTIONS.fireLeadSec && d < 700) this.enemyAction(e, ENEMY_ACTIONS.fire);
          if (e.fireT <= 0 && d < 700) {
            e.fireT = RANGED.fireEverySec;
            this.hazards.push({ kind: 'shell', x: kx, y: ky, r: RANGED.blastRadius, t: RANGED.telegraphSec, life: RANGED.telegraphSec, damage: RANGED.blastDamage, molten: e.kind === 'slag_mortar' });
            this.audio.sfx('sfx_mortar_fire');
            if (e.actionT <= 0) this.enemyAction(e, ENEMY_ACTIONS.fire);
          }
          break;
        }
      }
      // 锻造室：站在传送带上的怪也被带着走（会飞的无人机不算）
      if (this.forge && spec.move !== 'drone') {
        const b = this.forge.belt(e.x, e.y);
        vx += b.vx;
        vy += b.vy;
      }
      // 击退衰减
      e.kvx *= Math.exp(-dt * 8);
      e.kvy *= Math.exp(-dt * 8);
      e.x += (vx + e.kvx) * dt;
      e.y += (vy + e.kvy) * dt;
    }

    // 推挤：同类之间不重叠（BOSS 不被推）
    for (const e of this.active) {
      if (!e.active || e.kind === 'boss') continue;
      this.grid.forEachNear(e.x, e.y, e.r * 2, (o) => {
        if (o === e || !o.active) return;
        const dx = e.x - o.x;
        const dy = e.y - o.y;
        const min = e.r + o.r;
        const d2 = dx * dx + dy * dy;
        if (d2 >= min * min || d2 === 0) return;
        const d = Math.sqrt(d2);
        const push = (min - d) * (o.kind === 'boss' ? 1 : 0.5);
        e.x += (dx / d) * push;
        e.y += (dy / d) * push;
      });
      const c = this.arena.clamp(e.x, e.y, e.r);
      e.x = c.x;
      e.y = c.y;
      // 锻造室冲车：冲锋撞到墙愣一下
      if (c.hit && e.kind === 'ram_cart' && e.state === 'charge') this.ramStun(e);
    }

    // 接触伤害 + 冲刺伤害 + 精灵同步
    for (const e of this.active) {
      if (!e.active) continue;
      const dx = e.x - this.kx;
      const dy = e.y - this.ky;
      const reach = e.r + PLAYER.radius;
      // 还在边缘显形的碰不到骑士（SPAWN.appear）
      if (!e.entering && dx * dx + dy * dy < reach * reach) {
        if (this.dashT > 0 && e.dashHit !== this.dashId) {
          e.dashHit = this.dashId;
          this.hitEnemy(e, SHIFT.dashDamage * this.stats.damageMul, this.heading, 260);
        } else {
          if (e.contact > 0) this.damageKnight(e.contact);
        }
      }
      if (!e.active) continue;
      // 卡帧期间受击方横向抖动（樱井：受击方抖得比攻击方多，逐渐衰减）
      let jx = 0;
      if (e.jitterT > 0) {
        e.jitterT -= this.realDt;
        const amp = FEEL.target.jitter * Math.max(0, e.jitterT / FEEL.hitstop.kill);
        jx = (Math.floor(this.elapsed * 1000 + e.jitterT * 1000) % 2 === 0 ? 1 : -1) * amp;
      }
      e.sprite.setPosition(snap(e.x + jx), snap(e.y - e.hop)).setDepth(ysort(e.y));
      // 木头人的图是「从左边挨打、往右歪」：骑士在右边就翻过来（翻转绕锚点，桩脚不动）
      e.sprite.setFlipX(e.kind === 'dummy' ? this.kx > e.x : this.kx < e.x);
      if (e.actionT > 0) {
        e.actionT -= dt;
        if (e.actionT <= 0) this.enemyAction(e, null);
      }
      // 闪白用世界时间：卡帧期间一直白着，恢复后再白 2 帧。被冲击波推着的按真实时间（不然整个卡帧期间白着滑出去）
      if (e.flashT > 0) {
        e.flashT -= e.shove && e.shove.wait <= 0 ? this.realDt : dt;
        if (e.flashT <= 0) e.sprite.clearTint();
      }
      // 受击挤压，弹回原样；没挨打时是走动弹跳（素材到位前的「动感」占位）。
      // 完美像素（2026-11-24）：FEEL.target.squash 关掉时一律不缩放
      let sx = 1;
      let sy = 1;
      if (!FEEL.target.squash) {
        // 不缩放
      } else if (e.squashT > 0) {
        e.squashT -= dt;
        const p = Math.max(0, e.squashT / FEEL.target.squashSec);
        sx = 1 + (FEEL.target.squashX - 1) * p;
        sy = 1 + (FEEL.target.squashY - 1) * p;
      } else if (e.kind !== 'boss' && !e.sprite.anims.isPlaying) {
        // 有走路动画的素材不再弹
        const bob = Math.abs(Math.sin(this.elapsed * 10 + e.phase)) * 0.08;
        sx = 1 + bob * 0.5;
        sy = 1 - bob * 0.3;
      }
      e.sprite.setScale(e.baseScale * sx, e.baseScale * sy);
      this.syncGlow(e);
    }
  }

  /** 发光件跟着本体：同一张图的同一帧、同位置、同缩放和翻转；闪白时先藏起来 */
  private syncGlow(e: Enemy): void {
    const s = e.sprite;
    const base = s.texture.key;
    let key = this.glowKeys.get(base);
    if (key === undefined) {
      key = this.textures.exists(base + ENEMY_GLOW.suffix) ? base + ENEMY_GLOW.suffix : null;
      this.glowKeys.set(base, key);
    }
    if (!key) {
      if (e.glow?.visible) e.glow.setVisible(false);
      return;
    }
    if (!e.glow) e.glow = this.add.image(0, 0, key).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
    const g = e.glow;
    if (g.texture.key !== key || g.frame.name !== s.frame.name) g.setTexture(key, s.frame.name);
    g.setPosition(s.x, s.y).setOrigin(s.originX, s.originY).setScale(s.scaleX, s.scaleY).setFlipX(s.flipX).setAlpha(s.alpha).setVisible(s.visible && e.flashT <= 0);
  }

  private bloodColor(e: Enemy): number {
    return FEEL.blood.colors[e.kind] ?? FEEL.blood.defaultColor;
  }

  /** 命中一个敌人。返回是否打死。 */
  /** bright：这只闪纯白剪影（每刀离骑士最近的几只）；否则闪半亮的剪影。设置里关掉闪烁时一律半亮 */
  private hitEnemy(e: Enemy, dmg: number, dir: number, knock: number = FEEL.target.knockback, bright = true): boolean {
    if (!e.active) return false;
    if (e.invuln) {
      // 巨蛇的头（身体还没打完）：打不动，冒火星、当一声
      this.feel.hitSparks(e.x - Math.cos(dir) * e.r * 0.6, e.y - e.r * 0.4 - Math.sin(dir) * e.r * 0.6, dir + Math.PI, false);
      const now = this.time.now / 1000;
      if (now - this.clangAt > 0.15) {
        this.clangAt = now;
        this.sfxOr('sfx_serpent_clang', 'sfx_prop_hit', { volume: 0.6 });
      }
      return false;
    }
    e.hp -= dmg;
    e.flashT = FEEL.target.flash;
    e.squashT = FEEL.target.squashSec;
    e.jitterT = FEEL.hitstop.kill;
    e.sprite.setTintFill(bright && settings().flashes ? 0xffffff : FEEL.target.dimFill);
    const B = FEEL.blood;
    this.feel.bleed(e.x, e.y - e.r * 0.5, dir, Phaser.Math.Between(...B.hit), this.bloodColor(e));
    if (e.kind === 'dummy') {
      // 木头人：每下崩几根草和木屑，铁桶头「当」一声
      this.feel.burst(e.x, e.y - e.r, 5, [0xd8b45a, 0xe8c870, 0x8a5a30]);
      this.sfxOr('sfx_dummy_hit', 'sfx_prop_hit', { volume: 0.7 });
      // 美术的挨打 5 帧：一震歪过去、弹回来过头、回正，再接回站着晃的循环（每挨一下从头播）
      if (e.hp > 0) this.enemyAction(e, 'hit');
    }
    if (e.kind !== 'boss' && e.kind !== 'dummy') {
      const k = e.elite ? knock * 0.3 : knock;
      e.kvx += Math.cos(dir) * k;
      e.kvy += Math.sin(dir) * k;
    }
    if (e.hp <= 0) {
      this.killEnemy(e, dir);
      return true;
    }
    return false;
  }

  /** 没炸死的被这次爆炸（deathWave）的冲击波推开：等冲击波推到才动（和倒下的同一个节奏），BOSS 不推 */
  private shoveEnemy(e: Enemy): void {
    const W = this.deathWave;
    if (!W || !e.active || e.kind === 'boss' || e.entering) return;
    const near = Math.hypot(e.x - W.x, e.y - W.y) / Math.max(1, W.r);
    const s = shoveFor(near, W.power, e.elite, SHOVE);
    const wait = ringArrival(near, FEEL.overheatFx.ring.look.frames, W.ringDelay);
    // 已经在被推的（连着两次爆炸）：重新算，从现在的位置推
    e.shove = { ...s, dir: Math.atan2(e.y - W.y, e.x - W.x), wait, t: 0 };
  }

  /**
   * 正在被冲击波推的这一帧：滑一段、跳一下、停住后愣着。返回 true = 这一帧不走不打。
   * realDt：等冲击环用（和环同步）；blastDt = 真实时间 × 慢动作倍数：被推的那一段用（不被卡帧拖住，跟着慢镜头慢）
   */
  private updateShove(e: Enemy, realDt: number, blastDt: number): boolean {
    const S = e.shove;
    if (!S) return false;
    let step = blastDt;
    if (S.wait > 0) {
      S.wait -= realDt;
      if (S.wait > 0) return false; // 冲击波还没到，照常走
      step *= realDt > 0 ? -S.wait / realDt : 0;
      S.wait = 0;
      // 冲击波到了：停下手上的动作，定在当前这一帧
      if (e.actionT > 0) {
        e.actionT = 0;
        this.enemyAction(e, null);
      }
      if (e.state === 'charge' || e.state === 'aim') e.state = 'walk';
      e.sprite.anims.pause();
    }
    const before = shoveAt(S.t, S).d;
    S.t += step;
    const p = shoveAt(S.t, S);
    e.x += Math.cos(S.dir) * (p.d - before);
    e.y += Math.sin(S.dir) * (p.d - before);
    e.hop = p.h;
    if (p.done) {
      e.shove = null;
      e.hop = 0;
      e.sprite.anims.resume();
      return false;
    }
    return true;
  }

  private killEnemy(e: Enemy, dir = Math.atan2(e.y - this.ky, e.x - this.kx)): void {
    e.active = false;
    e.sprite.setVisible(false).setActive(false).stop();
    e.glow?.setVisible(false);
    this.kills++;
    const sk = e.scoreKind ?? e.kind;
    this.killKinds[sk] = (this.killKinds[sk] ?? 0) + 1;
    const milestone = this.combo.kill();
    this.score.kill(sk, e.elite, this.combo.count);
    if (milestone) {
      this.announce(`${milestone} COMBO!`, COLORS.comicYellow, 44);
      this.audio.voice(VO.combo(milestone), VO_PRIORITY.mid);
    }
    // 击杀声不在这里放：这一帧死的攒起来，帧末按只数放一声（flushKillSfx）
    this.frameKills.n++;
    if (e.r > 28) this.frameKills.big = true;
    // 巨蛇的一节身体：断开、补位、掉零件（蛇头死了照下面 BOSS 的死法走）
    if (this.serpent && this.serpentPartKilled(e, dir)) return;
    if (e.kind === 'boss') {
      this.feel.burst(e.x, e.y, 120, [0xffffff, COLORS.heat0, COLORS.toxic]);
      this.feel.death(e.x, e.y, e.r, dir, true);
      this.feel.bigTrauma(FEEL.trauma.bossDeath);
      this.feel.hitstop('bossDeath');
      this.feel.slowmo('bossDeath');
      this.flash(160, 255, 255, 255);
      this.audio.sfx('sfx_boss_down');
      if (this.stage && !this.stage.last) {
        // 这一层打赢了：清场、直接进下一层（2026-11-27 取消了世界地图）
        this.time.delayedCall(900, () => this.stageClear());
        return;
      }
      this.winning = true;
      this.time.delayedCall(900, () => this.endRun(true));
      return;
    }
    // 倒下的动画（有死亡图的怪才有）：爆炸炸死的按离爆心远近依次被掀飞出去，砍死的原地倒、随机晚一两帧
    const W = this.deathWave;
    let launch = null;
    let fly = dir;
    if (W) {
      fly = Math.atan2(e.y - W.y, e.x - W.x);
      launch = launchFor(Math.hypot(e.x - W.x, e.y - W.y) / Math.max(1, W.r), W.power, e.elite, ENEMY_DEATH.launch);
      // 不飞出场地：落点夹回场地圆里，距离跟着缩
      const tx = e.x + Math.cos(fly) * launch.dist;
      const ty = e.y + Math.sin(fly) * launch.dist;
      const c = this.arena.clamp(tx, ty, e.r);
      if (c.hit) launch.dist = Math.max(0, Math.hypot(c.x - e.x, c.y - e.y));
    }
    this.deaths.spawn({
      base: e.baseTex, x: e.x, y: e.y, flipX: e.sprite.flipX, scale: e.baseScale, dir: fly,
      slide: ENEMY_DEATH.slidePx * (e.elite ? ENEMY_DEATH.slideEliteMul : 1),
      delay: W ? ringArrival(Math.hypot(e.x - W.x, e.y - W.y) / Math.max(1, W.r), FEEL.overheatFx.ring.look.frames, W.ringDelay) : staggerDelay(Math.random(), ENEMY_DEATH.staggerFrames),
      big: e.elite || e.r > 28, flash: settings().flashes, launch, r: e.r,
      // 木头人：原地碎掉（桩脚插在地上不动），残骸不变灰
      ...(e.kind === 'dummy' ? { slide: 0, launch: null, keepColor: true } : {}),
    });
    this.feel.death(e.x, e.y, e.r, dir, e.elite);
    this.feel.bleed(e.x, e.y - e.r * 0.5, dir, e.elite ? FEEL.blood.eliteKill : Phaser.Math.Between(...FEEL.blood.kill), this.bloodColor(e), 80);
    if (e.elite) {
      this.feel.bigTrauma(FEEL.trauma.eliteKill);
      this.feel.hitstop('eliteKill', true);
      this.feel.slowmo('eliteKill');
    }
    if (this.feel.noteKill()) this.announce('MULTI KILL!', COLORS.comicYellow, 38);
    if (e.kind === 'dummy') {
      this.tutorialDummyDown(e);
      // 打碎：草和木屑崩一大把，铁桶滚出去
      this.feel.burst(e.x, e.y - e.r, 22, [0xd8b45a, 0xe8c870, 0x8a5a30, 0x5a3418, 0x8a909a]);
      this.sfxOr('sfx_dummy_break', 'sfx_prop_break', { volume: 0.9 });
    }
    // 锻造室：无人机掉回抓走的零件、锅炉被打死原地泄压
    if (this.forge) this.forgeEnemyDown(e);
    // 关卡结束清场杀的不掉零件（2026-11-25 Jacky：清场「所有的这个钱都吸到我身上……就会疯狂的升级」）
    if (this.clearing) return;
    // 掉能量：小于 5 拆成多颗小球，大于等于 5 掉一颗大球
    const big = e.energy >= 5;
    const count = big ? 1 : e.energy;
    for (let i = 0; i < count; i++) {
      this.dropOrb(e.x + this.rng.range(-10, 10), e.y + this.rng.range(-10, 10), big ? e.energy : 1);
    }
  }

  /**
   * 这一帧死的怪只放一声击杀声，按只数分三档（2026-11-24「打击感」：实测同一帧最多 25–31 次击杀声请求，
   * 出口满了就丢新的，听起来是「先炸一团，然后半秒没声」）。1 只：按体型小 / 大；2–4 只：大；5 只以上：大 + 压低八度的小，更厚。
   */
  private flushKillSfx(): void {
    const k = this.frameKills;
    if (k.n <= 0) return;
    if (k.n === 1) this.audio.sfx(k.big ? 'sfx_kill_big' : 'sfx_kill_small', { volume: 0.9 });
    else if (k.n < 5) this.audio.sfx('sfx_kill_big', { volume: 1 });
    else {
      this.audio.sfx('sfx_kill_big', { volume: 1.15 });
      this.audio.sfx('sfx_kill_small', { volume: 0.8, detune: -1200 });
    }
    k.n = 0;
    k.big = false;
  }

  /** 这一帧砸到地上的怪攒成一声倒地声：有大怪就放大的，倒得越多越响 */
  private playFallSfx(n: { small: number; big: number }): void {
    // 攒着：音效出口对同一个声音有 SFX_LIMIT.retriggerMs 的重复保护，按帧放的话后一帧会被丢掉，
    // 「倒得越多越响」就体现不出来（音频会话 2026-11-25 指出）。所以攒够这段时间再放一声，只数是这段时间里倒下的总数
    this.fallAcc.small += n.small;
    this.fallAcc.big += n.big;
    const now = this.time.now;
    if (this.fallAcc.small + this.fallAcc.big === 0 || now - this.fallAt < SFX_LIMIT.retriggerMs) return;
    const F = ENEMY_DEATH.sfx;
    const { small, big } = this.fallAcc;
    if (big > 0 && this.audio.has(F.big)) this.audio.sfx(F.big, { volume: Math.min(1.2, 0.7 + 0.1 * big + 0.03 * small) });
    else if (small > 0 && this.audio.has(F.small)) this.audio.sfx(F.small, { volume: Math.min(1.2, 0.55 + 0.07 * small) });
    this.fallAcc = { small: 0, big: 0 };
    this.fallAt = now;
  }

  // ———————————————————————————— 攻击 ————————————————————————————

  private updateAttack(dt: number): void {
    // 导弹冲刺中不出刀（冲完就炸）
    if (this.missileT > 0) return;
    // 连斩的第二下
    for (let i = this.pendingHits.length - 1; i >= 0; i--) {
      const h = this.pendingHits[i];
      h.t -= dt;
      if (h.t <= 0) {
        this.pendingHits.splice(i, 1);
        this.strike(h.dir, h.atk, h.reach);
      }
    }
    this.attackT -= dt;
    if (this.attackT > 0 || this.drive.gear === 0 || this.chain) return;
    const atk = gearSpec(this.drive.gear).attack;
    const reach = atk.radius * this.stats.rangeMul;
    const target = this.grid.nearest(this.kx, this.ky, reach, (e) => e.active);
    // 身边没有怪时，顺手砍够得着的箱子、油桶（有怪先打怪，物件只会被这一刀顺带扫到）
    const prop = target ? null : this.breakProps.nearest(this.kx, this.ky, reach);
    if (!target && !prop) return;
    const dir = target ? Math.atan2(target.y - this.ky, target.x - this.kx) : Math.atan2(this.breakProps.midY(prop!) - this.ky, prop!.x - this.kx);
    this.strike(dir, atk, reach);
    for (let h = 1; h < atk.hits; h++) this.pendingHits.push({ t: 0.12 * h, dir, atk, reach });
    this.attackT = atk.interval * attackIntervalMul(this.stats.slashLv, this.drive.heatFrac, this.drive.locked, MODS.slash.hotMul, MODS.slash.lockedMul);
  }

  private strike(dir: number, atk: AttackSpec, reach: number): void {
    const half = (atk.arcDeg / 2) * DEG;
    const dmg = atk.damage * this.stats.damageMul;
    let hits = 0;
    const victims: Enemy[] = [];
    const waveReach = reach * 1.6;
    this.grid.forEachNear(this.kx, this.ky, (atk.wave ? waveReach : reach) + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      if (inSector(e.x, e.y, e.r, this.kx, this.ky, dir, reach, half)) victims.push(e);
      else if (atk.wave && inSector(e.x, e.y, e.r, this.kx, this.ky, dir, waveReach, 12 * DEG)) victims.push(e);
    });
    // 先打近的：命中星和火花有上限，留给离骑士最近的几只
    victims.sort((a, b) => (a.x - this.kx) ** 2 + (a.y - this.ky) ** 2 - ((b.x - this.kx) ** 2 + (b.y - this.ky) ** 2));
    let killed = 0;
    let bossHit = false;
    for (const e of victims) {
      const hx = e.x - Math.cos(dir) * e.r * 0.5;
      const hy = e.y - Math.sin(dir) * e.r * 0.5;
      if (hits < FEEL.hitmark.maxPerStrike) this.feel.hitmark(hx, hy, e.kind === 'boss' ? 34 : 18);
      this.feel.hitSparks(hx, hy, dir, hits === 0);
      if (e.kind === 'boss') bossHit = true;
      if (this.hitEnemy(e, dmg, dir, FEEL.target.knockback, hits < FEEL.target.whiteCount)) killed++;
      hits++;
    }
    // 这一刀扫到的箱子、油桶
    const propsHit = this.breakProps.inSector(this.kx, this.ky, dir, reach, half);
    for (const p of propsHit) this.hitProp(p, dir);
    if (hits === 0 && propsHit.length > 0) this.feel.punch(dir, FEEL.punch.hit);
    if (hits > 0) {
      if (bossHit) this.feel.trauma(FEEL.trauma.bossHit);
      // 推镜：沿刀的方向推，按这一刀杀了几只分档（封顶 3 格），打中 20 只和打中 1 只都只推一次
      const P = FEEL.punch;
      this.feel.punch(dir, killed >= 5 ? P.kill5 : killed >= 2 ? P.kill2 : killed === 1 ? P.kill1 : P.hit);
      this.feel.hitstop(killed > 0 ? 'kill' : bossHit ? 'bossHit' : 'hit');
      // 这一刀杀得多就慢一下（FEEL.slowmo.massKill）
      this.feel.massKill('slash', killed);
    }
    // 刀光：按像素算的月牙 / 矛头（规则在 rules/slashRaster.ts），左右交替挥，颜色按档位变热。不画判定范围
    const SL = FEEL.slash;
    const tone = Math.max(0, this.drive.gear - 1);
    const thrust = atk.kind === 'thrust';
    // 多留半帧：减到 0 的那一帧不画，不多留的话最后一帧画不出来
    const life = (slashTotalFrames(SL.look) + 0.5) / 60;
    this.slashSide = -this.slashSide;
    this.addFx({
      kind: 'smear', x: this.kx, y: this.ky - SL.liftPx, dir, r: thrust ? reach : reach * SL.radiusMul, half: Math.min(half, 80 * DEG),
      life, color: 0xffffff, len: thrust ? 1 : 0, side: this.slashSide, tone,
      width: thrust ? SL.thrustWidth[Math.min(1, Math.max(0, tone - 3))] : reach * SL.radiusMul * SL.widthMul, seed: ++this.slashSeed,
    });
    if (atk.wave) this.addFx({ kind: 'smear', x: this.kx, y: this.ky - SL.liftPx, dir, r: waveReach, half: 0, life, color: 0xffffff, len: 1, side: 1, tone: -1, width: SL.waveWidth, seed: ++this.slashSeed });
    this.audio.sfx(SLASH_SFX[atk.kind]);
    // 左下角的档位表跟着出刀：剑身亮一下 / 枪口冒火
    this.events.emit('strike', atk.kind);
    // 骑士挥刀（上一刀、换挡过渡没播完就不打断）；playSlash 关着时骑士只播移动动画
    if (KNIGHT_DIRS.poses.playSlash && !this.knightClip && this.turn.kind === 'none') this.playKnightClip(KNIGHT_DIRS.poses.slash);
    // 刀风把刀光那一块的雾吹开
    const FS = ATMOSPHERE.fog.slash;
    this.atmosphere.blow(this.kx + Math.cos(dir) * reach * 0.6, this.ky + Math.sin(dir) * reach * 0.6, reach * FS.radiusMul, FS.strength, FS.life);
    // 一次挥刀不管打中几只，只播一声命中，打中越多越响
    if (hits > 0) this.audio.sfx('sfx_hit', { volume: Math.min(1.4, 0.8 + hits * 0.05) });
  }

  // ———————————————————————————— 地面危险 ————————————————————————————

  /** 新声音还没做出来时退回旧的 */
  private sfxOr(id: string, fallback: string, opts: { detune?: number; volume?: number } = {}): void {
    this.audio.sfx(this.audio.has(id) ? id : fallback, opts);
  }

  // ———————————————————————————— 能打碎的物件 ————————————————————————————

  /** 砍到一件物件：没碎闪白，碎了掉零件；油桶、铁罐会炸 */
  private hitProp(p: Prop, dir: number): void {
    const my = this.breakProps.midY(p);
    const res = this.breakProps.hit(p, this.elapsed);
    if (res === 'ignored') return;
    const hx = p.x - Math.cos(dir) * 8;
    const hy = my - Math.sin(dir) * 8;
    this.feel.hitmark(hx, hy, 18);
    this.feel.hitSparks(hx, hy, dir, true);
    if (res === 'dented') {
      this.sfxOr('sfx_prop_hit', 'sfx_hit', { volume: 0.7 });
      return;
    }
    const spec = p.state!.spec;
    // 还没有碎裂动画的图时，用击杀的碎屑顶一下
    if (!this.breakProps.hasBreakArt(p)) this.feel.death(p.x, my, spec.radius, dir, false);
    const loot = p.state!.loot(() => this.rng.next());
    for (let i = 0; i < loot.small + loot.big; i++) {
      const a = this.rng.range(0, TAU);
      const d = this.rng.range(6, BREAK.scatterPx);
      this.dropOrb(p.x + Math.cos(a) * d, p.y - 6 + Math.sin(a) * d * 0.6, i < loot.big ? ORB_SPRITE.bigValue : 1);
    }
    if (spec.explodes) this.explodeProp(p.x, my, p);
    else this.sfxOr(p.id === 'prop_px_gearbox' ? 'sfx_gearbox_break' : 'sfx_crate_break', 'sfx_kill_big', { volume: 0.8 });
  }

  /** 油桶、铁罐爆炸：炸怪、烧一小片地、把旁边的物件也炸一下。不伤骑士 */
  private explodeProp(x: number, y: number, source: Prop): void {
    const E = BREAK.explosion;
    const dmg = E.damage * this.stats.damageMul;
    this.deathWave = { x, y, r: E.radius, power: ENEMY_DEATH.barrelPower, ringDelay: E.ringDelay };
    let kills = 0;
    this.grid.forEachNear(x, y, E.radius + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      if (Math.hypot(e.x - x, e.y - y) > E.radius + e.r) return;
      if (this.hitEnemy(e, dmg, Math.atan2(e.y - y, e.x - x), 0)) kills++;
      else this.shoveEnemy(e);
    });
    this.deathWave = null;
    this.feel.massKill('blast', kills);
    if (E.burnSec > 0) this.addBurn(x, y, E.radius * E.burnRadiusFrac, E.burnSec, E.burnDps);
    // 画面：有爆炸图就播图（画在光照图上面，自己发光），没有就用冲击环顶着
    const tex = 'vfx_px_explosion';
    if (this.textures.exists(tex)) {
      const boom = this.add.sprite(snap(x), snap(y), tex).setOrigin(...originOf(tex)).setScale(displayScale(this, tex)).setDepth(LIGHTING.depth + 1.2);
      boom.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => boom.destroy());
      if (this.anims.exists(`${tex}:loop`)) boom.play(`${tex}:loop`);
      else this.time.delayedCall(300, () => boom.destroy());
    } else {
      this.addFx({ kind: 'disc', x, y, r: E.radius * 0.6, life: 0.2, color: COLORS.heat2 });
      this.addFx({ kind: 'ring', x, y, r: E.radius * 0.7, life: 0.3, color: COLORS.heat0 });
    }
    // 冲击环：和过热爆炸同一种按像素算的环，扩到爆炸半径
    const ringSeed = ++this.fxSeed;
    const RL = FEEL.overheatFx.ring;
    this.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: E.ringDelay, realtime: true, build: (f) => ringRuns({ r: E.radius / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    this.feel.burst(x, y, FEEL.particles.propBlastSparks, [0xffffff, COLORS.heat0, COLORS.heat1]);
    this.feel.punch(Math.atan2(y - this.ky, x - this.kx), FEEL.punch.kill2);
    this.blastLights.push({ x, y, t: E.lightSec });
    const FO = ATMOSPHERE.fog.overheat;
    this.atmosphere.blow(x, y, E.radius * FO.radiusMul, FO.strength, FO.life);
    this.sfxOr('sfx_barrel_explode', 'sfx_mortar_land', { volume: 0.9 });
    // 连锁：范围里别的物件隔一小会儿也挨一下（油桶接着炸，木箱被炸碎）
    for (const q of this.breakProps.inCircle(x, y, E.radius)) {
      if (q === source) continue;
      this.time.delayedCall(E.chainDelaySec * 1000, () => {
        if (!this.ended) this.hitProp(q, Math.atan2(q.y - y, q.x - x));
      });
    }
  }

  private updateHazards(dt: number): void {
    for (let i = this.hazards.length - 1; i >= 0; i--) {
      const h = this.hazards[i];
      h.t -= dt;
      if (h.kind === 'shell' && h.t <= 0) {
        if (Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius) this.damageKnight(h.damage);
        this.addFx({ kind: 'ring', x: h.x, y: h.y, r: h.r, life: 0.25, color: COLORS.danger });
        this.audio.sfx('sfx_mortar_land');
        // 锻造室炉渣炮：落地留一小摊烧 puddleSec 秒的铁水
        if (h.molten) {
          const SL = FORGE.enemies.slag;
          this.hazards.push({ kind: 'puddle', molten: true, x: h.x, y: h.y, r: SL.puddleR, t: SL.puddleSec, life: SL.puddleSec, damage: SL.puddleDps, tick: 0 });
          this.feel.burst(h.x, h.y, 10, [0xffe0a0, 0xffb060, 0x8a3a10]);
        }
      } else if (h.kind === 'spit' && h.t <= 0) {
        // 巨蛇的酸团落地：炸开，留一滩酸
        const P = SERPENT.spit;
        if (Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius) this.damageKnight(h.damage);
        this.addFx({ kind: 'ring', x: h.x, y: h.y, r: h.r, life: 0.25, color: COLORS.toxic });
        this.feel.burst(h.x, h.y, 10, [COLORS.toxic, 0x3a8a1a, 0xc8ff9a]);
        this.sfxOr('sfx_serpent_splat', 'sfx_mortar_land', { volume: 0.8 });
        this.hazards.push({ kind: 'puddle', x: h.x, y: h.y, r: P.puddleR, t: P.puddleSec, life: P.puddleSec, damage: P.puddleDps, tick: 0 });
      } else if (h.kind === 'puddle') {
        // 酸滩：站在里面每 0.5 秒掉一次血（damage 是每秒）
        h.tick = (h.tick ?? 0) - dt;
        if (h.tick <= 0 && Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius * 0.4) {
          h.tick = 0.5;
          this.damageKnight(h.damage * 0.5);
        }
      } else if (h.kind === 'burn') {
        this.grid.forEachNear(h.x, h.y, h.r + MAX_ENEMY_R, (e) => {
          if (e.active && Math.hypot(e.x - h.x, e.y - h.y) < h.r + e.r) {
            e.hp -= h.damage * this.stats.damageMul * dt;
            if (e.hp <= 0) this.killEnemy(e);
          }
        });
      }
      if (h.t <= 0) this.hazards.splice(i, 1);
    }
  }

  // ———————————————————————————— 腐蚀液 ————————————————————————————

  /**
   * 液体：有美术的整张毒液图就用它（显示、判定、倒影、波纹都按它的不透明度），没有才退回代码烤的椭圆；
   * 有积水图就读成遮罩（不显示，积水已经画在地面里），给倒影和趟水用。
   */
  private setupLiquids(): void {
    const s = PIXEL.scale;
    this.acidMask = null;
    this.waterMask = null;
    if (this.textures.exists(LIQUID.acidId)) {
      const img = this.add.image(WORLD.cx, WORLD.cy, LIQUID.acidId).setOrigin(0.5).setScale(s).setDepth(ACID_LOOK.depth);
      this.acidMask = this.buildMask(LIQUID.acidId);
      this.liquidLayers.push(img);
    } else {
      this.drawAcid();
    }
    if (this.textures.exists(LIQUID.waterId)) {
      const img = this.add.image(WORLD.cx, WORLD.cy, LIQUID.waterId).setOrigin(0.5).setScale(s).setVisible(false);
      this.waterMask = this.buildMask(LIQUID.waterId);
      this.liquidLayers.push(img);
    }
  }

  /** 读一张和地面对齐的整张图的不透明度（读一次缓存起来，重开一局不用再读） */
  private buildMask(key: string): AlphaMask {
    const s = PIXEL.scale;
    const src = this.textures.get(key).getSourceImage() as HTMLImageElement;
    const w = src.width;
    const h = src.height;
    let data = MASK_CACHE.get(key);
    if (!data) {
      const c = document.createElement('canvas');
      c.width = w;
      c.height = h;
      const ctx = c.getContext('2d', { willReadFrequently: true })!;
      ctx.drawImage(src, 0, 0);
      const px = ctx.getImageData(0, 0, w, h).data;
      data = new Uint8Array(w * h);
      for (let i = 0; i < w * h; i++) data[i] = px[i * 4 + 3];
      MASK_CACHE.set(key, data);
    }
    return { w, h, data, x0: WORLD.cx - (w * s) / 2, y0: WORLD.cy - (h * s) / 2, scale: s };
  }

  /** 这一点在毒液里吗（inset：擦边不算） */
  private inAcidAt(x: number, y: number, inset: number): boolean {
    if (this.acidMask) return maskInset(this.acidMask, x, y, inset);
    return acidAt(this.acid, x, y, inset) !== null;
  }

  /** 这摊毒液第 y 行横跨哪几段（按图算的用图，椭圆的用椭圆） */
  private liquidSpans(p: AcidPool, y: number): [number, number][] {
    if (this.acidMask) return maskSpans(this.acidMask, y, p.x - p.reach, p.x + p.reach);
    return acidSpans(p, y);
  }

  /** 腐蚀液：一摊摊椭圆叠起来，画一次烤成像素贴图（美术会话出了地牢版的图再换） */
  private drawAcid(): void {
    if (this.acid.length === 0) return;
    const L = ACID_LOOK;
    const g = this.add.graphics();
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (const p of this.acid) {
      x0 = Math.min(x0, p.x - p.reach - L.rimWidth);
      y0 = Math.min(y0, p.y - p.reach - L.rimWidth);
      x1 = Math.max(x1, p.x + p.reach + L.rimWidth);
      y1 = Math.max(y1, p.y + p.reach + L.rimWidth);
      g.fillStyle(L.rimColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y + L.rimWidth * 0.3, (b.rx + L.rimWidth) * 2, (b.ry + L.rimWidth * ACID.squash) * 2);
      g.fillStyle(L.bodyColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y, b.rx * 2, b.ry * 2);
      g.fillStyle(L.coreColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y, b.rx * 2 * L.coreScale, b.ry * 2 * L.coreScale);
      const m = p.blobs[0];
      g.fillStyle(L.glintColor);
      g.fillEllipse(m.x - m.rx * 0.35, m.y - m.ry * 0.35, m.rx * 0.3, m.ry * 0.16);
    }
    this.liquidLayers.push(bakePixel(this, g, x0, y0, x1 - x0, y1 - y0, L.depth));
  }

  /** 骑士站在腐蚀液里持续掉血（不吃无敌时间，也不给无敌时间）；怪不受影响。顺带冒泡 */
  private updateAcid(dt: number): void {
    const L = ACID_LOOK;
    const inside = !this.winning && !this.acidOff && this.inAcidAt(this.kx, this.ky, ACID.edgeInset);
    const r = this.corrosion.update(dt, inside);
    if (r.entered) {
      this.feel.fizz(this.kx, this.ky, L.splash, 30);
      this.feel.bleed(this.kx, this.ky - 4, -Math.PI / 2, L.wade.enterSplash, COLORS.toxic, 75);
      this.ripples.push({ x: this.kx, y: this.ky, t: 0, color: ACID_LOOK.glintColor });
      this.feel.punch(this.heading, FEEL.punch.acidEnter);
      this.audio.sfx('sfx_player_hurt', { volume: 0.5 });
    }
    this.audio.setLoop('sfx_acid_sizzle', inside);
    if (inside) {
      this.fizzT += dt * L.fizzPerSec;
      const n = Math.floor(this.fizzT);
      this.fizzT -= n;
      if (n > 0) this.feel.fizz(this.kx, this.ky, n);
      // 趟水：脚下一圈圈波纹，溅起水花（往上、落回去）
      this.wadeT -= dt;
      if (this.wadeT <= 0) {
        this.wadeT = L.wade.everySec;
        this.ripples.push({ x: this.kx, y: this.ky, t: 0, color: ACID_LOOK.glintColor });
        this.feel.bleed(this.kx, this.ky - 4, -Math.PI / 2 - Math.cos(this.heading) * 0.4, L.wade.splash, COLORS.toxic, 60);
      }
      this.knight.setTint(Math.floor(this.elapsed * L.tintHz * 2) % 2 === 0 ? L.tint : 0xffffff);
      if (!DEBUG.god && !this.dying) {
        // 只掉血，不断连击（2026-11-27 Jacky：「地上的毒液不应该会让玩家的连杀中断……只是玩家在被怪物的攻击直接打中的时候才会去中断」；
        // 断连击只在 damageKnight 里：怪贴身、迫击炮弹、BOSS 喷射）
        this.hp -= r.damage;
        if (this.hp <= 0) this.die();
      }
    } else if (r.damage === 0 && this.knight.isTinted) {
      this.knight.clearTint();
    }

    // 趟积水：不伤人，脚下荡波纹、溅几滴水
    if (!inside && this.waterMask && maskAt(this.waterMask, this.kx, this.ky)) {
      this.wadeT -= dt;
      if (this.wadeT <= 0) {
        this.wadeT = L.wade.everySec;
        this.ripples.push({ x: this.kx, y: this.ky, t: 0, color: LIQUID.waterRipple });
        this.feel.bleed(this.kx, this.ky - 4, -Math.PI / 2 - Math.cos(this.heading) * 0.4, LIQUID.waterSplashN, LIQUID.waterSplash, 60);
      }
    }

    // 冒泡：只给镜头附近的几摊
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    for (let i = 0; i < this.acid.length; i++) {
      const p = this.acid[i];
      if ((p.x - this.kx) ** 2 + (p.y - this.ky) ** 2 > near2) continue;
      this.bubbleT[i] -= dt;
      if (this.bubbleT[i] > 0) continue;
      this.bubbleT[i] = Phaser.Math.FloatBetween(...L.bubbleEverySec);
      // 在液面里随便挑一点（按图算的毒液只占椭圆的一部分，试几次）
      for (let k = 0; k < 6; k++) {
        const b = p.blobs[Math.floor(Math.random() * p.blobs.length)];
        const a = Math.random() * TAU;
        const d = Math.sqrt(Math.random()) * 0.7;
        const x = b.x + Math.cos(a) * b.rx * d;
        const y = b.y + Math.sin(a) * b.ry * d;
        if (this.acidMask && !maskAt(this.acidMask, x, y)) continue;
        this.bubbles.push({ x, y, r: Phaser.Math.FloatBetween(...L.bubbleRadius), t: 0 });
        break;
      }
    }
    for (let i = this.bubbles.length - 1; i >= 0; i--) {
      this.bubbles[i].t += dt;
      if (this.bubbles[i].t >= L.bubbleLife) this.bubbles.splice(i, 1);
    }
    for (let i = this.ripples.length - 1; i >= 0; i--) {
      this.ripples[i].t += dt;
      if (this.ripples[i].t >= L.wade.life) this.ripples.splice(i, 1);
    }
  }

  /**
   * 液面效果（画在地面图层，在液体之上、站着的东西之下）：趟水的波纹、骑士的光在液面上的倒影、慢慢游走的反光。
   * 都裁在液面里（acidSpans），按行画，落在美术像素格上。
   */
  private drawAcidSurface(g: Phaser.GameObjects.Graphics): void {
    if (this.acidOff) return;
    const L = ACID_LOOK;
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    // 一条横线裁在液面里画
    const hline = (p: AcidPool, x0: number, x1: number, y: number, h: number) => {
      for (const [a, b] of this.liquidSpans(p, y)) {
        const l = Math.max(a, x0);
        const r = Math.min(b, x1);
        if (r - l >= 2) g.fillRect(snap(l), snap(y), snap(r - l), h);
      }
    };
    for (const p of this.acid) {
      if ((p.x - this.kx) ** 2 + (p.y - this.ky) ** 2 > near2) continue;
      // 慢慢游走的反光短线
      const S = L.shimmer;
      for (let i = 0; i < S.count; i++) {
        const k = i * 1.73 + p.x * 0.001;
        const x = p.x + p.reach * 0.6 * Math.sin(this.elapsed * 0.23 + k * 2.1);
        const y = p.y + p.reach * ACID.squash * 0.5 * Math.cos(this.elapsed * 0.17 + k * 1.3);
        const w = 10 + 14 * (0.5 + 0.5 * Math.sin(this.elapsed * 1.3 + k * 3));
        g.fillStyle(L.glintColor, S.alpha * (0.4 + 0.6 * (0.5 + 0.5 * Math.sin(this.elapsed * 2.2 + k))));
        hline(p, x - w / 2, x + w / 2, y, 2);
      }
      // 骑士的光的倒影：从脚下往下一道竖光带，越远越窄越淡，一行行轻轻晃
      const R = L.reflect;
      if (R.enabled && Math.abs(this.kx - p.x) < p.reach + R.near && this.ky < p.y + p.reach && this.ky + R.length > p.y - p.reach) {
        for (let d = 0; d < R.length; d += R.rowStep) {
          const y = this.ky + 6 + d;
          const f = 1 - d / R.length;
          const w = R.width * (0.5 + 0.5 * f) + R.wobble * Math.sin(this.elapsed * 9 + d * 0.31);
          const cx = this.kx + R.wobble * 0.6 * Math.sin(this.elapsed * 5 + d * 0.17);
          g.fillStyle(LIGHTING.knight.color, R.alpha * f * f);
          hline(p, cx - w, cx + w, y, 2);
        }
      }
    }
    // 趟水的波纹：一圈椭圆慢慢胀大变淡
    for (const rp of this.ripples) {
      const u = rp.t / L.wade.life;
      const r = L.wade.radius * (0.25 + 0.75 * u);
      g.lineStyle(2, rp.color, 0.7 * (1 - u)).strokeEllipse(rp.x, rp.y, r * 2, r * 2 * ACID.squash);
    }
  }

  // ———————————————————————————— 能量球 ————————————————————————————

  private dropOrb(x: number, y: number, value: number): void {
    let o = this.orbs.find((o) => !o.active);
    if (!o) {
      // 2026-11-24「光」：能量球不再画在光照上面（怪堆里最亮的 0.5% 像素有八九成是能量球，调研 10），改到站立物体下面、只吃主光照：
      // 暗处约半亮，灯下全亮，比骑士和怪暗一档
      const orbDepth = !this.lighting ? 3 : OLD_LIGHT ? LIGHTING.depth + 1 : DEPTH.actors - 0.005;
      o = { sprite: this.add.sprite(x, y, 'orb').setDepth(orbDepth), x, y, value, active: true, magnet: false, speed: 0, homing: -1, heal: false, pop: -1, y0: y, tint: 0xffffff };
      this.orbs.push(o);
    }
    o.x = x;
    o.y = y;
    o.value = value;
    o.active = true;
    o.magnet = false;
    o.speed = 0;
    o.homing = this.magnetDrops ? MODS.rocket.magnet.delaySec : -1;
    o.heal = this.magnetDrops;
    o.pop = -1;
    o.y0 = y;
    // 大球：有原生大图 orb_big 就换图（完美像素，不放大）；没有才退回放大小球
    const big = value >= ORB_SPRITE.bigValue;
    // 机械零件（PICKUPS）：小的几种轮着用，大的单独一张；哪张图还没有就退回原来的能量球
    const part = big
      ? (this.textures.exists(PICKUPS.big) ? PICKUPS.big : null)
      : (this.pickupSmall.length > 0 ? this.pickupSmall[this.pickupSeq++ % this.pickupSmall.length] : null);
    const tex = part ?? (big && this.textures.exists(ORB_SPRITE.bigId) ? ORB_SPRITE.bigId : 'orb');
    const scale = displayScale(this, tex) * (big && tex === 'orb' ? ORB_SPRITE.bigScale : 1);
    // 锚点按整格取（小球是 11×11，锚点 0.5 会落在半个美术像素上，整颗错开 1 个屏幕像素；2026-11-24 实测 842 颗全偏）
    o.tint = OLD_LIGHT || part ? 0xffffff : ORB_SPRITE.tint;
    o.sprite.setPosition(snap(x), snap(y)).setVisible(true).setScale(scale).setOrigin(...originOf(tex)).setTint(o.tint);
    const key = `${tex}:loop`;
    if (o.sprite.texture.key !== tex || !o.sprite.anims.isPlaying) {
      o.sprite.setTexture(tex);
      if (this.anims.exists(key)) o.sprite.play({ key, startFrame: Math.floor(this.rng.next() * 3) % this.anims.get(key).frames.length });
    }
  }

  private updateOrbs(dt: number): void {
    if (this.orbStreakT > 0) {
      this.orbStreakT -= dt;
      if (this.orbStreakT <= 0) this.orbStreak = 0;
    }
    // 拾取范围 = 方向圈有多大（2026-11-27 Jacky），拾取升级再往上乘
    const pr = this.ringTarget() * this.stats.pickupMul;
    const P = PLAYER.orbPop;
    for (const o of this.orbs) {
      if (!o.active) continue;
      const dx = this.kx - o.x;
      const dy = this.ky - o.y;
      const d = Math.hypot(dx, dy);
      if (o.homing >= 0) {
        // 磁力炸弹：炸完等一下，然后不管多远都飞回来（也先蹦一下）
        o.homing -= dt;
        if (o.homing < 0) this.popOrb(o);
      } else if (o.pop < 0 && !o.magnet && d < pr) this.popOrb(o);
      // 进圈了：先闪白、往上飘，在空中顿一下，再飞过来（飘着的时候碰到也不收）
      if (o.pop >= 0 && !o.magnet) {
        o.pop += dt;
        const u = Math.min(1, o.pop / P.riseSec);
        o.y = o.y0 - P.lift * (1 - (1 - u) ** 3);
        o.sprite.setPosition(snap(o.x), snap(o.y));
        if (o.pop >= P.flashSec) o.sprite.setTint(o.tint);
        if (o.pop >= P.riseSec + P.hangSec) o.magnet = true;
        continue;
      }
      if (o.magnet) {
        o.speed = o.heal ? MODS.rocket.magnet.speed : Math.min(PLAYER.orbMagnetSpeed + 400, o.speed + 2400 * dt);
        const step = Math.min(d, (o.speed + gearSpec(this.drive.gear).speed) * dt);
        o.x += (dx / (d || 1)) * step;
        o.y += (dy / (d || 1)) * step;
        o.sprite.setPosition(snap(o.x), snap(o.y));
      }
      if (d < PLAYER.radius + 8) {
        o.active = false;
        o.sprite.setVisible(false);
        this.orbStreak = Math.min(this.orbStreak + 1, 24);
        this.orbStreakT = 0.6;
        this.sfxOr(o.value >= ORB_SPRITE.bigValue ? PICKUPS.sfxBig : PICKUPS.sfx, 'sfx_orb', { detune: this.orbStreak * 60, volume: 0.6 });
        if (o.heal && this.hp > 0) {
          this.hp = Math.min(this.stats.maxHp, this.hp + o.value * MODS.rocket.magnet.healPerEnergy);
          if (this.audio.has('sfx_heal_tick')) this.audio.sfx('sfx_heal_tick', { volume: 0.5, detune: this.orbStreak * 40 });
        }
        // 右下角的经验罐：同一种零件从漏斗掉进去（HudScene 的 XpTube）
        this.events.emit('part', o.sprite.texture.key, o.value);
        const gained = this.progression.add(o.value);
        if (gained > 0) {
          this.pendingLevels += gained;
          this.openLevelUp();
        }
      }
    }
  }

  /** 零件进圈那一下：整颗闪白，开始往上飘（PLAYER.orbPop） */
  private popOrb(o: Orb): void {
    o.pop = 0;
    o.y0 = o.y;
    o.sprite.setTintFill(0xffffff);
  }

  // ———————————————————————————— 升级 ————————————————————————————

  private openLevelUp(): void {
    if (this.pendingLevels <= 0 || this.ended || this.dying || this.winning) return;
    if (this.pickQueue.length === 0) this.fillPicks();
    const choices = this.rollChoices();
    if (choices.length === 0) {
      this.pendingLevels = 0;
      this.pickQueue = [];
      this.hp = Math.min(this.stats.maxHp, this.hp + 20);
      return;
    }
    this.controls.cancelHold();
    this.controls.enabled = false;
    this.audio.sfx('sfx_levelup');
    this.audio.voice(VO.levelUp, VO_PRIORITY.low);
    this.setDucked(true);
    this.scene.pause();
    this.events.emit('levelup', choices satisfies UpgradeChoice[]);
  }

  /** 排好正在升的这一级要选的几次：普通升级一次；第 MODS.everyLevels 的倍数级之后再加一次机械改造 */
  private fillPicks(): void {
    const level = this.progression.level - this.pendingLevels + 1;
    this.pickQueue = picksForLevel(level, MODS.everyLevels, this.book.hasLeft(false), this.book.hasLeft(true));
  }

  /** 这一次出哪一类的三选一（队列打头那一类） */
  private rollChoices(): UpgradeChoice[] {
    return this.book.roll(this.rng, 3, this.pickQueue[0] === 'mod');
  }

  /** HUD 选中升级后调用 */
  chooseUpgrade(id: string): void {
    const before = this.stats.maxHp;
    this.book.take(id, this.stats);
    if (this.stats.maxHp > before) this.hp += this.stats.maxHp - before;
    // 这一级还有没选的（选完普通的，接着弹机械改造）；这一级选完了才算升完，再看下一级
    this.pickQueue.shift();
    if (this.pickQueue.length === 0) {
      this.pendingLevels -= 1;
      if (this.pendingLevels > 0) this.fillPicks();
    }
    if (this.pickQueue.length > 0) {
      const choices = this.rollChoices();
      if (choices.length > 0) {
        this.events.emit('levelup', choices);
        return;
      }
    }
    this.pendingLevels = 0;
    this.pickQueue = [];
    this.controls.enabled = true;
    this.scene.resume();
  }

  // ———————————————————————————— 刷怪与 BOSS ————————————————————————————

  private updateSpawning(dt: number): void {
    if (this.intro || this.clearing || this.tut || this.leaving) return;
    // 无尽模式（关卡选择开的局）：不出 BOSS，刷怪不停；从进无尽那一刻起越来越多、越来越硬（ENDLESS，规则在 rules/score.ts endlessScale）
    const endless = this.mode === 'endless' && this.levelId !== null;
    if (endless) {
      const k = endlessScale((this.elapsed - this.endlessAt) / 60, SPAWN.maxRate, SPAWN.maxAlive, ENDLESS);
      this.director.limits = { maxRate: k.maxRate, maxAlive: k.maxAlive, eliteEvery: k.eliteEvery };
      this.endlessHpMul = k.hpMul;
      const orders = this.director.update(this.elapsed + (this.floorDiff?.timeOffset ?? 0), dt, this.active.length, this.rng);
      for (const o of orders) this.spawnAtEdge(o.id, o.elite);
      return;
    }
    if (!this.bossSpawned && this.elapsed >= (this.stage ? MAP.floorSec : BOSS.appearAt)) {
      this.bossSpawned = true;
      this.announce('BOSS INCOMING!', COLORS.danger, 52);
      this.audio.sfx('sfx_boss_intro');
      this.audio.voice(VO.bossIncoming, VO_PRIORITY.high);
      // 第一关是污泥巨蛇（MAP.bosses），其余照旧是机械狂人
      if (this.floorBoss() === 'serpent') this.startSerpent();
      else this.spawnAtEdge('boss', false);
    }
    if (!this.bossSpawned) {
      const orders = this.director.update(this.elapsed + (this.floorDiff?.timeOffset ?? 0), dt, this.active.length, this.rng);
      for (const o of orders) {
        // 精英关：刷出来的怪有一部分变精英
        if (this.stage?.kind === 'elite' && this.rng.next() < MAP.elite.eliteRate) o.elite = true;
        this.spawnAtEdge(o.id, o.elite);
      }
    }
  }

  /**
   * 在场地边缘随机一点冒出一只怪（2026-11-27 去掉了下水道出入口）：SPAWN.appear 秒内一格格显形、往场内慢慢走，显形完才算进场
   */
  private spawnAtEdge(id: EnemyId | 'boss', elite: boolean): Enemy {
    const A = SPAWN.appear;
    const p = this.arena.edgeSpawn(this.kx, this.ky, this.rng, ARENA.edgeInset, ARENA.avoidNearPlayer);
    const e = this.spawnEnemy(id, elite, p.x, p.y);
    e.entering = true;
    e.enterDir = p.angle + Math.PI;
    e.appearSec = id === 'boss' ? A.bossSec : A.sec;
    e.appearT = e.appearSec;
    e.sprite.setAlpha(this.appearAlpha(e));
    if (id === 'boss') {
      this.boss = { e, phase2: false, mode: 'chase', modeT: 0, aimDir: 0, coneT: BOSS.coneEverySec, summonT: BOSS.summonEverySec, chargeT: BOSS.chargeEverySec };
      if (AUDIO.has('music_boss')) {
        this.music.stop(MUSIC_FADE.toBoss);
        this.music.start('music_boss');
      }
      this.events.emit('boss', e);
    }
    return e;
  }

  /** 显形到第几档的不透明度（像素画：一档一档跳，不平滑淡入） */
  private appearAlpha(e: Enemy): number {
    if (!e.entering || e.appearSec <= 0) return 1;
    const steps = SPAWN.appear.steps;
    const k = 1 - e.appearT / e.appearSec;
    return Math.max(1, Math.ceil(k * steps)) / steps;
  }

  /** 显形中：往场内慢慢走，显形完转为正常行为 */
  private moveEntering(e: Enemy, dt: number): void {
    const s = e.speed * SPAWN.appear.speedMul;
    e.x += Math.cos(e.enterDir) * s * dt;
    e.y += Math.sin(e.enterDir) * s * dt;
    e.appearT = Math.max(0, e.appearT - dt);
    if (e.appearT <= 0) e.entering = false;
    e.sprite.setAlpha(this.appearAlpha(e));
  }

  private updateBoss(dt: number): void {
    const b = this.boss!;
    const e = b.e;
    if (!e.active) return;
    if (e.entering) {
      this.moveEntering(e, dt);
      return;
    }
    if (!b.phase2 && e.hp <= e.maxHp * 0.5) {
      b.phase2 = true;
      e.speed = BOSS.phase2Speed;
      this.announce('MALVEX IS ENRAGED!', COLORS.danger, 40);
    }
    const toK = Math.atan2(this.ky - e.y, this.kx - e.x);
    b.modeT -= dt;
    switch (b.mode) {
      case 'chase': {
        e.x += Math.cos(toK) * e.speed * dt;
        e.y += Math.sin(toK) * e.speed * dt;
        b.coneT -= dt;
        b.summonT -= dt;
        b.chargeT -= dt;
        if (b.summonT <= 0) {
          b.summonT = BOSS.summonEverySec;
          const kind: EnemyId = b.phase2 ? 'iron_boar' : 'cog_rat';
          const n = b.phase2 ? 2 : BOSS.summonCount;
          for (let i = 0; i < n; i++) {
            const a = (i / n) * Math.PI * 2;
            this.spawnEnemy(kind, false, e.x + Math.cos(a) * (e.r + 40), e.y + Math.sin(a) * (e.r + 40));
          }
          this.audio.sfx('sfx_boss_summon');
          this.enemyAction(e, ENEMY_ACTIONS.summon);
        } else if (b.phase2 && b.chargeT <= 0) {
          b.chargeT = BOSS.chargeEverySec;
          b.mode = 'aimCharge';
          b.modeT = BOSS.chargeTelegraphSec;
          b.aimDir = toK;
        } else if (b.coneT <= 0) {
          b.coneT = BOSS.coneEverySec;
          b.mode = 'aimCone';
          b.modeT = BOSS.coneTelegraphSec;
          this.enemyAction(e, ENEMY_ACTIONS.breath, BOSS.coneTelegraphSec + ENEMY_ACTIONS.breathAfterSec);
          b.aimDir = toK;
        }
        break;
      }
      case 'aimCone':
        if (b.modeT <= 0) {
          if (inSector(this.kx, this.ky, PLAYER.radius, e.x, e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG)) this.damageKnight(BOSS.coneDamage);
          this.addFx({ kind: 'arc', x: e.x, y: e.y, dir: b.aimDir, r: BOSS.coneRadius, half: (BOSS.coneArcDeg / 2) * DEG, life: 0.3, color: COLORS.heat1 });
          this.audio.sfx('sfx_boss_flame');
          b.mode = 'chase';
        }
        break;
      case 'aimCharge':
        if (b.modeT <= 0) {
          b.mode = 'charge';
          b.modeT = BOSS.chargeSec;
        }
        break;
      case 'charge':
        e.x += Math.cos(b.aimDir) * BOSS.chargeSpeed * dt;
        e.y += Math.sin(b.aimDir) * BOSS.chargeSpeed * dt;
        if (b.modeT <= 0) b.mode = 'chase';
        break;
    }
    const c = this.arena.clamp(e.x, e.y, e.r);
    e.x = c.x;
    e.y = c.y;
  }

  // ———————————————————————————— 结束 ————————————————————————————

  private endRun(victory: boolean): void {
    if (this.ended) return;
    this.ended = true;
    this.setBulletTime(false);
    this.controls.enabled = false;
    this.audio.stopLoops();
    this.music.stop(MUSIC_FADE.end);
    this.audio.playMusic(victory ? 'music_victory' : 'music_defeat');
    if (!victory) this.knight.setTint(0x555555);
    this.audio.voice(victory ? VO.victory : VO.knightDown, VO_PRIORITY.final);
    // 关卡选择开的局：普通模式通关加奖励分、记通关；杀过的怪并进图鉴；记最高分
    const lv = this.levelId;
    if (victory && this.mode === 'normal' && lv !== null) this.score.clear();
    let best = this.score.total;
    let newBest = false;
    if (lv !== null) {
      this.flushKills(victory && this.mode === 'normal');
      updateProgress((p) => {
        newBest = recordBest(p, lv, this.mode, this.score.total);
        best = p.best[`${lv}:${this.mode}`] ?? this.score.total;
      });
    }
    const summary: RunSummary = {
      victory, time: this.elapsed, kills: this.kills, level: this.progression.level, maxCombo: this.maxCombo, overheats: this.overheats,
      score: this.score.total, best, newBest, levelId: lv, mode: this.mode,
      canEndless: victory && this.mode === 'normal' && lv !== null && lv >= 1,
    };
    this.events.emit('end', summary);
  }

  /** 进了一关：记进图鉴存档（关卡信息解锁） */
  private markEntered(): void {
    const id = this.levelId;
    if (id === null) return;
    updateProgress((p) => {
      if (!p.entered.includes(id)) p.entered.push(id);
    });
  }

  /** 这一局杀过的怪并进图鉴存档；cleared：这一关（普通模式）算打通了 */
  private flushKills(cleared: boolean): void {
    const id = this.levelId;
    updateProgress((p) => {
      for (const [k, n] of Object.entries(this.killKinds)) p.kills[k] = (p.kills[k] ?? 0) + n;
      if (cleared && id !== null && !p.cleared.includes(id)) p.cleared.push(id);
    });
    this.killKinds = {};
  }

  /**
   * 普通模式打赢之后接着打无尽模式（2026-11-27 Jacky：「游戏在完成一个地图之后可以进入无尽模式」）：结算界面点 ENDLESS。
   * 同一局接着打：等级、改造、分数都留着；不再出 BOSS，刷怪不停、越刷越多越硬（ENDLESS），死了才结束
   */
  continueEndless(): void {
    if (!this.ended || this.levelId === null) return;
    this.ended = false;
    this.winning = false;
    this.mode = 'endless';
    this.endlessAt = this.elapsed;
    this.director = new SpawnDirector(this.elapsed + (this.floorDiff?.timeOffset ?? 0), this.stage?.floor ?? 1);
    this.controls.enabled = true;
    this.knight.clearTint();
    this.iframes = 1.5;
    this.audio.stopMusic();
    if (!this.music.start('music_main')) this.audio.playMusic('music_main');
    this.announce('ENDLESS MODE', COLORS.danger, 48);
    this.sfxOr('sfx_endless_start', 'sfx_boss_intro', { volume: 0.8 });
  }

  // ———————————————————————————— 画面 ————————————————————————————

  private addFx(f: Partial<Fx> & Pick<Fx, 'kind' | 'x' | 'y' | 'r' | 'life' | 'color'>): void {
    this.fx.push({ dir: 0, half: 0, t: f.life, len: 0, side: 1, tone: 0, width: 0, seed: 0, runsFrame: -1, runs: [], ...f });
  }

  announce(text: string, color: number, size: number): void {
    this.events.emit('announce', text, color, size);
  }

  private draw(dt: number): void {
    const g = this.fxG;
    const gg = this.groundG;
    g.clear();
    gg.clear();
    this.underG.clear();
    this.floorG.clear();

    this.drawAcidSurface(gg);
    this.drawSkids(gg);
    this.drawGrounding(gg);
    // 被炸飞的怪在空中时，地上一块影子（越高越小）
    const AS = ENEMY_DEATH.airShadow;
    this.deaths.airborne((x, y, r, h) => {
      const w = Math.max(4, r * AS.widthMul * (1 - Math.min(0.6, h / 160)));
      gg.fillStyle(0x000000, AS.alpha).fillEllipse(snap(x), snap(y), snap(w * 2), snap(w * 0.7));
    });
    // 站在地上的怪：脚下的接地影子（ENEMY_SHADOW）
    const ES = ENEMY_SHADOW;
    for (const e of this.active) {
      if (!e.active || e.hop > 1) continue;
      const fly = ES.flying.includes(e.kind);
      const w = e.r * (fly ? ES.flyWidthMul : ES.widthMul);
      gg.fillStyle(0x000000, (fly ? ES.flyAlpha : ES.alpha) * this.appearAlpha(e)).fillEllipse(snap(e.x), snap(e.y + ES.dy), snap(w * 2), snap(w * 2 * ES.hMul));
    }
    // 被冲击波推得跳起来的活怪：同样一块影子
    for (const e of this.active) {
      if (!e.active || e.hop <= 1) continue;
      const w = Math.max(4, e.r * AS.widthMul * (1 - Math.min(0.6, e.hop / 160)));
      gg.fillStyle(0x000000, AS.alpha).fillEllipse(snap(e.x), snap(e.y), snap(w * 2), snap(w * 0.7));
    }
    this.drawMods(dt, this.realDt, g);
    this.drawSteerRing(g);
    this.drawZeroCooldown(g);
    // 游戏进行中藏起鼠标；倒地后（结算界面要点按钮）换回指针
    this.setCursor(this.dying || this.away ? 'menu' : 'game');
    this.drawTutorial(g);
    this.rasterFx.update(dt, this.realDt);
    this.rasterFx.draw({ fx: g, under: this.underG, floor: this.floorG, ground: gg });
    this.spinFx.update(this.realDt);
    this.spinFx.draw(g);

    // 腐蚀液冒泡：一圈慢慢胀大、变淡
    for (const b of this.bubbles) {
      const p = b.t / ACID_LOOK.bubbleLife;
      const r = b.r * (0.4 + 0.6 * p);
      gg.lineStyle(2, ACID_LOOK.glintColor, 0.8 * (1 - p)).strokeEllipse(b.x, b.y, r * 2, r * 2 * ACID.squash);
    }

    // 地面预警（洋红 = 危险）；2026-11-24 整体调淡（FEEL.telegraph）
    const TG = FEEL.telegraph.alphaMul;
    for (const h of this.hazards) {
      if (h.kind === 'shell') {
        const p = 1 - h.t / h.life;
        // A3：虚线圈 + 里面一圈细实线随时间长大
        this.dashedCircle(gg, h.x, h.y, h.r, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(h.x, h.y, Math.max(2, h.r * p));
      } else if (h.kind === 'spit') {
        // 巨蛇的酸团：落点预警（敌人攻击用洋红）+ 一团绿酸沿抛物线飞过去
        const p = 1 - h.t / h.life;
        this.dashedCircle(gg, h.x, h.y, h.r, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(h.x, h.y, Math.max(2, h.r * p));
        const ox = h.ox ?? h.x;
        const oy = h.oy ?? h.y;
        const gx = ox + (h.x - ox) * p;
        const gy = oy + (h.y - oy) * p - 160 * 4 * p * (1 - p);
        g.fillStyle(0x000000, 1).fillCircle(snap(gx), snap(gy), 11);
        g.fillStyle(0x3a8a1a, 1).fillCircle(snap(gx), snap(gy), 9);
        g.fillStyle(COLORS.toxic, 1).fillCircle(snap(gx - 2), snap(gy - 2), 5);
      } else if (h.kind === 'puddle' && h.molten) {
        // 锻造室炉渣的铁水滩：暗红底 + 中间一块亮的，快凉的时候一格格变暗
        const a = Math.min(1, h.t / 0.8);
        gg.fillStyle(0x000000, 0.5 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2 + 4), snap(h.r * 1.2 + 4));
        gg.fillStyle(0x7a1e08, 0.85 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2), snap(h.r * 1.2));
        gg.fillStyle(0xc8481a, 0.7 * a).fillEllipse(snap(h.x - h.r * 0.15), snap(h.y - h.r * 0.1), snap(h.r * 1.1), snap(h.r * 0.55));
      } else if (h.kind === 'puddle') {
        // 酸滩：快干的时候一格格变淡
        const a = Math.min(1, h.t / 0.8);
        gg.fillStyle(0x000000, 0.5 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2 + 4), snap(h.r * 1.2 + 4));
        gg.fillStyle(0x2e6e14, 0.75 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2), snap(h.r * 1.2));
        gg.fillStyle(COLORS.toxic, 0.45 * a).fillEllipse(snap(h.x - h.r * 0.2), snap(h.y - h.r * 0.1), snap(h.r * 1.1), snap(h.r * 0.55));
      }
      // 烧地的火由 rasterFx 画（addBurn）
    }
    if (this.forge) this.drawForgeEnemyMarks(gg, g, TG);
    for (const e of this.active) {
      if (!e.active) continue;
      if (e.kind === 'iron_boar' && e.state === 'aim' && e.sprite.visible) {
        // A3：虚线箭头
        const len = CHARGER.chargeSpeed * CHARGER.chargeSec;
        this.dashedArrow(gg, e.x, e.y, e.dir, len, COLORS.danger, 0.9 * TG);
      }
      // 精英怪脚下不画圈（2026-11-24 Jacky：「精英怪不放特殊提示」），只靠体型和大图认
    }
    // 巨蛇：扑咬预警（往后缩时沿冲的方向一道虚线箭头）、钻出来之前洞口的预警圈
    const sp = this.serpent;
    if (sp && sp.mode === 'aimLunge') this.dashedArrow(gg, sp.x, sp.y, sp.heading, SERPENT.lunge.dashSpeed * SERPENT.lunge.dashSec, COLORS.danger, 0.9 * TG, 2);
    const rb = this.serpentRumble;
    if (rb) {
      const p = 1 - rb.t / SERPENT.rumbleSec;
      this.dashedCircle(gg, rb.x, rb.y, 120, COLORS.danger, (0.5 + 0.5 * p) * TG);
      gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(rb.x, rb.y, Math.max(2, 120 * p));
    }
    const b = this.boss;
    if (b && b.e.active) {
      if (b.mode === 'aimCone') {
        this.sector(gg, b.e.x, b.e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG, COLORS.danger, (0.15 + 0.3 * (1 - b.modeT / BOSS.coneTelegraphSec)) * TG);
      } else if (b.mode === 'aimCharge') {
        this.dashedArrow(gg, b.e.x, b.e.y, b.aimDir, BOSS.chargeSpeed * BOSS.chargeSec, COLORS.danger, 0.9 * TG, 2);
      }
    }

    // 脚下阴影 + 动力核心（颜色跟热量）
    const shadowY = this.knightFacing === null ? KNIGHT_DIRS.greyboxShadowOffsetY : KNIGHT_DIRS.shadowOffsetY;
    gg.fillStyle(0x000000, ENEMY_SHADOW.alpha).fillEllipse(snap(this.kx), snap(this.ky + shadowY), 46, 16);
    const heat = this.drive.heatFrac;
    const core = heat < 0.5
      ? Phaser.Display.Color.Interpolate.ColorWithColor(Phaser.Display.Color.ValueToColor(COLORS.heat0), Phaser.Display.Color.ValueToColor(COLORS.heat1), 100, heat * 200)
      : Phaser.Display.Color.Interpolate.ColorWithColor(Phaser.Display.Color.ValueToColor(COLORS.heat1), Phaser.Display.Color.ValueToColor(COLORS.heat2), 100, (heat - 0.5) * 200);
    const coreColor = Phaser.Display.Color.GetColor(core.r, core.g, core.b);
    if (this.knightFacing === null) {
      // 灰盒骑士：核心圆点 + 朝向箭头。8 朝向像素骑士不画这两样，核心改成光（见 renderLights）
      g.fillStyle(coreColor, 1).fillCircle(this.kx, this.ky, 7 + (this.drive.locked ? Math.sin(this.elapsed * 30) * 2 : 0));
      // 朝向箭头（灰盒用）
      const hx = this.kx + Math.cos(this.heading) * 34;
      const hy = this.ky + Math.sin(this.heading) * 34;
      g.fillStyle(COLORS.comicYellow, 1).fillTriangle(
        hx + Math.cos(this.heading) * 10, hy + Math.sin(this.heading) * 10,
        hx + Math.cos(this.heading + 2.4) * 8, hy + Math.sin(this.heading + 2.4) * 8,
        hx + Math.cos(this.heading - 2.4) * 8, hy + Math.sin(this.heading - 2.4) * 8,
      );
    }

    // 背包上原来有一颗跟热量变色的核心小方块（黄 → 红，快过热闪白，锁档暗红慢闪）。2026-11-27 Jacky：「人物身上一直会有一个黄色的点儿跟着……
    // 不好看，把它去掉」——热量已经由左下角的锅炉表显示，删了。背包的蒸汽、过热前的火花还从 corePos() 冒

    // 脚下细血条（2026-11-24 按目标画面 A：生命不再放屏幕角上）。2026-11-27 左上角有了铜管血条（HudScene 的 HpBar），
    // Jacky：脚下这条「去掉」——只在血条框的图没到时还画
    if (!this.ended && !this.textures.exists(UI.hp.frameId)) {
      const HB = UI.hpBar;
      const frac = Phaser.Math.Clamp(this.hp / this.stats.maxHp, 0, 1);
      const bx = snap(this.kx - HB.width / 2);
      const by = snap(this.ky + shadowY + HB.below);
      // 外面一圈纯黑（UI 统一黑边，2026-11-27）
      g.fillStyle(0x000000, 1).fillRect(bx - 4, by - 4, HB.width + 8, HB.height + 8);
      g.fillStyle(UI.track, 1).fillRect(bx - 2, by - 2, HB.width + 4, HB.height + 4);
      g.fillStyle(frac < HB.low ? HB.lowColor : HB.color, 1).fillRect(bx, by, snap(HB.width * frac), HB.height);
    }

    // 速度线：档位越高越密（屏幕边缘）。2026-11-24 起默认关（见 FEEL.speedLines）
    const SL = FEEL.speedLines;
    if (SL.enabled && this.drive.gear >= SL.fromGear) {
      const cam = this.cameras.main;
      const n = (this.drive.gear - SL.fromGear + 1) * SL.perGear;
      g.lineStyle(2, 0xffffff, SL.alpha);
      for (let i = 0; i < n; i++) {
        const side = this.rng.next() * Math.PI * 2;
        const rr = Math.hypot(cam.width, cam.height) / cam.zoom / 2 - this.rng.range(0, SL.inset);
        const sx = this.kx + Math.cos(side) * rr;
        const sy = this.ky + Math.sin(side) * rr;
        g.lineBetween(sx, sy, sx - Math.cos(this.heading) * SL.length, sy - Math.sin(this.heading) * SL.length);
      }
    }

    // 一次性特效
    for (let i = this.fx.length - 1; i >= 0; i--) {
      const f = this.fx[i];
      // 刀光按真实时间走：命中的卡帧会把世界时间压到接近停，刀光跟着停的话最亮那一帧要多留 4–5 帧（2026-11-25 Jacky：刀光留太久）
      f.t -= f.kind === 'smear' ? this.realDt : dt;
      if (f.t <= 0) {
        this.fx[i] = this.fx[this.fx.length - 1];
        this.fx.pop();
        continue;
      }
      const p = f.t / f.life;
      if (f.kind === 'arc') this.sector(g, f.x, f.y, f.dir, f.r, f.half, f.color, 0.55 * p);
      // 冲击环：不透明的细环往外扩，按三档变细后消失（原来是 12 像素粗、半透明淡出的实心圈，像界面元素）
      else if (f.kind === 'ring') g.lineStyle(p > 0.6 ? 6 : p > 0.3 ? 4 : 2, f.color, 1).strokeCircle(f.x, f.y, f.r * (1.3 - 0.6 * p));
      else if (f.kind === 'disc') g.fillStyle(f.color, 0.6 * p).fillCircle(f.x, f.y, f.r);
      else if (f.kind === 'smear') this.smear(g, f);
    }
  }

  /**
   * 刀光（FEEL.slash）：形状、色阶、怎么碎都在 rules/slashRaster.ts 里按美术像素算好，这里只负责把横条画进半分辨率特效层
   * （一个美术像素 = 2×2 屏幕像素，位置落在美术像素格上）。
   * 最亮的头几帧跟着骑士走；开始碎的那一帧起留在原地，同时顺着刀的去向崩几颗火星。
   */
  private smear(g: Phaser.GameObjects.Graphics, f: Fx): void {
    const SL = FEEL.slash;
    const S = PIXEL.scale;
    // 这里已经先减过一次时间：第一次画是「过了 1 帧」，所以退半帧再取整
    const elapsed = Math.max(0, Math.floor((f.life - f.t) * 60 - 0.5));
    const frame = slashFrameAt(SL.look, elapsed);
    if (frame < 0) return;
    if (elapsed < SL.followFrames) {
      f.x = this.kx;
      f.y = this.ky - SL.liftPx;
    }
    const tones = f.tone < 0 ? SL.waveTones : SL.tones[Phaser.Math.Clamp(f.tone, 0, SL.tones.length - 1)];
    if (frame !== f.runsFrame) {
      const thrust = f.len === 1;
      const spec: SlashSpec = {
        kind: thrust ? 'thrust' : 'arc', dir: f.dir, r: f.r / S, half: f.half, side: f.side > 0 ? 1 : -1,
        width: f.width / S, start: SL.thrustStartPx / S, seed: f.seed,
      };
      f.runs = tones.map(() => []);
      for (const r of slashRuns(spec, frame, SL.look)) f.runs[r.tone].push(r);
      // 刚开始碎：火星
      if (f.runsFrame >= 0 && SL.look.frames[frame].erode > 0 && SL.look.frames[f.runsFrame].erode <= 0) this.slashEmbers(f, thrust);
      f.runsFrame = frame;
    }
    const ox = snap(f.x);
    const oy = snap(f.y);
    for (let t = 0; t < f.runs.length; t++) {
      const list = f.runs[t];
      if (list.length === 0) continue;
      g.fillStyle(tones[t], 1);
      for (const r of list) g.fillRect(ox + r.x * S, oy + r.y * S, r.len * S, S);
    }
  }

  /** 刀光碎的那一下：从刀头那一段往刀的去向崩几颗火星（档位越高越多） */
  private slashEmbers(f: Fx, thrust: boolean): void {
    const E = FEEL.slash.embers;
    const n = E.base + E.perGear * Math.max(0, f.tone);
    for (let i = 0; i < n; i++) {
      const u = E.from + (1 - E.from) * ((i + 0.5) / n);
      if (thrust) {
        const along = FEEL.slash.thrustStartPx + (f.r - FEEL.slash.thrustStartPx) * u;
        this.feel.embers(f.x + Math.cos(f.dir) * along, f.y + Math.sin(f.dir) * along, f.dir, 1);
      } else {
        const a = f.dir + f.side * f.half * (2 * u - 1);
        const rr = f.r - f.width * 0.3;
        this.feel.embers(f.x + Math.cos(a) * rr, f.y + Math.sin(a) * rr, a + f.side * Math.PI * 0.42, 1);
      }
    }
  }

  /**
   * 像素地砖：GROUND.tileId 每帧一种变体，按固定种子随机铺满场地，烤成一张半分辨率贴图（1 格 = 1 个美术像素）。
   * 每一行整体错开 16 的倍数个美术像素（像砌砖），竖缝上下不对齐。没有这张图就返回 null，退回旧地面
   */
  private makePixelFloor(): Phaser.GameObjects.RenderTexture | null {
    if (this.textures.exists(GROUND.fullId)) return this.makeFullFloor();
    if (!this.textures.exists(GROUND.tileId)) return null;
    const t = ART.get(GROUND.tileId)?.frameWidth ?? GROUND.tileSize;
    const s = PIXEL.scale;
    const size = t * s;
    const half = ARENA.radius + size;
    const x0 = Math.floor((WORLD.cx - half) / size) * size;
    const y0 = Math.floor((WORLD.cy - half) / size) * size;
    const cols = Math.ceil((WORLD.cx + half - x0) / size);
    const rows = Math.ceil((WORLD.cy + half - y0) / size);
    const n = Math.max(1, this.textures.get(GROUND.tileId).frameTotal - 1);
    const rt = this.add.renderTexture(x0, y0, cols * t, rows * t).setOrigin(0).setScale(s).setDepth(-10);
    const rng = new Rng(GROUND.seed);
    const total = GROUND.baseWeight + (n - 1);
    rt.beginDraw();
    for (let r = 0; r < rows; r++) {
      const shift = GROUND.rowShiftArt > 0 ? GROUND.rowShiftArt * Math.floor(rng.next() * GROUND.rowShiftSteps) : 0;
      // 往右错开后左边会空出一截：多铺一块补上
      for (let c = shift > 0 ? -1 : 0; c < cols; c++) {
        const k = rng.next() * total;
        const i = k < GROUND.baseWeight ? 0 : Math.min(n - 1, 1 + Math.floor(k - GROUND.baseWeight));
        const fx = GROUND.flip && rng.next() < 0.5;
        const fy = GROUND.flip && rng.next() < 0.5;
        rt.stamp(GROUND.tileId, i, c * t + shift + (fx ? t : 0), r * t + (fy ? t : 0), {
          originX: 0,
          originY: 0,
          scaleX: fx ? -1 : 1,
          scaleY: fy ? -1 : 1,
          skipBatch: true,
        });
      }
    }
    rt.endDraw();
    this.darkenFloorEdge(rt, x0, y0);
    // 裁成圆：在贴图里（1 格 = 1 个美术像素）擦掉圆外面，边缘落在美术像素格上
    const ring = this.make.graphics({ x: 0, y: 0 }, false);
    const lw = 2000;
    ring.lineStyle(lw, 0xffffff, 1).strokeCircle((WORLD.cx - x0) / s, (WORLD.cy - y0) / s, (ARENA.radius + 4) / s + lw / 2);
    rt.erase(ring);
    ring.destroy();
    return rt;
  }

  /** 墙脚暗影：在地面贴图里（美术分辨率）沿场地边缘画一圈圈叠起来的暗环，越靠墙越暗 */
  private darkenFloorEdge(rt: Phaser.GameObjects.RenderTexture, x0: number, y0: number, edge = ARENA.radius + 4): void {
    const s = PIXEL.scale;
    const W = WALL_FOOT;
    const g = this.make.graphics({ x: 0, y: 0 }, false);
    const cx = (WORLD.cx - x0) / s;
    const cy = (WORLD.cy - y0) / s;
    const outer = edge / s;
    const band = W.width / s / W.steps;
    for (let i = 0; i < W.steps; i++) {
      // 第 i 圈覆盖 [outer − (i+1)·band, outer]：越靠外叠得越多、越暗
      const r1 = outer - (i + 1) * band;
      g.lineStyle(outer - r1, W.color, W.alpha).strokeCircle(cx, cy, (outer + r1) / 2);
    }
    rt.draw(g);
    g.destroy();
  }

  /** 整张地面：画进一张美术分辨率的贴图（场地圆心对准图的正中），再按美术像素裁成圆 */
  private makeFullFloor(): Phaser.GameObjects.RenderTexture {
    const s = PIXEL.scale;
    const img = this.textures.get(GROUND.fullId).getSourceImage();
    const w = even(img.width);
    const h = even(img.height);
    const x0 = snap(WORLD.cx - (w * s) / 2);
    const y0 = snap(WORLD.cy - (h * s) / 2);
    const rt = this.add.renderTexture(x0, y0, w, h).setOrigin(0).setScale(s).setDepth(-10);
    rt.stamp(GROUND.fullId, undefined, 0, 0, { originX: 0, originY: 0 });
    this.darkenFloorEdge(rt, x0, y0, ARENA.radius + HIGH_WALL.footOut);
    // 整张地面裁到压顶石外沿（半径 1432 美术像素）：墙脚那圈画的碎石苔藓、外面一圈压顶石都留着，1432 以外全黑
    const ring = this.make.graphics({ x: 0, y: 0 }, false);
    const lw = 2000;
    ring.lineStyle(lw, 0xffffff, 1).strokeCircle((WORLD.cx - x0) / s, (WORLD.cy - y0) / s, GROUND.cutRadiusArt + lw / 2);
    rt.erase(ring);
    ring.destroy();
    return rt;
  }

  /** 地面零碎：decal_px_ 开头的图平贴在地上（不排前后），随机翻转，避开腐蚀液。没有这类图就什么都不做 */
  private scatterDecals(): void {
    const ids = [...ART.keys()].filter((id) => id.startsWith(DECALS.prefix) && this.textures.exists(id));
    if (ids.length === 0) return;
    const rng = new Rng(DECALS.seed);
    const placed: { x: number; y: number }[] = [];
    const gap2 = DECALS.minGap * DECALS.minGap;
    const R = ARENA.radius * DECALS.outer;
    // 每种要撒几张，排成一个袋子，按顺序取
    const bag = ids.flatMap((id) => Array<string>(DECALS.counts[id] ?? DECALS.countEach).fill(id));
    for (let i = bag.length - 1; i > 0; i--) {
      const j = Math.floor(rng.next() * (i + 1));
      [bag[i], bag[j]] = [bag[j], bag[i]];
    }
    for (let tries = 0; placed.length < bag.length && tries < bag.length * 30; tries++) {
      const a = rng.range(0, TAU);
      const rr = R * Math.sqrt(rng.next());
      const x = snap(WORLD.cx + Math.cos(a) * rr);
      const y = snap(WORLD.cy + Math.sin(a) * rr);
      if (placed.some((p) => (p.x - x) ** 2 + (p.y - y) ** 2 < gap2)) continue;
      if (this.acid.some((p) => Math.hypot(p.x - x, p.y - y) < p.reach + DECALS.acidClear)) continue;
      const id = bag[placed.length];
      placed.push({ x, y });
      this.add.image(x, y, id).setOrigin(...originOf(id)).setScale(displayScale(this, id)).setFlip(rng.next() < 0.5, rng.next() < 0.5).setDepth(DECALS.depth);
    }
  }

  /** 场景道具：manifest 里 prop_px_ 开头的图，按固定种子散放在环带里，避开开局位置和出入口。只是装饰，不挡路 */
  private scatterProps(): void {
    this.propLights = [];
    this.breakProps = new BreakProps(this);
    this.blastLights = [];
    this.pickupSmall = PICKUPS.small.filter((id) => this.textures.exists(id));
    // 碎裂动画的图（<物件编号>_break）编号也是 prop_px_ 开头，不是拿来摆的
    const ids = [...ART.keys()].filter((id) => id.startsWith(PROPS.prefix) && !id.endsWith(PROPS.breakSuffix) && !PROPS.exclude.includes(id) && this.textures.exists(id));
    if (ids.length === 0) return;
    const rng = new Rng(PROPS.seed);
    const placed: { x: number; y: number }[] = [];
    const gap2 = PROPS.minGap * PROPS.minGap;
    const [r0, r1] = PROPS.ring;
    const want = this.forge ? Math.round(PROPS.count * FORGE.propsMul) : PROPS.count;
    for (let tries = 0; placed.length < want && tries < PROPS.count * 50; tries++) {
      let x: number;
      let y: number;
      if (this.forge) {
        // 锻造室：场内随机一块空地（离墙、传送带、铁砧远一点），避开开局位置
        const fp = this.forge.randomFloorPoint(rng, 160);
        if (!fp || Math.hypot(fp.x - this.kx, fp.y - this.ky) < PROPS.centerClear) continue;
        x = snap(fp.x);
        y = snap(fp.y);
      } else {
        const a = rng.range(0, TAU);
        const rr = ARENA.radius * Math.sqrt(rng.range(r0 * r0, r1 * r1));
        if (rr < PROPS.centerClear) continue;
        x = snap(WORLD.cx + Math.cos(a) * rr);
        y = snap(WORLD.cy + Math.sin(a) * rr);
      }
      if (placed.some((p) => (p.x - x) ** 2 + (p.y - y) ** 2 < gap2)) continue;
      if (this.acid.some((p) => Math.hypot(p.x - x, p.y - y) < p.reach + PROPS.acidClear)) continue;
      placed.push({ x, y });
      const id = ids[Math.floor(rng.next() * ids.length)];
      const flip = rng.next() < 0.5;
      const l = ART.get(id)?.light;
      // 物件自己管自己的灯：打碎了灯就灭（见 BreakProps.lights）
      this.breakProps.add(id, x, y, flip, l ? {
        x: x + (flip ? -l.x : l.x) * PIXEL.scale,
        y: y + l.y * PIXEL.scale,
        r: l.radius,
        color: parseInt(l.color.replace('#', ''), 16),
      } : null);
    }
  }

  private setCursor(mode: 'game' | 'menu'): void {
    if (this.cursorMode === mode) return;
    this.cursorMode = mode;
    setCursorMode(this, mode);
    // 游戏进行中把鼠标关在画面里（pointerLock.ts）；要点按钮的时候放开。虚拟指针从系统鼠标现在的位置接着走
    pointerLock.attach(this.game);
    const p = this.input.activePointer;
    pointerLock.setWanted(mode === 'game', { x: p.x, y: p.y });
  }

  /** 方向圈该有多大：零档蓄力 / 扫射时 = 射程，其余 = 这一档的普攻距离（0 档按 1 档算） */
  private ringTarget(): number {
    const Z = MODS.zero;
    if (this.drive.gear === 0 && (this.zeroCharging || (this.zeroFireT >= 0 && this.zeroFireT < Z.fireSec))) {
      return zeroRange(Z.range * this.stats.rangeMul, Math.max(0, this.zeroFireT), Z.fireSec, this.stats.zeroLv, Z.maxRangeMul);
    }
    return gearSpec(Math.max(1, this.drive.gear)).attack.radius * this.stats.rangeMul;
  }

  /** 爆炸那一下：圈撑到爆炸范围，再快速收回普攻距离（UI.steerRing.burstSec） */
  private ringBurstAt(radius: number): void {
    this.ringBurst = { r: radius, t: 0 };
  }

  /**
   * 方向圈（UI.steerRing，2026-11-26 Jacky 挑的样图 A）：骑士脚下一圈细的黄铜表盘，圈上一根发光表针指着鼠标 / 按键的方向。
   * 圈的大小跟着普攻距离走（零档射击撑到射程、爆炸时一下撑开再收回）；表针附近那段圈发光，表针一呼一吸、往地上打一盏小灯。
   * 画在光照上面那层（一格一格落在美术像素格上）
   */
  private drawSteerRing(g: Phaser.GameObjects.Graphics): void {
    const R = UI.steerRing;
    this.needleAt = null;
    if (this.intro || this.dying || this.away || !this.controls.enabled) return;
    const s = PIXEL.scale;
    const dt = this.realDt;
    const target = this.ringTarget();
    this.ringR = this.ringR <= 0 ? target : this.ringR + (target - this.ringR) * (1 - Math.exp(-R.ease * dt));
    let rad = this.ringR;
    if (this.ringBurst) {
      this.ringBurst.t += dt;
      const k = this.ringBurst.t / R.burstSec;
      if (k >= 1) this.ringBurst = null;
      else rad = this.ringBurst.r + (this.ringR - this.ringBurst.r) * (1 - (1 - k) ** 3);
    }
    const cx = snap(this.kx);
    const cy = snap(this.ky + R.offsetY);
    const want = this.controls.targetAngle(this.kx, this.ky);
    const ang = want ?? this.heading;
    const Z = MODS.zero;
    const zeroOn = this.drive.gear === 0 && (this.zeroCharging || (this.zeroFireT >= 0 && this.zeroFireT < Z.fireSec));
    const baseA = zeroOn ? R.zeroAlpha : R.ringAlpha;
    // 圈：一格一格画；离表针 glowDeg 度以内渐变成发光色、越近越亮，haloDeg 以内里外各多一圈淡光
    const n = Math.max(48, Math.ceil((Math.PI * 2 * rad) / s));
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      const off = Math.abs(wrapAngle(a - ang)) / DEG;
      const u = Math.cos(a);
      const v = Math.sin(a);
      const x = snap(cx + u * rad);
      const y = snap(cy + v * rad);
      if (off < R.glowDeg) {
        const k = (1 - off / R.glowDeg) ** 1.5;
        g.fillStyle(mixColor(R.ringColor, R.glowColor, k), baseA + (R.glowAlpha - baseA) * k).fillRect(x, y, s, s);
        if (off < R.haloDeg) {
          const h = R.haloAlpha * (1 - off / R.haloDeg);
          g.fillStyle(R.glowColor, h);
          g.fillRect(snap(cx + u * (rad - s)), snap(cy + v * (rad - s)), s, s);
          g.fillRect(snap(cx + u * (rad + s)), snap(cy + v * (rad + s)), s, s);
        }
      } else {
        g.fillStyle(R.ringColor, baseA).fillRect(x, y, s, s);
      }
    }
    for (let a = 0; a < 360; a += R.tickDeg) {
      const t = a * DEG;
      const off = Math.abs(wrapAngle(t - ang)) / DEG;
      const lit = off <= R.litDeg;
      const u = Math.cos(t);
      const v = Math.sin(t);
      const r0 = rad - R.tickLen * s;
      const r1 = rad + R.tickLen * s;
      g.lineStyle(s, lit ? R.litColor : R.ringColor, lit ? R.litAlpha * (1 - off / (R.litDeg * 1.5)) : R.tickAlpha);
      g.lineBetween(snap(cx + u * r0), snap(cy + v * r0), snap(cx + u * r1), snap(cy + v * r1));
    }
    // 表针：根部在圈上，往外伸；外层黄铜、里面橙热芯一呼一吸、尖上最亮；外面一圈光晕；根部一颗铆钉
    const pulse = 0.5 + 0.5 * Math.sin(this.elapsed * Math.PI * 2 * R.pulseHz);
    const u = Math.cos(ang);
    const v = Math.sin(ang);
    const px = -v;
    const py = u;
    const L = R.needleLen * s;
    const W = (R.needleWidth * s) / 2;
    const bx = cx + u * (rad - s);
    const by = cy + v * (rad - s);
    const tri = (len: number, w: number, back: number, color: number, alpha = 1): void => {
      g.fillStyle(color, alpha).fillTriangle(
        bx - u * back + px * w, by - v * back + py * w,
        bx - u * back - px * w, by - v * back - py * w,
        bx + u * len, by + v * len,
      );
    };
    tri(L + 2 * s, W + 2 * s, 2 * s, R.glowColor, R.needleHaloAlpha * (0.6 + 0.4 * pulse));
    tri(L, W, s, R.needleEdge);
    tri(L - 2 * s, W - s, 0, mixColor(R.needleCore, R.needleTip, pulse * 0.6));
    tri(L - 2 * s, W - 2 * s, -L * 0.45, R.needleTip);
    g.fillStyle(R.needleEdge, 1).fillCircle(snap(bx), snap(by), s * 1.6);
    g.fillStyle(R.rivet, 1).fillRect(snap(bx) - s / 2, snap(by) - s / 2, s, s);
    this.needleAt = { x: bx + u * L * 0.6, y: by + v * L * 0.6, k: 0.8 + 0.2 * pulse };
  }

  /**
   * 零档冷却圈（MODS.zero.cdRing；2026-11-27 Jacky：「在玩家脚下出现一圈虚线，中间画有换弹的表示，提醒玩家目前零档射击的冷却进度」）：
   * 骑士脚下往下一点的地上一圈虚线，冷却过去多少就点亮多少段（正上方起顺时针）；中间是换弹图标。
   * 冷却好了整圈白闪几下再消失；冷却中想进 0 档整圈闪红。一格一格落在美术像素格上
   */
  private drawZeroCooldown(g: Phaser.GameObjects.Graphics): void {
    const Z = MODS.zero;
    const C = Z.cdRing;
    const cd = this.drive.zeroCd;
    const show = (cd > 0 || this.zeroReadyT > 0) && !this.intro && !this.dying && !this.away;
    if (this.textures.exists(C.iconId)) {
      if (!this.zeroIcon) this.zeroIcon = this.add.image(0, 0, C.iconId).setScale(displayScale(this, C.iconId));
      this.zeroIcon.setVisible(false);
    }
    if (!show) return;
    const s = PIXEL.scale;
    const cx = snap(this.kx);
    const cy = snap(this.ky + C.dy);
    const p = cd > 0 ? 1 - cd / Z.cooldownSec : 1;
    const litN = Math.floor(p * C.dashes + 1e-6);
    const deny = this.zeroDenyT > 0 && Math.floor(this.zeroDenyT / 0.06) % 2 === 0;
    const blinkOn = this.zeroReadyT > 0 && Math.floor(this.zeroReadyT / C.blinkSec) % 2 === 0;
    if (this.zeroReadyT > 0 && !blinkOn) return;
    const rad = C.r * s;
    const seg = (Math.PI * 2) / C.dashes;
    const steps = Math.max(3, Math.ceil((seg * C.fill * rad) / s));
    for (let i = 0; i < C.dashes; i++) {
      const lit = i < litN;
      const color = deny ? C.denyColor : this.zeroReadyT > 0 ? C.ready : lit ? C.lit : C.dim;
      const alpha = deny || this.zeroReadyT > 0 || lit ? C.litAlpha : C.dimAlpha;
      g.fillStyle(color, alpha);
      const a0 = -Math.PI / 2 + i * seg + (seg * (1 - C.fill)) / 2;
      for (let k = 0; k <= steps; k++) {
        const a = a0 + (seg * C.fill * k) / steps;
        g.fillRect(snap(cx + Math.cos(a) * rad), snap(cy + Math.sin(a) * rad), s, s);
      }
    }
    if (this.zeroIcon) {
      this.zeroIcon.setPosition(cx, cy).setDepth(g.depth + 0.001).setVisible(true)
        .setTint(deny ? C.denyColor : 0xffffff).setAlpha(C.iconAlpha);
    }
  }

  /** 会动的影子：骑士、站在地上的怪（飞的、被炸到空中的不算）、立着的物件，按这一帧的灯投 */
  private renderCastShadows(L: Lighting): void {
    const CS = this.castShadows;
    if (!CS || !CS.enabled) return;
    const casters: Caster[] = [{ sprite: this.knight, x: this.kx, y: this.ky }];
    for (const e of this.active) {
      if (!e.active || e.hop > 1 || ENEMY_SHADOW.flying.includes(e.kind)) continue;
      casters.push({ sprite: e.sprite, x: e.x, y: e.y });
    }
    for (const p of this.breakProps.all) casters.push({ sprite: p.sprite });
    CS.render(L.frameLights, casters);
  }

  /** 这一帧的光源：骑士、热量、发光道具、出入口、地面预警、过热闪光 */
  private renderLights(realDt: number): void {
    const L = this.lighting;
    if (!L) return;
    const K = LIGHTING.knight;
    const SB = FEEL.shiftBeat;
    this.shiftDipT = Math.max(0, this.shiftDipT - realDt);
    const dip = 1 - SB.dip.amount * (this.shiftDipT / SB.dip.sec);
    // 骑士的灯：蛋形跟着朝向（前亮后暗），火把式一明一暗（LIGHTING.knight.dir / flicker）。
    // 2026-11-27 Jacky 全屏玩发现骑士的光「非常的辣眼睛」→ 骑士身上的几盏灯改成平滑渐变（K.smooth）：蛋形跟着朝向连续转，
    // 闪烁不再一档档跳（明暗、扩缩都往目标值平滑追，光心不抖）
    const fl = torchFlicker(this.elapsed, K.flicker);
    const s = PIXEL.scale;
    const soft = K.smooth ? { smooth: true } : undefined;
    if (K.smooth) {
      const f = Math.min(1, realDt * K.flickerFollow);
      this.lampK += (fl.k - this.lampK) * f;
      this.lampR += (fl.rStep - this.lampR) * f;
      L.add(this.kx, this.ky + K.offsetY, K.radius * (1 + this.lampR * K.radiusFlicker), K.color, K.intensity * dip * this.lampK, lightDirIndex(this.heading, K.dir.dirs), { smooth: true, angle: this.heading });
    } else {
      L.add(this.kx + fl.jx * s, this.ky + K.offsetY + fl.jy * s, K.radius + fl.rStep * LIGHTING.pixel.stepArt * s, K.color, K.intensity * dip * fl.k, lightDirIndex(this.heading, K.dir.dirs));
    }
    // 升档：多一盏热量色的灯，瞬间撑大再回落（档位越高越大）
    if (this.shiftPulseT > 0) {
      this.shiftPulseT = Math.max(0, this.shiftPulseT - realDt);
      const u = this.shiftPulseT / SB.pulse.sec;
      L.add(this.kx, this.ky + K.offsetY, K.radius * (1 + SB.pulse.radiusPerGear * this.drive.gear) * (0.7 + 0.3 * u), this.heatColor(), SB.pulse.intensity * u * u, undefined, soft);
    }
    const H = LIGHTING.heat;
    const heat = this.drive.heatFrac;
    L.add(this.kx, this.ky + H.offsetY, H.radiusMin + (H.radiusMax - H.radiusMin) * heat, this.heatColor(), H.intensityMin + (H.intensityMax - H.intensityMin) * heat, undefined, soft);
    if (this.flameLight > 0) {
      const F = FEEL.flame;
      L.add(this.kx - Math.cos(this.heading) * F.back, this.ky - Math.sin(this.heading) * F.back + F.lift, this.flameLight, this.heatColor(), F.lightIntensity, undefined, soft);
    }
    // 火带自己照亮地面（它画在光照图下面，不打灯的话离骑士远的那一段是暗的）
    const TL = FEEL.trail.light;
    if (this.drive.gear >= TL.fromGear) {
      const tr = TL.base + TL.perGear * this.drive.gear;
      this.trailFx.lights(this.elapsed, (x, y, k) => L.add(x, y, tr, COLORS.heat0, TL.intensity * k, undefined, soft));
    }
    for (const p of this.propLights) L.add(p.x, p.y, p.r, p.color);
    this.forge?.lights((x, y, r, c, k) => L.add(x, y, r, c, k));
    for (const p of this.breakProps.lights()) L.add(p.x, p.y, p.r, p.color);
    // 烧着的地自己发光，一跳一跳地闪
    const FL = FEEL.groundFire.light;
    for (const h of this.hazards) {
      if (h.kind !== 'burn') continue;
      const k = Math.min(1, h.t / FEEL.groundFire.fadeSec);
      const flick = 0.85 + 0.15 * Math.sin(this.elapsed * 23 + h.x);
      L.add(h.x, h.y, h.r * FL.radiusMul, COLORS.heat1, FL.intensity * k * flick);
    }
    // 爆炸的闪光
    const EX = BREAK.explosion;
    for (let i = this.blastLights.length - 1; i >= 0; i--) {
      const b = this.blastLights[i];
      b.t -= realDt;
      if (b.t <= 0) {
        this.blastLights.splice(i, 1);
        continue;
      }
      const k = b.t / EX.lightSec;
      L.add(b.x, b.y, EX.radius * (1.2 + 0.6 * k), COLORS.heat1, k);
    }
    const GI = WALL_GEARS.idle;
    for (const a of this.gearAxles) L.add(a.x, a.y, GI.radius, GI.color, GI.intensity);
    const GL = WALL_GEARS.light;
    for (const g of this.gearSpots) L.add(g.x, g.y, GL.radius, GL.color, GL.intensity + (GL.flash - GL.intensity) * (g.flash / GL.flashSec));
    const A = ACID_LOOK.light;
    for (let i = 0; i < this.acid.length; i++) {
      const p = this.acid[i];
      L.add(p.x, p.y, p.reach * A.radiusMul, COLORS.toxic, A.intensity * (1 + A.flicker * Math.sin(this.elapsed * TAU * A.flickerHz + i * 1.7)));
    }
    for (const p of this.rimLights) L.add(p.x, p.y, LIGHTING.rim.radius, LIGHTING.rim.color, LIGHTING.rim.intensity);
    for (const h of this.hazards) {
      if (h.kind === 'shell') L.add(h.x, h.y, h.r * LIGHTING.shell.radiusMul, COLORS.danger, LIGHTING.shell.intensity * FEEL.telegraph.lightMul * (1 - h.t / h.life));
      else L.add(h.x, h.y, h.r * LIGHTING.burn.radiusMul, COLORS.heat1, LIGHTING.burn.intensity);
    }
    if (this.overheatFlashT > 0) {
      this.overheatFlashT -= realDt;
      const O = LIGHTING.overheat;
      L.add(this.kx, this.ky, O.radius, COLORS.heat2, O.intensity * Math.max(0, this.overheatFlashT / O.sec));
    }
    // 方向圈的表针往地上打一盏小灯（UI.steerRing.light）
    if (this.needleAt) {
      const NL = UI.steerRing.light;
      L.add(this.needleAt.x, this.needleAt.y, NL.radius, NL.color, NL.intensity * this.needleAt.k);
    }
    // 粒子和发光特效自己照亮周围（LIGHTING.particles，2026-11-26 像素光第一步）：火星、齿轮火花、绿烟、刀光、升档火、爆炸、余烬
    const PL = LIGHTING.particles;
    const addLight = (x: number, y: number, r: number, c: number, a: number): void => L.add(x, y, r, c, a);
    this.feel.particleLights(addLight);
    this.rasterFx.lights(addLight, PL.raster);
    for (const f of this.fx) {
      if (f.kind !== 'smear' || f.tone < 0) continue;
      const tones = FEEL.slash.tones[Math.min(FEEL.slash.tones.length - 1, Math.max(0, f.tone))];
      const k = Math.max(0, f.t / f.life);
      L.add(f.x + Math.cos(f.dir) * f.r * PL.slash.along, f.y + Math.sin(f.dir) * f.r * PL.slash.along, f.r * PL.slash.radiusMul, tones[Math.min(tones.length - 1, 2)], PL.slash.intensity * k);
    }
    L.render();
    this.renderCastShadows(L);
    // 雾按这一帧的光染色（改版后）
    this.atmosphere.colorize();
  }

  /**
   * 像素墙段（沿圆周排），转到切线方向、墙面朝场内（2026-11-27 去掉了出入口和拱门），
   * 画进同一张半分辨率图层（1 格 = 1 个美术像素），所以转过的图也落在像素格上。只画一次。
   * 直的墙段直接平铺会在弧上变成断开的台阶，所以要转。
   */
  private placeWallSprites(): void {
    const { cx, cy } = WORLD;
    const R = ARENA.radius;
    const T = ARENA.wallThickness;
    const blocks = WALL.useBlocks && this.textures.exists(WALL.blockId) && !this.hasCopingFloor();
    if (!blocks) return;
    const s = PIXEL.scale;
    const segW = ART.get(WALL.blockId)?.frameWidth ?? 32;
    const ext = R + T + segW * s * 2;
    const left = Math.floor((cx - ext) / s) * s;
    const top = Math.floor((cy - ext) / s) * s;
    const rt = this.add.renderTexture(left, top, even((ext * 2) / s + 1), even((ext * 2) / s + 1))
      .setOrigin(0)
      .setScale(s)
      .setDepth(DEPTH.actors - WALL.depthBelowActors);
    const footR = (R + T * WALL.footFrac) / s;
    const ox = (cx - left) / s;
    const oy = (cy - top) / s;
    rt.beginDraw();
    if (blocks) {
      const frames = Math.max(1, this.textures.get(WALL.blockId).frameTotal - 1);
      // 步长比段宽少 1 格，弧上相邻两段稍微叠一点，不留缝
      const step = (segW - 1) / footR;
      const rng = new Rng(WALL.seed);
      const high = this.hasHighWall() ? HIGH_WALL.spanDeg * DEG : -1;
      for (let a = 0; a < TAU; a += step) {
        if (Math.abs(wrapAngle(a + Math.PI / 2)) < high) continue;
        rt.stamp(WALL.blockId, Math.floor(rng.next() * frames), ox + Math.cos(a) * footR, oy + Math.sin(a) * footR, {
          rotation: a + Math.PI / 2,
          originX: 0.5,
          originY: 1,
          skipBatch: true,
        });
      }
    }
    rt.endDraw();
  }

  private hasHighWall(): boolean {
    return this.textures.exists(HIGH_WALL.fullId) || this.textures.exists(HIGH_WALL.faceId);
  }

  /** 地面里画了一整圈压顶石（整张地面那版）：不再摆矮墙、不画几何墙和出入口外的通道 */
  private hasCopingFloor(): boolean {
    return this.textures.exists(GROUND.fullId);
  }

  private hasFullWall(): boolean {
    return this.textures.exists(HIGH_WALL.fullId);
  }

  /**
   * 整条北墙：第 x 列放在墙脚圆弧上弧长 x − fullCenterCol 的地方，竖直不转、底边贴着圆（按美术像素取整，往两边一列列往下错开），
   * 画进一张美术分辨率的贴图；画在所有站着的东西下面。
   */
  private bakeFullWall(): void {
    const id = HIGH_WALL.fullId;
    const s = PIXEL.scale;
    const tex = this.textures.get(id);
    const img = tex.getSourceImage();
    const W = img.width;
    const H = img.height;
    const R = HIGH_WALL.fullArcRadiusArt;
    const c0 = HIGH_WALL.fullCenterCol;
    if (!tex.has('col0')) for (let x = 0; x < W; x++) tex.add(`col${x}`, 0, x, 0, 1, H);
    const ax = WORLD.cx / s;
    const ay = WORLD.cy / s;
    const thMax = Math.max(c0, W - 1 - c0) / R;
    const left = Math.floor(ax - R * Math.sin(thMax)) - 2;
    const right = Math.ceil(ax + R * Math.sin(thMax)) + 2;
    const top = Math.floor(ay - R - H) - 2;
    const bottom = Math.ceil(ay - R * Math.cos(thMax)) + 2;
    const rt = this.add.renderTexture(left * s, top * s, even(right - left), even(bottom - top))
      .setOrigin(0)
      .setScale(s)
      .setDepth(DEPTH.actors - WALL.depthBelowActors);
    rt.beginDraw();
    // 世界里每一列（美术像素，相对场地圆心）取墙图的第 round(R·asin(x/R)) + c0 列（墙图按弧长展开）：两侧的砖自然变窄，像正面看一面弯墙
    const xMax = Math.floor(R * Math.sin(thMax));
    for (let wx = -xMax; wx <= xMax; wx++) {
      const col = Math.round(R * Math.asin(Phaser.Math.Clamp(wx / R, -1, 1))) + c0;
      if (col < 0 || col >= W) continue;
      const px = Math.round(ax + wx) - left;
      const foot = Math.round(ay - Math.sqrt(R * R - wx * wx)) - top;
      rt.stamp(id, `col${col}`, px, foot, { originX: 0, originY: 1, skipBatch: true });
    }
    rt.endDraw();
  }

  /** 按权重挑一帧（权重表比帧少时，多出来的帧权重 1） */
  private pickWeighted(rng: Rng, n: number, weights: readonly number[]): number {
    const w = (i: number) => weights[i] ?? 1;
    let total = 0;
    for (let i = 0; i < n; i++) total += w(i);
    let r = rng.next() * total;
    for (let i = 0; i < n; i++) {
      r -= w(i);
      if (r < 0) return i;
    }
    return n - 1;
  }

  /** 北边墙后的后墙砖：平铺成一张美术分辨率的贴图，再把墙脚往上 hideAbove 以下擦掉（底边藏在高墙后面） */
  private placeBackWall(): void {
    const B = BACK_WALL;
    // 整条墙一直通到镜头顶上，不需要后墙砖
    if (!this.hasHighWall() || this.hasFullWall() || !this.textures.exists(B.id)) return;
    const s = PIXEL.scale;
    const { cx, cy } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const xMax = rf * Math.sin(HIGH_WALL.spanDeg * DEG);
    const tw = ART.get(B.id)?.frameWidth ?? 44;
    const th = ART.get(B.id)?.frameHeight ?? 36;
    const left = Math.floor((cx - xMax) / s) * s;
    const top = Math.floor((cy - rf - B.height) / s) * s;
    const bottom = this.wallFootY(cx - xMax);
    const w = even((cx + xMax - left) / s);
    const h = even((bottom - top) / s);
    const rt = this.add.renderTexture(left, top, w, h).setOrigin(0).setScale(s).setDepth(ysort(cy - rf) - 0.02);
    rt.beginDraw();
    for (let y = 0; y < h; y += th) for (let x = 0; x < w; x += tw) rt.stamp(B.id, 0, x, y, { originX: 0, originY: 0, skipBatch: true });
    rt.endDraw();
    // 墙脚往上 hideAbove 以下擦掉：后墙砖的底边始终藏在高墙后面
    const g = this.make.graphics({ x: 0, y: 0 }, false);
    const pts: Phaser.Math.Vector2[] = [];
    for (let x = 0; x <= w; x += 4) pts.push(new Phaser.Math.Vector2(x, (this.wallFootY(left + x * s) - B.hideAbove - top) / s));
    pts.push(new Phaser.Math.Vector2(w, h + 2), new Phaser.Math.Vector2(0, h + 2));
    g.fillStyle(0xffffff, 1).fillPoints(pts, true);
    rt.erase(g);
    g.destroy();
  }

  /**
   * 天花板上的东西（水管等，manifest 里 ceil_px_ 开头的图）：北边几根固定的，加整个场地上空按固定种子撒的；
   * 都按视差跟镜头走（位置每帧在 updateCeiling 里算），漏液点记成屏幕偏移。
   */
  private placeCeiling(): void {
    this.ceilPipes = [];
    this.drops = [];
    this.splashes = [];
    const C = CEILING;
    if (!C.enabled) return;
    const ids = [...ART.keys()].filter((id) => id.startsWith('ceil_px_') && this.textures.exists(id));
    if (ids.length === 0) return;
    const s = PIXEL.scale;
    const add = (fx: number, fy: number, id: string, flip: boolean) => {
      const sprite = this.add.image(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(this, id)).setFlipX(flip).setTint(C.tint).setScrollFactor(0).setDepth(C.depth);
      const leaks = (ART.get(id)?.drips ?? []).map((d) => ({ ox: (flip ? -d.x : d.x) * s, oy: d.y * s, t: Phaser.Math.FloatBetween(...C.drip.everySec) }));
      this.ceilPipes.push({ fx, fy, sprite, leaks });
    };
    const main = this.textures.exists(C.id) ? C.id : ids[0];
    for (const p of C.pipes) {
      const a = p.deg * DEG;
      const r = ARENA.radius - p.inset;
      add(WORLD.cx + Math.cos(a) * r, WORLD.cy + Math.sin(a) * r, main, p.flip);
    }
    // 整个场地上空摆几排：同一种直件首尾相接（像从屏幕外伸进来），排尾压个弯管或三通，横梁下挂铁链或电缆
    const RU = C.runs;
    const has = (id: string) => this.textures.exists(id);
    const straight = RU.straight.filter(has);
    if (straight.length === 0) return;
    const accents = RU.accents.filter(has);
    const hangs = RU.beamHang.filter(has);
    const wOf = (id: string) => (ART.get(id)?.frameWidth ?? this.textures.get(id).getSourceImage().width) * s;
    const hOf = (id: string) => (ART.get(id)?.frameHeight ?? this.textures.get(id).getSourceImage().height) * s;
    const rng = new Rng(RU.seed);
    const placed = this.ceilPipes.map((p) => ({ x: p.fx, y: p.fy }));
    for (let tries = 0, n = 0; n < RU.count && tries < RU.count * 40; tries++) {
      const a = rng.range(0, TAU);
      const rr = ARENA.radius * Math.sqrt(rng.range(RU.ring[0] ** 2, RU.ring[1] ** 2));
      const x0 = WORLD.cx + Math.cos(a) * rr;
      const y0 = WORLD.cy + Math.sin(a) * rr;
      if (placed.some((q) => Math.abs(q.y - y0) < RU.minGap * 0.4 && Math.abs(q.x - x0) < RU.minGap)) continue;
      placed.push({ x: x0, y: y0 });
      n++;
      const id = straight[Math.floor(rng.next() * straight.length)];
      const segs = Math.floor(rng.range(RU.lengths[0], RU.lengths[1] + 1));
      const w = wOf(id);
      // 整排以 (x0, y0) 为中心，一节接一节，左右翻转错开，接缝不那么整齐
      const start = x0 - ((segs - 1) * w) / 2;
      for (let i = 0; i < segs; i++) add(start + i * w, y0, id, rng.next() < 0.5);
      const end = start + (segs - 1) * w + w / 2;
      if (accents.length > 0 && rng.next() < RU.accentChance) {
        const ac = accents[Math.floor(rng.next() * accents.length)];
        add(end + wOf(ac) * 0.2, y0, ac, false);
      }
      if (id === 'ceil_px_beam' && hangs.length > 0 && rng.next() < RU.beamHangChance) {
        const hg = hangs[Math.floor(rng.next() * hangs.length)];
        const hx = start + Math.floor(rng.next() * segs) * w + rng.range(-w * 0.3, w * 0.3);
        // 挂在横梁下面：在天花板那一层往下挪（横梁半高 + 挂件半高）
        add(hx, y0 + (hOf(id) + hOf(hg)) / 2, hg, rng.next() < 0.5);
      }
    }
  }

  /** 这根水管现在在屏幕上的位置（按美术像素取整）：挂在 F 上空 heightPx，离镜头中心的距离放大 parallax 倍 */
  private ceilScreen(fx: number, fy: number): { x: number; y: number } {
    const cam = this.cameras.main;
    const k = CEILING.parallax;
    const ccx = cam.scrollX + cam.width / 2;
    const ccy = cam.scrollY + cam.height / 2;
    return { x: snap(k * (fx - ccx) + cam.width / 2), y: snap(k * (fy - CEILING.heightPx - ccy) + cam.height / 2) };
  }

  /** 每帧镜头定下来之后：挪水管、滴液、落地溅开（液滴和小圈画在特效层，落在美术像素格上） */
  private updateCeiling(dt: number): void {
    if (this.ceilPipes.length === 0) return;
    const C = CEILING;
    const cam = this.cameras.main;
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    const F = C.fade;
    const kxs = this.kx - cam.scrollX;
    const kys = this.ky - 40 - cam.scrollY;
    this.ceilPipes.forEach((p, i) => {
      const sp = this.ceilScreen(p.fx, p.fy);
      p.sprite.setPosition(sp.x, sp.y);
      // 挡在骑士头上时变淡（骑士到水管矩形的距离）
      const b = p.sprite.getBounds();
      const dx = Math.max(b.x - kxs, 0, kxs - b.right);
      const dy = Math.max(b.y - kys, 0, kys - b.bottom);
      p.sprite.setAlpha(F.minAlpha + (1 - F.minAlpha) * Phaser.Math.Clamp(Math.hypot(dx, dy) / F.fadeDist, 0, 1));
      if ((p.fx - this.kx) ** 2 + (p.fy - this.ky) ** 2 > near2) return;
      p.leaks.forEach((l, j) => {
        l.t -= dt;
        if (l.t > 0) return;
        l.t = Phaser.Math.FloatBetween(...C.drip.everySec);
        // 落点：漏液点正下方的那块地（F 加上漏液点的水平偏移），不是屏幕上水管正下方
        this.drops.push({ pipe: i, leak: j, tx: p.fx + l.ox, ty: p.fy + l.oy * 0.2, t: 0 });
      });
    });
    const g = this.fxG;
    for (let i = this.drops.length - 1; i >= 0; i--) {
      const d = this.drops[i];
      d.t += dt;
      const u = Math.min(1, d.t / C.drip.fallSec);
      const p = this.ceilPipes[d.pipe];
      const l = p.leaks[d.leak];
      const sp = this.ceilScreen(p.fx, p.fy);
      // 起点：漏液点此刻在屏幕上的位置换成世界坐标；越往下越快地收向落点
      const sx = sp.x + l.ox + cam.scrollX;
      const sy = sp.y + l.oy + cam.scrollY;
      const e = u * u;
      const x = sx + (d.tx - sx) * e;
      const y = sy + (d.ty - sy) * e;
      g.fillStyle(C.drip.color, 1).fillRect(snap(x), snap(y), C.drip.w, C.drip.h);
      if (u >= 1) {
        this.splashes.push({ x: d.tx, y: d.ty, t: 0 });
        this.drops.splice(i, 1);
      }
    }
    for (let i = this.splashes.length - 1; i >= 0; i--) {
      const sp = this.splashes[i];
      sp.t += dt;
      const u = sp.t / C.drip.splashLife;
      if (u >= 1) {
        this.splashes.splice(i, 1);
        continue;
      }
      const r = C.drip.splashR * (0.3 + 0.7 * u);
      g.lineStyle(2, C.drip.color, 0.9 * (1 - u)).strokeEllipse(sp.x, sp.y, r * 2, r);
    }
  }

  /** 沿场地边缘摆暗光（北边高墙范围内不摆） */
  private placeRimLights(): void {
    this.rimLights = [];
    const R = LIGHTING.rim;
    if (!R.enabled) return;
    const span = this.hasHighWall() ? HIGH_WALL.spanDeg * DEG : -1;
    for (let deg = 0; deg < 360; deg += R.everyDeg) {
      const a = deg * DEG;
      if (Math.abs(wrapAngle(a + Math.PI / 2)) < span) continue;
      const r = ARENA.radius - R.inset;
      this.rimLights.push({ x: WORLD.cx + Math.cos(a) * r, y: WORLD.cy + Math.sin(a) * r });
    }
  }

  /** 骑士靠近北墙时镜头往上抬多少（屏幕像素），让墙和墙后机械进画面 */
  private cameraLift(): number {
    // 锻造室：离头顶上最近那面北墙越近镜头抬得越高，看得到墙后面的机器
    if (this.forge) {
      const F = FORGE.cameraLift;
      return F.max * Phaser.Math.Clamp(1 - this.forge.northWallDist(this.kx, this.ky) / F.range, 0, 1);
    }
    if (!this.hasHighWall()) return 0;
    const C = HIGH_WALL.cameraLift;
    const d = this.ky - this.wallFootY(this.kx);
    // 只在高墙那一段抬；走到两侧（矮墙）逐渐放平
    const xMax = (ARENA.radius + HIGH_WALL.footOut) * Math.sin(HIGH_WALL.spanDeg * DEG);
    const side = Phaser.Math.Clamp((xMax - Math.abs(this.kx - WORLD.cx)) / 250, 0, 1);
    return C.max * Phaser.Math.Clamp(1 - d / C.range, 0, 1) * side;
  }

  /** 北半圈墙脚（墙段底边）在 x 处的 y */
  private wallFootY(x: number): number {
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const dx = Math.min(Math.abs(x - WORLD.cx), rf);
    return WORLD.cy - Math.sqrt(rf * rf - dx * dx);
  }

  /**
   * 北半圈高墙：墙段竖直摆、底边贴着圆（台阶式错开），按脚底排前后。
   * 2026-11-27 去掉了墙上的下水道出口和地上的下水道口（Jacky：「下水道在游戏中融合的极其的差劲」）。
   */
  private placeHighWall(): void {
    if (!this.hasHighWall()) return;
    if (this.hasFullWall()) {
      this.bakeFullWall();
      return;
    }
    const s = PIXEL.scale;
    const { cx } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const segW = (ART.get(HIGH_WALL.faceId)?.frameWidth ?? 34) * s;
    const variants = Math.max(1, this.textures.get(HIGH_WALL.faceId).frameTotal - 1);
    const rng = new Rng(WALL.seed + 1);
    const xMax = rf * Math.sin(HIGH_WALL.spanDeg * DEG);
    const xs: number[] = [0];
    // 从中间往两边：段距 = 段宽，太陡时缩小，让相邻两段的高度差不超过 maxStep
    for (const dir of [-1, 1]) {
      let x = 0;
      while (Math.abs(x) < xMax) {
        const slope = Math.abs(x) / Math.sqrt(Math.max(1, rf * rf - x * x));
        const dx = Math.max(s * 4, Math.min(segW, HIGH_WALL.maxStep / Math.max(slope, 1e-3)));
        x += dir * dx;
        if (Math.abs(x) <= xMax) xs.push(x);
      }
    }
    for (const ox of xs) {
      const x = snap(cx + ox);
      const y = snap(this.wallFootY(x));
      const frame = variants > 1 ? this.pickWeighted(rng, variants, HIGH_WALL.frameWeights) : undefined;
      this.add.image(x, y, HIGH_WALL.faceId, frame).setOrigin(...originOf(HIGH_WALL.faceId)).setScale(displayScale(this, HIGH_WALL.faceId)).setDepth(ysort(y));
    }
  }

  /**
   * 墙后的大机械（北半圈，左右两组镜像）：大齿轮和中齿轮咬在一起（中齿轮倒着转、按半径比转得快），旁边摆竖管、铁链、机箱、活塞、弯管。
   * 都画在墙后面（被墙挡住下半截）。记下咬合点，给火花、响声、灯用。没有高墙或没有齿轮图就不摆。
   */
  private placeGears(): void {
    this.gearSpots = [];
    this.gearAxles = [];
    const M = MACHINERY;
    // 整条墙那版：墙后机械不要了，齿轮砌进墙里
    if (this.hasFullWall()) {
      this.placeWallGears();
      return;
    }
    if (!this.hasHighWall()) return;
    const s = PIXEL.scale;
    const { cx } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const wallH = (ART.get(HIGH_WALL.faceId)?.frameHeight ?? 62) * s;
    const top = (x: number) => this.wallFootY(x) - wallH;
    // 比任何一段墙都靠后
    const depth = ysort(WORLD.cy - rf) - 0.01;
    const revPerSec = (id: string) => {
      const a = ART.get(id);
      return (a?.fps ?? 10) / Math.max(1, a?.frames ?? 1);
    };
    for (const side of [-1, 1]) {
      for (const it of M.statics) {
        if (!this.textures.exists(it.id)) continue;
        const x = snap(cx + side * it.x);
        this.add.image(x, snap(top(x) + it.dy), it.id).setOrigin(...originOf(it.id)).setScale(displayScale(this, it.id)).setFlipX(side > 0).setDepth(depth);
      }
      if (!this.textures.exists(M.hugeId)) continue;
      const hx = snap(cx + side * M.huge.x);
      const hy = snap(top(hx) + M.huge.dy);
      const huge = this.add.sprite(hx, hy, M.hugeId).setOrigin(...originOf(M.hugeId)).setScale(displayScale(this, M.hugeId)).setDepth(depth);
      if (this.anims.exists(`${M.hugeId}:loop`)) huge.play(`${M.hugeId}:loop`);
      let mx = hx;
      let my = hy;
      if (this.textures.exists(M.midId)) {
        // 中齿轮在靠里那侧（朝顶上出入口），轴心同高，齿咬进去 meshArt
        const inward = -side;
        const d = (M.hugeR + M.midR - M.meshArt) * s;
        // 中齿轮靠里，那里墙更高：底边不能露到墙脚下面，必要时沿咬合圆往上挪（轴心距离不变，齿照样咬着）
        const maxY = this.wallFootY(hx + inward * d) - M.midR * s - 6;
        const dy = Phaser.Math.Clamp(maxY - hy, -d * 0.8, 0);
        const dx = Math.sqrt(d * d - dy * dy);
        const midX = snap(hx + inward * dx);
        const midY = snap(hy + dy);
        const mid = this.add.sprite(midX, midY, M.midId).setOrigin(...originOf(M.midId)).setScale(displayScale(this, M.midId)).setDepth(depth + 1e-4);
        if (this.anims.exists(`${M.midId}:loop`)) {
          mid.playReverse(`${M.midId}:loop`);
          // 齿咬在一起：线速度一样，角速度按半径反比
          mid.anims.timeScale = (revPerSec(M.hugeId) * (M.hugeR / M.midR)) / revPerSec(M.midId);
        }
        const len = Math.hypot(midX - hx, midY - hy) || 1;
        mx = hx + ((midX - hx) / len) * M.hugeR * s;
        my = hy + ((midY - hy) / len) * M.hugeR * s;
      }
      this.gearSpots.push({ x: mx, y: my, t: Phaser.Math.FloatBetween(...WALL_GEARS.sparkEverySec), flash: 0 });
    }
  }

  /**
   * 砌进墙里的齿轮：每组 床（拱石 + 齿槽）→ 大齿轮 → 中齿轮（倒着播，齿咬合），都竖直贴在墙上，画在墙上面、站着的东西下面。
   * 记下咬合点（两轴连线上、离大齿轮轴心 gearSparkArt），给火花、响声、灯用。
   */
  private placeWallGears(): void {
    const H = HIGH_WALL;
    this.gearAxles = [];
    if (!this.textures.exists(H.gearBigId)) return;
    const s = PIXEL.scale;
    const R = H.fullArcRadiusArt;
    const wallDepth = DEPTH.actors - WALL.depthBelowActors;
    for (const g of H.gearGroups) {
      const ax = WORLD.cx + R * Math.sin(g.s / R) * s;
      const ay = WORLD.cy + (-R * Math.cos(g.s / R) - H.gearLiftArt) * s;
      const x = snap(ax);
      const y = snap(ay);
      const bed = ART.get(g.bed);
      if (this.textures.exists(g.bed)) this.add.image(x, y, g.bed).setOrigin(...originOf(g.bed)).setScale(displayScale(this, g.bed)).setDepth(wallDepth + 0.01);
      this.gearAxles.push({ x, y });
      const big = this.add.sprite(x, y, H.gearBigId).setOrigin(...originOf(H.gearBigId)).setScale(displayScale(this, H.gearBigId)).setDepth(wallDepth + 0.02);
      if (this.anims.exists(`${H.gearBigId}:loop`)) big.play(`${H.gearBigId}:loop`);
      const mg = bed?.midGear ?? { x: g.s < 0 ? -96 : 96, y: -70 };
      const mx = snap(x + mg.x * s);
      const my = snap(y + mg.y * s);
      if (this.textures.exists(H.gearMidId)) {
        const mid = this.add.sprite(mx, my, H.gearMidId).setOrigin(...originOf(H.gearMidId)).setScale(displayScale(this, H.gearMidId)).setDepth(wallDepth + 0.02);
        if (this.anims.exists(`${H.gearMidId}:loop`)) mid.playReverse(`${H.gearMidId}:loop`);
      }
      const len = Math.hypot(mx - x, my - y) || 1;
      this.gearSpots.push({
        x: x + ((mx - x) / len) * H.gearSparkArt * s,
        y: y + ((my - y) / len) * H.gearSparkArt * s,
        t: Phaser.Math.FloatBetween(...WALL_GEARS.sparkEverySec),
        flash: 0,
      });
    }
  }

  /** 齿轮咬合处时不时崩火花、响一声（离骑士近才有声音和轻微震屏） */
  private updateGears(dt: number): void {
    const G = WALL_GEARS;
    for (const g of this.gearSpots) {
      g.flash = Math.max(0, g.flash - dt);
      g.t -= dt;
      if (g.t > 0) continue;
      g.t = Phaser.Math.FloatBetween(...G.sparkEverySec);
      g.flash = G.light.flashSec;
      this.feel.gearSparks(g.x, g.y, Phaser.Math.Between(...G.sparkCount));
      const d = Math.hypot(g.x - this.kx, g.y - this.ky);
      if (d < G.hearDistance) {
        this.audio.sfx('sfx_gear_clank', { volume: Phaser.Math.Clamp(1 - d / G.hearDistance, 0.2, 1) });
        this.feel.trauma(G.clankTrauma * (1 - d / G.hearDistance));
      }
    }
  }

  /** 圆形围墙（灰盒：几何图形；有地面压顶石或像素墙段时不画）。2026-11-27 去掉了出入口 */
  private drawWalls(wall: Phaser.GameObjects.Graphics): void {
    // 压顶石已经画在地面里，外面全黑
    if (this.hasCopingFloor()) return;
    if (WALL.useBlocks && this.textures.exists(WALL.blockId)) return;
    const { cx, cy } = WORLD;
    const R = ARENA.radius;
    const T = ARENA.wallThickness;
    wall.lineStyle(T + 8, COLORS.outline, 1).strokeCircle(cx, cy, R + T / 2);
    wall.lineStyle(T, 0x6a6452, 1).strokeCircle(cx, cy, R + T / 2);
    wall.lineStyle(6, 0x8a8370, 1).strokeCircle(cx, cy, R + 6);
  }

  /** 虚线圈（预警用，画在半分辨率图层上，段落在美术像素格上） */
  private dashedCircle(g: Phaser.GameObjects.Graphics, x: number, y: number, r: number, color: number, alpha: number): void {
    const T = FEEL.telegraph;
    const n = Math.max(6, Math.round((TAU * r) / (T.dash + T.gap)));
    const seg = TAU / n;
    const on = seg * (T.dash / (T.dash + T.gap));
    g.lineStyle(T.width, color, alpha);
    for (let i = 0; i < n; i++) {
      g.beginPath();
      g.arc(x, y, r, i * seg, i * seg + on, false);
      g.strokePath();
    }
  }

  /** 虚线箭头：从 (x, y) 朝 dir 画 len 长，末端一个实心箭头。wide = 线宽倍数（BOSS 用 2） */
  private dashedArrow(g: Phaser.GameObjects.Graphics, x: number, y: number, dir: number, len: number, color: number, alpha: number, wide = 1): void {
    const T = FEEL.telegraph;
    const cx = Math.cos(dir);
    const cy = Math.sin(dir);
    const head = T.arrowHead * wide;
    g.lineStyle(T.width * wide, color, alpha);
    for (let d = 0; d < len - head; d += T.dash + T.gap) {
      const d1 = Math.min(d + T.dash, len - head);
      g.lineBetween(x + cx * d, y + cy * d, x + cx * d1, y + cy * d1);
    }
    const tx = x + cx * len;
    const ty = y + cy * len;
    const bx = tx - cx * head;
    const by = ty - cy * head;
    g.fillStyle(color, alpha).fillTriangle(tx, ty, bx - cy * head * 0.6, by + cx * head * 0.6, bx + cy * head * 0.6, by - cx * head * 0.6);
  }

  private sector(g: Phaser.GameObjects.Graphics, x: number, y: number, dir: number, r: number, half: number, color: number, alpha: number): void {
    g.fillStyle(color, alpha);
    g.slice(x, y, r, dir - half, dir + half, false);
    g.fillPath();
    g.lineStyle(3, color, Math.min(1, alpha * 1.6));
    g.strokePath();
  }

  /** HUD 用：BOSS 当前血量比例 */
  /** 按住 Shift 蓄力的进度 0–1（已经是最高档或锁档时为 0）。给左下角的档位表用 */
  get shiftHold(): number {
    return this.holdForFlames();
  }

  get bossFrac(): number | null {
    if (this.serpent && this.serpentHead) {
      const parts = [this.serpentHead, ...this.serpentSegs];
      const max = parts.reduce((n, e) => n + e.maxHp, 0);
      const hp = parts.reduce((n, e) => n + (e.active ? Math.max(0, e.hp) : 0), 0);
      return max > 0 ? hp / max : 0;
    }
    return this.boss && this.boss.e.active ? Math.max(0, this.boss.e.hp / this.boss.e.maxHp) : null;
  }

  /** BOSS 血条：名字；巨蛇还给每一节一格（true = 还在），最后一格是蛇头（头能打了才算亮） */
  get bossInfo(): { name: string; cells: { alive: boolean; head: boolean; open: boolean }[] | null } | null {
    if (this.serpent && this.serpentHead) {
      const cells = this.serpentSegs.map((e) => ({ alive: e.active, head: false, open: true }));
      cells.push({ alive: this.serpentHead.active, head: true, open: !this.serpentHead.invuln });
      return { name: 'SLUDGE SERPENT', cells };
    }
    if (this.boss && this.boss.e.active) return { name: 'MALVEX', cells: null };
    return null;
  }

  // ———————————————————————————— 第一关 BOSS：污泥巨蛇 ————————————————————————————

  /** 这一层的 BOSS 是哪个（MAP.bosses；调试开的局没有层 = 机械狂人） */
  private floorBoss(): string {
    const f = this.stage?.floor;
    return f !== undefined ? MAP.bosses[f] ?? 'malvex' : 'malvex';
  }

  /** 时间到：地面先震 SERPENT.rumbleSec 秒（洞口预警圈），再钻出来。洞在骑士前面 holeDy 处（不在脚下），夹在场地里 */
  private startSerpent(): void {
    const S = SERPENT;
    let hx = this.kx + Math.cos(this.heading) * S.holeDy;
    let hy = this.ky + Math.sin(this.heading) * S.holeDy;
    const c = this.arena.clamp(hx, hy, 400);
    hx = c.x;
    hy = c.y;
    this.serpentRumble = { t: S.rumbleSec, x: hx, y: hy, dustT: 0 };
    this.sfxOr('sfx_serpent_rumble', 'sfx_boss_intro', { volume: 0.9 });
  }

  /** 钻出来：建规则和一个个敌人对象（蛇头 + 每一节），吼一声把场上的小怪全震死，换 BOSS 曲 */
  private emergeSerpent(hx: number, hy: number): void {
    const S = SERPENT;
    const toK = Math.atan2(this.ky - hy, this.kx - hx);
    this.serpent = new Serpent(S, { x: hx, y: hy }, toK, { cx: WORLD.cx, cy: WORLD.cy, r: ARENA.radius - 60 });
    const hpMul = this.floorDiff?.hpMul ?? 1;
    const make = (tex: string, r: number, hp: number, contact: number, kind: string): Enemy => {
      const e = this.spawnEnemy('boss', false, hx, hy);
      const t = this.textures.exists(tex) ? tex : 'boss_malvex';
      e.sprite.anims.stop();
      e.sprite.setTexture(t).setOrigin(...originOf(t)).setVisible(false);
      e.baseTex = t;
      e.baseScale = displayScale(this, t);
      e.sprite.setScale(e.baseScale);
      e.r = r;
      e.maxHp = e.hp = hp;
      e.contact = contact;
      e.energy = 0;
      e.entering = true;
      e.scoreKind = kind;
      e.invuln = false;
      if (this.anims.exists(`${t}:loop`)) e.sprite.play(`${t}:loop`);
      return e;
    };
    this.serpentHead = make('serpent_head', S.headR, S.headHp * hpMul, S.contactHead, 'serpent');
    this.serpentHead.invuln = true;
    this.serpentSegs = Array.from({ length: S.segs }, () => make('serpent_seg', S.segR, S.segHp * hpMul, S.contactSeg, 'serpent_seg'));
    // 吼一声：场上的小怪全震死（Jacky：「其他的小怪就不再生成了，或者直接被 boss 打死就可以了」）
    let n = 0;
    for (const e of [...this.active]) {
      if (!e.active || e.kind === 'boss') continue;
      if (this.hitEnemy(e, 1e9, Math.atan2(e.y - hy, e.x - hx), 0)) n++;
    }
    this.feel.massKill('blast', n);
    // 这一帧震死的小怪不放击杀声：破土那一声已经是最响的（音频会话 2026-11-27 提醒）
    this.frameKills.n = 0;
    this.frameKills.big = false;
    this.feel.bigTrauma(FEEL.trauma.overheat);
    this.feel.burst(hx, hy, 40, [0x5a4a3a, 0x8a7a5a, COLORS.toxic]);
    this.atmosphere.blow(hx, hy, 700, 1, 1.5);
    this.flash(120, 124, 255, 79);
    this.sfxOr('sfx_serpent_emerge', 'sfx_boss_intro');
    this.announce('SLUDGE SERPENT', COLORS.toxic, 48);
    const music = AUDIO.has('music_boss_serpent') ? 'music_boss_serpent' : AUDIO.has('music_boss') ? 'music_boss' : null;
    if (music) {
      this.music.stop(MUSIC_FADE.toBoss);
      if (!this.music.start(music)) this.audio.playMusic(music);
    }
    this.events.emit('boss', this.serpentHead);
  }

  private updateSerpent(dt: number): void {
    const R = this.serpentRumble;
    if (R) {
      // 地面震：一阵阵小震屏、洞口冒碎石
      R.t -= dt;
      R.dustT -= dt;
      if (R.dustT <= 0) {
        R.dustT = 0.25;
        this.feel.bigTrauma(FEEL.trauma.playerHurt * 0.35);
        const a = this.rng.range(0, Math.PI * 2);
        this.feel.burst(R.x + Math.cos(a) * 60, R.y + Math.sin(a) * 40, 5, [0x5a4a3a, 0x8a7a5a, 0x3a3028]);
      }
      if (R.t <= 0) {
        this.serpentRumble = null;
        this.emergeSerpent(R.x, R.y);
      }
      return;
    }
    const sp = this.serpent!;
    const head = this.serpentHead!;
    const P = SERPENT;
    for (const ev of sp.update(dt, this.kx, this.ky, () => this.rng.next())) {
      switch (ev.type) {
        case 'phase2':
          this.announce('THE SERPENT IS ENRAGED!', COLORS.danger, 40);
          this.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon');
          break;
        case 'final':
          head.invuln = false;
          this.announce('STRIKE THE HEAD!', COLORS.heat0, 40);
          this.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon');
          break;
        case 'aimLunge':
        case 'coil':
          this.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon', { volume: 0.8 });
          break;
        case 'lunge':
          this.sfxOr('sfx_serpent_lunge', 'sfx_upshift');
          break;
        case 'spit':
          this.sfxOr('sfx_serpent_spit', 'sfx_mortar_fire');
          for (const t of ev.targets) {
            this.hazards.push({ kind: 'spit', x: t.x, y: t.y, r: P.spit.radius, t: P.spit.flightSec, life: P.spit.flightSec, damage: P.spit.damage, ox: ev.from.x, oy: ev.from.y });
          }
          break;
        case 'pustuleWarn':
          this.sfxOr('sfx_serpent_pustule', 'sfx_heat_warning', { volume: 0.6 });
          break;
        case 'pustuleBurst': {
          const seg = this.serpentSegs[ev.seg];
          if (!seg?.active) break;
          if (Math.hypot(this.kx - ev.x, this.ky - ev.y) < P.pustule.radius + PLAYER.radius) this.damageKnight(P.pustule.damage);
          this.addFx({ kind: 'ring', x: ev.x, y: ev.y, r: P.pustule.radius, life: 0.3, color: COLORS.toxic });
          this.feel.burst(ev.x, ev.y, 14, [COLORS.toxic, 0xc8ff9a, 0x3a8a1a]);
          break;
        }
        default:
          break;
      }
    }
    // 蛇头：朝向只左右翻（还没有八方向的图）；冲出去时撞到伤害更高
    head.x = sp.x;
    head.y = sp.y;
    head.entering = false;
    head.contact = sp.mode === 'lunge' ? P.lunge.damage : P.contactHead;
    head.sprite.setVisible(head.active).setPosition(snap(head.x), snap(head.y)).setDepth(ysort(head.y) + 0.0005).setFlipX(Math.cos(sp.heading) < 0);
    sp.segs.forEach((s, i) => {
      const e = this.serpentSegs[i];
      if (!e || !e.active) return;
      e.x = s.x;
      e.y = s.y;
      e.entering = s.submerged;
      e.sprite.setVisible(!s.submerged).setPosition(snap(e.x), snap(e.y)).setDepth(ysort(e.y));
      // 鼓包：快炸的那一节一闪一闪发绿光（挨打的白闪优先）
      if (s.warnT > 0 && e.flashT <= 0) {
        if (Math.floor(s.warnT * 12) % 2 === 0) e.sprite.setTintFill(0xc8ff9a);
        else e.sprite.clearTint();
      }
    });
  }

  /** 巨蛇的一个部件死了：一节身体 → 断开补位、掉零件，返回 true（不走普通 BOSS 的死法）；蛇头 → 收拾干净，返回 false（照 BOSS 死法通关） */
  private serpentPartKilled(e: Enemy, dir: number): boolean {
    const i = this.serpentSegs.indexOf(e);
    if (i >= 0) {
      this.serpent!.killSeg(i);
      this.feel.burst(e.x, e.y, 24, [0xffffff, COLORS.toxic, 0x5a4a3a, 0x8a5a30]);
      this.feel.death(e.x, e.y, e.r, dir, false);
      this.feel.bigTrauma(FEEL.trauma.eliteKill * 0.6);
      this.addFx({ kind: 'ring', x: e.x, y: e.y, r: e.r * 2.2, life: 0.25, color: COLORS.toxic });
      this.sfxOr('sfx_serpent_seg_break', 'sfx_boss_down', { volume: 0.8 });
      for (let k = 0; k < 3; k++) this.dropOrb(e.x + this.rng.range(-20, 20), e.y + this.rng.range(-20, 20), k === 0 ? ORB_SPRITE.bigValue : 1);
      return true;
    }
    if (e === this.serpentHead) {
      this.sfxOr('sfx_serpent_death', 'sfx_boss_down');
      this.serpent = null;
      this.serpentHead = null;
      this.serpentSegs = [];
    }
    return false;
  }

  get enemyCount(): number {
    return this.active.length;
  }

  // ———————————————————————————— 第二关：锻造室（2026-11-28，src/game/forgeLevel.ts） ————————————————————————————

  /** 锻造室每帧：流场、锤子、蒸汽往前走；锤子砸到底结算，预警和蒸汽放声 */
  private updateForge(dt: number): void {
    const F = this.forge!;
    const speed = this.dying ? 0 : gearSpec(this.drive.gear).speed;
    const ev = F.update(dt, this.kx, this.ky, speed, this.elapsed, PLAYER.radius);
    if (ev.lever >= 0) this.sfxOr('sfx_forge_lever', 'sfx_gear_clank', { volume: 0.8 });
    // BOSS 进场：铁水灌进地上的熔炼槽（Jacky：「等 BOSS 出场的时候，这些熔炼液直接进场」）
    if (this.bossSpawned) F.startMolten();
    if (ev.flood.includes('hiss')) this.sfxOr('sfx_forge_flood', 'sfx_cooldown', { volume: 0.9 });
    for (const id of ev.floor.warn) {
      const z = F.shape.zone(id);
      if (z && this.nearCamera((z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2)) this.sfxOr('sfx_forge_floor_warn', 'sfx_gear_clank', { volume: 0.9 });
    }
    for (const id of ev.floor.sink) this.forgeSink(id);
    // 站在要沉的地板上：镜头一直轻轻抖，越到最后抖得越厉害（地板在抖）
    const kz = F.shape.zoneAt(this.kx, this.ky);
    if (kz && F.floors.phase(kz.id) === 'warn') this.feel.trauma(dt * (0.25 + 0.6 * F.floors.progress(kz.id)));
    for (const h of ev.warns) if (this.nearCamera(h.x, h.y)) this.sfxOr('sfx_forge_hammer_warn', 'sfx_gear_clank', { volume: 0.6 });
    for (const h of ev.slams) this.forgeSlam(h.x, h.y);
    for (const v of ev.hiss) if (this.nearCamera(v.x, v.y)) this.sfxOr('sfx_forge_steam_hiss', 'sfx_cooldown', { volume: 0.5 });
    for (const v of ev.bursts) {
      if (!this.nearCamera(v.x, v.y)) continue;
      this.sfxOr('sfx_forge_steam_burst', 'sfx_cooldown', { volume: 0.7 });
    }
  }

  /**
   * 一块地板沉进熔炉（2026-11-28 Jacky 点头的升降地板）：那块上的怪烧死（BOSS 另算）；骑士没跑掉掉血、被弹回最近的地板。
   * 场地已经在 ForgeLevel 里关掉了，这里只结算人和怪
   */
  private forgeSink(id: string): void {
    const F = this.forge!;
    const z = F.shape.zone(id);
    if (!z) return;
    const inZone = (x: number, y: number) => x >= z.x0 && x <= z.x1 && y >= z.y0 && y <= z.y1;
    let kills = 0;
    for (const e of this.active) {
      if (!e.active || e.kind === 'boss' || e.spec?.move === 'drone' || !inZone(e.x, e.y)) continue;
      if (this.hitEnemy(e, 1e9, -Math.PI / 2, 0, false)) kills++;
    }
    if (kills > 0) this.feel.massKill('blast', kills);
    // 地上的零件一起掉进去
    for (const o of this.orbs) {
      if (!o.active || !inZone(o.x, o.y)) continue;
      o.active = false;
      o.sprite.setVisible(false);
    }
    if (inZone(this.kx, this.ky) && !this.dying) {
      this.damageKnight(FORGE.floor.knightDamage);
      // 弹回最近的地板：朝「夹回场内」的那一点弹出去
      const c = F.shape.clamp(this.kx, this.ky, PLAYER.radius);
      const d = Math.hypot(c.x - this.kx, c.y - this.ky) || 1;
      F.knock(((c.x - this.kx) / d) * FORGE.floor.bounce, ((c.y - this.ky) / d) * FORGE.floor.bounce);
    }
    if (this.nearCamera((z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2) || inZone(this.kx, this.ky)) {
      this.feel.bigTrauma(FEEL.trauma.eliteKill * 0.8);
      this.sfxOr('sfx_forge_floor_sink', 'sfx_mortar_land', { volume: 1 });
    }
  }

  /** 焊工喷火：骑士在前面那一小股火里就挨一下；火星往前崩 */
  private welderFlare(e: Enemy): void {
    const W = FORGE.enemies.welder;
    if (inTorch(e.x, e.y, e.dir, this.kx, this.ky, W.len, W.halfDeg * DEG, PLAYER.radius)) this.damageKnight(W.damage);
    const fx = e.x + Math.cos(e.dir) * W.len * 0.5;
    const fy = e.y + Math.sin(e.dir) * W.len * 0.5;
    this.feel.burst(fx, fy, 8, [0xffffff, 0xfff0b0, 0xffd27a]);
    if (this.nearCamera(e.x, e.y)) this.sfxOr('sfx_forge_welder', 'sfx_gear_clank', { volume: 0.5 });
  }

  /** 钩爪无人机：飞过地上的零件（不在往骑士身上飞的）就抓走，最多 maxCarry 颗 */
  private droneGrab(e: Enemy): void {
    const D = FORGE.enemies.drone;
    if (!canGrab(e.carried ?? 0, D.maxCarry)) return;
    for (const o of this.orbs) {
      if (!o.active || o.magnet || o.homing >= 0) continue;
      if (Math.abs(o.x - e.x) > D.pickR || Math.abs(o.y - e.y) > D.pickR || Math.hypot(o.x - e.x, o.y - e.y) > D.pickR) continue;
      o.active = false;
      o.sprite.setVisible(false);
      e.carried = (e.carried ?? 0) + o.value;
      if (this.nearCamera(e.x, e.y)) this.sfxOr('sfx_forge_drone_grab', 'sfx_ui_move', { volume: 0.4 });
      return;
    }
  }

  /** 锻造室的怪倒下：无人机掉回抓走的零件（多掉一半）；锅炉被打死（不是自己炸的）原地泄压爆一下，只伤怪 */
  private forgeEnemyDown(e: Enemy): void {
    if (e.spec?.move === 'drone' && (e.carried ?? 0) > 0 && !this.clearing) {
      const n = dropBack(e.carried ?? 0, FORGE.enemies.drone.dropMul);
      for (let i = 0; i < n; i++) this.dropOrb(e.x + this.rng.range(-16, 16), e.y + this.rng.range(-16, 16), 1);
      e.carried = 0;
    }
    if (e.kind === 'boiler_bomb' && e.state !== 'boom') {
      const x = e.x;
      const y = e.y;
      // 隔一小会儿再爆：连着几个锅炉会一个接一个炸，不会一帧里全炸完
      this.time.delayedCall(90, () => {
        if (!this.ended) this.bombBurst(x, y, FORGE.enemies.bomb.popRadius, FORGE.enemies.bomb.popDamage, 0, 0.6);
      });
    }
  }

  /** 锅炉升压到头自己炸：伤骑士、伤周围的怪（像油桶一样掀飞），锅炉自己也没了 */
  private bombBlast(e: Enemy): void {
    const B = FORGE.enemies.bomb;
    e.state = 'boom';
    e.energy = 0;
    this.bombBurst(e.x, e.y, B.radius, B.enemyDamage, B.damage, 1, e);
    if (e.active) this.killEnemy(e);
  }

  /** 锅炉爆炸：半径 r 内的怪吃 enemyDmg（掀飞 / 推开），骑士吃 knightDmg（0 = 不伤骑士）；冲击环、火星、闪光、震屏 */
  private bombBurst(x: number, y: number, r: number, enemyDmg: number, knightDmg: number, power: number, self?: Enemy): void {
    if (knightDmg > 0 && Math.hypot(this.kx - x, this.ky - y) < r + PLAYER.radius) this.damageKnight(knightDmg);
    this.deathWave = { x, y, r, power: ENEMY_DEATH.barrelPower * power, ringDelay: 0 };
    let kills = 0;
    this.grid.forEachNear(x, y, r + MAX_ENEMY_R, (o) => {
      if (!o.active || o === self || o.entering || o.kind === 'boss') return;
      if (Math.hypot(o.x - x, o.y - y) > r + o.r) return;
      if (this.hitEnemy(o, enemyDmg * this.stats.damageMul, Math.atan2(o.y - y, o.x - x), 0)) kills++;
      else this.shoveEnemy(o);
    });
    this.deathWave = null;
    if (kills > 0) this.feel.massKill('blast', kills);
    const ringSeed = ++this.fxSeed;
    const RL = FEEL.overheatFx.ring;
    this.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: r / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    this.feel.burst(x, y, FEEL.particles.propBlastSparks, [0xffffff, 0xd8d8e0, 0xffd27a]);
    this.blastLights.push({ x, y, t: 0.25 });
    if (this.nearCamera(x, y)) {
      this.feel.bigTrauma(FEEL.trauma.eliteKill * (knightDmg > 0 ? 0.6 : 0.35));
      this.sfxOr(knightDmg > 0 ? 'sfx_forge_bomb_boom' : 'sfx_forge_bomb_pop', 'sfx_barrel_explode', { volume: knightDmg > 0 ? 0.9 : 0.6 });
    }
  }

  /** 冲车冲锋撞墙：愣 wallStunSec 秒，崩火星 */
  private ramStun(e: Enemy): void {
    e.state = 'recover';
    e.stateT = FORGE.enemies.ram.wallStunSec;
    this.feel.burst(e.x + Math.cos(e.dir) * e.r, e.y + Math.sin(e.dir) * e.r, 12, [0xffffff, 0xfff0b0, 0x8a909a]);
    if (this.nearCamera(e.x, e.y)) {
      this.feel.trauma(0.2);
      this.sfxOr('sfx_forge_ram_crash', 'sfx_mortar_land', { volume: 0.6 });
    }
  }

  /** 锻造室怪的预警：焊工焊枪变亮时前面一个洋红虚线扇形，锅炉升压时一圈洋红虚线圈；无人机抓着零件时爪子下面一点青 */
  private drawForgeEnemyMarks(gg: Phaser.GameObjects.Graphics, g: Phaser.GameObjects.Graphics, TG: number): void {
    const W = FORGE.enemies.welder;
    const B = FORGE.enemies.bomb;
    for (const e of this.active) {
      if (!e.active || e.entering) continue;
      if (e.kind === 'welder' && e.state === 'aim') {
        const half = W.halfDeg * DEG;
        const p = 1 - e.stateT / W.aimSec;
        gg.lineStyle(FEEL.telegraph.width, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.beginPath();
        gg.moveTo(e.x, e.y);
        gg.lineTo(e.x + Math.cos(e.dir - half) * W.len, e.y + Math.sin(e.dir - half) * W.len);
        gg.arc(e.x, e.y, W.len, e.dir - half, e.dir + half, false);
        gg.lineTo(e.x, e.y);
        gg.strokePath();
      } else if (e.kind === 'boiler_bomb' && e.state === 'fuse') {
        const p = 1 - e.stateT / B.fuseSec;
        this.dashedCircle(gg, e.x, e.y, B.radius, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(e.x, e.y, Math.max(2, B.radius * p));
      } else if (e.kind === 'hook_drone' && (e.carried ?? 0) > 0) {
        g.fillStyle(0x000000, 1).fillRect(snap(e.x) - 4, snap(e.y + e.r * 0.6) - 2, 8, 8);
        g.fillStyle(COLORS.energy, 1).fillRect(snap(e.x) - 2, snap(e.y + e.r * 0.6), 4, 4);
      }
    }
  }

  /** 离镜头近（一屏半以内）才放声、才震屏 */
  private nearCamera(x: number, y: number): boolean {
    const cam = this.cameras.main;
    return Math.abs(x - (cam.scrollX + cam.width / 2)) < cam.width * 1.5 && Math.abs(y - (cam.scrollY + cam.height / 2)) < cam.height * 1.5;
  }

  /**
   * 锻造锤砸到底（Jacky：「时不时从天而降砸飞骑士和敌人的重型锻造锤」）：半径内骑士掉血、被砸飞（背离锤心），
   * 怪吃伤害、按油桶爆炸的方式掀飞 / 推开（BOSS 不推）。冲击环、火星、震屏、一闪光
   */
  private forgeSlam(x: number, y: number): void {
    const H = FORGE.hammer;
    const F = this.forge!;
    const dk = Math.hypot(this.kx - x, this.ky - y);
    if (dk < H.radius + PLAYER.radius && !this.intro && !this.dying) {
      const a = dk > 1 ? Math.atan2(this.ky - y, this.kx - x) : this.heading + Math.PI;
      this.damageKnight(H.knightDamage);
      F.knock(Math.cos(a) * H.knightKnock, Math.sin(a) * H.knightKnock);
    }
    this.deathWave = { x, y, r: H.radius, power: ENEMY_DEATH.barrelPower * H.launchMul, ringDelay: 0 };
    let kills = 0;
    this.grid.forEachNear(x, y, H.radius + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering) return;
      if (Math.hypot(e.x - x, e.y - y) > H.radius + e.r) return;
      if (this.hitEnemy(e, H.enemyDamage, Math.atan2(e.y - y, e.x - x), 0)) kills++;
      else this.shoveEnemy(e);
    });
    this.deathWave = null;
    if (kills > 0) this.feel.massKill('blast', kills);
    const ringSeed = ++this.fxSeed;
    const RL = FEEL.overheatFx.ring;
    this.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: H.radius / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    this.feel.burst(x, y, FEEL.particles.propBlastSparks, [0xffffff, 0xd8d8e0, COLORS.heat0]);
    this.landDust(x, y, H.radius * 0.6, 0);
    if (this.nearCamera(x, y)) {
      const near = Math.max(0, 1 - Math.hypot(this.kx - x, this.ky - y) / 900);
      this.feel.bigTrauma(FEEL.trauma.eliteKill * (0.35 + 0.65 * near));
      this.sfxOr('sfx_forge_hammer_slam', 'sfx_mortar_land', { volume: 0.5 + 0.5 * near });
    }
    const FO = ATMOSPHERE.fog.overheat;
    this.atmosphere.blow(x, y, H.radius * FO.radiusMul, FO.strength * 0.6, FO.life);
  }
}

/** 调试用 URL 参数：?seed=123 固定随机 · ?t=530 从第 530 秒开始 · ?stress=500 一开始刷 500 个怪 · ?god 无敌 · ?gear5 解锁 5 档 */
export const DEBUG_HELP = DEBUG;

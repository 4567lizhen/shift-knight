import Phaser from 'phaser';
import { BREAK, MISSILE, MODS, gearSpec, ARENA, BOSS, CHARGER, ORBIT_WALL, ELITE, ENEMIES, HEAT, OVERHEAT, PLAYER, RANGED, SERPENT, SHELL_FLIGHT, MORTAR_SHELL, SHIFT, SHOVE, SPAWN, WORLD, POTION, type AttackSpec, type EnemyId, type EnemySpec } from '../../data/balance';
import { COLORS, ENEMY_TEXTURE } from '../../data/placeholders';
import { inwardNormal, type ArenaShape } from '../../rules/arenaShape';
import { Drivetrain } from '../../rules/drivetrain';
import { MAP } from '../../data/map';
import { RUN, advance } from '../runState';
import { SpinFx } from '../spinFx';
import { spinRuns } from '../../rules/spinRaster';
import { pointerLock } from '../pointerLock';
import { LEVELS, type LevelDef } from '../../data/levels';
import { makeLevel, type Level } from '../levels';
import { Rumble } from '../rumble';
import { SCORE, ENDLESS } from '../../data/score';
import { ScoreKeeper, endlessScale } from '../../rules/score';
import { Serpent } from '../../rules/serpent';
import { recordBest } from '../../rules/levels';
import { updateProgress } from '../progress';
import type { MapNode } from '../../rules/runMap';
import { attackIntervalMul, capToView, chainNext, inChainZone, recallAt, zeroRange, zeroShotsDue } from '../../rules/mods';
import { DEG, TAU, facingSector, inSector, steer, wrapAngle } from '../../rules/geometry';
import { lightDirIndex, torchFlicker } from '../../rules/lightBands';
import { Combo, Progression } from '../../rules/progression';
import { Rng } from '../../rules/rng';
import { slashFrameAt, slashRuns, slashTotalFrames, type SlashRun, type SlashSpec } from '../../rules/slashRaster';
import { SpatialGrid } from '../../rules/spatialGrid';
import { SpawnDirector, type SpawnCurve } from '../../rules/spawn';
import { baseStats, type PlayerStats } from '../../rules/stats';
import { UPGRADES, UpgradeBook, picksForLevel, statsFor, type UpgradeChoice } from '../../rules/upgrades';
import { BLOOD, BOSS_CAM, FEEL, type BloodKind } from '../../data/feel';
import { BloodFx } from '../bloodFx';
import { BOSS_POINTER, type SteerColorKey, UI } from '../../data/hud';
import { potionChance } from '../../rules/potion';
import { pickLights } from '../../rules/normalLight';
import { NORMAL_LIGHT } from '../../data/normalLight';
import { setNormalLights, useNormalLight } from '../normalLight';
import { hitPush } from '../../rules/feel';
import { ENEMY_ACTIONS, ENEMY_DEATH, ENEMY_SHADOW, KNIGHT_DIRS, ORB_SPRITE, PICKUPS } from '../../data/sprites';
import { ATMOSPHERE, DEPTH, ENEMY_GLOW, LIGHTING, PIXEL, PROPS, VENOM_POOL } from '../../data/pixel';
import { Lighting, OLD_LIGHT, snap, ysort } from '../lighting';
import { CastShadows, type Caster } from '../castShadows';
import { bootPoints } from '../knightBoots';
import { feetY } from '../frameFeet';
import { setCursorMode } from '../cursor';
import { TurnTracker, type TurnSnapshot } from '../../rules/turning';
import { BreakProps, type Prop } from '../breakProps';
import { MortarShells } from '../mortarShells';
import { shellAt } from '../../rules/mortarShell';
import { keepOffWall, shouldFlipOrbit, wallAllowance } from '../../rules/wallKeep';
import { RasterFx } from '../rasterFx';
import { DeathFx } from '../deathFx';
import { launchFor, ringArrival, shoveAt, shoveFor, staggerDelay, type Shove } from '../../rules/deaths';
import { blastRuns, emberPoints, emberRuns, groundFireRuns, ringRuns, type BlastLook } from '../../rules/burstRaster';
import { ringSpring } from '../../rules/ringSpring';
import { leanStep, leanTarget } from '../../rules/lean';
import { craterGlowRuns, craterRuns, dustRuns } from '../../rules/groundMarks';
import { steamRuns } from '../../rules/steamPuff';
import { SkateTrailFx } from '../skateTrailFx';
import { Flames } from '../flames';
import { Atmosphere } from '../atmosphere';
import { FOG_FLUID } from '../../data/fog';
import { PixelLayer } from '../pixelLayer';
import { ART, AUDIO, displayScale, originOf } from '../assets';
import { AudioBus } from '../audioBus';
import { Controls } from '../controls';
import { Grade, type GradeActor } from '../grade';
import { BurrowFx } from '../burrowFx';
import { BURROW } from '../../data/burrow';
import { holeDist, lockHole, shakeFloor, sinkAt } from '../../rules/burrow';
import { FeelDirector } from '../feel';
import { settings } from '../settings';
import { MusicEngine } from '../music';
import { ENGINE, MUSIC_FADE, SFX_LIMIT, SLASH_SFX, VO, VO_PRIORITY, VO_RULES } from '../../data/audio';

type MoveState = 'walk' | 'aim' | 'charge' | 'recover';

export interface Enemy {
  x: number;
  y: number;
  r: number;
  /** 'boss'，或这一关怪表里的编号（第一关那批是 EnemyId，锻造室的在 src/data/forgeEnemies.ts） */
  kind: string;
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
  /** 被砍中后自己定格还剩几秒（真实时间，FEEL.juice.victim）：这段时间不走、动画停住 */
  freezeT?: number;
  /** 挨刀踉跄还剩几秒（FEEL.target.staggerSec）：定格完以后这段时间不追骑士，只被击退推着走 */
  staggerT?: number;
  /** 黑剪影冲击帧还剩几秒（真实时间，FEEL.juice.impact），到 0 换成白闪 */
  impactT?: number;
  /** 蝙蝠：碰到墙边换了绕圈的方向（和 phase 定下的方向反着绕，ORBIT_WALL） */
  orbitFlip?: boolean;
  /**
   * 还在 this.active 列表里（死了的要等下一帧 rebuildGrid 才从列表里拿掉）。
   * 同一帧里死了又被刷怪重新拿来用，不能再推一次——不然列表里有两份，这只怪每帧动两次、跑两倍快（2026-11-28 实测第一关 65% 的帧有重复）
   */
  listed?: boolean;
  /** 当前动作图还要保持几秒；到 0 换回走路图 */
  actionT: number;
  /** 卡帧期间受击抖动剩余时间（真实秒） */
  jitterT: number;
  /** 被爆炸冲击波推开（没炸死的）：推多远、往哪推、还要等多久冲击波才到、推了多久；hop = 现在离地多高。null = 没在被推 */
  shove: (Shove & { dir: number; wait: number; t: number }) | null;
  hop: number;
  /** 巨蛇破土出场：这一节还沉在洞里多深（屏幕像素；> 0 时不投影子） */
  sunk?: number;
  /** 影子和别的部件合成一片画（巨蛇）：不单独画脚下的黑椭圆，也不投实时的剪影 */
  bodyShadow?: boolean;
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
  /** 刀光打中东西：放到 holdAt 秒那一刻（最亮）时多停 hold 秒（FEEL.juice.victim） */
  holdAt?: number;
  hold?: number;
}

const PARTIAL_POSES = new URLSearchParams(window.location.search).has('partialposes');
/** 对比用（?oldknight）：骑士用回 2026-11-29 之前那几套按档位、按转弯换的姿势（滑行 / 前探 / 冲刺 / 倾身 / 漂移） */
const OLD_KNIGHT = new URLSearchParams(window.location.search).has('oldknight');
/** 对比用（?noturnpose）：转弯时不换倾身 / 甩尾的图，一直是滑行（2026-11-29 调研：旧姿势 5 档左右摆时每秒换 4.8 次姿势） */
const NO_TURN_POSE = new URLSearchParams(window.location.search).has('noturnpose');
/** 对比用（?nostrike）：出刀时骑士身上不播出刀的短动作（KNIGHT_DIRS.poses.strike，2026-11-30），只有刀光 */
const NO_STRIKE = new URLSearchParams(window.location.search).has('nostrike');
/** 调试对比用（?dirs4）：骑士只用东、南、西、北四张朝向图，看四向和八向差多少。2026-11-25 Jacky 在考虑要不要改四向 */
const DIRS4 = new URLSearchParams(window.location.search).has('dirs4');
/** 对比用（?oldshadow）：骑士脚下换回原来那个固定的黑椭圆，不投跟着动作变的剪影影子（LIGHTING.shadows.knight，2026-11-30） */
const OLD_SHADOW = new URLSearchParams(window.location.search).has('oldshadow');
/** 对比用（?oldboots）：脚下的火带、喷火照原来的固定位置冒，不跟着靴子（FEEL.flame.boot*，2026-11-30） */
const OLD_BOOTS = new URLSearchParams(window.location.search).has('oldboots');
/** 对比用（?nolean）：骑士贴图不跟着跑的方向和转弯倾斜（FEEL.lean，2026-11-30） */
const NO_LEAN = new URLSearchParams(window.location.search).has('nolean');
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
  /** 谁打的（怪的编号）：落地时告诉这一关（Level.onShellLanded） */
  from?: string;
  ox?: number;
  oy?: number;
  /** 看得见的迫击炮弹（MORTAR_SHELL）：炮口离地多高、弧顶多高 */
  lift?: number;
  arc?: number;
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
export const DEBUG = {
  seed: Number(params.get('seed') ?? Date.now() % 100000),
  startAt: Number(params.get('t') ?? 0),
  stress: Number(params.get('stress') ?? 0),
  god: params.has('god'),
  gear5: params.has('gear5'),
  /** ?view：静态地图观察器（开发者视角看整个场地：不刷怪、不打光、骑士藏起来；滚轮缩放、拖拽 / WASD 平移、R 复位、G 网格） */
  view: params.has('view'),
  /** ?boss：每一层一开打就快到 BOSS（离 BOSS 进场还有 3 秒） */
  boss: params.has('boss'),
  /**
   * ?bossonly（?bossonly=2 = 第二关的 BOSS，不写 = 第一关）：BOSS 试打。不刷小怪，站起来 MAP.bossTest.afterSec 秒后 BOSS 出场，
   * 开局所有升级和改造全满；不记通关、最高分、图鉴（试打不动存档）
   */
  bossOnly: params.has('bossonly'),
};

export const MAX_ENEMY_R = BOSS.radius;

export class GameScene extends Phaser.Scene {
  // —— 规则层 ——
  stats!: PlayerStats;
  drive!: Drivetrain;
  progression!: Progression;
  combo!: Combo;
  /** 最近杀的那只流什么血（界面上档位表那把剑沾的血用） */
  killBlood: BloodKind = 'red';
  book!: UpgradeBook;
  rng!: Rng;
  private director!: SpawnDirector;
  grid!: SpatialGrid<Enemy>;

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
  /** 出刀的短动作播完回到滑行时，接着滑行循环原来播到的那一帧往下播（不然每出一刀头发都从第 0 帧重来）：tex = 哪一张，frame = 从第几帧接 */
  private strikeResume: { tex: string; frame: number } | null = null;
  private knightDirLen = 0;
  /** 这一帧死了几只（击杀声一帧只放一次，按只数选档） */
  private frameKills = { n: 0, big: false };
  private dashT = 0;
  private dashId = 0;
  knight!: Phaser.GameObjects.Sprite;
  private knightBaseScale = 1;
  /** 有 8 朝向像素骑士时 = 当前扇区号（见 KNIGHT_DIRS）；没有时 = null，退回单张 + 左右翻转 */
  private knightFacing: number | null = null;
  private knightFacing4: number | null = null;
  /** 用的是哪一套 8 朝向素材（KNIGHT_DIRS.prefixes 之一） */
  private knightPrefix: string | null = null;
  private flames!: Flames;
  atmosphere!: Atmosphere;
  /** 这一关的统一调色（LevelDef.grade；没有就不调） */
  private grade: Grade | null = null;
  /** 场地形状：第二关锻造室是长方形拼接（forge），其余是圆 */
  private arena!: ArenaShape;
  /**
   * 这一关的场地模块（src/game/levels/，2026-11-28 各关拆开）：地面、墙、场景物件、这一关特有的机关和光源。
   * 开哪一关就只建哪一关的；换关整个场景重开
   */
  level!: Level;
  /** 这一关的设定（场地模块、曲子、光照，src/data/levels.ts） */
  levelDef!: LevelDef;
  /** 脚下火光的半径，0 = 不发光 */
  private flameLight = 0;

  // —— 世界 ——
  private enemies: Enemy[] = [];
  active: Enemy[] = [];
  orbs: Orb[] = [];
  /** 地上的血瓶（POTION）：怪死时按概率掉，骑士走过去捡起来回血 */
  private potions: { x: number; y: number; t: number; img: Phaser.GameObjects.Sprite }[] = [];
  private fx: Fx[] = [];
  private hazards: Hazard[] = [];
  private boss: BossBrain | null = null;
  /** 在液里跑：下次荡波纹的倒计时，荡开的波纹 */
  wadeT = 0;
  /** 吹雾：离上次在雾里留洞过了多久 */
  private wakeT = 0;
  /** 怪的图编号 → 发光图编号（没有就是 null），免得每帧拼字符串查 */
  private glowKeys = new Map<string, string | null>();
  /** 代码画的图形落到像素格上（见 PixelLayer） */
  private groundLayer!: PixelLayer;
  private fxLayer!: PixelLayer;
  private serpentShadowG!: Phaser.GameObjects.Graphics;
  private serpentShadow!: PixelLayer;
  private flamesBehind!: PixelLayer;
  private trailFx!: SkateTrailFx;
  /** 按像素算的升档 / 爆炸 / 焦痕 / 烧地特效，和它们自己的两层（骑士正下面、角色下面） */
  rasterFx = new RasterFx();
  /** 旋风斩第二版的细碎粒子 */
  private readonly spinFx = new SpinFx();
  /** 敌人倒下的动画；deathWave = 正在结算的爆炸中心（这一刻炸死的按离它的远近依次倒） */
  deaths!: DeathFx;
  deathWave: { x: number; y: number; r: number; power: number; ringDelay: number } | null = null;
  /** 倒地声：攒着的只数、上一声的时刻（毫秒） */
  private fallAcc = { small: 0, big: 0 };
  private fallAt = -1e9;
  private underG!: Phaser.GameObjects.Graphics;
  private underLayer!: PixelLayer;
  private floorG!: Phaser.GameObjects.Graphics;
  fxSeed = 0;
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
  /** 打完 BOSS 接着打无尽：刷怪时间线往后挪多少秒，让无尽从原来 10 分钟那一刻接上（MAP.timelineSec）；直接开的无尽是 0 */
  private timelineShift = 0;
  /** 这一局杀了哪些怪（结束时并进图鉴存档，src/game/progress.ts） */
  private killKinds: Record<string, number> = {};
  /** 第一关 BOSS 污泥巨蛇（src/rules/serpent.ts）：规则、蛇头和每一节的敌人对象；钻出来之前地面震动的那几秒（洞的位置） */
  /** 血（src/game/bloodFx.ts） */
  private blood!: BloodFx;
  private serpent: Serpent | null = null;
  private serpentHead: Enemy | null = null;
  private serpentSegs: Enemy[] = [];
  /** 破土前的地面震：还剩几秒、洞口在哪；locked = 洞口定下来了（地面在裂）；kx, ky, speed = 骑士上一帧在哪、现在跑多快 */
  /** 方向圈的样子：UI.steerRing，这一关有 LEVEL_LOOK.steer 就换上那几种颜色（create 里定） */
  private steerLook: Omit<typeof UI.steerRing, SteerColorKey> & Record<SteerColorKey, number> = UI.steerRing;
  /** 骑士装上法线打光了没有（有光照的关才装，src/game/normalLight.ts） */
  private normalLit = false;
  /** BOSS 指针根部的 BOSS 记号图（BOSS_POINTER.iconId；有图才建） */
  private bossMark: Phaser.GameObjects.Image | null = null;
  private serpentRumble: { t: number; x: number; y: number; dustT: number; locked: boolean; kx: number; ky: number; speed: number } | null = null;
  /** 破土出场的画面：洞、裂纹、抛土、天花板落石（src/game/burrowFx.ts） */
  burrow!: BurrowFx;
  /** 破土后过了几秒（整屏晃动按它收）；每一节出过洞没有（出洞那一下喷一把土） */
  private serpentEmergeT = 0;
  private serpentOut: boolean[] = [];
  private serpentHeadOut = false;
  /** 蛇身的路比洞心高多少（= 体节贴地的那一点在球心下面多远）：洞画在蛇身贴地的地方，不是球心的地方 */
  private serpentLift = 0;
  /** 出场时每个部件还沉多深：只减不增（升上来以后再游过洞口不会又沉下去） */
  private serpentSink: { head: number; segs: number[]; tail: number } = { head: 0, segs: [], tail: 0 };
  /** 尾巴尖（只做样子，跟在最后一节后面，打不到）；张嘴还要张几秒 */
  private serpentTail: Phaser.GameObjects.Sprite | null = null;
  private serpentMouthT = 0;
  /** 打废的那几节：留在身上的空壳（按节号；还活着的是 null） */
  private serpentWrecks: (Phaser.GameObjects.Image | null)[] = [];
  /** 打蛇头「当」一声的节流（秒，真实时间） */
  private clangAt = -1;
  /** 这一层的难度（MAP.difficulty）；null = 调试直接开局的老规矩 */
  private floorDiff: (typeof MAP.difficulty)[number] | null = null;
  clearing: { t: number; rewarded: boolean } | null = null;
  intro: { t: number; dashed: boolean; art: boolean } | null = null;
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
  /** 连斩还在砍的时候手没松、按到了升档时长：等连斩砍完再升这一档 */
  private upAfterChain = false;
  /** 升档斩击（过热斩击 1 级）还冲几秒 */
  /** 旋风斩这一次往哪边转（每次换一边） */
  private spinSide: 1 | -1 = 1;
  /** 磁力炸弹（火箭冲刺 2 级）：这一刻掉的零件炸完要飞回来、能回血 */
  private magnetDrops = false;
  /** 冲击波回收（火箭冲刺 3 级）的环 */
  private recalls: { x: number; y: number; r0: number; t: number; dmg: number; hit: Set<Enemy>; seed: number; back?: boolean }[] = [];
  /** 骑士正在死（FEEL.playerDeath）：往前扑、打滚、咽气，播完才真正结束这一局 */
  dying: { t: number; x0: number; y0: number; dir: number; art: boolean; spin: number; breathed: boolean; oy: number } | null = null;
  private missileJetT = 0;
  private breakProps!: BreakProps;
  /** 爆炸的闪光：亮一下就灭 */
  /** 爆炸的闪光；life / r / color / k 不写 = 油桶爆炸那一种（BREAK.explosion） */
  private blastLights: { x: number; y: number; t: number; life?: number; r?: number; color?: number; k?: number }[] = [];
  /** 看得见的迫击炮弹和落地爆炸图 */
  private shells!: MortarShells;
  private pickupSmall: string[] = [];
  private pickupSeq = 0;
  private slashSeed = 0;
  private groundG!: Phaser.GameObjects.Graphics;
  fxG!: Phaser.GameObjects.Graphics;
  feel!: FeelDirector;
  realDt = 1 / 60;
  /** 打击感第二轮（FEEL.juice）：手柄震动、音乐压低还剩几秒、骑士后坐（还剩几秒、往哪）、上一次黑剪影冲击帧的时刻、这一帧还能让几只砍死的怪白着停、蓄力震动的间隔 */
  rumble!: Rumble;
  private duckT = 0;
  private recoilT = 0;
  private recoilDir = 0;
  private lastImpactAt = -9;
  private holdWhiteLeft = 0;
  private chargeRumbleT = 0;
  /** 这一刀砍死了几只（出刀那一下的击杀确认音用） */
  private lastStrikeKills = 0;
  /** 背包蒸汽、过热预警火花的累计（每秒 n 团 → 每帧发整数团） */
  private steamT = 0;
  private warnSparkT = 0;
  /** 光照图；LIGHTING.enabled 为 false 时没有 */
  private lighting: Lighting | null = null;
  /** 会动的影子（光影第二步）：跟着这一帧的灯投 */
  private castShadows: CastShadows | null = null;
  /** 方向圈现在多大（屏幕像素，慢慢靠向普攻距离 / 射程）；爆炸那一下从多大收回来；表针在哪（给地上那盏小灯） */
  private ringR = 0;
  private ringBurst: { r: number; t: number } | null = null;
  private needleAt: { x: number; y: number; k: number } | null = null;
  /**
   * 换挡时圈的动作（UI.steerRing.shift）：弹簧（哪种、从多大开始、过了多久）、圈外扩 / 内收的冲击波、
   * 蓄力抖动这一下挪到哪、上一帧画出来多大（下一次换挡从这个大小弹）
   */
  private ringShift: { kind: 'up' | 'down'; from: number; t: number } | null = null;
  private ringWaves: { kind: 'up' | 'down'; from: number; to: number; t: number }[] = [];
  private ringShake = { x: 0, y: 0, t: 0 };
  /** 两只靴底相对骑士脚底在哪（平滑过；FEEL.flame.boot*）。这一帧没有靴底数据 = null，火照原来的固定位置 */
  private bootOff: { lx: number; ly: number; rx: number; ry: number } | null = null;
  /** 贴图倾斜（FEEL.lean）：现在的角度和角速度（弹簧）、上一帧的朝向（算转向角速度） */
  private lean = { a: 0, v: 0 };
  private leanPrevHeading = 0;
  private ringShown = 0;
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
  winning = false;

  constructor() {
    super('game');
  }

  create(data?: { node?: MapNode; level?: number; mode?: 'normal' | 'endless' }): void {
    this.levelId = data?.level ?? null;
    this.mode = data?.mode ?? 'normal';
    this.startMode = this.mode;
    this.stage = data?.node ?? (this.levelId !== null ? levelNode(this.levelId) : null);
    // 这一关是哪一关：关卡选择 / ?level 直接给；走旧地图的按层数；什么都没给（调试参数直接开局）= 第一关
    const lv = this.levelId ?? (this.stage ? Math.min(LEVELS.length - 1, this.stage.floor) : 1);
    let def = LEVELS[Math.max(0, Math.min(LEVELS.length - 1, lv))];
    // 封起来的关（第三关）不建：?level=3、旧地图走到第三层时退回前面最近一个没封的关（不拿别的关的场地顶替它）
    while (def.sealed && def.id > 0) def = LEVELS[def.id - 1];
    if (this.levelId !== null) this.levelId = def.id;
    this.levelDef = def;
    this.steerLook = { ...UI.steerRing, ...this.levelDef.steer };
    // 只建这一关的场地模块（村庄 / 地牢 / 锻造室，src/game/levels/）
    if (!def.map) throw new Error(`level ${def.id} has no map`);
    this.level = makeLevel(this, def.map, DEBUG.seed);
    this.arena = this.level.arena;
    // 换关是整个场景重开（同一个场景对象再跑一遍 create），上一关切走时立的标记要清掉
    this.leaving = false;
    this.away = false;
    this.parked = false;
    this.bossCam = null;
    this.bossCamWanted = false;
    this.score = new ScoreKeeper(SCORE);
    this.killKinds = {};
    this.endlessAt = 0;
    this.endlessHpMul = 1;
    this.timelineShift = 0;
    this.serpent = null;
    this.serpentHead = null;
    this.serpentSegs = [];
    this.serpentRumble = null;
    this.serpentTail = null;
    this.serpentMouthT = 0;
    this.serpentWrecks = [];
    this.markEntered();
    this.clearing = null;
    this.intro = null;
    this.stats = baseStats();
    if (DEBUG.gear5) this.stats.maxGear = 5;
    this.drive = new Drivetrain(() => this.stats);
    this.progression = new Progression();
    this.combo = new Combo(PLAYER.comboWindowSec);
    this.book = new UpgradeBook();
    // BOSS 试打：所有升级、改造一开局就全满（血量在下面按满的上限给）
    if (DEBUG.bossOnly) {
      for (const u of UPGRADES) this.book.set(u.id, u.levels.length);
      Object.assign(this.stats, statsFor(this.book));
    }
    this.rng = new Rng(DEBUG.seed);
    this.director = new SpawnDirector(0, this.level.enemies, this.normalCurve(0, 1));
    this.floorDiff = null;
    this.grid = new SpatialGrid<Enemy>(WORLD.width, WORLD.height, WORLD.gridCell, MAX_ENEMY_R);
    this.enemies = [];
    this.active = [];
    this.orbs = [];
    this.potions = [];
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
    this.ringShift = null;
    this.ringWaves = [];
    this.ringShown = 0;
    this.chain = null;
    this.chainCd = 0;
    this.chainBlinkT = 0;
    this.upAfterChain = false;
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
    this.kx = this.level.startX;
    this.ky = this.level.startY;
    this.heading = this.level.startHeading ?? -Math.PI / 2;
    this.steamT = 0;
    this.warnSparkT = 0;

    // 世界以外：暗色碎石地（往外多铺一屏：镜头前置 + 震屏时会看到世界边界以外）。场地自己的地面、墙、物件由关卡模块建
    const pad = Math.max(this.scale.width, this.scale.height);
    this.add.rectangle(-pad, -pad, WORLD.width + pad * 2, WORLD.height + pad * 2, COLORS.outside).setOrigin(0).setDepth(-12);
    this.level.build();
    this.scatterProps();
    this.groundG = this.add.graphics().setDepth(-5);
    this.groundLayer = new PixelLayer(this, this.groundG, -5);
    // 整条巨蛇的影子：每个部件一个扁圆画进这一层，再整层压暗一次（叠的地方不会越叠越黑）
    this.serpentShadowG = this.add.graphics();
    this.serpentShadow = new PixelLayer(this, this.serpentShadowG, SERPENT.bodyShadow.depth).setAlpha(SERPENT.bodyShadow.alpha);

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
    // 暗处那套光照：村庄是白天，不建
    this.lighting = LIGHTING.enabled && !DEBUG.view && this.levelDef.lit ? new Lighting(this) : null;
    // 骑士身上按法线打光（有光照的关才有灯可用；村庄白天不打）
    this.normalLit = this.lighting ? useNormalLight(this.knight) : false;
    if (this.lighting) this.level.tuneLighting?.(this.lighting);
    // 骑士的灯（蛋形、会扩缩一档）几种半径 × 各个朝向的图先画好，免得第一次转身时卡一下
    const KS = LIGHTING.pixel.stepArt * PIXEL.scale;
    // 平滑灯（LIGHTING.knight.smooth）用一张平滑贴图转着画，不用先画像素朝向图
    if (!LIGHTING.knight.smooth) this.lighting?.prewarmDir([-1, 0, 1].map((k) => LIGHTING.knight.radius + k * KS));
    // 会动的影子：站立物体下面、地面那张光照图下面一点（影子也被地面光照压暗）
    // 没开光照的关（村庄）也建：骑士的剪影影子照样要投（LIGHTING.shadows.knight）
    this.castShadows = !OLD_LIGHT && (this.lighting || !OLD_SHADOW) ? new CastShadows(this, DEPTH.actors - 0.02) : null;
    this.flames = new Flames(this, LIGHTING.depth + 1);
    // 火带：地面光照图之上、所有角色之下
    this.trailFx = new SkateTrailFx(this, DEPTH.actors - 0.005);
    // 场地是圆的：圆外不画雾（流体雾用）
    const ab = this.arena.kind === 'circle' ? this.arena.bounds() : null;
    this.atmosphere = new Atmosphere(this, this.lighting, {
      fog: this.levelDef.fog,
      fogAmount: this.levelDef.fogAmount,
      fogLook: this.levelDef.fogLook,
      vignette: this.levelDef.vignette,
      clip: ab ? { cx: (ab.x0 + ab.x1) / 2, cy: (ab.y0 + ab.y1) / 2, r: (ab.x1 - ab.x0) / 2 } : null,
    });
    // 统一调色：场景吃满，骑士、怪、掉落物少吃（观察器里不调）
    const GD = this.levelDef.grade;
    this.grade = GD && !DEBUG.view ? Grade.create(this, { lut: GD.lut, actors: GD.actors }) : null;
    const fogCover = this.atmosphere.fluid?.coverImage;
    if (this.grade && fogCover) this.grade.cover(fogCover);
    this.flameLight = 0;
    this.overheatFlashT = 0;
    this.feel = new FeelDirector(this, this.kx, this.ky);
    // 血：在飞的血滴画在光照下面、角色上面；地上的血迹画进地面那层（draw 里）
    this.blood = new BloodFx(this);
    this.blood.liquidAt = this.level.liquidAt ? (x, y) => this.level.liquidAt!(x, y) : null;
    this.feel.addLayer(new PixelLayer(this, this.blood.graphics, LIGHTING.depth - 1));
    this.feel.glowLayer.add(this.flames.emitter);
    // 朝屏幕下方跑时的火：画在骑士下面一点（被身体挡住），同样叠加发光。骑士的前后每帧按位置排，这一层每帧跟着（见 faceKnight 前面那行）
    this.flamesBehind = this.feel.addLayer(new PixelLayer(this, this.flames.behind, this.knight.depth).setBlendMode(Phaser.BlendModes.ADD));
    // 升档的冲击环、喷火画在骑士正下面（跟着骑士的前后）；烧地的火画在所有角色下面
    this.rasterFx = new RasterFx();
    this.deaths = new DeathFx(this);
    this.burrow = new BurrowFx(this, (x, y) => !this.arena.clamp(x, y, 0).hit);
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
    this.startLevelMusic();
    this.rumble = new Rumble(this);
    this.duckT = 0;
    this.recoilT = 0;
    this.lastImpactAt = -9;
    this.chargeRumbleT = 0;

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
    if (this.stage) this.startStage(this.stage);
    const onWake = (): void => {
      this.away = false;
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
      this.serpentShadow.render();
      this.fxLayer.render();
      this.level.render(realDt);
      this.renderLights(realDt);
      this.gradeActors();
      return;
    }
    const dt = this.feel.frame(realDt);
    this.elapsed += dt;
    this.holdWhiteLeft = FEEL.juice.killHold.maxPerFrame;
    this.duckT = Math.max(0, this.duckT - realDt);
    if (this.intro) this.updateIntro(dt);
    this.updateBossCam(dt);
    if (this.stage && !this.clearing && !this.dying && this.stage.t1 !== null && this.elapsed >= this.stage.t1) this.stageClear();
    if (this.clearing) this.updateClearing(dt);

    if (this.dying) this.updateDying(dt);
    else this.updateKnight(dt);
    if (this.ended) return;
    this.rebuildGrid();
    this.updateEnemies(dt);
    if (this.boss) this.updateBoss(dt);
    if (this.serpent || this.serpentRumble) this.updateSerpent(dt);
    if (!this.dying) this.updateAttack(dt);
    this.breakProps.update(dt, this.elapsed, this.kx, this.ky);
    this.updateHazards(dt);
    // 这一关自己的机关和场景动画（腐蚀液、齿轮、传送带和锻造锤、教学步骤……）
    this.level.update(dt, realDt);
    this.burrow.update(dt);
    if (this.ended) return;
    if (!this.dying) this.updateOrbs(dt);
    if (!this.dying) this.updatePotions(dt);
    this.updateSpawning(dt);
    this.combo.update(dt);
    this.maxCombo = Math.max(this.maxCombo, this.combo.count);
    this.draw(dt);
    this.flushKillSfx();
    const fell = this.deaths.update(dt, this.realDt, this.realDt * this.feel.slowFactor);
    this.playFallSfx(fell);
    for (const p of fell.dust) this.landDust(p.x, p.y, p.r, p.dir);
    this.updateBoots(realDt);
    this.flameLight = this.flames.update(dt, this.knight.x, this.knight.y, this.heading, this.drive.gear, this.drive.locked || !!this.dying || (!!this.intro && !this.intro.dashed), this.dying || this.intro ? 0 : this.holdForFlames(), this.bootOff && this.skatePos());
    this.trailFx.update(this.elapsed, this.skatePos(), this.drive.gear, !this.drive.locked && !this.dying && !(this.intro && !this.intro.dashed));
    this.trailFx.draw(this.elapsed, this.drive.gear);
    this.updateBody(dt);
    this.feel.motion(dt, this.knight, this.drive.gear, this.heading, this.heatColor());
    const bc = this.bossCamPos();
    if (bc) this.feel.camera(realDt, bc.x, bc.y, this.heading, 1, 0);
    else this.feel.camera(realDt, this.kx, this.ky, this.heading, this.drive.gear, this.cameraLift());
    this.blowFog(dt);
    this.atmosphere.update(dt);
    this.feel.drawMarks(realDt);
    this.feel.renderParticles();
    this.groundLayer.render();
    this.serpentShadow.render();
    this.fxLayer.render();
    this.level.render(dt);
    this.trailFx.layer.render();
    this.renderLights(realDt);
    this.gradeActors();
    this.music.apply({ gear: this.drive.gear, heatFrac: this.drive.heatFrac, locked: this.drive.locked, timeScale: this.feel.timeScale, ducked: false, punchDuck: this.duckT > 0 ? FEEL.juice.duck.mul : 1 });
    this.updateLoops();
  }

  /** 关卡自己盖在角色上面的层（锻造室进蒸汽后屏幕上那层）：统一调色在它盖住的地方不按角色调 */
  gradeCover(img: Phaser.GameObjects.Image): void {
    this.grade?.cover(img);
  }

  /** 统一调色的「哪里是角色」：骑士、怪、能量球和零件、血瓶（它们只吃一部分调色，跳得出来） */
  private gradeActors(): void {
    if (!this.grade) return;
    const list: GradeActor[] = [this.knight];
    for (const e of this.active) if (e.active && !((e.sunk ?? 0) > 0)) list.push(e.sprite);
    for (const o of this.orbs) if (o.active) list.push(o.sprite);
    for (const p of this.potions) list.push(p.img);
    this.grade.actors(list);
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

  /** 大事件：音乐压低一下（FEEL.juice.duck） */
  musicDuck(): void {
    this.duckT = FEEL.juice.duck.sec;
    // 低频冲击（打击感第二轮 ③）：大事件再垫一层低频，同一帧只响一次
    const now = this.time.now;
    if (AUDIO.has('sfx_impact_low') && now - this.lowImpactAt > 120) {
      this.lowImpactAt = now;
      this.audio.sfx('sfx_impact_low');
    }
  }
  private lowImpactAt = -1e9;

  /** 全屏闪光（设置里可以关） */
  flash(ms: number, r: number, g: number, b: number): void {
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
    // BOSS 出场镜头：骑士停在原地（停车的站姿），档位、热量、连锁、零档都冻住
    if (this.bossCam) {
      this.placeKnight(dt);
      return;
    }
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
        this.ringKick('down');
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
        this.downshiftSteam();
        // 降档：光圈收一下，镜头往前轻轻一顿
        this.shiftDipT = FEEL.shiftBeat.dip.sec;
        this.feel.punch(this.heading, FEEL.punch.downshift);
        this.rumble.play('downshift');
      }
    }

    this.tryChainHold();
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
    // 停车；或者开场里这一关要骑士站着看（锻造室开局浇铁水）
    if (this.parked || (this.intro && this.level.holdIntro?.())) speed = 0;
    let nx = this.kx + Math.cos(this.heading) * speed * moveDt;
    let ny = this.ky + Math.sin(this.heading) * speed * moveDt;
    // 场地带着走（锻造室的传送带、被锤子砸飞；只推着走，不改朝向）
    if (this.level.carry && !this.intro) {
      const f = this.level.carry(this.kx, this.ky, moveDt);
      nx += f.x;
      ny += f.y;
    }
    const c = this.arena.clamp(nx, ny, PLAYER.radius);
    this.kx = c.x;
    this.ky = c.y;
    if (this.level.confine) {
      const v = this.level.confine(this.kx, this.ky, PLAYER.radius);
      this.kx = v.x;
      this.ky = v.y;
    }
    if (this.missileT > 0) this.flyMissile(dt, c.hit);
  }

  private placeKnight(dt: number): void {
    // 滑行起伏：按整格上下动，像素不会被切开
    const B = KNIGHT_DIRS.glideBob;
    const bob = this.knightTex.startsWith(B.prefix) && !this.knight.anims.isPlaying ? Math.round(Math.sin(this.elapsed * Math.PI * 2 * B.hz)) * B.artPx * PIXEL.scale : 0;
    // 后坐（FEEL.juice.recoil）：往出刀的反方向挪几格；蓄力（FEEL.juice.charge）：长按 Shift 时压低几格。都只改画面
    const S = PIXEL.scale;
    const J = FEEL.juice;
    let ox = 0;
    let oy = 0;
    if (this.recoilT > 0) {
      this.recoilT -= this.realDt;
      ox -= Math.round(Math.cos(this.recoilDir) * J.recoil.cells) * S;
      oy -= Math.round(Math.sin(this.recoilDir) * J.recoil.cells) * S;
    }
    const hold = this.dying || this.intro ? 0 : this.holdForFlames();
    if (hold >= J.charge.from) {
      oy += J.charge.cells * S;
      this.chargeRumbleT -= this.realDt;
      if (this.chargeRumbleT <= 0) {
        this.chargeRumbleT = 0.12;
        this.rumble.play('charge', hold);
      }
    } else {
      this.chargeRumbleT = 0;
    }
    // 脚下的地板在往下沉（锻造室）：跟着往下挪，身子从脚开始被铁水吞掉（只改画面）
    const sink = this.dying ? null : (this.level.knightSink?.() ?? null);
    if (sink) {
      oy += sink.drop;
      const fr = this.knight.frame;
      this.knight.setCrop(0, 0, fr.width, Math.max(1, Math.round(fr.height * (1 - sink.under))));
    } else if (this.knight.isCropped) this.knight.setCrop();
    this.knight.setPosition(snap(this.kx) + ox, snap(this.ky) + bob + oy).setDepth(ysort(this.ky));
    // 贴图跟着跑的方向和转弯倾斜（FEEL.lean，rules/lean.ts）：以脚底为轴转，只改画面
    this.knight.setRotation(this.leanAngle(dt));
    this.flamesBehind.setDepth(this.knight.depth - 2e-4);
    this.underLayer.setDepth(this.knight.depth - 3e-4);
    // 开场在播起身图时不换图
    if (!this.intro?.art) this.faceKnight();
    // 滑行循环按档位放慢 / 加快（别的姿势照原速）
    const SR = KNIGHT_DIRS.poses.skateRate;
    if (!this.knightClip) {
      const gi = Math.max(0, this.drive.gear - 1);
      const P = KNIGHT_DIRS.poses;
      const MR = P.move.rate;
      // 新滑行和它的缓转 / 急转都按档位放快（停住那段头发飘得跟滑行一样快）；旧姿势（?oldknight）的转弯照原速
      const newTurn = !OLD_KNIGHT && (this.knightPose === P.bank.l || this.knightPose === P.bank.r || this.knightPose === P.drift.l || this.knightPose === P.drift.r);
      this.knight.anims.timeScale = this.knightPose === P.move.prefix || newTurn ? MR[Math.min(MR.length - 1, gi)]
        : this.knightPose === KNIGHT_DIRS.poses.skate ? SR[Math.min(SR.length - 1, gi)] : 1;
    }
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
    if (!NO_TURN_POSE) {
      if (this.turn.kind !== 'none') {
        const side = this.turn.side > 0 ? 'r' : 'l';
        if (this.sliding()) list.push(P.drift[side]);
        list.push(P.bank[side]);
      } else if (this.turn.recover > 0 && this.turn.recoverSide !== 0) {
        // 甩尾刚结束：先退回倾身，再回正
        list.push(P.bank[this.turn.recoverSide > 0 ? 'r' : 'l']);
      }
    }
    // 正式的移动循环（KNIGHT_DIRS.poses.move）：直行和各档都是它；转弯时照样换缓转倾身 / 急转贴地滑铲
    // （2026-11-30 Jacky：「急转慢转……人物在地上擦地、手撑地转向的这种动画也要同步进来，它是人物手感很重要的一个来源」，图照新滑行重出）
    if (!OLD_KNIGHT && this.poseReady(P.move.prefix)) {
      return list.find((pre) => this.poseReady(pre) && this.textures.exists(pre + dirName)) ?? P.move.prefix;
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

  /**
   * 清掉骑士排着的动画（起势后面 chain 的循环）。chain 排的第一段在 nextAnim，后面的才在 nextAnimsQueue，两个都要清：
   * stop() 会把排着的那段马上播起来；起势被打断换成另一套时，旧的那段还排在前面，会顶掉新排的循环
   * （2026-11-30 实测：缓转收尾那一下冒出了急转循环的第 5 帧）
   */
  private clearKnightChain(): void {
    this.knight.anims.nextAnim = null;
    this.knight.anims.nextAnimsQueue.length = 0;
  }

  /** 停骑士的动画，不放出排着的那段 */
  private stopKnightAnim(): void {
    this.clearKnightChain();
    this.knight.anims.stop();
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
    let resume: { tex: string; frame: number } | null = null;
    if (this.knightClip) {
      if (this.knight.anims.isPlaying && this.knight.anims.currentAnim?.key === this.knightClip) return;
      this.knightClip = null;
      this.knightTex = '';
      resume = this.strikeResume;
      this.strikeResume = null;
    }
    // 零档停稳：刹停的静止姿势（KNIGHT_DIRS.poses.stop），不播滑行循环（2026-11-26 Jacky：停着时不要「原地踏步」）
    const ST = KNIGHT_DIRS.poses.stop;
    // 正式那套停稳时用站姿图（poses.move.stand）；旧姿势（?oldknight）用刹停过渡里的那一帧。
    // 用新滑行时一律是站姿图：停稳那一刻姿势还是缓转 / 急转（转弯刚结束）也不落到旧的刹停图上
    const MV = KNIGHT_DIRS.poses.move;
    const single = !OLD_KNIGHT && this.poseReady(MV.prefix);
    const stopPrefix = single ? MV.stand : ST.prefix;
    if (this.zeroStopped() && this.textures.exists(stopPrefix + dirName)) {
      const tex = stopPrefix + dirName;
      if (this.knightTex !== tex || this.knightPhase !== 'stop') {
        this.stopKnightAnim();
        this.knight.setTexture(tex, single ? 0 : ST.frame).setOrigin(...originOf(tex));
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
      this.stopKnightAnim();
      this.knight.setTexture(tex, KNIGHT_DIRS.glideStill.frame);
    } else if (phase === 'out') {
      this.stopKnightAnim();
      this.knight.setTexture(tex, 0);
    } else if (this.anims.exists(key)) {
      this.clearKnightChain();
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
        // 出刀的短动作刚播完、回到出刀前那一张：接着原来播到的那一帧往下播
        const start = resume && resume.tex === tex ? resume.frame % total : sameFamily && cur && inLoop ? (cur.index - 1) % total : 0;
        this.knight.play({ key, startFrame: start });
      }
    } else {
      this.stopKnightAnim();
      this.knight.setTexture(tex, 0);
    }
    this.knight.setOrigin(...originOf(tex));
    this.knightPose = pose;
  }

  /**
   * 出刀时身上播一下短动作（KNIGHT_DIRS.poses.strike）。转弯（正换着缓转 / 急转姿势）、零档停住、上一下（或别的一次性动作）没播完时不播；
   * 八个朝向没出齐也不播（poseReady）。正在播滑行循环的话，记下它播到哪一帧，播完接着往下播
   */
  private playStrike(thrust: boolean, dir: number): void {
    if (this.knightClip || this.turn.kind !== 'none' || this.zeroStopped() || this.knightFacing === null) return;
    const S = KNIGHT_DIRS.poses.strike;
    const prefix = thrust ? S.thrust : this.slashSide > 0 ? S.back : S.fore;
    if (!this.poseReady(prefix)) return;
    // 刀往哪个朝向（0 正右，往下顺时针，和 facingSector 一样）；离面朝的朝向太远就不播（S.maxTurn）
    const nd = KNIGHT_DIRS.names.length;
    const sector = ((Math.round(dir / ((2 * Math.PI) / nd)) % nd) + nd) % nd;
    const off = Math.min((sector - this.knightFacing + nd) % nd, (this.knightFacing - sector + nd) % nd);
    if (off > S.maxTurn) return;
    const loopKey = `${this.knightTex}:loop`;
    const cur = this.knight.anims.currentFrame;
    const resume = this.knight.anims.currentAnim?.key === loopKey && cur ? { tex: this.knightTex, at: cur.index - 1 } : null;
    if (!this.playKnightClip(prefix, sector)) return;
    // 短动作播了几帧，滑行循环也当作往前走了几帧（按滑行现在的播放倍率折算不细算：差一两帧看不出来）
    const n = this.anims.get(this.knightClip!)?.frames.length ?? 0;
    this.strikeResume = resume ? { tex: resume.tex, frame: resume.at + n } : null;
  }

  /** 播一段一次性动作（KNIGHT_DIRS.poses 里的过渡、挥刀），朝向默认用现在的（出刀的短动作传刀的那个朝向）；没有这张图返回 false */
  private playKnightClip(prefix: string, facing: number | null = this.knightFacing): boolean {
    if (facing === null || this.intro || this.dying) return false;
    const tex = prefix + KNIGHT_DIRS.names[facing];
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
  /**
   * 骑士贴图这一帧倾多少（FEEL.lean）：往前倾按跑的方向和档位，转弯往弯心倒按转向角速度，弹簧跟过去（转完弯会晃一下回正）。
   * 开场、连锁斩击、灰盒、?nolean 时不倾
   */
  private leanAngle(dt: number): number {
    const C = FEEL.lean;
    const dh = wrapAngle(this.heading - this.leanPrevHeading);
    this.leanPrevHeading = this.heading;
    if (NO_LEAN || !C.enabled || this.intro || this.chain || this.knightFacing === null) {
      this.lean.a = 0;
      this.lean.v = 0;
      return 0;
    }
    const rate = dt > 1e-4 ? dh / dt : 0;
    const speedK = this.zeroStopped() ? 0 : Math.max(0, this.drive.gear) / Math.max(1, this.stats.maxGear);
    leanStep(this.lean, leanTarget(this.heading, rate, speedK, C), dt, C);
    return this.lean.a;
  }

  /**
   * 两只靴底这一帧在哪（2026-11-30 Jacky：「让骑士脚下的火花的痕迹从它的鞋上冒出，而不是在永远固定位置出现」）：
   * 查 KNIGHT_BOOTS（每一帧图里两只靴底的位置，tools/art/px_knight_boots.py 估的），换成相对骑士脚底的偏移，往它平滑地靠。
   * 左右按骑士自己的左右手分（火带两条线不会对调）；两只脚估到同一点上时左右各让开一点。没有这一帧的数据 = null
   */
  private updateBoots(realDt: number): void {
    const sp = this.knight;
    const F = FEEL.flame;
    const w = OLD_BOOTS ? null : bootPoints(sp, this.heading, F.bootSplit);
    if (!w) {
      this.bootOff = null;
      return;
    }
    // 存成相对骑士脚底的偏移（骑士在动，平滑的是脚在身上的位置）
    const t = { lx: w.lx - this.kx, ly: w.ly - this.ky, rx: w.rx - this.kx, ry: w.ry - this.ky };
    const o = this.bootOff;
    if (!o) {
      this.bootOff = t;
      return;
    }
    const k = 1 - Math.exp(-F.bootEase * realDt);
    o.lx += (t.lx - o.lx) * k;
    o.ly += (t.ly - o.ly) * k;
    o.rx += (t.rx - o.rx) * k;
    o.ry += (t.ry - o.ry) * k;
  }

  /** 两只滑轮（靴底）的世界坐标：有靴底数据就是它（updateBoots），没有就照原来的固定位置（脚底往后、左右分开） */
  private skatePos(): { lx: number; ly: number; rx: number; ry: number } {
    const o = this.bootOff;
    if (o) return { lx: this.kx + o.lx, ly: this.ky + o.ly, rx: this.kx + o.rx, ry: this.ky + o.ry };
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

  /** 降档：脚跟往身后喷一串散热蒸汽（FEEL.downshiftSteam，逐像素画；原来是一团团规矩的圆粒子） */
  private downshiftSteam(): void {
    const DS = FEEL.downshiftSteam;
    const seed = Math.floor(Math.random() * 100000);
    const dir = this.heading + Math.PI;
    const x = this.kx - Math.cos(this.heading) * FEEL.flame.back;
    const y = this.ky + FEEL.flame.lift;
    this.rasterFx.add({ x, y, layer: 'floor', holds: DS.look.frames, tones: DS.tones, build: (f) => steamRuns(DS.r, dir, seed, f, DS.look) });
  }

  /** 被炸飞的怪砸到地上扬起的一团土（FEEL.landDust，逐像素画） */
  landDust(x: number, y: number, r: number, dir: number): void {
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


  /** 骑士跑过的地方把雾吹开：速度越快，洞越大越深 */
  private blowFog(dt: number): void {
    // 流体雾：骑士和每一只在地上走的怪，都把脚边的雾往自己走的方向带（飞的、被掀到半空的不算）
    const fluid = this.atmosphere.fluid;
    if (fluid) {
      if (!this.intro && !this.dying) fluid.mover(this.knight, this.kx, this.ky, FOG_FLUID.knight.radius, FOG_FLUID.knight, dt);
      const M = FOG_FLUID.mover;
      for (const e of this.active) {
        if (!e.active || e.hop > 1 || ENEMY_SHADOW.flying.includes(e.kind)) continue;
        fluid.mover(e, e.x, e.y, Math.max(M.minRadius, e.r * M.radiusMul), M, dt);
      }
      return;
    }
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
  corePos(): { x: number; y: number; visible: boolean } {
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

  /** afterChain：连斩砍完补上的那一次升档（不放旋风斩：连斩收尾自己有一圈大斩） */
  private onUpshift(afterChain = false): void {
    if (this.ended || this.winning || this.dying) return;
    // 连锁斩击还在砍：这次升档等它砍完再升
    if (this.chain) {
      this.upAfterChain = true;
      return;
    }
    // 快过热时升档 = 导弹冲刺（火箭冲刺改造 1 级才有）：先冲出去，再就地引爆
    if (this.stats.rocketLv >= 1 && this.drive.canLaunch()) {
      this.launchMissile();
      return;
    }
    // 连锁斩击不在这里放了（2026-11-30 改成按住 Shift chainHoldSec 秒就放，见 tryChainHold）
    const shifted = this.drive.shiftUp();
    if (!shifted) return;
    this.ringKick('up');
    // 四个角的 HUD 一起闪一道光（HudScene 的 HudPulse）
    this.events.emit('hudpulse', 'up', this.drive.gear);
    this.boostT = SHIFT.upshiftBoostSec;
    this.audio.sfx('sfx_upshift', { detune: (this.drive.gear - 2) * 120 });
    // 换挡的招牌节拍：世界顿 2 帧 + 镜头往后推（像被推了一下）+ 光圈撑大再回落 + 一圈雾被吹开 + 尾部喷火花 + 冲击环。档位越高越猛
    const top = this.drive.gear === this.stats.maxGear;
    this.feel.hitstop('upshift', true);
    this.feel.punch(this.heading + Math.PI, top ? FEEL.punch.upshiftTop : FEEL.punch.upshift);
    this.rumble.play(top ? 'upshiftTop' : 'upshift');
    this.shiftPulseT = FEEL.shiftBeat.pulse.sec;
    const SF = FEEL.shiftBeat.fog;
    this.atmosphere.blow(this.kx, this.ky - 20, SF.base + SF.perGear * this.drive.gear, SF.strength, SF.life);
    // 火星往身后崩（和刀光碎掉时的火星同一种：小、白 → 黄 → 橙 → 暗红；原来是一把圆圆的大光点，像泡泡）
    const back = this.heading + Math.PI;
    const sparks = FEEL.upshiftFx.sparks.base + FEEL.upshiftFx.sparks.perGear * this.drive.gear;
    for (let i = 0; i < sparks; i++) this.feel.embers(this.kx - Math.cos(this.heading) * 10, this.ky - 6 - Math.sin(this.heading) * 10, back + (this.rng.next() - 0.5) * 1.2, 1);
    this.upshiftFx(top);
    // 旋风斩（过热斩击 1 级，2026-11-27 重做）：每次升档都在身边一圈 360° 大斩；连锁斩击触发时不放（它收尾自己有一圈）
    if (this.stats.slashLv >= 1 && !this.chain && !afterChain) this.spinSlash();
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
    this.ringKick('up');
    this.level.onSkill?.('rocket');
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
    // 坑、裂缝的红光、余烬都只留在场地里：在场地边上炸，墙上和地图外面不留痕迹（onFloor）
    this.rasterFx.add({ x, y, layer: 'ground', holds: scorchHolds, tones: SC.tones, clip: this.onFloor, build: (f) => craterRuns(craterR, craterSeed, f / (steps + 1), SC.look) });
    // 坑里的裂缝先发红，从外往里一截截灭（画在光照上面）
    const glowN = Math.max(1, Math.round((SC.glow.sec * 60) / 6));
    this.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: glowN }, () => ({ hold: 6 })), tones: SC.glow.tones, delay: 6, clip: this.onFloor, build: (f) => craterGlowRuns(craterR, craterSeed, f / glowN, SC.look) });
    // 余烬：每 6 个游戏帧看一次哪些灭了
    const EM = O.embers;
    const points = emberPoints({ r: R * EM.rMul, seed: seed + 3 }, EM.count, 1);
    const n = Math.max(1, Math.round((EM.sec * 60) / 6));
    this.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: n }, () => ({ hold: 6 })), tones: EM.tones, delay: 8, clip: this.onFloor, build: (f) => emberRuns(points, f / n) });
  }

  /** 这一点在不在场地的地面上（留在地上的痕迹只画在这里面） */
  private readonly onFloor = (x: number, y: number): boolean => this.level.arena.inside(x, y);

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
      x, y, layer: 'floor', holds: Array.from({ length: n }, () => ({ hold })), tones: GF.tones, clip: this.onFloor,
      build: (f) => groundFireRuns(spec, f, Math.max(0, (f - (n - fadeSteps)) / fadeSteps), GF.look),
    });
  }

  /** 过热爆炸。导弹冲刺引爆时 radiusMul / damageMul 更大（MISSILE） */
  private overheat(gear: number, radiusMul = 1, damageMul = 1): void {
    this.overheats++;
    this.rumble.play('overheat');
    this.musicDuck();
    this.events.emit('hudpulse', 'heat', gear);
    this.level.onOverheat?.();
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
   * 开一关（create 里调一次）：时间线跳到这一关的起点（?boss 跳到 BOSS 进场前几秒），然后播开场：骑士站起来、起跑（MAP.intro）。
   * 2026-11-28 各关拆开以后，换关不再在同一个场景里清场换图，而是整个场景重开（nextStage），所以这里只管开头
   */
  startStage(node: MapNode): void {
    this.stage = node;
    this.clearing = null;
    // 每层从 0 计时，MAP.floorSec（5:00）这一层的 BOSS 进场；刷怪时间线从这一层的 timeOffset 起
    this.floorDiff = MAP.difficulty[Math.max(0, Math.min(MAP.difficulty.length - 1, node.floor - 1))];
    this.elapsed = DEBUG.boss && node.kind !== 'start' ? MAP.floorSec - 3 : 0;
    // BOSS 试打：站起来能操作以后 afterSec 秒 BOSS 出场。巨蛇破土前地面要先震 rumbleSec 秒，提前这么多开始
    // （开场那 intro.endSec 秒里时间照走、但不会触发出场，所以一起算进去）
    if (DEBUG.bossOnly && node.kind !== 'start') {
      const lead = MAP.bosses[node.floor] === 'serpent' ? SERPENT.rumbleSec : 0;
      this.elapsed = MAP.floorSec - MAP.intro.endSec - Math.max(0, MAP.bossTest.afterSec - lead);
    }
    // 计时归零了：按 elapsed 记时间的东西一起清掉（不然旧时间戳比现在大，滑轮火带一直是刚喷出来的白芯、
    // 还会从上一层最后的位置连一条线拉到这一层的起点；擦痕同理。2026-11-25 Jacky 试玩：出村进第一层「屏幕上巨大的白色条痕迹」）
    this.trailFx.reset();
    this.skids.length = 0;
    this.skidPrev = null;
    this.lastShiftVoiceAt = -999;
    this.bossSpawned = false;
    this.boss = null;
    this.winning = false;
    // 普通模式用 SPAWN.normal 的曲线（每关从低速起刷、同屏上限、大怪限量）；关卡选择直接开的无尽照原来那套
    this.director = new SpawnDirector(
      this.floorDiff.timeOffset,
      this.level.enemies,
      this.mode === 'endless' ? undefined : this.normalCurve(this.floorDiff.timeOffset, this.floorDiff.rateMul),
    );
    // 这一关开场时要做的（教学关从这里开始教）
    this.level.begin?.();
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
    // 这一关要骑士站起来以后先看一会儿（锻造室开局浇铁水）：停在站起来那一刻，不冲出去
    if (N.t > I.riseSec && this.level.holdIntro?.()) N.t = I.riseSec;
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
    this.upAfterChain = false;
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
  /** 骑士被定在原地（教学关走进出口圈以后、BOSS 出场镜头）：不再往前跑，换成停稳的姿势 */
  parked = false;
  /** BOSS 出场镜头（BOSS_CAM）：t 开始了几秒；holdT 出场演完又看了几秒；outT 往回移了几秒（null = 还没往回）；fx, fy = 镜头盯的地方（平滑过） */
  private bossCam: { t: number; holdT: number; outT: number | null; fx: number; fy: number; inSec: number; outSec: number } | null = null;
  /** BOSS 到点了、出场镜头还没开始（正在连锁斩击、火箭冲刺，等这一招放完） */
  private bossCamWanted = false;

  /** 正在做 BOSS 出场清场（bossClear）：这时候死的怪不算进连杀 */
  private clearingForBoss = false;

  /**
   * BOSS 出场清场：场上除 BOSS 以外的怪全震死（从 (x, y) 往外倒），地上的经验零件全收掉（血瓶留着），返回震死几只。巨蛇破土、MK II 进场都用它。
   * 震死的不算进连杀数（2026-11-30 Jacky：「boss 出现的时候默认清杀所有小怪，但是不要把这个算到玩家的连杀数字上」），击杀数、图鉴、得分照算
   */
  bossClear(x: number, y: number): number {
    this.clearingForBoss = true;
    let n = 0;
    try {
      for (const e of [...this.active]) {
        if (!e.active || e.kind === 'boss') continue;
        if (this.hitEnemy(e, 1e9, Math.atan2(e.y - y, e.x - x), 0)) n++;
      }
    } finally {
      this.clearingForBoss = false;
    }
    // 地上的经验零件全收掉（连刚震死的掉的），血瓶留着（2026-11-30 Jacky：「Boss 出场之后清理地面上的所有经验值，保留血瓶」）
    for (const o of this.orbs) {
      if (!o.active) continue;
      o.active = false;
      o.sprite.setVisible(false);
    }
    return n;
  }

  /** 正在放 BOSS 出场镜头（这段时间骑士不挨打；关卡里直接扣血的机关看这个） */
  get cutscene(): boolean {
    return this.bossCam !== null;
  }

  /**
   * 打完一层（或村庄教学关）直接进下一层（2026-11-27 Jacky：「我们这个游戏取消地图」）：停掉循环音和音乐、黑一下屏，
   * 然后整个场景重开成下一关（2026-11-28 各关拆开：下一关只建它自己的东西，上一关的一件都不留）。
   * 关卡选择开的局只有教学关练完会接着进第一关（记下教学关通过、第一关进过）；走旧地图的（?map）按地图的下一个节点开
   */
  nextStage(): void {
    if (this.leaving) return;
    let data: { level: number; mode: 'normal' | 'endless' } | { node: MapNode };
    if (this.levelId !== null) {
      if (this.levelId !== 0) return;
      this.flushKills(true);
      data = { level: 1, mode: this.startMode };
    } else {
      const next = advance();
      if (!next) return;
      data = { node: next };
    }
    this.leaving = true;
    this.clearing = null;
    this.iframes = 0;
    this.controls.cancelHold();
    this.audio.stopLoops();
    this.music.stop(MUSIC_FADE.end);
    // 单轨放的曲子（村庄）不在分层引擎里，单独停
    if (this.levelDef.music.single) this.audio.stopMusic();
    const cam = this.cameras.main;
    cam.fadeOut(260, 0, 0, 0);
    cam.once(Phaser.Cameras.Scene2D.Events.FADE_OUT_COMPLETE, () => {
      this.scene.stop('hud');
      this.scene.restart(data);
    });
  }

  /**
   * 教学关练完回关卡选择（2026-11-28 Jacky：「新手教学离开场地的时候，玩家进入圈里面就应该直接把人物锁定住，
   * 然后让玩家返回到关卡选择界面，而不是直接让玩家这个人跑出地图，然后直接进入这个第一关」）：
   * 记下教学关通过，停掉循环音和音乐、黑一下屏，切到关卡选择
   */
  leaveToLevels(): void {
    if (this.leaving) return;
    this.leaving = true;
    this.flushKills(false);
    updateProgress((p) => {
      if (!p.cleared.includes(0)) p.cleared.push(0);
    });
    this.clearing = null;
    this.controls.cancelHold();
    this.audio.stopLoops();
    this.music.stop(MUSIC_FADE.end);
    if (this.levelDef.music.single) this.audio.stopMusic();
    const cam = this.cameras.main;
    cam.fadeOut(260, 0, 0, 0);
    cam.once(Phaser.Cameras.Scene2D.Events.FADE_OUT_COMPLETE, () => {
      RUN.active = false;
      this.scene.stop('hud');
      this.scene.start('levels');
    });
  }

  /** 这一关的曲子：单轨的（村庄）直接放，没有图就退回分层的主曲子；环境音循环 */
  private startLevelMusic(): void {
    const M = this.levelDef.music;
    if (M.single && AUDIO.has(M.id)) this.audio.playMusic(M.id);
    else if (!this.music.start(M.single ? 'music_main' : M.id)) this.audio.playMusic(M.single ? 'music_main' : M.id);
    if (M.ambience && AUDIO.has(M.ambience)) this.audio.setLoop(M.ambience, true);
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
    return this.parked || (this.drive.gear === 0 && this.zeroV <= MODS.zero.stopSpeed);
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
      if (this.zeroHoldT >= this.zeroChargeSec()) {
        this.zeroCharging = false;
        this.zeroFireT = 0;
        this.level.onSkill?.('zero');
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

  /**
   * 一发：在射程里最近的几只里随机挑一只，直接打中（曳光 + 枪口火 + 火花），加一点热。
   * 只打射程圈里的（2026-11-28 Jacky：「现在零档射击好像会向自己范围外的敌人射击，不要这样，只射击在这个自己射程内的」）：
   * 怪的中心要在圈里；圈里没怪这一发就不打（原来往前方空打一道光，前面圈外有怪时看着像在打圈外的），也不加热
   */
  private zeroShoot(): void {
    const Z = MODS.zero;
    const range = this.zeroReach();
    const near: Enemy[] = [];
    this.grid.forEachNear(this.kx, this.ky, range + MAX_ENEMY_R, (e) => {
      if (e.active && !e.entering && Math.hypot(e.x - this.kx, e.y - this.ky) <= range) near.push(e);
    });
    if (near.length === 0) return;
    const mx = this.kx;
    const my = this.ky - FEEL.slash.liftPx;
    near.sort((a, b) => Math.hypot(a.x - this.kx, a.y - this.ky) - Math.hypot(b.x - this.kx, b.y - this.ky));
    const e = near[Math.floor(Math.random() * Math.min(4, near.length))];
    const dir = Math.atan2(e.y - e.r * 0.5 - my, e.x - mx);
    const hx = e.x - Math.cos(dir) * e.r * 0.4;
    const hy = e.y - e.r * 0.5 - Math.sin(dir) * e.r * 0.4;
    // 4 档那种粗的突刺光，从枪口打到怪身上
    this.slashAt(mx, my, dir, Math.hypot(hx - mx, hy - my) + 10, 0, Z.beamWidth, true, 3);
    this.feel.hitSparks(hx, hy, dir, true);
    this.feel.embers(mx + Math.cos(dir) * 14, my + Math.sin(dir) * 14, dir, 2);
    this.shotFx(mx, my, hx, hy, dir, this.hitMaterial(e) === 'metal');
    // 子弹从脚边的雾里穿过去，带起一道风
    this.atmosphere.fluid?.shot(this.kx, this.ky, e.x, e.y);
    // 打 BOSS（巨蛇、MK II 的部位、机械狂人都是 kind 'boss'）伤害减半（Z.bossDamageMul）
    const dmg = gearSpec(Z.damageGear).attack.damage * this.stats.damageMul * (e.kind === 'boss' ? Z.bossDamageMul : 1);
    if (this.hitEnemy(e, dmg, dir, Z.knockback)) this.feel.punch(dir, FEEL.punch.kill1);
    this.drive.heat = Math.min(HEAT.max, this.drive.heat + Z.heatPerShot);
    this.zeroShotSfx(0.55);
    this.events.emit('strike', 'thrust');
  }

  /** 零档一发的像素特效（FEEL.shotFx）：枪口一团火光；命中点一团小火球、晚 1 帧一圈小冲击环；命中点往回崩几颗火星（金属怪多几颗） */
  private shotFx(mx: number, my: number, hx: number, hy: number, dir: number, metal: boolean): void {
    const F = FEEL.shotFx;
    // 设置里关了闪烁：不画第 1 帧的白色实心
    const skip = settings().flashes ? 0 : 1;
    const blast = (x: number, y: number, r: number, look: BlastLook): void => {
      const spec = { r, seed: ++this.fxSeed };
      this.rasterFx.add({ x, y, layer: 'fx', holds: look.frames.slice(skip), tones: F.tones, build: (f) => blastRuns(spec, f + skip, look) });
    };
    blast(mx + Math.cos(dir) * F.muzzle.fwd, my + Math.sin(dir) * F.muzzle.fwd, F.muzzle.r, F.muzzle.look);
    blast(hx, hy, F.impact.r, F.impact.look);
    const seed = ++this.fxSeed;
    this.rasterFx.add({ x: hx, y: hy, layer: 'fx', holds: F.ring.look.frames, tones: F.tones, delay: F.ring.delay, build: (f) => ringRuns({ r: F.ring.r, seed }, f, F.ring.look) });
    const back = dir + Math.PI;
    const n = F.spall + (metal ? F.metalExtra : 0);
    for (let i = 0; i < n; i++) this.feel.embers(hx, hy, back + (Math.random() * 2 - 1) * F.spallDeg * DEG, 1);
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

  /** 按住 Shift 多久放连锁斩击：MODS.slash.chainHoldSec，跟着升档时长一起缩（快速离合），永远比升档早 */
  private chainHoldSec(): number {
    return MODS.slash.chainHoldSec * (this.stats.holdThresholdSec / SHIFT.holdThresholdSec);
  }

  /**
   * 连锁斩击（过热斩击 3 级，2026-11-30 Jacky 改）：身前指示区里有怪、自己不在无敌帧、冷却好了，按住 Shift 到 chainHoldSec 就放。
   * 原来是升档那一下放，可升档先放的旋风斩会把指示区里的怪砍死，连斩用不出来。放了以后这次按住算用掉（松手不降档）
   */
  private tryChainHold(): void {
    if (this.stats.slashLv < 3 || this.chain || this.ended || this.winning || this.dying || this.missileT > 0) return;
    if (this.chainCd > 0 || this.iframes > 0 || this.drive.locked || this.drive.gear < 1) return;
    if (!this.controls.pendingTap() || this.controls.heldSec() < this.chainHoldSec()) return;
    const first = this.chainFirst();
    if (!first) return;
    this.controls.spendTap();
    this.startChain(first);
  }

  private startChain(first: Enemy): void {
    this.chain = { phase: 'hop', t: 0, fromX: this.kx, fromY: this.ky, target: first, dir: Math.atan2(first.y - this.ky, first.x - this.kx), hops: 0, hit: new Set() };
    this.missileT = 0;
    this.pendingHits.length = 0;
    this.announce('CHAIN SLASH!', COLORS.heat0, 34);
    this.level.onSkill?.('chain');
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
      // 连斩中手没松、按到了升档时长：现在补上这一档
      if (this.upAfterChain) {
        this.upAfterChain = false;
        this.onUpshift(true);
      }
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
    this.level.onSkill?.('spin');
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
      const k = Math.min(1, this.zeroHoldT / this.zeroChargeSec());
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
  die(): void {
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
    // 倒下时贴图回正（FEEL.lean 的倾斜只在跑的时候有）
    this.knight.setRotation(0);
    this.lean.a = 0;
    this.lean.v = 0;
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

  /**
   * 骑士掉进去了（锻造室：没走开、跟着地板沉进铁水）：扣 frac 成最大血量，不够扣就直接死；
   * 没死就传送到 (x, y)、无敌 invulnSec 秒（照常一闪一闪）。无敌模式（?god）不扣血、照样传送
   */
  knightPlunge(frac: number, x: number, y: number, invulnSec: number): void {
    if (this.ended || this.dying || this.winning) return;
    const loss = this.stats.maxHp * frac;
    if (!DEBUG.god) {
      if (this.hp <= loss) {
        this.hp = 0;
        this.events.emit('hudpulse', 'hurt', 0);
        this.die();
        return;
      }
      this.hp -= loss;
      this.events.emit('hudpulse', 'hurt', 0);
      this.combo.reset();
      this.feel.bigTrauma(FEEL.trauma.playerHurt);
      this.rumble.play('hurt');
      this.flash(60, 255, 90, 40);
      this.audio.sfx('sfx_player_hurt');
    }
    this.kx = x;
    this.ky = y;
    if (this.knight.isCropped) this.knight.setCrop();
    this.iframes = invulnSec;
  }

  damageKnight(amount: number): void {
    if (this.iframes > 0 || this.missileT > 0 || this.ended || this.dying || this.winning || this.bossCam || DEBUG.god) return;
    this.hp -= amount;
    this.events.emit('hudpulse', 'hurt', 0);
    // 挨打：连击清零（2026-11-25 Jacky：「玩家受到伤害之后连击数清零」；过热炸到自己不算）
    this.combo.reset();
    this.iframes = PLAYER.iframesSec;
    this.feel.bigTrauma(FEEL.trauma.playerHurt);
    this.feel.hitstop('playerHurt', true);
    this.rumble.play('hurt');
    this.musicDuck();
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
      if (!e.active) {
        e.listed = false;
        continue;
      }
      act[w++] = e;
      this.grid.insert(e);
    }
    act.length = w;
  }

  /** 同一种怪有几个外观时随机挑一个已加载的；都没加载就用第一个（会画占位块） */
  private pickEnemyTexture(id: string): string {
    // 这一关自己的怪（不在 ENEMY_TEXTURE 里）：图的编号就是 enemy_<编号>
    const t = ENEMY_TEXTURE[id] ?? `enemy_${id}`;
    if (typeof t === 'string') return t;
    const ok = t.filter((k) => this.textures.exists(k));
    // 外观只是好看，用独立的随机数，不占玩法的固定种子序列（?seed 复现时刷怪不受影响）
    return ok.length > 0 ? ok[Math.floor(Math.random() * ok.length)] : t[0];
  }

  spawnEnemy(id: string, elite: boolean, x: number, y: number): Enemy {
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
    const table: Readonly<Record<string, EnemySpec>> = this.level.enemies ?? ENEMIES;
    const spec = id === 'boss' ? null : table[id];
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
    // 小怪撞人的伤害 × 这一层的 dmgMul（MAP.difficulty；BOSS 的招不算）
    e.contact = spec ? spec.contactDamage * (this.floorDiff?.dmgMul ?? 1) : BOSS.contactDamage;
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
    e.sunk = 0;
    e.bodyShadow = false;
    e.enterDir = 0;
    e.appearT = 0;
    e.appearSec = 0;
    e.sprite.setAlpha(1);
    e.squashT = 0;
    e.jitterT = 0;
    e.actionT = 0;
    e.dustT = 0;
    e.freezeT = 0;
    e.staggerT = 0;
    e.impactT = 0;
    e.orbitFlip = false;
    if (e.sprite.anims.isPaused) e.sprite.anims.resume();
    e.baseTex = tex;
    e.sprite.anims.timeScale = 1;
    e.sprite.setTexture(tex).setVisible(true).setActive(true).clearTint();
    e.baseScale = displayScale(this, tex) * (native ? 1 : scaleMul);
    e.sprite.setScale(e.baseScale).setOrigin(...originOf(tex)).setPosition(x, y).setDepth(ysort(y));
    if (this.anims.exists(`${tex}:loop`)) e.sprite.play(`${tex}:loop`);
    if (!e.listed) {
      this.active.push(e);
      e.listed = true;
    }
    this.level.onEnemySpawned?.(e);
    return e;
  }

  /**
   * 换怪的动作图（冲锋、开炮、喷火、召唤）；action 为 null 时换回走路图。
   * 没有这张动作图就什么都不做。只播一遍的动作至少保持到播完。
   */
  enemyAction(e: Enemy, action: string | null, holdSec = 0): void {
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
      // 被砍中：自己定格几帧（不走、动画停），世界照常跑（FEEL.juice.victim）
      if ((e.freezeT ?? 0) > 0) {
        e.freezeT! -= this.realDt;
        if (e.freezeT! > 0) {
          if (!e.sprite.anims.isPaused) e.sprite.anims.pause();
          continue;
        }
        if (e.sprite.anims.isPaused) e.sprite.anims.resume();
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
      const st = this.level.steer?.(e.x, e.y) ?? null;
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
          let off = st && !st.direct ? 0 : Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1) * (e.orbitFlip ? -1 : 1);
          // 离墙保持距离（ORBIT_WALL）：原来绕圈的那一偏把蝙蝠推进墙里，一只只贴在墙上蹭。
          // 进了离墙那一圈：这一偏正往墙里带就换个方向绕（之后一直反着绕），再把朝墙的速度去掉、往里推一把
          const allow = wallAllowance(ORBIT_WALL, d);
          const clear = allow > 0 ? this.arena.clearance(e.x, e.y) : Infinity;
          const wn = clear < allow ? inwardNormal(this.arena, e.x, e.y) : null;
          if (wn && shouldFlipOrbit(toK, off, wn.nx, wn.ny)) {
            e.orbitFlip = !e.orbitFlip;
            off = -off;
          }
          const a = toK + off;
          const s = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
          // 忽快忽慢：扇翅膀的快慢跟着飞行速度
          e.sprite.anims.timeScale = s / e.speed;
          vx = Math.cos(a) * s;
          vy = Math.sin(a) * s;
          if (wn) ({ vx, vy } = keepOffWall(vx, vy, clear, wn.nx, wn.ny, allow, e.speed, ORBIT_WALL.push));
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
        case 'still':
          break;
        case 'level':
          // 这一关自己的动法（锻造室的滚轮、焊工、无人机、锅炉）
          ({ vx, vy } = this.level.moveEnemy?.(e, dt, toK, d, !st || st.direct) ?? { vx: 0, vy: 0 });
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
            // 有炮弹图的（MORTAR_SHELL）从炮口打出去：图朝右，骑士在左边时整只翻过来，炮口也跟着到左边
            const look = MORTAR_SHELL[e.kind];
            const mz = !look ? [0, 0] : !e.elite ? look.muzzle : (look.eliteMuzzle ?? [look.muzzle[0] * ELITE.scale, look.muzzle[1] * ELITE.scale]);
            const mx = mz[0] * (this.kx < e.x ? -1 : 1);
            this.hazards.push({
              kind: 'shell', x: kx, y: ky, r: RANGED.blastRadius, t: RANGED.telegraphSec, life: RANGED.telegraphSec, damage: RANGED.blastDamage * (this.floorDiff?.dmgMul ?? 1), from: e.kind,
              ...(look ? { ox: e.x + mx, oy: e.y, lift: -mz[1], arc: SHELL_FLIGHT.arc } : {}),
            });
            this.audio.sfx('sfx_mortar_fire');
            if (e.actionT <= 0) this.enemyAction(e, ENEMY_ACTIONS.fire);
          }
          break;
        }
      }
      // 挨刀踉跄（FEEL.target.staggerSec）：这一小会儿不追骑士，只被击退推着走；冲锋中的野猪不停
      if ((e.staggerT ?? 0) > 0) {
        e.staggerT! -= dt;
        if (e.state !== 'charge') {
          vx = 0;
          vy = 0;
        }
      }
      // 锻造室：站在传送带上的怪也被带着走
      if (this.level.belt) {
        const b = this.level.belt(e.x, e.y, e);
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
      if (c.hit) this.level.onEnemyWall?.(e);
      this.level.enemyClamp?.(e);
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
      if ((e.impactT ?? 0) > 0) {
        e.impactT! -= this.realDt;
        if (e.impactT! <= 0) e.sprite.setTintFill(0xffffff);
      }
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

  /** 这只怪流什么：先问关卡（锻造室全是机械 → 黑油），再按 BLOOD.kinds（哥布林 → 绿血），都没有就是红血 */
  private bloodKind(e: Enemy): BloodKind {
    return this.level.bloodOf?.(e) ?? (e.scoreKind ? BLOOD.kinds[e.scoreKind] : undefined) ?? BLOOD.kinds[e.kind] ?? 'red';
  }

  /** 挨打的声音是肉还是铁：巨蛇半血以上的体节是铁；怪表写了按怪表，没写看血（黑油 = 铁） */
  private hitMaterial(e: Enemy): 'flesh' | 'metal' {
    if (this.serpentArmored(e)) return 'metal';
    return e.spec?.hitSound ?? (this.bloodKind(e) === 'oil' ? 'metal' : 'flesh');
  }

  /**
   * 巨蛇的体节血量还在一半以上（SERPENT.segStates.half）：外壳还硬，挨打不喷血，冒火星、当一声（2026-11-30 Jacky：
   * 「体节的前 50% 生命值不应该喷血，而是打铁的声音和特效」）；打到一半以下换半血图，才开始喷绿血
   */
  private serpentArmored(e: Enemy): boolean {
    return e.scoreKind === 'serpent_seg' && e.hp > e.maxHp * SERPENT.segStates.half;
  }

  /** 命中一个敌人。返回是否打死。 */
  /** bright：这只闪纯白剪影（每刀离骑士最近的几只）；否则闪半亮的剪影。设置里关掉闪烁时一律半亮 */
  hitEnemy(e: Enemy, dmg: number, dir: number, knock: number = FEEL.target.knockback, bright = true): boolean {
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
    const armored = this.serpentArmored(e);
    e.hp -= dmg;
    e.flashT = FEEL.target.flash;
    e.squashT = FEEL.target.squashSec;
    e.jitterT = FEEL.hitstop.kill;
    e.sprite.setTintFill(bright && settings().flashes ? 0xffffff : FEEL.target.dimFill);
    const J = FEEL.juice;
    // 被砍中的自己定格（BOSS 和巨蛇的部件不停：它们不走普通的怪的移动）
    if (e.kind !== 'boss') e.freezeT = J.victim.hit;
    // 精英、BOSS 挨打：先黑剪影 1 帧再白（每秒最多两次；关了闪烁就不做）
    const nowSec = this.time.now / 1000;
    if ((e.elite || e.kind === 'boss') && settings().flashes && nowSec - this.lastImpactAt >= J.impact.minGap) {
      this.lastImpactAt = nowSec;
      e.impactT = J.impact.sec;
      e.flashT = Math.max(e.flashT, J.impact.sec + FEEL.target.flash);
      e.sprite.setTintFill(J.impact.color);
    }
    // 血（BLOOD，2026-11-28 重做）：顺着刀砍过去的方向喷一股；木头人还是崩草屑（老的小点）
    if (e.kind === 'dummy') this.feel.bleed(e.x, e.y - e.r * 0.5, dir, Phaser.Math.Between(...FEEL.blood.hit), this.bloodColor(e));
    else if (armored) {
      // 巨蛇半血以上的体节：打在硬壳上，迎着刀冒火星、当一声（和打不动的蛇头同一套），不喷血
      this.feel.hitSparks(e.x - Math.cos(dir) * e.r * 0.6, e.y - e.r * 0.4 - Math.sin(dir) * e.r * 0.6, dir + Math.PI, false);
      const now = this.time.now / 1000;
      if (now - this.clangAt > 0.15) {
        this.clangAt = now;
        this.sfxOr('sfx_serpent_clang', 'sfx_prop_hit', { volume: 0.5 });
      }
    } else this.blood.hit(e.x, e.y, e.r, dir, this.bloodKind(e), this.drive.gear >= BLOOD.heavyGear);
    if (e.kind === 'dummy') {
      // 木头人：每下崩几根草和木屑，铁桶头「当」一声
      this.feel.burst(e.x, e.y - e.r, 5, [0xd8b45a, 0xe8c870, 0x8a5a30]);
      this.sfxOr('sfx_dummy_hit', 'sfx_prop_hit', { volume: 0.7 });
      // 美术的挨打 5 帧：一震歪过去、弹回来过头、回正，再接回站着晃的循环（每挨一下从头播）
      if (e.hp > 0) this.enemyAction(e, 'hit');
    }
    if (e.kind !== 'boss' && e.kind !== 'dummy') {
      // 按体重推开、踉跄一下（rules/feel.ts 的 hitPush）
      const T = FEEL.target;
      const push = hitPush(knock, e.spec?.knockMul ?? T.knockDefault, e.elite, T.staggerSec, T.eliteKnock);
      e.kvx += Math.cos(dir) * push.speed;
      e.kvy += Math.sin(dir) * push.speed;
      e.staggerT = Math.max(e.staggerT ?? 0, push.stagger);
    }
    if (e.hp <= 0) {
      this.killEnemy(e, dir);
      return true;
    }
    return false;
  }

  /** 没炸死的被这次爆炸（deathWave）的冲击波推开：等冲击波推到才动（和倒下的同一个节奏），BOSS 不推 */
  shoveEnemy(e: Enemy): void {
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

  killEnemy(e: Enemy, dir = Math.atan2(e.y - this.ky, e.x - this.kx)): void {
    e.active = false;
    e.sprite.setVisible(false).setActive(false).stop();
    e.glow?.setVisible(false);
    this.kills++;
    const sk = e.scoreKind ?? e.kind;
    this.killKinds[sk] = (this.killKinds[sk] ?? 0) + 1;
    // BOSS 出场清场震死的不算进连杀（bossClear）；击杀数、图鉴、得分照算
    const milestone = this.clearingForBoss ? null : this.combo.kill();
    this.score.kill(sk, e.elite, this.combo.count);
    if (milestone) {
      this.announce(`${milestone} COMBO!`, COLORS.comicYellow, 44);
      this.audio.voice(VO.combo(milestone), VO_PRIORITY.mid);
    }
    // 击杀声不在这里放：这一帧死的攒起来，帧末按只数放一声（flushKillSfx）
    this.frameKills.n++;
    if (e.r > 28) this.frameKills.big = true;
    // 这一关自己的 BOSS 的部位（MK II 的脚、驾驶舱）：关卡模块处理，不算整只 BOSS 倒下
    if (e.kind === 'boss' && this.level.bossPartKilled?.(e, dir)) return;
    // 巨蛇的一节身体：断开、补位、掉零件（蛇头死了照下面 BOSS 的死法走）
    if (this.serpent && this.serpentPartKilled(e, dir)) return;
    if (e.kind === 'boss') {
      this.feel.burst(e.x, e.y, 120, [0xffffff, COLORS.heat0, COLORS.toxic]);
      this.feel.death(e.x, e.y, dir, true);
      this.feel.bigTrauma(FEEL.trauma.bossDeath);
      this.feel.hitstop('bossDeath');
      this.feel.slowmo('bossDeath');
      this.rumble.play('bossDeath');
      this.musicDuck();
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
    // 砍死的先保持白闪停几帧再倒（FEEL.juice.killHold；一帧最多几只，爆炸炸死的不白）
    const holdWhite = !W && settings().flashes && this.holdWhiteLeft > 0;
    if (holdWhite) this.holdWhiteLeft--;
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
      delay: W ? ringArrival(Math.hypot(e.x - W.x, e.y - W.y) / Math.max(1, W.r), FEEL.overheatFx.ring.look.frames, W.ringDelay) : (holdWhite ? FEEL.juice.killHold.sec : 0) + staggerDelay(Math.random(), ENEMY_DEATH.staggerFrames),
      big: e.elite || e.r > 28, flash: settings().flashes, launch, r: e.r, holdWhite, impactSec: e.impactT ?? 0,
      // 木头人：原地碎掉（桩脚插在地上不动），残骸不变灰
      ...(e.kind === 'dummy' ? { slide: 0, launch: null, keepColor: true } : {}),
    });
    this.feel.death(e.x, e.y, dir, e.elite);
    if (e.kind === 'dummy') this.feel.bleed(e.x, e.y - e.r * 0.5, dir, Phaser.Math.Between(...FEEL.blood.kill), this.bloodColor(e), 80);
    else this.blood.kill(e.x, e.y, e.r, dir, this.bloodKind(e), e.elite, this.drive.gear >= BLOOD.heavyGear);
    // 档位表那把剑上沾的血：最近杀的这一只流什么
    this.killBlood = this.bloodKind(e);
    if (e.elite) {
      this.feel.bigTrauma(FEEL.trauma.eliteKill);
      this.feel.hitstop('eliteKill', true);
      this.feel.slowmo('eliteKill');
      this.rumble.play('eliteKill');
      this.musicDuck();
    }
    if (this.feel.noteKill()) this.announce('MULTI KILL!', COLORS.comicYellow, 38);
    // 这一关要不要管这只怪倒下（教学关数木头人；教完以后练习刷的不掉零件）
    const noDrops = this.level.onEnemyKilled?.(e) ?? false;
    if (e.kind === 'dummy') {
      // 打碎：草和木屑崩一大把，铁桶滚出去
      this.feel.burst(e.x, e.y - e.r, 22, [0xd8b45a, 0xe8c870, 0x8a5a30, 0x5a3418, 0x8a909a]);
      this.sfxOr('sfx_dummy_break', 'sfx_prop_break', { volume: 0.9 });
    }
    // 关卡结束清场杀的不掉零件（2026-11-25 Jacky：清场「所有的这个钱都吸到我身上……就会疯狂的升级」）
    if (this.clearing) return;
    // 教完以后自由练习刷的木头人不掉零件：木头人刷不完，掉的话就能在村里刷等级带进地牢
    if (noDrops) return;
    // 血瓶（POTION）：按这只怪掉多少能量算概率，精英另有一份概率（rules/potion.ts）
    if (this.rng.next() < potionChance(e.elite, e.energy, POTION)) this.dropPotion(e.x, e.y);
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
    // 攻速升级（attackSpeedMul）和过热斩击（越热出刀越快）叠在一起
    this.attackT = (atk.interval * attackIntervalMul(this.stats.slashLv, this.drive.heatFrac, this.drive.locked, MODS.slash.hotMul, MODS.slash.lockedMul)) / this.stats.attackSpeedMul;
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
    this.lastStrikeKills = 0;
    // 命中音按离骑士最近的那只算肉还是铁（FEEL.target.hitSfx）
    const firstMat = victims.length > 0 ? this.hitMaterial(victims[0]) : 'flesh';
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
      this.lastStrikeKills = killed;
      this.rumble.play(killed >= FEEL.slowmo.massKill.slash[0].kills ? 'massKill' : killed > 0 ? 'kill' : 'hit');
      // 骑士后坐：高档砍中东西，骑士的图往反方向一顿（只改画面）
      const RC = FEEL.juice.recoil;
      if (this.drive.gear >= RC.fromGear) {
        this.recoilT = RC.frames / 60;
        this.recoilDir = dir;
      }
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
    // 刀光打中东西：在最亮那一刻多停一下，陪着被砍的怪定格
    if (hits > 0) {
      const f = this.fx[this.fx.length - 1];
      if (f?.kind === 'smear') {
        f.holdAt = FEEL.juice.victim.slashHoldAt;
        f.hold = FEEL.juice.victim.slashHold;
      }
    }
    if (atk.wave) this.addFx({ kind: 'smear', x: this.kx, y: this.ky - SL.liftPx, dir, r: waveReach, half: 0, life, color: 0xffffff, len: 1, side: 1, tone: -1, width: SL.waveWidth, seed: ++this.slashSeed });
    this.audio.sfx(SLASH_SFX[atk.kind]);
    // 左下角的档位表跟着出刀：剑身亮一下 / 枪口冒火
    this.events.emit('strike', atk.kind);
    // 骑士挥刀（上一刀、换挡过渡没播完就不打断）；playSlash 关着时骑士只播移动动画（旧姿势 ?oldknight 的那套 6 帧挥刀）
    if (OLD_KNIGHT && KNIGHT_DIRS.poses.playSlash && !this.knightClip && this.turn.kind === 'none') this.playKnightClip(KNIGHT_DIRS.poses.slash);
    // 出刀的短动作（KNIGHT_DIRS.poses.strike）：横砍跟着刀光左右交替（slashSide > 0 = 从自己的左手边挥向右手边 = 反手），突刺往前刺
    else if (!OLD_KNIGHT && !NO_STRIKE) this.playStrike(thrust, dir);
    // 刀风把刀光那一块的雾吹开（流体雾：整个扇形里的雾被往外扇）
    const FS = ATMOSPHERE.fog.slash;
    if (this.atmosphere.fluid) this.atmosphere.fluid.gust(this.kx, this.ky, dir, reach, atk.arcDeg);
    else this.atmosphere.blow(this.kx + Math.cos(dir) * reach * 0.6, this.ky + Math.sin(dir) * reach * 0.6, reach * FS.radiusMul, FS.strength, FS.life);
    // 一次挥刀不管打中几只，只播一声命中，打中越多越响
    if (hits > 0) this.sfxOr(FEEL.target.hitSfx[firstMat], FEEL.target.hitSfx.fallback, { volume: Math.min(1.4, 0.8 + hits * 0.05) });
    // 击杀确认音（打击感第二轮 ③）：这一刀砍死了东西再脆脆地响一声，砍死得多稍响一点；音效没到就不放
    if (this.lastStrikeKills > 0 && AUDIO.has('sfx_kill_confirm')) this.audio.sfx('sfx_kill_confirm', { volume: Math.min(1.2, 0.8 + this.lastStrikeKills * 0.05) });
  }

  // ———————————————————————————— 地面危险 ————————————————————————————

  /** 新声音还没做出来时退回旧的 */
  sfxOr(id: string, fallback: string, opts: { detune?: number; volume?: number } = {}): void {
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
    if (!this.breakProps.hasBreakArt(p)) this.feel.death(p.x, my, dir, false);
    const loot = p.state!.loot(() => this.rng.next());
    for (let i = 0; i < loot.small + loot.big; i++) {
      const a = this.rng.range(0, TAU);
      const d = this.rng.range(6, BREAK.scatterPx);
      this.dropOrb(p.x + Math.cos(a) * d, p.y - 6 + Math.sin(a) * d * 0.6, i < loot.big ? ORB_SPRITE.bigValue : 1);
    }
    if (spec.explodes) this.explodeProp(p.x, my, p);
    // 别的关替换的物件（manifest 的 replaces）照它替的那件出声
    else this.sfxOr((ART.get(p.id)?.replaces ?? p.id) === 'prop_px_gearbox' ? 'sfx_gearbox_break' : 'sfx_crate_break', 'sfx_kill_big', { volume: 0.8 });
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
        // 有爆炸图的播图 + 一下毒绿的光；没有的照旧闪一圈洋红
        if (this.shells.land(h.x, h.y, h.from)) {
          const BL = SHELL_FLIGHT.blastLight;
          this.blastLights.push({ x: h.x, y: h.y, t: BL.sec, life: BL.sec, r: BL.radius, color: COLORS.toxic, k: BL.intensity });
        } else {
          this.addFx({ kind: 'ring', x: h.x, y: h.y, r: h.r, life: 0.25, color: COLORS.danger });
        }
        this.audio.sfx('sfx_mortar_land');
        this.level.onShellLanded?.(h.x, h.y, h.from);
      } else if (h.kind === 'spit' && h.t <= 0) {
        // 巨蛇的酸团落地：炸开，留一滩酸
        const P = SERPENT.spit;
        if (Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius) this.damageKnight(h.damage);
        // 有溅开的图就播图（MORTAR_SHELL.serpent），没有照旧闪一圈绿
        const splashed = this.playOnce(MORTAR_SHELL.serpent?.blastId ?? '', h.x, h.y);
        if (!splashed) this.addFx({ kind: 'ring', x: h.x, y: h.y, r: h.r, life: 0.25, color: COLORS.toxic });
        this.feel.burst(h.x, h.y, splashed ? 5 : 10, [COLORS.toxic, 0x3a8a1a, 0xc8ff9a]);
        this.sfxOr('sfx_serpent_splat', 'sfx_mortar_land', { volume: 0.8 });
        // 留一摊毒液：这一关有同一种液体就交给这一关（第一关：和地上的毒池一个样、一个规矩，冒毒气）；不接就照旧画一摊占位
        if (!this.level.venomSplat?.(h.x, h.y, P.puddleR, P.puddleSec)) {
          this.hazards.push({ kind: 'puddle', x: h.x, y: h.y, r: P.puddleR, t: P.puddleSec, life: P.puddleSec, damage: P.puddleDps, tick: 0 });
        }
      } else if (h.kind === 'puddle') {
        // 酸滩：站在里面每 0.5 秒掉一次血（damage 是每秒）
        h.tick = (h.tick ?? 0) - dt;
        if (h.tick <= 0 && Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius * 0.4) {
          h.tick = 0.5;
          this.damageKnight(h.damage * 0.5);
        }
      } else if (h.kind === 'burn') {
        // 还没出场的（钻地的巨蛇体节、刚刷出来的）、打不动的（巨蛇出场、蛇头）不烧——原来直接扣血，绕过了无敌
        this.grid.forEachNear(h.x, h.y, h.r + MAX_ENEMY_R, (e) => {
          if (e.active && !e.entering && !e.invuln && Math.hypot(e.x - h.x, e.y - h.y) < h.r + e.r) {
            e.hp -= h.damage * this.stats.damageMul * dt;
            if (e.hp <= 0) this.killEnemy(e);
          }
        });
      }
      if (h.t <= 0) this.hazards.splice(i, 1);
    }
  }

  // ———————————————————————————— 腐蚀液 ————————————————————————————








  // ———————————————————————————— 能量球 ————————————————————————————

  dropOrb(x: number, y: number, value: number): void {
    let o = this.orbs.find((o) => !o.active);
    if (!o) {
      // 2026-11-24「光」：能量球不再画在光照上面（怪堆里最亮的 0.5% 像素有八九成是能量球，调研 10），改到站立物体下面、只吃主光照：
      // 暗处约半亮，灯下全亮，比骑士和怪暗一档
      // 2026-11-28 改到贴地流体雾下面（DEPTH.onGround），雾会盖住
      const orbDepth = !this.lighting ? 3 : OLD_LIGHT ? LIGHTING.depth + 1 : DEPTH.onGround;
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

  private dropPotion(x: number, y: number): void {
    const real = this.textures.exists(POTION.id);
    const tex = real ? POTION.id : this.potionPlaceholder();
    const img = this.add.sprite(snap(x), snap(y), tex).setOrigin(...(real ? originOf(POTION.id) : [0.5, 1])).setScale(real ? displayScale(this, POTION.id) : 1).setDepth(ysort(y));
    // 美术的图带 4 帧待机闪光（manifest 的循环动画）
    const anim = `${POTION.id}:loop`;
    if (real && this.anims.exists(anim)) img.play({ key: anim, startFrame: Math.floor(Math.random() * 4) });
    this.potions.push({ x, y, t: 0, img });
  }

  /** 血瓶的图没到前的占位块（一块带 1 格黑边的色块，美术会话的图到了自动换掉） */
  private potionPlaceholder(): string {
    const id = 'pickup_potion__placeholder';
    if (this.textures.exists(id)) return id;
    const s = PIXEL.scale;
    const g = this.make.graphics({}, false);
    g.fillStyle(0x000000, 1).fillRect(0, 0, 10 * s, 12 * s);
    g.fillStyle(POTION.placeholderColor, 1).fillRect(s, s, 8 * s, 10 * s);
    g.generateTexture(id, 10 * s, 12 * s);
    g.destroy();
    return id;
  }

  /** 血瓶：到时间消失（最后几秒一闪一闪）；没满血时骑士走到旁边就捡起来回血 */
  private updatePotions(dt: number): void {
    const P = POTION;
    const reach = P.pickR * this.stats.pickupMul + PLAYER.radius;
    for (let i = this.potions.length - 1; i >= 0; i--) {
      const p = this.potions[i];
      p.t += dt;
      const left = P.lifeSec - p.t;
      if (left <= 0) {
        p.img.destroy();
        this.potions.splice(i, 1);
        continue;
      }
      p.img.setVisible(left > P.blinkSec || Math.floor(left * 6) % 2 === 0);
      if (this.hp <= 0 || this.hp >= this.stats.maxHp) continue;
      if (Math.hypot(this.kx - p.x, this.ky - p.y) > reach) continue;
      this.hp = Math.min(this.stats.maxHp, this.hp + this.stats.maxHp * P.healFrac);
      this.feel.sparkle(p.x, p.y - 12, 12, [0xffffff, P.placeholderColor]);
      this.sfxOr('sfx_potion', 'sfx_heal_tick', { volume: 0.9 });
      p.img.destroy();
      this.potions.splice(i, 1);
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

  /** 改装台关掉、游戏接着跑之前要做的（关卡给的：比如把骑士转开，免得一关掉又开进圈里） */
  private workbenchClose: (() => void) | null = null;

  /**
   * 练武场改装台（村庄关卡开进圈时调；2026-11-28 Jacky：「玩家可以在这个控制台上自由改装自己的背包，包括所有的技能和升级」）：
   * 游戏停住、HUD 弹改装面板（src/game/workbenchPanel.ts）。只在这一局有效：换关整个场景重开，升级从零开始
   */
  openWorkbench(onClose?: () => void): void {
    if (this.ended || this.dying || this.intro || this.parked) return;
    this.workbenchClose = onClose ?? null;
    this.controls.cancelHold();
    this.controls.enabled = false;
    this.setDucked(true);
    this.scene.pause();
    this.events.emit('workbench');
  }

  /** 改装台：现在每条几级 */
  upgradeLevels(): Record<string, number> {
    return this.book.levels();
  }

  /** 改装台：把一条调到 lv 级，属性从零重算（能往下调）；练武场里顺手回满血，档位夹回现在能挂的范围 */
  setUpgradeLevel(id: string, lv: number): void {
    this.book.set(id, lv);
    Object.assign(this.stats, statsFor(this.book));
    this.hp = this.stats.maxHp;
    const d = this.drive;
    if (d.gear > this.stats.maxGear) d.gear = this.stats.maxGear;
    if (d.gear < d.minGear) d.gear = d.minGear;
  }

  /** 改装台关掉：接着跑 */
  closeWorkbench(): void {
    this.workbenchClose?.();
    this.workbenchClose = null;
    this.setDucked(false);
    this.controls.enabled = !this.parked;
    this.scene.resume();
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
    this.controls.enabled = !this.parked;
    this.scene.resume();
  }

  // ———————————————————————————— 刷怪与 BOSS ————————————————————————————

  /** 普通模式的刷怪曲线（SPAWN.normal）：from = 这一关在时间线上从第几秒起（按开打后的分钟数涨），mul = 这一层的 rateMul */
  private normalCurve(from: number, mul: number): SpawnCurve {
    const N = SPAWN.normal;
    return { base: N.base, perMinute: N.perMinute, max: N.max, maxAlive: N.maxAlive, from, mul };
  }

  /** 这一关第几秒 BOSS 进场（关卡 = MAP.floorSec；调试直接开局 = BOSS.appearAt） */
  private floorLen(): number {
    return this.stage ? MAP.floorSec : BOSS.appearAt;
  }

  private updateSpawning(dt: number): void {
    if (this.intro || this.clearing || this.level.ownSpawns || this.leaving) return;
    // 无尽模式（关卡选择开的局）：不出 BOSS，刷怪不停；从进无尽那一刻起越来越多、越来越硬（ENDLESS，规则在 rules/score.ts endlessScale）
    const endless = this.mode === 'endless' && this.levelId !== null;
    if (endless) {
      const k = endlessScale((this.elapsed - this.endlessAt) / 60, SPAWN.maxRate, SPAWN.maxAlive, ENDLESS);
      this.director.limits = { maxRate: k.maxRate, maxAlive: k.maxAlive, eliteEvery: k.eliteEvery };
      this.endlessHpMul = k.hpMul;
      const orders = this.director.update(this.elapsed + (this.floorDiff?.timeOffset ?? 0) + this.timelineShift, dt, this.active.length, this.rng);
      for (const o of orders) this.spawnAtEdge(o.id, o.elite);
      return;
    }
    if (!this.bossSpawned && this.elapsed >= this.floorLen()) {
      this.bossSpawned = true;
      this.bossCamWanted = true;
      this.announce('BOSS INCOMING!', COLORS.danger, 52);
      this.audio.sfx('sfx_boss_intro');
      this.audio.voice(VO.bossIncoming, VO_PRIORITY.high);
      // 这一关自己出 BOSS（锻造室的 MK II）；第一关是污泥巨蛇（MAP.bosses），其余照旧是机械狂人
      if (this.level.startBoss?.()) {
        // 关卡模块接管
      } else if (this.floorBoss() === 'serpent') this.startSerpent();
      else this.spawnAtEdge('boss', false);
    }
    // BOSS 试打（?bossonly）：BOSS 出场前也不刷小怪
    if (!this.bossSpawned && !DEBUG.bossOnly) {
      // 普通模式：出怪顺序按比例压进这一关的时长（原来 10 分钟的时间线 → 五分钟，MAP.timelineSec）；刷怪密度、精英照真实时间
      const off = this.floorDiff?.timeOffset ?? 0;
      const tAppear = off + (this.elapsed * MAP.timelineSec) / this.floorLen();
      // 场上每种现在几只（大怪限量用，ENEMIES 的 maxAlive）
      const aliveOf: Record<string, number> = {};
      for (const e of this.active) if (e.active) aliveOf[e.kind] = (aliveOf[e.kind] ?? 0) + 1;
      const orders = this.director.update(this.elapsed + off, dt, this.active.length, this.rng, tAppear, aliveOf);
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
  private spawnAtEdge(id: string, elite: boolean): Enemy {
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
    // 结算界面要点按钮：换回指针、放开鼠标（2026-11-28 Jacky：「胜利之后光标没有显示」——结算后 update 不再画方向圈，
    // 原来只有倒地那几秒会切回指针，通关不会）
    this.setCursor('menu');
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
    // BOSS 试打不动存档（不记最高分、通关、图鉴）
    if (lv !== null && !DEBUG.bossOnly) {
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
    if (id === null || DEBUG.bossOnly) return;
    updateProgress((p) => {
      if (!p.entered.includes(id)) p.entered.push(id);
    });
  }

  /** 这一局杀过的怪并进图鉴存档；cleared：这一关（普通模式）算打通了 */
  private flushKills(cleared: boolean): void {
    // BOSS 试打不动存档
    if (DEBUG.bossOnly) {
      this.killKinds = {};
      return;
    }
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
    // 无尽节奏不动（2026-11-28 Jacky）：普通关压短了（MAP.floorSec），无尽从原来 10 分钟那一刻的时间线接上，怪种、刷怪密度和改之前一样
    this.timelineShift = Math.max(0, MAP.timelineSec - this.floorLen());
    this.director = new SpawnDirector(this.elapsed + (this.floorDiff?.timeOffset ?? 0) + this.timelineShift, this.level.enemies);
    this.controls.enabled = true;
    this.knight.clearTint();
    this.iframes = 1.5;
    this.audio.stopMusic();
    if (!this.music.start('music_main')) this.audio.playMusic('music_main');
    this.announce('ENDLESS MODE', COLORS.danger, 48);
    this.sfxOr('sfx_endless_start', 'sfx_boss_intro', { volume: 0.8 });
  }

  // ———————————————————————————— 画面 ————————————————————————————

  /**
   * 在 (x, y) 播一遍一次性的特效图，播完自己收掉。图没加载 = 什么都不画、返回 false（调用的地方自己画占位）。
   * 有发光层（编号 + '_glow'，同帧同锚点）的：本体按脚底 y 排前后、和场景一起被光照压暗，发光层画在光照图上面、每帧跟着本体换帧
   * （巨蛇的酸液溅开、喷酸，美术会话 2026-11-30 照甲虫炮弹的规矩分的层）；没有发光层的整张画在光照图上面、自己发光（爆炸那种）
   */
  playOnce(tex: string, x: number, y: number): boolean {
    if (!this.textures.exists(tex)) return false;
    const glowId = `${tex}_glow`;
    const hasGlow = this.textures.exists(glowId);
    const sp = this.add.sprite(snap(x), snap(y), tex).setOrigin(...originOf(tex)).setScale(displayScale(this, tex))
      .setDepth(hasGlow ? ysort(y) + 0.002 : LIGHTING.depth + 1.2);
    const glow = hasGlow
      ? this.add.sprite(snap(x), snap(y), glowId).setOrigin(...originOf(glowId)).setScale(displayScale(this, glowId)).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting)
      : null;
    if (this.anims.exists(`${tex}:loop`)) {
      if (glow) sp.on(Phaser.Animations.Events.ANIMATION_UPDATE, () => glow.setFrame(sp.frame.name));
      sp.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => {
        sp.destroy();
        glow?.destroy();
      });
      sp.play(`${tex}:loop`);
    } else {
      this.time.delayedCall(400, () => {
        sp.destroy();
        glow?.destroy();
      });
    }
    return true;
  }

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

    this.level.drawGround?.(gg);
    this.drawSkids(gg);
    const view = this.cameras.main.worldView;
    this.blood.update(dt);
    this.blood.drawGround(gg, view);
    this.blood.drawDrops(view);
    this.drawGrounding(gg);
    // 被炸飞的怪在空中时，地上一块影子（越高越小）
    const AS = ENEMY_DEATH.airShadow;
    this.deaths.airborne((x, y, r, h) => {
      const w = Math.max(4, r * AS.widthMul * (1 - Math.min(0.6, h / 160)));
      gg.fillStyle(0x000000, AS.alpha).fillEllipse(snap(x), snap(y), snap(w * 2), snap(w * 0.7));
    });
    // 站在地上的怪：脚下的接地影子（ENEMY_SHADOW）。贴着这一帧画出来的脚（有的动作帧身子画得比锚点高），
    // 野猪、甲虫这种大身子再往身子底下挪一点、窄一点（ENEMY_SHADOW.body，2026-11-28 Jacky：「像是飘在空中一样」）
    const ES = ENEMY_SHADOW;
    for (const e of this.active) {
      // 没显示的（还在地底的巨蛇体节）、还沉在洞里的不画。2026-11-29 Jacky：洞「好像浮在天空上一样」——还没出洞的十几节都叠在洞口那一点，
      // 每节一团 40% 的黑影，叠成一整片黑，正好露在洞口前沿下面的地上，洞沿的石板像悬在一片黑上面（这片黑在加洞之前就有，原来被当成了「洞」）
      if (!e.active || e.hop > 1 || (e.sunk ?? 0) > 0 || !e.sprite.visible || e.bodyShadow) continue;
      const fly = ES.flying.includes(e.kind);
      const body = fly ? undefined : ES.body[e.kind];
      const w = e.r * (fly ? ES.flyWidthMul : body?.widthMul ?? ES.widthMul);
      const gy = fly ? e.y + ES.dy : feetY(e.sprite, e.y) + ES.dy - (body ? body.lift * Math.abs(e.sprite.scaleY) : 0);
      gg.fillStyle(0x000000, (fly ? ES.flyAlpha : ES.alpha) * this.appearAlpha(e)).fillEllipse(snap(e.x), snap(gy), snap(w * 2), snap(w * 2 * ES.hMul));
    }
    // 被冲击波推得跳起来的活怪：同样一块影子
    for (const e of this.active) {
      if (!e.active || e.hop <= 1) continue;
      const w = Math.max(4, e.r * AS.widthMul * (1 - Math.min(0.6, e.hop / 160)));
      gg.fillStyle(0x000000, AS.alpha).fillEllipse(snap(e.x), snap(e.y), snap(w * 2), snap(w * 0.7));
    }
    this.drawSerpentShadow();
    this.drawMods(dt, this.realDt, g);
    this.drawSteerRing(g);
    this.drawBossPointer(g);
    this.drawZeroCooldown(g);
    // 游戏进行中藏起鼠标；倒地后（结算界面要点按钮）换回指针
    this.setCursor(this.dying || this.away ? 'menu' : 'game');
    this.level.drawFx?.(g);
    this.rasterFx.update(dt, this.realDt);
    this.rasterFx.draw({ fx: g, under: this.underG, floor: this.floorG, ground: gg });
    this.spinFx.update(this.realDt);
    this.spinFx.draw(g);

    // 地面预警（洋红 = 危险）；2026-11-24 整体调淡（FEEL.telegraph）
    const TG = FEEL.telegraph.alphaMul;
    this.shells.begin();
    for (const h of this.hazards) {
      if (h.kind === 'shell') {
        const p = 1 - h.t / h.life;
        // A3：虚线圈 + 里面一圈细实线随时间长大
        this.dashedCircle(gg, h.x, h.y, h.r, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(h.x, h.y, Math.max(2, h.r * p));
        // 看得见的炮弹（MORTAR_SHELL）：图由 MortarShells 摆，这里在地上画它的影子（越高越小）
        const at = h.ox !== undefined ? this.shells.place(h, { x: h.x, y: h.y, ox: h.ox, oy: h.oy ?? h.y, lift: h.lift ?? 0, arc: h.arc ?? 0, t: h.t, life: h.life, from: h.from }) : null;
        if (at) {
          const SS = SHELL_FLIGHT.shadow;
          const m = 1 - (1 - SS.minMul) * Math.min(1, at.h / SS.fadeH);
          gg.fillStyle(0x000000, SS.alpha).fillEllipse(snap(at.gx), snap(at.gy), snap(SS.w * m), snap(SS.h * m));
        }
      } else if (h.kind === 'spit') {
        // 巨蛇的酸团：落点预警（敌人攻击用洋红）+ 一团绿酸沿抛物线飞过去
        const p = 1 - h.t / h.life;
        this.dashedCircle(gg, h.x, h.y, h.r, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(h.x, h.y, Math.max(2, h.r * p));
        const ox = h.ox ?? h.x;
        const oy = h.oy ?? h.y;
        // 有酸团的图（MORTAR_SHELL.serpent）：图由 MortarShells 摆，这里在地上画它的影子；没有照旧画三个叠的绿圆
        const at = this.shells.place(h, { x: h.x, y: h.y, ox, oy, lift: 0, arc: SERPENT.spit.arc, t: h.t, life: h.life, from: 'serpent' });
        if (at) {
          const SS = SHELL_FLIGHT.shadow;
          const m = 1 - (1 - SS.minMul) * Math.min(1, at.h / SS.fadeH);
          gg.fillStyle(0x000000, SS.alpha).fillEllipse(snap(at.gx), snap(at.gy), snap(SS.w * m), snap(SS.h * m));
        } else {
          const gx = ox + (h.x - ox) * p;
          const gy = oy + (h.y - oy) * p - SERPENT.spit.arc * 4 * p * (1 - p);
          g.fillStyle(0x000000, 1).fillCircle(snap(gx), snap(gy), 11);
          g.fillStyle(0x3a8a1a, 1).fillCircle(snap(gx), snap(gy), 9);
          g.fillStyle(COLORS.toxic, 1).fillCircle(snap(gx - 2), snap(gy - 2), 5);
        }
      } else if (h.kind === 'puddle') {
        // 酸滩：快干的时候一格格变淡
        const a = Math.min(1, h.t / 0.8);
        gg.fillStyle(0x000000, 0.5 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2 + 4), snap(h.r * 1.2 + 4));
        gg.fillStyle(0x2e6e14, 0.75 * a).fillEllipse(snap(h.x), snap(h.y), snap(h.r * 2), snap(h.r * 1.2));
        gg.fillStyle(COLORS.toxic, 0.45 * a).fillEllipse(snap(h.x - h.r * 0.2), snap(h.y - h.r * 0.1), snap(h.r * 1.1), snap(h.r * 0.55));
      }
      // 烧地的火由 rasterFx 画（addBurn）
    }
    this.shells.end();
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
    // 固定的椭圆影子只在没有正式图（灰盒）、关了剪影影子（?noshadows）或者对比开关 ?oldshadow 时画；
    // 平时骑士投这一帧的剪影（knightCaster，2026-11-30 Jacky：「人物的动作幅度很大，现在的阴影很多时候起到了反作用」）
    const shadowY = this.knightFacing === null ? KNIGHT_DIRS.greyboxShadowOffsetY : KNIGHT_DIRS.shadowOffsetY;
    if (!this.knightCaster().base) gg.fillStyle(0x000000, ENEMY_SHADOW.alpha).fillEllipse(snap(this.kx), snap(this.ky + shadowY), 46, 16);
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
      if (f.kind === 'smear' && (f.hold ?? 0) > 0 && f.life - f.t >= (f.holdAt ?? 0)) f.hold! -= this.realDt;
      else f.t -= f.kind === 'smear' ? this.realDt : dt;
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





  /** 场景道具：manifest 里 prop_px_ 开头的图，按固定种子散放在环带里，避开开局位置和出入口。只是装饰，不挡路 */
  private scatterProps(): void {
    this.propLights = [];
    this.breakProps = new BreakProps(this, this.level.fixedLights?.() ?? []);
    this.shells = new MortarShells(this);
    this.blastLights = [];
    this.pickupSmall = PICKUPS.small.filter((id) => this.textures.exists(id));
    // 这一关有自己的物件就撒自己的（Level.propIds）；不然撒 prop_px_ 开头的。碎裂动画的图（<物件编号>_break）编号也是 prop_px_ 开头，不是拿来摆的
    const own = (this.level.propIds ?? []).filter((id) => this.textures.exists(id));
    const ids = own.length > 0 ? own : [...ART.keys()].filter((id) => id.startsWith(PROPS.prefix) && !id.endsWith(PROPS.breakSuffix) && !PROPS.exclude.includes(id) && this.textures.exists(id));
    if (ids.length === 0) return;
    const rng = new Rng(PROPS.seed);
    const placed: { x: number; y: number }[] = [];
    const gap2 = PROPS.minGap * PROPS.minGap;
    const want = this.level.propCount;
    if (want <= 0) return;
    for (let tries = 0; placed.length < want && tries < PROPS.count * 50; tries++) {
      const spot = this.level.propSpot(rng);
      if (!spot) continue;
      const { x, y } = spot;
      if (placed.some((p) => (p.x - x) ** 2 + (p.y - y) ** 2 < gap2)) continue;
      if (this.level.blocked(x, y, PROPS.acidClear)) continue;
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
    // 回到游戏：鼠标瞄点接着骑士现在的朝向（暂停时鼠标停在哪都不影响，方向不跳）
    if (mode === 'game') this.controls.aimAlong(this.heading);
    pointerLock.setWanted(mode === 'game', { x: p.x, y: p.y });
  }

  /** 方向圈该有多大：零档蓄力 / 扫射时 = 射程，其余 = 这一档的普攻距离（0 档按 1 档算） */
  private ringTarget(): number {
    const Z = MODS.zero;
    if (this.drive.gear === 0 && (this.zeroCharging || (this.zeroFireT >= 0 && this.zeroFireT < Z.fireSec))) {
      return this.zeroReach();
    }
    return gearSpec(Math.max(1, this.drive.gear)).attack.radius * this.stats.rangeMul;
  }

  /** 零档蓄力几秒：按改造等级（MODS.zero.chargeSec，1 级 1.2、2 / 3 级 1.5） */
  private zeroChargeSec(): number {
    const C = MODS.zero.chargeSec;
    return C[Math.max(0, Math.min(C.length, this.stats.zeroLv) - 1)];
  }

  /**
   * 零档射程：火力倾斜撑大的射程，再封顶到画面里（MODS.zero.screenMargin；2026-11-30 Jacky：「射击的最大范围现在不会超过玩家的屏幕视野」）。
   * 方向圈和能打到的怪都按这个
   */
  private zeroReach(): number {
    const Z = MODS.zero;
    const r = zeroRange(Z.range * this.stats.rangeMul, Math.max(0, this.zeroFireT), Z.fireSec, this.stats.zeroLv, Z.maxRangeMul);
    return capToView(r, this.kx, this.ky, this.cameras.main.worldView, Z.screenMargin);
  }

  /** 现在长按 Shift 真能升档吗（方向圈的蓄力抖动只在能升的时候出）：没锁档、没到顶、不在冲刺里，或者能放导弹冲刺 */
  private canUpshiftNow(): boolean {
    if (this.ended || this.winning || this.dying || this.chain || this.missileT > 0) return false;
    return this.drive.canShiftUp() || (this.stats.rocketLv >= 1 && this.drive.canLaunch());
  }

  /**
   * 换挡那一下（UI.steerRing.shift）：圈从现在画出来的大小弹到 / 缩到新一档的普攻距离，外加一圈冲击波；
   * 升档时圈上再往外崩一圈火星
   */
  private ringKick(kind: 'up' | 'down'): void {
    const from = this.ringShown > 0 ? this.ringShown : this.ringR;
    const to = this.ringTarget();
    this.ringShift = { kind, from, t: 0 };
    this.ringWaves.push({ kind, from, to, t: 0 });
    if (kind !== 'up') return;
    const n = UI.steerRing.shift.up.sparks;
    const cy = this.ky + UI.steerRing.offsetY;
    for (let i = 0; i < n; i++) {
      const a = ((i + Math.random() * 0.5) / n) * Math.PI * 2;
      this.feel.embers(this.kx + Math.cos(a) * to, cy + Math.sin(a) * to, a, 1);
    }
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
    const R = this.steerLook;
    this.needleAt = null;
    if (this.intro || this.dying || this.away || !this.controls.enabled) return;
    const s = PIXEL.scale;
    const dt = this.realDt;
    const target = this.ringTarget();
    this.ringR = this.ringR <= 0 ? target : this.ringR + (target - this.ringR) * (1 - Math.exp(-R.ease * dt));
    let rad = this.ringR;
    // 换挡（UI.steerRing.shift）：升档从按住时的大小弹开、冲过头再回来，开头变白；降档猛地缩回去、缩过头，颜色一下变淡再慢慢回来
    const SH = R.shift;
    let flash = 0;
    let dimK = 0;
    let tickOut = 0;
    if (this.ringShift) {
      const RS = this.ringShift;
      const o = RS.kind === 'up' ? SH.up : SH.down;
      RS.t += dt;
      const k = RS.t / o.sec;
      if (k >= 1) this.ringShift = null;
      else {
        rad = ringSpring(k, RS.from, target, o);
        this.ringR = target;
        if (RS.kind === 'up') {
          flash = Math.max(0, 1 - RS.t / SH.up.flashSec) ** 2;
          tickOut = SH.up.tickKick * (1 - k) ** 2;
        } else dimK = (1 - k) ** 1.5;
      }
    }
    // 按住 Shift 蓄力（这一下真能升档才算）：圈往里收紧、发亮、越到最后抖得越凶
    const cp = this.controls.pendingTap() && this.canUpshiftNow() ? this.controls.holdProgress() ** SH.charge.curve : 0;
    rad *= 1 - SH.charge.squeeze * cp;
    if (this.ringBurst) {
      this.ringBurst.t += dt;
      const k = this.ringBurst.t / R.burstSec;
      if (k >= 1) this.ringBurst = null;
      else rad = this.ringBurst.r + (rad - this.ringBurst.r) * (1 - (1 - k) ** 3);
    }
    this.ringShown = rad;
    let cx = snap(this.kx);
    let cy = snap(this.ky + R.offsetY);
    if (cp > 0) {
      this.ringShake.t -= dt;
      if (this.ringShake.t <= 0) {
        this.ringShake.t = 1 / SH.charge.hz;
        const amp = SH.charge.shakePx * s * cp;
        this.ringShake.x = (Math.random() * 2 - 1) * amp;
        this.ringShake.y = (Math.random() * 2 - 1) * amp;
      }
      cx = snap(cx + this.ringShake.x);
      cy = snap(cy + this.ringShake.y);
    }
    const want = this.controls.targetAngle(this.kx, this.ky);
    const ang = want ?? this.heading;
    const Z = MODS.zero;
    const zeroOn = this.drive.gear === 0 && (this.zeroCharging || (this.zeroFireT >= 0 && this.zeroFireT < Z.fireSec));
    const restA = zeroOn ? R.zeroAlpha : R.ringAlpha;
    // 蓄力：颜色往发光色靠、透明度升上去；升档开头变白；降档颜色往暗色靠、整圈变淡
    const tone = (c: number): number => {
      let out = c;
      if (cp > 0) out = mixColor(out, R.glowColor, SH.charge.glow * cp);
      if (flash > 0) out = mixColor(out, 0xffffff, flash);
      if (dimK > 0) out = mixColor(out, SH.down.dimColor, SH.down.dim * dimK);
      return out;
    };
    // 降档：发光那一段、刻度、光晕变淡；圈本身换成看得见的淡灰色（不然看不见它在缩）
    const fade = 1 - (1 - SH.down.glowFade) * dimK;
    const liveA = Math.min(1, restA + (SH.charge.alpha - restA) * cp + (1 - restA) * flash);
    const baseA = liveA + (SH.down.alpha - liveA) * dimK;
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
        g.fillStyle(tone(mixColor(R.ringColor, R.glowColor, k)), baseA + (R.glowAlpha * fade - baseA) * k).fillRect(x, y, s, s);
        if (off < R.haloDeg) {
          const h = R.haloAlpha * (1 - off / R.haloDeg) * fade;
          g.fillStyle(tone(R.glowColor), h);
          g.fillRect(snap(cx + u * (rad - s)), snap(cy + v * (rad - s)), s, s);
          g.fillRect(snap(cx + u * (rad + s)), snap(cy + v * (rad + s)), s, s);
        }
      } else {
        g.fillStyle(tone(R.ringColor), baseA).fillRect(x, y, s, s);
      }
      // 升档刚弹开那一下圈加粗一圈（白）
      if (flash > 0.25) g.fillStyle(0xffffff, flash).fillRect(snap(cx + u * (rad - s)), snap(cy + v * (rad - s)), s, s);
    }
    // 换挡的冲击波：升档从新的大小往外扩、白 → 发光色、淡掉；降档从原来的大小往里收、暗色
    for (let i = this.ringWaves.length - 1; i >= 0; i--) {
      const w = this.ringWaves[i];
      w.t += dt;
      const up = w.kind === 'up';
      const k = w.t / (up ? SH.up.waveSec : SH.down.waveSec);
      if (k >= 1) {
        this.ringWaves.splice(i, 1);
        continue;
      }
      const e = 1 - (1 - k) ** 3;
      const wr = up ? w.to * (1 + (SH.up.waveMul - 1) * e) : w.from + (w.to * 0.85 - w.from) * e;
      const wa = (up ? SH.up.waveAlpha : SH.down.waveAlpha) * (1 - k) ** 2;
      const wc = up ? mixColor(0xffffff, R.glowColor, k) : SH.down.dimColor;
      const wn = Math.max(48, Math.ceil((Math.PI * 2 * wr) / s));
      g.fillStyle(wc, wa);
      for (let j = 0; j < wn; j++) {
        // 扩到后半段碎成虚线
        if (k > 0.5 && j % 2) continue;
        const a = (j / wn) * Math.PI * 2;
        g.fillRect(snap(cx + Math.cos(a) * wr), snap(cy + Math.sin(a) * wr), s, s);
      }
    }
    for (let a = 0; a < 360; a += R.tickDeg) {
      const t = a * DEG;
      const off = Math.abs(wrapAngle(t - ang)) / DEG;
      const lit = off <= R.litDeg;
      const u = Math.cos(t);
      const v = Math.sin(t);
      const r0 = rad - R.tickLen * s + tickOut * s;
      const r1 = rad + R.tickLen * s + tickOut * s;
      g.lineStyle(s, tone(lit ? R.litColor : R.ringColor), (lit ? R.litAlpha * (1 - off / (R.litDeg * 1.5)) : Math.max(R.tickAlpha, baseA)) * fade);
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
    // 降档那一下表针也跟着暗一点
    const na = 1 - (1 - SH.down.needleDim) * dimK;
    tri(L + 2 * s, W + 2 * s, 2 * s, tone(R.glowColor), R.needleHaloAlpha * (0.6 + 0.4 * pulse) * na);
    tri(L, W, s, R.needleEdge, na);
    tri(L - 2 * s, W - s, 0, mixColor(R.needleCore, R.needleTip, pulse * 0.6), na);
    tri(L - 2 * s, W - 2 * s, -L * 0.45, R.needleTip, na);
    g.fillStyle(R.needleEdge, na).fillCircle(snap(bx), snap(by), s * 1.6);
    g.fillStyle(R.rivet, na).fillRect(snap(bx) - s / 2, snap(by) - s / 2, s, s);
    this.needleAt = { x: bx + u * L * 0.6, y: by + v * L * 0.6, k: 0.8 + 0.2 * pulse };
  }

  /** BOSS 在哪（BOSS 指针用）：这一关自己的 BOSS 先问关卡；没有就看巨蛇（还在地下鼓包时指着鼓包）/ 机械狂人；都没有 = null */
  private bossPos(): { x: number; y: number } | null {
    if (this.level.bossPos) return this.level.bossPos();
    if (this.serpent) return { x: this.serpent.x, y: this.serpent.y };
    if (this.serpentRumble) return { x: this.serpentRumble.x, y: this.serpentRumble.y };
    if (this.boss && this.boss.e.active) return { x: this.boss.e.x, y: this.boss.e.y };
    return null;
  }

  /**
   * BOSS 指针（BOSS_POINTER；2026-11-29 Jacky：BOSS 在的时候骑士脚下永远有一个指着 BOSS 的指针，场地大了找不到 BOSS）：
   * 方向圈外面一个朝着 BOSS 的箭头（黑边、暗红底、亮红芯，一呼一吸），根部摆 BOSS 记号图（有图才摆）。BOSS 在不在屏幕里都画
   */
  private drawBossPointer(g: Phaser.GameObjects.Graphics): void {
    const B = BOSS_POINTER;
    const pos = this.intro || this.dying || this.away || !this.controls.enabled ? null : this.bossPos();
    // 场景重开后原来那张图已经跟着场景销毁了（scene 变成 undefined），重建
    if (this.textures.exists(B.iconId) && (!this.bossMark || !this.bossMark.scene)) {
      this.bossMark = this.add.image(0, 0, B.iconId).setScale(displayScale(this, B.iconId)).setDepth(LIGHTING.depth + B.iconDepthAbove);
    }
    const icon = this.bossMark && this.bossMark.scene ? this.bossMark : null;
    if (!pos) {
      icon?.setVisible(false);
      return;
    }
    const s = PIXEL.scale;
    const cx = snap(this.kx);
    const cy = snap(this.ky + UI.steerRing.offsetY);
    const ang = Math.atan2(pos.y - cy, pos.x - cx);
    const u = Math.cos(ang);
    const v = Math.sin(ang);
    const px = -v;
    const py = u;
    const rad = Math.max(this.ringR, 40) + B.gap;
    const bx = cx + u * rad;
    const by = cy + v * rad;
    const L = B.len * s;
    const W = (B.width * s) / 2;
    const pulse = 0.5 + 0.5 * Math.sin(this.elapsed * Math.PI * 2 * B.pulseHz);
    const N = B.notch * s;
    // ➤ 形：尖、一边翅膀、尾巴中间的凹口、另一边翅膀
    const arrow = (len: number, w: number, back: number, notch: number, color: number, alpha = 1): void => {
      g.fillStyle(color, alpha).fillPoints([
        { x: snap(bx + u * len), y: snap(by + v * len) },
        { x: snap(bx - u * back + px * w), y: snap(by - v * back + py * w) },
        { x: snap(bx - u * (back - notch)), y: snap(by - v * (back - notch)) },
        { x: snap(bx - u * back - px * w), y: snap(by - v * back - py * w) },
      ], true);
    };
    arrow(L + 3 * s, W + 3 * s, 3 * s, N, B.glow, B.glowAlpha * (0.5 + 0.5 * pulse));
    arrow(L + s, W + s, s, N, B.edge);
    arrow(L - s, W - s, -s, N, B.body);
    arrow(L - 3 * s, W - 3 * s, -L * 0.25, N * 0.6, mixColor(B.core, B.tip, pulse * 0.5));
    if (icon) {
      icon.setVisible(true).setPosition(snap(bx - u * B.iconBack * s), snap(by - v * B.iconBack * s));
    }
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

  /**
   * 会动的影子：骑士、站在地上的怪（飞的、被炸到空中的不算），按这一帧的灯投。
   * 环境物（箱子、油桶……）不投（2026-11-28 Jacky：「去掉所有环境物的阴影……实时的光影全部都去掉，因为实在是太难看了，而且有特别多逻辑上的问题」）；
   * 它们脚下的接地影子（PROPS.grounding，drawGrounding）照留
   */
  /**
   * 骑士投影子用的（LIGHTING.shadows.knight）：base = 附近没有大灯时也一直投的那份，当成左上方来的光、影子往右下倒。
   * 灰盒、关了剪影影子（?noshadows）、?oldshadow 时没有 base（画回椭圆）
   */
  private knightCaster(): Caster {
    const K = LIGHTING.shadows.knight;
    const on = !OLD_SHADOW && this.knightFacing !== null && !!this.castShadows?.enabled;
    const base = on ? { ang: K.sunAng, len: K.sunLen, a: K.alpha } : undefined;
    return { sprite: this.knight, x: this.kx, y: this.ky, base };
  }

  private renderCastShadows(L: Lighting, dt: number): void {
    const CS = this.castShadows;
    const fluid = this.atmosphere.fluid;
    if (!(CS && CS.enabled) && !fluid) return;
    const casters: Caster[] = [this.knightCaster()];
    // 按灯投剪影的：巨蛇不算（它整条合成一片影子，每节各挑各的灯投出来朝向不一样）
    const lit: Caster[] = [casters[0]];
    for (const e of this.active) {
      if (!e.active || e.hop > 1 || (e.sunk ?? 0) > 0 || ENEMY_SHADOW.flying.includes(e.kind)) continue;
      const c = { sprite: e.sprite, x: e.x, y: e.y };
      casters.push(c);
      if (!e.bodyShadow) lit.push(c);
    }
    if (CS && CS.enabled) CS.render(L.frameLights, lit, dt);
    // 这一关自己的影子（地牢：从天上照下来的月光，只落在被照到的格子上）
    this.level.shadowCasters?.(casters);
    // 流体雾没过小腿：骑士、怪，再加上立着的物件和血瓶（不投影子，但要被雾没过脚 / 瓶底）
    if (fluid) {
      for (const p of this.breakProps.all) if (p.sprite.visible) casters.push({ sprite: p.sprite });
      for (const p of this.potions) if (p.img.visible) casters.push({ sprite: p.img, x: p.x, y: p.y });
      this.level.waders?.(casters);
      fluid.wade(casters);
    }
  }

  /**
   * 骑士身上的法线打光挑灯（NORMAL_LIGHT，规则 rules/normalLight.ts）：骑士自己的灯灯心在身上、照不出方向，
   * 当成一盏挪到他前上方的主光；其余从这一帧的灯里按照到他身上的多少挑，身上的热量灯、升档光这些不算
   */
  private shadeKnight(L: Lighting, lampK: number): void {
    const N = NORMAL_LIGHT;
    const K = LIGHTING.knight;
    const key = {
      x: this.kx + Math.cos(this.heading) * N.keyLamp.fwd,
      y: this.ky + K.offsetY + Math.sin(this.heading) * N.keyLamp.fwd,
      z: N.keyLamp.height,
      r: K.radius,
      w: K.intensity * lampK * N.keyLamp.weight,
    };
    setNormalLights(pickLights(L.frameLights, this.kx, this.ky, key, { max: N.maxLights, height: N.height, skipNear: N.skipNear }));
  }

  /** 这一帧的光源：骑士、热量、发光道具、出入口、地面预警、过热闪光 */
  private renderLights(realDt: number): void {
    const L = this.lighting;
    if (!L) {
      // 没开光照的关（村庄）：只投骑士的剪影影子（左上方的光）
      if (this.castShadows?.enabled) this.castShadows.render([], [this.knightCaster()], realDt);
      return;
    }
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
    this.level.lights((x, y, r, c, k, o) => L.add(x, y, r, c, k, undefined, o));
    this.burrow.lights((x, y, r, c, k) => L.add(x, y, r, c, k));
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
      const k = b.t / (b.life ?? EX.lightSec);
      L.add(b.x, b.y, (b.r ?? EX.radius) * (1.2 + 0.6 * k), b.color ?? COLORS.heat1, k * (b.k ?? 1));
    }
    for (const h of this.hazards) {
      if (h.kind === 'shell') {
        L.add(h.x, h.y, h.r * LIGHTING.shell.radiusMul, COLORS.danger, LIGHTING.shell.intensity * FEEL.telegraph.lightMul * (1 - h.t / h.life));
        // 飞着的炮弹身上一盏小绿灯（打在它正下方的地上）
        if (h.ox !== undefined && this.shells.look(h.from)) {
          const at = shellAt({ x: h.x, y: h.y, ox: h.ox, oy: h.oy ?? h.y, lift: h.lift ?? 0, arc: h.arc ?? 0 }, 1 - h.t / h.life);
          const SL = SHELL_FLIGHT.light;
          const up = Math.min(1, at.h / SHELL_FLIGHT.shadow.fadeH);
          L.add(at.gx, at.gy, SL.radius, COLORS.toxic, SL.intensity * (1 - (1 - SL.highMul) * up));
        }
      } else L.add(h.x, h.y, h.r * LIGHTING.burn.radiusMul, COLORS.heat1, LIGHTING.burn.intensity);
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
    if (this.normalLit) this.shadeKnight(L, K.smooth ? this.lampK : 1);
    this.renderCastShadows(L, realDt);
    // 雾按这一帧的光染色（改版后）
    this.atmosphere.colorize();
  }












  /** 骑士靠近北墙时镜头往上抬多少（屏幕像素），让墙和墙后机械进画面（地牢的高墙、锻造室的北墙；由这一关定） */
  // ———————————————————————————— BOSS 出场镜头 ————————————————————————————

  /** 每帧：到点了就停住骑士、开始；跟着 BOSS；出场演完多看一会儿；移回骑士、交还操作 */
  private updateBossCam(dt: number): void {
    const C = BOSS_CAM;
    if (this.bossCamWanted && !this.bossCam) {
      if (this.chain || this.missileT > 0 || this.dying || this.ended) return;
      this.bossCamWanted = false;
      const f = this.bossFocus() ?? { x: this.kx, y: this.ky };
      this.bossCam = { t: 0, holdT: 0, outT: null, fx: f.x, fy: f.y, inSec: this.bossPanSec(f.x, f.y), outSec: C.panMin };
      this.parked = true;
      this.controls.cancelHold();
      this.controls.enabled = false;
    }
    const B = this.bossCam;
    if (!B) return;
    B.t += dt;
    const f = this.bossFocus();
    if (f) {
      const k = 1 - Math.exp(-dt * C.follow);
      B.fx += (f.x - B.fx) * k;
      B.fy += (f.y - B.fy) * k;
    }
    if (B.outT === null) {
      if (this.bossShown()) B.holdT += dt;
      if (B.holdT >= C.hold || B.t >= C.maxSec || this.dying || this.ended) {
        B.outT = 0;
        B.outSec = this.bossPanSec(B.fx, B.fy);
      }
      return;
    }
    B.outT += dt;
    if (B.outT >= B.outSec) {
      this.bossCam = null;
      this.parked = false;
      if (!this.dying && !this.ended) this.controls.enabled = true;
    }
  }

  /** 镜头从骑士移到 (x, y)（或移回来）要几秒：按距离，夹在 panMin ~ panMax */
  private bossPanSec(x: number, y: number): number {
    const C = BOSS_CAM;
    return Phaser.Math.Clamp(Math.hypot(x - this.kx, y - this.ky) / C.panSpeed, C.panMin, C.panMax);
  }

  /** 镜头这一帧盯哪里：骑士和 BOSS 之间按进度平滑过去（两头慢、中间快）；不在出场镜头里 = null */
  private bossCamPos(): { x: number; y: number } | null {
    const B = this.bossCam;
    if (!B) return null;
    const ease = (v: number): number => {
      const q = Math.max(0, Math.min(1, v));
      return q * q * (3 - 2 * q);
    };
    const w = B.outT === null ? ease(B.t / B.inSec) : 1 - ease(B.outT / B.outSec);
    return { x: this.kx + (B.fx - this.kx) * w, y: this.ky + (B.fy - this.ky) * w };
  }

  /**
   * BOSS 在哪：巨蛇地面震的时候看洞口；钻出来以后看洞口和蛇头之间（离洞口最多 lead，洞口一直在画面里）；
   * 别的 BOSS（第二关的步行机等，都是 kind 'boss' 的敌人）看最大的那一块
   */
  private bossFocus(): { x: number; y: number } | null {
    const rb = this.serpentRumble;
    if (rb) return { x: rb.x, y: rb.y };
    const hole = this.burrow.hole;
    const head = this.serpentHead;
    if (this.serpent && hole && head) {
      const dx = head.x - hole.x;
      const dy = head.y - hole.y;
      const d = Math.hypot(dx, dy);
      const k = d > BOSS_CAM.lead ? BOSS_CAM.lead / d : 1;
      return { x: hole.x + dx * k, y: hole.y + dy * k };
    }
    let best: Enemy | null = null;
    for (const e of this.active) {
      if (e.active && e.kind === 'boss' && (!best || e.r > best.r)) best = e;
    }
    return best ? { x: best.x, y: best.y } : null;
  }

  /** BOSS 的出场演完了没有：巨蛇 = 整条身子都出了洞；别的 BOSS = 没有一块还在出场（entering） */
  private bossShown(): boolean {
    if (this.serpentRumble) return false;
    if (this.serpent) return this.serpentOut.length > 0 && this.serpentOut.every(Boolean);
    for (const e of this.active) if (e.active && e.kind === 'boss' && e.entering) return false;
    return true;
  }

  private cameraLift(): number {
    return this.level.cameraLift();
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
    const lb = this.level.bossBar?.();
    if (lb) return lb.frac;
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
    const lb = this.level.bossBar?.();
    if (lb) return { name: lb.name, cells: null };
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
    this.serpentRumble = { t: S.rumbleSec, x: hx, y: hy, dustT: 0, locked: false, kx: this.kx, ky: this.ky, speed: 0 };
    this.burrow.begin(S.rumbleSec);
    this.sfxOr('sfx_serpent_rumble', 'sfx_boss_intro', { volume: 0.9 });
  }

  /** 钻出来：建规则和一个个敌人对象（蛇头 + 每一节），吼一声把场上的小怪全震死，换 BOSS 曲 */
  private emergeSerpent(hx: number, hy: number): void {
    const S = SERPENT;
    const toK = Math.atan2(this.ky - hy, this.kx - hx);
    // 巨蛇是第一关的 BOSS：血量按这一层的 bossHpMul（2026-11-29 原来按小怪的 hpMul）
    const hpMul = this.floorDiff?.bossHpMul ?? 1;
    const make = (tex: string, r: number, hp: number, contact: number, kind: string): Enemy => {
      const e = this.spawnEnemy('boss', false, hx, hy);
      const t = this.textures.exists(tex) ? tex : 'boss_malvex';
      e.sprite.anims.stop();
      e.sprite.setTexture(t).setOrigin(...originOf(t)).setVisible(false);
      e.baseTex = t;
      e.baseScale = this.serpentScale(t, tex === 'serpent_head' ? S.drawPx.head : S.drawPx.seg);
      e.sprite.setScale(e.baseScale);
      e.r = r;
      e.maxHp = e.hp = hp;
      e.contact = contact;
      e.energy = 0;
      e.entering = true;
      e.scoreKind = kind;
      e.invuln = false;
      e.bodyShadow = true;
      // 蛇头的帧是「朝向 × 2 + 张嘴」，由 updateSerpent 按朝向选，不当循环动画播
      e.sprite.setFrame(0);
      return e;
    };
    this.serpentHead = make('serpent_head', S.headR, S.headHp * hpMul, S.contactHead, 'serpent');
    this.serpentHead.invuln = true;
    this.serpentSegs = Array.from({ length: S.segs }, () => make('serpent_seg', S.segR, S.segHp * hpMul, S.contactSeg, 'serpent_seg'));
    this.serpentWrecks = this.serpentSegs.map(() => null);
    if (this.textures.exists('serpent_tail')) {
      this.serpentTail = this.add.sprite(hx, hy, 'serpent_tail', 0).setOrigin(...originOf('serpent_tail')).setScale(this.serpentScale('serpent_tail', S.drawPx.tail)).setVisible(false);
    }
    // 洞画在蛇身「贴地」的地方：蛇的图锚点在球心，球底在球心下面一个半径，所以蛇身的路从洞心往上抬这么多开始。
    // （原来路从洞心开始 = 球心在洞心，球底已经越过前洞沿 22 像素：横着出洞的体节一直有小半个球压在洞沿外面，
    //   怎么裁都不对——2026-11-29 Jacky：「球出土的时候……一个球体的下半部分看不见」）
    this.serpentLift = this.burrow.contact(this.serpentSegs[0].sprite);
    // 出场不直接冲向骑士：先绕整个场地一圈，再回来找他（rules/serpent.ts 的 lap）
    this.serpent = new Serpent(S, { x: hx, y: hy - this.serpentLift }, toK, { cx: WORLD.cx, cy: WORLD.cy, r: ARENA.radius - 60 }, true);
    this.serpentSink = { head: BURROW.rise.head.depth, segs: this.serpentSegs.map(() => BURROW.rise.seg.depth), tail: BURROW.rise.seg.depth };
    // 吼一声：场上的小怪全震死（Jacky：「其他的小怪就不再生成了，或者直接被 boss 打死就可以了」）
    this.feel.massKill('blast', this.bossClear(hx, hy));
    // 这一帧震死的小怪不放击杀声：破土那一声已经是最响的（音频会话 2026-11-27 提醒）
    this.frameKills.n = 0;
    this.frameKills.big = false;
    // 破土（2026-11-29 Jacky：「应该整个屏幕出现巨大的晃动」）：地面炸成一个洞、往外抛土块碎石，震到比平时的上限还高一档，整个世界顿几帧
    this.burrow.open(hx, hy);
    // 洞口上的箱子、油桶、残渣直接没了（被顶飞，混在抛出去的碎块里；不然悬在洞上，过一会儿还会在洞上刷新回来）。
    // 不走「打碎」那一套：油桶会炸、会在洞里留一片火（2026-11-29 实拍）。这一关立着的小件（蜡烛、火盆）也收掉
    const hole = this.burrow.hole!;
    // 范围按洞沿的石头算（比洞口大一圈）：站在洞沿上的也拿掉
    const clearX = hole.rx + BURROW.clear[0];
    const clearY = hole.ry + BURROW.clear[1];
    for (const p of [...this.breakProps.all]) {
      if (((p.x - hx) / clearX) ** 2 + ((p.y - hy) / clearY) ** 2 < 1) this.breakProps.remove(p);
    }
    this.level.holeOpened?.(hx, hy, clearX, clearY);
    this.serpentEmergeT = 0;
    this.serpentOut = this.serpentSegs.map(() => false);
    this.serpentHeadOut = false;
    this.feel.rumble(BURROW.shake.peak);
    this.feel.hitstop('burrow', true);
    this.feel.burst(hx, hy, 40, [0x5a4a3a, 0x8a7a5a, COLORS.toxic]);
    this.atmosphere.blow(hx, hy, 700, 1, 1.5);
    this.flash(120, 124, 255, 79);
    this.sfxOr('sfx_serpent_emerge', 'sfx_boss_intro');
    this.rumble.play('bossEmerge');
    this.musicDuck();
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
      // 骑士现在跑多快（定洞口的时候要往前多放这一段）
      if (dt > 0) {
        const v = Math.hypot(this.kx - R.kx, this.ky - R.ky) / dt;
        if (v < 2000) R.speed += (v - R.speed) * Math.min(1, dt * 8);
      }
      R.kx = this.kx;
      R.ky = this.ky;
      if (!R.locked) {
        // 地面震：洞口先跟着骑士走（在骑士前方 holeDy），钻出来时在画面里……
        const hc = this.arena.clamp(this.kx + Math.cos(this.heading) * SERPENT.holeDy, this.ky + Math.sin(this.heading) * SERPENT.holeDy, 400);
        R.x = hc.x;
        R.y = hc.y;
        // ……最后 BURROW.lockSec 秒定下来：地面在那里裂开（裂纹不能在地上滑），往前多放骑士这段时间会跑的路
        if (R.t <= BURROW.lockSec) {
          const lp = lockHole(this.kx, this.ky, this.heading, R.speed, SERPENT.holeDy, Math.max(0, R.t));
          const lc = this.arena.clamp(lp.x, lp.y, 400);
          R.x = lc.x;
          R.y = lc.y;
          R.locked = true;
          this.burrow.lock(R.x, R.y, Math.max(0, R.t));
        }
      }
      R.t -= dt;
      // 整屏晃动：越来越强（原来是每 0.25 秒一下很小的，位移不到 2 像素，看不出来）
      this.feel.rumble(shakeFloor(-R.t, SERPENT.rumbleSec, BURROW.shake));
      R.dustT -= dt;
      if (R.dustT <= 0) {
        R.dustT = 0.25;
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
    // 破土后的整屏晃动：保持一阵再慢慢收
    this.serpentEmergeT += dt;
    this.feel.rumble(shakeFloor(this.serpentEmergeT, P.rumbleSec, BURROW.shake));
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
          this.serpentMouthT = P.mouthHoldSec;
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
          // 有喷酸的图就播图（VENOM_POOL.sprayId），没有照旧一圈绿环；都冒一团毒气（往外推开）
          // 喷酸的图锚点是落地那一圈的中心：鼓包那一节的球心往下一个 serpentLift 才是地面
          const sprayed = this.playOnce(VENOM_POOL.sprayId, ev.x, ev.y + this.serpentLift);
          if (!sprayed) this.addFx({ kind: 'ring', x: ev.x, y: ev.y, r: P.pustule.radius, life: 0.3, color: COLORS.toxic });
          this.feel.burst(ev.x, ev.y, sprayed ? 6 : 14, [COLORS.toxic, 0xc8ff9a, 0x3a8a1a]);
          const VG = VENOM_POOL.gas;
          this.atmosphere.fluid?.gas(ev.x, ev.y + this.serpentLift, P.pustule.radius * VG.pustuleRMul, VG.pustule, VG.pustuleSpeed);
          break;
        }
        default:
          break;
      }
    }
    // 蛇头：八个朝向（serpent_head 帧 = 朝向 × 2 + 张嘴；东起顺时针），扑咬、吐酸时张嘴；画在身体前面。冲出去时撞到伤害更高
    this.serpentMouthT = Math.max(0, this.serpentMouthT - dt);
    const open = sp.mode === 'aimLunge' || sp.mode === 'lunge' || sp.mode === 'aimSpit' || this.serpentMouthT > 0;
    const dir8 = (a: number): number => ((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8;
    head.x = sp.x;
    head.y = sp.y;
    head.entering = false;
    head.contact = sp.mode === 'lunge' ? P.lunge.damage : P.contactHead;
    head.sprite.setVisible(head.active).setFlipX(false);
    if (head.sprite.texture.key === 'serpent_head') head.sprite.setFrame(dir8(sp.heading) * 2 + (open ? 1 : 0));
    // 破土出场（2026-11-29 Jacky：蛇「完完全全从地里面硬生生一个一个闪现出来的，非常的假」）：蛇头、每一节都从洞沿后面升出来——
    // 刚出洞时沉在洞里，贴地的那一点走到洞沿外一点点就升到地面（rules/burrow.ts 的 sinkAt / cutLine）；往哪个方向出洞都一样
    const B = this.burrow;
    const rising = B.rising;
    const RS = BURROW.rise;
    const hole = B.hole;
    const lift = this.serpentLift;
    const SK = this.serpentSink;
    /** 这个部件现在还沉多深：按它贴地的那一点离洞心多远算，只减不增 */
    const sinkOf = (x: number, y: number, prev: number, R: { depth: number; reach: number }): number =>
      rising && hole ? Math.min(prev, sinkAt(holeDist(x, y + lift, hole), R)) : 0;
    /** 贴地的那一点还在洞口里面（排在前洞沿下面）；翻过洞沿就站到洞沿的石头前面 */
    const inPit = (x: number, y: number): boolean => !!hole && holeDist(x, y + lift, hole) < 1;
    let stillSunk = false;
    const headSink = (SK.head = sinkOf(head.x, head.y, SK.head, RS.head));
    head.sunk = headSink;
    if (headSink > 0) stillSunk = true;
    const headRows = B.rise(head.sprite, head.x, head.y, headSink, ysort(head.y) + 0.004, inPit(head.x, head.y));
    if (rising && !this.serpentHeadOut && headSink < RS.head.depth * 0.5) {
      this.serpentHeadOut = true;
      B.spray();
    }
    this.syncGlow(head);
    B.cropGlow(head.glow, headRows);
    // 身体、尾巴、空壳画在骑士下面（放大三倍后整条蛇老压在骑士身上，看不见自己在哪）；蛇头照常按前后排
    const underKnight = ysort(this.ky) - 0.002;
    // 出场（整条蛇从洞里游出来之前）全程无敌（2026-11-28 Jacky：「巨蛇Boss出现的动画应该是全程无敌的，玩家现在可以在巨蛇出现的地点攻击到它的全部体节」）
    const emerging = sp.mode === 'emerge';
    const ST = P.segStates;
    sp.segs.forEach((s, i) => {
      const wreck = this.serpentWrecks[i];
      if (wreck) {
        wreck.setVisible(!s.submerged).setPosition(snap(s.x), snap(s.y)).setDepth(Math.min(ysort(s.y), underKnight) - 0.0005);
        return;
      }
      const e = this.serpentSegs[i];
      if (!e || !e.active) return;
      e.x = s.x;
      e.y = s.y;
      e.entering = s.submerged;
      e.invuln = emerging;
      e.sprite.setVisible(!s.submerged).setFlipX(false);
      // 鼓包（快炸）> 半血 > 满血。有图换图；鼓包没图就一闪一闪发绿光、半血没图就压暗一点；挨打的白闪优先
      const pustule = s.warnT > 0;
      const half = e.hp <= e.maxHp * ST.half;
      const want = pustule ? 'serpent_seg_pustule' : half ? 'serpent_seg_half' : 'serpent_seg';
      const tex = this.textures.exists(want) ? want : 'serpent_seg';
      if (e.sprite.texture.key !== tex && this.textures.exists(tex)) e.sprite.setTexture(tex);
      if (e.flashT <= 0) {
        if (pustule && tex !== 'serpent_seg_pustule') {
          if (Math.floor(s.warnT * 12) % 2 === 0) e.sprite.setTintFill(0xc8ff9a);
          else e.sprite.clearTint();
        } else if (half && tex !== 'serpent_seg_half') e.sprite.setTint(ST.halfTint);
        else e.sprite.clearTint();
      }
      // 升出洞口：还在洞里的（没显示）不用管；刚露头的那一下洞口喷一把土
      const sink = rising && !s.submerged ? (SK.segs[i] = sinkOf(e.x, e.y, SK.segs[i] ?? RS.seg.depth, RS.seg)) : 0;
      e.sunk = sink;
      if (rising && (s.submerged || sink > 0)) stillSunk = true;
      const rows = B.rise(e.sprite, e.x, e.y, sink, Math.min(ysort(e.y), underKnight), inPit(e.x, e.y));
      if (rising && !s.submerged && !this.serpentOut[i]) {
        this.serpentOut[i] = true;
        B.spray();
      }
      this.syncGlow(e);
      B.cropGlow(e.glow, rows);
    });
    // 尾巴尖：跟在最后一节后面，朝着蛇游的方向（从尾巴指向最后一节）
    const tail = this.serpentTail;
    if (tail) {
      const d = sp.tailD();
      const p = sp.pointAt((d > 0 ? d : P.headGap * 0.5) + P.tailGap);
      const q = d > 0 ? sp.pointAt(d) : { x: sp.x, y: sp.y };
      tail.setVisible(!p.over && head.active);
      tail.setFrame(dir8(Math.atan2(q.y - p.y, q.x - p.x)));
      const tailSink = rising && !p.over ? (SK.tail = sinkOf(p.x, p.y, SK.tail, RS.seg)) : 0;
      if (rising && (p.over || tailSink > 0)) stillSunk = true;
      B.rise(tail, p.x, p.y, tailSink, Math.min(ysort(p.y), underKnight) - 0.0005, inPit(p.x, p.y));
    }
    // 整条蛇（连尾巴尖）都升到地面了：前洞沿落回地面，洞留在场上
    if (rising && !stillSunk) B.settle();
  }

  /**
   * 整条蛇脚下的影子（SERPENT.bodyShadow）：蛇头、每一节、打废的空壳、尾巴各一个扁圆，压在球底下，全画进一层、整层压暗一次。
   * 还沉在洞里的不画
   */
  private drawSerpentShadow(): void {
    const sg = this.serpentShadowG;
    sg.clear();
    const head = this.serpentHead;
    if (!this.serpent || !head) return;
    const K = SERPENT.bodyShadow;
    sg.fillStyle(0x000000, 1);
    const one = (sp: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image, x: number, y: number, r: number): void => {
      const w = r * 2 * K.widthMul;
      const h = w * K.hMul;
      sg.fillEllipse(snap(x), snap(feetY(sp, y) - h / 2 + K.peek), snap(w), snap(h));
    };
    if (head.active && head.sprite.visible && !((head.sunk ?? 0) > 0)) one(head.sprite, head.x, head.y, head.r);
    this.serpentSegs.forEach((e, i) => {
      const wreck = this.serpentWrecks[i];
      if (wreck) {
        if (wreck.visible) one(wreck, wreck.x, wreck.y, SERPENT.segR);
      } else if (e.active && e.sprite.visible && !((e.sunk ?? 0) > 0)) one(e.sprite, e.x, e.y, e.r);
    });
    const tail = this.serpentTail;
    if (tail && tail.visible && !(this.burrow.rising && this.serpentSink.tail > 0)) one(tail, tail.x, tail.y, K.tailR);
  }

  /** 巨蛇的一个部件死了：一节身体 → 断开补位、掉零件，返回 true（不走普通 BOSS 的死法）；蛇头 → 收拾干净，返回 false（照 BOSS 死法通关） */
  private serpentPartKilled(e: Enemy, dir: number): boolean {
    const i = this.serpentSegs.indexOf(e);
    if (i >= 0) {
      this.serpent!.killSeg(i);
      // 打废的空壳留在身上（有图用 serpent_seg_dead，没图把满血图压暗、半透明）
      const dead = this.textures.exists('serpent_seg_dead');
      const ST = SERPENT.segStates;
      const w = this.add.image(snap(e.x), snap(e.y), dead ? 'serpent_seg_dead' : 'serpent_seg');
      w.setOrigin(...originOf(w.texture.key)).setScale(dead ? this.serpentScale('serpent_seg_dead', SERPENT.drawPx.seg) : e.baseScale).setDepth(ysort(e.y));
      if (!dead) w.setTint(ST.deadTint).setAlpha(ST.deadAlpha);
      this.serpentWrecks[i] = w;
      this.feel.burst(e.x, e.y, 24, [0xffffff, COLORS.toxic, 0x5a4a3a, 0x8a5a30]);
      this.feel.death(e.x, e.y, dir, false);
      this.feel.bigTrauma(FEEL.trauma.eliteKill * 0.6);
      this.addFx({ kind: 'ring', x: e.x, y: e.y, r: e.r * 2.2, life: 0.25, color: COLORS.toxic });
      this.sfxOr('sfx_serpent_seg_break', 'sfx_boss_down', { volume: 0.8 });
      for (let k = 0; k < 3; k++) this.dropOrb(e.x + this.rng.range(-20, 20), e.y + this.rng.range(-20, 20), k === 0 ? ORB_SPRITE.bigValue : 1);
      return true;
    }
    if (e === this.serpentHead) {
      this.sfxOr('sfx_serpent_death', 'sfx_boss_down');
      if (this.serpentTail) {
        this.feel.burst(this.serpentTail.x, this.serpentTail.y, 10, [0x5a4a3a, COLORS.toxic]);
        this.serpentTail.destroy();
      }
      // 空壳一个个崩掉
      for (const w of this.serpentWrecks) {
        if (!w) continue;
        this.feel.burst(w.x, w.y, 8, [0x5a4a3a, 0x3a3028, COLORS.toxic]);
        w.destroy();
      }
      this.serpentWrecks = [];
      this.serpent = null;
      this.serpentHead = null;
      this.serpentSegs = [];
      this.serpentTail = null;
    }
    return false;
  }

  /** 巨蛇部件的显示倍数：按 SERPENT.drawPx 画多大（美术像素）÷ 这张图一帧多宽，再乘像素倍数（3 倍重画的图到了 = 原尺寸） */
  private serpentScale(tex: string, drawPx: number): number {
    const tx = this.textures.get(tex);
    const names = tx.getFrameNames();
    const w = (names.length > 0 ? tx.get(names[0]) : tx.get()).width;
    return displayScale(this, tex) * (w > 0 ? drawPx / w : 1);
  }

  get enemyCount(): number {
    return this.active.length;
  }

  // ———————————————————————————— 第二关：锻造室（2026-11-28，src/game/forgeLevel.ts） ————————————————————————————



  /** 离镜头近（一屏半以内）才放声、才震屏 */
  nearCamera(x: number, y: number): boolean {
    const cam = this.cameras.main;
    return Math.abs(x - (cam.scrollX + cam.width / 2)) < cam.width * 1.5 && Math.abs(y - (cam.scrollY + cam.height / 2)) < cam.height * 1.5;
  }

}

/** 调试用 URL 参数：?seed=123 固定随机 · ?t=530 从第 530 秒开始 · ?stress=500 一开始刷 500 个怪 · ?god 无敌 · ?gear5 解锁 5 档 */
export const DEBUG_HELP = DEBUG;

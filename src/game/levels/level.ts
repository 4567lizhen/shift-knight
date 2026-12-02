import type Phaser from 'phaser';
import type { BloodKind } from '../../data/feel';
import type { ArenaShape } from '../../rules/arenaShape';
import type { FixedLight } from '../../rules/groundMarks';
import type { Rng } from '../../rules/rng';
import type { RushRules } from '../../rules/rush';
import type { EnemyTable } from '../../rules/spawn';
import type { Caster } from '../castShadows';
import type { FogWader } from '../fluidFog';
import type { Lighting } from '../lighting';
import type { RushExitLook } from '../rushExit';
import type { Enemy } from '../scenes/GameScene';

/** 加一盏灯：位置、半径（屏幕像素）、颜色、亮度（不写 = 1）；noShadow = 不按它投会动的影子（月光） */
export type AddLight = (x: number, y: number, r: number, color: number, intensity?: number, opts?: { noShadow?: boolean }) => void;

/**
 * 一关的场地模块（2026-11-28 Jacky：「每一关都应该有自己独立的地图独立的光照独立的敌人所有东西都是独立的……
 * 代码层面上这两个关卡应该是完全独立的」）。
 *
 * GameScene 只管各关共用的：骑士、换挡和热量、战斗、升级、拾取、界面、记分。
 * 地面、墙、场景物件、这一关特有的机关（腐蚀液、传送带、会沉的地板、教学步骤……）、这一关自己的光源都在模块里。
 * 开哪一关就只建哪一关的模块；换关 = 整个场景重开，不会有上一关的东西留在场上。
 * 模块之间互相不引用。
 */
export interface Level {
  /** 能走的范围（夹住骑士、怪从边上冒出来） */
  readonly arena: ArenaShape;
  /** 骑士开局站的位置 */
  readonly startX: number;
  readonly startY: number;
  /** 骑士开局朝哪边（弧度，0 = 东、-π/2 = 北）；不写 = 朝北 */
  readonly startHeading?: number;
  /** 能打碎的物件（箱子、油桶）放几个；0 = 这一关没有 */
  readonly propCount: number;
  /** 这一关撒哪几种物件（manifest 编号）；不写、或者这几张图都没有 = 照旧撒 manifest 里 prop_px_ 开头的那些（第一关的） */
  readonly propIds?: readonly string[];

  /** 建地面、墙、场景物件。create 里骑士建好之前调一次 */
  build(): void;
  /** 光照建好以后：这一关要不要调整（锻造室更亮、不裁圆） */
  tuneLighting?(L: Lighting): void;
  /** 每帧（世界时间）：这一关自己的机关和场景动画。骑士、怪都已经动过了 */
  update(dt: number, realDt: number): void;
  /** 每帧最后、打光之前（镜头已经定下来）：跟镜头有关的画。dt = 世界时间（结算后是真实时间） */
  render(dt: number): void;
  /** 画在地面那一层的、每帧变的东西（腐蚀液的波纹和泡）：g 每帧清过 */
  drawGround?(g: import('phaser').GameObjects.Graphics): void;
  /** 这一关自己的光源 */
  lights(add: AddLight): void;
  /** 这一关自己立着的场景小件（地牢的火盆、火把……）：要被地上的流体雾没过脚，加进 out */
  waders?(out: FogWader[]): void;
  /** 这一关固定在场景里的灯（地牢的火盆、火把、蜡烛）：箱子、油桶的落影背着它倒。不给 = 物件只有脚下那一圈 */
  fixedLights?(): readonly FixedLight[];
  /** 地上破了一个洞（巨蛇破土）：洞口椭圆里这一关自己的场景小件收掉（不然悬在洞上） */
  holeOpened?(x: number, y: number, rx: number, ry: number): void;
  /** 这一帧会投影子的（骑士、站在地上的怪）：这一关自己的影子要用（地牢的月光影子） */
  shadowCasters?(casters: readonly Caster[]): void;
  /** 骑士靠近北墙时镜头往上抬多少（屏幕像素） */
  cameraLift(): number;

  /** 能打碎的物件放在哪：随机挑一点，不合适返回 null（GameScene 会多试几次） */
  propSpot(rng: Rng): { x: number; y: number } | null;
  /** 这一点上不能放东西（腐蚀液里等）；pad = 还要再让开多少 */
  blocked(x: number, y: number, pad: number): boolean;

  /** 骑士被场地带着走（传送带、被锤子砸飞）：这一帧额外挪多少 */
  carry?(x: number, y: number, dt: number): { x: number; y: number };
  /** 骑士还要额外被关在哪（村庄练武场的栅栏） */
  confine?(x: number, y: number, r: number): { x: number; y: number };
  /** 怪往骑士走的方向（锻造室的流场绕墙）；null = 直接朝骑士 */
  steer?(x: number, y: number): { x: number; y: number; direct: boolean } | null;
  /** 怪站在传送带上被带着走的速度（e = 哪只怪：会飞的不吃传送带） */
  belt?(x: number, y: number, e?: Enemy): { vx: number; vy: number };
  /** 这一关自己刷怪（教学关的木头人）：true = 不走正常的刷怪和 BOSS */
  readonly ownSpawns?: boolean;
  /** 开场（骑士站起来）的时候：教学关从这里开始教 */
  begin?(): void;
  /** 开场骑士站起来以后先别冲出去（还在开场里：不能操作、不刷怪）：true = 再等等（锻造室开局看铁水桶浇铁水） */
  holdIntro?(): boolean;
  /** 画在特效层的、每帧变的东西（教学关地上的目标圈、指路箭头）：g 每帧清过 */
  drawFx?(g: import('phaser').GameObjects.Graphics): void;
  /** 一只怪倒了：返回 true = 不掉零件 */
  onEnemyKilled?(e: Enemy): boolean;
  /** 骑士过热爆了一次 */
  onOverheat?(): void;
  /** 骑士放出了一个技能：零档射击开火、火箭冲刺、连锁斩击、旋风斩（原来教学关的技能练习用来判断「练会了」，2026-12-01 练习拿掉了，现在没有关卡用；留着给以后的关卡） */
  onSkill?(kind: 'zero' | 'rocket' | 'chain' | 'spin'): void;

  // ---- 这一关自己的怪（2026-11-28 各关独立：锻造室的六种机器；第一关、村庄不实现这些，行为和原来一样）
  /** 这一关刷哪些怪（编号 → 数值、出场时间）；不给 = 第一关那批 ENEMIES */
  readonly enemies?: EnemyTable;
  /**
   * 这一关的群袭（2026-12-02 第一关的猛犬，src/rules/rush.ts、src/game/rush.ts）：隔一阵一群怪先嚎一声、再从骑士身后一起扑过来。
   * 刷怪由 GameScene 的 RushRunner 管（和平时的刷怪一起开停：开场、BOSS 出来以后、教学关都不来）。不给 = 这一关没有
   */
  readonly rush?: RushRules;
  /** 群袭的出口长什么样（第一关：地上裂开喷毒泥，src/game/rushExit.ts）；不给或图没到 = 原地显形窜出来 */
  readonly rushExit?: RushExitLook;
  /** 一只怪刚刷出来（怪的对象会被重复用：这一关自己给怪记的状态在这里清掉） */
  onEnemySpawned?(e: Enemy): void;
  /**
   * move = 'level' 的怪这一帧怎么走（这一关自己的动法）：toK = 往骑士（或绕墙时往拐角）的方向，d = 到骑士的直线距离，
   * direct = 看得到骑士。返回速度（不含击退、传送带）
   */
  moveEnemy?(e: Enemy, dt: number, toK: number, d: number, direct: boolean): { vx: number; vy: number };
  /** 怪被场地挡住（夹回场内）的那一帧：冲车冲锋撞墙会愣一下 */
  onEnemyWall?(e: Enemy): void;
  /** 怪不能待的地方（骑士可以进；锻造室的圆池铁水）：把怪推出来（直接改 e.x / e.y）。每帧夹回场内以后调 */
  enemyClamp?(e: Enemy): void;
  /** 骑士脚下的地板正在往下沉（锻造室）：骑士画面往下挪 drop 像素、身子从脚开始被吞掉 under 成（0–1）；没在沉 = null。只改画面 */
  knightSink?(): { drop: number; under: number } | null;
  /** 一颗迫击炮弹落地（from = 打它的那只怪的编号）：炉渣炮的弹落地留铁水 */
  onShellLanded?(x: number, y: number, from: string | undefined): void;
  /**
   * 巨蛇吐的毒液落地，留一摊半径 r、sec 秒的毒液（2026-11-30）。这一关自己有同一种液体（第一关的毒池）就自己接手——
   * 样子、冒泡、绿光、毒气、踩进去掉血都照这一关的毒池来——返回 true；不接（返回 false 或没有这个钩子）就由 GameScene 照旧画一摊占位、按酸滩掉血
   */
  venomSplat?(x: number, y: number, r: number, sec: number): boolean;
  /** 这一点是液体吗（毒液、积水……）：血溅上去不留迹（2026-11-28 Jacky：「让溅在毒液上的血液的那一部分消失」）。不写 = 没有液体 */
  liquidAt?(x: number, y: number): boolean;
  /** 这一关的怪流什么（锻造室全是机械 → 黑油）；返回 undefined / 不写 = 按 BLOOD.kinds，都没有就是红血 */
  bloodOf?(e: Enemy): BloodKind | undefined;

  // ---- 这一关自己的 BOSS（2026-11-28 锻造室的 MK II；第一关巨蛇还在 GameScene 里，没实现这些的关照旧）
  /** 到点该出 BOSS 了：这一关自己出就返回 true（GameScene 不再出巨蛇 / 机械狂人） */
  startBoss?(): boolean;
  /** 一个 BOSS 部位（kind = 'boss'）被打死：返回 true = 这一关自己处理（断脚、碎护甲、换阶段），不算整只 BOSS 倒下 */
  bossPartKilled?(e: Enemy, dir: number): boolean;
  /** BOSS 血条：名字和还剩几成；null = 没有这一关自己的 BOSS（照旧看 GameScene 的） */
  bossBar?(): { name: string; frac: number } | null;
  /** BOSS 在哪（骑士脚下的 BOSS 指针指着它，UI 的 BOSS_POINTER）；null = 这一关自己的 BOSS 还没出来或已经倒了。没实现的关照旧看 GameScene 的巨蛇 / 机械狂人 */
  bossPos?(): { x: number; y: number } | null;
  /** BOSS 专属血条自己画在 HUD 场景里（每帧调）：返回 true = 画了，HUD 不画通用的血条和名字 */
  bossHud?(hud: Phaser.Scene, dt: number): boolean;
}

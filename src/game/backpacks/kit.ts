import type Phaser from 'phaser';

/**
 * 背包在场景里的那一半（规则那一半在 src/rules/backpack/）。GameScene 只拿着一个 PackKit，在每帧、换挡、出刀、挨打、
 * 画面这些固定的时刻调它的钩子；背包自己的机制（锅炉：热量、过热爆炸、零档射击、连锁斩击、旋风斩、导弹冲刺……）全在实现里。
 * 加一个背包 = 新建 src/game/backpacks/<编号>/ 写一个实现，在 index.ts 的 KITS 登记一行。
 * 每一局开局新建一个（字段初值就是开局的样子）。
 */
export interface PackKit {
  // ———— 每帧（按调用顺序） ————
  /** 骑士移动之前：背包自己的计时、长按 Shift 触发的招、档位箱更新（dt 世界时间） */
  preMove(dt: number): void;
  /** 背包接管骑士的移动（锅炉：连锁斩击一跳一跳）：返回 true 这一帧不走普通移动 */
  overrideMove(rdt: number): boolean;
  /** 普通移动的转向速度（度/秒），base = 这一档的 */
  turnRate(base: number): number;
  /** 普通移动的速度和这一帧移动用的 dt（speed 已含升档加速） */
  moveSpeed(speed: number, dt: number): { speed: number; dt: number };
  /** 普通移动走完（hitWall：撞到场地边缘） */
  afterMove(dt: number, hitWall: boolean): void;
  /** 骑士摆到位置之前（真实时间计时） */
  postMove(rdt: number): void;
  /** 骑士摆到位置之后 */
  afterPlace(): void;
  /** 骑士身上的背包效果（蒸汽、火花……） */
  body(dt: number): void;

  // ———— 换挡 ————
  /** 长按升档之前：返回 true = 背包接管了这一下（锅炉：连斩中等它砍完、快过热时放导弹冲刺） */
  interceptUpshift(): boolean;
  /** 升了一档之后（锅炉：旋风斩）；afterChain = 连斩砍完补上的那一档 */
  onUpshifted(afterChain: boolean): void;
  /** 短按降档之前：返回 true = 背包接管了这一下（锅炉：零档还在冷却，进不去） */
  interceptDownshift(): boolean;
  /** 降了一档之后（锅炉：进 0 档急冷） */
  onDownshifted(): void;
  /** 现在长按能放背包的升档招吗（方向圈的蓄力抖动用；锅炉：导弹冲刺） */
  canSpecialUpshift(): boolean;

  // ———— 状态 ————
  /** 背包正在接管骑士（锅炉：连锁斩击）：不倾斜、不出新的一刀、不放 BOSS 镜头、不能升档 */
  takesOver(): boolean;
  /** 背包的冲刺中（锅炉：导弹冲刺）：无敌、不出刀、不放 BOSS 镜头、不能升档 */
  dashing(): boolean;
  /** 骑士停稳了（换站姿、不倾斜；锅炉：零档停稳） */
  stopped(): boolean;
  /** 方向圈要撑到多大（null = 照这一档的普攻距离；锅炉：零档蓄力 / 扫射时 = 射程） */
  ringRadius(): number | null;
  /** 掉的零件：几秒后飞回骑士（-1 = 不飞）、飞回来多快（0 = 平常）、捡到每点能量回多少血（锅炉：磁力炸弹） */
  dropFlags(): { homing: number; speed: number; healPerEnergy: number };
  /** 自动出刀间隔的倍数（锅炉：过热斩击 2 级越热越快） */
  attackIntervalMul(): number;
  /** 背包现在有多「热」（0–1）：音乐、骑士身上的光跟着它（锅炉：热量） */
  intensity(): number;
  /** 背包核心发光的颜色（骑士身上、灯光；锅炉：按热量从黄到红） */
  glowColor(): number;

  // ———— 一局里的大事 ————
  /** 骑士倒下 */
  onKnightDown(): void;
  /** 一层打完 */
  onFloorCleared(): void;
  /** 这一局结束 */
  onRunEnd(): void;

  // ———— 画面（按画的顺序） ————
  /** 方向圈下面：背包招式的地面效果、压暗 */
  drawUnder(dt: number, rdt: number, g: Phaser.GameObjects.Graphics): void;
  /** BOSS 指针上面：背包的冷却圈之类 */
  drawOver(g: Phaser.GameObjects.Graphics): void;
  /** 像素特效之后：背包招式的特效层 */
  drawFx(rdt: number, g: Phaser.GameObjects.Graphics): void;
}

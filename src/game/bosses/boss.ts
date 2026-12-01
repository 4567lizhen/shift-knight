import type Phaser from 'phaser';
import type { Enemy } from '../scenes/GameScene';

/**
 * 场景自己管的 BOSS（不归关卡模块管的那几个；锻造室的 MK II 走关卡钩子，见 levels/level.ts）。
 * GameScene 只拿着一个 BossModule，在每帧、挨打、画面、BOSS 镜头和血条这些时刻问它；BOSS 自己的东西全在实现里。
 * 加一个 BOSS = 在 src/game/bosses/ 新建一个文件写实现，在 index.ts 的 BOSSES 登记一行。
 * 开局时按这一层的 BOSS 建好（还没出场），到点了 GameScene 调 start()。
 */
export interface BossModule {
  /** 到点了：出场（巨蛇：先震地，再破土） */
  start(): void;
  /** 在场上（出场前的预兆也算）：GameScene 每帧调 update */
  active(): boolean;
  update(dt: number): void;
  /** 每帧把自己的图层交出去（巨蛇：身下的影子层） */
  render(): void;
  /** 画地上的东西：影子（在场地物件的影子之后） */
  drawShadow(): void;
  /** 画预警（扑咬方向、洞口圈）；alpha = 预警的整体淡化 */
  drawTelegraph(gg: Phaser.GameObjects.Graphics, alpha: number): void;
  /** BOSS 指针指哪（null = 不在场） */
  pos(): { x: number; y: number } | null;
  /** BOSS 镜头看哪（null = 照别的 BOSS 的老规矩找最大的那块） */
  focus(): { x: number; y: number } | null;
  /** 出场演完了没（null = 不归它管） */
  shown(): boolean | null;
  /** 血条：比例、名字、每一节一格（null = 不在场） */
  bar(): { frac: number; name: string; cells: { alive: boolean; head: boolean; open: boolean }[] | null } | null;
  /** 打在这一块上是硬壳（冒火星、当一声，不喷血） */
  armored(e: Enemy): boolean;
  /** 它的一块被打死：返回 true = 它自己处理了（不走普通的死亡） */
  partKilled(e: Enemy, dir: number): boolean;
  /** 从场地边缘刷出来的 'boss' 那只交给它管（机械狂人）；不用的 BOSS 不写 */
  adopt?(e: Enemy): void;
}

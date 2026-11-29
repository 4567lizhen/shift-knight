/**
 * 第二关的制造仓（2026-11-29 Jacky 定：「从地板上升上来一个圆柱体……这就是一个制造敌人铁人的这么一个地方」「玩家可以通过攻击这个制造仓来摧毁……
 * 这个地图上隔一段时间就会从这些地下刷出这些制造仓」；数 Jacky 回「可以，按这组数做」）。
 * 纯规则，不 import Phaser：什么时候升一个新的、每个什么时候放一个铁人出来。数在 FORGE.fab，画面和接进游戏在 src/game/forgeFabs.ts
 */

export interface FabSpec {
  /** 圆池浇满以后多久升第一个；之后场上不到 max 个时每 every 秒补一个 */
  firstSec: number;
  every: number;
  max: number;
  /** 升起来以后多久造第一个铁人、之后每多久一个；同一个制造仓造出来的铁人最多同时活几个 */
  buildFirst: number;
  buildEvery: number;
  ownMax: number;
}

/** 什么时候升一个新的制造仓 */
export class FabSchedule {
  /** 离下一次升还有多久（秒） */
  private wait: number;

  constructor(private readonly spec: FabSpec) {
    this.wait = spec.firstSec;
  }

  /** 每帧（圆池浇满以后才走）：alive = 场上现在有几个（包括正在升的），allowed = 现在能不能升（BOSS 来了不升）。返回这一帧要不要升一个 */
  update(dt: number, alive: number, allowed: boolean): boolean {
    this.wait -= dt;
    if (this.wait > 0 || !allowed || alive >= this.spec.max) return false;
    this.wait = this.spec.every;
    return true;
  }
}

/** 一个制造仓自己造铁人的节奏 */
export class FabBuild {
  private wait: number;

  constructor(private readonly spec: FabSpec) {
    this.wait = spec.buildFirst;
  }

  /** 每帧（升到头以后）：own = 它造出来的铁人还活着几个。返回这一帧要不要放一个出来 */
  update(dt: number, own: number): boolean {
    this.wait -= dt;
    if (this.wait > 0 || own >= this.spec.ownMax) return false;
    this.wait = this.spec.buildEvery;
    return true;
  }
}

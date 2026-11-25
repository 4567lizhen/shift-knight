/**
 * 能打碎的场景物件（2026-11-25 Jacky：「场景中的这些物品，比如说这些油罐和箱子，没有任何意义……角色靠近的时候会攻击这些箱子……
 * 会掉一些机械齿轮这些的」「在场地中固定刷新」）。
 * 这里只管一件物件的状态：挨几下碎、碎了以后什么时候回来。位置固定不变，回来的条件是「过了刷新时间，而且骑士离得够远（看不见它冒出来）」。
 * 不依赖 Phaser。
 */

export interface BreakableSpec {
  /** 挨几下碎（按次数算，不按伤害：木箱永远一刀碎，不会因为升级变成「半刀」） */
  hits: number;
  /** 判定半径（屏幕像素） */
  radius: number;
  /** 掉几颗零件 [最少, 最多] */
  parts: [number, number];
  /** 其中出一颗大零件的概率（0–1） */
  bigChance: number;
  /** 会不会爆炸（油桶、铁罐） */
  explodes: boolean;
}

export type HitResult = 'ignored' | 'dented' | 'broken';

export class Breakable {
  private left: number;
  private brokenAt: number | null = null;

  constructor(readonly spec: BreakableSpec) {
    this.left = spec.hits;
  }

  get alive(): boolean {
    return this.brokenAt === null;
  }

  /** 挨一下。已经碎了的不再响应 */
  hit(now: number): HitResult {
    if (!this.alive) return 'ignored';
    this.left -= 1;
    if (this.left > 0) return 'dented';
    this.brokenAt = now;
    return 'broken';
  }

  /** 该不该回来：碎了满 respawnSec 秒，而且骑士离它至少 awayPx。回来了返回 true（只返回一次） */
  tryRespawn(now: number, distToPlayer: number, respawnSec: number, awayPx: number): boolean {
    if (this.brokenAt === null) return false;
    if (now - this.brokenAt < respawnSec || distToPlayer < awayPx) return false;
    this.brokenAt = null;
    this.left = this.spec.hits;
    return true;
  }

  /** 这一下掉几颗、有没有大的。rand 给 0–1 的随机数（调用方传游戏自己的随机源，同一个种子结果一样） */
  loot(rand: () => number): { small: number; big: number } {
    const [lo, hi] = this.spec.parts;
    const n = lo + Math.floor(rand() * (hi - lo + 1));
    const big = rand() < this.spec.bigChance ? 1 : 0;
    return { small: Math.max(0, n - big), big };
  }
}

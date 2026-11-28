import { DEFAULT_ENEMY_FLOORS, ENEMIES, ELITE, SPAWN, type EnemyId } from '../data/balance';
import type { Rng } from './rng';

export interface SpawnOrder {
  id: EnemyId;
  elite: boolean;
}

const IDS = Object.keys(ENEMIES) as EnemyId[];

/** 这一层会刷哪些怪（第二关锻造室只刷它自己的机器；debug 局不走层，按第一关算） */
export function rosterFor(floor: number): EnemyId[] {
  return IDS.filter((id) => (ENEMIES[id].floors ?? DEFAULT_ENEMY_FLOORS).includes(floor));
}

/** 按时间决定刷什么、刷多快。到 BOSS 时间由场景叫停。 */
export class SpawnDirector {
  private acc = 0;
  private nextElite: number;
  /** 无尽模式改上限（rules/score.ts endlessScale）：每秒最多刷几只、同屏最多几只、精英几秒一只；不给就用 SPAWN / ELITE */
  limits: { maxRate?: number; maxAlive?: number; eliteEvery?: number } = {};

  private readonly ids: EnemyId[];

  /** startAt：时间线从第几秒起（后面的层从后期开始，精英也按这个时间往后排）；floor：第几层（决定刷哪批怪） */
  constructor(startAt = 0, floor = 1) {
    this.nextElite = startAt + ELITE.everySec;
    this.ids = rosterFor(floor);
  }

  rate(t: number): number {
    return Math.min(this.limits.maxRate ?? SPAWN.maxRate, SPAWN.baseRate + SPAWN.perMinute * (t / 60));
  }

  /** t 秒时这种怪的刷怪权重：没到出场时间是 0；有逐渐退场的，按时间线性降到 0 */
  weightAt(id: EnemyId, t: number): number {
    const e = ENEMIES[id];
    if (t < e.appearAt) return 0;
    if (e.fadeFrom === undefined || e.fadeTo === undefined || t <= e.fadeFrom) return e.weight;
    if (t >= e.fadeTo) return 0;
    return e.weight * (1 - (t - e.fadeFrom) / (e.fadeTo - e.fadeFrom));
  }

  available(t: number): EnemyId[] {
    return this.ids.filter((id) => this.weightAt(id, t) > 0);
  }

  /** 推进 dt 秒，返回这一帧要刷的怪。alive 达到上限时不刷。 */
  update(t: number, dt: number, alive: number, rng: Rng): SpawnOrder[] {
    const out: SpawnOrder[] = [];
    if (t >= this.nextElite) {
      this.nextElite += this.limits.eliteEvery ?? ELITE.everySec;
      const pool = this.available(t);
      out.push({ id: rng.pickWeighted(pool, (id) => this.weightAt(id, t) * ENEMIES[id].hp), elite: true });
    }
    this.acc += this.rate(t) * dt;
    const pool = this.available(t);
    while (this.acc >= 1) {
      this.acc -= 1;
      if (alive + out.length >= (this.limits.maxAlive ?? SPAWN.maxAlive)) continue;
      out.push({ id: rng.pickWeighted(pool, (id) => this.weightAt(id, t)), elite: false });
    }
    return out;
  }
}

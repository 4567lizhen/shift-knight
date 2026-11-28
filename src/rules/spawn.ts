import { ENEMIES, ELITE, SPAWN, type EnemySpec } from '../data/balance';
import type { Rng } from './rng';

/**
 * 一关的怪表：编号 → 数值、出场时间（2026-11-28 各关独立：第一关那批是 ENEMIES，锻造室自己的在 src/data/forgeEnemies.ts，
 * 由关卡模块的 Level.enemies 给出来）。出场时间和难度一样按整条时间线算（后面的层从 MAP.difficulty 的 timeOffset 接着往后）
 */
export type EnemyTable = Readonly<Record<string, EnemySpec>>;

/**
 * 刷怪曲线（普通模式，SPAWN.normal）：每秒 = (base + perMinute × (t − from) / 60) × mul，封顶 max；同屏最多 maxAlive。
 * 不给就用 SPAWN 原来那套（无尽模式）
 */
export interface SpawnCurve {
  base: number;
  perMinute: number;
  max: number;
  maxAlive: number;
  from: number;
  mul: number;
}

export interface SpawnOrder {
  /** 怪的编号（这一关怪表里的键） */
  id: string;
  elite: boolean;
}

/** 按时间决定刷什么、刷多快。到 BOSS 时间由场景叫停。 */
export class SpawnDirector {
  private acc = 0;
  private nextElite: number;
  /** 无尽模式改上限（rules/score.ts endlessScale）：每秒最多刷几只、同屏最多几只、精英几秒一只；不给就用 SPAWN / ELITE */
  limits: { maxRate?: number; maxAlive?: number; eliteEvery?: number } = {};

  private readonly ids: string[];

  /** startAt：时间线从第几秒起（后面的层从后期开始，精英也按这个时间往后排）；table：这一关刷哪些怪（不给 = 第一关那批） */
  constructor(startAt = 0, private readonly table: EnemyTable = ENEMIES, private readonly curve?: SpawnCurve) {
    this.nextElite = startAt + ELITE.everySec;
    this.ids = Object.keys(table);
  }

  rate(t: number): number {
    const c = this.curve;
    if (c) return Math.min(this.limits.maxRate ?? c.max, (c.base + (c.perMinute * Math.max(0, t - c.from)) / 60) * c.mul);
    return Math.min(this.limits.maxRate ?? SPAWN.maxRate, SPAWN.baseRate + SPAWN.perMinute * (t / 60));
  }

  /** t 秒时这种怪的刷怪权重：没到出场时间是 0；有逐渐退场的，按时间线性降到 0 */
  weightAt(id: string, t: number): number {
    const e = this.table[id];
    if (t < e.appearAt) return 0;
    if (e.fadeFrom === undefined || e.fadeTo === undefined || t <= e.fadeFrom) return e.weight;
    if (t >= e.fadeTo) return 0;
    return e.weight * (1 - (t - e.fadeFrom) / (e.fadeTo - e.fadeFrom));
  }

  available(t: number): string[] {
    return this.ids.filter((id) => this.weightAt(id, t) > 0);
  }

  /**
   * 推进 dt 秒，返回这一帧要刷的怪。alive 达到上限时不刷。
   * tAppear：按哪个时间算「出了哪些怪」（不给 = t）。普通模式出怪顺序压进一关的时长（MAP.floorSec / MAP.timelineSec），
   * 这里给压过的时间；刷多快、精英几秒一只照 t 算
   */
  update(t: number, dt: number, alive: number, rng: Rng, tAppear = t, aliveOf?: Readonly<Record<string, number>>): SpawnOrder[] {
    const out: SpawnOrder[] = [];
    const avail = this.available(tAppear);
    // aliveOf：场上每种现在几只（普通模式给）；有 maxAlive 的种类满了就不再刷（这一帧刚刷的也算）
    const extra: Record<string, number> = {};
    const room = (id: string): boolean => {
      const cap = this.table[id].maxAlive;
      return cap === undefined || !aliveOf || (aliveOf[id] ?? 0) + (extra[id] ?? 0) < cap;
    };
    const pick = (w: (id: string) => number): string | null => {
      const pool = avail.filter(room);
      if (pool.length === 0) return null;
      const id = rng.pickWeighted(pool, w);
      extra[id] = (extra[id] ?? 0) + 1;
      return id;
    };
    if (t >= this.nextElite) {
      this.nextElite += this.limits.eliteEvery ?? ELITE.everySec;
      const id = pick((k) => this.weightAt(k, tAppear) * this.table[k].hp);
      if (id) out.push({ id, elite: true });
    }
    this.acc += this.rate(t) * dt;
    const maxAlive = this.limits.maxAlive ?? this.curve?.maxAlive ?? SPAWN.maxAlive;
    while (this.acc >= 1) {
      this.acc -= 1;
      if (alive + out.length >= maxAlive) continue;
      const id = pick((k) => this.weightAt(k, tAppear));
      if (id) out.push({ id, elite: false });
    }
    return out;
  }
}

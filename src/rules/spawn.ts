import { ENEMIES, ELITE, SPAWN, type EnemyId } from '../data/balance';
import type { Rng } from './rng';

export interface SpawnOrder {
  id: EnemyId;
  elite: boolean;
}

const IDS = Object.keys(ENEMIES) as EnemyId[];

/** 按时间决定刷什么、刷多快。到 BOSS 时间由场景叫停。 */
export class SpawnDirector {
  private acc = 0;
  private nextElite = ELITE.everySec;

  rate(t: number): number {
    return Math.min(SPAWN.maxRate, SPAWN.baseRate + SPAWN.perMinute * (t / 60));
  }

  available(t: number): EnemyId[] {
    return IDS.filter((id) => ENEMIES[id].appearAt <= t);
  }

  /** 推进 dt 秒，返回这一帧要刷的怪。alive 达到上限时不刷。 */
  update(t: number, dt: number, alive: number, rng: Rng): SpawnOrder[] {
    const out: SpawnOrder[] = [];
    if (t >= this.nextElite) {
      this.nextElite += ELITE.everySec;
      const pool = this.available(t);
      out.push({ id: rng.pickWeighted(pool, (id) => ENEMIES[id].weight * ENEMIES[id].hp), elite: true });
    }
    this.acc += this.rate(t) * dt;
    const pool = this.available(t);
    while (this.acc >= 1) {
      this.acc -= 1;
      if (alive + out.length >= SPAWN.maxAlive) continue;
      out.push({ id: rng.pickWeighted(pool, (id) => ENEMIES[id].weight), elite: false });
    }
    return out;
  }
}

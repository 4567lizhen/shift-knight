import { SPAWN } from '../data/balance';
import { RushClock, rushAngle, rushOrigin, rushSize, type RushRules } from '../rules/rush';
import type { GameScene } from './scenes/GameScene';

/** 狗嚎的声音（音频会话出）；还没有时先借野猪冲锋那一声占位 */
const HOWL_SFX = 'sfx_hound_howl';
const HOWL_FALLBACK = 'sfx_boar_charge';
/** 狗嚎往左右声道偏多少（0..1）：从左边来就偏左 */
const HOWL_PAN = 0.8;

/**
 * 群袭在场景里的那一半（规则在 src/rules/rush.ts，这一关有没有群袭看 Level.rush）：
 * 到点先在骑士身后那一边嚎一声，嚎完过一会儿，从骑士身后 dist px 的地方一只接一只窜出来扑向骑士。
 * 窜出来那一下和平时从场地边上冒出来一样一格格显形（SPAWN.appear 的档数），只是快得多（RushRules.appearSec）。
 */
export class RushRunner {
  private readonly clock: RushClock;
  /** 嚎的时候定下的方向（按群的编号） */
  private readonly angles = new Map<number, number>();
  /** 正在往外窜的：出口、还剩几只、下一只的倒计时 */
  private streams: { x: number; y: number; left: number; t: number }[] = [];

  constructor(private readonly g: GameScene, private readonly R: RushRules) {
    this.clock = new RushClock(R);
  }

  /** t = 这一局的秒数；endless = 无尽模式（at 用完以后接着来、越来越大） */
  update(dt: number, t: number, endless: boolean): void {
    const g = this.g;
    for (const ev of this.clock.update(t, endless)) {
      if (ev.kind === 'warn') {
        const a = rushAngle(g.heading, g.rng.next(), this.R.behindSpread);
        this.angles.set(ev.index, a);
        g.audio.sfx(g.audio.has(HOWL_SFX) ? HOWL_SFX : HOWL_FALLBACK, { pan: Math.cos(a) * HOWL_PAN });
      } else {
        const a = this.angles.get(ev.index) ?? rushAngle(g.heading, g.rng.next(), this.R.behindSpread);
        this.angles.delete(ev.index);
        const o = rushOrigin(g.kx, g.ky, a, this.R, (x, y) => g.arena.clearance(x, y));
        this.streams.push({ x: o.x, y: o.y, left: rushSize(this.R, ev.index), t: 0 });
      }
    }
    for (const s of this.streams) {
      s.t -= dt;
      while (s.t <= 0 && s.left > 0) {
        this.spawnOne(s.x, s.y);
        s.left--;
        s.t += this.R.gapSec;
      }
    }
    this.streams = this.streams.filter((s) => s.left > 0);
  }

  private spawnOne(ox: number, oy: number): void {
    const g = this.g;
    const a = g.rng.range(-Math.PI, Math.PI);
    const r = g.rng.range(0, this.R.scatter);
    const c = g.arena.clamp(ox + Math.cos(a) * r, oy + Math.sin(a) * r, 16);
    const e = g.spawnEnemy(this.R.enemy, false, c.x, c.y);
    e.entering = true;
    e.enterDir = Math.atan2(g.ky - c.y, g.kx - c.x);
    e.appearSec = e.appearT = this.R.appearSec;
    e.sprite.setAlpha(1 / SPAWN.appear.steps);
  }
}

import { SPAWN } from '../data/balance';
import { insideBy, RushClock, rushAhead, rushAngle, rushOriginInView, rushSize, type Extent, type RushRules } from '../rules/rush';
import { RushExit, type RushExitLook } from './rushExit';
import type { GameScene } from './scenes/GameScene';

/** 狗嚎的声音（音频会话出）；还没有时先借野猪冲锋那一声占位 */
const HOWL_SFX = 'sfx_hound_howl';
const HOWL_FALLBACK = 'sfx_boar_charge';
/** 狗嚎往左右声道偏多少（0..1）：从左边来就偏左 */
const HOWL_PAN = 0.8;

/**
 * 群袭在场景里的那一半（规则在 src/rules/rush.ts，这一关有没有群袭看 Level.rush，出口长什么样看 Level.rushExit）：
 * 到点先在骑士身后那一边嚎一声，嚎完过一会儿，从骑士身后 dist px 的地方一只接一只窜出来扑向骑士。
 * 有出口的图（第一关：地上裂开喷毒泥，src/game/rushExit.ts）就提前 lead 秒定出口、开始裂开，喷得最高时第一只窜出来；
 * 窜出来的时刻和离骑士多远都不变（出口按骑士 lead 秒后大约在的地方往后定）。
 * 窜出来那一下和平时从场地边上冒出来一样一格格显形（SPAWN.appear 的档数），只是快得多（RushRules.appearSec）。
 */
export class RushRunner {
  private readonly clock: RushClock;
  private readonly exit: RushExit | null;
  /** 嚎的时候定下的方向和那一刻的正后方（按群的编号） */
  private readonly angles = new Map<number, { a: number; center: number }>();
  /** 裂开的时候定下的出口（按群的编号） */
  private readonly origins = new Map<number, { x: number; y: number }>();
  /** 正在往外窜的：第几群、出口、还剩几只、下一只的倒计时 */
  private streams: { index: number; x: number; y: number; left: number; t: number }[] = [];
  /** 上一帧骑士在哪（算骑士现在的速度） */
  private last: { x: number; y: number } | null = null;
  private vx = 0;
  private vy = 0;

  /** 出口离场景物件至少多远（px）；没有出口的图 = 0，不管物件 */
  private readonly clearPx: number;
  /** 出口图从锚点往四边伸出多少（尽量整个落在画面里）；没有出口的图 = 0（窜出来那一点在画面里就行） */
  private readonly ext: Extent;

  constructor(private readonly g: GameScene, private readonly R: RushRules, look?: RushExitLook) {
    this.exit = RushExit.create(g, look);
    this.clearPx = this.exit ? (look?.clearPx ?? 0) : 0;
    this.ext = this.exit?.extent() ?? { l: 0, r: 0, t: 0, b: 0 };
    this.clock = new RushClock(R, this.exit?.lead ?? 0);
  }

  /** t = 这一局的秒数；endless = 无尽模式（at 用完以后接着来、越来越大）。和平时的刷怪一起开停 */
  update(dt: number, t: number, endless: boolean): void {
    const g = this.g;
    if (this.last && dt > 0) {
      this.vx = (g.kx - this.last.x) / dt;
      this.vy = (g.ky - this.last.y) / dt;
    }
    this.last = { x: g.kx, y: g.ky };
    for (const ev of this.clock.update(t, endless)) {
      if (ev.kind === 'warn') {
        const a = rushAngle(g.heading, g.rng.next(), this.R.behindSpread);
        this.angles.set(ev.index, { a, center: g.heading + Math.PI });
        g.audio.sfx(g.audio.has(HOWL_SFX) ? HOWL_SFX : HOWL_FALLBACK, { pan: Math.cos(a) * HOWL_PAN });
      } else if (ev.kind === 'open') {
        this.origins.set(ev.index, this.originFor(ev.index, this.exit?.lead ?? 0));
        const o = this.origins.get(ev.index)!;
        this.exit?.start(ev.index, o.x, o.y);
      } else {
        const o = this.origins.get(ev.index) ?? this.originFor(ev.index, 0);
        this.origins.delete(ev.index);
        this.streams.push({ index: ev.index, x: o.x, y: o.y, left: rushSize(this.R, ev.index), t: 0 });
      }
    }
    for (const s of this.streams) {
      s.t -= dt;
      while (s.t <= 0 && s.left > 0) {
        this.spawnOne(s.x, s.y);
        s.left--;
        s.t += this.R.gapSec;
      }
      if (s.left === 0) this.exit?.release(s.index);
    }
    this.streams = this.streams.filter((s) => s.left > 0);
  }

  /** 出口的画面：每帧都推（BOSS 出来、清场时刷怪停了，正在冒泡的泥照样干掉） */
  animate(dt: number): void {
    this.exit?.update(dt);
  }

  /** 出口上的灯（第一关：裂缝上一盏绿光） */
  lights(add: (x: number, y: number, r: number, color: number, intensity: number) => void, elapsed: number): void {
    this.exit?.lights(add, elapsed);
  }

  /**
   * 第 index 群的出口：骑士 lead 秒后大约在的地方往后 dist，在嚎那一刻的正后方左右 behindSpread 以内。
   * 先照嚎的时候定的方向；那一点不在画面里（骑士竖着跑、镜头往前探）或者压在四个角的界面底下，就在扇形里换个整个看得见的方向，
   * 放不进就挑露出来最多的（2026-12-02 Jacky：「尽量出在屏幕里」，src/rules/rush.ts 的 rushOriginInView）。
   * 画面 = 现在镜头看到的范围跟着骑士挪到 lead 秒后（狗窜出来那一刻，出口离骑士最远、最容易出画面）。
   * 离墙不够就转个方向；有出口的图时还要让开场景物件（能打碎的、地上的腐蚀液、场景小件，clearPx）：压在物件上的点算离墙不够
   */
  private originFor(index: number, lead: number): { x: number; y: number } {
    const g = this.g;
    const got = this.angles.get(index);
    this.angles.delete(index);
    const center = got?.center ?? g.heading + Math.PI;
    const a = got?.a ?? rushAngle(g.heading, g.rng.next(), this.R.behindSpread);
    const p = rushAhead(g.kx, g.ky, this.vx, this.vy, lead);
    const k = g.arena.clamp(p.x, p.y, 16);
    const pad = this.clearPx;
    const clearance = (x: number, y: number): number =>
      pad > 0 && (g.level.blocked(x, y, pad) || g.breakProps.inCircle(x, y, pad).length > 0) ? -1 : g.arena.clearance(x, y);
    const v = g.cameras.main.worldView;
    const view = { x: v.x + k.x - g.kx, y: v.y + k.y - g.ky, width: v.width, height: v.height };
    const covers = g.hudCovers();
    return rushOriginInView(k.x, k.y, a, center, this.R, clearance, (x, y) => insideBy(view, x, y, this.ext, covers));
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

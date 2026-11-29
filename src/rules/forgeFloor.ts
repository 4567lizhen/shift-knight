/**
 * 锻造室的升降地板（2026-11-28 Jacky：「把这个整个房间分成五个区域，然后每个区域在一定时间的时候会动，或者说在角色互动到一些道具的时候会动」，
 * 主线给的升降版本他回「可以，升降不错，而且可以和最后的 BOSS 战有联动」）。
 * 一块区域：up（能走）→ warn（抖、边缘亮警示，留时间逃）→ sunk（沉进熔炉：不能走，没跑掉的怪烧死、骑士掉血被弹回旁边）→ rise（升回来，还不能走）→ up。
 * 两种触发：按时间轮流沉（order 里的区域依次来）；拉杆（骑士撞一下，让它管的那块沉，拉杆自己有冷却）。
 * BOSS 战（MK II，2026-11-28 Jacky 点头的第二版方案）：auto / leversOn 关掉，只有 collapse 弄塌的才沉，而且沉下去不再升。
 * 纯规则，不 import Phaser：场地开关（RectShape.setZone）、伤害、画面在游戏那边，按 update 返回的事件做。
 */

/**
 * sinking（2026-11-29 Jacky：平台「开始疯狂的震动，然后缓缓的沉到铁水湖里面……玩家在这个平台消失的时候，是可以待在平台上的」）：
 * 预警完先慢慢沉 sinkingSec 秒，这段时间还能站人、能走开；沉到底（sunk）才关掉。sinkingSec 不写 / 0 = 和原来一样预警完直接沉下去
 */
export type FloorPhase = 'up' | 'warn' | 'sinking' | 'sunk' | 'rise';

export interface FloorCfg {
  warnSec: number;
  /** 预警完慢慢沉多久（还能站人）；0 / 不写 = 直接沉 */
  sinkingSec?: number;
  sunkSec: number;
  riseSec: number;
  /** 按时间轮流：第一次在第几秒，之后每隔几秒沉一块（BOSS 战可以改快：setEvery） */
  firstAt: number;
  everySec: number;
  /** 轮流的顺序（区域编号） */
  order: readonly string[];
  /** 拉杆拉过一次多久才能再拉 */
  leverCooldownSec: number;
}

export interface Lever {
  x: number;
  y: number;
  /** 管哪块区域 */
  zone: string;
}

export interface FloorEvents {
  /** 开始预警的区域 */
  warn: string[];
  /** 开始慢慢往下沉的（还能走） */
  sinking: string[];
  /** 这一帧沉下去的（场地关掉、结算掉下去的人和怪） */
  sink: string[];
  /** 开始往上升的 */
  rise: string[];
  /** 升到顶、又能走了的（场地打开） */
  up: string[];
}

export class SinkingFloors {
  private readonly state = new Map<string, { phase: FloorPhase; t: number }>();
  private nextAt: number;
  private idx = 0;
  private everySec: number;
  /** 每根拉杆还要冷却多久 */
  readonly leverCd: number[];
  /** 按时间轮流沉（BOSS 战关掉） */
  auto = true;
  /** 拉杆管不管用（BOSS 战关掉） */
  leversOn = true;
  /** 永久塌的区域：沉下去就停在 sunk，不再升 */
  private readonly gone = new Set<string>();

  constructor(zones: readonly string[], readonly cfg: FloorCfg, readonly levers: readonly Lever[] = []) {
    for (const z of zones) this.state.set(z, { phase: 'up', t: 0 });
    this.nextAt = cfg.firstAt;
    this.everySec = cfg.everySec;
    this.leverCd = levers.map(() => 0);
  }

  phase(zone: string): FloorPhase {
    return this.state.get(zone)?.phase ?? 'up';
  }

  /** 这个阶段走了几成（0–1） */
  progress(zone: string): number {
    const s = this.state.get(zone);
    if (!s) return 0;
    const sec = this.secOf(s.phase);
    return sec > 0 && Number.isFinite(sec) ? Math.min(1, s.t / sec) : 0;
  }

  /** 这个阶段多长 */
  private secOf(p: FloorPhase): number {
    return p === 'warn' ? this.cfg.warnSec : p === 'sinking' ? (this.cfg.sinkingSec ?? 0) : p === 'sunk' ? this.cfg.sunkSec : p === 'rise' ? this.cfg.riseSec : Infinity;
  }

  /** 改轮流沉的间隔（BOSS 第二阶段沉得更勤）；从现在起算 */
  setEvery(sec: number, now: number): void {
    this.everySec = sec;
    this.nextAt = Math.min(this.nextAt, now + sec);
  }

  /** 让一块区域开始沉（拉杆、BOSS 砸）；它现在不是 up 就不理，返回有没有开始 */
  trigger(zone: string): boolean {
    const s = this.state.get(zone);
    if (!s || s.phase !== 'up') return false;
    s.phase = 'warn';
    s.t = 0;
    return true;
  }

  /**
   * 永久塌（MK II 第二阶段撞塌工段）：还能走的先预警再沉；已经在预警 / 沉着的照常走完；正在升的直接退回沉着。之后不再升
   */
  collapse(zone: string): boolean {
    const s = this.state.get(zone);
    if (!s || this.gone.has(zone)) return false;
    this.gone.add(zone);
    if (s.phase === 'up') {
      s.phase = 'warn';
      s.t = 0;
    } else if (s.phase === 'rise') {
      s.phase = 'sunk';
      s.t = 0;
    }
    return true;
  }

  /** 这块是不是已经永久塌了（或正在塌） */
  collapsing(zone: string): boolean {
    return this.gone.has(zone);
  }

  /** 骑士在 (x, y)、半径 r：撞到哪根能拉的拉杆就拉，返回拉了哪根（-1 = 没拉） */
  touchLever(x: number, y: number, r: number): number {
    if (!this.leversOn) return -1;
    for (let i = 0; i < this.levers.length; i++) {
      const l = this.levers[i];
      if (this.leverCd[i] > 0 || Math.hypot(l.x - x, l.y - y) > r) continue;
      if (!this.trigger(l.zone)) continue;
      this.leverCd[i] = this.cfg.leverCooldownSec;
      return i;
    }
    return -1;
  }

  /** 往前走 dt 秒；now = 这一层开打多少秒（按时间轮流沉用）。返回这一帧发生的事 */
  update(dt: number, now: number): FloorEvents {
    const ev: FloorEvents = { warn: [], sinking: [], sink: [], rise: [], up: [] };
    for (let i = 0; i < this.leverCd.length; i++) this.leverCd[i] = Math.max(0, this.leverCd[i] - dt);
    // 按时间轮流：到点了就轮到下一块；那块正在沉（被拉杆拉了）就跳过，顺延给下一块
    if (this.auto && this.cfg.order.length > 0 && now >= this.nextAt) {
      for (let k = 0; k < this.cfg.order.length; k++) {
        const z = this.cfg.order[this.idx % this.cfg.order.length];
        this.idx++;
        if (this.trigger(z)) break;
      }
      this.nextAt = now + this.everySec;
    }
    for (const [zone, s] of this.state) {
      if (s.phase === 'up') continue;
      if (s.t === 0 && s.phase === 'warn') ev.warn.push(zone);
      s.t += dt;
      if (s.phase === 'sunk' && this.gone.has(zone)) continue;
      for (let guard = 0; guard < 4; guard++) {
        const sec = this.secOf(s.phase);
        if (s.t < sec) break;
        s.t -= sec;
        if (s.phase === 'warn' && (this.cfg.sinkingSec ?? 0) > 0) {
          s.phase = 'sinking';
          ev.sinking.push(zone);
        } else if (s.phase === 'warn' || s.phase === 'sinking') {
          s.phase = 'sunk';
          ev.sink.push(zone);
          if (this.gone.has(zone)) {
            s.t = 0;
            break;
          }
        } else if (s.phase === 'sunk') {
          s.phase = 'rise';
          ev.rise.push(zone);
        } else {
          s.phase = 'up';
          s.t = 0;
          ev.up.push(zone);
          break;
        }
      }
    }
    return ev;
  }
}

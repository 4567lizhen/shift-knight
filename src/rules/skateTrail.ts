/**
 * 滑轮身后的火带（2026-11-25 Jacky：脚下火花「基本就是弄几个纯色的色块」，要随档位变：
 * 低档「只在地上留下一点点的痕迹，然后慢慢消失」，高档「更长、更劲爆的痕迹」）。
 * 这里只管「火带现在由哪些点组成、每个点画多大、用第几个色阶」，不依赖 Phaser。
 *
 * 做法：每只滑轮走过的路记成一串点（每隔 1 个美术像素一个，编号固定）。每个点按「出生多久了」分两段：
 * - 烧（fireSec 内）：一团火，白芯在最里面，往外一级级变冷；越老越细、白芯先没；边缘按固定节拍一跳一跳地抖（逐帧画的感觉，不是平滑缩放）；
 *   偶尔往上窜一颗火舌；快烧完时一段一段地断开。
 * - 余烬（之后的 emberSec）：地上只剩零星的单个像素，橙 → 暗红 → 没，一颗一颗地灭，不是整条变淡。
 * 档位决定烧多久、多粗、火舌多不多、余烬留多久：1 档只有贴着脚的一点火和一小段余烬，5 档是一条长火带。
 * 每个点的随机数只跟它的编号有关，所以火带不会每帧乱闪；抖动只跟「编号 + 节拍」有关。
 */

export interface TrailGear {
  /** 烧多久（秒）、最粗处直径（美术像素）、火舌多不多（0–1）、余烬留多久（秒）、余烬多密（0–1） */
  fireSec: number;
  width: number;
  tongues: number;
  emberSec: number;
  emberDensity: number;
}

export interface TrailLook {
  gears: readonly TrailGear[];
  /** 边缘抖动的节拍（每秒几跳）和幅度（占粗细的比例） */
  flickerHz: number;
  flicker: number;
  /** 4 个色阶从里到外各占多粗（刚喷出来时），以及烧到头时各剩多少 */
  coreStart: readonly number[];
  coreEnd: readonly number[];
  /** 烧到这个比例之后开始断开；断得最厉害时有多少比例的点不画 */
  breakFrom: number;
  breakMax: number;
  /** 火舌往上窜多高（美术像素） */
  tongueRise: number;
}

/** 路上的一个点 */
export interface TrailPoint {
  x: number;
  y: number;
  /** 出生时刻（秒）和当时的档位（1 起） */
  born: number;
  gear: number;
  /** 沿路的固定编号 */
  n: number;
}

/** 要画的一小团：中心（世界坐标，屏幕像素）、直径（美术像素，整数）、色阶（0 = 最热；余烬用 3 以上） */
export interface TrailBlob {
  x: number;
  y: number;
  d: number;
  tone: number;
}

function hash(a: number, b: number): number {
  let h = (Math.imul(a, 374761393) + Math.imul(b, 668265263)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export class SkateTrail {
  private pts: TrailPoint[] = [];
  private count = 0;
  private last: { x: number; y: number } | null = null;
  private carry = 0;

  /** look：画法；stepPx：相邻两个点隔多远（屏幕像素，= 1 个美术像素）；salt：左右脚各给一个，免得两条火带长得一样 */
  constructor(private readonly look: TrailLook, private readonly stepPx: number, private readonly salt: number) {}

  /** 滑轮现在在 (x, y)。emit = false（比如过热锁档）时不留新的点，旧的照常烧完 */
  update(now: number, x: number, y: number, gear: number, emit: boolean): void {
    if (this.last && emit) {
      const dx = x - this.last.x;
      const dy = y - this.last.y;
      const dist = Math.hypot(dx, dy);
      // 一帧跳了老远（传送、换场）就不连线
      if (dist < this.stepPx * 40) {
        let s = this.stepPx - this.carry;
        while (s <= dist) {
          const k = s / dist;
          this.pts.push({ x: this.last.x + dx * k, y: this.last.y + dy * k, born: now, gear, n: this.count++ });
          s += this.stepPx;
        }
        this.carry = (this.carry + dist) % this.stepPx;
      }
    }
    this.last = { x, y };
    // 过期的都在最前面
    let dead = 0;
    while (dead < this.pts.length && now - this.pts[dead].born >= this.lifeOf(this.pts[dead].gear)) dead++;
    if (dead > 0) this.pts.splice(0, dead);
  }

  reset(): void {
    this.pts = [];
    this.last = null;
    this.carry = 0;
  }

  get length(): number {
    return this.pts.length;
  }

  private gearLook(gear: number): TrailGear {
    const G = this.look.gears;
    return G[Math.max(0, Math.min(G.length - 1, gear - 1))];
  }

  private lifeOf(gear: number): number {
    const g = this.gearLook(gear);
    return g.fireSec + g.emberSec;
  }

  /**
   * 这一刻要画的全部小团。先出冷的再出热的（调用方按顺序画，热的盖在冷的上面）。
   * 色阶 0–3 是火（白芯 → 最外一圈），4 和 5 是余烬（亮、暗）。
   */
  blobs(now: number): TrailBlob[] {
    const L = this.look;
    const out: TrailBlob[] = [];
    const tick = Math.floor(now * L.flickerHz);
    const nFire = L.coreStart.length;
    for (let tone = nFire - 1; tone >= 0; tone--) {
      for (const p of this.pts) {
        const g = this.gearLook(p.gear);
        const age = now - p.born;
        if (age >= g.fireSec) continue;
        const a = age / g.fireSec;
        // 快烧完时一段一段断开（按 3 个点一组，断的是一小段而不是单个像素）
        if (a > L.breakFrom && hash(Math.floor(p.n / 3) + this.salt, 7) < ((a - L.breakFrom) / (1 - L.breakFrom)) * L.breakMax) continue;
        const shrink = Math.pow(1 - a, 0.6);
        const flick = 1 + L.flicker * (hash(p.n + this.salt, tick) * 2 - 1);
        const frac = L.coreStart[tone] + (L.coreEnd[tone] - L.coreStart[tone]) * a;
        const d = Math.round(g.width * shrink * flick * frac);
        if (d >= 1) out.push({ x: p.x, y: p.y, d, tone });
        // 火舌：最外两级，偶尔在上方窜一颗（火往上走）
        if (tone >= nFire - 2 && g.tongues > 0 && hash(p.n + this.salt, tick + 31 + tone) < g.tongues * 0.22 * (1 - a)) {
          const rise = 1 + Math.floor(hash(p.n, tick + 5) * L.tongueRise);
          out.push({ x: p.x, y: p.y - (Math.ceil((g.width * shrink) / 2) + rise) * this.stepPx, d: tone === nFire - 1 && g.width >= 4 ? 2 : 1, tone });
        }
      }
    }
    // 余烬：一颗一颗地灭
    for (const p of this.pts) {
      const g = this.gearLook(p.gear);
      const age = now - p.born - g.fireSec;
      if (age < 0) continue;
      const b = age / g.emberSec;
      const r = hash(p.n + this.salt, 99);
      // 只有一部分点留余烬；每颗有自己的熄灭时刻
      if (r > g.emberDensity) continue;
      const dieAt = 0.15 + 0.85 * hash(p.n + this.salt, 123);
      if (b >= dieAt) continue;
      out.push({ x: p.x, y: p.y, d: 1, tone: b < dieAt * 0.45 ? nFire : nFire + 1 });
    }
    return out;
  }

  /** 给火带打光用：沿着还在烧的那一段，每隔 everyPts 个点取一个，带上「还剩多少火」（1 = 刚喷出来） */
  lightPoints(now: number, everyPts: number): { x: number; y: number; k: number }[] {
    const out: { x: number; y: number; k: number }[] = [];
    for (let i = this.pts.length - 1; i >= 0; i -= everyPts) {
      const p = this.pts[i];
      const g = this.gearLook(p.gear);
      const a = (now - p.born) / g.fireSec;
      if (a >= 1) break;
      out.push({ x: p.x, y: p.y, k: 1 - a });
    }
    return out;
  }
}

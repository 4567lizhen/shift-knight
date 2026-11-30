import type { Rng } from './rng';

/**
 * 贴地雾的小网格流体（2026-11-28 Jacky：「浓雾会根据你这个人物的动作做出反应……稍微有那种流体模仿的那种感觉」；
 * 调研和出处见 docs/调研/交互式地面雾.md）。算法是 Jos Stam「Real-Time Fluid Dynamics for Games」（Stable Fluids）的简化版：
 * 速度：半拉格朗日平流 + 压力投影（Gauss-Seidel），不做速度扩散；怎么折腾都不会算炸。加了几样游戏要用的东西：
 *   src   散度源：爆炸把雾往外推（纯径向的速度会被投影抹掉，所以改成「这一片要往外冒」）；负数 = 往回吸
 *   base  雾的原始浓淡（跟着世界走、慢慢飘的噪声团）
 *   shift 模拟窗口跟着镜头按整格挪，只算镜头附近
 * 第四版（2026-11-28 Jacky：「受到玩家影响的雾气都是直接消失了，而不是像现实中一样被吹到一边，和其他的雾气形成更浓的雾」
 * 「玩家带动了气流，将雾气吹开，而当气流稳定下来，雾气就又会慢慢铺开」）：
 *   雾量守恒  浓淡不再倒着找（会凭空多出、少掉），改成每格的雾整份往前挪、按远近分给四格；也不再有「直接吹薄」，被推走的雾都堆到旁边
 *   推        pu / pv：只推雾、不进压力投影的气流（身体把雾挤开、刀光把雾扇开、爆炸把雾掀开），会挤出空地、堆出浓雾，很快停
 *   回流      相邻两格比「比原始浓淡多出多少」，多的往少的那边流，流速 = settle × 两格之差（格 / 秒），最快 settleMax：
 *             刚吹开时差得大、回得快，快平了就慢慢铺开；只往稀处流，不会来回荡（按两格之间的边算，一格一格交替的花纹也会被抹平）
 *   搅过的雾  s：每格的雾里有多少是刚被推过的（0 ~ 这格的雾）。推得够快的地方记上，跟着雾一起挪、一起流回去，慢慢淡掉（mark）。
 *             画面把这部分画得更厚（Jacky：「两边堆积的雾的那种视觉效果再弄得厚一点，这样的话挥刀才能看到挥刀的痕迹」），
 *             平常没人碰的雾不受影响
 * 位置单位：格；速度单位：格 / 秒。纯 TypeScript，只用 Float32Array。画面在 src/game/fluidFog.ts，数在 src/data/fog.ts。
 */
export interface FogFluidCfg {
  /** 解压力迭代几次（越多漩涡越完整、越费） */
  iters: number;
  /** 速度每秒衰减（越大搅起来的风停得越快） */
  drag: number;
  /** 浓淡每秒原地往原始浓淡回多少（第四版起只是兜底：窗口边上流进流出的误差；主要靠 settle 回流） */
  regen: number;
  /** 回流：相邻两格之间的流速（格 / 秒）= settle × 两格「比原始浓淡多出来的浓度」之差；0 = 不回流 */
  settle?: number;
  /** 回流最快多少格 / 秒 */
  settleMax?: number;
  /** 推（pu / pv）每秒衰减；越大推完停得越快 */
  pushDecay?: number;
  /**
   * 搅过的雾：推的速度过了 from（格 / 秒）开始记，到 full 记满（这格的雾全算搅过的）；记上的每秒按 decay 淡掉。不给 = 不记
   */
  mark?: { from: number; full: number; decay: number };
  /** 涡量增强：粗网格会把小漩涡磨掉，按涡量的梯度补一点转动（0 = 不补） */
  vort: number;
  /** 爆炸的「往外冒」每秒衰减 */
  srcDecay: number;
  /**
   * 雾自己的气流（2026-11-28 Jacky 试玩：「它分布的太均匀，就不像正常的雾，它不会自己流动」）：几道很长的波叠起来的打旋的慢风，
   * 只用来带着雾走（不进压力、不衰减），所以没人碰时雾也在缓缓流动、变形。每道波 = [横向波数, 纵向波数, 幅度, 每秒转多少（弧度）, 起始相位]，
   * 风速 ≈ 幅度 × 波数（格 / 秒）。不给 = 没有
   */
  wind?: readonly (readonly [number, number, number, number, number])[];
  /**
   * 毒气（2026-11-30 Jacky：巨蛇的毒液池「最好能释放出绿色的这个雾气，就是毒气」）：和雾分开记的另一份浓淡 g，
   * 跟着同一股气流走（骑士犁开、刀扇开、爆炸掀开都一样），没有原始浓淡、不回流；每秒按 decay 淡掉，按 spread 往四周铺开（扩散，格² / 秒）。
   * rise：毒气往上升（俯视角里升起来 = 在画面上往上飘），额外往 −y 走多快（格 / 秒）。不给 = 没有毒气
   */
  gas?: { decay: number; spread: number; rise?: number };
}

/** 速度比这个还小（格 / 秒）的格子当它不动：一秒挪不到五十分之一格 */
const STILL = 0.02;

export class FogFluid {
  u: Float32Array;
  v: Float32Array;
  /** 只推雾的气流（格 / 秒）：不进压力投影，所以能把雾挤开、堆起来 */
  readonly pu: Float32Array;
  readonly pv: Float32Array;
  d: Float32Array;
  /** 每格的雾里刚被推过的有多少（0 ~ d） */
  s: Float32Array;
  /** 毒气浓淡（cfg.gas）：只有 addGas 喷出来的，没有原始浓淡 */
  g: Float32Array;
  private g0: Float32Array;
  /** 窗口里还有没有毒气（没有就整段不算） */
  private gasLive = false;
  readonly base: Float32Array;
  private u0: Float32Array;
  private v0: Float32Array;
  private d0: Float32Array;
  private s0: Float32Array;
  private readonly p: Float32Array;
  private readonly div: Float32Array;
  private readonly src: Float32Array;
  private readonly curl: Float32Array;
  private readonly tmp: Float32Array;
  /** 这一帧雾自己的气流（格 / 秒），只带浓淡走 */
  private readonly wu: Float32Array;
  private readonly wv: Float32Array;
  private readonly ca: Float32Array;
  private readonly sa: Float32Array;
  private readonly cb: Float32Array;
  private readonly sb: Float32Array;

  constructor(
    readonly w: number,
    readonly h: number,
    readonly cfg: FogFluidCfg,
  ) {
    const n = w * h;
    this.u = new Float32Array(n);
    this.v = new Float32Array(n);
    this.pu = new Float32Array(n);
    this.pv = new Float32Array(n);
    this.d = new Float32Array(n);
    this.base = new Float32Array(n);
    this.u0 = new Float32Array(n);
    this.v0 = new Float32Array(n);
    this.d0 = new Float32Array(n);
    this.s = new Float32Array(n);
    this.s0 = new Float32Array(n);
    this.g = new Float32Array(n);
    this.g0 = new Float32Array(n);
    this.p = new Float32Array(n);
    this.div = new Float32Array(n);
    this.src = new Float32Array(n);
    this.curl = new Float32Array(n);
    this.tmp = new Float32Array(n);
    this.wu = new Float32Array(n);
    this.wv = new Float32Array(n);
    this.ca = new Float32Array(w);
    this.sa = new Float32Array(w);
    this.cb = new Float32Array(h);
    this.sb = new Float32Array(h);
  }

  /**
   * 算这一帧雾自己的气流（流函数 ψ = Σ 幅度 × sin(kx·X + ky·Y + 相位 + 转速 × t) 的旋度，天然不会挤成一团）。
   * (ox, oy) = 窗口左上角那一格在世界上是第几格（气流钉在世界上，镜头动的时候不跟着跑）；t = 秒
   */
  private windAt(ox: number, oy: number, t: number): boolean {
    const W = this.cfg.wind;
    if (!W || W.length === 0) return false;
    const w = this.w;
    const h = this.h;
    const wu = this.wu;
    const wv = this.wv;
    wu.fill(0);
    wv.fill(0);
    const ca = this.ca;
    const sa = this.sa;
    const cb = this.cb;
    const sb = this.sb;
    for (const [kx, ky, amp, omega, phase] of W) {
      // cos(a + b) = cos a · cos b − sin a · sin b，按列、按行各算一次
      for (let x = 0; x < w; x++) {
        const a = kx * (x + ox) + phase + omega * t;
        ca[x] = Math.cos(a);
        sa[x] = Math.sin(a);
      }
      for (let y = 0; y < h; y++) {
        const b = ky * (y + oy);
        cb[y] = Math.cos(b);
        sb[y] = Math.sin(b);
      }
      const au = amp * ky;
      const av = -amp * kx;
      for (let y = 0; y < h; y++) {
        const c0 = cb[y];
        const s0 = sb[y];
        let i = y * w;
        for (let x = 0; x < w; x++, i++) {
          const c = ca[x] * c0 - sa[x] * s0;
          wu[i] += au * c;
          wv[i] += av * c;
        }
      }
    }
    return true;
  }

  /** 浓淡一下子回到原始浓淡、风全停（开局、镜头瞬移时用） */
  reset(): void {
    this.d.set(this.base);
    this.s.fill(0);
    this.g.fill(0);
    this.gasLive = false;
    this.u.fill(0);
    this.v.fill(0);
    this.pu.fill(0);
    this.pv.fill(0);
    this.p.fill(0);
    this.src.fill(0);
  }

  /**
   * 往前算 dt 秒；at = 窗口在世界上的位置（格）和时间（秒），算雾自己的气流用（不给 = 没有自己的气流）；
   * at.drift = 原始浓淡整体飘的速度（格 / 秒），雾跟着一起飘
   */
  step(dt: number, at?: { ox: number; oy: number; t: number; drift?: readonly [number, number] }): void {
    const w = this.w;
    const h = this.h;
    const C = this.cfg;
    const windy = at ? this.windAt(at.ox, at.oy, at.t) : false;
    // ① 涡量增强
    if (C.vort > 0) {
      const u = this.u;
      const v = this.v;
      const curl = this.curl;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) curl[i] = 0.5 * (v[i + 1] - v[i - 1] - u[i + w] + u[i - w]);
      }
      const e = C.vort * dt;
      for (let j = 2; j < h - 2; j++) {
        let i = j * w + 2;
        for (let x = 2; x < w - 2; x++, i++) {
          const gx = 0.5 * (Math.abs(curl[i + 1]) - Math.abs(curl[i - 1]));
          const gy = 0.5 * (Math.abs(curl[i + w]) - Math.abs(curl[i - w]));
          const len = Math.sqrt(gx * gx + gy * gy) + 1e-5;
          const c = curl[i];
          u[i] += (e * gy * c) / len;
          v[i] -= (e * gx * c) / len;
        }
      }
    }
    // ② 速度自己带着自己走（半拉格朗日：从这一格倒着找它是从哪来的）
    let t = this.u;
    this.u = this.u0;
    this.u0 = t;
    t = this.v;
    this.v = this.v0;
    this.v0 = t;
    const xMax = w - 1.5;
    const yMax = h - 1.5;
    {
      const u = this.u;
      const v = this.v;
      const u0 = this.u0;
      const v0 = this.v0;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          const uu = u0[i];
          const vv = v0[i];
          // 几乎不动的格子不用倒着找（大部分格子是静的，省一半时间）
          if (uu < STILL && uu > -STILL && vv < STILL && vv > -STILL) {
            u[i] = uu;
            v[i] = vv;
            continue;
          }
          let sx = x - dt * uu;
          let sy = j - dt * vv;
          if (sx < 0.5) sx = 0.5;
          else if (sx > xMax) sx = xMax;
          if (sy < 0.5) sy = 0.5;
          else if (sy > yMax) sy = yMax;
          const x0 = sx | 0;
          const y0 = sy | 0;
          const fx = sx - x0;
          const fy = sy - y0;
          const k = y0 * w + x0;
          const a = (1 - fx) * (1 - fy);
          const b = fx * (1 - fy);
          const c = (1 - fx) * fy;
          const e = fx * fy;
          u[i] = a * u0[k] + b * u0[k + 1] + c * u0[k + w] + e * u0[k + w + 1];
          v[i] = a * v0[k] + b * v0[k + 1] + c * v0[k + w] + e * v0[k + w + 1];
        }
      }
    }
    // ③ 压力投影：让流进流出平衡（雾才会绕着走、打旋，而不是被压成一团）；src > 0 的地方往外冒
    {
      const u = this.u;
      const v = this.v;
      const p = this.p;
      const div = this.div;
      const src = this.src;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) div[i] = -0.5 * (u[i + 1] - u[i - 1] + v[i + w] - v[i - w]) + src[i];
      }
      // 压力接着上一帧的算（热启动）；边上一圈压力 = 0（窗口外面是开的，雾能流出去）
      for (let it = 0; it < C.iters; it++) {
        for (let j = 1; j < h - 1; j++) {
          let i = j * w + 1;
          for (let x = 1; x < w - 1; x++, i++) p[i] = (div[i] + p[i - 1] + p[i + 1] + p[i - w] + p[i + w]) * 0.25;
        }
      }
      const damp = Math.exp(-C.drag * dt);
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          u[i] = (u[i] - 0.5 * (p[i + 1] - p[i - 1])) * damp;
          v[i] = (v[i] - 0.5 * (p[i + w] - p[i - w])) * damp;
        }
      }
      const sd = Math.exp(-C.srcDecay * dt);
      for (let i = 0; i < src.length; i++) src[i] *= sd;
    }
    // ④ 雾跟着流走（守恒：每格的雾整份挪到它要去的地方、按远近分给那里的四格，一点都不会凭空多出来或少掉）。
    // 带着雾走的 = 搅起来的风 + 推 + 雾自己的气流 + 整体飘
    t = this.d;
    this.d = this.d0;
    this.d0 = t;
    t = this.s;
    this.s = this.s0;
    this.s0 = t;
    const gasOn = this.gasLive;
    if (gasOn) {
      t = this.g;
      this.g = this.g0;
      this.g0 = t;
      this.g.fill(0);
    }
    {
      const u = this.u;
      const v = this.v;
      const pu = this.pu;
      const pv = this.pv;
      const d = this.d;
      const d0 = this.d0;
      const s = this.s;
      const s0 = this.s0;
      const g = this.g;
      const g0 = this.g0;
      const M = C.mark;
      const mFrom2 = M ? M.from * M.from : Infinity;
      const mSpan = M ? 1 / Math.max(1e-6, M.full - M.from) : 0;
      const base = this.base;
      const wu = this.wu;
      const wv = this.wv;
      const du = at?.drift?.[0] ?? 0;
      const dv = at?.drift?.[1] ?? 0;
      const rise = C.gas?.rise ?? 0;
      const xHi = w - 1;
      const yHi = h - 1;
      d.fill(0);
      s.fill(0);
      for (let j = 0; j < h; j++) {
        let i = j * w;
        for (let x = 0; x < w; x++, i++) {
          const m = d0[i];
          const gm = gasOn ? g0[i] : 0;
          if (m <= 0 && gm <= 0) continue;
          // 这格被推得够快：记上「搅过」
          let ms = 0;
          if (m > 0) {
            ms = s0[i];
            const pp = pu[i] * pu[i] + pv[i] * pv[i];
            if (pp > mFrom2) {
              const k = (Math.sqrt(pp) - M!.from) * mSpan;
              const want = k >= 1 ? m : m * k;
              if (ms < want) ms = want;
            }
            if (ms > m) ms = m;
          }
          let uu = u[i] + pu[i] + du;
          let vv = v[i] + pv[i] + dv;
          if (windy) {
            uu += wu[i];
            vv += wv[i];
          }
          // 毒气多一份往上升（rise），单独算它落到哪四格
          if (gm > 0) {
            const gv = vv - rise;
            if (uu < STILL && uu > -STILL && gv < STILL && gv > -STILL) g[i] += gm;
            else {
              let gx = x + dt * uu;
              let gy = j + dt * gv;
              if (gx < 0) gx = 0;
              else if (gx > xHi) gx = xHi;
              if (gy < 0) gy = 0;
              else if (gy > yHi) gy = yHi;
              let gx0 = gx | 0;
              let gy0 = gy | 0;
              if (gx0 > w - 2) gx0 = w - 2;
              if (gy0 > h - 2) gy0 = h - 2;
              const fx = gx - gx0;
              const fy = gy - gy0;
              const k = gy0 * w + gx0;
              g[k] += gm * (1 - fx) * (1 - fy);
              g[k + 1] += gm * fx * (1 - fy);
              g[k + w] += gm * (1 - fx) * fy;
              g[k + w + 1] += gm * fx * fy;
            }
          }
          if (m <= 0) continue;
          if (uu < STILL && uu > -STILL && vv < STILL && vv > -STILL) {
            d[i] += m;
            s[i] += ms;
            continue;
          }
          let tx = x + dt * uu;
          let ty = j + dt * vv;
          if (tx < 0) tx = 0;
          else if (tx > xHi) tx = xHi;
          if (ty < 0) ty = 0;
          else if (ty > yHi) ty = yHi;
          let x0 = tx | 0;
          let y0 = ty | 0;
          if (x0 > w - 2) x0 = w - 2;
          if (y0 > h - 2) y0 = h - 2;
          const fx = tx - x0;
          const fy = ty - y0;
          const k = y0 * w + x0;
          const a = (1 - fx) * (1 - fy);
          const b = fx * (1 - fy);
          const c = (1 - fx) * fy;
          const e = fx * fy;
          d[k] += m * a;
          d[k + 1] += m * b;
          d[k + w] += m * c;
          d[k + w + 1] += m * e;
          if (ms > 0) {
            s[k] += ms * a;
            s[k + 1] += ms * b;
            s[k + w] += ms * c;
            s[k + w + 1] += ms * e;
          }
        }
      }
      // ⑤ 回流（毒气不回流：它没有原始浓淡，只往四周铺开、慢慢淡掉）
      this.settle(dt);
      if (gasOn) this.gasStep(dt);
      // 原地慢慢回到原始浓淡（兜底）；推每秒衰减
      const kr = 1 - Math.exp(-C.regen * dt);
      const pd = Math.exp(-(C.pushDecay ?? 0) * dt);
      const sd = Math.exp(-(M?.decay ?? 0) * dt);
      for (let i = 0; i < d.length; i++) {
        d[i] += (base[i] - d[i]) * kr;
        pu[i] *= pd;
        pv[i] *= pd;
        const q = s[i] * sd;
        s[i] = q > d[i] ? d[i] : q;
      }
      // 边上一圈：浓淡 = 原始浓淡（流出去的就没了、往里流的从这里补），速度照抄里面那一格
      const last = (h - 1) * w;
      for (let x = 0; x < w; x++) {
        d[x] = base[x];
        d[last + x] = base[last + x];
        s[x] = 0;
        s[last + x] = 0;
        u[x] = u[w + x];
        v[x] = v[w + x];
        u[last + x] = u[last - w + x];
        v[last + x] = v[last - w + x];
      }
      for (let j = 0; j < h; j++) {
        const r = j * w;
        d[r] = base[r];
        d[r + w - 1] = base[r + w - 1];
        s[r] = 0;
        s[r + w - 1] = 0;
        u[r] = u[r + 1];
        v[r] = v[r + 1];
        u[r + w - 1] = u[r + w - 2];
        v[r + w - 1] = v[r + w - 2];
      }
    }
  }

  /**
   * 毒气往四周铺开（显式扩散，每小步系数不过 0.2，不会算炸；雾量守恒）、每秒按 decay 淡掉；边上一圈清零（流出窗口的就没了）。
   * 全窗口最浓的一格也淡到看不出来时整份清零、停算
   */
  private gasStep(dt: number): void {
    const G = this.cfg.gas;
    const w = this.w;
    const h = this.h;
    const g = this.g;
    if (G && G.spread > 0) {
      const k = G.spread * dt;
      const n = Math.max(1, Math.ceil(k / 0.2));
      const kk = k / n;
      const t = this.tmp;
      for (let s = 0; s < n; s++) {
        t.set(g);
        for (let j = 1; j < h - 1; j++) {
          let i = j * w + 1;
          for (let x = 1; x < w - 1; x++, i++) g[i] = t[i] + kk * (t[i - 1] + t[i + 1] + t[i - w] + t[i + w] - 4 * t[i]);
        }
      }
    }
    const dk = Math.exp(-(G?.decay ?? 0) * dt);
    let hi = 0;
    for (let i = 0; i < g.length; i++) {
      const q = g[i] * dk;
      g[i] = q;
      if (q > hi) hi = q;
    }
    const last = (h - 1) * w;
    for (let x = 0; x < w; x++) {
      g[x] = 0;
      g[last + x] = 0;
    }
    for (let j = 0; j < h; j++) {
      g[j * w] = 0;
      g[j * w + w - 1] = 0;
    }
    if (hi < 1e-4) {
      g.fill(0);
      this.gasLive = false;
    }
  }

  /**
   * 回流：相邻两格（按两格之间的边算）比「比原始浓淡多出多少」，多的那格往少的那格流，流速 settle × 差（最快 settleMax），
   * 挪的量 = 流速 × 时间 × 上游那格的雾。分几小步算（一步挪太多会来回荡），每条边一小步最多挪上游的五分之一（不会挪成负的）
   */
  private settle(dt: number): void {
    const S = this.cfg.settle ?? 0;
    if (S <= 0) return;
    const sMax = this.cfg.settleMax ?? Infinity;
    const w = this.w;
    const h = this.h;
    const d = this.d;
    const sv = this.s;
    const base = this.base;
    const e = this.tmp;
    const n = Math.max(1, Math.ceil(dt * S * 8));
    // 挪走的雾按比例带走「搅过」的那部分
    const carry = (from: number, to: number, m: number): void => {
      const df = d[from];
      if (sv[from] > 0 && df > 1e-9) {
        const q = (m * sv[from]) / df;
        sv[from] -= q;
        sv[to] += q;
      }
      d[from] = df - m;
      d[to] += m;
    };
    const hs = dt / n;
    const flow = (a: number, b: number): void => {
      let q = S * (e[a] - e[b]);
      if (q > sMax) q = sMax;
      else if (q < -sMax) q = -sMax;
      if (q > 0) carry(a, b, Math.min(q * hs, 0.2) * d[a]);
      else if (q < 0) carry(b, a, Math.min(-q * hs, 0.2) * d[b]);
    };
    for (let s = 0; s < n; s++) {
      for (let i = 0; i < d.length; i++) e[i] = d[i] - base[i];
      for (let j = 0; j < h; j++) {
        const r = j * w;
        for (let x = 0; x < w - 1; x++) flow(r + x, r + x + 1);
      }
      for (let j = 0; j < h - 1; j++) {
        const r = j * w;
        for (let x = 0; x < w; x++) flow(r + x, r + x + w);
      }
    }
  }

  /** 圆形范围里每一格调一次 fn(格子下标, 权重 0~1)：中间 1，往外平滑降到 0 */
  private splat(cx: number, cy: number, r: number, fn: (i: number, k: number) => void): void {
    const w = this.w;
    const h = this.h;
    const x0 = Math.max(1, Math.floor(cx - r));
    const x1 = Math.min(w - 2, Math.ceil(cx + r));
    const y0 = Math.max(1, Math.floor(cy - r));
    const y1 = Math.min(h - 2, Math.ceil(cy + r));
    const rr = r * r;
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const q = ((x - cx) * (x - cx) + (y - cy) * (y - cy)) / rr;
        if (q >= 1) continue;
        fn(y * w + x, (1 - q) * (1 - q));
      }
    }
  }

  /** 一个东西在雾里走：把它脚边的雾往它走的方向带（k = 带得多紧，0~1） */
  dragAlong(cx: number, cy: number, r: number, vx: number, vy: number, k: number): void {
    const u = this.u;
    const v = this.v;
    this.splat(cx, cy, r, (i, f) => {
      u[i] += (vx - u[i]) * k * f;
      v[i] += (vy - v[i]) * k * f;
    });
  }

  /** 一阵风：直接加速度（刀光、子弹） */
  impulse(cx: number, cy: number, r: number, ix: number, iy: number): void {
    const u = this.u;
    const v = this.v;
    this.splat(cx, cy, r, (i, f) => {
      u[i] += ix * f;
      v[i] += iy * f;
    });
  }

  /** 添雾：圆形范围里每格多 amount 的浓淡（中间最多、往外越来越少）。锻造室的蒸汽陷阱喷雾用（雾量不再守恒，多出来的靠回流、长回原样慢慢散掉） */
  add(cx: number, cy: number, r: number, amount: number): void {
    const d = this.d;
    this.splat(cx, cy, r, (i, f) => {
      d[i] += amount * f;
    });
  }

  /**
   * 这一片（圆心 (cx, cy)、半径 r 格）的浓淡往原始浓淡靠 k（0~1，这一步靠多少；圈边 soft 格以内越往外越松）。
   * 锻造室的蒸汽团用：原始浓淡里有这团蒸汽，雾就长到它那么浓；蒸汽散了（原始浓淡回到 0），雾跟着淡掉
   */
  relax(cx: number, cy: number, r: number, k: number, soft = 2): void {
    const w = this.w;
    const d = this.d;
    const s = this.s;
    const base = this.base;
    const x0 = Math.max(1, Math.floor(cx - r));
    const x1 = Math.min(w - 2, Math.ceil(cx + r));
    const y0 = Math.max(1, Math.floor(cy - r));
    const y1 = Math.min(this.h - 2, Math.ceil(cy + r));
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const q = Math.hypot(x - cx, y - cy);
        if (q >= r) continue;
        const f = q > r - soft ? (r - q) / soft : 1;
        const i = y * w + x;
        d[i] += (base[i] - d[i]) * k * f;
        if (s[i] > d[i]) s[i] = d[i];
      }
    }
  }

  /** 喷毒气：圆形范围里每格多 amount 的毒气（中间最多、往外越来越少） */
  addGas(cx: number, cy: number, r: number, amount: number): void {
    if (amount <= 0) return;
    const g = this.g;
    this.splat(cx, cy, r, (i, f) => {
      g[i] += amount * f;
    });
    this.gasLive = true;
  }

  /** 窗口里（不算边上一圈）一共有多少毒气 */
  gasTotal(): number {
    const w = this.w;
    const h = this.h;
    let s = 0;
    for (let j = 1; j < h - 1; j++) for (let x = 1; x < w - 1; x++) s += this.g[j * w + x];
    return s;
  }

  /** 爆炸：这一片往外冒（rate 越大推得越猛，负数 = 往回吸），会自己很快停 */
  burst(cx: number, cy: number, r: number, rate: number): void {
    const s = this.src;
    this.splat(cx, cy, r, (i, f) => {
      s[i] += rate * f;
    });
  }

  /** 推：圆形范围里只推雾的气流往 (tx, ty)（格 / 秒）靠，k = 靠得多紧（0~1，中间按 k、往外越来越松）。刀光、子弹用 */
  push(cx: number, cy: number, r: number, tx: number, ty: number, k: number): void {
    const pu = this.pu;
    const pv = this.pv;
    this.splat(cx, cy, r, (i, f) => {
      pu[i] += (tx - pu[i]) * k * f;
      pv[i] += (ty - pv[i]) * k * f;
    });
  }

  /**
   * 往外掀：圆形范围里的雾被往外推（speed 格 / 秒，k 同上），推到圈外堆起来；正中间那几格往随便一个方向推（不然会留一个点）。爆炸用
   */
  pushOut(cx: number, cy: number, r: number, speed: number, k: number): void {
    const pu = this.pu;
    const pv = this.pv;
    const w = this.w;
    this.splat(cx, cy, r, (i, f) => {
      const x = i % w;
      const y = (i - x) / w;
      let nx = x - cx;
      let ny = y - cy;
      const len = Math.hypot(nx, ny);
      if (len > 0.3) {
        nx /= len;
        ny /= len;
      } else {
        const a = ((x * 7 + y * 13) % 8) * (Math.PI / 4);
        nx = Math.cos(a);
        ny = Math.sin(a);
      }
      // 圈里差不多一样快地往外推，到圈边才松（f 是正中最紧的那种，这里换成平一点的）
      const g = Math.sqrt(f);
      pu[i] += (nx * speed - pu[i]) * k * g;
      pv[i] += (ny * speed - pv[i]) * k * g;
    });
  }

  /**
   * 挤开：一个东西朝 (mx, my)（单位向量）走，身边 r 格以内的雾被往两边挤（side 格 / 秒），它前面的雾再往前顶一点（fwd × side）；
   * 正好在它走的那条线上的格子交替往左、往右挤（不然那一线会被一路顶着走）。k 同上。骑士、怪、子弹用
   */
  shove(cx: number, cy: number, r: number, mx: number, my: number, side: number, fwd: number, k: number): void {
    const pu = this.pu;
    const pv = this.pv;
    const w = this.w;
    const lx = -my;
    const ly = mx;
    this.splat(cx, cy, r, (i, f) => {
      const x = i % w;
      const y = (i - x) / w;
      const ox = x - cx;
      const oy = y - cy;
      const s = ox * lx + oy * ly;
      const sg = s > 0.05 ? 1 : s < -0.05 ? -1 : (x + y) & 1 ? 1 : -1;
      const ahead = ox * mx + oy * my > 0 ? fwd : 0;
      const tx = (sg * lx + ahead * mx) * side;
      const ty = (sg * ly + ahead * my) * side;
      pu[i] += (tx - pu[i]) * k * f;
      pv[i] += (ty - pv[i]) * k * f;
    });
  }

  /** 窗口里（不算边上一圈）一共有多少雾 */
  total(): number {
    const w = this.w;
    const h = this.h;
    let s = 0;
    for (let j = 1; j < h - 1; j++) for (let x = 1; x < w - 1; x++) s += this.d[j * w + x];
    return s;
  }

  /** (cx, cy) 这一点的雾有多浓（最近的那一格；窗口外 = 0） */
  densityAt(cx: number, cy: number): number {
    const x = cx | 0;
    const y = cy | 0;
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return 0;
    return this.d[y * this.w + x];
  }

  /** 窗口往 (dx, dy) 挪整格：里面的东西反着挪，新露出来的边用原始浓淡填（调之前先把 base 更新成新位置的） */
  shift(dx: number, dy: number): void {
    if (!dx && !dy) return;
    const w = this.w;
    const h = this.h;
    if (Math.abs(dx) >= w || Math.abs(dy) >= h) {
      this.reset();
      return;
    }
    const t = this.tmp;
    const move = (a: Float32Array, fill: Float32Array | null): void => {
      t.set(a);
      for (let y = 0; y < h; y++) {
        const sy = y + dy;
        const rowIn = sy >= 0 && sy < h;
        for (let x = 0; x < w; x++) {
          const sx = x + dx;
          a[y * w + x] = rowIn && sx >= 0 && sx < w ? t[sy * w + sx] : fill ? fill[y * w + x] : 0;
        }
      }
    };
    move(this.u, null);
    move(this.v, null);
    move(this.pu, null);
    move(this.pv, null);
    move(this.p, null);
    move(this.src, null);
    move(this.d, this.base);
    move(this.s, null);
    if (this.gasLive) move(this.g, null);
  }

  /**
   * 打包给画面用：每格 4 个字节 = 浓淡、其中刚被推过的有多少（都按 dMax 撑满 255；被挤堆起来的雾会比 1 浓）、毒气（按 gMax 撑满）、255。
   * out 的长度 = w × h × 4
   */
  pack(out: Uint8Array, dMax: number, gMax = dMax): void {
    const d = this.d;
    const s = this.s;
    const gg = this.g;
    const gasOn = this.gasLive;
    const kd = 255 / dMax;
    const kg = 255 / gMax;
    for (let i = 0, o = 0; i < d.length; i++, o += 4) {
      const q = d[i] * kd;
      out[o] = q < 0 ? 0 : q > 255 ? 255 : q;
      const g = s[i] * kd;
      out[o + 1] = g < 0 ? 0 : g > 255 ? 255 : g;
      const q2 = gasOn ? gg[i] * kg : 0;
      out[o + 2] = q2 < 0 ? 0 : q2 > 255 ? 255 : q2;
      out[o + 3] = 255;
    }
  }
}

/** 噪声的倍频：[size 里放几个起伏, 占多少]…… */
export type FogOctaves = readonly (readonly [number, number])[];

/**
 * 可平铺的值噪声（几个倍频叠起来，默认 size 里放 4 / 8 / 16 个起伏），返回 size × size 的数组，拉满到 0~1；
 * size 要是 2 的整数次幂
 */
export function makeFogNoise(size: number, rng: Rng, octaves: FogOctaves = [[4, 0.55], [8, 0.3], [16, 0.15]]): Float32Array {
  const octs = octaves.map(([n, a]) => ({ n, a, g: Float32Array.from({ length: n * n }, () => rng.next()) }));
  const out = new Float32Array(size * size);
  const sm = (t: number): number => t * t * (3 - 2 * t);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let val = 0;
      for (const o of octs) {
        const fx = (x / size) * o.n;
        const fy = (y / size) * o.n;
        const x0 = Math.floor(fx);
        const y0 = Math.floor(fy);
        const tx = sm(fx - x0);
        const ty = sm(fy - y0);
        const at = (i: number, j: number): number => o.g[(j % o.n) * o.n + (i % o.n)];
        const a = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * tx;
        const b = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * tx;
        val += (a + (b - a) * ty) * o.a;
      }
      out[y * size + x] = val;
    }
  }
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of out) {
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  const k = hi > lo ? 1 / (hi - lo) : 0;
  for (let i = 0; i < out.length; i++) out[i] = (out[i] - lo) * k;
  return out;
}

/** 可平铺噪声（makeFogNoise 出的，size 是 2 的整数次幂）在 (x, y) 处的值（格为单位，双线性） */
export function sampleFogNoise(noise: Float32Array, size: number, x: number, y: number): number {
  const mask = size - 1;
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const fx = x - x0;
  const fy = y - y0;
  const r0 = (y0 & mask) * size;
  const r1 = ((y0 + 1) & mask) * size;
  const c0 = x0 & mask;
  const c1 = (x0 + 1) & mask;
  const a = noise[r0 + c0] + (noise[r0 + c1] - noise[r0 + c0]) * fx;
  const b = noise[r1 + c0] + (noise[r1 + c1] - noise[r1 + c0]) * fx;
  return a + (b - a) * fy;
}

/**
 * 把原始浓淡填成「跟着世界走、慢慢飘」的噪声团：(ox, oy) = 窗口左上角那一格在噪声里的位置（可以是小数，随时间慢慢加就是飘）。
 * 噪声低于 lo 的地方没雾、高于 hi 的地方最浓，中间平滑过渡；整体再乘 amount
 */
export function fillFogBase(f: FogFluid, noise: Float32Array, size: number, ox: number, oy: number, lo: number, hi: number, amount = 1): void {
  const w = f.w;
  const h = f.h;
  const base = f.base;
  const mask = size - 1;
  const inv = 1 / (hi - lo);
  for (let y = 0; y < h; y++) {
    const ny = y + oy;
    const y0 = Math.floor(ny);
    const fy = ny - y0;
    const r0 = (y0 & mask) * size;
    const r1 = ((y0 + 1) & mask) * size;
    for (let x = 0; x < w; x++) {
      const nx = x + ox;
      const x0 = Math.floor(nx);
      const fx = nx - x0;
      const c0 = x0 & mask;
      const c1 = (x0 + 1) & mask;
      const a = noise[r0 + c0] + (noise[r0 + c1] - noise[r0 + c0]) * fx;
      const b = noise[r1 + c0] + (noise[r1 + c1] - noise[r1 + c0]) * fx;
      let q = (a + (b - a) * fy - lo) * inv;
      if (q < 0) q = 0;
      else if (q > 1) q = 1;
      base[y * w + x] = q * q * (3 - 2 * q) * amount;
    }
  }
}

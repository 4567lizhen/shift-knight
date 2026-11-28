import type { Rng } from './rng';

/**
 * 贴地雾的小网格流体（2026-11-28 Jacky：「浓雾会根据你这个人物的动作做出反应……稍微有那种流体模仿的那种感觉」；
 * 调研和出处见 docs/调研/交互式地面雾.md）。算法是 Jos Stam「Real-Time Fluid Dynamics for Games」（Stable Fluids）的简化版：
 * 半拉格朗日平流 + 压力投影（Gauss-Seidel），不做速度扩散；怎么折腾都不会算炸。加了三样游戏要用的东西：
 *   src   散度源：爆炸把雾往外推（纯径向的速度会被投影抹掉，所以改成「这一片要往外冒」）；负数 = 往回吸
 *   base  雾的原始浓淡（跟着世界走、慢慢飘的噪声团）；被吹开的地方一边被周围的雾流回来填上，一边每秒按 regen 慢慢回到 base
 *   shift 模拟窗口跟着镜头按整格挪，只算镜头附近
 * 位置单位：格；速度单位：格 / 秒。纯 TypeScript，只用 Float32Array。画面在 src/game/fluidFog.ts，数在 src/data/fog.ts。
 */
export interface FogFluidCfg {
  /** 解压力迭代几次（越多漩涡越完整、越费） */
  iters: number;
  /** 速度每秒衰减（越大搅起来的风停得越快） */
  drag: number;
  /** 浓淡每秒往原始浓淡回多少 */
  regen: number;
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
}

/** 速度比这个还小（格 / 秒）的格子当它不动：一秒挪不到五十分之一格 */
const STILL = 0.02;

export class FogFluid {
  u: Float32Array;
  v: Float32Array;
  d: Float32Array;
  readonly base: Float32Array;
  private u0: Float32Array;
  private v0: Float32Array;
  private d0: Float32Array;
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
    this.d = new Float32Array(n);
    this.base = new Float32Array(n);
    this.u0 = new Float32Array(n);
    this.v0 = new Float32Array(n);
    this.d0 = new Float32Array(n);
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
    this.u.fill(0);
    this.v.fill(0);
    this.p.fill(0);
    this.src.fill(0);
  }

  /** 往前算 dt 秒；at = 窗口在世界上的位置（格）和时间（秒），算雾自己的气流用（不给 = 没有自己的气流） */
  step(dt: number, at?: { ox: number; oy: number; t: number }): void {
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
    // ④ 雾跟着速度走，再慢慢回到原来的浓淡
    t = this.d;
    this.d = this.d0;
    this.d0 = t;
    {
      const u = this.u;
      const v = this.v;
      const d = this.d;
      const d0 = this.d0;
      const base = this.base;
      const kr = 1 - Math.exp(-C.regen * dt);
      const wu = this.wu;
      const wv = this.wv;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          // 带着雾走的 = 搅起来的风 + 雾自己的气流
          const uu = windy ? u[i] + wu[i] : u[i];
          const vv = windy ? v[i] + wv[i] : v[i];
          if (uu < STILL && uu > -STILL && vv < STILL && vv > -STILL) {
            const q0 = d0[i];
            d[i] = q0 + (base[i] - q0) * kr;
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
          const q = (1 - fx) * (1 - fy) * d0[k] + fx * (1 - fy) * d0[k + 1] + (1 - fx) * fy * d0[k + w] + fx * fy * d0[k + w + 1];
          d[i] = q + (base[i] - q) * kr;
        }
      }
      // 边上一圈：浓淡 = 原始浓淡，速度照抄里面那一格
      const last = (h - 1) * w;
      for (let x = 0; x < w; x++) {
        d[x] = base[x];
        d[last + x] = base[last + x];
        u[x] = u[w + x];
        v[x] = v[w + x];
        u[last + x] = u[last - w + x];
        v[last + x] = v[last - w + x];
      }
      for (let j = 0; j < h; j++) {
        const r = j * w;
        d[r] = base[r];
        d[r + w - 1] = base[r + w - 1];
        u[r] = u[r + 1];
        v[r] = v[r + 1];
        u[r + w - 1] = u[r + w - 2];
        v[r + w - 1] = v[r + w - 2];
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

  /** 爆炸：这一片往外冒（rate 越大推得越猛，负数 = 往回吸），会自己很快停 */
  burst(cx: number, cy: number, r: number, rate: number): void {
    const s = this.src;
    this.splat(cx, cy, r, (i, f) => {
      s[i] += rate * f;
    });
  }

  /** 直接吹薄一块（amount 0~1） */
  clear(cx: number, cy: number, r: number, amount: number): void {
    const d = this.d;
    this.splat(cx, cy, r, (i, f) => {
      d[i] *= 1 - amount * f;
    });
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
    move(this.p, null);
    move(this.src, null);
    move(this.d, this.base);
  }

  /**
   * 打包给画面用：每格 4 个字节 = 浓淡、横向速度、纵向速度（128 = 不动，± velMax 格 / 秒撑满）、255。
   * out 的长度 = w × h × 4
   */
  pack(out: Uint8Array, velMax: number): void {
    const d = this.d;
    const u = this.u;
    const v = this.v;
    const k = 127 / velMax;
    for (let i = 0, o = 0; i < d.length; i++, o += 4) {
      const q = d[i] * 255;
      out[o] = q < 0 ? 0 : q > 255 ? 255 : q;
      const a = 128 + u[i] * k;
      out[o + 1] = a < 1 ? 1 : a > 255 ? 255 : a;
      const b = 128 + v[i] * k;
      out[o + 2] = b < 1 ? 1 : b > 255 ? 255 : b;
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

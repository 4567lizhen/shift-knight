// 离线原型：贴地雾的小网格流体。算法 = Jos Stam「Real-Time Fluid Dynamics for Games」(Stable Fluids) 的简化版：
// 半拉格朗日平流 + 压力投影（Gauss-Seidel），不做速度扩散；加了三样游戏要用的东西：
//   src   散度源：爆炸把雾往外推（纯径向的速度会被投影抹掉，所以改成「这里要往外冒」）
//   base  雾的原始浓淡（跟着世界走的噪声团）；被吹开的地方每秒按 regen 慢慢回到 base
//   shift 模拟窗口跟着镜头按整格挪
// 位置单位：格；速度单位：格 / 秒。只用 Float32Array，没有任何依赖（以后搬进 src/rules/ 就是纯 TypeScript）。

export class FogFluid {
  constructor(w, h, o = {}) {
    this.w = w;
    this.h = h;
    const n = w * h;
    this.u = new Float32Array(n);
    this.v = new Float32Array(n);
    this.u0 = new Float32Array(n);
    this.v0 = new Float32Array(n);
    this.d = new Float32Array(n);
    this.d0 = new Float32Array(n);
    this.p = new Float32Array(n);
    this.div = new Float32Array(n);
    this.src = new Float32Array(n);
    this.curl = new Float32Array(n);
    this.base = new Float32Array(n).fill(o.base ?? 0.5);
    this.tmp = new Float32Array(n);
    this.iters = o.iters ?? 10;
    this.drag = o.drag ?? 1.2;
    this.regen = o.regen ?? 0.3;
    this.vort = o.vort ?? 0;
    this.srcDecay = o.srcDecay ?? 10;
    this.d.set(this.base);
  }

  step(dt) {
    const w = this.w;
    const h = this.h;
    // ① 涡量增强（可选）：粗网格会把小漩涡磨掉，按涡量的梯度补一点转动
    if (this.vort > 0) {
      const u = this.u;
      const v = this.v;
      const curl = this.curl;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) curl[i] = 0.5 * (v[i + 1] - v[i - 1] - u[i + w] + u[i - w]);
      }
      const e = this.vort * dt;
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
    {
      const u = this.u;
      const v = this.v;
      const u0 = this.u0;
      const v0 = this.v0;
      const xMax = w - 1.5;
      const yMax = h - 1.5;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          let sx = x - dt * u0[i];
          let sy = j - dt * v0[i];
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
    // ③ 压力投影：让流进流出平衡（雾才会绕着走、打旋，而不是被压成一团）；src > 0 的地方往外冒（爆炸）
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
      // 压力接着上一帧的算（热启动），边界压力 = 0（窗口外面是开的，雾能流出去）
      for (let it = 0; it < this.iters; it++) {
        for (let j = 1; j < h - 1; j++) {
          let i = j * w + 1;
          for (let x = 1; x < w - 1; x++, i++) p[i] = (div[i] + p[i - 1] + p[i + 1] + p[i - w] + p[i + w]) * 0.25;
        }
      }
      const damp = Math.exp(-this.drag * dt);
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          u[i] = (u[i] - 0.5 * (p[i + 1] - p[i - 1])) * damp;
          v[i] = (v[i] - 0.5 * (p[i + w] - p[i - w])) * damp;
        }
      }
      const sd = Math.exp(-this.srcDecay * dt);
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
      const kr = 1 - Math.exp(-this.regen * dt);
      const xMax = w - 1.5;
      const yMax = h - 1.5;
      for (let j = 1; j < h - 1; j++) {
        let i = j * w + 1;
        for (let x = 1; x < w - 1; x++, i++) {
          let sx = x - dt * u[i];
          let sy = j - dt * v[i];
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
      // 边上一圈：浓淡 = base，速度照抄里面那一格
      for (let x = 0; x < w; x++) {
        d[x] = base[x];
        d[(h - 1) * w + x] = base[(h - 1) * w + x];
        u[x] = u[w + x];
        v[x] = v[w + x];
        u[(h - 1) * w + x] = u[(h - 2) * w + x];
        v[(h - 1) * w + x] = v[(h - 2) * w + x];
      }
      for (let j = 0; j < h; j++) {
        d[j * w] = base[j * w];
        d[j * w + w - 1] = base[j * w + w - 1];
        u[j * w] = u[j * w + 1];
        v[j * w] = v[j * w + 1];
        u[j * w + w - 1] = u[j * w + w - 2];
        v[j * w + w - 1] = v[j * w + w - 2];
      }
    }
  }

  /** 圆形范围里每一格调一次 fn(格子下标, 权重 0~1)：中间 1，往外平滑降到 0 */
  splat(cx, cy, r, fn) {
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
        const k = (1 - q) * (1 - q);
        fn(y * w + x, k);
      }
    }
  }

  /** 一个东西在雾里走：把它脚边的雾往它走的方向带（k = 带得多紧，0~1） */
  dragAlong(cx, cy, r, vx, vy, k) {
    const u = this.u;
    const v = this.v;
    this.splat(cx, cy, r, (i, f) => {
      u[i] += (vx - u[i]) * k * f;
      v[i] += (vy - v[i]) * k * f;
    });
  }

  /** 一阵风：直接加速度（刀光、子弹） */
  impulse(cx, cy, r, ix, iy) {
    const u = this.u;
    const v = this.v;
    this.splat(cx, cy, r, (i, f) => {
      u[i] += ix * f;
      v[i] += iy * f;
    });
  }

  /** 爆炸：这一片往外冒（rate 越大推得越猛），会自己很快停 */
  burst(cx, cy, r, rate) {
    const s = this.src;
    this.splat(cx, cy, r, (i, f) => {
      s[i] += rate * f;
    });
  }

  /** 直接吹薄一块（amount 0~1） */
  clear(cx, cy, r, amount) {
    const d = this.d;
    this.splat(cx, cy, r, (i, f) => {
      d[i] *= 1 - amount * f;
    });
  }

  /** 窗口往 (dx, dy) 挪整格：里面的东西反着挪，新露出来的边用 base 填 */
  shift(dx, dy) {
    if (!dx && !dy) return;
    const w = this.w;
    const h = this.h;
    const move = (a, fill) => {
      const t = this.tmp;
      t.set(a);
      for (let y = 0; y < h; y++) {
        const sy = y + dy;
        for (let x = 0; x < w; x++) {
          const sx = x + dx;
          a[y * w + x] = sx >= 0 && sx < w && sy >= 0 && sy < h ? t[sy * w + sx] : fill ? fill[y * w + x] : 0;
        }
      }
    };
    move(this.u, null);
    move(this.v, null);
    move(this.p, null);
    move(this.src, null);
    move(this.d, this.base);
  }
}

/** 可平铺的值噪声（三个倍频），返回 size×size 的 0~1 数组 */
export function makeNoise(size, seed) {
  let s = seed >>> 0;
  const rnd = () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const octs = [
    { n: 4, a: 0.55 },
    { n: 8, a: 0.3 },
    { n: 16, a: 0.15 },
  ].map((o) => ({ ...o, g: Float32Array.from({ length: o.n * o.n }, rnd) }));
  const out = new Float32Array(size * size);
  const sm = (t) => t * t * (3 - 2 * t);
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
        const at = (i, j) => o.g[(j % o.n) * o.n + (i % o.n)];
        const a = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * tx;
        const b = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * tx;
        val += (a + (b - a) * ty) * o.a;
      }
      out[y * size + x] = val;
    }
  }
  return out;
}

/** 把 base 填成「跟着世界走、慢慢飘」的噪声团：ox / oy = 窗口左上角在噪声里的位置（可以是小数） */
export function fillBase(f, noise, size, ox, oy, lo, hi) {
  const w = f.w;
  const h = f.h;
  const base = f.base;
  const mask = size - 1;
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
      const n = a + (b - a) * fy;
      // 把噪声拉开成「一团一团、中间有空隙」
      let q = (n - lo) / (hi - lo);
      if (q < 0) q = 0;
      else if (q > 1) q = 1;
      base[y * w + x] = q * q * (3 - 2 * q);
    }
  }
}

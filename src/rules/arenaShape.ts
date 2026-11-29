/**
 * 场地形状（2026-11-28 第二关锻造室：Jacky「由长方形拼接而成的钢铁锻造室」）。
 * 第一关、教学关照旧是圆；第二关是几块长方形拼起来（可以挖掉几块不能走的）。
 * 游戏里只通过 ArenaShape 这几个方法问场地：夹回场内、是不是在场内、离边多远、边上随机一点（刷怪用）、外框。
 * 纯规则，不 import Phaser。坐标 = 世界像素（屏幕像素）。
 */
import type { Rng } from './rng';

export interface Rect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/** 场地边界上的一段（长方形拼接的边都是横的或竖的）；nx, ny = 指向场内的法线 */
export interface Edge {
  ax: number;
  ay: number;
  bx: number;
  by: number;
  nx: number;
  ny: number;
  len: number;
}

export interface Clamped {
  x: number;
  y: number;
  hit: boolean;
}

export interface ArenaShape {
  readonly kind: 'circle' | 'rects';
  /** 形状变一次加一（地板沉下去 / 升上来）；流场看到变了就重算 */
  readonly version: number;
  /** 点在场内（不算自身半径） */
  inside(x: number, y: number): boolean;
  /** 把半径 r 的东西夹回场内；hit = 碰到了边 */
  clamp(x: number, y: number, r: number): Clamped;
  /** 离最近的边多远：场内为正，场外为负 */
  clearance(x: number, y: number): number;
  /**
   * 刷怪点：边内侧往里 inset 的地方随机一点，离 (px, py) avoid 以内的不用（随机试 tries 次，都太近取最远的那个）。
   * angle = 朝外的方向（怪朝 angle + π 走进场）
   */
  edgeSpawn(px: number, py: number, rng: Rng, inset: number, avoid: number, tries?: number): { x: number; y: number; angle: number };
  /** 外框 */
  bounds(): Rect;
}

/**
 * 离墙往里的方向（单位向量）：clearance 的梯度，圆和长方形拼接都能用。正好在两面墙中间（梯度抵消）时返回 (0, 0)
 */
export function inwardNormal(shape: ArenaShape, x: number, y: number, h = 4): { nx: number; ny: number } {
  const gx = shape.clearance(x + h, y) - shape.clearance(x - h, y);
  const gy = shape.clearance(x, y + h) - shape.clearance(x, y - h);
  const L = Math.hypot(gx, gy);
  return L > 1e-6 ? { nx: gx / L, ny: gy / L } : { nx: 0, ny: 0 };
}

/** 从 (ax, ay) 直线走到 (bx, by)，在出场之前最后一个还在场内的点（每 step 像素查一次）。大跳（连锁斩、尸体滑、被掀飞）用 */
export function lastInside(shape: ArenaShape, ax: number, ay: number, bx: number, by: number, r: number, step = 24): { x: number; y: number; cut: boolean } {
  const d = Math.hypot(bx - ax, by - ay);
  const n = Math.max(1, Math.ceil(d / step));
  let lx = ax;
  let ly = ay;
  for (let i = 1; i <= n; i++) {
    const x = ax + ((bx - ax) * i) / n;
    const y = ay + ((by - ay) * i) / n;
    if (shape.clearance(x, y) < r) {
      const c = shape.clamp(lx, ly, r);
      return { x: c.x, y: c.y, cut: true };
    }
    lx = x;
    ly = y;
  }
  return { x: bx, y: by, cut: false };
}

// ---------- 圆（第一关、教学关；和原来 arena.ts 的 clampToCircle / edgeSpawnPoint 算法一样） ----------

export class CircleShape implements ArenaShape {
  readonly kind = 'circle';
  readonly version = 0;
  constructor(readonly cx: number, readonly cy: number, readonly R: number) {}

  inside(x: number, y: number): boolean {
    return Math.hypot(x - this.cx, y - this.cy) <= this.R;
  }

  clamp(x: number, y: number, r: number): Clamped {
    const dx = x - this.cx;
    const dy = y - this.cy;
    const d = Math.hypot(dx, dy);
    const max = this.R - r;
    if (d <= max || d === 0) return { x, y, hit: false };
    return { x: this.cx + (dx / d) * max, y: this.cy + (dy / d) * max, hit: true };
  }

  clearance(x: number, y: number): number {
    return this.R - Math.hypot(x - this.cx, y - this.cy);
  }

  edgeSpawn(px: number, py: number, rng: Rng, inset: number, avoid: number, tries = 8) {
    const r = this.R - inset;
    const at = (angle: number) => ({ x: this.cx + Math.cos(angle) * r, y: this.cy + Math.sin(angle) * r, angle });
    for (let i = 0; i < tries; i++) {
      const p = at(rng.range(-Math.PI, Math.PI));
      if (Math.hypot(p.x - px, p.y - py) >= avoid) return p;
    }
    return at(Math.atan2(py - this.cy, px - this.cx) + Math.PI);
  }

  bounds(): Rect {
    return { x0: this.cx - this.R, y0: this.cy - this.R, x1: this.cx + this.R, y1: this.cy + this.R };
  }
}

// ---------- 长方形拼接 ----------

const inRect = (r: Rect, x: number, y: number) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1;

/** 场地的一块区域（2026-11-28 Jacky：「把这个整个房间分成五个区域，然后每个区域在一定时间的时候会动」）：on = 现在能不能走 */
export interface Zone extends Rect {
  id: string;
  on: boolean;
}

/**
 * 几块长方形区域拼起来（开着的区域的并集），再挖掉 holes（不能走的块，比如中间的大机器）。
 * 长方形之间可以贴边、可以重叠；边界按「一侧在场内、另一侧在场外」自动算出来，接缝不算墙。
 * 区域可以中途关掉（地板沉进熔炉）再打开：setZone 之后边界重算、version 加一。
 */
export class RectShape implements ArenaShape {
  readonly kind = 'rects';
  readonly zones: Zone[];
  /** 现在的边界（关掉的区域四周也算） */
  edges: Edge[] = [];
  /** 所有区域都开着时的边界 = 外墙（刷怪、画墙用，不随地板升降变） */
  readonly outer: readonly Edge[];
  version = 0;
  private readonly box: Rect;
  private on: Rect[] = [];

  constructor(rects: readonly (Rect & { id?: string })[], readonly holes: readonly Rect[] = []) {
    if (rects.length === 0) throw new Error('RectShape: 至少要一块长方形');
    this.zones = rects.map((r, i) => ({ x0: r.x0, y0: r.y0, x1: r.x1, y1: r.y1, id: r.id ?? String(i), on: true }));
    this.box = {
      x0: Math.min(...rects.map((r) => r.x0)),
      y0: Math.min(...rects.map((r) => r.y0)),
      x1: Math.max(...rects.map((r) => r.x1)),
      y1: Math.max(...rects.map((r) => r.y1)),
    };
    this.rebuild();
    this.outer = this.edges;
  }

  /** 现在开着的区域 */
  get rects(): readonly Rect[] {
    return this.on;
  }

  zone(id: string): Zone | undefined {
    return this.zones.find((z) => z.id === id);
  }

  /** (x, y) 在哪块区域里（开着关着都算；两块贴边时取先列出来的那块） */
  zoneAt(x: number, y: number): Zone | null {
    return this.zones.find((z) => inRect(z, x, y)) ?? null;
  }

  /** 开 / 关一块区域；真的变了返回 true（边界重算、version 加一） */
  setZone(id: string, on: boolean): boolean {
    const z = this.zone(id);
    if (!z || z.on === on) return false;
    z.on = on;
    this.rebuild();
    return true;
  }

  private rebuild(): void {
    this.on = this.zones.filter((z) => z.on);
    // 全关了也给一个空边界（不会发生：关卡里总有区域开着）
    this.edges = this.on.length > 0 ? buildEdges(this.zones, this.holes, (x, y) => this.inside(x, y)) : [];
    this.version++;
  }

  inside(x: number, y: number): boolean {
    if (!this.on.some((r) => inRect(r, x, y))) return false;
    // 挖掉的块：边上算场内（墙脚），只有严格在里面才算场外
    return !this.holes.some((h) => x > h.x0 && x < h.x1 && y > h.y0 && y < h.y1);
  }

  /** 离最近的边多远（场内正、场外负） */
  clearance(x: number, y: number): number {
    let best = Infinity;
    for (const e of this.edges) best = Math.min(best, distToEdge(e, x, y).d);
    return this.inside(x, y) ? best : -best;
  }

  /**
   * 夹回场内：对每段离得比 r 近（或者跑到外侧）的边，把点推到离这段边正好 r 的地方。
   * 迭代几次就收敛：凸角（房间的角）两段边各推一次；凹角（L 形拐进来的角）按离角点的方向推开。
   */
  clamp(x: number, y: number, r: number): Clamped {
    let px = x;
    let py = y;
    let hit = false;
    // ① 跑到场外了（撞墙那一帧、被炸飞）：先拉回到最近的那段边上、往里 r
    if (!this.inside(px, py)) {
      let best: { qx: number; qy: number; d: number } | null = null;
      let be: Edge | null = null;
      for (const e of this.edges) {
        const q = distToEdge(e, px, py);
        if (!best || q.d < best.d) {
          best = q;
          be = e;
        }
      }
      if (best && be) {
        px = best.qx + be.nx * r;
        py = best.qy + be.ny * r;
        hit = true;
      }
    }
    // ② 在场内但离边不到 r：只看「点在它场内一侧」的边，投影落在段内沿法线推开，落在端点（凹角）沿端点 → 点的方向推开。
    //   房间的角两段边各推一次，迭代几次就收敛
    for (let iter = 0; iter < 4; iter++) {
      let moved = false;
      for (const e of this.edges) {
        const q = distToEdge(e, px, py);
        if (q.d >= r - 1e-6) continue;
        if (q.end) {
          if (q.d < 1e-6) {
            px = q.qx + e.nx * r;
            py = q.qy + e.ny * r;
          } else {
            px = q.qx + ((px - q.qx) / q.d) * r;
            py = q.qy + ((py - q.qy) / q.d) * r;
          }
        } else {
          const side = (px - q.qx) * e.nx + (py - q.qy) * e.ny;
          if (side < 0) continue; // 在这段边的外侧 = 场地另一头的边（回字形中间那块的对面），不管
          px = q.qx + e.nx * r;
          py = q.qy + e.ny * r;
        }
        moved = true;
        hit = true;
      }
      if (!moved) break;
    }
    return { x: px, y: py, hit };
  }

  /** 刷怪只在外墙边上（沉下去的地板边上不冒怪）；那一段外墙所在的区域关着就重抽 */
  edgeSpawn(px: number, py: number, rng: Rng, inset: number, avoid: number, tries = 8) {
    const list = this.outer;
    const total = list.reduce((s, e) => s + e.len, 0);
    const sample = () => {
      let t = rng.next() * total;
      let e = list[list.length - 1];
      for (const c of list) {
        if (t <= c.len) {
          e = c;
          break;
        }
        t -= c.len;
      }
      // 离两头至少 inset，免得刷在拐角里
      const k = e.len > inset * 2 ? (inset + rng.next() * (e.len - inset * 2)) / e.len : 0.5;
      return {
        x: e.ax + (e.bx - e.ax) * k + e.nx * inset,
        y: e.ay + (e.by - e.ay) * k + e.ny * inset,
        angle: Math.atan2(-e.ny, -e.nx),
      };
    };
    let far = sample();
    for (let i = 0; i < 12 && !this.inside(far.x, far.y); i++) far = sample();
    let farD = Math.hypot(far.x - px, far.y - py);
    for (let i = 0; i < tries; i++) {
      const p = sample();
      if (!this.inside(p.x, p.y)) continue;
      const d = Math.hypot(p.x - px, p.y - py);
      if (d >= avoid) return p;
      if (d > farD) {
        far = p;
        farD = d;
      }
    }
    return far;
  }

  bounds(): Rect {
    return { ...this.box };
  }
}

/** 点到一段边最近的点；end = 最近点落在端点上 */
function distToEdge(e: Edge, x: number, y: number): { qx: number; qy: number; d: number; end: boolean } {
  const dx = e.bx - e.ax;
  const dy = e.by - e.ay;
  const L2 = dx * dx + dy * dy;
  let t = L2 > 0 ? ((x - e.ax) * dx + (y - e.ay) * dy) / L2 : 0;
  let end = false;
  if (t <= 0) {
    t = 0;
    end = true;
  } else if (t >= 1) {
    t = 1;
    end = true;
  }
  const qx = e.ax + dx * t;
  const qy = e.ay + dy * t;
  return { qx, qy, d: Math.hypot(x - qx, y - qy), end };
}

/**
 * 算边界：所有长方形和挖掉的块的四条边，按所有出现过的坐标切成小段，
 * 小段中点两侧一边在场内、一边在场外的才是边界，法线指向场内。相邻的同向小段再并起来。
 */
function buildEdges(rects: readonly Rect[], holes: readonly Rect[], inside: (x: number, y: number) => boolean): Edge[] {
  const all = [...rects, ...holes];
  const xs = [...new Set(all.flatMap((r) => [r.x0, r.x1]))].sort((a, b) => a - b);
  const ys = [...new Set(all.flatMap((r) => [r.y0, r.y1]))].sort((a, b) => a - b);
  const eps = 0.5;
  const out: Edge[] = [];
  // 横边：每个 y 上，每个 x 区间
  for (const y of ys) {
    let run: Edge | null = null;
    for (let i = 0; i + 1 < xs.length; i++) {
      const xm = (xs[i] + xs[i + 1]) / 2;
      const above = inside(xm, y - eps);
      const below = inside(xm, y + eps);
      const ny = above === below ? 0 : below ? 1 : -1;
      if (ny !== 0 && run && run.ny === ny && run.bx === xs[i]) {
        run.bx = xs[i + 1];
        run.len = run.bx - run.ax;
      } else {
        if (run) out.push(run);
        run = ny !== 0 ? { ax: xs[i], ay: y, bx: xs[i + 1], by: y, nx: 0, ny, len: xs[i + 1] - xs[i] } : null;
      }
    }
    if (run) out.push(run);
  }
  // 竖边
  for (const x of xs) {
    let run: Edge | null = null;
    for (let i = 0; i + 1 < ys.length; i++) {
      const ym = (ys[i] + ys[i + 1]) / 2;
      const left = inside(x - eps, ym);
      const right = inside(x + eps, ym);
      const nx = left === right ? 0 : right ? 1 : -1;
      if (nx !== 0 && run && run.nx === nx && run.by === ys[i]) {
        run.by = ys[i + 1];
        run.len = run.by - run.ay;
      } else {
        if (run) out.push(run);
        run = nx !== 0 ? { ax: x, ay: ys[i], bx: x, by: ys[i + 1], nx, ny: 0, len: ys[i + 1] - ys[i] } : null;
      }
    }
    if (run) out.push(run);
  }
  return out;
}

import type { Rng } from './rng';
import { wrapAngle } from './geometry';

/** 地上一摊腐蚀液由几个叠在一起的椭圆拼成（俯视 3/4：横向比纵向宽） */
export interface AcidBlob {
  x: number;
  y: number;
  rx: number;
  ry: number;
}

export interface AcidPool {
  x: number;
  y: number;
  blobs: AcidBlob[];
  /** 包住整摊的外接圆半径（粗筛用） */
  reach: number;
}

export interface AcidLayout {
  cx: number;
  cy: number;
  arenaRadius: number;
  count: number;
  /** 摊中心只放在离圆心 [内, 外] × 场地半径 的环带里 */
  ring: readonly [number, number];
  /** 整摊离开局位置（圆心）至少这么远 */
  centerClear: number;
  /** 整摊离墙至少这么远 */
  wallClear: number;
  /** 出入口朝外的方向（弧度）和两侧留空的角度：怪进场的路上不放 */
  gateAngles: readonly number[];
  gateClearRad: number;
  /** 两摊之间至少隔这么远（边到边） */
  minGap: number;
  /** 主椭圆横向半径的范围 */
  size: readonly [number, number];
  /** 纵向半径 = 横向 × squash */
  squash: number;
  /** 一摊由几个椭圆拼成（含主椭圆） */
  blobs: readonly [number, number];
}

/** 按种子摆出腐蚀液；同一个种子每局一样（像关卡地形）。放不下就少放，不会死循环 */
export function layoutAcid(rng: Rng, o: AcidLayout): AcidPool[] {
  const pools: AcidPool[] = [];
  const [r0, r1] = o.ring;
  for (let tries = 0; pools.length < o.count && tries < o.count * 200; tries++) {
    const a = rng.range(0, Math.PI * 2);
    const rr = o.arenaRadius * Math.sqrt(rng.range(r0 * r0, r1 * r1));
    const x = o.cx + Math.cos(a) * rr;
    const y = o.cy + Math.sin(a) * rr;
    const pool = makePool(rng, x, y, o);
    if (rr - pool.reach < o.centerClear) continue;
    if (rr + pool.reach > o.arenaRadius - o.wallClear) continue;
    if (o.gateAngles.some((g) => Math.abs(wrapAngle(a - g)) < o.gateClearRad)) continue;
    if (pools.some((p) => Math.hypot(p.x - x, p.y - y) < p.reach + pool.reach + o.minGap)) continue;
    pools.push(pool);
  }
  return pools;
}

function makePool(rng: Rng, x: number, y: number, o: AcidLayout): AcidPool {
  const size = rng.range(o.size[0], o.size[1]);
  const blobs: AcidBlob[] = [{ x, y, rx: size, ry: size * o.squash }];
  const n = Math.floor(rng.range(o.blobs[0], o.blobs[1] + 1));
  for (let i = 1; i < n; i++) {
    const a = rng.range(0, Math.PI * 2);
    const d = size * rng.range(0.45, 0.8);
    const rx = size * rng.range(0.4, 0.7);
    blobs.push({ x: x + Math.cos(a) * d, y: y + Math.sin(a) * d * o.squash, rx, ry: rx * o.squash });
  }
  let reach = 0;
  for (const b of blobs) reach = Math.max(reach, Math.hypot(b.x - x, b.y - y) + b.rx);
  return { x, y, blobs, reach };
}

/** 点在不在这摊里。inset > 0：边缘往里缩这么多才算踩进去（擦边不算） */
export function inAcid(p: AcidPool, x: number, y: number, inset = 0): boolean {
  const dx0 = x - p.x;
  const dy0 = y - p.y;
  if (dx0 * dx0 + dy0 * dy0 > p.reach * p.reach) return false;
  for (const b of p.blobs) {
    const rx = b.rx - inset;
    const ry = b.ry - inset * (b.ry / b.rx);
    if (rx <= 0 || ry <= 0) continue;
    const dx = (x - b.x) / rx;
    const dy = (y - b.y) / ry;
    if (dx * dx + dy * dy <= 1) return true;
  }
  return false;
}

/**
 * 第 y 行（世界坐标）这摊液体横跨哪几段：每段 [左, 右]，从左到右、相交的已合并。没有就是空数组。
 * 画倒影、液面反光时用它把线条裁在液面里（以后液体形状换成遮罩，也只要换掉这一个函数）。
 */
export function acidSpans(p: AcidPool, y: number): [number, number][] {
  const raw: [number, number][] = [];
  for (const b of p.blobs) {
    const dy = (y - b.y) / b.ry;
    if (dy <= -1 || dy >= 1) continue;
    const hw = b.rx * Math.sqrt(1 - dy * dy);
    raw.push([b.x - hw, b.x + hw]);
  }
  raw.sort((a, b) => a[0] - b[0]);
  const out: [number, number][] = [];
  for (const s of raw) {
    const last = out[out.length - 1];
    if (last && s[0] <= last[1]) last[1] = Math.max(last[1], s[1]);
    else out.push([s[0], s[1]]);
  }
  return out;
}

export function acidAt(pools: readonly AcidPool[], x: number, y: number, inset = 0): AcidPool | null {
  for (const p of pools) if (inAcid(p, x, y, inset)) return p;
  return null;
}

/** 站在腐蚀液里持续掉血；踩进去那一帧报一次 entered（给溅射、音效用） */
export class Corrosion {
  private inside = false;

  constructor(private readonly dps: number) {}

  get active(): boolean {
    return this.inside;
  }

  update(dt: number, inside: boolean): { damage: number; entered: boolean } {
    const entered = inside && !this.inside;
    this.inside = inside;
    return { damage: inside ? this.dps * dt : 0, entered };
  }
}

/**
 * 按图算的液体（美术画的毒液层、积水层）：每个美术像素一个 0–255 的不透明度，≥ 128 算有液体。
 * x0、y0 是图左上角的世界坐标，scale = 一个格子几个世界像素（像素版是 2）。
 */
export interface AlphaMask {
  w: number;
  h: number;
  data: Uint8Array;
  x0: number;
  y0: number;
  scale: number;
}

export function maskAt(m: AlphaMask, x: number, y: number): boolean {
  const i = Math.floor((x - m.x0) / m.scale);
  const j = Math.floor((y - m.y0) / m.scale);
  if (i < 0 || j < 0 || i >= m.w || j >= m.h) return false;
  return m.data[j * m.w + i] >= 128;
}

/** 点在液体里、而且往四周 inset 以内也都是液体（擦边不算，和椭圆版的 inset 一个意思） */
export function maskInset(m: AlphaMask, x: number, y: number, inset: number): boolean {
  if (!maskAt(m, x, y)) return false;
  if (inset <= 0) return true;
  return maskAt(m, x - inset, y) && maskAt(m, x + inset, y) && maskAt(m, x, y - inset * 0.55) && maskAt(m, x, y + inset * 0.55);
}

/** 第 y 行（世界坐标）在 [xFrom, xTo] 之间哪几段是液体（世界坐标，左右边界按格子） */
export function maskSpans(m: AlphaMask, y: number, xFrom: number, xTo: number): [number, number][] {
  const j = Math.floor((y - m.y0) / m.scale);
  if (j < 0 || j >= m.h) return [];
  const i0 = Math.max(0, Math.floor((xFrom - m.x0) / m.scale));
  const i1 = Math.min(m.w - 1, Math.floor((xTo - m.x0) / m.scale));
  const out: [number, number][] = [];
  let start = -1;
  for (let i = i0; i <= i1 + 1; i++) {
    const on = i <= i1 && m.data[j * m.w + i] >= 128;
    if (on && start < 0) start = i;
    else if (!on && start >= 0) {
      out.push([m.x0 + start * m.scale, m.x0 + i * m.scale]);
      start = -1;
    }
  }
  return out;
}

/**
 * 从整张液体图的不透明度里找出一摊摊液体（8 连通），给绿光、冒泡、摆东西避让、倒影粗筛用。
 * 2026-11-28 Jacky：「很多没有毒池的地方，它是有一个绿色的圆形的绿光，就很奇怪」——原因是这些东西用的还是按种子摆的旧椭圆（layoutAcid），
 * 和美术画的整张毒液图对不上；有图时改用这个按图找出来的位置。
 * step：每隔几个图像素取一点（取每个 step×step 小格的中心那一点）；minCells：少于这么多取样点的碎点不算一摊。
 * 每摊：中心 = 取样点的平均位置；reach = 中心到最远取样点 + 半个小格的对角（包得住整摊）；
 * blobs = 一个包住外框的椭圆（冒泡在里面随便挑点、再按图核对是不是在液体里）。
 */
export function poolsFromMask(m: AlphaMask, step: number, minCells: number): AcidPool[] {
  const w = Math.floor(m.w / step);
  const h = Math.floor(m.h / step);
  const half = Math.floor(step / 2);
  const on = new Uint8Array(w * h);
  for (let j = 0; j < h; j++) {
    const row = (j * step + half) * m.w;
    for (let i = 0; i < w; i++) on[j * w + i] = m.data[row + i * step + half] >= 128 ? 1 : 0;
  }
  const cell = step * m.scale;
  const stack = new Int32Array(w * h);
  const members = new Int32Array(w * h);
  const pools: AcidPool[] = [];
  for (let start = 0; start < w * h; start++) {
    if (on[start] !== 1) continue;
    // 灌水：走过的格子标成 2
    let sp = 0;
    let n = 0;
    stack[sp++] = start;
    on[start] = 2;
    let sx = 0;
    let sy = 0;
    let i0 = w;
    let i1 = -1;
    let j0 = h;
    let j1 = -1;
    while (sp > 0) {
      const k = stack[--sp];
      members[n++] = k;
      const i = k % w;
      const j = (k - i) / w;
      sx += i;
      sy += j;
      if (i < i0) i0 = i;
      if (i > i1) i1 = i;
      if (j < j0) j0 = j;
      if (j > j1) j1 = j;
      for (let dj = -1; dj <= 1; dj++) {
        const jj = j + dj;
        if (jj < 0 || jj >= h) continue;
        for (let di = -1; di <= 1; di++) {
          const ii = i + di;
          if (ii < 0 || ii >= w) continue;
          const kk = jj * w + ii;
          if (on[kk] === 1) {
            on[kk] = 2;
            stack[sp++] = kk;
          }
        }
      }
    }
    if (n < minCells) continue;
    const ci = sx / n;
    const cj = sy / n;
    let far = 0;
    for (let q = 0; q < n; q++) {
      const k = members[q];
      const i = k % w;
      const j = (k - i) / w;
      far = Math.max(far, (i - ci) ** 2 + (j - cj) ** 2);
    }
    const x = m.x0 + (ci + 0.5) * cell;
    const y = m.y0 + (cj + 0.5) * cell;
    const reach = (Math.sqrt(far) + Math.SQRT1_2) * cell;
    const blob: AcidBlob = {
      x: m.x0 + ((i0 + i1 + 1) / 2) * cell,
      y: m.y0 + ((j0 + j1 + 1) / 2) * cell,
      rx: ((i1 - i0 + 1) / 2) * cell,
      ry: ((j1 - j0 + 1) / 2) * cell,
    };
    pools.push({ x, y, blobs: [blob], reach });
  }
  return pools;
}

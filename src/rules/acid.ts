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

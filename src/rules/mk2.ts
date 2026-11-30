/**
 * 第二关 BOSS MK II 的纯规则（方案 docs/调研/锻造室-MKII.md 第二版）：命中判定、护甲片、撞墙计数、导弹落点、每个阶段挑哪一招。
 * 不 import Phaser；数在 src/data/mk2.ts，接进游戏在 src/game/levels/mk2.ts。
 */
import type { Rng } from './rng';

export type Mk2Phase = 'intro' | 'walker' | 'kneel' | 'crawler' | 'core' | 'dead';

/** 点 (px, py) 到线段 AB 的距离 */
export function segDist(ax: number, ay: number, bx: number, by: number, px: number, py: number): number {
  const vx = bx - ax;
  const vy = by - ay;
  const len2 = vx * vx + vy * vy;
  const t = len2 > 0 ? Math.max(0, Math.min(1, ((px - ax) * vx + (py - ay) * vy) / len2)) : 0;
  return Math.hypot(ax + vx * t - px, ay + vy * t - py);
}

/**
 * 别进圆（MK II 绕开中厅的圆池）：点 (x, y) 离圆心不到 min，就沿着「圆心 → 点」推到正好 min 远（正好在圆心上就往 +y 推）。
 * 走着走着被推回池边，就沿着池边滑过去
 */
export function pushOutOfCircle(x: number, y: number, cx: number, cy: number, min: number): { x: number; y: number; pushed: boolean } {
  const dx = x - cx;
  const dy = y - cy;
  const d = Math.hypot(dx, dy);
  if (d >= min) return { x, y, pushed: false };
  if (d < 1e-6) return { x: cx, y: cy + min, pushed: true };
  return { x: cx + (dx / d) * min, y: cy + (dy / d) * min, pushed: true };
}

/**
 * 从 (x, y) 往 (tx, ty) 走，中间隔着一个圆（圆心 (cx, cy)，要离它 R 远）：直线碰不到圆就直接去目标；碰到了就先去圆边外一点——
 * 圆心往「直线上离圆心最近的那点」那边推出 R × pad（直线正对着圆心就往前进方向的左手边绕）。每帧重算，看着就是贴着圆边绕过去
 */
export function detourAroundCircle(x: number, y: number, tx: number, ty: number, cx: number, cy: number, R: number, pad = 1.15): { x: number; y: number } {
  if (segDist(x, y, tx, ty, cx, cy) >= R) return { x: tx, y: ty };
  const vx = tx - x;
  const vy = ty - y;
  const len2 = vx * vx + vy * vy;
  if (len2 < 1e-9) return { x: tx, y: ty };
  const t = Math.max(0, Math.min(1, ((cx - x) * vx + (cy - y) * vy) / len2));
  let nx = x + vx * t - cx;
  let ny = y + vy * t - cy;
  let n = Math.hypot(nx, ny);
  if (n < 1e-6) {
    nx = vy;
    ny = -vx;
    n = Math.hypot(nx, ny);
  }
  return { x: cx + (nx / n) * R * pad, y: cy + (ny / n) * R * pad };
}

/** 一道激光（从 (x, y) 朝 angle 射出 len 长、宽 width）碰没碰到半径 r 的骑士 */
export function beamHits(x: number, y: number, angle: number, len: number, width: number, kx: number, ky: number, r: number): boolean {
  return segDist(x, y, x + Math.cos(angle) * len, y + Math.sin(angle) * len, kx, ky) <= width / 2 + r;
}

/**
 * 一道激光这一刻伸出去多少、多粗（2026-11-30 Jacky：三阶段激光「一点也不自然」，看了方案回「可以，这么改」）：
 * 开火后 extendSec 秒从出口伸到头（ext 0 → 1）；头 widenSec 秒是细的（thin 格），之后满宽（full 格）；
 * 最后 endSec 秒一档档变细（每档 2 格，最细 2 格），没了就是 0。elapsed = 开火了多久，left = 还剩多久（秒）。格数都是偶数（横截面左右对称）
 */
export function beamShape(
  elapsed: number, left: number, c: { extendSec: number; widenSec: number; endSec: number; thin: number; full: number },
): { ext: number; cells: number } {
  if (left <= 0) return { ext: 1, cells: 0 };
  const ext = c.extendSec > 0 ? Math.min(1, Math.max(0, elapsed) / c.extendSec) : 1;
  let cells = elapsed < c.widenSec ? c.thin : c.full;
  if (left < c.endSec) cells = Math.min(cells, Math.max(2, Math.ceil((c.full * left) / c.endSec / 2) * 2));
  return { ext, cells };
}

/** n 道均匀分布的激光角度（从 base 起） */
export function beamAngles(n: number, base: number): number[] {
  return Array.from({ length: n }, (_, i) => base + (i * Math.PI * 2) / n);
}

/** 一扇 n 发子弹的方向：以 center 为中，张开 spread（弧度）；1 发就是正中 */
export function fanAngles(n: number, center: number, spread: number): number[] {
  if (n <= 1) return [center];
  return Array.from({ length: n }, (_, i) => center - spread / 2 + (spread * i) / (n - 1));
}

/** 骑士在不在身前的扇形里（锤扫）：dir 朝向、half 半角、radius 半径 */
export function inSector(x: number, y: number, dir: number, half: number, radius: number, kx: number, ky: number, kr = 0): boolean {
  const dx = kx - x;
  const dy = ky - y;
  const d = Math.hypot(dx, dy);
  if (d > radius + kr) return false;
  if (d < kr) return true;
  let a = Math.atan2(dy, dx) - dir;
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return Math.abs(a) <= half + Math.asin(Math.min(1, kr / d));
}

/** 角度 cur 往 target 转，每次最多转 step（弧度） */
export function turnToward(cur: number, target: number, step: number): number {
  let d = target - cur;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return cur + Math.max(-step, Math.min(step, d));
}

/** 驾驶舱还剩几片护甲：hp 是 4 片加起来剩的血 */
export function platesLeft(hp: number, plateHp: number, plates: number): number {
  if (hp <= 0) return 0;
  return Math.min(plates, Math.ceil(hp / plateHp - 1e-9));
}

/** 第二阶段撞墙计数：同一个工段被撞 need 次就塌（只报一次） */
export class RamTracker {
  private readonly hits = new Map<string, number>();
  constructor(readonly need: number) {}

  /** 撞了 zone 一下；返回这一下是不是让它该塌了 */
  hit(zone: string): boolean {
    const n = (this.hits.get(zone) ?? 0) + 1;
    this.hits.set(zone, n);
    return n === this.need;
  }

  count(zone: string): number {
    return this.hits.get(zone) ?? 0;
  }
}

/** 整舱导弹：在长方形 rect 里撒 count 个落点，spread 秒内依次落（离边 pad 以内不落） */
export function missileDrops(
  rect: { x0: number; y0: number; x1: number; y1: number }, count: number, spread: number, rng: Rng, pad = 60,
): { x: number; y: number; t: number }[] {
  // 先按网格铺匀，再在格子里随机挪：整块地都会落到，不会一边扎堆一边空着
  const w = rect.x1 - rect.x0 - pad * 2;
  const h = rect.y1 - rect.y0 - pad * 2;
  const cols = Math.max(1, Math.round(Math.sqrt((count * w) / Math.max(1, h))));
  const rows = Math.max(1, Math.ceil(count / cols));
  const out: { x: number; y: number; t: number }[] = [];
  for (let i = 0; i < count; i++) {
    const cx = i % cols;
    const cy = Math.floor(i / cols) % rows;
    out.push({
      x: rect.x0 + pad + ((cx + rng.range(0.15, 0.85)) * w) / cols,
      y: rect.y0 + pad + ((cy + rng.range(0.15, 0.85)) * h) / rows,
      t: rng.range(0, spread),
    });
  }
  return out.sort((a, b) => a.t - b.t);
}

/**
 * 整舱导弹落在骑士附近（2026-11-30 Jacky：「不应该让整个平台全部显示攻击范围，而是只显示它导弹落点的范围，不然的话，现在好像像平台要掉下去一样」）：
 * 原来 count 发撒满整个工段（工段比一屏大得多，一屏只看得到五发左右，伤害按「人在工段里」算）；现在落在骑士周围 2·halfW × 2·halfH 的长方形里
 * （整个挪进工段 rect、离边 pad，不够大就缩），网格铺匀再随机挪；前 aimed 发对准骑士现在的位置（± jitter，也在工段里）。spread 秒内依次落
 */
export function missileDropsNear(
  rect: { x0: number; y0: number; x1: number; y1: number }, kx: number, ky: number, count: number, spread: number, rng: Rng,
  area: { halfW: number; halfH: number; aimed: number; jitter: number }, pad = 60,
): { x: number; y: number; t: number }[] {
  const ix0 = rect.x0 + pad;
  const iy0 = rect.y0 + pad;
  const ix1 = rect.x1 - pad;
  const iy1 = rect.y1 - pad;
  const w = Math.min(area.halfW * 2, ix1 - ix0);
  const h = Math.min(area.halfH * 2, iy1 - iy0);
  const bx = Math.max(ix0, Math.min(ix1 - w, kx - w / 2));
  const by = Math.max(iy0, Math.min(iy1 - h, ky - h / 2));
  const aimed = Math.max(0, Math.min(count, area.aimed));
  const out = missileDrops({ x0: bx, y0: by, x1: bx + w, y1: by + h }, count - aimed, spread, rng, 0);
  for (let i = 0; i < aimed; i++) {
    out.push({
      x: Math.max(ix0, Math.min(ix1, kx + rng.range(-area.jitter, area.jitter))),
      y: Math.max(iy0, Math.min(iy1, ky + rng.range(-area.jitter, area.jitter))),
      t: rng.range(0, spread),
    });
  }
  return out.sort((a, b) => a.t - b.t);
}

export type WalkerMove = 'missiles' | 'stomp' | 'sweep' | 'gun' | 'walk';

/**
 * 第一阶段挑哪一招：骑士进了工段且导弹好了 → 整舱导弹（逼他转移）；近 → 踩 / 扫；远、机枪好了 → 架枪扫射；不然走过去
 */
export function pickWalker(
  d: number, knightInBay: boolean, cd: { missiles: number; stomp: number; sweep: number; gun: number },
  cfg: { stompRange: number; sweepRange: number; gunMin: number },
): WalkerMove {
  if (knightInBay && cd.missiles <= 0) return 'missiles';
  if (d < cfg.stompRange && cd.stomp <= 0) return 'stomp';
  if (d < cfg.sweepRange && cd.sweep <= 0) return 'sweep';
  if (d > cfg.gunMin && cd.gun <= 0) return 'gun';
  return 'walk';
}

export type CrawlerMove = 'dash' | 'rocket' | 'fan' | 'crawl';

/** 第二阶段：冲刺好了就冲（主招），中间穿插火箭弹、扇射 */
export function pickCrawler(cd: { dash: number; rocket: number; fan: number }): CrawlerMove {
  if (cd.dash <= 0) return 'dash';
  if (cd.rocket <= 0) return 'rocket';
  if (cd.fan <= 0) return 'fan';
  return 'crawl';
}

export type CoreMove = 'spin' | 'burst' | 'pulse';

/** 第三阶段：转圈激光 → 八向爆射 → 脉冲，轮着来 */
export function pickCore(i: number): CoreMove {
  return (['spin', 'burst', 'pulse'] as const)[i % 3];
}

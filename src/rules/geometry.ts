export const TAU = Math.PI * 2;
export const DEG = Math.PI / 180;

/** 把角度折到 [-π, π) */
export function wrapAngle(a: number): number {
  a = (a + Math.PI) % TAU;
  if (a < 0) a += TAU;
  return a - Math.PI;
}

/** 朝目标方向转，每秒最多转 maxTurn 弧度 */
export function steer(heading: number, target: number, maxTurn: number, dt: number): number {
  const diff = wrapAngle(target - heading);
  const step = maxTurn * dt;
  if (Math.abs(diff) <= step) return wrapAngle(target);
  return wrapAngle(heading + Math.sign(diff) * step);
}

/** 点 (px,py) 是否在以 (ox,oy) 为圆心、朝 dir、半径 r、半张角 half 的扇形内（含目标自身半径 pr） */
export function inSector(px: number, py: number, pr: number, ox: number, oy: number, dir: number, r: number, half: number): boolean {
  const dx = px - ox;
  const dy = py - oy;
  const d2 = dx * dx + dy * dy;
  const reach = r + pr;
  if (d2 > reach * reach) return false;
  if (d2 <= pr * pr) return true; // 贴脸就算打到
  const ang = Math.abs(wrapAngle(Math.atan2(dy, dx) - dir));
  // 目标半径带来的角度余量
  const slack = Math.asin(Math.min(1, pr / Math.sqrt(d2)));
  return ang <= half + slack;
}

/**
 * 把朝向角折成 n 个扇区之一（0 = 正右，屏幕 y 朝下所以 1 = 右下，顺时针递增）。
 * current 是当前扇区：朝向离开它的中心超过「半个扇区 + hysteresis」才换，免得在边界上来回闪。
 */
export function facingSector(heading: number, n: number, current: number | null, hysteresis: number): number {
  const width = TAU / n;
  if (current !== null && Math.abs(wrapAngle(heading - current * width)) <= width / 2 + hysteresis) return current;
  return ((Math.round(wrapAngle(heading) / width) % n) + n) % n;
}

export function dist2(ax: number, ay: number, bx: number, by: number): number {
  const dx = ax - bx;
  const dy = ay - by;
  return dx * dx + dy * dy;
}

/** 撞到矩形边界后沿边滑行：返回夹回边界内的位置 */
export function clampToRect(x: number, y: number, r: number, w: number, h: number): { x: number; y: number; hit: boolean } {
  const cx = Math.min(w - r, Math.max(r, x));
  const cy = Math.min(h - r, Math.max(r, y));
  return { x: cx, y: cy, hit: cx !== x || cy !== y };
}

/**
 * 迫击炮弹怎么飞（2026-11-29 Jacky：甲虫「没有发射的炮弹……让玩家能看到这个炮弹」）。
 * 地上那一点从炮口正下方 (ox, oy) 直线走到落点 (x, y)；离地高度 = 炮口高度慢慢降到 0，再加一道抛物线弧（弧顶在正中间，比直线高 arc）。
 * 炮弹画在 (gx, gy − h)，影子画在 (gx, gy)
 */
export interface ShellPath {
  /** 落点 */
  x: number;
  y: number;
  /** 炮口正下方的地面 */
  ox: number;
  oy: number;
  /** 炮口离地多高（屏幕像素） */
  lift: number;
  /** 弧顶比炮口到落点的直线高多少 */
  arc: number;
}

/** p = 飞了多少（0 = 刚出膛，1 = 落地） */
export function shellAt(s: ShellPath, p: number): { gx: number; gy: number; h: number } {
  const q = Math.max(0, Math.min(1, p));
  return {
    gx: s.ox + (s.x - s.ox) * q,
    gy: s.oy + (s.y - s.oy) * q,
    h: s.lift * (1 - q) + s.arc * 4 * q * (1 - q),
  };
}

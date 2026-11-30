/**
 * 骑士贴图跟着跑的方向和转弯倾斜（2026-11-30 Jacky：「按照人物目前行进的角度，去稍微倾斜一下这个人物的贴图，
 * 然后加上一点那种人物在转向时重心偏移的那种感觉。这样的话，不需要做任何新的图片，就可以增加更多的这个动感」）。
 * 只改画面：以脚底为轴转贴图。角度都是弧度，正 = 顺时针（屏幕 y 朝下，和 Phaser 的 rotation 一样）。
 * 俯视角在屏幕平面里只看得出左右倾，前后倾看不出来，所以两样都只取左右分量：
 * - 往前倾：朝向的左右分量 cos(heading) × 速度比例 × forward；
 * - 转弯往弯心倒（重心压向弯心）：向心的劲 ∝ 速度 × 转向角速度。弯心在朝向往转的那边转 90°，
 *   它的左右分量是 −sin(heading) × 转的方向；所以 = 转向角速度 × perRad × 速度比例（至少 turnFloor）× −sin(heading)，限在 ±turnMax。
 */
export interface LeanCfg {
  forward: number;
  perRad: number;
  turnFloor: number;
  turnMax: number;
  max: number;
  omega: number;
  zeta: number;
}

/** 这一帧想倾多少（弧度）。turnRate：朝向的角速度（弧度 / 秒，正 = 顺时针）；speedK：0..1（档位比例，停住 = 0） */
export function leanTarget(heading: number, turnRate: number, speedK: number, c: LeanCfg): number {
  const fwd = Math.cos(heading) * speedK * c.forward;
  const raw = turnRate * c.perRad * Math.max(c.turnFloor, speedK) * -Math.sin(heading);
  const turn = Math.max(-c.turnMax, Math.min(c.turnMax, raw));
  return Math.max(-c.max, Math.min(c.max, fwd + turn));
}

/** 弹簧往目标靠一步（半隐式欧拉，dt 大时切小步）：zeta < 1 会冲过头再回来，像重心晃一下 */
export function leanStep(s: { a: number; v: number }, target: number, dt: number, c: LeanCfg): void {
  let left = Math.min(dt, 0.1);
  while (left > 1e-6) {
    const h = Math.min(left, 1 / 120);
    s.v += (c.omega * c.omega * (target - s.a) - 2 * c.zeta * c.omega * s.v) * h;
    s.a += s.v * h;
    left -= h;
  }
}

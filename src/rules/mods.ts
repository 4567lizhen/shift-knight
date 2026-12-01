/**
 * 机械改造（2026-11-25 Jacky：「添加人物升级时的技能选项，人物每升3级就可以选择一个随机出现的机械改造，每个机械改造在后续还可以进一步升级。
 * 所有的机械改造都应该单独给人物设计技能释放的动画和特效……具体的数值由你来编写」）。三种，每种 3 级：
 * - rocket 火箭冲刺：①导弹冲刺（原来默认就有，改成改造才有）②磁力炸弹 ③冲击波回收；
 * - zero 零档射击：①零档 + 停稳后蓄力扫射 ②火力倾斜（越扫越远）③子弹时间；
 * - slash 过热斩击：①升档斩击 ②过热斩击（越热砍得越快）③连锁斩击。
 * 这里只放和 Phaser 无关、能单独测的那几条规则；数在 src/data/balance.ts 的 MODS。
 */

export type ModId = 'rocket' | 'zero' | 'slash';

export interface Point {
  x: number;
  y: number;
}

/** 两个角差多少（-π..π） */
function angleDiff(a: number, b: number): number {
  let d = a - b;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return d;
}

/**
 * 连锁斩击的下一个目标：在当前目标「身后」（沿冲过来的方向往前，左右各 coneRad 以内）range 以内、还没砍过的里面挑最近的。
 * 找不到返回 -1（连锁结束，放收尾的 360° 大斩）
 */
export function chainNext(from: Point, dir: number, cands: readonly Point[], used: ReadonlySet<number>, range: number, coneRad: number): number {
  let best = -1;
  let bestD = Infinity;
  for (let i = 0; i < cands.length; i++) {
    if (used.has(i)) continue;
    const dx = cands[i].x - from.x;
    const dy = cands[i].y - from.y;
    const d = Math.hypot(dx, dy);
    if (d > range || d < 1e-6) continue;
    if (Math.abs(angleDiff(Math.atan2(dy, dx), dir)) > coneRad) continue;
    if (d < bestD) {
      bestD = d;
      best = i;
    }
  }
  return best;
}

/** 在不在骑士身前的连锁指示区里：扇形，半径 range，左右各 halfRad */
export function inChainZone(k: Point, heading: number, p: Point, range: number, halfRad: number): boolean {
  const dx = p.x - k.x;
  const dy = p.y - k.y;
  const d = Math.hypot(dx, dy);
  if (d > range) return false;
  return Math.abs(angleDiff(Math.atan2(dy, dx), heading)) <= halfRad;
}

/** 零档扫射的射程：开始时 base；火力倾斜（2 级）在 fireSec 秒内线性涨到 base × maxMul */
export function zeroRange(base: number, fireT: number, fireSec: number, lv: number, maxMul: number): number {
  if (lv < 2) return base;
  return base * (1 + (maxMul - 1) * Math.max(0, Math.min(1, fireT / fireSec)));
}

/**
 * 射程封顶到画面里（MODS.zero.screenMargin）：(x, y) 离 view 最近那条边的距离减 margin，和 range 取小的；不会小于 0
 */
export function capToView(range: number, x: number, y: number, view: { x: number; y: number; width: number; height: number }, margin: number): number {
  const edge = Math.min(x - view.x, view.x + view.width - x, y - view.y, view.y + view.height - y) - margin;
  return Math.max(0, Math.min(range, edge));
}

/**
 * 零档扫射到 t 秒时一共该打出几发（2026-11-27 Jacky：「在 3 秒钟内完成射击，射击的速度线性提升」）：
 * 射速从 r0 线性涨到 r1 = rampMul × r0，fireSec 秒内正好打完 total 发 → r0 = 2·total / ((1 + rampMul)·fireSec)，
 * 累计 = r0·t + (r1 − r0)·t² / (2·fireSec)。t ≥ fireSec 时就是 total
 */
export function zeroShotsDue(t: number, total: number, fireSec: number, rampMul: number): number {
  if (t <= 0) return 0;
  if (t >= fireSec) return total;
  const r0 = (2 * total) / ((1 + rampMul) * fireSec);
  const r1 = r0 * rampMul;
  return Math.min(total, Math.floor(r0 * t + ((r1 - r0) * t * t) / (2 * fireSec) + 1e-9));
}

/** 过热斩击（2 级）：出刀间隔乘多少。越热越快；过热锁档期间最快 */
export function attackIntervalMul(lv: number, heatFrac: number, locked: boolean, hotMul: number, lockedMul: number): number {
  if (lv < 2) return 1;
  if (locked) return lockedMul;
  return 1 - (1 - hotMul) * Math.max(0, Math.min(1, heatFrac));
}

export interface RecallLook {
  /** 先往外扩到爆炸半径 × expandMul（expandSec 秒），停 holdSec 秒，再 returnSec 秒缩回骑士身上 */
  expandMul: number;
  expandSec: number;
  holdSec: number;
  returnSec: number;
}

/** 冲击波回收（火箭冲刺 3 级）：过了 t 秒，环的半径是多少、在哪一段；返回 null = 结束了 */
export function recallAt(t: number, r0: number, look: RecallLook): { r: number; phase: 'out' | 'hold' | 'back' } | null {
  const rMax = r0 * look.expandMul;
  if (t < 0) return null;
  if (t < look.expandSec) {
    const k = t / look.expandSec;
    return { r: r0 + (rMax - r0) * (1 - (1 - k) * (1 - k)), phase: 'out' };
  }
  if (t < look.expandSec + look.holdSec) return { r: rMax, phase: 'hold' };
  const tb = t - look.expandSec - look.holdSec;
  if (tb >= look.returnSec) return null;
  const k = tb / look.returnSec;
  return { r: rMax * (1 - k * k), phase: 'back' };
}

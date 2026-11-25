/**
 * 左下角「档位 + 热量」表的规则（2026-11-25 Jacky：「做一个热力条和档位的 UI……参考真实档位……把这个热力值和档位融合起来，
 * 也是要像素画风，要直观炫酷」）。这里只算「现在该显示哪一帧、球头在哪」，不依赖 Phaser：
 * - 热量弧：一圈分段灯，热量每涨一段亮一颗；快过热时亮着的灯在正常色和白色之间闪；
 * - 档位滚筒：换挡的一瞬间先显示「滚到一半」的那一帧，再落到新数字；过热锁档时显示锁死；
 * - 球头：在 H 型槽里走，只能沿槽走（先竖着回到中间的横槽，再横着走，再竖着进新档位的槽）。
 *   按住 Shift 蓄力时，球头先往下一档的方向顶过去一段，蓄满才真正进槽。
 * 单位：美术像素。
 */

export interface Pt {
  x: number;
  y: number;
}

/** 热量 0–1 → 亮几颗灯（0 = 全灭；只要有一点热量就亮第一颗；满了才亮最后一颗） */
export function litSegments(heatFrac: number, segments: number): number {
  if (heatFrac <= 0) return 0;
  if (heatFrac >= 1) return segments;
  return Math.max(1, Math.min(segments - 1, Math.ceil(heatFrac * segments)));
}

/**
 * 热量弧该用精灵表的第几帧：前 segments + 1 帧是「亮 0–n 颗」，后 segments + 1 帧是同样的颗数但全白（闪的时候用）。
 */
export function arcFrame(heatFrac: number, segments: number, flash: boolean): number {
  const lit = litSegments(heatFrac, segments);
  return flash && lit > 0 ? segments + 1 + lit : lit;
}

/**
 * 档位滚筒该用第几帧。帧的顺序：1、1→2、2、2→3、3、3→4、4、4→5、5、锁死、锁死（闪）。
 * rolling：刚换挡、还在滚的那一小会儿；from 是换之前的档位。
 */
export function digitFrame(gear: number, maxFrames: number, opts: { locked: boolean; blink: boolean; rolling: boolean; from: number }): number {
  const lockFrame = maxFrames - 2;
  if (opts.locked) return opts.blink ? lockFrame + 1 : lockFrame;
  const top = (lockFrame - 1) / 2 + 1; // 最高能显示到几档
  const g = Math.max(1, Math.min(top, gear));
  if (opts.rolling && opts.from !== g) {
    const lo = Math.max(1, Math.min(top - 1, Math.min(g, opts.from)));
    return (lo - 1) * 2 + 1;
  }
  return (g - 1) * 2;
}

/** 球头从 p 沿 H 槽往 target 走最多 maxStep，返回新位置。neutralY 是中间横槽的 y */
export function stepGate(p: Pt, target: Pt, neutralY: number, maxStep: number): Pt {
  let { x, y } = p;
  let left = maxStep;
  const move = (cur: number, to: number): number => {
    const d = to - cur;
    const s = Math.min(Math.abs(d), left);
    left -= s;
    return cur + Math.sign(d) * s;
  };
  if (x !== target.x) {
    // 不在同一条竖槽里：先回横槽，再横着走
    if (y !== neutralY) y = move(y, neutralY);
    if (left > 0 && y === neutralY) x = move(x, target.x);
  }
  if (left > 0 && x === target.x) y = move(y, target.y);
  return { x, y };
}

/** 沿 H 槽从 a 到 b 的路有多长 */
export function gateDistance(a: Pt, b: Pt, neutralY: number): number {
  if (a.x === b.x) return Math.abs(a.y - b.y);
  return Math.abs(a.y - neutralY) + Math.abs(a.x - b.x) + Math.abs(b.y - neutralY);
}

/**
 * 球头现在该往哪走：平时是当前档位的槽；按住 Shift 蓄力时，是「往下一档走了 hold × reach 这么远」的那个点
 * （reach = 0.5 就是蓄满时顶到半路，换挡成功那一下再滑完后半程）。
 */
export function knobTarget(slots: readonly Pt[], neutralY: number, gear: number, hold: number, reach: number): Pt {
  const cur = slots[Math.max(0, Math.min(slots.length - 1, gear - 1))];
  const next = slots[gear];
  if (!next || hold <= 0) return cur;
  const total = gateDistance(cur, next, neutralY);
  return stepGate(cur, next, neutralY, total * Math.min(1, hold) * reach);
}

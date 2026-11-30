/**
 * 方向圈换挡时的弹簧（2026-11-30 Jacky：升档「震动完之后会有一个弹开升大的感觉」、降档「往回一缩」；数在 UI.steerRing.shift）。
 * k：动画进度 0..1；from：换挡那一刻圈的大小；to：新一档的大小。
 * 先按 settle 从 from 指数地靠到 to，再叠一个衰减的来回（damp 越大衰减越快、freq 是 0..1 里有几个半波），
 * 这个来回的最高点正好是 to × kick（kick > 0 冲过头 = 弹开，kick < 0 缩过头 = 往回一缩）。
 * 到 k = 1 时几乎就是 to（剩下的零头由调用方直接收到 to）。
 */
export interface SpringShape {
  settle: number;
  kick: number;
  freq: number;
  damp: number;
}

/** e^(−damp·k)·sin(π·freq·k) 在 k > 0 上第一个峰的高度（用来把来回的最高点归一到 1） */
export function bumpPeak(freq: number, damp: number): number {
  const w = Math.PI * Math.max(1e-6, freq);
  const k = Math.atan(w / Math.max(1e-6, damp)) / w;
  return Math.exp(-damp * k) * Math.sin(w * k);
}

export function ringSpring(k: number, from: number, to: number, o: SpringShape): number {
  const t = Math.min(1, Math.max(0, k));
  const base = to + (from - to) * Math.exp(-o.settle * t);
  const bump = (Math.exp(-o.damp * t) * Math.sin(Math.PI * o.freq * t)) / Math.max(1e-6, bumpPeak(o.freq, o.damp));
  return base + to * o.kick * bump;
}

/**
 * 铁水往前流的样子（锻造室的水渠、平台边的瀑布；2026-11-30 Jacky：「一个细的水先流过去，然后后面的水再蔓延上……现在的铁水它是呈一个正方形
 * 一直往前推，就有点假」）：最前面一股圆头的细流（lead 那么长、边是平的），后面那截从 lead 到 taper 慢慢变宽到满渠——变宽那段两边按位置和时间
 * 一格格起伏（后面的铁水一团团漫上来），满宽以后就是直边；细流的中线左右晃一点。参考黏稠液体往前铺的样子：形状在变，而不是整块平推。
 * 第一版整段从头到尾一路变宽、头是尖的，放大看像火苗，改成细流先保持一段同样粗细。
 *
 * 只算形状（一串长方形，按 step 切片，坐标都落在 2 像素的格子上），画在铁水着色器的遮罩里。不 import Phaser。数在 FORGE.molten.stream。
 */
import { noise1 } from './pixelNoise';

export interface StreamCfg {
  /** 满渠时的半宽（世界像素） */
  full: number;
  /** 细流的半宽 */
  thin: number;
  /** 从头往后多长都是细流；到 taper 变到满宽 */
  lead: number;
  taper: number;
  /** 最前面多长是圆头（从一个像素宽长到细流宽） */
  nose: number;
  /** 两边起伏最多几像素、中线左右晃最多几像素 */
  wobble: number;
  meander: number;
  /** 起伏一个包多长；起伏每秒往前爬多少个包 */
  wobScale: number;
  wobDrift: number;
}

export interface StreamRect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

const even = (v: number): number => Math.round(v / 2) * 2;
const ease = (k: number): number => {
  const c = Math.max(0, Math.min(1, k));
  return c * c * (3 - 2 * c);
};

/** 离头 delta（世界像素，0 = 最前头）的地方，细流的半宽（还没加起伏；落在 2 像素格子上，最窄 2） */
export function streamHalf(delta: number, c: StreamCfg): number {
  if (delta >= c.taper) return c.full;
  if (delta < c.nose) return Math.max(2, even(c.thin * Math.sqrt(Math.max(0, delta) / c.nose)));
  if (delta < c.lead) return c.thin;
  return Math.max(2, even(c.thin + (c.full - c.thin) * ease((delta - c.lead) / (c.taper - c.lead))));
}

/** 两边起伏有多大（0–1）：细流那段是平的，变宽那段中间最大，满宽以后没有 */
function lumpy(delta: number, c: StreamCfg): number {
  if (delta <= c.lead || delta >= c.taper) return 0;
  return Math.sin((Math.PI * (delta - c.lead)) / (c.taper - c.lead));
}

/** 中线晃多少（0–1）：头那里最大，到满宽 0 */
function fresh(delta: number, c: StreamCfg): number {
  return 1 - ease(delta / c.taper);
}

/**
 * 一段直的路径上的铁水：从 (x, y) 朝 (dx, dy)（四个正方向之一）走，k 从 from 到 len（from 可以是负的，往回多盖一点，拐弯处不缺角）；
 * 路径上 k 处离源头 s0 + k；铁水头在离源头 head 处（头前面不画）。t = 秒（起伏随时间爬）。长方形加进 out；
 * 头落在这一段里就返回头的位置（世界坐标，算上中线的晃动），不然 null
 */
export function streamSlices(
  out: StreamRect[], x: number, y: number, dx: number, dy: number, from: number, len: number, s0: number, head: number, t: number, c: StreamCfg, step = 2,
): { x: number; y: number } | null {
  const ax = -dy;
  const ay = dx;
  // 头按 step 一格格往前走（像素画不出半格）
  const snapK = (k: number) => from + Math.floor((k - from) / step) * step;
  const end = Math.min(len, snapK(head - s0));
  if (end <= from) return null;
  const put = (k0: number, k1: number, lo: number, hi: number) => {
    // 沿着路径 k0..k1，横着 lo..hi（相对中线，往 (ax, ay) 那边是正）
    const p0x = x + dx * k0;
    const p0y = y + dy * k0;
    const p1x = x + dx * k1;
    const p1y = y + dy * k1;
    const q0x = ax * lo;
    const q0y = ay * lo;
    const q1x = ax * hi;
    const q1y = ay * hi;
    out.push({
      x0: Math.min(p0x, p1x) + Math.min(q0x, q1x),
      y0: Math.min(p0y, p1y) + Math.min(q0y, q1y),
      x1: Math.max(p0x, p1x) + Math.max(q0x, q1x),
      y1: Math.max(p0y, p1y) + Math.max(q0y, q1y),
    });
  };
  // 中线晃的波长是起伏的 4 倍、爬得慢：只是轻轻偏一点，不扭成蛇
  const meander = (s: number, fr: number) => even((noise1(s / (c.wobScale * 4) - t * c.wobDrift * 0.25, 811) * 2 - 1) * c.meander * fr);
  // 离头 taper 以外：满宽，一块
  const kFull = Math.min(end, snapK(head - c.taper - s0));
  let k = from;
  if (kFull > from) {
    put(from, kFull, -c.full, c.full);
    k = kFull;
  }
  for (; k < end; k += step) {
    const k1 = Math.min(end, k + step);
    const s = s0 + (k + k1) / 2;
    const delta = head - s;
    const hw = streamHalf(delta, c);
    const m = meander(s, fresh(delta, c));
    const lk = lumpy(delta, c);
    const wa = even((noise1(s / c.wobScale - t * c.wobDrift, 821) * 2 - 1) * c.wobble * lk);
    const wb = even((noise1(s / c.wobScale - t * c.wobDrift, 823) * 2 - 1) * c.wobble * lk);
    const hi = Math.min(c.full, m + Math.max(2, hw + wa));
    const lo = Math.max(-c.full, m - Math.max(2, hw + wb));
    if (hi > lo) put(k, k1, lo, hi);
  }
  if (head - s0 >= from && head - s0 < len) {
    const m = meander(head, 1);
    const kh = head - s0;
    return { x: x + dx * kh + ax * m, y: y + dy * kh + ay * m };
  }
  return null;
}

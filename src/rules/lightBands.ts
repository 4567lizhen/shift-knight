/**
 * 像素台阶光的算法（2026-11-26 Jacky：光「类似 Core Keeper……用像素的亮度来表示」）。纯函数，画图在 game/lighting.ts。
 * 一盏灯从中心往外的亮度按原来平滑光圈的渐变走，再压成几档台阶，档与档之间用 4×4 有序抖点过渡。
 */

/** 4×4 有序抖点阈值（0–1） */
const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

/** 灯从中心到边上的亮度（d = 离中心多远 / 半径）：中心 1、0.35 处 0.75、0.7 处 0.25、边上 0（和原来平滑光圈的渐变一样） */
export function lightFalloff(d: number): number {
  if (d >= 1) return 0;
  if (d < 0.35) return 1 - (d / 0.35) * 0.25;
  if (d < 0.7) return 0.75 - ((d - 0.35) / 0.35) * 0.5;
  return 0.25 - ((d - 0.7) / 0.3) * 0.25;
}

/**
 * 亮度 f（0–1）压成 bands 档，(x, y) 是美术像素格。dither 0 = 硬台阶（四舍五入到最近一档），
 * 1 = 两档之间整段用抖点过渡；中间的数 = 只在台阶边上一窄条抖点。返回 0、1/bands … 1 之一
 */
export function quantizeLight(f: number, bands: number, dither: number, x: number, y: number): number {
  if (f <= 0) return 0;
  const v = f * bands;
  const base = Math.floor(v);
  const frac = v - base;
  const t = BAYER4[(y & 3) * 4 + (x & 3)];
  return Math.min(bands, base + (frac > 0.5 + (t - 0.5) * dither ? 1 : 0)) / bands;
}

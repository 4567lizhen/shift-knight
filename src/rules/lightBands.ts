/**
 * 像素台阶光的算法（2026-11-26 Jacky：光「类似 Core Keeper……用像素的亮度来表示」）。纯函数，画图在 game/lighting.ts。
 * 一盏灯从中心往外的亮度按原来平滑光圈的渐变走，再压成几档台阶，档与档之间用 4×4 有序抖点过渡。
 */
import { hash } from './pixelNoise';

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

/**
 * 骑士的光跟着朝向（2026-11-27 Jacky：「人物朝向哪里，哪里就照得更亮一点，然后人物身后就适当的压暗」）：
 * 光不是正圆，是蛋形——朝向那边照到 front 倍半径，正后方只有 back 倍，两侧 (front + back) / 2 倍，中间按角度渐变。
 * theta：这一点相对光心的方向；dir：朝向（弧度，屏幕坐标）。返回这个方向上光能照多远（半径的倍数）
 */
export function eggReach(theta: number, dir: number, front: number, back: number): number {
  return back + (front - back) * (1 + Math.cos(theta - dir)) / 2;
}

/** 朝向取整到 dirs 个方向之一（0 = 朝右，顺时针；像素画里光形一格一格跟着转，不平滑转） */
export function lightDirIndex(heading: number, dirs: number): number {
  const step = (Math.PI * 2) / dirs;
  return ((Math.round(heading / step) % dirs) + dirs) % dirs;
}

/** 第 i 个方向的角度（弧度） */
export function lightDirAngle(index: number, dirs: number): number {
  return (index * Math.PI * 2) / dirs;
}

export interface TorchFlickerSpec {
  /** 每秒换几次（一步一个新亮度，不是平滑渐变） */
  hz: number;
  /** 亮度最多往下掉多少（灯的亮度封顶 1，只能往暗里闪：k 在 1 − amount 到 1 之间） */
  amount: number;
  /** 每步有这么大概率猛暗一下，再暗多少（同时光圈缩一档） */
  dipChance: number;
  dip: number;
  /** 随机值超过 ±rStepAt 时光圈往外扩 / 往里缩一档（亮的时候大、暗的时候小，像火苗一呼一吸） */
  rStepAt: number;
  /** 每步有这么大概率光心挪一个美术像素（抖点花纹跟着动，不是一张死图） */
  jitterChance: number;
}

/**
 * 火把式一明一暗（2026-11-27 Jacky：骑士的光「不会动……还是一张贴图贴在上面……做点一明一暗的那种效果」）。
 * 每秒 hz 步，每步按 hash 取一个随机值 v（−1–1），和上一步的混一点（不是白噪声乱跳）；同样的时间永远得到同样的结果。
 * 返回：亮度倍数 k（≤ 1）、光圈扩缩几档 rStep（−1、0、1）、光心挪多少美术像素 jx / jy（−1、0、1）
 */
export function torchFlicker(t: number, f: TorchFlickerSpec, seed = 7): { k: number; rStep: number; jx: number; jy: number } {
  const step = Math.floor(t * f.hz);
  const rv = (i: number) => hash(i, 0, seed) * 2 - 1;
  const v = 0.65 * rv(step) + 0.35 * rv(step - 1);
  let k = 1 - (f.amount * (1 - v)) / 2;
  let rStep = v > f.rStepAt ? 1 : v < -f.rStepAt ? -1 : 0;
  if (hash(step, 1, seed) < f.dipChance) {
    k -= f.dip;
    rStep = -1;
  }
  const jit = hash(step, 2, seed) < f.jitterChance;
  const side = hash(step, 3, seed);
  return {
    k,
    rStep,
    jx: jit ? (side < 0.25 ? -1 : side < 0.5 ? 1 : 0) : 0,
    jy: jit ? (side >= 0.75 ? -1 : side >= 0.5 ? 1 : 0) : 0,
  };
}

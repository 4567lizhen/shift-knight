/**
 * 人物法线打光的规则（2026-11-29，Jacky：「给人物上像素的法线贴图……增加人物的立体感」；调研 docs/调研/人物法线打光.md）。
 * 着色器（src/game/normalLight.ts）每帧拿到这里挑出来的几盏灯，逐个美术像素算「这块面朝灯的程度 ÷ 正对镜头的面朝灯的程度」，
 * 按灯的权重平均：正对镜头的面亮度和现在一样，朝灯的面更亮，背灯的面更暗。这里放挑灯和那条公式（着色器里是同一条），给测试用。
 */

export interface SceneLight {
  x: number;
  y: number;
  r: number;
  a: number;
}

/** 交给着色器的一盏灯：世界坐标、离地高度 z（屏幕像素）、半径、权重 */
export interface ShadeLight {
  x: number;
  y: number;
  z: number;
  r: number;
  w: number;
}

export interface PickOpts {
  max: number;
  /** 普通灯离地多高 */
  height: number;
  /** 灯心离人这么近的不算（骑士身上的热量灯、升档光……从正面照，只会把明暗冲淡） */
  skipNear: number;
}

/** 灯照到这一点有多少：(1 − 距离 / 半径)²，出了半径是 0 */
export function falloff(d: number, r: number): number {
  const k = Math.max(0, 1 - d / Math.max(1e-6, r));
  return k * k;
}

/**
 * 挑灯：key 是骑士自己的那盏主光（已经挪到他前上方，见 NORMAL_LIGHT.keyLamp），一定放第一个；
 * 其余按照到 (px, py) 的权重从大到小取，离人太近的、照不到的不要，最多 max 盏
 */
export function pickLights(lights: readonly SceneLight[], px: number, py: number, key: ShadeLight | null, o: PickOpts): ShadeLight[] {
  const out: ShadeLight[] = key ? [key] : [];
  const scored: { l: SceneLight; s: number }[] = [];
  for (const l of lights) {
    const d = Math.hypot(l.x - px, l.y - py);
    if (d < o.skipNear) continue;
    const s = l.a * falloff(d, l.r);
    if (s > 1e-3) scored.push({ l, s });
  }
  scored.sort((a, b) => b.s - a.s);
  for (const { l } of scored) {
    if (out.length >= o.max) break;
    out.push({ x: l.x, y: l.y, z: o.height, r: l.r, w: l.a });
  }
  return out;
}

/**
 * 一个像素的亮度倍数（和着色器同一条）：n = 法线（x 朝右、y 朝上、z 朝镜头，已归一）；
 * 每盏灯 L = (灯 x − 像素 x, 像素 y − 灯 y, z) 归一（屏幕 y 朝下，法线 y 朝上，所以反过来）；
 * 半兰伯特 s = n·L × 0.5 + 0.5，和正对镜头的面 s0 = L.z × 0.5 + 0.5 比；按权重 w × 衰减平均，环境 amb 的倍数是 1；
 * 再取 gamma 次方拉开明暗（半兰伯特本身很柔），夹在 [lo, hi]，再按 strength 和 1 混
 */
export function shadeFactor(n: [number, number, number], px: number, py: number, lights: readonly ShadeLight[],
  amb: number, lo: number, hi: number, strength: number, gamma = 1): number {
  let acc = amb;
  let sum = amb;
  for (const l of lights) {
    const dx = l.x - px;
    const dy = py - l.y;
    const len = Math.hypot(dx, dy, l.z) || 1;
    const L = [dx / len, dy / len, l.z / len];
    const w = l.w * falloff(Math.hypot(dx, dy), l.r);
    const s = (n[0] * L[0] + n[1] * L[1] + n[2] * L[2]) * 0.5 + 0.5;
    const s0 = L[2] * 0.5 + 0.5;
    acc += w * (s / s0);
    sum += w;
  }
  const f = Math.min(hi, Math.max(lo, (acc / Math.max(1e-6, sum)) ** gamma));
  return 1 + (f - 1) * strength;
}

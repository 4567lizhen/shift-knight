import { noise2 } from './pixelNoise';

/**
 * 更像真火的一小团像素火（2026-11-26 Jacky：连击表和档位表「顶部的火焰特效能不能做的再真实一点」）。
 *
 * 原来的 PixelFire 是「火焰格子」（热量一行行往上传、随机变凉）：火源一宽就摊成一团蘑菇，边上全是碎点，没有火舌。
 * 这里换成像素游戏里常见的另一种做法（参考：Godot 的 pixelated fire shader、Unity Shadergraph 的风格化火——
 * 两层往上滚的噪声 × 一个上窄下宽的火舌外形，再按热量分 4–5 档色）：
 * - 外形：底边最宽、往上收成尖（taper 越大收得越快），整团火的高度由旺度定；
 * - 两层噪声往上滚（一层大、慢，定火舌的形状；一层小、快，定火舌边上的毛刺），噪声越往上权重越大，
 *   所以底下是一整块亮芯，往上分成几条火舌，舌尖会断开、单独往上飘一小块再灭；
 * - 越往上整体左右摆得越厉害（舌尖甩）；
 * - 旺度不是一下子跳过去，每步追 25%，灭火时火是一点点矮下去的。
 * 接口和 PixelFire 一样（step / at / height / clear），调用方不用改画法。只算热量，不依赖 Phaser。
 */
export class NoiseFire {
  private cells: Float32Array;
  private t = 0;
  /** 现在的旺度（0–1，追着 source 走）、火源宽、火高占画布的比例 */
  private cur = 0;
  private width = 0;
  private frac = 0;

  constructor(readonly w: number, readonly h: number, private readonly seed = 1) {
    this.cells = new Float32Array(w * h);
  }

  /**
   * 往前算一步（和 PixelFire 同一套参数）：source 火源强度 0–1（0 = 火慢慢矮下去灭掉）；sourceWidth 底边多宽（格）；
   * decay 原来是「每格往上凉多少」，这里换算成火有多高（越小越高：0.016 左右顶满画布）；taper 往上收尖的快慢。
   */
  step(source: number, sourceWidth: number, decay: number, taper = 0.6): void {
    const { w, h, cells } = this;
    this.t += 1;
    const target = Math.max(0, Math.min(1, source));
    this.cur += (target - this.cur) * 0.25;
    if (this.cur < 0.02 && target === 0) this.cur = 0;
    if (sourceWidth > 0) this.width += (sourceWidth - this.width) * 0.25;
    const fracTarget = target > 0 ? Math.min(1, Math.pow(0.016 / Math.max(0.004, decay), 0.65)) : this.frac;
    this.frac += (fracTarget - this.frac) * 0.25;
    const k = this.cur;
    if (k <= 0) {
      cells.fill(0);
      return;
    }
    const t = this.t;
    const s = this.seed;
    // 火高（格）：旺度低时矮一截
    const H = Math.max(3, this.frac * (0.55 + 0.45 * k) * (h - 1));
    // 底边比火源宽一截（火舌往两边舔）
    const half = Math.max(2, this.width * 0.8);
    const mid = w / 2;
    const ex = 0.55 + taper * 0.7;
    for (let y = 0; y < h; y++) {
      // v：从底边往上 0 → 1（火顶）
      const v = (h - 1 - y) / H;
      for (let x = 0; x < w; x++) {
        if (v > 1.35) {
          cells[y * w + x] = 0;
          continue;
        }
        // 越往上左右甩得越厉害
        const sway = (Math.sin(t * 0.21 + v * 2.2) * 1.2 + (noise2(t * 0.05, v * 1.5, s + 7) - 0.5) * 2.4) * v * v;
        const xs = x + 0.5 - mid - sway;
        const u = Math.abs(xs) / half;
        // 外形：底宽顶尖
        const body = Math.pow(Math.max(0, 1 - Math.min(1, v)), ex);
        // 两层往上滚的噪声：大的定火舌，小的定毛刺
        const n1 = noise2(xs * 0.4 + 11, (y + t * 0.9) * 0.2, s);
        const n2 = noise2(xs * 0.62 + 3, (y + t * 1.7) * 0.48, s + 1);
        const n = n1 * 0.68 + n2 * 0.32;
        // 噪声在底下弱（底下是整块的火，不能有洞），越往上越强（火舌分叉、断开）
        let heat = (body - u) * 1.2 + (n - 0.5) * (0.45 + 2.0 * v) - v * 0.3;
        // 底下一整块亮芯
        if (v < 0.25) heat += (0.25 - v) * 0.7 * Math.max(0, 1 - u);
        cells[y * w + x] = Math.max(0, Math.min(1, heat * 0.8 * (0.55 + 0.45 * k)));
      }
    }
  }

  at(x: number, y: number): number {
    return this.cells[y * this.w + x];
  }

  height(threshold = 0.05): number {
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) if (this.cells[y * this.w + x] > threshold) return this.h - y;
    }
    return 0;
  }

  clear(): void {
    this.cells.fill(0);
    this.cur = 0;
  }
}

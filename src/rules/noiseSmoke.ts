import { noise2 } from './pixelNoise';

/**
 * 一缕像素烟（主菜单房子的烟囱，2026-11-27 Jacky：「房子上的烟囱……需要有……动效」）。
 * 以前用代码画的圆烟团被说「像泡泡」（docs/调研/主菜单改版/问题_代码画的烟像泡泡.png），这里改成和 NoiseFire 一样的做法：
 * 一个外形 × 两层往上滚的噪声。外形：出烟囱口先直着往上、越高越被风往右吹弯（bend），越高越宽（grow）、越淡（fade）；
 * 噪声一层大、慢（定一团团的形状），一层小、快（定毛边），越往上权重越大，所以底下是连着的一股，往上散成一团团再断开。
 * 另外算一个「受光」值：靠左（迎着夕阳）、噪声小的一侧亮，调用方用浓度 + 受光分档上色，烟有体积。
 * 2026-11-27 先试的「直斜线外形」出来像几根白棍，在浏览器里对比了四组参数后定这组。只算数，不依赖 Phaser。
 */
export class NoiseSmoke {
  private readonly cells: Float32Array;
  private readonly light: Float32Array;
  private t = 0;

  /** w × h 格；烟囱口在 (mouthX, h - 1)；windDx：到顶时往右偏多少格；w0 / w1：烟柱在底部 / 顶部的半宽 */
  constructor(
    readonly w: number,
    readonly h: number,
    private readonly mouthX: number,
    private readonly windDx: number,
    private readonly w0: number,
    private readonly w1: number,
    private readonly seed = 1,
    private readonly shape = { bend: 2.2, grow: 0.5, blob: 0.13, body: 0.85, noiseBase: 0.9, noiseTop: 1.2, fade: 0.5 },
  ) {
    this.cells = new Float32Array(w * h);
    this.light = new Float32Array(w * h);
  }

  /** 往前算一步（每秒调 stepsPerSec 次，一格格变，像逐帧画的）；strength 是这一股的浓淡 */
  step(strength = 1): void {
    const { w, h, cells, light } = this;
    const S = this.shape;
    this.t += 1;
    const t = this.t;
    const s = this.seed;
    for (let y = 0; y < h; y++) {
      // v：从烟囱口往上 0 → 1
      const v = (h - 1 - y) / (h - 1);
      const cx = this.mouthX + this.windDx * Math.pow(v, S.bend) + (noise2(t * 0.03, v * 1.2, s + 5) - 0.5) * 3 * v;
      const half = this.w0 + (this.w1 - this.w0) * Math.pow(v, S.grow);
      for (let x = 0; x < w; x++) {
        const u = Math.abs(x + 0.5 - cx) / half;
        const n1 = noise2(x * S.blob + 7, (y + t * 0.5) * S.blob * 1.1, s);
        const n2 = noise2(x * 0.45 + 2, (y + t * 1.0) * 0.45, s + 1);
        const n = n1 * 0.72 + n2 * 0.28;
        let d = (1 - u) * S.body + (n - 0.5) * (S.noiseBase + S.noiseTop * v) - v * S.fade;
        // 烟囱口那一小段一直是实的
        if (v < 0.1) d += (0.1 - v) * 3 * Math.max(0, 1 - u);
        const i = y * w + x;
        cells[i] = Math.max(0, Math.min(1, d * strength));
        light[i] = ((cx - x) / half) * 0.5 - (n2 - 0.5) * 0.6;
      }
    }
  }

  /** 浓度 0–1 */
  at(x: number, y: number): number {
    return this.cells[y * this.w + x];
  }

  /** 受光：正 = 迎光那侧（亮），负 = 背光（暗），大约 −0.8 ～ 0.8 */
  lightAt(x: number, y: number): number {
    return this.light[y * this.w + x];
  }
}

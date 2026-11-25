/**
 * 一小团按像素算的火（2026-11-25 Jacky：档位表「到高档的时候，会有那种粒子的火焰特效升起来」）。
 * 做法是老游戏里常见的「火焰格子」：最底下一行是火源，每一步每个格子从自己下面那格（左右随机偏一格）拿热量、再随机凉一点，
 * 所以火会自己往上窜、左右飘、到顶变细，每一步都是一张新的像素画，不是把一张图拿去缩放。
 * 火源越强、凉得越慢，火越高。只管算热量，不依赖 Phaser；颜色由调用方按热量分级。
 */
export class PixelFire {
  /** 每格的热量 0–1；第 0 行在最上面 */
  private cells: Float32Array;
  private seed: number;

  constructor(readonly w: number, readonly h: number, seed = 1) {
    this.cells = new Float32Array(w * h);
    this.seed = seed | 0 || 1;
  }

  private rand(): number {
    // 自己的随机数：只影响画面，不动游戏的随机源
    this.seed = (Math.imul(this.seed, 1664525) + 1013904223) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  /**
   * 往前算一步。source：火源强度 0–1（0 = 不烧，火会自己灭掉）；sourceWidth：火源占底边中间多少格；
   * decay：每往上一格平均凉多少（越大火越矮）；taper：越靠两边凉得越快（0 = 不收，火是一堵墙；1 左右 = 收成一簇尖火苗）。
   */
  step(source: number, sourceWidth: number, decay: number, taper = 0): void {
    const { w, h, cells } = this;
    const midX = w / 2;
    // 火往上走：从上往下算，每格看自己下面那一行（还是上一步的值）
    for (let y = 0; y < h - 1; y++) {
      for (let x = 0; x < w; x++) {
        // 多数时候直着往上，偶尔左右偏一格（偏得太勤火会摊成一片）
        const r = this.rand();
        const sx = Math.max(0, Math.min(w - 1, x + (r < 0.22 ? -1 : r > 0.78 ? 1 : 0)));
        const below = cells[(y + 1) * w + sx];
        const edge = Math.abs(x + 0.5 - midX) / midX;
        cells[y * w + x] = Math.max(0, below - this.rand() * decay * 2 * (1 + taper * edge * 4));
      }
    }
    // 底边：中间一段是火源，强度带一点抖动；两边是 0
    const half = Math.min(w, Math.max(0, sourceWidth)) / 2;
    const mid = w / 2;
    for (let x = 0; x < w; x++) {
      const inside = Math.abs(x + 0.5 - mid) <= half;
      cells[(h - 1) * w + x] = inside && source > 0 ? Math.max(0, Math.min(1, source * (0.75 + 0.5 * this.rand()))) : 0;
    }
  }

  /** (x, y) 这格的热量 0–1；y = 0 是最上面一行 */
  at(x: number, y: number): number {
    return this.cells[y * this.w + x];
  }

  /** 现在火窜到多高（从底往上数，最高的还有热量的那一行；0 = 灭了） */
  height(threshold = 0.05): number {
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) if (this.cells[y * this.w + x] > threshold) return this.h - y;
    }
    return 0;
  }

  clear(): void {
    this.cells.fill(0);
  }
}

/** 热量 0–1 → 第几个色阶（0 = 最热；-1 = 不画）。levels 是从冷到热的分界，比如 [0.08, 0.25, 0.45, 0.65, 0.85] 对应 5 个色阶 */
export function fireTone(heat: number, levels: readonly number[]): number {
  let n = -1;
  for (let i = 0; i < levels.length; i++) if (heat >= levels[i]) n = i;
  return n < 0 ? -1 : levels.length - 1 - n;
}

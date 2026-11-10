/**
 * 均匀网格分区：每帧重建，用来找最近的敌人、查范围内的敌人、做敌人之间的推挤。
 * 比给每个敌人挂物理碰撞便宜得多（网页上几百个怪也稳）。
 */
export interface GridItem {
  x: number;
  y: number;
  r: number;
}

export class SpatialGrid<T extends GridItem> {
  private readonly cols: number;
  private readonly rows: number;
  private readonly cells: T[][];

  /** maxItemR：场上物体的最大半径，用于最近邻搜索的提前结束判断 */
  constructor(width: number, height: number, private readonly cell: number, private readonly maxItemR = 160) {
    this.cols = Math.max(1, Math.ceil(width / cell));
    this.rows = Math.max(1, Math.ceil(height / cell));
    this.cells = Array.from({ length: this.cols * this.rows }, () => []);
  }

  clear(): void {
    for (const c of this.cells) c.length = 0;
  }

  private cx(x: number): number {
    return Math.min(this.cols - 1, Math.max(0, Math.floor(x / this.cell)));
  }

  private cy(y: number): number {
    return Math.min(this.rows - 1, Math.max(0, Math.floor(y / this.cell)));
  }

  insert(item: T): void {
    this.cells[this.cy(item.y) * this.cols + this.cx(item.x)].push(item);
  }

  /** 对圆 (x,y,r) 覆盖到的格子里的每个物体调用 fn（不做精确距离判断，由调用者判断） */
  forEachNear(x: number, y: number, r: number, fn: (item: T) => void): void {
    const x0 = this.cx(x - r);
    const x1 = this.cx(x + r);
    const y0 = this.cy(y - r);
    const y1 = this.cy(y + r);
    for (let gy = y0; gy <= y1; gy++) {
      for (let gx = x0; gx <= x1; gx++) {
        const c = this.cells[gy * this.cols + gx];
        for (let i = 0; i < c.length; i++) fn(c[i]);
      }
    }
  }

  /** 最近的物体（按中心距离减半径），maxR 以内找不到返回 null。由近到远一圈圈扩大搜索。 */
  nearest(x: number, y: number, maxR: number, accept?: (item: T) => boolean): T | null {
    let best: T | null = null;
    let bestD = Infinity;
    const maxRing = Math.ceil(maxR / this.cell) + 1;
    const ox = this.cx(x);
    const oy = this.cy(y);
    for (let ring = 0; ring <= maxRing; ring++) {
      for (let gy = oy - ring; gy <= oy + ring; gy++) {
        if (gy < 0 || gy >= this.rows) continue;
        for (let gx = ox - ring; gx <= ox + ring; gx++) {
          if (gx < 0 || gx >= this.cols) continue;
          if (Math.max(Math.abs(gx - ox), Math.abs(gy - oy)) !== ring) continue; // 只看这一圈
          const c = this.cells[gy * this.cols + gx];
          for (let i = 0; i < c.length; i++) {
            const it = c[i];
            if (accept && !accept(it)) continue;
            const d = Math.hypot(it.x - x, it.y - y) - it.r;
            if (d < bestD) {
              bestD = d;
              best = it;
            }
          }
        }
      }
      // 下一圈及更外的格子离中心至少 ring × cell，再减去最大物体半径，已经不可能更近
      if (best && bestD <= ring * this.cell - this.maxItemR) break;
    }
    return bestD <= maxR ? best : null;
  }
}

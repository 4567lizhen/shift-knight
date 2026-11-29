/**
 * 怪绕路（2026-11-28 第二关）：圆形场地是凸的，怪直线追骑士不会卡；长方形拼接的场地有凹进去的角，直线追会卡在拐角。
 * 做法 = 流场：把场地切成格子，每隔一小段时间从骑士所在的格子往外算一遍「走到骑士要多远」（8 方向，不切墙角）。
 * 怪问 steer()：能直线看到骑士就照旧直线追（原来的行为全不变）；看不到就往「沿最短路走下去、第一个能直线看到骑士的格子」走——
 * 也就是先奔拐角、过了拐角再直扑骑士。纯规则，不 import Phaser。
 */
import type { ArenaShape } from './arenaShape';

const SQRT2 = Math.SQRT2;
const NB = [
  [1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1],
  [1, 1, SQRT2], [1, -1, SQRT2], [-1, 1, SQRT2], [-1, -1, SQRT2],
] as const;

export class FlowField {
  readonly cols: number;
  readonly rows: number;
  readonly x0: number;
  readonly y0: number;
  /** 1 = 能走 */
  readonly walk: Uint8Array;
  /** 到骑士的路程（格子数，斜着走算 √2）；走不到 = Infinity */
  readonly dist: Float32Array;
  /** 这一格中心能不能直线看到骑士：0 不能、1 能、255 还没算（用到才算，算一次存着） */
  private readonly los: Uint8Array;
  /** 这一格该往哪一格走（缓存，-2 = 还没算） */
  private readonly aim: Int32Array;
  private tx = 0;
  private ty = 0;
  private tcell = -1;
  private heapI: Int32Array;
  private heapK: Float32Array;
  /** 上次按哪一版场地算的能走格子（地板升降后 shape.version 会变） */
  private ver = -1;

  /**
   * cell：格子边长（世界像素）；clearance：格子中心离墙至少多远才算能走；
   * block：场地里面怪也不走的地方（锻造室的圆池铁水，2026-11-29 Jacky：「不要让敌人踩这个铁水上……自动的绕过这个铁水」），格子中心在里面就不能走
   */
  constructor(readonly shape: ArenaShape, readonly cell = 64, readonly clearance = 24, readonly block: ((x: number, y: number) => boolean) | null = null) {
    const b = shape.bounds();
    this.x0 = b.x0;
    this.y0 = b.y0;
    this.cols = Math.ceil((b.x1 - b.x0) / cell);
    this.rows = Math.ceil((b.y1 - b.y0) / cell);
    const n = this.cols * this.rows;
    this.walk = new Uint8Array(n);
    this.dist = new Float32Array(n).fill(Infinity);
    this.los = new Uint8Array(n).fill(255);
    this.aim = new Int32Array(n).fill(-2);
    this.heapI = new Int32Array(n * 8 + 8);
    this.heapK = new Float32Array(n * 8 + 8);
    this.rebuild();
  }

  /** 按场地现在的样子重算哪些格子能走（地板沉下去 / 升上来以后）；下一次 update 一定重算距离 */
  rebuild(): void {
    for (let r = 0; r < this.rows; r++) {
      for (let c = 0; c < this.cols; c++) {
        const x = this.x0 + (c + 0.5) * this.cell;
        const y = this.y0 + (r + 0.5) * this.cell;
        this.walk[r * this.cols + c] = this.shape.clearance(x, y) >= this.clearance && !this.block?.(x, y) ? 1 : 0;
      }
    }
    this.ver = this.shape.version;
    this.tcell = -1;
  }

  cellOf(x: number, y: number): number {
    const c = Math.floor((x - this.x0) / this.cell);
    const r = Math.floor((y - this.y0) / this.cell);
    if (c < 0 || r < 0 || c >= this.cols || r >= this.rows) return -1;
    return r * this.cols + c;
  }

  centerX(i: number): number {
    return this.x0 + ((i % this.cols) + 0.5) * this.cell;
  }

  centerY(i: number): number {
    return this.y0 + (Math.floor(i / this.cols) + 0.5) * this.cell;
  }

  /** 骑士挪到 (x, y) 了：重算距离（Dijkstra，8 方向，斜着走两边都要能走才行，不切墙角） */
  update(x: number, y: number): void {
    if (this.shape.version !== this.ver) this.rebuild();
    this.tx = x;
    this.ty = y;
    this.los.fill(255);
    this.aim.fill(-2);
    let start = this.cellOf(x, y);
    if (start >= 0 && !this.walk[start]) start = this.nearestWalkable(start);
    if (start === this.tcell && start >= 0) return; // 同一格：距离不用重算，只清掉看得见的缓存
    this.tcell = start;
    this.dist.fill(Infinity);
    if (start < 0) return;
    const { cols, rows, walk, dist, heapI, heapK } = this;
    let size = 0;
    const push = (i: number, k: number) => {
      let j = size++;
      while (j > 0) {
        const p = (j - 1) >> 1;
        if (heapK[p] <= k) break;
        heapI[j] = heapI[p];
        heapK[j] = heapK[p];
        j = p;
      }
      heapI[j] = i;
      heapK[j] = k;
    };
    const pop = () => {
      const top = heapI[0];
      const last = --size;
      const li = heapI[last];
      const lk = heapK[last];
      let j = 0;
      for (;;) {
        let c = 2 * j + 1;
        if (c >= size) break;
        if (c + 1 < size && heapK[c + 1] < heapK[c]) c++;
        if (heapK[c] >= lk) break;
        heapI[j] = heapI[c];
        heapK[j] = heapK[c];
        j = c;
      }
      heapI[j] = li;
      heapK[j] = lk;
      return top;
    };
    dist[start] = 0;
    push(start, 0);
    while (size > 0) {
      const k0 = heapK[0];
      const i = pop();
      if (k0 > dist[i]) continue;
      const c = i % cols;
      const r = (i - c) / cols;
      for (const [dc, dr, w] of NB) {
        const nc = c + dc;
        const nr = r + dr;
        if (nc < 0 || nr < 0 || nc >= cols || nr >= rows) continue;
        const ni = nr * cols + nc;
        if (!walk[ni]) continue;
        if (dc !== 0 && dr !== 0 && (!walk[r * cols + nc] || !walk[nr * cols + c])) continue;
        const nd = dist[i] + w;
        if (nd < dist[ni]) {
          dist[ni] = nd;
          if (size < heapI.length) push(ni, nd);
        }
      }
    }
  }

  /**
   * 怪在 (x, y)，该朝哪儿走：direct = 能直线看到骑士（照旧直扑骑士）；
   * 不能 = 沿最短路往下走，第一个能直线看到骑士的格子中心（最多看 maxSteps 格，再远就取那一格）
   */
  steer(x: number, y: number, maxSteps = 24): { x: number; y: number; direct: boolean } {
    let i = this.cellOf(x, y);
    // 站在走不通的格子上（贴着墙、被推到圆池边上）：按旁边最近能走的那一格算
    if (i >= 0 && !this.walk[i]) i = this.nearestWalkable(i);
    if (i < 0 || !Number.isFinite(this.dist[i]) || this.seesTarget(i)) return { x: this.tx, y: this.ty, direct: true };
    let a = this.aim[i];
    if (a === -2) {
      // 沿最短路往下走：只奔「从这一格直线过去不穿过走不通的格子」的最远那一格（不然直奔远处的拐角会切过圆池、墙角）；
      // 走到能看到骑士的那一格为止
      a = i;
      for (let s = 0; s < maxSteps; s++) {
        const n = this.downhill(a);
        if (n < 0) break;
        if (a !== i && !this.clearLine(this.centerX(i), this.centerY(i), this.centerX(n), this.centerY(n))) break;
        a = n;
        if (this.seesTarget(a)) break;
      }
      this.aim[i] = a;
    }
    if (a === i) return { x: this.tx, y: this.ty, direct: true };
    return { x: this.centerX(a), y: this.centerY(a), direct: false };
  }

  /** 相邻格里离骑士最近的（不切墙角）；已经是最低点返回 -1 */
  private downhill(i: number): number {
    const { cols, rows, walk, dist } = this;
    const c = i % cols;
    const r = (i - c) / cols;
    let best = -1;
    let bd = dist[i];
    for (const [dc, dr] of NB) {
      const nc = c + dc;
      const nr = r + dr;
      if (nc < 0 || nr < 0 || nc >= cols || nr >= rows) continue;
      const ni = nr * cols + nc;
      if (!walk[ni] || dist[ni] >= bd) continue;
      if (dc !== 0 && dr !== 0 && (!walk[r * cols + nc] || !walk[nr * cols + c])) continue;
      best = ni;
      bd = dist[ni];
    }
    return best;
  }

  /** 两点之间的直线上全是能走的格子（按半格步长走一遍） */
  private clearLine(ax: number, ay: number, bx: number, by: number): boolean {
    const d = Math.hypot(bx - ax, by - ay);
    const n = Math.max(1, Math.ceil(d / (this.cell * 0.5)));
    for (let s = 1; s < n; s++) {
      const j = this.cellOf(ax + ((bx - ax) * s) / n, ay + ((by - ay) * s) / n);
      if (j < 0 || !this.walk[j]) return false;
    }
    return true;
  }

  /** 这一格中心到骑士的直线上全是能走的格子（按半格步长走一遍，算一次存着） */
  private seesTarget(i: number): boolean {
    const v = this.los[i];
    if (v !== 255) return v === 1;
    const ax = this.centerX(i);
    const ay = this.centerY(i);
    const d = Math.hypot(this.tx - ax, this.ty - ay);
    const n = Math.max(1, Math.ceil(d / (this.cell * 0.5)));
    let ok = true;
    for (let s = 1; s < n; s++) {
      const j = this.cellOf(ax + ((this.tx - ax) * s) / n, ay + ((this.ty - ay) * s) / n);
      if (j < 0 || !this.walk[j]) {
        ok = false;
        break;
      }
    }
    this.los[i] = ok ? 1 : 0;
    return ok;
  }

  private nearestWalkable(i: number): number {
    const c0 = i % this.cols;
    const r0 = Math.floor(i / this.cols);
    for (let rad = 1; rad < 8; rad++) {
      for (let dr = -rad; dr <= rad; dr++) {
        for (let dc = -rad; dc <= rad; dc++) {
          const c = c0 + dc;
          const r = r0 + dr;
          if (c < 0 || r < 0 || c >= this.cols || r >= this.rows) continue;
          const j = r * this.cols + c;
          if (this.walk[j]) return j;
        }
      }
    }
    return -1;
  }
}

/** 这个场地要不要绕路：圆和单块长方形是凸的，不用；几块区域拼的（区域还会沉下去）要 */
export function needsFlowField(shape: ArenaShape & { zones?: readonly unknown[]; holes?: readonly unknown[] }): boolean {
  if (shape.kind !== 'rects') return false;
  return (shape.zones?.length ?? 0) > 1 || (shape.holes?.length ?? 0) > 0;
}

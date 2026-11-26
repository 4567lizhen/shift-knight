import { UI } from '../data/hud';

/**
 * 火顶上冒的烟（2026-11-26 Jacky：火「再真实一点」——真火的舌尖上面总有一缕烟）。
 * 从火舌最高处一团团冒出来，往上飘、左右晃，越往上越大、颜色几步变淡（不是平滑淡出），活到头消失。
 * 档位表顶上的火、连击表炉顶的火共用；数在 UI.fireSmoke。坐标都是美术像素。
 */
export class FireSmoke {
  private puffs: { x: number; y: number; vx: number; t: number; life: number; r: number; ph: number }[] = [];
  private acc = 0;
  private seed = 131;

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  /** rate：每秒冒几团（0 = 不冒，已经冒出来的照样飘完）；tipX / tipY：火舌最高处 */
  update(dt: number, rate: number, tipX: number, tipY: number): void {
    const S = UI.fireSmoke;
    this.acc += dt * rate;
    while (this.acc >= 1) {
      this.acc -= 1;
      this.puffs.push({ x: tipX + (this.rand() - 0.5) * 4, y: tipY - this.rand() * 2, vx: (this.rand() - 0.5) * 6, t: 0, life: S.life[0] + this.rand() * (S.life[1] - S.life[0]), r: 1 + Math.floor(this.rand() * 2), ph: this.rand() * 6 });
    }
    for (let i = this.puffs.length - 1; i >= 0; i--) {
      const p = this.puffs[i];
      p.t += dt;
      p.y -= S.rise * dt;
      p.x += (p.vx + Math.sin(p.t * 3 + p.ph) * 5) * dt;
      if (p.t >= p.life) this.puffs.splice(i, 1);
    }
  }

  get active(): boolean {
    return this.puffs.length > 0;
  }

  /** box(x, y, w, h, color)：调用方按美术像素画一块 */
  draw(box: (x: number, y: number, w: number, h: number, c: number) => void): void {
    const C = UI.fireSmoke.colors;
    for (const p of this.puffs) {
      const k = p.t / p.life;
      const c = C[Math.min(C.length - 1, Math.floor(k * C.length))];
      const r = p.r + Math.floor(k * 2.5);
      // 一团烟：中间一块，左右上下各缺一角（不是方块）
      box(p.x - r / 2, p.y - r / 2 + 1, r, Math.max(1, r - 1), c);
      if (r >= 2) box(p.x - r / 2 + 1, p.y - r / 2, Math.max(1, r - 2), 1, c);
    }
  }
}

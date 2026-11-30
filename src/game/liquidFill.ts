import Phaser from 'phaser';
import { dot } from './pixelDraw';

/** 液体的颜色：上沿亮、本体、下沿暗、液面那一列；low = 快见底时一闪一闪的颜色（不写就不闪） */
export interface LiquidLook {
  liquid: { hi: number; body: number; lo: number; edge: number; low?: number };
  /** 刚掉的那截：先停 delay 秒，再按每秒 drainPerSec（占满格的比例）退掉 */
  ghost: { color: number; delay: number; drainPerSec: number };
  /** 低于多少开始闪、一秒闪几下（没有 liquid.low 就不闪） */
  low?: number;
  lowHz?: number;
  /** 液体里往右流的亮点：几个、每秒走几格、颜色 */
  specks: { count: number; speed: number; color: number };
  /** 回血 / 回涨时每秒最多涨多少（占满格的比例） */
  riseRate?: number;
}

/**
 * 管子里一截会流动的液体（左上角血条的红液、BOSS 血条的绿液共用；2026-11-28 Jacky：巨蛇血条「应该是绿色的那种血液，然后一直在流动，
 * 然后被角色打的话就掉血……就好像是这个水管里的水慢慢在退掉一样」）。
 * 按比例从左往右灌；掉的那截先变浅色留一下再退（看得出这一下掉了多少）；回涨时慢慢涨；液面那一列颜色亮、上下错一格晃；
 * 液体里有几个亮点往右流。全部按美术像素一格格画（dot），坐标是美术像素。
 */
export class LiquidFill {
  private shown = -1;
  private ghost = -1;
  private ghostWait = 0;
  private t = 0;
  private readonly specks: number[];
  /** 窗口：左、上、宽、高（美术像素） */
  private win: [number, number, number, number] = [0, 0, 0, 0];

  constructor(private readonly look: LiquidLook) {
    this.specks = Array.from({ length: look.specks.count }, (_, i) => (i + 0.5) / look.specks.count);
  }

  place(x: number, y: number, w: number, h: number): void {
    this.win = [x, y, w, h];
  }

  /** 现在画出来灌到几成（0..1，涨的时候是慢慢涨到的那个值） */
  get level(): number {
    return Math.max(0, this.shown);
  }

  /** 往前走 dt 秒，液面追到 frac（0–1） */
  update(dt: number, frac: number): void {
    const L = this.look;
    this.t += dt;
    const f = Phaser.Math.Clamp(frac, 0, 1);
    if (this.shown < 0) {
      this.shown = f;
      this.ghost = f;
    }
    // 掉：液面马上到位，浅色那截等一下再退；涨：慢慢涨
    if (f < this.shown) {
      if (this.ghost < this.shown) this.ghost = this.shown;
      this.shown = f;
      this.ghostWait = L.ghost.delay;
    } else if (f > this.shown) {
      this.shown = Math.min(f, this.shown + dt * (L.riseRate ?? 0.8));
    }
    if (this.ghost > this.shown) {
      if (this.ghostWait > 0) this.ghostWait -= dt;
      else this.ghost = Math.max(this.shown, this.ghost - L.ghost.drainPerSec * dt);
    } else {
      this.ghost = this.shown;
    }
  }

  draw(g: Phaser.GameObjects.Graphics): void {
    const L = this.look;
    const C = L.liquid;
    const [wx, wy, ww, wh] = this.win;
    const n = Math.round(ww * this.shown);
    const ng = Math.round(ww * this.ghost);
    // 浅色那截（刚掉的）
    for (let x = n; x < ng; x++) for (let y = 0; y < wh; y++) dot(g, wx + x, wy + y, L.ghost.color);
    if (n <= 0) return;
    // 快见底时一闪一闪
    const lowOn = C.low !== undefined && L.low !== undefined && this.shown < L.low && Math.floor(this.t * (L.lowHz ?? 2) * 2) % 2 === 0;
    const body = lowOn ? C.low! : C.body;
    for (let y = 0; y < wh; y++) {
      const c = y <= 1 ? C.hi : y >= wh - 2 ? C.lo : body;
      // 液面那一列上下错一格晃
      const wave = Math.round(Math.sin(this.t * 5 + y * 0.9) * 0.6);
      const end = Math.min(ww, Math.max(1, n + wave));
      for (let x = 0; x < end; x++) dot(g, wx + x, wy + y, x === end - 1 && n < ww ? C.edge : c);
    }
    // 往右流的亮点（在液体里循环）
    const sp = L.specks;
    this.specks.forEach((p, i) => {
      const x = Math.floor((p * ww + this.t * sp.speed * (1 + i * 0.3)) % ww);
      if (x >= n - 2) return;
      const y = 2 + ((i * 5) % Math.max(1, wh - 5));
      dot(g, wx + x, wy + y, sp.color);
    });
  }
}

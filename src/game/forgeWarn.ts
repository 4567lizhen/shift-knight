import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { COLORS } from '../data/placeholders';
import { PIXEL } from '../data/pixel';
import { ART } from './assets';
import { snap } from './lighting';

/**
 * 警示图标的正式图（美术会话 2026-11-29 在 PixelLab 上出的，Jacky 认了方案）：同一个画布、锚点在中间，三段直接换帧不跳。
 * pop：预警开始时播一遍（从一个点弹出来）；pulse：接着一直循环（亮到发白、外面一圈洋红光胀开、再暗回去）；out：砸下来 / 沉下去那一刻播一遍（缩成一个点）
 */
const POP = 'ui_px_warn_pop';
const PULSE = 'ui_px_warn_pulse';
const OUT = 'ui_px_warn_out';
/** 正式图没到时的占位（一张静止的） */
const PLACEHOLDER = 'forge_warn__placeholder';

/** 一处要出事的地方：area = 会被波及的整块（世界坐标），icons = 图标放在哪几点，k = 预警走了几成（0–1） */
export interface WarnArea {
  id: object;
  k: number;
  area: { x0: number; y0: number; x1: number; y1: number };
  /** 圆的区域（铁人砸地）：有这个就画圆，不画 area 那个框 */
  circle?: { x: number; y: number; r: number };
  /** [x, y] = 危险的地方（图标飘在它上方 FORGE.warn.icon.lift）；[x, y, 0] = 图标中心就放在这一点（只露出一条边时补的那个） */
  icons: readonly (readonly [number, number, number?])[];
}

interface Icon {
  im: Phaser.GameObjects.Image;
  born: number;
}

/**
 * 锻造室的危险提示（2026-11-29 Jacky：落铁柱、地板往下沉「一定一定要给会被影响到区域一个很明显的……粉色感叹号的一个提示，
 * 并且高频的震动提示玩家这个地方要发生一些不好的事情，让玩家去远离」「往上放一放……做出来动感」）：
 * - 图标：飘在出事的地方上方，弹出来 → 一直闪；闪的时候上下浮、高频抖（越到最后抖得越凶）；出事那一刻缩回去消失。
 * - 整块受影响的区域：一圈洋红实线框（跟着抖）+ 框里一层一明一暗的洋红（越到最后闪得越快）。
 * 都画在光照图上面（不被压暗），图标排在所有站着的东西前面。数在 FORGE.warn，都是假设
 */
export class ForgeWarnings {
  private readonly icons = new Map<object, Icon[]>();
  private readonly leaving: Icon[] = [];
  private areas: WarnArea[] = [];
  private t = 0;

  constructor(private readonly scene: Phaser.Scene) {}

  private get art(): boolean {
    return this.scene.textures.exists(POP) && this.scene.textures.exists(PULSE);
  }

  /** 占位（美术像素 20×28）：洋红的牌子、下面一个尖，白色感叹号，1 格黑边 */
  private placeholder(): string {
    if (this.scene.textures.exists(PLACEHOLDER)) return PLACEHOLDER;
    const W = 20;
    const H = 28;
    const B = 20;
    const inShape = (x: number, y: number): boolean => {
      if (x < 0 || y < 0 || x >= W || y >= H) return false;
      if (y < B) {
        const cut = y === 0 || y === B - 1 ? 2 : y === 1 || y === B - 2 ? 1 : 0;
        return x >= cut && x < W - cut;
      }
      const hw = H - y;
      return x >= W / 2 - hw && x < W / 2 + hw;
    };
    const tex = this.scene.textures.createCanvas(PLACEHOLDER, W, H);
    if (!tex) return PLACEHOLDER;
    const ctx = tex.getContext();
    const img = ctx.createImageData(W, H);
    const put = (x: number, y: number, c: number) => {
      const o = (y * W + x) * 4;
      img.data[o] = (c >> 16) & 255;
      img.data[o + 1] = (c >> 8) & 255;
      img.data[o + 2] = c & 255;
      img.data[o + 3] = 255;
    };
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        if (!inShape(x, y)) continue;
        const edge = !inShape(x - 1, y) || !inShape(x + 1, y) || !inShape(x, y - 1) || !inShape(x, y + 1);
        put(x, y, edge ? 0x000000 : y <= 3 ? 0xff8fd0 : y >= 15 ? 0xc81f84 : COLORS.danger);
      }
    }
    for (let y = 4; y <= 12; y++) for (const x of [8, 9, 10, 11]) if (y < 11 || (x > 8 && x < 11)) put(x, y, 0xffffff);
    for (let y = 14; y <= 16; y++) for (const x of [9, 10]) put(x, y, 0xffffff);
    ctx.putImageData(img, 0, 0);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    return PLACEHOLDER;
  }

  /** 一段逐帧的帧数、每秒几帧（manifest 里写的） */
  private sheet(id: string): { n: number; fps: number } {
    const e = ART.get(id) as { frames?: number; fps?: number } | undefined;
    return { n: e?.frames ?? 1, fps: e?.fps ?? 12 };
  }

  private make(): Icon {
    const key = this.art ? POP : this.placeholder();
    return { im: this.scene.add.image(0, 0, key, 0).setOrigin(0.5).setScale(PIXEL.scale).setDepth(FORGE.warn.icon.depth), born: this.t };
  }

  /** 出事了（或这一处不用了）：有正式图就播一遍缩回去，没有就直接收掉 */
  private retire(ic: Icon): void {
    if (this.art && this.scene.textures.exists(OUT)) {
      ic.born = this.t;
      ic.im.setTexture(OUT, 0);
      this.leaving.push(ic);
    } else ic.im.destroy();
  }

  /** 每帧（镜头定了以后）：这一帧有哪些地方在预警；图标跟着走，没了的播缩回去 */
  update(dt: number, areas: WarnArea[]): void {
    const W = FORGE.warn.icon;
    const s = PIXEL.scale;
    this.t += dt;
    this.areas = areas;
    const live = new Set<object>(areas.map((a) => a.id));
    for (const [id, list] of this.icons) {
      if (live.has(id)) continue;
      for (const ic of list) this.retire(ic);
      this.icons.delete(id);
    }
    const art = this.art;
    const pop = this.sheet(POP);
    const pulse = this.sheet(PULSE);
    // 高频抖：每 1/jitterHz 秒换一个随机偏移（整格），各抖各的
    const step = Math.floor(this.t * W.jitterHz);
    const rnd = (a: number, b: number) => {
      const v = Math.sin(a * 127.1 + b * 311.7 + step * 74.7) * 43758.5453;
      return v - Math.floor(v);
    };
    for (const a of areas) {
      let list = this.icons.get(a.id);
      if (!list) {
        list = [];
        this.icons.set(a.id, list);
      }
      while (list.length < a.icons.length) list.push(this.make());
      while (list.length > a.icons.length) {
        const ic = list.pop();
        if (ic) this.retire(ic);
      }
      const amp = Math.round(W.jitter[0] + (W.jitter[1] - W.jitter[0]) * a.k);
      a.icons.forEach(([x, y, lift], i) => {
        const ic = list[i];
        const age = this.t - ic.born;
        const popping = art && age < pop.n / pop.fps;
        if (art) {
          if (popping) ic.im.setTexture(POP, Math.min(pop.n - 1, Math.floor(age * pop.fps)));
          else ic.im.setTexture(PULSE, Math.floor((age - pop.n / pop.fps) * pulse.fps) % pulse.n);
        }
        // 弹出来那几帧不浮不抖，之后上下浮 + 高频抖
        const bob = popping ? 0 : Math.round((Math.sin(this.t * W.bobHz * Math.PI * 2 + i) * W.bob) / s) * s;
        const jx = popping ? 0 : Math.round((rnd(i, 1) * 2 - 1) * amp) * s;
        const jy = popping ? 0 : Math.round((rnd(i, 2) * 2 - 1) * amp) * s;
        ic.im.setPosition(snap(x) + jx, snap(y - (lift ?? W.lift)) + bob + jy);
      });
    }
    const out = this.sheet(OUT);
    for (let i = this.leaving.length - 1; i >= 0; i--) {
      const ic = this.leaving[i];
      const f = Math.floor((this.t - ic.born) * out.fps);
      if (f >= out.n) {
        ic.im.destroy();
        this.leaving.splice(i, 1);
      } else ic.im.setFrame(f);
    }
  }

  /** 特效层（光照图上面，每帧清过）：整块受影响区域的框和一明一暗的底 */
  drawAreas(g: Phaser.GameObjects.Graphics): void {
    const A = FORGE.warn.area;
    const s = PIXEL.scale;
    const step = Math.floor(this.t * FORGE.warn.icon.jitterHz);
    for (const a of this.areas) {
      const { x0, y0, x1, y1 } = a.area;
      const hz = A.pulseHz[0] + (A.pulseHz[1] - A.pulseHz[0]) * a.k;
      const on = Math.sin(this.t * hz * Math.PI * 2) > 0;
      if (a.circle) {
        // 圆：一层一明一暗的洋红 + 黑边洋红实线圈（跟着抖）
        const { x, y, r } = a.circle;
        const j = (step % 2 === 0 ? 1 : -1) * Math.round(A.jitter * (0.5 + a.k)) * s;
        g.fillStyle(COLORS.danger, on ? A.fill[1] : A.fill[0]).fillCircle(snap(x), snap(y), r);
        g.lineStyle(A.border + 2 * s, 0x000000, 1).strokeCircle(snap(x) + j, snap(y), r);
        g.lineStyle(A.border, COLORS.danger, 1).strokeCircle(snap(x) + j, snap(y), r);
        continue;
      }
      g.fillStyle(COLORS.danger, on ? A.fill[1] : A.fill[0]).fillRect(snap(x0), snap(y0), snap(x1 - x0), snap(y1 - y0));
      // 框跟着抖（整格）
      const j = (step % 2 === 0 ? 1 : -1) * Math.round(A.jitter * (0.5 + a.k)) * s;
      const b = A.border;
      g.fillStyle(0x000000, 1);
      g.fillRect(snap(x0) + j - s, snap(y0) - s, snap(x1 - x0) + 2 * s, b + 2 * s);
      g.fillRect(snap(x0) + j - s, snap(y1) - b - s, snap(x1 - x0) + 2 * s, b + 2 * s);
      g.fillRect(snap(x0) + j - s, snap(y0) - s, b + 2 * s, snap(y1 - y0) + 2 * s);
      g.fillRect(snap(x1) + j - b - s, snap(y0) - s, b + 2 * s, snap(y1 - y0) + 2 * s);
      g.fillStyle(COLORS.danger, 1);
      g.fillRect(snap(x0) + j, snap(y0), snap(x1 - x0), b);
      g.fillRect(snap(x0) + j, snap(y1) - b, snap(x1 - x0), b);
      g.fillRect(snap(x0) + j, snap(y0), b, snap(y1 - y0));
      g.fillRect(snap(x1) + j - b, snap(y0), b, snap(y1 - y0));
    }
  }

  destroy(): void {
    for (const list of this.icons.values()) for (const ic of list) ic.im.destroy();
    for (const ic of this.leaving) ic.im.destroy();
    this.icons.clear();
    this.leaving.length = 0;
  }
}

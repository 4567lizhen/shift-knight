import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { COLORS } from '../data/placeholders';
import { PIXEL } from '../data/pixel';
import { ART } from './assets';
import { snap } from './lighting';

/** 感叹号正式图的编号（美术会话在 PixelLab 上出；没到时画占位） */
const ART_ID = 'forge_px_warn';
const PLACEHOLDER = 'forge_warn__placeholder';

/** 一处要出事的地方：area = 会被波及的整块（世界坐标），icons = 感叹号插在哪几点（地上的点，图浮在它上面），k = 预警走了几成（0–1） */
export interface WarnArea {
  id: object;
  k: number;
  area: { x0: number; y0: number; x1: number; y1: number };
  /** [x, y] 或 [x, y, 浮多高]（不写 = FORGE.warn.icon.lift） */
  icons: readonly (readonly [number, number, number?])[];
}

/**
 * 锻造室的危险提示（2026-11-29 Jacky：落铁柱、地板往下沉「一定一定要给会被影响到区域一个很明显的……粉色感叹号的一个提示，
 * 并且高频的震动提示玩家这个地方要发生一些不好的事情，让玩家去远离」「往上放一放……做出来动感」）：
 * - 感叹号：浮在出事的地方上面，上下轻轻弹，同时高频抖（越到最后抖得越凶），刚出来时一下放大再缩回，最后一段一闪一闪。
 * - 整块受影响的区域：一圈洋红实线框（跟着抖）+ 框里一层一明一暗的洋红（越到最后闪得越快）。
 * 都画在光照图上面（特效层），再暗的地方也看得清。数在 FORGE.warn，都是假设
 */
export class ForgeWarnings {
  private readonly icons = new Map<object, Phaser.GameObjects.Image[]>();
  private readonly born = new Map<object, number>();
  private areas: WarnArea[] = [];
  private t = 0;

  constructor(private readonly scene: Phaser.Scene) {}

  private texKey(): string {
    if (this.scene.textures.exists(ART_ID)) return ART_ID;
    if (!this.scene.textures.exists(PLACEHOLDER)) this.makePlaceholder();
    return PLACEHOLDER;
  }

  /**
   * 占位（美术像素 20×28）：洋红的牌子、下面一个尖朝下指着出事的地方，白色感叹号，1 格黑边。正式图到了就不用
   */
  private makePlaceholder(): void {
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
    if (!tex) return;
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
  }

  /** 每帧（镜头定了以后）：这一帧有哪些地方在预警；感叹号跟着走，没了的收掉 */
  update(dt: number, areas: WarnArea[]): void {
    const W = FORGE.warn;
    const s = PIXEL.scale;
    this.t += dt;
    this.areas = areas;
    const live = new Set<object>(areas.map((a) => a.id));
    for (const [id, list] of this.icons) {
      if (live.has(id)) continue;
      for (const im of list) im.destroy();
      this.icons.delete(id);
      this.born.delete(id);
    }
    const key = this.texKey();
    const frames = (ART.get(ART_ID) as { frames?: number } | undefined)?.frames ?? 1;
    // 高频抖：每 1/jitterHz 秒换一个随机偏移（整格），所有感叹号各抖各的
    const step = Math.floor(this.t * W.icon.jitterHz);
    const rnd = (a: number, b: number) => {
      const v = Math.sin(a * 127.1 + b * 311.7 + step * 74.7) * 43758.5453;
      return v - Math.floor(v);
    };
    for (const a of areas) {
      let list = this.icons.get(a.id);
      if (!list) {
        list = [];
        this.icons.set(a.id, list);
        this.born.set(a.id, this.t);
      }
      while (list.length < a.icons.length) list.push(this.scene.add.image(0, 0, key).setOrigin(0.5, 1).setDepth(W.icon.depth));
      while (list.length > a.icons.length) list.pop()?.destroy();
      const age = this.t - (this.born.get(a.id) ?? this.t);
      // 刚出来：一下放大再缩回（按 0.5 倍一档，像素不糊）
      const pop = age < W.icon.popSec * 0.5 ? 1.5 : age < W.icon.popSec ? 1.25 : 1;
      const amp = Math.round(W.icon.jitter[0] + (W.icon.jitter[1] - W.icon.jitter[0]) * a.k);
      const flash = a.k > W.icon.flashFrom && Math.floor(this.t * W.icon.flashHz) % 2 === 0;
      a.icons.forEach(([x, y, lift], i) => {
        const im = list[i];
        const bob = Math.round((Math.sin(this.t * W.icon.bobHz * Math.PI * 2 + i) * W.icon.bob) / s) * s;
        const jx = Math.round((rnd(i, 1) * 2 - 1) * amp) * s;
        const jy = Math.round((rnd(i, 2) * 2 - 1) * amp) * s;
        im.setTexture(key, frames > 1 ? Math.floor(this.t * 10) % frames : 0)
          .setScale(s * pop)
          .setPosition(snap(x) + jx, snap(y - (lift ?? W.icon.lift)) + (lift === 0 ? 0 : bob) + jy)
          .setVisible(true);
        if (flash) im.setTintFill(0xffffff);
        else im.clearTint();
      });
    }
  }

  /** 特效层（光照图上面，每帧清过）：整块受影响区域的框和一明一暗的底 */
  drawAreas(g: Phaser.GameObjects.Graphics): void {
    const W = FORGE.warn;
    const s = PIXEL.scale;
    const step = Math.floor(this.t * W.icon.jitterHz);
    for (const a of this.areas) {
      const { x0, y0, x1, y1 } = a.area;
      const hz = W.area.pulseHz[0] + (W.area.pulseHz[1] - W.area.pulseHz[0]) * a.k;
      const on = Math.sin(this.t * hz * Math.PI * 2) > 0;
      g.fillStyle(COLORS.danger, on ? W.area.fill[1] : W.area.fill[0]).fillRect(snap(x0), snap(y0), snap(x1 - x0), snap(y1 - y0));
      // 框跟着抖（整格）
      const j = (step % 2 === 0 ? 1 : -1) * Math.round(W.area.jitter * (0.5 + a.k)) * s;
      const b = W.area.border;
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
    for (const list of this.icons.values()) for (const im of list) im.destroy();
    this.icons.clear();
  }
}

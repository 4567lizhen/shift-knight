import Phaser from 'phaser';
import { BLOOD, type BloodKind } from '../data/feel';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { BladeBlood } from '../rules/bladeBlood';
import { bloodTones } from '../rules/blood';

/** 剑上的血有哪几种（下标 = BladeBlood 里的 kind） */
const KINDS: readonly BloodKind[] = ['red', 'goblin', 'oil', 'venom'];

/**
 * 档位表那把剑上的血（规则在 rules/bladeBlood.ts，数在 UI.gauge.blood）：盖在剑身那张图上面的一层格子，剑的图不动。
 * 2026-11-29 Jacky：「随着这个角色连杀数不断变多……那个剑上，能不能就是越来越积累越来越多的血渍……在不影响我们目前素材的情况下去做」。
 * - 只落在剑身上：读剑那几张图（每档一帧 + 换挡过渡）每一帧的像素，不透明、又不是黑描边的才沾血；所有帧并起来 = 血能落的范围；
 * - 画的时候只画「现在显示的这一帧」有图的地方：短剑变长剑、剑变成炮，血跟着留在还有铁的地方；
 * - 跟着剑身走（开炮往后一坐也跟着）。建这个对象的那一刻决定它在第几层：紧跟在剑身后面建，就在剑身上面、后建的东西下面。
 * 读不到像素（图还没到）就什么都不做。
 */
export class GaugeBlood {
  private readonly g: Phaser.GameObjects.Graphics;
  private blood: BladeBlood | null = null;
  private w = 0;
  private h = 0;
  /** 每张图每一帧的形状（现用现算，存着） */
  private readonly shapes = new Map<string, Uint8Array>();
  private readonly pixels = new Map<string, { data: Uint8ClampedArray; width: number } | null>();
  private readonly colors: number[][] = KINDS.map((k) => {
    const P = BLOOD.palettes[k];
    return P.tones ? [...P.tones] : bloodTones(P.base);
  });

  /**
   * blade = 剑身那张图（位置、现在显示哪一帧都跟它）；textures = 剑身会用到的所有图（编号）；
   * keepClear = 不许沾血的小块（剑身帧里的美术像素 [x, y, w, h]：档位小灯的灯座，盖住了就看不清档位）
   */
  constructor(private readonly scene: Phaser.Scene, private readonly blade: Phaser.GameObjects.Image, textures: readonly string[], private readonly keepClear: readonly (readonly [number, number, number, number])[] = []) {
    this.g = scene.add.graphics();
    const f0 = blade.frame;
    this.w = f0.cutWidth;
    this.h = f0.cutHeight;
    const union = new Uint8Array(this.w * this.h);
    let any = false;
    for (const id of textures) {
      if (!scene.textures.exists(id)) continue;
      const tex = scene.textures.get(id);
      const n = Math.max(1, tex.frameTotal - 1);
      for (let f = 0; f < n; f++) {
        const m = this.shape(id, tex.get(f));
        if (!m) continue;
        any = true;
        for (let i = 0; i < m.length; i++) if (m[i]) union[i] = 1;
      }
    }
    if (any) this.blood = new BladeBlood(union, this.w, this.h, UI.gauge.blood);
  }

  /** 这一帧图里哪些格子能沾血 / 该画血：不透明、不是黑描边、不在 keepClear 里 */
  private shape(id: string, fr: Phaser.Textures.Frame): Uint8Array | null {
    const key = `${id}:${fr.name}`;
    const hit = this.shapes.get(key);
    if (hit) return hit;
    if (fr.cutWidth !== this.w || fr.cutHeight !== this.h) return null;
    const px = this.read(id);
    if (!px) return null;
    const B = UI.gauge.blood;
    const m = new Uint8Array(this.w * this.h);
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) {
        const o = ((fr.cutY + y) * px.width + fr.cutX + x) * 4;
        const lum = px.data[o] * 0.299 + px.data[o + 1] * 0.587 + px.data[o + 2] * 0.114;
        if (px.data[o + 3] > 128 && lum > B.outlineLum) m[y * this.w + x] = 1;
      }
    }
    for (const [kx, ky, kw, kh] of this.keepClear) {
      for (let y = Math.max(0, ky); y < Math.min(this.h, ky + kh); y++) for (let x = Math.max(0, kx); x < Math.min(this.w, kx + kw); x++) m[y * this.w + x] = 0;
    }
    this.shapes.set(key, m);
    return m;
  }

  /** 整张图的像素（每张图只读一次）；读不到 = null */
  private read(id: string): { data: Uint8ClampedArray; width: number } | null {
    if (this.pixels.has(id)) return this.pixels.get(id) ?? null;
    let out: { data: Uint8ClampedArray; width: number } | null = null;
    try {
      const src = this.scene.textures.get(id).getSourceImage() as HTMLImageElement | HTMLCanvasElement;
      const c = document.createElement('canvas');
      c.width = src.width;
      c.height = src.height;
      const ctx = c.getContext('2d', { willReadFrequently: true });
      if (ctx) {
        ctx.drawImage(src, 0, 0);
        out = { data: ctx.getImageData(0, 0, c.width, c.height).data, width: c.width };
      }
    } catch {
      out = null;
    }
    this.pixels.set(id, out);
    return out;
  }

  /** 沾了血的面积占剑身多少（调试、测试看） */
  get frac(): number {
    return this.blood?.frac ?? 0;
  }

  /** 每帧：combo = 现在的连杀数（不给 = 0），kind = 最近杀的那只流什么血，rand = 0–1 随机数 */
  update(dt: number, combo: number | undefined, kind: BloodKind | undefined, rand: () => number): void {
    const blood = this.blood;
    if (!blood) return;
    blood.update(dt, combo ?? 0, Math.max(0, KINDS.indexOf(kind ?? 'red')), rand);
    const g = this.g;
    g.clear();
    if (blood.frac <= 0 || !this.blade.visible) return;
    const show = this.shape(this.blade.texture.key, this.blade.frame);
    if (!show) return;
    const s = PIXEL.scale;
    const x0 = this.blade.x;
    const y0 = this.blade.y;
    // 按颜色分好再画（一种颜色只换一次笔）
    const buckets: number[][] = [];
    blood.each((x, y, k, tone) => {
      (buckets[k * 3 + tone] ??= []).push(x, y);
    }, show);
    buckets.forEach((list, k) => {
      if (!list) return;
      g.fillStyle(this.colors[Math.floor(k / 3)][k % 3], 1);
      for (let i = 0; i < list.length; i += 2) g.fillRect(x0 + list[i] * s, y0 + list[i + 1] * s, s, s);
    });
  }
}

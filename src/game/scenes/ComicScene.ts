import Phaser from 'phaser';
import { COMICS } from '../../data/levels';
import { PIXEL } from '../../data/pixel';
import { UI } from '../../data/hud';
import { ART, loadLazy } from '../assets';
import { updateProgress } from '../progress';
import { AudioBus } from '../audioBus';
import { dot } from '../pixelDraw';

/** 播完（或跳过）以后去哪：换到另一个场景，或者调一个函数（结算前播的那种，盖在游戏上面） */
export interface ComicData {
  group: number;
  next?: { scene: string; data?: object };
  onDone?: () => void;
}

type Pt = [number, number];

/** 一页：图的编号、各格的框（页面像素，四个角顺时针，数组顺序 = 亮起的顺序） */
interface ComicPage {
  key: string;
  panels: Pt[][];
}

/** manifest 里这一组的整页（comic_page_<组>_<页>，按页号排）；没有就空 */
function pagesOf(group: number): ComicPage[] {
  const out: { page: number; p: ComicPage }[] = [];
  const prefix = `${COMICS.pagePrefix}${group}_`;
  for (const a of ART.values()) {
    if (!a.id.startsWith(prefix)) continue;
    const raw = a as unknown as { page?: number; panels?: { poly?: Pt[] }[] };
    const panels = (raw.panels ?? []).map((q) => q.poly ?? []).filter((poly) => poly.length >= 3);
    out.push({ page: raw.page ?? Number(a.id.slice(prefix.length)), p: { key: a.id, panels } });
  }
  return out.sort((a, b) => a.page - b.page).map((o) => o.p);
}

/**
 * 漫画播放（2026-11-27 Jacky：「游戏在开始以及每个地图通关普通模式的时候播放四格漫画形式的剧情」；
 * 2026-11-28 改版：一屏一整页，每页 3–5 格大小不一，画面里没有字——Jacky：「不加，纯画面」）。
 * - 整页模式（manifest 有 comic_page_<组>_<页>）：翻到一页时纸面先空着，一格一格亮出来（按 manifest panels 的顺序）；
 *   点一下 / 空格 / 回车 / 手柄 A 亮下一格，这页亮完再点翻下一页（黑一下），最后一页亮完再点结束。
 * - 旧的单格模式（只有 comic_<组>_<格>）：一格一屏，点一下换下一格。新的整页没到的组照旧用它。
 * Esc / 手柄 B 跳过整组，按住空格（COMICS.skipHoldSec 秒）也跳过。图开机不加载、到这里才加载；一张都没有就直接跳过。
 * 底下一排小点是第几页（单格模式是第几格，不写字）。看过的组记进存档。
 */
export class ComicScene extends Phaser.Scene {
  private data_!: ComicData;
  /** 整页模式的页；单格模式时为空 */
  private pages: ComicPage[] = [];
  /** 单格模式的图 */
  private keys: string[] = [];
  private i = -1;
  /** 整页模式：这一页亮到第几格（-1 = 还一格没亮） */
  private panel = -1;
  private img: Phaser.GameObjects.Image | null = null;
  /** 整页模式：每一格上面盖一块纸色（没亮的格子是空白的纸），亮的时候淡掉 */
  private covers: { g: Phaser.GameObjects.Graphics; t: number }[] = [];
  private dots!: Phaser.GameObjects.Graphics;
  private fade!: Phaser.GameObjects.Rectangle;
  private fadeT = 0;
  private panelT = 0;
  private holdT = 0;
  private done = false;
  private audio!: AudioBus;
  private padPrev = { a: false, b: false };

  constructor() {
    super('comic');
  }

  create(data: ComicData): void {
    this.data_ = data;
    this.done = false;
    this.i = -1;
    this.panel = -1;
    this.holdT = 0;
    this.img = null;
    this.covers = [];
    this.audio = new AudioBus(this);
    const { width, height } = this.scale;
    this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0).setInteractive().on('pointerdown', () => this.next());
    this.dots = this.add.graphics().setDepth(5);
    this.fade = this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0).setDepth(10);
    // 记成看过（开场那组只在第一次自动放）
    updateProgress((p) => {
      if (!p.comics.includes(data.group)) p.comics.push(data.group);
    });
    const pages = pagesOf(data.group);
    const old = Array.from({ length: COMICS.panels }, (_, k) => `comic_${data.group}_${k + 1}`);
    const want = pages.length > 0 ? pages.map((p) => p.key) : old;
    loadLazy(this, want, () => {
      this.pages = pages.filter((p) => this.textures.exists(p.key));
      this.keys = this.pages.length > 0 ? [] : old.filter((k) => this.textures.exists(k));
      for (const k of this.pages.length > 0 ? this.pages.map((p) => p.key) : this.keys) this.textures.get(k).setFilter(Phaser.Textures.FilterMode.LINEAR);
      if (this.pages.length === 0 && this.keys.length === 0) this.finish();
      else this.next();
    });
    const kb = this.input.keyboard!;
    kb.on('keydown-SPACE', () => this.next());
    kb.on('keydown-ENTER', () => this.next());
    kb.on('keydown-ESC', () => this.finish());
  }

  override update(_t: number, deltaMs: number): void {
    const dt = Math.min(deltaMs / 1000, 0.1);
    // 换页 / 换格：黑一下再亮
    this.fadeT = Math.max(0, this.fadeT - dt);
    this.fade.setAlpha(this.done ? 1 : this.fadeT / COMICS.fadeSec);
    // 整页模式：正在亮的格子，盖着的纸淡掉
    this.panelT = Math.max(0, this.panelT - dt);
    for (const c of this.covers) {
      if (c.t <= 0) continue;
      c.t = Math.max(0, c.t - dt);
      c.g.setAlpha(c.t / COMICS.panelFadeSec);
    }
    // 按住空格跳过整组
    const space = this.input.keyboard?.checkDown(this.input.keyboard.addKey('SPACE'), 0) ?? false;
    this.holdT = space ? this.holdT + dt : 0;
    if (this.holdT >= COMICS.skipHoldSec) this.finish();
    const pad = this.input.gamepad?.pad1;
    if (pad) {
      if (pad.A && !this.padPrev.a) this.next();
      if (pad.B && !this.padPrev.b) this.finish();
      this.padPrev = { a: pad.A, b: pad.B };
    }
    this.drawDots();
  }

  /** 往下走一步：整页模式亮下一格（这页亮完就翻页），单格模式换下一格；最后再翻就结束 */
  private next(): void {
    if (this.done) return;
    if (this.pages.length > 0) {
      this.nextPanel();
      return;
    }
    if (this.keys.length === 0) return;
    if (this.i >= 0 && this.fadeT > COMICS.fadeSec * 0.5) return;
    this.i++;
    if (this.i >= this.keys.length) {
      this.finish();
      return;
    }
    const { width, height } = this.scale;
    const key = this.keys[this.i];
    this.img?.destroy();
    const src = this.textures.get(key).getSourceImage();
    // 铺满 16:9（3:2 的图上下各裁一点）
    const k = Math.max(width / src.width, height / src.height);
    this.img = this.add.image(width / 2, height / 2, key).setScale(k).setDepth(1);
    this.fadeT = COMICS.fadeSec;
    if (this.i > 0) this.pageSfx();
  }

  private nextPanel(): void {
    // 翻页的黑还没退一半、上一格还没亮一半：先不理（连点不会跳格）
    if (this.i >= 0 && this.fadeT > COMICS.fadeSec * 0.5) return;
    if (this.panelT > COMICS.panelFadeSec * 0.5) return;
    const page = this.i >= 0 ? this.pages[this.i] : null;
    if (page && this.panel + 1 < page.panels.length) {
      this.panel++;
      const c = this.covers[this.panel];
      if (c) c.t = COMICS.panelFadeSec;
      this.panelT = COMICS.panelFadeSec;
      return;
    }
    // 这页亮完了（或者还没开始）：翻下一页
    this.i++;
    if (this.i >= this.pages.length) {
      this.finish();
      return;
    }
    this.showPage(this.pages[this.i]);
    if (this.i > 0) this.pageSfx();
  }

  /** 摆一整页：图按屏幕等比缩放、居中；每一格盖一块纸色（往外多盖 COMICS.coverPad 页面像素，连黑框一起盖住），第一格马上开始亮 */
  private showPage(p: ComicPage): void {
    const { width, height } = this.scale;
    this.img?.destroy();
    for (const c of this.covers) c.g.destroy();
    this.covers = [];
    const src = this.textures.get(p.key).getSourceImage();
    const k = Math.min(width / src.width, height / src.height);
    const ox = (width - src.width * k) / 2;
    const oy = (height - src.height * k) / 2;
    this.img = this.add.image(width / 2, height / 2, p.key).setScale(k).setDepth(1);
    const paper = this.paperColor(p.key);
    const pad = COMICS.coverPad;
    for (const poly of p.panels) {
      const cx = poly.reduce((n, q) => n + q[0], 0) / poly.length;
      const cy = poly.reduce((n, q) => n + q[1], 0) / poly.length;
      const pts = poly.map(([x, y]) => new Phaser.Math.Vector2(ox + (x + Math.sign(x - cx) * pad) * k, oy + (y + Math.sign(y - cy) * pad) * k));
      const g = this.add.graphics().setDepth(2);
      g.fillStyle(paper, 1).fillPoints(pts, true);
      this.covers.push({ g, t: 0 });
    }
    this.panel = -1;
    this.fadeT = COMICS.fadeSec;
    // 第一格跟着翻页一起亮
    this.panel = 0;
    if (this.covers[0]) this.covers[0].t = COMICS.panelFadeSec;
    this.panelT = COMICS.panelFadeSec;
  }

  /** 纸的颜色：取这页左上角页边上的一点 */
  private paperColor(key: string): number {
    const c = this.textures.getPixel(COMICS.paperAt[0], COMICS.paperAt[1], key);
    return c ? Phaser.Display.Color.GetColor(c.red, c.green, c.blue) : COMICS.paperFallback;
  }

  private pageSfx(): void {
    if (this.audio.has('sfx_comic_page')) this.audio.sfx('sfx_comic_page', { volume: 0.8 });
    else this.audio.sfx('sfx_ui_move', { volume: 0.6 });
  }

  /** 底下一排小点：整页模式是第几页，单格模式是第几格；放过的亮、现在这个最亮 */
  private drawDots(): void {
    const g = this.dots.clear();
    const n = this.pages.length > 0 ? this.pages.length : this.keys.length;
    if (n <= 1 || this.i < 0) return;
    const s = PIXEL.scale;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const gap = 8;
    const x0 = Math.round(W / 2 - ((n - 1) * gap) / 2);
    const y = H - (this.pages.length > 0 ? COMICS.pageDotsBottom : 10);
    for (let k = 0; k < n; k++) {
      const c = k === this.i ? UI.accent : k < this.i ? 0xc8a070 : 0x5a5048;
      // 黑边 + 3×3 的点
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) if (Math.abs(dx) === 2 || Math.abs(dy) === 2) dot(g, x0 + k * gap + dx, y + dy, 0x000000);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) dot(g, x0 + k * gap + dx, y + dy, c);
    }
  }

  private finish(): void {
    if (this.done) return;
    this.done = true;
    const d = this.data_;
    this.time.delayedCall(60, () => {
      if (d.onDone) {
        this.scene.stop();
        d.onDone();
      } else if (d.next) {
        this.scene.start(d.next.scene, d.next.data);
      } else {
        this.scene.stop();
      }
    });
  }
}

/** 这一组漫画要不要放：漫画开着（COMICS.enabled），而且 manifest 里登记过整页（或者旧的单格至少一格） */
export function comicReady(group: number): boolean {
  if (!COMICS.enabled) return false;
  if (pagesOf(group).length > 0) return true;
  for (let k = 1; k <= COMICS.panels; k++) if (ART.has(`comic_${group}_${k}`)) return true;
  return false;
}

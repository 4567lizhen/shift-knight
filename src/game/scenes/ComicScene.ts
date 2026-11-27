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

/**
 * 四格漫画播放（2026-11-27 Jacky：「游戏在开始以及每个地图通关普通模式的时候播放四格漫画形式的剧情」）。
 * 一格一格放：点一下 / 空格 / 回车 / 手柄 A 翻下一格，Esc / 手柄 B 跳过整组，按住空格（COMICS.skipHoldSec 秒）也跳过；换格时黑一下。
 * 图是 comic_<组>_<格>（美术会话出，1536×1024，不是像素画，平滑缩放），开机不加载、到这里才加载；一张都没有就直接跳过。
 * 底下一排小点是第几格（不写字）。看过的组记进存档。
 */
export class ComicScene extends Phaser.Scene {
  private data_!: ComicData;
  private keys: string[] = [];
  private i = -1;
  private img: Phaser.GameObjects.Image | null = null;
  private dots!: Phaser.GameObjects.Graphics;
  private fade!: Phaser.GameObjects.Rectangle;
  private fadeT = 0;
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
    this.holdT = 0;
    this.img = null;
    this.audio = new AudioBus(this);
    const { width, height } = this.scale;
    this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0).setInteractive().on('pointerdown', () => this.next());
    this.dots = this.add.graphics().setDepth(5);
    this.fade = this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0).setDepth(10);
    const all = Array.from({ length: COMICS.panels }, (_, k) => `comic_${data.group}_${k + 1}`);
    // 记成看过（开场那组只在第一次自动放）
    updateProgress((p) => {
      if (!p.comics.includes(data.group)) p.comics.push(data.group);
    });
    loadLazy(this, all, () => {
      this.keys = all.filter((k) => this.textures.exists(k));
      for (const k of this.keys) this.textures.get(k).setFilter(Phaser.Textures.FilterMode.LINEAR);
      if (this.keys.length === 0) this.finish();
      else this.next();
    });
    const kb = this.input.keyboard!;
    kb.on('keydown-SPACE', () => this.next());
    kb.on('keydown-ENTER', () => this.next());
    kb.on('keydown-ESC', () => this.finish());
  }

  override update(_t: number, deltaMs: number): void {
    const dt = Math.min(deltaMs / 1000, 0.1);
    // 换格：黑一下再亮
    this.fadeT = Math.max(0, this.fadeT - dt);
    this.fade.setAlpha(this.done ? 1 : this.fadeT / COMICS.fadeSec);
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

  /** 翻下一格；最后一格再翻就结束 */
  private next(): void {
    if (this.done || this.keys.length === 0) return;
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
    if (this.i > 0) {
      if (this.audio.has('sfx_comic_page')) this.audio.sfx('sfx_comic_page', { volume: 0.8 });
      else this.audio.sfx('sfx_ui_move', { volume: 0.6 });
    }
  }

  /** 底下一排小点：放过的亮、这一格最亮 */
  private drawDots(): void {
    const g = this.dots.clear();
    if (this.keys.length <= 1 || this.i < 0) return;
    const s = PIXEL.scale;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const gap = 8;
    const x0 = Math.round(W / 2 - ((this.keys.length - 1) * gap) / 2);
    const y = H - 10;
    this.keys.forEach((_, k) => {
      const c = k === this.i ? UI.accent : k < this.i ? 0xc8a070 : 0x5a5048;
      // 黑边 + 3×3 的点
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) if (Math.abs(dx) === 2 || Math.abs(dy) === 2) dot(g, x0 + k * gap + dx, y + dy, 0x000000);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) dot(g, x0 + k * gap + dx, y + dy, c);
    });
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

/** 这一组漫画有没有图（manifest 里登记过至少一格） */
export function comicReady(group: number): boolean {
  for (let k = 1; k <= COMICS.panels; k++) if (ART.has(`comic_${group}_${k}`)) return true;
  return false;
}

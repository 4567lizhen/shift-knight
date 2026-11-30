import Phaser from 'phaser';
import { LOADING } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { LiquidFill } from './liquidFill';
import { PxText } from './pixelFont';

/**
 * 开机加载画面（2026-11-30 Jacky：「制作加载界面，直接显示用户的下载进度，并且在进度条上播放我们骑士的动画」；数在 LOADING）。
 * 屏幕正中一根黄铜框的进度条，玻璃窗里灌的是火（血条那套液体画法换成火的颜色）；骑士踩在进度条上，
 * 用正式的滑行循环跟着火的前沿往右滑；下面一行写「已下载 / 一共 MB」。
 * 下载完、声音还在解码的那一小段，下面那行换成「PREPARING SOUND」。全部按美术像素一格格画
 */
export class LoadingScreen {
  /** 框（按美术像素画、整张放大）和火（液体画法自己按美术像素落格，不放大）分两张 */
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly fillG: Phaser.GameObjects.Graphics;
  private readonly fill: LiquidFill;
  private readonly info: PxText;
  private readonly knight: Phaser.GameObjects.Sprite | null;
  /** 进度条玻璃窗：左、上、宽、高（美术像素） */
  private readonly win: [number, number, number, number];
  private frac = 0;
  private stage: 'download' | 'sound' = 'download';
  private bytes: { loaded: number; total: number } | null = null;

  constructor(scene: Phaser.Scene) {
    const L = LOADING;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const cx = Math.round(width / s / 2);
    const cy = Math.round(height / s / 2);
    this.win = [cx - Math.round(L.bar.w / 2), cy + L.bar.dy, L.bar.w, L.bar.h];
    this.g = scene.add.graphics().setScale(s);
    this.fillG = scene.add.graphics();
    this.fill = new LiquidFill({ liquid: L.fire, ghost: { color: L.fire.hi, delay: 0, drainPerSec: 1 }, specks: L.specks, riseRate: L.riseRate });
    this.fill.place(...this.win);
    new PxText(scene, width / 2, (cy + L.titleDy) * s, 'LOADING', { size: 2, color: L.text, origin: [0.5, 0.5], edge: true });
    this.info = new PxText(scene, width / 2, (this.win[1] + this.win[3] + L.infoDy) * s, '', { size: 1, color: L.subText, origin: [0.5, 0.5], edge: true });
    // 骑士：开机时单独先加载的那张滑行图（LOADING.knightKey），没加载到就不画
    if (scene.textures.exists(L.knightKey)) {
      const key = `${L.knightKey}:run`;
      if (!scene.anims.exists(key)) {
        scene.anims.create({ key, frames: scene.anims.generateFrameNumbers(L.knightKey, { start: 0, end: L.knightFrames - 1 }), frameRate: L.knightFps, repeat: -1 });
      }
      this.knight = scene.add.sprite(0, 0, L.knightKey).setOrigin(0.5, L.knightFeet).setScale(s).play(key);
    } else {
      this.knight = null;
    }
  }

  /** 下载进度：frac 0..1；bytes = 已下载 / 一共（字节），不知道总量（开发服务器）时给 null，只显示百分比 */
  setDownload(frac: number, bytes: { loaded: number; total: number } | null): void {
    this.stage = 'download';
    this.frac = Phaser.Math.Clamp(frac, 0, 1);
    this.bytes = bytes;
  }

  /** 下载完了，声音在解码 */
  setSound(): void {
    this.stage = 'sound';
    this.frac = 1;
  }

  update(dt: number): void {
    const L = LOADING;
    const s = PIXEL.scale;
    this.fill.update(dt, this.frac);
    const [x, y, w, h] = this.win;
    const g = this.g.clear();
    // 黑边 → 黄铜框（上亮下暗）→ 玻璃窗的暗底，按美术像素一格格
    const R = L.rim;
    g.fillStyle(0x000000, 1).fillRect(x - R - 1, y - R - 1, w + 2 * R + 2, h + 2 * R + 2);
    g.fillStyle(L.rimDark, 1).fillRect(x - R, y - R, w + 2 * R, h + 2 * R);
    g.fillStyle(L.rimColor, 1).fillRect(x - R, y - R, w + 2 * R, h + 2 * R - 1);
    g.fillStyle(L.rimHi, 1).fillRect(x - R, y - R, w + 2 * R, 1);
    g.fillStyle(0x000000, 1).fillRect(x - 1, y - 1, w + 2, h + 2);
    g.fillStyle(L.glass, 1).fillRect(x, y, w, h);
    // 两头各一颗铆钉
    for (const rx of [x - R + 1, x + w + R - 2]) g.fillStyle(L.rimDark, 1).fillRect(rx, y + Math.floor(h / 2) - 1, 1, 2);
    this.fill.draw(this.fillG.clear());
    // 骑士踩在进度条上，脚落在框顶，跟着火的前沿走
    const front = x + Math.round(this.fill.level * w);
    if (this.knight) this.knight.setPosition(front * s, (y - R - 1) * s);
    if (this.stage === 'sound') {
      this.info.set('PREPARING SOUND');
    } else if (this.bytes && this.bytes.total > 0) {
      const mb = (b: number): string => (b / 1e6).toFixed(1);
      this.info.set(`${mb(this.bytes.loaded)} / ${mb(this.bytes.total)} MB   ${Math.floor(this.frac * 100)}%`);
    } else {
      this.info.set(`${Math.floor(this.frac * 100)}%`);
    }
  }
}

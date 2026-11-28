import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import type { PxText } from './pixelFont';

/** 滚动条长什么样（数在 src/data/levels.ts 的 LEVEL_UI.scrollBar），美术像素 */
export interface ScrollLook {
  /** 滚动条多宽、离字多远 */
  bar: number;
  gap: number;
  track: number;
  trackAlpha: number;
  thumb: number;
  thumbHot: number;
  /** 滑块最短多长 */
  minThumb: number;
  /** 滚轮一格 / 方向键一下滚多少 */
  step: number;
}

/**
 * 能滚的文字框（2026-11-28 Jacky：关卡选择「很多文字都超出了自己的文本框……文本框对文字遮挡，文字超出文本框的部分会被这自然挡住，
 * 不会落在屏幕上。然后加一个就是滚动条，玩家可以在有限的空间内滚动来查看这个地图或者怪物的信息」）。
 * 字要用 PxText 的 clip 建（框外不画）。放不下时：换行宽度让出滚动条的位置，框右边一根滚动条（轨道 + 滑块），
 * 指针在框上滚轮、拖滑块、点轨道都能滚；放得下就什么都不加。box 是 [x, y, 宽, 高] 屏幕像素，parts 放进和字同一个容器
 */
export class ScrollBox {
  readonly parts: Phaser.GameObjects.GameObject[] = [];
  private off = 0;
  private max = 0;
  private thumb: Phaser.GameObjects.Graphics | null = null;
  private hot = false;
  private dragging = false;
  private dragFrom = 0;
  private dragOff = 0;

  constructor(
    scene: Phaser.Scene,
    private readonly text: PxText,
    private readonly box: [number, number, number, number],
    private readonly look: ScrollLook,
  ) {
    const [x, y, w, h] = box;
    if (text.height <= h) return;
    const s = PIXEL.scale;
    const bw = look.bar * s;
    text.setMaxWidth(w - bw - look.gap * s);
    this.max = Math.max(0, Math.ceil((text.height - h) / s) * s);
    if (this.max <= 0) return;
    const tx = x + w - bw;
    const track = scene.add.graphics();
    track.fillStyle(look.track, look.trackAlpha).fillRect(tx, y, bw, h);
    this.thumb = scene.add.graphics();
    const hit = scene.add.rectangle(tx - s, y, bw + 2 * s, h, 0xffffff, 0.001).setOrigin(0).setInteractive();
    this.parts.push(track, this.thumb, hit);
    this.drawThumb();
    hit.on('pointerover', () => this.setHot(true));
    hit.on('pointerout', () => this.setHot(this.dragging));
    hit.on('pointerdown', (p: Phaser.Input.Pointer) => {
      const [ty, th] = this.thumbSpan();
      // 点在滑块上：拖；点在轨道上：滑块中心跳到那里，接着拖
      if (p.y < ty || p.y > ty + th) this.set(((p.y - y - th / 2) / (h - th)) * this.max);
      this.dragging = true;
      this.dragFrom = p.y;
      this.dragOff = this.off;
      this.setHot(true);
    });
    const move = (p: Phaser.Input.Pointer): void => {
      if (!this.dragging) return;
      if (!p.isDown) {
        this.dragging = false;
        this.setHot(false);
        return;
      }
      const th = this.thumbSpan()[1];
      this.set(this.dragOff + ((p.y - this.dragFrom) / Math.max(1, h - th)) * this.max);
    };
    const up = (): void => {
      if (!this.dragging) return;
      this.dragging = false;
      this.setHot(false);
    };
    const wheel = (p: Phaser.Input.Pointer, _o: unknown, _dx: number, dy: number): void => {
      if (p.x < x || p.x > x + w + s || p.y < y || p.y > y + h || dy === 0) return;
      this.scrollBy(Math.sign(dy));
    };
    scene.input.on('pointermove', move);
    scene.input.on('pointerup', up);
    scene.input.on('wheel', wheel);
    text.obj.once(Phaser.GameObjects.Events.DESTROY, () => {
      scene.input.off('pointermove', move);
      scene.input.off('pointerup', up);
      scene.input.off('wheel', wheel);
    });
  }

  /** 放不下、有滚动条 */
  get scrollable(): boolean {
    return this.max > 0;
  }

  /** 往下（+1）/ 往上（−1）滚一步（滚轮一格、方向键一下） */
  scrollBy(dir: number): void {
    if (this.max > 0) this.set(this.off + dir * this.look.step * PIXEL.scale);
  }

  private set(v: number): void {
    const s = PIXEL.scale;
    const next = Math.round(Math.max(0, Math.min(this.max, v)) / s) * s;
    if (next === this.off) return;
    this.off = next;
    this.text.scrollTo(next);
    this.drawThumb();
  }

  private setHot(on: boolean): void {
    if (this.hot === on) return;
    this.hot = on;
    this.drawThumb();
  }

  /** 滑块现在的 [上沿, 长度]（屏幕像素，落在格子上） */
  private thumbSpan(): [number, number] {
    const s = PIXEL.scale;
    const [, y, , h] = this.box;
    const th = Math.max(this.look.minThumb * s, Math.round((h * h) / (h + this.max) / s) * s);
    const ty = y + Math.round(((h - th) * (this.max > 0 ? this.off / this.max : 0)) / s) * s;
    return [ty, th];
  }

  private drawThumb(): void {
    if (!this.thumb) return;
    const s = PIXEL.scale;
    const [x, , w] = this.box;
    const bw = this.look.bar * s;
    const [ty, th] = this.thumbSpan();
    this.thumb.clear().fillStyle(this.hot ? this.look.thumbHot : this.look.thumb, 1).fillRect(x + w - bw, ty, bw, th);
  }
}

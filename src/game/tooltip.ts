import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { PxText } from './pixelFont';

/**
 * 鼠标停在图标上时冒一块小名牌（2026-11-27 Jacky：「鼠标放上去的话，应该会写这一项对应的是什么，不然的话单靠图案……有些玩家可能理解不了」）。
 * 一圈纯黑 + 一圈黄铜 + 深色底，里面一行字；挂在图标正上方，碰到屏幕边就往里挪。坐标都是美术像素。
 */
export class Tooltip {
  private readonly box: Phaser.GameObjects.Graphics;
  private readonly text: PxText;
  private readonly root: Phaser.GameObjects.Container;

  constructor(private readonly scene: Phaser.Scene, depth: number) {
    this.box = scene.add.graphics();
    this.text = new PxText(scene, 0, 0, '', { font: 'body', color: 0xf0e2c0, origin: [0.5, 0.5], capCenter: true });
    this.root = scene.add.container(0, 0, [this.box, this.text.obj]).setDepth(depth).setVisible(false);
  }

  /** 名牌底边中点挂在 (x, y) 上方 */
  show(label: string, x: number, y: number): void {
    const s = PIXEL.scale;
    this.text.set(label);
    const tw = Math.ceil(this.text.width / s);
    const w = tw + 8;
    const h = 13;
    const W = this.scene.scale.width / s;
    const left = Phaser.Math.Clamp(Math.round(x - w / 2), 2, W - w - 2);
    const top = Math.max(2, Math.round(y - h - 2));
    const g = this.box.clear();
    g.fillStyle(0x000000, 1).fillRect((left - 1) * s, (top - 1) * s, (w + 2) * s, (h + 2) * s);
    g.fillStyle(0xb8862c, 1).fillRect(left * s, top * s, w * s, h * s);
    g.fillStyle(0x1e1416, 1).fillRect((left + 1) * s, (top + 1) * s, (w - 2) * s, (h - 2) * s);
    this.text.at((left + w / 2) * s, (top + h / 2) * s);
    this.root.setVisible(true);
  }

  hide(): void {
    this.root.setVisible(false);
  }

  /** 加进别的 Container 时用 */
  get obj(): Phaser.GameObjects.Container {
    return this.root;
  }
}

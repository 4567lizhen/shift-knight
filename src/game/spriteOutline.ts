import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';

/**
 * 给一张图包一圈黑边（2026-11-27 Jacky：「我们现在游戏的美术标准就是所有的，无论是人物还是怪物，还是游戏的 UI……都要加一个黑边儿，
 * 这是我们统一的美术风格和视觉效果」）。不改美术原图：在图下面垫几份同一帧、整块染成黑色的副本，往四周、四角各错开 width 个美术像素，
 * 露出来的就是一圈贴着轮廓的黑边（和 PxText 的字描边同一个做法）。
 * 原图每帧可能换位置、换帧、显示 / 隐藏，所以每帧调一次 sync() 跟上。depth：黑边放在哪一层（默认紧贴原图下面）。
 */
export class SpriteOutline {
  private readonly copies: Phaser.GameObjects.Image[] = [];
  private readonly dirs: [number, number][] = [];

  constructor(
    scene: Phaser.Scene,
    private readonly target: Phaser.GameObjects.Image | Phaser.GameObjects.Sprite,
    color = 0x000000,
    width = 1,
    private readonly depth?: number,
  ) {
    for (let dy = -width; dy <= width; dy++) {
      for (let dx = -width; dx <= width; dx++) {
        if ((dx || dy) && dx * dx + dy * dy <= width * width + 1) this.dirs.push([dx, dy]);
      }
    }
    for (let i = 0; i < this.dirs.length; i++) {
      this.copies.push(scene.add.image(0, 0, target.texture.key, target.frame.name).setTintFill(color).setVisible(false));
    }
    this.sync();
  }

  sync(): void {
    const t = this.target;
    const s = PIXEL.scale;
    const d = this.depth ?? t.depth - 0.005;
    for (let i = 0; i < this.copies.length; i++) {
      const c = this.copies[i];
      if (c.texture.key !== t.texture.key || c.frame.name !== t.frame.name) c.setTexture(t.texture.key, t.frame.name);
      c.setOrigin(t.originX, t.originY)
        .setScale(t.scaleX, t.scaleY)
        .setFlip(t.flipX, t.flipY)
        .setPosition(t.x + this.dirs[i][0] * s, t.y + this.dirs[i][1] * s)
        .setVisible(t.visible)
        .setAlpha(t.alpha)
        .setDepth(d);
    }
  }

  destroy(): void {
    for (const c of this.copies) c.destroy();
    this.copies.length = 0;
  }
}

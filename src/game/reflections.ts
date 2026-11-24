import Phaser from 'phaser';
import { PIXEL, REFLECT } from '../data/pixel';
import { even } from './pixelLayer';

type Liquid = Phaser.GameObjects.RenderTexture | Phaser.GameObjects.Image;

/**
 * 液面实时倒影（2026-11-24 Jacky：「无论是任何人或者是怪物站在上面，它都能反射出目前站在上方的」）。
 * 做法是 2D 像素游戏常见的那种：把站在液面附近的角色上下翻过来（以脚底为镜面）画进一张半分辨率的图，
 * 带一点液体的颜色、半透明、左右轻轻晃；再用液体层的形状当遮罩，只留下落在液面里的部分。
 * 液体层可以是任何画在世界里的贴图（现在是代码烤的椭圆毒液，以后换成美术的毒液层，照样能用）。
 * 画在液体之上、站着的东西和光照图之下，所以倒影也会被灯照亮、被压暗。
 */
export class Reflections {
  private readonly rt: Phaser.GameObjects.RenderTexture;
  /** 液面以外的地方（铺满白色、挖掉液体），用来擦掉落在液面外的倒影 */
  private readonly mask: Phaser.GameObjects.RenderTexture;

  constructor(private readonly scene: Phaser.Scene, depth: number) {
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const w = even(width / s + 1);
    const h = even(height / s + 1);
    this.rt = scene.add.renderTexture(0, 0, w, h).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(depth);
    this.mask = scene.add.renderTexture(0, 0, w, h).setOrigin(0).setScrollFactor(0).setVisible(false);
  }

  /**
   * 每帧在镜头定下来之后调用。actors：要倒映的角色（已经挑过离液面近、看得见的），liquid：液体层（世界坐标、按 PIXEL.scale 放大显示的贴图）。
   * time：世界时间（秒），给晃动用。
   */
  render(actors: readonly Phaser.GameObjects.Sprite[], liquid: readonly Liquid[], time: number): void {
    const rt = this.rt;
    rt.clear();
    if (actors.length === 0 || liquid.length === 0) return;
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    const R = REFLECT;
    rt.beginDraw();
    for (const a of actors) {
      const wob = Math.round(Math.sin(time * R.wobbleHz * Math.PI * 2 + a.y * 0.05) * R.wobbleArt);
      rt.stamp(a.texture.key, a.frame.name, Math.round((a.x - cam.scrollX) / s) + wob, Math.round((a.y - cam.scrollY) / s), {
        originX: a.originX,
        originY: a.originY,
        scaleX: ((a.flipX ? -1 : 1) * a.scaleX) / s,
        scaleY: -a.scaleY / s,
        alpha: R.alpha,
        tint: R.tint,
        skipBatch: true,
      });
    }
    rt.endDraw();
    // 遮罩：铺满白色，按同样的半分辨率挖掉液体层（剩下的就是液面以外），再拿它把液面外的倒影擦掉。
    // （试过自定义「乘不透明度」混合，在渲染贴图里画出来全是空的，所以用 Phaser 自带的擦除）
    const m = this.mask;
    m.clear();
    m.fill(0xffffff, 1);
    for (const l of liquid) {
      const sx = l.scaleX;
      const sy = l.scaleY;
      l.setScale(sx / s, sy / s);
      m.erase(l, (l.x - cam.scrollX) / s, (l.y - cam.scrollY) / s);
      l.setScale(sx, sy);
    }
    rt.erase(m, 0, 0);
  }
}

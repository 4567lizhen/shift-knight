import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';

/**
 * 渲染贴图的边长取偶数：奇数边长（比如 641）的贴图在 GPU 上会被补成偶数，显示时整张错开 / 拉伸 1 个像素，
 * 美术像素就不再是整齐的 2×2（完美像素，2026-11-24 查出来的）。
 */
/**
 * 画进自己贴图的着色器（setRenderToTexture）画完后，切回它开画之前正在画的那张图。
 * Phaser 3.90 的 Shader.flush 画完一律切回屏幕（setFramebuffer(null)）：镜头加了后期（统一调色，grade.ts）以后，
 * 镜头正在往后期的中间图上画，被它切回屏幕，后面的光照、雾、角色就全画丢了（2026-11-29 实测：开调色以后只剩地面）
 */
export function keepFramebuffer(shader: Phaser.GameObjects.Shader): void {
  const r = shader.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
  const flush = shader.flush.bind(shader);
  shader.flush = (): void => {
    const prev = r.currentFramebuffer;
    flush();
    if (prev) r.setFramebuffer(prev, false);
  };
}

export function even(n: number): number {
  const k = Math.ceil(n);
  return k % 2 === 0 ? k : k + 1;
}

type LayerSource = Phaser.GameObjects.GameObject & Phaser.GameObjects.Components.Transform & Phaser.GameObjects.Components.Visible;

/**
 * 把代码画的图形（刀光、爆炸圈、地面预警……）和粒子（火花、火焰、血、烟）落到美术像素格上：
 * 原来的对象不直接显示，每帧缩小一半画进一张半分辨率的图，再放大 2 倍（最近邻）显示。
 * 这样线条、圆和粒子的颗粒就和像素素材一样大（完美像素），不用为每种特效单独出图。
 * 粒子用自己的混合模式画进来；整层要叠加发光时给这一层 setBlendMode(ADD)。
 */
export class PixelLayer {
  private readonly rt: Phaser.GameObjects.RenderTexture;
  private readonly sources: LayerSource[];

  constructor(private readonly scene: Phaser.Scene, source: LayerSource | LayerSource[], depth: number) {
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    // 多留 1 格，镜头滚动时右下边缘不会露缝
    this.rt = scene.add.renderTexture(0, 0, even(width / s + 1), even(height / s + 1))
      .setOrigin(0)
      .setScrollFactor(0)
      .setScale(s)
      .setDepth(depth);
    this.sources = Array.isArray(source) ? source : [source];
    for (const s of this.sources) s.setVisible(false);
  }

  /** 再收一个对象进这一层 */
  add(source: LayerSource): this {
    source.setVisible(false);
    this.sources.push(source);
    return this;
  }

  /** 每帧在镜头定下来之后调用 */
  render(): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    this.rt.clear();
    for (const src of this.sources) {
      src.setScale(1 / s);
      this.rt.draw(src, -cam.scrollX / s, -cam.scrollY / s);
    }
  }

  setBlendMode(mode: Phaser.BlendModes): this {
    this.rt.setBlendMode(mode);
    return this;
  }

  /** 整层的不透明度：里面的东西先叠成一片、再整片压上去（几个影子叠在一起不会越叠越黑） */
  setAlpha(alpha: number): this {
    this.rt.setAlpha(alpha);
    return this;
  }

  /** 这一层要跟着某个会按位置换前后的东西走时用（比如骑士脚后的火） */
  setDepth(depth: number): this {
    this.rt.setDepth(depth);
    return this;
  }

  destroy(): void {
    this.rt.destroy();
  }
}

/**
 * 不会动的图形（围墙、出入口通道）只画一次：烤成一张世界坐标里的半分辨率贴图，原 Graphics 销毁。
 * x0、y0、w、h 是要覆盖的世界范围。
 */
export function bakePixel(scene: Phaser.Scene, g: Phaser.GameObjects.Graphics, x0: number, y0: number, w: number, h: number, depth: number): Phaser.GameObjects.RenderTexture {
  const s = PIXEL.scale;
  const left = Math.floor(x0 / s) * s;
  const top = Math.floor(y0 / s) * s;
  const rt = scene.add.renderTexture(left, top, even(w / s + 1), even(h / s + 1))
    .setOrigin(0)
    .setScale(s)
    .setDepth(depth);
  g.setScale(1 / s);
  rt.draw(g, -left / s, -top / s);
  g.destroy();
  return rt;
}

import Phaser from 'phaser';
import { DEPTH, LIGHTING, PIXEL } from '../data/pixel';
import { WORLD } from '../data/balance';
import { even } from './pixelLayer';

/**
 * 光照图：每帧铺一层环境色，在光源处用径向渐变叠亮，再用「乘法」盖在世界上面。
 * 半分辨率画，放大 PIXEL.scale 倍显示，所以明暗边界也落在美术像素格上。
 */
export class Lighting {
  private readonly rt: Phaser.GameObjects.RenderTexture;
  private readonly queue: { x: number; y: number; r: number; color: number; a: number }[] = [];
  private static readonly TEX = 'light_radial';
  private static readonly TEX_SIZE = 128;

  constructor(private readonly scene: Phaser.Scene) {
    Lighting.ensureTexture(scene);
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    this.rt = scene.add.renderTexture(0, 0, even(width / s), even(height / s))
      .setOrigin(0)
      .setScrollFactor(0)
      .setScale(s)
      .setDepth(LIGHTING.depth)
      .setBlendMode(Phaser.BlendModes.MULTIPLY);
  }

  /** 这一帧加一个光源（世界坐标，半径是屏幕像素） */
  add(x: number, y: number, radius: number, color: number, intensity = 1): void {
    if (intensity <= 0 || radius <= 0) return;
    this.queue.push({ x, y, r: radius, color, a: Math.min(1, intensity) });
  }

  /** 每帧镜头定下来之后调用一次 */
  render(): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    const cx = cam.scrollX + cam.width / 2;
    const cy = cam.scrollY + cam.height / 2;
    const cull2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    this.rt.fill(LIGHTING.ambient);
    for (const l of this.queue) {
      const dx = l.x - cx;
      const dy = l.y - cy;
      if (dx * dx + dy * dy > cull2 + l.r * l.r) continue;
      this.rt.stamp(Lighting.TEX, undefined, (l.x - cam.scrollX) / s, (l.y - cam.scrollY) / s, {
        scale: (l.r * 2) / s / Lighting.TEX_SIZE,
        tint: l.color,
        alpha: l.a,
        blendMode: Phaser.BlendModes.ADD,
      });
    }
    this.queue.length = 0;
  }

  setVisible(on: boolean): void {
    this.rt.setVisible(on);
  }

  /** 白色径向渐变，中心实、边缘透明；平滑采样，免得放大后一圈圈的台阶太粗 */
  private static ensureTexture(scene: Phaser.Scene): void {
    if (scene.textures.exists(Lighting.TEX)) return;
    const n = Lighting.TEX_SIZE;
    const tex = scene.textures.createCanvas(Lighting.TEX, n, n);
    if (!tex) return;
    const ctx = tex.getContext();
    const g = ctx.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    g.addColorStop(0, 'rgba(255,255,255,1)');
    g.addColorStop(0.35, 'rgba(255,255,255,0.75)');
    g.addColorStop(0.7, 'rgba(255,255,255,0.25)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, n, n);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.LINEAR);
  }
}

/** 站在地上的东西按脚底 y 排前后（见 DEPTH） */
export const ysort = (y: number): number => DEPTH.actors + Math.min(0.999, Math.max(0, y / WORLD.height));

/** 位置对齐到美术像素格 */
export const snap = (v: number): number => Math.round(v / PIXEL.scale) * PIXEL.scale;

import Phaser from 'phaser';
import { LIGHTING, PIXEL } from '../data/pixel';
import { lightFalloff } from '../rules/lightBands';
import { even } from './pixelLayer';

/** 这一帧的一盏灯（世界坐标，半径屏幕像素），和 Lighting 里的一样 */
export interface FrameLight { x: number; y: number; r: number; color: number; a: number }

/** 会投影子的东西：现在显示的这一帧图、脚底在哪 */
export interface Caster {
  sprite: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image;
  /** 脚底（世界坐标）。不给就用 sprite 的位置（锚点在脚底的图） */
  x?: number;
  y?: number;
}

/**
 * 会动的影子（2026-11-26 Jacky：物品「也会有自己的阴影，但是阴影会随着光源的移动而变化」；光影三步的第二步）。
 * 做法照 Graveyard Keeper：影子是这个东西当前这一帧图的黑色剪影，贴在地上、从脚底往背光的方向倒下去；
 * 每个东西挑身边最亮的 maxPerCaster 盏灯（离它太近的是它自己的灯，不算），灯越亮影子越深，离灯越远影子越长。
 * 画进一张半分辨率的图（1 格 = 1 个美术像素，转过的剪影也落在像素格上），放在站立物体下面、地面光照上面一点。
 * 参数在 LIGHTING.shadows。网址带 ?noshadows 关掉（对比用）
 */
export class CastShadows {
  private readonly rt: Phaser.GameObjects.RenderTexture;
  private readonly stamp: Phaser.GameObjects.Image;
  readonly enabled: boolean;

  constructor(private readonly scene: Phaser.Scene, depth: number) {
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    this.enabled = LIGHTING.shadows.enabled && !new URLSearchParams(window.location.search).has('noshadows');
    this.rt = scene.add.renderTexture(0, 0, even(width / s + 1), even(height / s + 1)).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(depth);
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    this.rt.setVisible(this.enabled);
  }

  /** 每帧在灯都定下来之后调用一次 */
  render(lights: readonly FrameLight[], casters: readonly Caster[]): void {
    if (!this.enabled) return;
    const S = LIGHTING.shadows;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const big = lights.filter((l) => l.r >= S.minRadius && l.a >= S.minIntensity);
    this.rt.clear();
    if (big.length === 0) return;
    this.rt.beginDraw();
    const pick: { l: FrameLight; k: number; d: number }[] = [];
    for (const c of casters) {
      const sp = c.sprite;
      if (!sp.visible || !sp.active) continue;
      const fx = c.x ?? sp.x;
      const fy = c.y ?? sp.y;
      if (fx < view.x - S.margin || fx > view.right + S.margin || fy < view.y - S.margin || fy > view.bottom + S.margin) continue;
      pick.length = 0;
      for (const l of big) {
        const d = Math.hypot(fx - l.x, fy - l.y);
        if (d < S.selfDist || d >= l.r) continue;
        const k = lightFalloff(d / l.r) * l.a;
        if (k >= S.minStrength) pick.push({ l, k, d });
      }
      if (pick.length === 0) continue;
      pick.sort((a, b) => b.k - a.k);
      const fr = sp.frame;
      for (let i = 0; i < Math.min(S.maxPerCaster, pick.length); i++) {
        const { l, k, d } = pick[i];
        const ang = Math.atan2(fy - l.y, fx - l.x);
        const len = S.lenMin + (S.lenMax - S.lenMin) * Math.min(1, d / l.r);
        this.stamp
          .setTexture(sp.texture.key, fr.name)
          .setOrigin(sp.originX, sp.originY)
          .setFlipX(sp.flipX)
          .setTintFill(0x000000)
          .setAlpha(Math.min(S.alpha, S.alpha * k * S.strengthGain))
          .setRotation(ang + Math.PI / 2)
          .setScale(Math.abs(sp.scaleX) / s, (Math.abs(sp.scaleY) / s) * len);
        this.rt.batchDraw(this.stamp, Math.round((fx - cam.scrollX) / s), Math.round((fy - cam.scrollY) / s));
      }
    }
    this.rt.endDraw(false);
  }
}

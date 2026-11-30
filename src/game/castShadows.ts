import Phaser from 'phaser';
import { LIGHTING, PIXEL } from '../data/pixel';
import { lightFalloff } from '../rules/lightBands';
import { wrapAngle } from '../rules/geometry';
import { even } from './pixelLayer';
import { frameFeet } from './frameFeet';

/** 这一帧的一盏灯（世界坐标，半径屏幕像素），和 Lighting 里的一样 */
export interface FrameLight { x: number; y: number; r: number; color: number; a: number; noShadow?: boolean }

/** 会投影子的东西：现在显示的这一帧图、脚底在哪 */
export interface Caster {
  sprite: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image;
  /** 脚底（世界坐标）。不给就用 sprite 的位置（锚点在脚底的图） */
  x?: number;
  y?: number;
  /**
   * 一直有的影子（骑士：LIGHTING.shadows.knight）：附近没有大灯时就照这个方向（弧度）、长度、深浅投；
   * 有大灯时方向和长度照灯，深浅至少 a
   */
  base?: { ang: number; len: number; a: number };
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
  /** 每个东西的影子现在朝哪、多长、多深（平滑追目标；这一帧没出现的清掉） */
  private readonly state = new Map<object, { ang: number; len: number; a: number; seen: number }>();
  private tick = 0;

  constructor(private readonly scene: Phaser.Scene, depth: number) {
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    this.enabled = LIGHTING.shadows.enabled && !new URLSearchParams(window.location.search).has('noshadows');
    this.rt = scene.add.renderTexture(0, 0, even(width / s + 1), even(height / s + 1)).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(depth);
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    this.rt.setVisible(this.enabled);
  }

  /**
   * 每帧在灯都定下来之后调用一次；dt 真实秒数（影子转向、淡入淡出用）。
   * 每个东西只投照在它身上最亮的那一盏（LIGHTING.shadows.maxPerCaster = 1），方向、长度、深浅平滑地往目标追，
   * 剪影从这一帧画出来的脚底往外投（不是锚点：有的动作帧身子画得比锚点高，投出去的影子会和脚分开）
   */
  render(lights: readonly FrameLight[], casters: readonly Caster[], dt: number): void {
    if (!this.enabled) return;
    const S = LIGHTING.shadows;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const big = lights.filter((l) => !l.noShadow && l.r >= S.minRadius && l.a >= S.minIntensity);
    this.rt.clear();
    if (big.length === 0 && !casters.some((c) => c.base)) {
      this.state.clear();
      return;
    }
    this.tick++;
    const kT = 1 - Math.exp(-S.turnRate * dt);
    const kF = 1 - Math.exp(-S.fadeRate * dt);
    this.rt.beginDraw();
    for (const c of casters) {
      const sp = c.sprite;
      if (!sp.visible || !sp.active) continue;
      const fx = c.x ?? sp.x;
      const fy = c.y ?? sp.y;
      if (fx < view.x - S.margin || fx > view.right + S.margin || fy < view.y - S.margin || fy > view.bottom + S.margin) continue;
      let best: FrameLight | null = null;
      let bk = 0;
      let bd = 0;
      for (const l of big) {
        const d = Math.hypot(fx - l.x, fy - l.y);
        if (d < S.selfDist || d >= l.r) continue;
        const k = lightFalloff(d / l.r) * l.a;
        if (k >= S.minStrength && k > bk) {
          best = l;
          bk = k;
          bd = d;
        }
      }
      let st = this.state.get(sp);
      if (best || c.base) {
        const ang = best ? Math.atan2(fy - best.y, fx - best.x) : c.base!.ang;
        const len = best ? S.lenMin + (S.lenMax - S.lenMin) * Math.min(1, bd / best.r) : c.base!.len;
        const lit = best ? Math.min(S.alpha, S.alpha * bk * S.strengthGain) : 0;
        const a = Math.max(lit, c.base?.a ?? 0);
        if (!st) {
          st = { ang, len, a: 0, seen: 0 };
          this.state.set(sp, st);
        }
        st.ang += wrapAngle(ang - st.ang) * kT;
        st.len += (len - st.len) * kT;
        st.a += (a - st.a) * kF;
      } else if (st) {
        st.a -= st.a * kF;
      }
      if (!st) continue;
      st.seen = this.tick;
      if (st.a < 0.01) continue;
      const fr = sp.frame;
      const feet = frameFeet(fr);
      const gy = fy + (feet - sp.originY * fr.height) * Math.abs(sp.scaleY);
      this.stamp
        .setTexture(sp.texture.key, fr.name)
        .setOrigin(sp.originX, feet / fr.height)
        .setFlipX(sp.flipX)
        .setTintFill(0x000000)
        .setAlpha(st.a)
        .setRotation(st.ang + Math.PI / 2)
        .setScale(Math.abs(sp.scaleX) / s, (Math.abs(sp.scaleY) / s) * st.len);
      this.rt.batchDraw(this.stamp, Math.round((fx - cam.scrollX) / s), Math.round((gy - cam.scrollY) / s));
    }
    this.rt.endDraw(false);
    for (const [k, v] of this.state) if (v.seen !== this.tick) this.state.delete(k);
  }
}

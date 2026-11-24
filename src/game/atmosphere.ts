import Phaser from 'phaser';
import { ATMOSPHERE, LIGHTING, PIXEL } from '../data/pixel';
import { Rng } from '../rules/rng';

/**
 * 地牢的空气：两层慢慢飘的雾（画在光照图下面，所以会被压暗、被绿液和骑士的光染色），
 * 加一圈暗角（画在光照图上面，边缘更暗，中间不动）。2026-11-24 按地牢目标画面 A 加的。
 */
export class Atmosphere {
  private readonly fog: { sprite: Phaser.GameObjects.TileSprite; parallax: number; driftX: number; driftY: number }[] = [];
  private t = 0;

  constructor(private readonly scene: Phaser.Scene) {
    const { width, height } = scene.scale;
    const F = ATMOSPHERE.fog;
    const pad = F.pad;
    if (F.enabled) {
      F.layers.forEach((L, i) => {
        const key = `fog_noise_${i}`;
        makeFogTexture(scene, key, F.textureSize, L.seed);
        const sprite = scene.add.tileSprite(-pad, -pad, width + pad * 2, height + pad * 2, key)
          .setOrigin(0)
          .setScrollFactor(0)
          .setTileScale(PIXEL.scale * F.texelArtPx)
          .setTint(F.color)
          .setAlpha(L.alpha)
          .setDepth(LIGHTING.depth - 0.4 + i * 0.01);
        this.fog.push({ sprite, parallax: L.parallax, driftX: L.driftX, driftY: L.driftY });
      });
    }
    const V = ATMOSPHERE.vignette;
    if (V.enabled) {
      makeVignetteTexture(scene, 'vignette', (width + pad * 2) / PIXEL.scale, (height + pad * 2) / PIXEL.scale, V.strength, V.inner);
      scene.add.image(-pad, -pad, 'vignette')
        .setOrigin(0)
        .setScale(PIXEL.scale)
        .setScrollFactor(0)
        .setDepth(LIGHTING.depth + 0.5);
    }
  }

  /** 每帧调用（世界 dt：卡帧和慢动作时雾也慢下来） */
  update(dt: number): void {
    this.t += dt;
    const cam = this.scene.cameras.main;
    for (const f of this.fog) {
      const s = f.sprite.tileScaleX;
      // 按整格走：雾的格子始终落在美术像素格上
      f.sprite.setTilePosition(Math.round((cam.scrollX * f.parallax + this.t * f.driftX) / s), Math.round((cam.scrollY * f.parallax + this.t * f.driftY) / s));
    }
  }
}

/** 可平铺的雾：三层环绕的值噪声叠起来，白色 + 透明度 */
function makeFogTexture(scene: Phaser.Scene, key: string, size: number, seed: number): void {
  if (scene.textures.exists(key)) return;
  const tex = scene.textures.createCanvas(key, size, size);
  if (!tex) return;
  const ctx = tex.getContext();
  const img = ctx.createImageData(size, size);
  const rng = new Rng(seed);
  const octaves = [
    { n: 3, w: 0.55 },
    { n: 6, w: 0.3 },
    { n: 12, w: 0.15 },
  ].map((o) => ({ ...o, v: Array.from({ length: o.n * o.n }, () => rng.next()) }));
  const smooth = (t: number) => t * t * (3 - 2 * t);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let v = 0;
      for (const o of octaves) {
        const fx = (x / size) * o.n;
        const fy = (y / size) * o.n;
        const x0 = Math.floor(fx);
        const y0 = Math.floor(fy);
        const tx = smooth(fx - x0);
        const ty = smooth(fy - y0);
        const at = (i: number, j: number) => o.v[((j % o.n) + o.n) % o.n * o.n + (((i % o.n) + o.n) % o.n)];
        const a = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * tx;
        const b = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * tx;
        v += (a + (b - a) * ty) * o.w;
      }
      const alpha = Math.pow(Phaser.Math.Clamp((v - 0.3) / 0.5, 0, 1), 1.6);
      const k = (y * size + x) * 4;
      img.data[k] = 255;
      img.data[k + 1] = 255;
      img.data[k + 2] = 255;
      img.data[k + 3] = Math.round(alpha * 255);
    }
  }
  ctx.putImageData(img, 0, 0);
  tex.refresh();
}

/** 暗角：中间透明，往四角渐黑。按美术分辨率生成、放大 2 倍（最近邻），渐变的台阶正好是 1 个美术像素 */
function makeVignetteTexture(scene: Phaser.Scene, key: string, w: number, h: number, strength: number, inner: number): void {
  if (scene.textures.exists(key)) return;
  const tex = scene.textures.createCanvas(key, w, h);
  if (!tex) return;
  const ctx = tex.getContext();
  const g = ctx.createRadialGradient(w / 2, h / 2, (h / 2) * inner, w / 2, h / 2, Math.hypot(w / 2, h / 2));
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(1, `rgba(0,0,0,${strength})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);
  tex.refresh();
}

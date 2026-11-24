import Phaser from 'phaser';
import { ATMOSPHERE, LIGHTING, PIXEL } from '../data/pixel';
import { Rng } from '../rules/rng';
import { even } from './pixelLayer';

/**
 * 地牢的空气：两层慢慢飘的雾（画在光照图下面，所以会被压暗、被绿液和骑士的光染色），
 * 加一圈暗角（画在光照图上面，边缘更暗，中间不动）。2026-11-24 按地牢目标画面 A 加的。
 * 雾每帧画进一张半分辨率的图，再在骑士跑过、挥刀、爆炸的地方擦出慢慢合上的洞（雾被吹开）。
 */
export class Atmosphere {
  private readonly fog: { sprite: Phaser.GameObjects.TileSprite; parallax: number; driftX: number; driftY: number }[] = [];
  private t = 0;
  /** 雾画在这里（半分辨率，落在美术像素格上） */
  private rt: Phaser.GameObjects.RenderTexture | null = null;
  /** 吹开的洞（世界坐标）：半径、深浅、已过时间、寿命 */
  private readonly holes: { x: number; y: number; r: number; a: number; t: number; life: number }[] = [];
  private static readonly HOLE = 'fog_hole';
  private static readonly HOLE_SIZE = 64;

  constructor(private readonly scene: Phaser.Scene) {
    const { width, height } = scene.scale;
    const F = ATMOSPHERE.fog;
    const pad = F.pad;
    if (F.enabled) {
      F.layers.forEach((L, i) => {
        const key = `fog_noise_${i}`;
        makeFogTexture(scene, key, F.textureSize, L.seed, F.threshold);
        const sprite = scene.add.tileSprite(0, 0, width, height, key)
          .setOrigin(0)
          .setScrollFactor(0)
          .setTileScale(PIXEL.scale * F.texelArtPx)
          .setTint(F.color)
          .setAlpha(L.alpha)
          .setVisible(false);
        this.fog.push({ sprite, parallax: L.parallax, driftX: L.driftX, driftY: L.driftY });
      });
      makeHoleTexture(scene, Atmosphere.HOLE, Atmosphere.HOLE_SIZE);
      const s = PIXEL.scale;
      this.rt = scene.add.renderTexture(0, 0, even(width / s), even(height / s))
        .setOrigin(0)
        .setScrollFactor(0)
        .setScale(s)
        .setDepth(LIGHTING.depth - 0.4);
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

  /** 在雾里吹开一个洞（世界坐标；radius 屏幕像素，strength 0–1 = 擦掉多少，life 秒内合上） */
  blow(x: number, y: number, radius: number, strength: number, life: number): void {
    if (!this.rt) return;
    this.holes.push({ x, y, r: radius, a: Phaser.Math.Clamp(strength, 0, 1), t: 0, life });
  }

  /** 每帧在镜头定下来之后调用（世界 dt：卡帧和慢动作时雾也慢下来） */
  update(dt: number): void {
    this.t += dt;
    const cam = this.scene.cameras.main;
    for (const f of this.fog) {
      const s = f.sprite.tileScaleX;
      // 按整格走：雾的格子始终落在美术像素格上
      f.sprite.setTilePosition(Math.round((cam.scrollX * f.parallax + this.t * f.driftX) / s), Math.round((cam.scrollY * f.parallax + this.t * f.driftY) / s));
    }
    const rt = this.rt;
    if (!rt) return;
    const s = PIXEL.scale;
    rt.clear();
    for (const f of this.fog) {
      f.sprite.setScale(1 / s);
      rt.draw(f.sprite, 0, 0);
    }
    // 吹开的洞：越新越深，慢慢合上
    const size = Atmosphere.HOLE_SIZE;
    for (let i = this.holes.length - 1; i >= 0; i--) {
      const h = this.holes[i];
      h.t += dt;
      const u = h.t / h.life;
      if (u >= 1) {
        this.holes.splice(i, 1);
        continue;
      }
      const x = (h.x - cam.scrollX) / s;
      const y = (h.y - cam.scrollY) / s;
      const r = h.r / s;
      if (x < -r || y < -r || x > rt.width + r || y > rt.height + r) continue;
      // 不能用 skipBatch：那只在 beginDraw / endDraw 之间有效，在外面会直接画到屏幕上
      rt.stamp(Atmosphere.HOLE, undefined, x, y, { erase: true, alpha: h.a * Math.pow(1 - u, 1.5), scale: (r * 2) / size });
    }
  }
}

/** 可平铺的雾：三层环绕的值噪声叠起来，白色 + 透明度 */
function makeFogTexture(scene: Phaser.Scene, key: string, size: number, seed: number, threshold: number): void {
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
      const alpha = Math.pow(Phaser.Math.Clamp((v - threshold) / (0.8 - threshold), 0, 1), 1.6);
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

/** 吹雾用的洞：中间不透明、往外渐变到透明的圆 */
function makeHoleTexture(scene: Phaser.Scene, key: string, size: number): void {
  if (scene.textures.exists(key)) return;
  const tex = scene.textures.createCanvas(key, size, size);
  if (!tex) return;
  const ctx = tex.getContext();
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  // 从中间到边缘一路渐变，叠很多个也不会擦出硬边的圆
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.35, 'rgba(255,255,255,0.55)');
  g.addColorStop(0.7, 'rgba(255,255,255,0.15)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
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

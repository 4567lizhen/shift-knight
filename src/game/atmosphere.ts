import Phaser from 'phaser';
import type { FogLook } from '../data/fog';
import { ATMOSPHERE, LIGHTING, PIXEL } from '../data/pixel';
import { Rng } from '../rules/rng';
import { even } from './pixelLayer';
import { OLD_LIGHT, type Lighting } from './lighting';
import { FluidFog } from './fluidFog';

/** 网址带 ?oldfog：流体雾换回原来那两层滚动的噪声雾（前后对比用） */
const OLD_FOG = typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('oldfog');

/**
 * 地牢的空气：两层慢慢飘的雾，加一圈暗角（画在光照图上面，只压最外一圈）。2026-11-24 按地牢目标画面 A 加的。
 * 雾每帧画进一张半分辨率的图，再在骑士跑过、挥刀、爆炸的地方擦出慢慢合上的洞（雾被吹开）。
 * 2026-11-24「光」：雾被光照亮才看得见——雾的形状 × 光晕图（Lighting.glow）的颜色，以加法叠在光照上面（ATMOSPHERE.fog.lit）。
 * 网址带 ?oldlight 时退回改版前：雾画在光照图下面、被乘暗。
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

  /** 雾按光染色（新做法）：有光晕图才行 */
  private readonly glow: Phaser.GameObjects.RenderTexture | null;
  /** 新做法里真正显示的雾：光晕图的颜色，只留有雾的地方，加法叠上去（this.rt 这时存的是「没有雾的地方」） */
  private litFog: Phaser.GameObjects.RenderTexture | null = null;

  /**
   * 贴地的流体雾（2026-11-28，src/game/fluidFog.ts）：这一关的雾写的是 'fluid' 才建；建了就不建下面那两层滚动的噪声雾。
   * 人、怪、刀、子弹往里加风走它自己的接口（mover / gust / shot）；原来「吹开一个洞」的地方（blow）在它这里是一次爆炸
   */
  readonly fluid: FluidFog | null = null;

  /**
   * opts：这一关要不要雾、要不要暗角（2026-11-28 各关独立：村庄白天两样都不要，直接不建，不是建了再藏）。
   * fog = 'fluid'：贴地的流体雾（要有暗处那套光照才建）；clip = 场地是圆的时候，圆外不画雾（世界坐标）
   */
  constructor(
    private readonly scene: Phaser.Scene,
    lighting: Lighting | null = null,
    opts: { fog: boolean | 'fluid'; vignette: boolean; clip?: { cx: number; cy: number; r: number } | null; fogAmount?: number; fogLook?: Partial<FogLook> } = { fog: true, vignette: true },
  ) {
    const { width, height } = scene.scale;
    const F = ATMOSPHERE.fog;
    const pad = F.pad;
    this.glow = OLD_LIGHT ? null : lighting?.glow ?? null;
    const lit = this.glow !== null;
    if (F.enabled && opts.fog === 'fluid' && !OLD_FOG && lighting && !OLD_LIGHT && scene.renderer instanceof Phaser.Renderer.WebGL.WebGLRenderer) {
      this.fluid = new FluidFog(scene, opts.clip ?? null, lighting, opts.fogAmount, opts.fogLook);
    } else if (F.enabled && opts.fog) {
      F.layers.forEach((L, i) => {
        const key = `fog_noise_${i}`;
        makeFogTexture(scene, key, F.textureSize, L.seed, F.threshold, lit ? F.lit.levels : null);
        const sprite = scene.add.tileSprite(0, 0, width, height, key)
          .setOrigin(0)
          .setScrollFactor(0)
          .setTileScale(PIXEL.scale * F.texelArtPx)
          .setTint(lit ? 0xffffff : F.color)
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
      if (lit && this.glow) {
        // 雾 × 光的颜色：把光晕图（黑底 + 浓灯色）拷一份，再把「没有雾的地方」擦掉。没灯的地方光晕图是黑的，雾就没了。
        // 2026-11-24 实测 Phaser 3.90 的两条直路都不通：渲染贴图里用乘法混合相乘，成批绘制时结果全零；用渲染贴图当 BitmapMask，什么都不显示。
        // 擦除（endDraw(true)）和普通叠画是验证过能用的，所以全用这两种。
        this.rt.setVisible(false);
        this.litFog = scene.add.renderTexture(0, 0, even(width / s), even(height / s))
          .setOrigin(0)
          .setScrollFactor(0)
          .setScale(s)
          .setDepth(F.lit.depth)
          .setBlendMode(Phaser.BlendModes.ADD)
          .setAlpha(F.lit.alpha);
      }
    }
    const V = OLD_LIGHT ? LIGHTING.old.vignette : ATMOSPHERE.vignette;
    if (ATMOSPHERE.vignette.enabled && opts.vignette) {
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
    if (this.fluid) {
      this.fluid.blast(x, y, radius, strength);
      return;
    }
    if (!this.rt) return;
    this.holes.push({ x, y, r: radius, a: Phaser.Math.Clamp(strength, 0, 1), t: 0, life });
  }

  /** 骑士身上那个常驻的清雾大洞要不要擦（改版后不擦：雾已经按光染色，尾迹要看得见） */
  get clearsAroundKnight(): boolean {
    return this.litFog === null && this.fluid === null;
  }

  /** 每帧在镜头定下来之后调用（世界 dt：卡帧和慢动作时雾也慢下来） */
  update(dt: number): void {
    this.fluid?.update(dt);
    this.t += dt;
    const cam = this.scene.cameras.main;
    for (const f of this.fog) {
      const s = f.sprite.tileScaleX;
      // 按整格走：雾的格子始终落在美术像素格上
      f.sprite.setTilePosition(Math.round((cam.scrollX * f.parallax + this.t * f.driftX) / s), Math.round((cam.scrollY * f.parallax + this.t * f.driftY) / s));
    }
    for (let i = this.holes.length - 1; i >= 0; i--) {
      const h = this.holes[i];
      h.t += dt;
      if (h.t >= h.life) this.holes.splice(i, 1);
    }
    this.compose();
  }

  /**
   * 把雾的形状画进半分辨率图，分两批：两层噪声一批；所有吹开的洞一批（整批一起擦或一起画）。
   * 原来每个洞单独 stamp 一次（每次切帧缓冲、拷整张图）；批里直接 erase 在 WebGL 下不生效、反而画成白的（2026-11-24 实测）。
   * 重叠的洞在批里正常叠成并集，再整体处理，和一个一个擦的结果一样。
   * 改版前：this.rt = 雾（白 + 透明度），洞从里面擦掉。
   * 改版后：this.rt = 「没有雾的地方」= 先铺满白、擦掉雾，洞再画回白；colorize() 拿它去擦光晕图的拷贝。
   */
  private compose(): void {
    const rt = this.rt;
    if (!rt) return;
    const s = PIXEL.scale;
    const lit = this.litFog !== null;
    if (lit) rt.fill(0xffffff, 1);
    else rt.clear();
    rt.beginDraw();
    for (const f of this.fog) {
      f.sprite.setScale(1 / s);
      rt.batchDraw(f.sprite, 0, 0);
    }
    rt.endDraw(lit);
    // 吹开的洞：越新越深，慢慢合上
    const cam = this.scene.cameras.main;
    const size = Atmosphere.HOLE_SIZE;
    let any = false;
    for (const h of this.holes) {
      const u = h.t / h.life;
      const x = (h.x - cam.scrollX) / s;
      const y = (h.y - cam.scrollY) / s;
      const r = h.r / s;
      if (x < -r || y < -r || x > rt.width + r || y > rt.height + r) continue;
      if (!any) {
        rt.beginDraw();
        any = true;
      }
      rt.stamp(Atmosphere.HOLE, undefined, x, y, { alpha: h.a * Math.pow(1 - u, 1.5), scale: (r * 2) / size, skipBatch: true });
    }
    if (any) rt.endDraw(!lit);
  }

  /** 改版后：光画完之后调用。拷一份光晕图，擦掉没有雾的地方 = 被光染色的雾 */
  colorize(): void {
    const out = this.litFog;
    const glow = this.glow;
    const inv = this.rt;
    if (!out || !glow || !inv) return;
    const g = { sx: glow.scaleX, a: glow.alpha, b: glow.blendMode };
    out.clear();
    out.beginDraw();
    glow.setScale(1).setAlpha(1).setBlendMode(Phaser.BlendModes.NORMAL);
    out.batchDraw(glow, 0, 0);
    glow.setScale(g.sx).setAlpha(g.a).setBlendMode(g.b);
    out.endDraw(false);
    const isx = inv.scaleX;
    out.beginDraw();
    inv.setScale(1);
    out.batchDraw(inv, 0, 0);
    inv.setScale(isx);
    out.endDraw(true);
  }
}

/** 可平铺的雾：三层环绕的值噪声叠起来，白色 + 透明度。levels 有值就分成硬边三档（0 / 半透明 / 不透明） */
function makeFogTexture(scene: Phaser.Scene, key: string, size: number, seed: number, threshold: number, levels: readonly [number, number] | null): void {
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
      const raw = Math.pow(Phaser.Math.Clamp((v - threshold) / (0.8 - threshold), 0, 1), 1.6);
      const alpha = levels ? (raw < levels[0] ? 0 : raw < levels[1] ? 0.5 : 1) : raw;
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

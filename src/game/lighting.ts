import Phaser from 'phaser';
import { DEPTH, LIGHTING, PIXEL } from '../data/pixel';
import { WORLD } from '../data/balance';
import { even } from './pixelLayer';
import { eggReach, lightDirAngle, lightFalloff, quantizeLight } from '../rules/lightBands';

/** 网址带 ?oldlight：用 2026-11-24 改版前的单层光照，只给前后对比用 */
export const OLD_LIGHT = typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('oldlight');
/** 网址带 ?smoothlight：用 2026-11-26 改像素台阶光之前的平滑光圈，只给前后对比用 */
export const SMOOTH_LIGHT = typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('smoothlight');


/**
 * dir：朝向光（骑士的灯）朝第几个方向（LIGHTING.knight.dir.dirs 个里的一个）；没有 = 正圆。
 * smooth：平滑渐变的灯（不分档、不抖点）；angle：平滑朝向光朝哪（弧度，连续转，不按 dirs 取整）
 */
interface Light { x: number; y: number; r: number; color: number; a: number; dir?: number; smooth?: boolean; angle?: number; noShadow?: boolean }

/** add() 的可选项 */
export interface LightOpts {
  /** 平滑渐变（2026-11-27 Jacky：骑士自己的光「非常的辣眼睛……改成平滑光照……不要像素的光照了」） */
  smooth?: boolean;
  /** 平滑朝向光的朝向（弧度）；给了就画蛋形（LIGHTING.knight.dir 的前后比例），不给是正圆 */
  angle?: number;
  /** 不按这盏灯投会动的影子（castShadows.ts）：从天上照下来的月光有自己的影子（lightShafts.ts），不能当地上的灯从中心往外倒 */
  noShadow?: boolean;
}

/**
 * 朝向光的图：key → 光心在图里的位置（按图宽高的比例，给 setOrigin）。贴图存在全局的贴图管理器里，场景重开（再来一局、回菜单再开）
 * 不会删，所以这张表也放在模块里跟着贴图走，不能挂在 Lighting 实例上（2026-11-27 挂在实例上时，重开一局后每帧报「编号已占用」、光退回正圆）
 */
const DIR_LAMPS = new Map<string, { key: string; ox: number; oy: number }>();

/** 把颜色往白色拉 k（0 = 原色，1 = 纯白）：乘法用淡的灯色，不把别的颜色乘掉 */
function pale(color: number, k: number): number {
  if (k <= 0) return color;
  const r = (color >> 16) & 0xff;
  const g = (color >> 8) & 0xff;
  const b = color & 0xff;
  const m = (c: number) => Math.round(c + (255 - c) * k);
  return (m(r) << 16) | (m(g) << 8) | m(b);
}

/**
 * 光照（2026-11-24「光」这一包，依据 docs/调研 03、10 号笔记：Dwerve、Graveyard Keeper 的分层做法）：
 * - 地面图：只盖地面（画在站立物体下面），环境光很暗。
 * - 主图：盖全部（画在站立物体上面），环境光亮一些。两张相乘，地面暗、怪和骑士不暗（定稿 A3 的「地面暗、东西不暗」）。
 *   两张乘法图用淡的灯色（LIGHTING.pale），不会把绿哥布林照成土黄。
 * - 光晕图：同一批灯的浓颜色，黑底，以加法叠在上面（灯周围的空气有颜色、高光上得去）；也给雾当染色图。
 * 都在美术分辨率上画（半分辨率，放大 PIXEL.scale 倍），明暗边界落在美术像素格上。
 * 所有灯在一次 beginDraw / endDraw 里成批画完（一盏一盏 stamp 会每盏切一次帧缓冲、拷一遍整张图）。
 * 场地圆以外的光晕擦黑，光和雾不漏到墙外。
 */
export class Lighting {
  /** 主光照图（环境色 + 淡灯色，乘法压暗整个画面）；流体雾读它决定哪里被照亮（src/game/fluidFog.ts） */
  readonly main: Phaser.GameObjects.RenderTexture;
  private readonly ground: Phaser.GameObjects.RenderTexture | null = null;
  /** 加法光晕（黑底 + 浓灯色）；雾按它染色（Atmosphere 读） */
  readonly glow: Phaser.GameObjects.RenderTexture | null = null;
  private readonly queue: Light[] = [];
  private readonly fill: Phaser.GameObjects.Image;
  private readonly lamp: Phaser.GameObjects.Image;
  private readonly clip: Phaser.GameObjects.Graphics;
  /** 不按第一关的圆擦黑场外（第二关锻造室是长方形场地，2026-11-28） */
  noClip = false;
  /** 这一关的环境光（null = 用 LIGHTING 里的；第二关锻造室比地牢亮一点，2026-11-28） */
  ambient: number | null = null;
  groundAmbient: number | null = null;
  /**
   * 这一关在灯画完以后往光照图上再盖一层（锻造室：场地外的铁水湖不压黑，2026-11-29）：每帧主图、地面图各调一次，
   * g 已清空，按光照图的像素画（屏幕坐标 ÷ PIXEL.scale）；返回 false = 这一张不盖
   */
  overlay: ((which: 'main' | 'ground', g: Phaser.GameObjects.Graphics) => boolean) | null = null;
  private readonly overlayG: Phaser.GameObjects.Graphics;
  private static readonly TEX = 'light_radial';
  private static readonly FILL = 'light_fill';
  private static readonly TEX_SIZE = 128;
  /** 平滑光：正圆、蛋形各一张（余弦衰减，中心到边缘导数都连续，不会看出一圈圈）；蛋形朝右画，用的时候转 */
  private static readonly SOFT = 'light_soft';
  private static readonly SOFT_EGG = 'light_soft_egg';
  private static readonly SOFT_R = 96;
  private static softEggOrigin = { ox: 0.5, oy: 0.5 };

  constructor(private readonly scene: Phaser.Scene) {
    Lighting.ensureTextures(scene);
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const w = even(width / s);
    const h = even(height / s);
    const make = (depth: number, blend: Phaser.BlendModes) =>
      scene.add.renderTexture(0, 0, w, h).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(depth).setBlendMode(blend);
    this.main = make(LIGHTING.depth, Phaser.BlendModes.MULTIPLY);
    if (!OLD_LIGHT) {
      this.ground = make(LIGHTING.ground.depth, Phaser.BlendModes.MULTIPLY);
      this.glow = make(LIGHTING.glow.depth, Phaser.BlendModes.ADD).setAlpha(LIGHTING.glow.alpha);
    }
    this.fill = scene.make.image({ key: Lighting.FILL }, false).setOrigin(0).setScale(w / 4, h / 4);
    this.lamp = scene.make.image({ key: Lighting.TEX }, false).setOrigin(0.5).setBlendMode(Phaser.BlendModes.ADD);
    this.clip = scene.make.graphics({}, false);
    this.overlayG = scene.make.graphics({}, false);
  }

  /** 上一次 render 画的那些灯（会动的影子按它们投，见 castShadows.ts） */
  private last: Light[] = [];
  get frameLights(): readonly Light[] {
    return this.last;
  }

  /** 这一帧加一个光源（世界坐标，半径是屏幕像素）。dir：朝向光的方向序号（见 LIGHTING.knight.dir），不给就是正圆；opts：平滑光 */
  add(x: number, y: number, radius: number, color: number, intensity = 1, dir?: number, opts?: LightOpts): void {
    if (intensity <= 0 || radius <= 0) return;
    this.queue.push({ x, y, r: radius, color, a: Math.min(1, intensity), dir, smooth: opts?.smooth, angle: opts?.angle, noShadow: opts?.noShadow });
  }

  /** 每帧镜头定下来之后调用一次 */
  render(): void {
    const cam = this.scene.cameras.main;
    const cx = cam.scrollX + cam.width / 2;
    const cy = cam.scrollY + cam.height / 2;
    const cull2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    const lights = this.queue.filter((l) => (l.x - cx) ** 2 + (l.y - cy) ** 2 <= cull2 + l.r * l.r);
    this.queue.length = 0;
    this.last = lights;
    if (OLD_LIGHT) {
      this.renderOld(lights);
      return;
    }
    const k = LIGHTING.pale;
    this.paint(this.main, this.ambient ?? LIGHTING.ambient, lights, (c) => pale(c, k), false, 1, 'main');
    // 地面那张少吃一点灯（灯下的地面也别比东西亮，A3：灯旁地面约 66/255）
    if (this.ground) this.paint(this.ground, this.groundAmbient ?? LIGHTING.ground.ambient, lights, (c) => pale(c, LIGHTING.ground.pale), false, LIGHTING.ground.lightMul, 'ground');
    if (this.glow) this.paint(this.glow, 0x000000, lights, (c) => c, true);
  }

  /** 环境色铺底 + 所有灯加上去，一次成批画完 */
  private paint(rt: Phaser.GameObjects.RenderTexture, base: number, lights: Light[], colorOf: (c: number) => number, clip = false, gain = 1, which?: 'main' | 'ground'): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    rt.clear();
    rt.beginDraw();
    this.fill.setTint(base);
    rt.batchDraw(this.fill, 0, 0);
    if (SMOOTH_LIGHT) {
      this.lamp.setTexture(Lighting.TEX);
      for (const l of lights) {
        this.lamp.setScale((l.r * 2) / s / Lighting.TEX_SIZE).setTint(colorOf(l.color)).setAlpha(l.a * gain);
        rt.batchDraw(this.lamp, (l.x - cam.scrollX) / s, (l.y - cam.scrollY) / s);
      }
    } else {
      // 像素台阶光：一盏灯一张按美术像素画好的图（1:1 不缩放），中心落在格子上。同样大的灯排在一起画，少换几次图
      this.lamp.setScale(1);
      const P = LIGHTING.pixel;
      const order = lights.filter((l) => !l.smooth).map((l) => ({ l, R: Math.max(2, Math.round(l.r / s / P.stepArt) * P.stepArt) })).sort((a, b) => a.R - b.R);
      for (const { l, R } of order) {
        if (l.dir === undefined) this.lamp.setTexture(this.pixelLamp(R)).setOrigin(0.5);
        else {
          const d = this.pixelLampDir(R, l.dir);
          this.lamp.setTexture(d.key).setOrigin(d.ox, d.oy);
        }
        this.lamp.setTint(colorOf(l.color)).setAlpha(l.a * gain);
        rt.batchDraw(this.lamp, Math.round((l.x - cam.scrollX) / s), Math.round((l.y - cam.scrollY) / s));
      }
      // 平滑光（骑士身上的几盏）：一张平滑贴图按半径缩放、按朝向连续转，位置不取整
      for (const l of lights) {
        if (!l.smooth) continue;
        if (l.angle !== undefined) {
          const O = Lighting.softEggOrigin;
          this.lamp.setTexture(Lighting.SOFT_EGG).setOrigin(O.ox, O.oy).setRotation(l.angle).setScale(l.r / s / Lighting.SOFT_R);
        } else {
          this.lamp.setTexture(Lighting.SOFT).setOrigin(0.5).setRotation(0).setScale(l.r / s / Lighting.SOFT_R);
        }
        this.lamp.setTint(colorOf(l.color)).setAlpha(l.a * gain);
        rt.batchDraw(this.lamp, (l.x - cam.scrollX) / s, (l.y - cam.scrollY) / s);
      }
      this.lamp.setOrigin(0.5).setRotation(0).setScale(1);
    }
    if (which && this.overlay) {
      this.overlayG.clear();
      if (this.overlay(which, this.overlayG)) rt.batchDraw(this.overlayG, 0, 0);
    }
    if (clip && !this.noClip && this.drawClip()) rt.batchDraw(this.clip, 0, 0);
    rt.endDraw(false);
  }

  /** 半径 R 个美术像素的台阶光图（白色，透明度 = 亮度），第一次用到时画 */
  private pixelLamp(R: number): string {
    const key = `light_px_${R}`;
    if (this.scene.textures.exists(key)) return key;
    const n = R * 2;
    const tex = this.scene.textures.createCanvas(key, n, n);
    if (!tex) return Lighting.TEX;
    const ctx = tex.getContext();
    const img = ctx.createImageData(n, n);
    const P = LIGHTING.pixel;
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const a = quantizeLight(lightFalloff(Math.hypot(x + 0.5 - R, y + 0.5 - R) / R), P.bands, P.dither, x, y);
        const i = (y * n + x) * 4;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
        img.data[i + 3] = Math.round(a * 255);
      }
    }
    ctx.putImageData(img, 0, 0);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    return key;
  }

  /**
   * 骑士的灯会用到的朝向光图先画好（每张十几毫秒，边玩边画会在第一次转到那个方向时卡一下）：
   * radii 是屏幕像素半径（闪烁时会用到的几种），按 paint 里同样的取整算成美术像素
   */
  prewarmDir(radii: readonly number[]): void {
    if (SMOOTH_LIGHT || OLD_LIGHT) return;
    const s = PIXEL.scale;
    const P = LIGHTING.pixel;
    for (const r of radii) {
      const R = Math.max(2, Math.round(r / s / P.stepArt) * P.stepArt);
      for (let d = 0; d < LIGHTING.knight.dir.dirs; d++) this.pixelLampDir(R, d);
    }
  }


  /**
   * 半径 R 个美术像素、朝第 dir 个方向的蛋形台阶光（LIGHTING.knight.dir：前方照 front 倍、身后 back 倍）。
   * 先在一张能装下最远那头的方图里按格子算（抖点的格子相对光心和正圆的一样），再裁掉四周全透明的部分；第一次用到时画
   */
  private pixelLampDir(R: number, dir: number): { key: string; ox: number; oy: number } {
    const D = LIGHTING.knight.dir;
    const key = `light_px_${R}_d${dir}`;
    const hit = DIR_LAMPS.get(key);
    if (hit && this.scene.textures.exists(key)) return hit;
    // 图还在、记录没了（开发时热更新会清掉这张表）：删掉重画，不然 createCanvas 会因为编号重复失败
    if (this.scene.textures.exists(key)) this.scene.textures.remove(key);
    const P = LIGHTING.pixel;
    const ang = lightDirAngle(dir, D.dirs);
    const c = Math.ceil(R * Math.max(D.front, D.back));
    const n = c * 2;
    const alpha = new Uint8ClampedArray(n * n);
    let x0 = n;
    let y0 = n;
    let x1 = -1;
    let y1 = -1;
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const dx = x + 0.5 - c;
        const dy = y + 0.5 - c;
        const reach = R * eggReach(Math.atan2(dy, dx), ang, D.front, D.back);
        const a = quantizeLight(lightFalloff(Math.hypot(dx, dy) / reach), P.bands, P.dither, x, y);
        if (a <= 0) continue;
        alpha[y * n + x] = Math.round(a * 255);
        x0 = Math.min(x0, x);
        y0 = Math.min(y0, y);
        x1 = Math.max(x1, x);
        y1 = Math.max(y1, y);
      }
    }
    const fallback = { key: this.pixelLamp(R), ox: 0.5, oy: 0.5 };
    if (x1 < 0) return fallback;
    const w = x1 - x0 + 1;
    const h = y1 - y0 + 1;
    const tex = this.scene.textures.createCanvas(key, w, h);
    if (!tex) return fallback;
    const ctx = tex.getContext();
    const img = ctx.createImageData(w, h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
        img.data[i + 3] = alpha[(y + y0) * n + (x + x0)];
      }
    }
    ctx.putImageData(img, 0, 0);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    const out = { key, ox: (c - x0) / w, oy: (c - y0) / h };
    DIR_LAMPS.set(key, out);
    return out;
  }

  /** 场地圆以外涂黑（只在镜头靠近边缘时画）。返回这一帧要不要画 */
  private drawClip(): boolean {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    const R = LIGHTING.clip.radiusArt * s;
    const halfDiag = Math.hypot(cam.width, cam.height) / 2;
    const d = Math.hypot(cam.scrollX + cam.width / 2 - WORLD.cx, cam.scrollY + cam.height / 2 - WORLD.cy);
    if (d + halfDiag < R) return false;
    const W = halfDiag * 2 + 64;
    this.clip.clear().lineStyle(W / s, 0x000000, 1).strokeCircle((WORLD.cx - cam.scrollX) / s, (WORLD.cy - cam.scrollY) / s, (R + W / 2) / s);
    return true;
  }

  /** 改版前的做法：一张图，环境色 + 每盏灯单独盖章（浓灯色，乘法） */
  private renderOld(lights: Light[]): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    this.main.fill(LIGHTING.old.ambient);
    for (const l of lights) {
      this.main.stamp(Lighting.TEX, undefined, (l.x - cam.scrollX) / s, (l.y - cam.scrollY) / s, {
        scale: (l.r * 2) / s / Lighting.TEX_SIZE,
        tint: l.color,
        alpha: l.a,
        blendMode: Phaser.BlendModes.ADD,
      });
    }
  }

  setVisible(on: boolean): void {
    this.main.setVisible(on);
    this.ground?.setVisible(on);
    this.glow?.setVisible(on);
  }

  /** 白色径向渐变（中心实、边缘透明，平滑采样）和一小块纯白（铺环境色用） */
  private static ensureTextures(scene: Phaser.Scene): void {
    if (!scene.textures.exists(Lighting.FILL)) {
      const f = scene.textures.createCanvas(Lighting.FILL, 4, 4);
      if (f) {
        const c = f.getContext();
        c.fillStyle = '#ffffff';
        c.fillRect(0, 0, 4, 4);
        f.refresh();
      }
    }
    Lighting.ensureSoft(scene);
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

  /**
   * 平滑光的两张图：亮度 = 0.5 + 0.5 cos(π d)（d = 离光心的距离 ÷ 这个方向能照多远），和像素台阶光的平均亮度差不多（0.35 处约 0.73、0.7 处约 0.21），
   * 只是不分档、不抖点、没有折角。蛋形朝右（角度 0），前方照 front 倍、身后 back 倍（LIGHTING.knight.dir），用 eggReach 同一个形状
   */
  private static ensureSoft(scene: Phaser.Scene): void {
    const R = Lighting.SOFT_R;
    const fall = (d: number) => (d >= 1 ? 0 : 0.5 + 0.5 * Math.cos(Math.PI * d));
    if (!scene.textures.exists(Lighting.SOFT)) {
      const n = R * 2;
      const tex = scene.textures.createCanvas(Lighting.SOFT, n, n);
      if (tex) {
        const ctx = tex.getContext();
        const img = ctx.createImageData(n, n);
        for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
          const i = (y * n + x) * 4;
          img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
          img.data[i + 3] = Math.round(fall(Math.hypot(x + 0.5 - R, y + 0.5 - R) / R) * 255);
        }
        ctx.putImageData(img, 0, 0);
        tex.refresh();
        tex.setFilter(Phaser.Textures.FilterMode.LINEAR);
      }
    }
    const D = LIGHTING.knight.dir;
    const front = Math.ceil(R * D.front);
    const back = Math.ceil(R * D.back);
    const side = Math.ceil(R * Math.max(1, (D.front + D.back) / 2));
    const w = front + back;
    const h = side * 2;
    Lighting.softEggOrigin = { ox: back / w, oy: 0.5 };
    if (scene.textures.exists(Lighting.SOFT_EGG)) return;
    const tex = scene.textures.createCanvas(Lighting.SOFT_EGG, w, h);
    if (!tex) return;
    const ctx = tex.getContext();
    const img = ctx.createImageData(w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const dx = x + 0.5 - back;
      const dy = y + 0.5 - side;
      const reach = R * eggReach(Math.atan2(dy, dx), 0, D.front, D.back);
      const i = (y * w + x) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
      img.data[i + 3] = Math.round(fall(Math.hypot(dx, dy) / reach) * 255);
    }
    ctx.putImageData(img, 0, 0);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.LINEAR);
  }
}

/** 站在地上的东西按脚底 y 排前后（见 DEPTH） */
export const ysort = (y: number): number => DEPTH.actors + Math.min(0.999, Math.max(0, y / WORLD.height));

/** 位置对齐到美术像素格 */
export const snap = (v: number): number => Math.round(v / PIXEL.scale) * PIXEL.scale;

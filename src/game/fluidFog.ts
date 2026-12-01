import Phaser from 'phaser';
import { FOG_FLUID, type FogLook } from '../data/fog';
import { PIXEL } from '../data/pixel';
import { FogFluid, fillFogBase, makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import { even, keepFramebuffer } from './pixelLayer';
import { frameFeet } from './frameFeet';
import type { Lighting } from './lighting';

/** 站在雾里的东西（和会动的影子用同一份名单）：现在显示的这一帧图、脚底在哪 */
export interface FogWader {
  sprite: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image;
  x?: number;
  y?: number;
}

/**
 * 把粗网格的雾画成像素雾的那一遍着色器（按美术像素出图）：
 * 浓淡平滑放大 → 乘两张慢慢飘的细噪声 → 分四档（挤堆起来的能到第五档）→ 档和档之间用 4×4 网点过渡 → 出「雾色 × 不透明度」。
 * 网点、细噪声都钉在世界上（镜头动的时候不跟着屏幕游）。gl_FragCoord 的第 0 行显示出来是画面最上面一行（2026-11-28 实测）。
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uFog;
uniform sampler2D uDetail;
uniform vec2 uOrigin;
uniform vec2 uGrid;
uniform float uCell;
uniform vec2 uWorld;
uniform vec2 uWorld2;
uniform vec2 uDetailOff;
uniform vec2 uDetailOff2;
uniform vec4 uLevels;
uniform vec4 uAlphas;
uniform vec3 uTop;
uniform float uDMax;
uniform float uMark;
uniform vec4 uThick;
uniform vec2 uGrainRamp;
uniform vec3 uColor;
uniform float uDither;
uniform vec4 uDetailK;
uniform vec3 uClip;
uniform sampler2D uLight;
uniform sampler2D uGlow;
uniform vec2 uScreen;
uniform vec4 uLit;
uniform vec3 uDark;
uniform float uLightFlip;
uniform vec3 uRise;
uniform float uFront;
uniform vec3 uWhiten;
uniform vec3 uWhiteCol;
uniform sampler2D uOcc;
uniform float uOccOn;
uniform float uGasMax;
uniform vec4 uGasLevels;
uniform vec4 uGasAlphas;
uniform vec3 uGasColor;
uniform vec3 uGasDark;
uniform vec4 uGasLit;

float bayer2(vec2 a) { a = floor(a); return fract(a.x / 2.0 + a.y * a.y * 0.75); }
float bayer4(vec2 a) { return bayer2(0.5 * a) * 0.25 + bayer2(a); }
float band(float d, float lo, float hi, float th) { return step(hi - (hi - lo) * uDither * (1.0 - th), d); }

void main() {
  vec2 px = floor(gl_FragCoord.xy);
  if (uClip.z > 0.0 && distance(px + 0.5, uClip.xy) > uClip.z) { gl_FragColor = vec4(0.0); return; }
  vec2 suv = (px + 0.5) / uScreen;
  if (uLightFlip > 0.5) suv.y = 1.0 - suv.y;
  // 有高度的雾（锻造室的蒸汽，uRise = 柱高（美术像素）、往下看几步、柱顶浓淡）：这个像素被它下面 0～柱高那一段地上的雾盖住，
  // 往上越来越淡。uOcc = 站着的东西脚底在第几行（雾画在角色上面时用）：一个人背后（脚底往北）地上的雾不盖他，脚底往南的才盖
  float feet = -1.0e5;
  if (uOccOn > 0.5) {
    vec4 o = texture2D(uOcc, suv);
    if (o.a > 0.5) feet = floor(o.r * 255.0 + 0.5) + floor(o.g * 255.0 + 0.5) * 256.0 - 256.0;
  }
  // 浓淡（被挤到一起会比 1 浓）+ 刚被推过的那部分再加厚 uMark 倍（挥刀、跑过的痕迹）
  // 往下看的那一段从脚底（站着的东西身上）或这个像素自己开始，均匀分 uRise.y 步——第一版从像素往下固定步长看、身上的跳过，
  // 骑士身上跟着步长出一道道横纹（脚边的雾被他推开时最明显）。
  // uFront > 0：这一段一路叠起来（加权平均，越靠近这个像素 / 脚底分量越重，权 = (1 - k)^uFront）——推薄的那一截叠起来就薄；
  // uFront = 0：只看最浓的一点（前面一堵蒸汽就把后面推开的沟整个挡住）
  float dens = 0.0;
  float wsum = 0.0;
  float g0 = max(px.y, feet - 1.0);
  float g1 = px.y + uRise.x;
  for (int i = 0; i <= RISE_MAX; i++) {
    float fi = float(i);
    if (fi > uRise.y || g1 < g0) break;
    float gy = g0 + (g1 - g0) * fi / max(uRise.y, 1.0);
    float k = (gy - px.y) / max(uRise.x, 1.0);
    vec4 t = texture2D(uFog, (vec2(px.x, gy) + 0.5 + uOrigin) / (uCell * uGrid));
    float v = (t.r + t.g * uMark) * uDMax * (1.0 - (1.0 - uRise.z) * k * k);
    if (uFront > 0.0) {
      float w = pow(max(1.0 - k, 0.0), uFront) + 0.001;
      dens += v * w;
      wsum += w;
    } else dens = max(dens, v);
  }
  if (uFront > 0.0) dens = wsum > 0.0 ? dens / wsum : 0.0;
  // 厚雾压一下：knee 以下照旧，往上越涨越慢（最多 knee + room），再浓也会被细纹切成几档
  float dc = dens <= uThick.x ? dens : uThick.x + uThick.y * (1.0 - exp(-(dens - uThick.x) / uThick.y));
  vec2 wp = px + uWorld;
  // 两张细纹各自慢慢飘（第二张放大一点），叠出来的纹路会慢慢变形；不跟各处的风速走
  float d1 = texture2D(uDetail, (floor(wp + uDetailOff) + 0.5) / uDetailK.w).r;
  float d2 = texture2D(uDetail, (floor(px * uDetailK.z + uWorld2 + uDetailOff2) + 0.5) / uDetailK.w).r;
  float det = (d1 + d2) * 0.5;
  float d = dc * (uDetailK.x + uDetailK.y * det);
  float th = bayer4(mod(wp, 4.0)) + 0.03125;
  // 颗粒：细纹拉开对比、分三档（网点过渡）；雾丝 gm > 1，缝隙 gm < 1；越厚越明显
  float gk = uThick.w * clamp((dens - uGrainRamp.x) / (uGrainRamp.y - uGrainRamp.x), 0.0, 1.0);
  float g = floor(clamp((det - 0.5) * 3.0 + 0.5, 0.0, 1.0) * 2.0 + th) * 0.5;
  float gm = 1.0 + gk * (2.0 * g - 1.0);
  float n = band(d, 0.0, uLevels.x, th) + band(d, uLevels.x, uLevels.y, th) + band(d, uLevels.y, uLevels.z, th) + band(d, uLevels.z, uLevels.w, th);
  // 第五档：只有被挤堆起来（网格上的浓度过了 uTop.z）的雾才到得了
  float top = band(d, uLevels.w, uTop.x, th) * step(uTop.z, dens);
  float a = n < 0.5 ? 0.0 : (n < 1.5 ? uAlphas.x : (n < 2.5 ? uAlphas.y : (n < 3.5 ? uAlphas.z : (top > 0.5 ? uTop.y : uAlphas.w))));
  // 毒气（第三个通道，FOG_FLUID.gas）：和雾一样乘细纹、分四档网点过渡，颜色单独一套。毒气贴地，只看这个像素自己那一格（没有高度）
  float gas = texture2D(uFog, (px + 0.5 + uOrigin) / (uCell * uGrid)).b * uGasMax;
  if (a <= 0.0 && gas <= 0.0) { gl_FragColor = vec4(0.0); return; }
  // 被光照亮（Jacky：「能不能让这个雾和环境当中的光源产生反应」）：读同一个像素的主光照图和光晕图。
  // lit = 这里的光比环境光亮多少（0 = 只有环境光，1 = 灯下最亮）；灯下的雾更浓、更亮、染上灯的颜色，暗处的雾淡、发暗蓝
  vec3 lm = texture2D(uLight, suv).rgb;
  vec3 lg = texture2D(uGlow, suv).rgb;
  float lit = clamp((dot(lm, vec3(0.299, 0.587, 0.114)) - uLit.x) / (1.0 - uLit.x), 0.0, 1.0);
  lit = sqrt(lit);
  vec4 o = vec4(0.0);
  if (a > 0.0) {
    // 灯下加厚再封顶（厚雾始终透得出地面），颗粒放在封顶之后——不然灯下雾丝和缝隙都顶到同一个数，又成了平涂
    a = min(a * (uLit.y + uLit.z * lit), uThick.z) * gm;
    // 雾丝多接光、缝隙少接光
    vec3 col = min(mix(uDark, uColor, clamp(lit * gm, 0.0, 1.0)) + lg * uLit.w * gm, vec3(1.0));
    // 堆起来的更白（uWhiten = 从多浓、到多浓、最多靠多少；暗处只靠一半）
    if (uWhiten.z > 0.0) col = mix(col, uWhiteCol, uWhiten.z * smoothstep(uWhiten.x, uWhiten.y, dens) * (0.5 + 0.5 * lit));
    o = vec4(col * a, a);
  }
  if (gas > 0.0) {
    float gd = gas * (uDetailK.x + uDetailK.y * det);
    float gn = band(gd, 0.0, uGasLevels.x, th) + band(gd, uGasLevels.x, uGasLevels.y, th) + band(gd, uGasLevels.y, uGasLevels.z, th) + band(gd, uGasLevels.z, uGasLevels.w, th);
    float ga = gn < 0.5 ? 0.0 : (gn < 1.5 ? uGasAlphas.x : (gn < 2.5 ? uGasAlphas.y : (gn < 3.5 ? uGasAlphas.z : uGasAlphas.w)));
    if (ga > 0.0) {
      // 毒气也有颗粒（雾丝、缝隙），暗处淡一点、灯下（尤其毒池自己的绿光下）浓一点；uGasLit.z = 暗处也留几成颜色（毒气自己有点发亮）
      float gg = 1.0 + 0.35 * (2.0 * g - 1.0);
      ga = ga * (uGasLit.x + uGasLit.y * lit) * gg;
      vec3 gc = min(mix(uGasDark, uGasColor, clamp(lit * gg + uGasLit.z, 0.0, 1.0)) + lg * uGasLit.w * gg, vec3(1.0));
      o = vec4(gc * ga, ga) + o * (1.0 - ga);
    }
  }
  gl_FragColor = o;
}
`;

let serial = 0;
const DEG = Math.PI / 180;
const mod = (v: number, m: number): number => ((v % m) + m) % m;

/**
 * 贴地的流体雾（2026-11-28；数在 src/data/fog.ts 的 FOG_FLUID，规则在 src/rules/fogFluid.ts，调研 docs/调研/交互式地面雾.md）。
 * 镜头周围铺一张粗网格，每格记雾有多浓、往哪流；每帧算一步，传给显卡，一遍着色器画成像素雾，放在地面之上、角色之下、主光照图之下
 * （所以会被灯照亮、被环境光压暗）。每个站着的东西最下面那一截再盖一层同一张雾（没过小腿）。
 * 人、怪、刀、子弹、爆炸通过 mover / gust / shot / blast 往里加风。位置都是世界坐标（屏幕像素）。
 */
/**
 * 关卡往雾里加的源（锻造室的蒸汽团，2026-11-30）：每帧把自己加进原始浓淡（stamp），这一片的雾往原始浓淡靠（relax，每秒多少）。
 * 窗口左上角那一格在世界上是第 (ox, oy) 格，一格 cellPx 世界像素
 */
export interface FogSource {
  stamp(base: Float32Array, w: number, h: number, ox: number, oy: number, cellPx: number): void;
  relax?: { x: number; y: number; r: number; rate: number } | null;
}

export class FluidFog {
  private readonly sim: FogFluid;
  private readonly noise: Float32Array;
  private readonly bytes: Uint8Array;
  private readonly gw: number;
  private readonly gh: number;
  private readonly cellPx: number;
  private readonly renderer: Phaser.Renderer.WebGL.WebGLRenderer;
  private readonly tex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly detailTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly shader: Phaser.GameObjects.Shader;
  private readonly image: Phaser.GameObjects.Image;
  private readonly inv: Phaser.GameObjects.RenderTexture;
  private readonly legs: Phaser.GameObjects.RenderTexture;
  private readonly stamp: Phaser.GameObjects.Image;
  /** 站着的东西脚底在第几行（look.occlude 时建，代替没过小腿那层） */
  private readonly occ: Phaser.GameObjects.RenderTexture | null = null;
  /** 这一关的样子（FOG_FLUID.look，关卡可以整项换掉，见 src/data/levels.ts 的 fogLook） */
  private readonly look: FogLook;
  /** 雾画在角色上面时（look.occlude）显示用的那张图：统一调色要知道它盖住了哪些角色（Grade.cover） */
  get coverImage(): Phaser.GameObjects.Image | null {
    return this.occ ? this.image : null;
  }

  /** 关卡往雾里加的源（世界坐标；关卡自己维护这个数组） */
  readonly sources: FogSource[] = [];
  private readonly rng = new Rng(FOG_FLUID.base.seed * 7 + 1);
  private readonly prev = new WeakMap<object, { x: number; y: number }>();
  /** 过一会儿才生效的回吸（爆炸以后空气往回吸一下） */
  private readonly pending: { t: number; x: number; y: number; r: number; rate: number }[] = [];
  private ox = 0;
  private oy = 0;
  private started = false;
  private t = 0;
  /** 上一帧算流体花了多少毫秒（?debug 和实测用） */
  lastMs = 0;

  /** 原始浓淡整体乘多少（FOG_FLUID.base.amount；关卡可以改，0 = 平时没有雾，只有关卡自己喷出来的） */
  private readonly baseAmount: number;

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly clip: { cx: number; cy: number; r: number } | null,
    lighting: Lighting | null = null,
    baseAmount?: number,
    look?: Partial<FogLook>,
  ) {
    this.baseAmount = baseAmount ?? FOG_FLUID.base.amount;
    const F = FOG_FLUID;
    const L: FogLook = { ...F.look, ...look };
    this.look = L;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s);
    const ah = even(height / s);
    this.cellPx = F.cellArt * s;
    this.gw = Math.ceil(width / this.cellPx) + F.margin * 2;
    this.gh = Math.ceil(height / this.cellPx) + F.margin * 2;
    this.sim = new FogFluid(this.gw, this.gh, F.sim);
    this.noise = makeFogNoise(F.base.size, new Rng(F.base.seed));
    this.bytes = new Uint8Array(this.gw * this.gh * 4);
    this.renderer = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const r = this.renderer;
    const gl = r.gl;
    // 雾的网格：平滑放大（LINEAR）、不平铺；不是 2 的整数次幂的贴图在 WebGL 1 里必须 CLAMP
    this.tex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.CLAMP_TO_EDGE, gl.CLAMP_TO_EDGE, gl.RGBA, this.bytes, this.gw, this.gh, false);
    // 细噪声：1 格 = 1 个美术像素，平铺
    const D = L.detail;
    const dn = makeFogNoise(D.size, new Rng(D.seed), D.octaves);
    const db = new Uint8Array(D.size * D.size * 4);
    for (let i = 0; i < dn.length; i++) {
      const v = Math.round(dn[i] * 255);
      db[i * 4] = v;
      db[i * 4 + 1] = v;
      db[i * 4 + 2] = v;
      db[i * 4 + 3] = 255;
    }
    this.detailTex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, db, D.size, D.size, false);

    const key = `fog_fluid_${serial++}`;
    const c = Phaser.Display.Color.IntegerToColor(L.color);
    const LT = L.lit;
    const dark = Phaser.Display.Color.IntegerToColor(LT.dark);
    const white = Phaser.Display.Color.IntegerToColor(L.whiten.color);
    const GS = F.gas;
    const gc = Phaser.Display.Color.IntegerToColor(GS.color);
    const gdk = Phaser.Display.Color.IntegerToColor(GS.dark);
    const lum = (v: number): number => {
      const q = Phaser.Display.Color.IntegerToColor(v);
      return (0.299 * q.red + 0.587 * q.green + 0.114 * q.blue) / 255;
    };
    const frag = FRAG.replace(/RISE_MAX/g, String(Math.max(1, Math.ceil(L.rise.steps))));
    const base = new Phaser.Display.BaseShader(key, frag, undefined, {
      uFog: { type: 'sampler2D', value: null },
      uDetail: { type: 'sampler2D', value: null },
      uOrigin: { type: '2f', value: { x: 0, y: 0 } },
      uGrid: { type: '2f', value: { x: this.gw, y: this.gh } },
      uCell: { type: '1f', value: F.cellArt },
      uWorld: { type: '2f', value: { x: 0, y: 0 } },
      uWorld2: { type: '2f', value: { x: 0, y: 0 } },
      uDetailOff: { type: '2f', value: { x: 0, y: 0 } },
      uDetailOff2: { type: '2f', value: { x: 0, y: 0 } },
      uLevels: { type: '4f', value: { x: L.levels[0], y: L.levels[1], z: L.levels[2], w: L.levels[3] } },
      uAlphas: { type: '4f', value: { x: L.alphas[0], y: L.alphas[1], z: L.alphas[2], w: L.alphas[3] } },
      uTop: { type: '3f', value: { x: L.top.level, y: L.top.alpha, z: L.top.gate } },
      uDMax: { type: '1f', value: L.dMax },
      uMark: { type: '1f', value: L.markBoost },
      uThick: { type: '4f', value: { x: L.thick.knee, y: L.thick.room, z: L.thick.maxAlpha, w: L.thick.grain } },
      uGrainRamp: { type: '2f', value: { x: L.thick.grainFrom, y: L.thick.grainFull } },
      uColor: { type: '3f', value: { x: c.red / 255, y: c.green / 255, z: c.blue / 255 } },
      uDither: { type: '1f', value: L.dither },
      uDetailK: { type: '4f', value: { x: D.base, y: D.amount, z: D.scale2, w: D.size } },
      uClip: { type: '3f', value: { x: 0, y: 0, z: 0 } },
      uLight: { type: 'sampler2D', value: null },
      uGlow: { type: 'sampler2D', value: null },
      uScreen: { type: '2f', value: { x: aw, y: ah } },
      uLit: { type: '4f', value: { x: lum(LT.ambient), y: LT.darkMul, z: LT.litMul, w: LT.glowTint } },
      uDark: { type: '3f', value: { x: dark.red / 255, y: dark.green / 255, z: dark.blue / 255 } },
      uLightFlip: { type: '1f', value: LT.flipY ? 1 : 0 },
      uRise: { type: '3f', value: { x: L.rise.height, y: L.rise.steps, z: L.rise.top } },
      uFront: { type: '1f', value: L.rise.front },
      uWhiten: { type: '3f', value: { x: L.whiten.from, y: L.whiten.full, z: L.whiten.k } },
      uWhiteCol: { type: '3f', value: { x: white.red / 255, y: white.green / 255, z: white.blue / 255 } },
      uOcc: { type: 'sampler2D', value: null },
      uOccOn: { type: '1f', value: 0 },
      uGasMax: { type: '1f', value: GS.max },
      uGasLevels: { type: '4f', value: { x: GS.levels[0], y: GS.levels[1], z: GS.levels[2], w: GS.levels[3] } },
      uGasAlphas: { type: '4f', value: { x: GS.alphas[0], y: GS.alphas[1], z: GS.alphas[2], w: GS.alphas[3] } },
      uGasColor: { type: '3f', value: { x: gc.red / 255, y: gc.green / 255, z: gc.blue / 255 } },
      uGasDark: { type: '3f', value: { x: gdk.red / 255, y: gdk.green / 255, z: gdk.blue / 255 } },
      uGasLit: { type: '4f', value: { x: GS.darkMul, y: GS.litMul, z: GS.selfLit, w: GS.glowTint } },
    });
    // 着色器画进自己的贴图（美术分辨率），再用一张图放大 2 倍显示（和别的像素图层一样）
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(L.depth - 0.0005);
    this.shader.uniforms.uFog.value = this.tex;
    this.shader.uniforms.uDetail.value = this.detailTex;
    // 光照图（和雾同样大小、按美术像素画的两张渲染贴图）：没有光照时就当处处只有环境光
    const glTex = (rt: Phaser.GameObjects.RenderTexture | null | undefined) => rt?.frame.source.glTexture ?? null;
    this.shader.uniforms.uLight.value = glTex(lighting?.main) ?? this.detailTex;
    this.shader.uniforms.uGlow.value = glTex(lighting?.glow) ?? this.detailTex;
    if (!lighting) this.shader.uniforms.uLit.value.z = 0;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(L.depth);
    // 没过小腿：inv = 「不是小腿的地方」（白），legs = 雾里只留小腿那一截
    this.inv = scene.make.renderTexture({ width: aw, height: ah }, false).setOrigin(0);
    this.legs = scene.add.renderTexture(0, 0, aw, ah).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(F.legs.depth);
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    if (L.occlude) {
      this.occ = scene.make.renderTexture({ width: aw, height: ah }, false).setOrigin(0);
      this.shader.uniforms.uOcc.value = this.occ.frame.source.glTexture;
      this.shader.uniforms.uOccOn.value = 1;
      this.legs.setVisible(false);
    } else this.shader.uniforms.uOcc.value = this.detailTex;
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => this.destroy());
  }

  /**
   * 换关 / 重开时收掉自己建的贴图（着色器、显示用的图跟着场景一起销毁）。
   * 注意：Phaser 销毁「画到贴图的着色器」时会留下一个 WebGL 错误码 1280（它查了一个不存在的深度附件，2026-11-28 实测，
   * 随便建一个再销毁都这样），不影响画面；以后查 WebGL 错误时别被它带偏
   */
  private destroy(): void {
    this.renderer.deleteTexture(this.tex);
    this.renderer.deleteTexture(this.detailTex);
    this.inv.destroy();
    this.stamp.destroy();
    this.occ?.destroy();
  }

  /**
   * 别的着色器要读这一帧雾有多浓（月光柱：雾浓的地方光柱更明显，2026-11-29）。
   * tex 的 R 通道 = 浓度 / dMax（G 是刚被推过的那部分，见 pack）；网格左上角在世界上的位置（美术像素），一格几个美术像素，网格几格
   */
  densityMap(): { tex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper; originArtX: number; originArtY: number; cellArt: number; gw: number; gh: number; dMax: number } {
    const F = FOG_FLUID;
    return { tex: this.tex, originArtX: this.ox * F.cellArt, originArtY: this.oy * F.cellArt, cellArt: F.cellArt, gw: this.gw, gh: this.gh, dMax: this.look.dMax };
  }

  private cx(wx: number): number {
    return wx / this.cellPx - this.ox;
  }

  private cy(wy: number): number {
    return wy / this.cellPx - this.oy;
  }

  private inWindow(cx: number, cy: number, pad: number): boolean {
    return cx > -pad && cy > -pad && cx < this.gw + pad && cy < this.gh + pad;
  }

  /**
   * (x, y) 周围 r 以内（世界像素）雾的平均浓淡（窗口外的格子不算；一格都不在窗口里 = 0）。
   * base = true：看原始浓淡（这里本来该有多浓，不算刚被推开、堆起来的）
   */
  densityNear(x: number, y: number, r: number, base = false): number {
    const c = this.cellPx;
    const cx = this.cx(x);
    const cy = this.cy(y);
    const rr = r / c;
    const field = base ? this.sim.base : this.sim.d;
    let sum = 0;
    let n = 0;
    for (let gy = Math.max(0, Math.floor(cy - rr)); gy <= Math.min(this.gh - 1, Math.ceil(cy + rr)); gy++) {
      for (let gx = Math.max(0, Math.floor(cx - rr)); gx <= Math.min(this.gw - 1, Math.ceil(cx + rr)); gx++) {
        if ((gx + 0.5 - cx) ** 2 + (gy + 0.5 - cy) ** 2 > rr * rr) continue;
        sum += field[gy * this.gw + gx];
        n++;
      }
    }
    return n > 0 ? sum / n : 0;
  }

  /**
   * 一个东西在雾里走（每帧调一次，key = 这个东西本身，用来记它上一帧在哪）：脚边的雾被往它走的方向带（打旋），
   * 身体把雾往两边挤开（堆在两边，过后流回来）。站着不动的不搅。radius 屏幕像素
   */
  mover(
    key: object,
    x: number,
    y: number,
    radius: number,
    P: { k: number; shove: { radiusMul: number; side: number; sideMax: number; fwd: number; k: number } },
    dt: number,
  ): void {
    if (dt <= 0) return;
    const p = this.prev.get(key);
    if (!p) {
      this.prev.set(key, { x, y });
      return;
    }
    const vx = (x - p.x) / dt;
    const vy = (y - p.y) / dt;
    p.x = x;
    p.y = y;
    const sp = Math.hypot(vx, vy);
    // 不动的不管；一帧窜出去老远的（传送、重开）也不算
    if (sp < 1 || sp > 4000) return;
    const cx = this.cx(x);
    const cy = this.cy(y);
    if (!this.inWindow(cx, cy, 0)) return;
    const c = this.cellPx;
    const r = (radius * this.look.stir.radiusMul) / c;
    this.sim.dragAlong(cx, cy, r, vx / c, vy / c, P.k);
    const S = P.shove;
    this.sim.shove(cx, cy, r * S.radiusMul, vx / sp, vy / sp, Math.min(S.sideMax, sp * S.side) / c, S.fwd, S.k);
  }

  /** 挥刀：以 (x, y) 为圆心、朝 dir、半径 reach、张角 arcDeg 的扇形里，雾被往外扇 */
  gust(x: number, y: number, dir: number, reach: number, arcDeg: number): void {
    const S = FOG_FLUID.slash;
    const ST = this.look.stir;
    const c = this.cellPx;
    const half = arcDeg / 2;
    const rad0 = (S.radius * ST.radiusMul) / c;
    // 推出 travel 像素：推的速度 × 推停下来要的时间（1 / pushDecay）
    const out = ((S.travel * ST.travelMul) / c) * (FOG_FLUID.sim.pushDecay ?? 8);
    for (let a = -half; a <= half + 0.01; a += S.stepDeg) {
      const rad = dir + a * DEG;
      const ux = Math.cos(rad);
      const uy = Math.sin(rad);
      for (const k of S.rings) {
        const cx = this.cx(x + ux * reach * k);
        const cy = this.cy(y + uy * reach * k);
        this.sim.impulse(cx, cy, rad0, (ux * S.speed) / c, (uy * S.speed) / c);
        this.sim.push(cx, cy, rad0, ux * out, uy * out, 1);
      }
    }
  }

  /** 一发子弹 / 一道直线的招：沿 (x0, y0) → (x1, y1) 一路带起往前的风 */
  shot(x0: number, y0: number, x1: number, y1: number): void {
    const S = FOG_FLUID.shot;
    const c = this.cellPx;
    const rad = (S.radius * this.look.stir.radiusMul) / c;
    const len = Math.hypot(x1 - x0, y1 - y0);
    if (len < 1) return;
    const ux = (x1 - x0) / len;
    const uy = (y1 - y0) / len;
    const n = Math.max(1, Math.ceil(len / S.stepPx));
    for (let i = 1; i <= n; i++) {
      const cx = this.cx(x0 + ((x1 - x0) * i) / n);
      const cy = this.cy(y0 + ((y1 - y0) * i) / n);
      this.sim.impulse(cx, cy, rad, (ux * S.speed) / c, (uy * S.speed) / c);
      this.sim.shove(cx, cy, rad, ux, uy, S.side / c, S.fwd, S.k);
    }
  }

  /**
   * 从一点往外喷雾（锻造室的蒸汽陷阱，2026-11-29）：半径 r（像素）里这一下添 amount 的浓淡，同时往外推 speed（像素 / 秒）。
   * 喷的那几秒每帧调一次（amount 按这一帧的量给）
   */
  emit(x: number, y: number, r: number, amount: number, speed: number): void {
    const c = this.cellPx;
    const cx = this.cx(x);
    const cy = this.cy(y);
    if (!this.inWindow(cx, cy, r / c)) return;
    this.sim.add(cx, cy, r / c, amount);
    this.sim.pushOut(cx, cy, (r * 1.6) / c, speed / c, 0.6);
  }

  /**
   * 冒毒气（2026-11-30，巨蛇的毒液池、第一关地上的毒池）：半径 r（像素）里这一下添 amount 的毒气（每帧调就按这一帧的量给），
   * speed > 0 时同时往外推一点（像 emit 那样冒出来）。毒气跟着雾的气流走，骑士、刀、爆炸照样搅得动它（FOG_FLUID.gas）
   */
  gas(x: number, y: number, r: number, amount: number, speed = 0): void {
    const c = this.cellPx;
    const cx = this.cx(x);
    const cy = this.cy(y);
    if (!this.inWindow(cx, cy, r / c)) return;
    this.sim.addGas(cx, cy, r / c, amount);
    if (speed > 0) this.sim.pushOut(cx, cy, (r * 1.4) / c, speed / c, 0.3);
  }

  /** 爆炸：中间的雾被掀到圈外堆成一圈、往外推一圈（圈边有几股强弱不一的气流），过后雾往稀处流回来。strength 0~1 */
  blast(x: number, y: number, radius: number, strength: number): void {
    const B = FOG_FLUID.blast;
    const c = this.cellPx;
    const R = Math.min(radius, B.maxRadius);
    const k = Phaser.Math.Clamp(strength, 0, 1);
    if (R <= 0 || k <= 0) return;
    const cx = this.cx(x);
    const cy = this.cy(y);
    if (!this.inWindow(cx, cy, R / c)) return;
    this.sim.pushOut(cx, cy, (R * B.pushFrac) / c, ((B.travel * R * k) / c) * (FOG_FLUID.sim.pushDecay ?? 8), 1);
    this.sim.burst(cx, cy, (R * B.burstFrac) / c, B.rate * k);
    for (let i = 0; i < B.jets; i++) {
      const rad = (i / B.jets) * Math.PI * 2 + this.rng.next() * 0.3;
      const m = (this.rng.range(B.jetSpeed[0], B.jetSpeed[1]) * k) / c;
      const rr = R * this.rng.range(B.jetRing[0], B.jetRing[1]);
      this.sim.impulse(this.cx(x + Math.cos(rad) * rr), this.cy(y + Math.sin(rad) * rr), B.jetRadius / c, Math.cos(rad) * m, Math.sin(rad) * m);
    }
    if (B.inrush > 0) this.pending.push({ t: B.inrushSec, x, y, r: R * B.inrushFrac, rate: -B.rate * k * B.inrush });
  }

  /** 每帧在镜头定下来之后调用一次（世界 dt：卡帧和慢动作时雾也慢下来） */
  update(dt: number): void {
    const F = FOG_FLUID;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const c = this.cellPx;
    const t0 = performance.now();
    const ox = Math.floor(cam.scrollX / c) - F.margin;
    const oy = Math.floor(cam.scrollY / c) - F.margin;
    const step = Math.min(Math.max(0, dt), F.maxDt);
    this.t += step;
    // 原始浓淡跟着世界走、慢慢飘；窗口跟着镜头按整格挪
    const B = F.base;
    fillFogBase(this.sim, this.noise, B.size, ox + this.t * B.driftX, oy + this.t * B.driftY, B.lo, B.hi, this.baseAmount);
    for (const src of this.sources) src.stamp(this.sim.base, this.gw, this.gh, ox, oy, c);
    if (!this.started) {
      this.started = true;
      this.sim.reset();
    } else {
      this.sim.shift(ox - this.ox, oy - this.oy);
    }
    this.ox = ox;
    this.oy = oy;
    for (let i = this.pending.length - 1; i >= 0; i--) {
      const p = this.pending[i];
      p.t -= step;
      if (p.t > 0) continue;
      this.sim.burst(this.cx(p.x), this.cy(p.y), p.r / c, p.rate);
      this.pending.splice(i, 1);
    }
    // 雾自己的气流按世界上的格子算（镜头动的时候气流不跟着跑）
    if (step > 0) this.sim.step(step, { ox, oy, t: this.t, drift: [-B.driftX, -B.driftY] });
    if (step > 0) {
      for (const src of this.sources) {
        const R = src.relax;
        if (R) this.sim.relax(this.cx(R.x), this.cy(R.y), R.r / c, 1 - Math.exp(-R.rate * step));
      }
    }
    this.sim.pack(this.bytes, this.look.dMax, F.gas.max);
    const gl = this.renderer.gl;
    this.tex.update(this.bytes, this.gw, this.gh, false, gl.CLAMP_TO_EDGE, gl.CLAMP_TO_EDGE, gl.LINEAR, gl.LINEAR, gl.RGBA);
    // 着色器这一帧要用的数：屏幕左上角在网格里 / 世界上的位置（都取过模，数不会越来越大）
    const U = this.shader.uniforms;
    const D = this.look.detail;
    const ax = Math.floor(cam.scrollX / s);
    const ay = Math.floor(cam.scrollY / s);
    U.uOrigin.value.x = ax - ox * F.cellArt;
    U.uOrigin.value.y = ay - oy * F.cellArt;
    U.uWorld.value.x = mod(ax, D.size);
    U.uWorld.value.y = mod(ay, D.size);
    // 第二张放大过：世界坐标先乘缩放再取模，镜头跨过一整张图的时候纹路才接得上
    U.uWorld2.value.x = mod(ax * D.scale2, D.size);
    U.uWorld2.value.y = mod(ay * D.scale2, D.size);
    U.uDetailOff.value.x = mod(Math.floor(this.t * D.drift1[0]), D.size);
    U.uDetailOff.value.y = mod(Math.floor(this.t * D.drift1[1]), D.size);
    U.uDetailOff2.value.x = mod(Math.floor(this.t * D.drift2[0]), D.size);
    U.uDetailOff2.value.y = mod(Math.floor(this.t * D.drift2[1]), D.size);
    if (this.clip) {
      U.uClip.value.x = (this.clip.cx - cam.scrollX) / s;
      U.uClip.value.y = (this.clip.cy - cam.scrollY) / s;
      U.uClip.value.z = this.clip.r / s;
    }
    this.lastMs = performance.now() - t0;
  }

  /**
   * 没过小腿（每帧在所有角色都摆好以后调用）：每个站着的东西最下面那一截，再盖一层地上的雾。
   * 做法只用「叠画」和「整批擦除」（这两样是验证过能用的）：先铺一张全白、把小腿那一截擦掉 = 「不是小腿的地方」；
   * 再把雾画一份、拿它去擦，剩下的就是小腿上的雾
   */
  wade(casters: readonly FogWader[]): void {
    if (this.occ) {
      this.occlude(casters);
      return;
    }
    const K = FOG_FLUID.legs;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const inv = this.inv;
    const legs = this.legs;
    const stamp = this.stamp;
    let n = 0;
    inv.fill(0xffffff, 1);
    inv.beginDraw();
    for (const c of casters) {
      const sp = c.sprite;
      if (!sp.visible || !sp.active) continue;
      const fx = c.x ?? sp.x;
      const fy = c.y ?? sp.y;
      // 不再看脚下的雾够不够浓（原来比 minDensity 淡就不盖）：骑士自己把脚下的雾推开，浓度老在门槛上下，
      // 小腿上的雾一帧有一帧没有（2026-11-28 Jacky：「雾气在和这个角色接触的这个部分会疯狂的频闪」；实测正常跑 10 秒开关 22 次，
      // 常常只亮一帧）。没雾的地方盖上去的本来就是空的，不用门槛
      if (fx < view.x - 80 || fx > view.right + 80 || fy < view.y - 40 || fy > view.bottom + 160) continue;
      const fr = sp.frame;
      const sx = Math.abs(sp.scaleX) / s;
      const sy = Math.abs(sp.scaleY) / s;
      if (sy <= 0) continue;
      const feet = frameFeet(fr);
      // 贴图里的几行 = 美术像素的几行 ÷ 这张图放大了几倍
      const knee = Math.max(2, Math.round(K.kneeArt / sy));
      const up = Math.round(knee * K.upperFrac);
      const px = Math.round((sp.x - cam.scrollX) / s);
      const py = Math.round((sp.y - cam.scrollY) / s);
      stamp.setTexture(sp.texture.key, fr.name).setOrigin(sp.originX, sp.originY).setFlipX(sp.flipX).setTintFill(0xffffff).setScale(sx, sy);
      // 靠下那一段整个盖住，靠上那一段盖一半（越往上越淡）
      stamp.setCrop(0, feet - (knee - up), fr.width, knee - up).setAlpha(1);
      inv.batchDraw(stamp, px, py);
      if (up > 0) {
        stamp.setCrop(0, feet - knee, fr.width, up).setAlpha(K.upperAlpha);
        inv.batchDraw(stamp, px, py);
      }
      n++;
    }
    inv.endDraw(true);
    legs.clear();
    if (n === 0) return;
    const img = this.image;
    legs.beginDraw();
    img.setScale(1);
    for (let i = 0; i < K.passes; i++) legs.batchDraw(img, 0, 0);
    img.setScale(s);
    legs.endDraw(false);
    legs.beginDraw();
    legs.batchDraw(inv, 0, 0);
    legs.endDraw(true);
  }

  /**
   * 雾画在角色上面的关（look.occlude，锻造室的蒸汽）：每个站着的东西的剪影画进 occ，颜色记它的脚底在屏幕第几行（美术像素，+256 免得负数；
   * R = 低 8 位、G = 高 8 位），从后往前画（前面的盖住后面的）。着色器拿这张图判断：这个像素上的东西背后的雾不盖它
   */
  private occlude(casters: readonly FogWader[]): void {
    const occ = this.occ!;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const stamp = this.stamp;
    const list = casters
      .filter((c) => c.sprite.visible && c.sprite.active)
      .map((c) => ({ c, fy: c.y ?? c.sprite.y }))
      .filter(({ c, fy }) => {
        const fx = c.x ?? c.sprite.x;
        return fx > view.x - 300 && fx < view.right + 300 && fy > view.y - 40 && fy < view.bottom + 400;
      })
      .sort((a, b) => a.fy - b.fy);
    occ.clear();
    if (list.length === 0) return;
    occ.beginDraw();
    for (const { c, fy } of list) {
      const sp = c.sprite;
      const fr = sp.frame;
      const sx = Math.abs(sp.scaleX) / s;
      const sy = Math.abs(sp.scaleY) / s;
      if (sy <= 0) continue;
      const row = Math.max(0, Math.min(65535, Math.round((fy - cam.scrollY) / s) + 256));
      const px = Math.round((sp.x - cam.scrollX) / s);
      const py = Math.round((sp.y - cam.scrollY) / s);
      stamp.setTexture(sp.texture.key, fr.name).setOrigin(sp.originX, sp.originY).setFlipX(sp.flipX).setScale(sx, sy).setRotation(sp.rotation)
        .setTintFill(((row & 255) << 16) | ((row >> 8) << 8)).setAlpha(1);
      stamp.setCrop();
      occ.batchDraw(stamp, px, py);
    }
    occ.endDraw();
    stamp.setRotation(0);
  }
}

import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import { ART } from './assets';
import { even, keepFramebuffer } from './pixelLayer';

/**
 * 第二关的铁水（地图外的铁水湖、圆池、水渠都是它；2026-11-29 重做，方案 docs/调研/铁水重做.md，数在 FORGE.melt）：
 * 一个着色器按美术像素直接算出铁水面，再放大 2 倍贴在镜头上。湖跟着镜头动得慢一点（FORGE.sea.parallax，看着在平台下面很远），
 * 圆池、水渠那一份视差 1、贴着地面，用遮罩裁成灌满的形状。三处同一套画法，只差多烫（FORGE.melt.temp）。
 * ① 液面：顺着流向拉长、扭过（域扭曲）的噪声做冷热起伏，再叠一层脊状噪声出一丝丝亮流纹；
 * ② 渣块：两种大小的 Voronoi 格，一部分结壳（越凉越多），壳比格子缩一圈、缩多少随处变（块边参差、块之间露铁水），近黑，块边最外一格烧亮；
 *    渣块和液面一起顺流漂（每块自己漂、形状一路在变，不是整张图滑——Jacky 看过样张认了）；
 * ③ 8 档颜色，档边 4×4 网点；
 * ④ 冒泡（这里排在哪冒、什么时候冒，着色器画）：鼓起亮包（外圈一圈暗）→ 破开荡一圈亮环 → 中间亮一下暗回去；破开那一下通知外面崩火星、打暖光。
 * 水渠的流向按「流向图」：每个渠格子一个方向（铁水从圆池流出去的先后），圆池里慢慢往一个方向转。
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uNoise;
uniform sampler2D uMap;
uniform vec2 uView;
uniform float uTime;
uniform vec4 uFlow;
uniform vec4 uSurf;
uniform vec4 uMapK;
uniform vec4 uK;
uniform vec4 uB[8];
uniform float uBL[8];
uniform float uE[7];
uniform vec3 uTone[8];

float vn(vec2 v, float s) { return texture2D(uNoise, (v + vec2(s * 17.31, s * 29.17)) * uK.x).r; }
float fbm(vec2 v, float s) { return vn(v, s) * 0.6 + vn(v * 2.1, s + 7.0) * 0.3 + vn(v * 4.3, s + 13.0) * 0.1; }
float h21(vec2 c, float s) { return fract(sin(dot(c, vec2(127.1, 311.7)) + s * 74.7) * 43758.5453); }
float m2(vec2 a) { return mod(2.0 * a.x + 3.0 * a.y, 4.0); }
float bayer(vec2 p) { vec2 a = mod(p, 4.0); return (4.0 * m2(mod(a, 2.0)) + m2(floor(a / 2.0)) + 0.5) / 16.0; }

// 渣块：x = 有没有、y = 离块边多远（美术像素）、z = 这一块的编号（0–1）
vec3 raft(vec2 f, vec2 q, vec2 p, float sc, float cover, float seed, float T) {
  vec2 g = (f + (q - 0.5) * sc * 0.8) / sc;
  vec2 c = floor(g);
  float f1 = 9.0;
  float f2 = 9.0;
  float id = 0.0;
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      vec2 cc = c + vec2(float(i), float(j));
      vec2 pt = cc + 0.1 + 0.8 * vec2(h21(cc, seed), h21(cc, seed + 1.0));
      float d = distance(g, pt);
      if (d < f1) { f2 = f1; f1 = d; id = h21(cc, seed + 2.0); }
      else if (d < f2) { f2 = d; }
    }
  }
  if (id > cover) return vec3(0.0);
  // 块比格子小一圈，缩多少按钉在原地的噪声变：块漂过去形状一路在变
  float edge = (f2 - f1) * sc - (1.5 + 5.0 * fbm(p * 0.12 + vec2(seed, 0.0), seed + 5.0) * (0.4 + T));
  return edge > 0.0 ? vec3(1.0, edge, id) : vec3(0.0);
}

void main() {
  vec2 p = uView + floor(gl_FragCoord.xy);
  float t = uTime;
  vec2 dir = uFlow.xy;
  float spd = uFlow.z;
  float T = uFlow.w;
  float rsc = 1.0;
  // 圆池、水渠：这一格在哪条渠上、往哪流（流向图）；不在渠上就是圆池（uFlow 就是圆池的）
  if (uSurf.x > 0.5) {
    vec2 ci = floor((p - uMapK.xy) / uMapK.z);
    vec4 m = texture2D(uMap, (ci + 0.5) / uMapK.w);
    if (m.a > 0.5) { dir = normalize(m.rg * 2.0 - 1.0); spd = uSurf.z; T = uSurf.w; rsc = uK.z; }
  }
  // 顺流的坐标：fx 沿着流向（往前漂），fy 横着
  vec2 side = vec2(-dir.y, dir.x);
  float fx = dot(p, dir) - spd * t;
  float fy = dot(p, side);
  // ① 液面
  float qx = fbm(vec2(fx * 0.025 + t * 0.04, fy * 0.06), 3.0);
  float qy = fbm(vec2(fx * 0.025, fy * 0.06 - t * 0.04), 9.0);
  float liq = fbm(vec2(fx * 0.022 + qx * 1.6, fy * 0.08 + qy * 1.6), 17.0);
  float streak = 1.0 - min(1.0, abs(fbm(vec2(fx * 0.035 + qx * 2.2, fy * 0.16 + qy * 2.2), 29.0) - 0.5) * 9.0);
  float heat = 0.56 + T * 0.26 + (liq - 0.5) * 0.55 + streak * 0.22;
  // ② 渣块
  float cover = 0.75 - T * 0.65;
  vec2 f = vec2(fx, fy);
  vec2 q = vec2(qx, qy);
  vec3 r = raft(f, q, p, 30.0 * rsc, cover, 101.0, T);
  if (r.x < 0.5) r = raft(f, q, p, 13.0 * rsc, cover * 0.8, 201.0, T);
  if (r.x > 0.5) {
    float crust = 0.06 + 0.1 * fbm(f * 0.07, 61.0) + 0.05 * r.z;
    float rim = max(0.0, 1.0 - r.y / 3.2);
    heat = crust + (min(heat, 0.85) - crust) * rim * rim;
    if (r.y < 1.1) heat = max(heat, 0.8 + 0.1 * T);
  }
  // ④ 冒泡
  for (int i = 0; i < 8; i++) {
    float life = uBL[i];
    if (life <= 0.0) continue;
    vec4 b = uB[i];
    float age = t - b.w;
    if (age < 0.0 || age > life) continue;
    float rr = length(vec2(p.x - b.x, (p.y - b.y) * 1.2));
    float k = age / life;
    if (k < uK.y) {
      float R = b.z * (0.35 + (k / uK.y) * 0.65);
      if (rr < R) heat = max(heat, 0.72 + 0.28 * (1.0 - rr / R));
      else if (rr < R + 1.3) heat = min(heat, 0.2);
    } else {
      float kk = (k - uK.y) / (1.0 - uK.y);
      float R = b.z * (1.0 + kk * 1.5);
      if (abs(rr - R) < 1.1) heat = max(heat, 0.9 - kk * 0.45);
      else if (rr < R * 0.7) heat = max(heat, (0.95 - kk * 0.55) * (1.0 - (rr / (R * 0.7)) * 0.6));
    }
  }
  heat = clamp(heat, 0.0, 1.0);
  // ③ 落到哪一档，档边网点
  float d = bayer(p);
  int bi = 7;
  for (int i = 0; i < 7; i++) {
    float lo = uE[i] - DITHER;
    float hi = uE[i] + DITHER;
    if (heat < lo) { bi = i; break; }
    if (heat < hi) { bi = (heat - lo) / (hi - lo) > d ? i + 1 : i; break; }
  }
  vec3 col = uTone[0];
  for (int i = 1; i < 8; i++) { if (i == bi) col = uTone[i]; }
  gl_FragColor = vec4(col, 1.0);
}
`;

let serial = 0;

/** 冒的泡：中心（这一层的美术像素）、半径、几时冒、活多久、哪种铁水、破了没 */
interface Bubble {
  x: number;
  y: number;
  r: number;
  t0: number;
  life: number;
  kind: MeltKind;
  popped: boolean;
}

/** 哪种铁水（多烫、冒泡多勤、泡多大不一样） */
export type MeltKind = 'lake' | 'pool' | 'channel';

/** 水渠的流向图：每个渠格子（64 × 64 屏幕像素）往哪流；格子编号从 (ox, oy) 那一格（世界坐标）算起，size × size 格 */
export interface FlowMap {
  ox: number;
  oy: number;
  cell: number;
  size: number;
  /** size × size，每格 [dx, dy]（单位向量；不在渠上是 null） */
  dirs: ([number, number] | null)[];
}

export interface SeaOpts {
  parallax: number;
  depth: number;
  /** 有没有漂尸（只有湖有） */
  extras: boolean;
  /** 圆池、水渠那一份：渠的流向图（没有 = 湖） */
  map?: FlowMap;
  /** 世界坐标这一点露出来的是哪种铁水（冒泡只冒在这里）；不给 = 不冒泡 */
  where?: (x: number, y: number) => MeltKind | null;
  /** 泡破开那一下（世界坐标）：崩火星、打暖光 */
  onPop?: (x: number, y: number, kind: MeltKind) => void;
}

const hex = (s: string): { x: number; y: number; z: number } => {
  const v = parseInt(s.replace('#', ''), 16);
  return { x: ((v >> 16) & 255) / 255, y: ((v >> 8) & 255) / 255, z: (v & 255) / 255 };
};

export class ForgeSea {
  private readonly renderer: Phaser.Renderer.WebGL.WebGLRenderer;
  private readonly noiseTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly mapTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper | null = null;
  private readonly shader: Phaser.GameObjects.Shader;
  /** 显示铁水的那张图（贴在镜头上）；圆池、水渠那一份用遮罩裁成灌满的形状 */
  readonly image: Phaser.GameObjects.Image;
  private readonly par: number;
  private readonly depth: number;
  private readonly extras: boolean;
  private readonly opts: SeaOpts;
  private readonly bubbles: Bubble[] = [];
  private readonly bufB = new Float32Array(32);
  private readonly bufL = new Float32Array(8);
  private spawnAcc = 0;
  /** 正在漂的尸体：图、每秒往哪边漂多快（视差空间里的像素） */
  private readonly floats: { im: Phaser.GameObjects.Image; vx: number; fps: number; frames: number }[] = [];
  /** 离下一具还有多久；上一帧的世界时间 */
  private floatWait = 8;
  private lastT = 0;

  /**
   * 不是 WebGL 就不建，返回 null（调用的地方照旧画平涂）。opts 不给 = 地图外的铁水湖；圆池、水渠里的铁水用同一套画法
   * （「相似材质要有相同的物理效果」），只是 parallax 1（贴着地面）、画在地面那一层、带流向图、没有漂尸
   */
  static make(scene: Phaser.Scene, opts?: Partial<SeaOpts>): ForgeSea | null {
    if (!(scene.renderer instanceof Phaser.Renderer.WebGL.WebGLRenderer)) return null;
    return new ForgeSea(scene, { parallax: FORGE.sea.parallax, depth: FORGE.sea.depth, extras: true, ...opts });
  }

  private constructor(private readonly scene: Phaser.Scene, opts: SeaOpts) {
    const M = FORGE.melt;
    this.opts = opts;
    this.par = opts.parallax;
    this.depth = opts.depth;
    this.extras = opts.extras;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s) + 2;
    const ah = even(height / s) + 2;
    this.renderer = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const r = this.renderer;
    const gl = r.gl;
    // 噪声图：一张可平铺的值噪声（bumps 个起伏），着色器里按「一个起伏 = 1」取
    const N = M.noise.size;
    const nz = makeFogNoise(N, new Rng(M.noise.seed), [[M.noise.bumps, 1]]);
    const nb = new Uint8Array(N * N * 4);
    for (let i = 0; i < nz.length; i++) {
      const v = Math.round(nz[i] * 255);
      nb[i * 4] = v;
      nb[i * 4 + 1] = v;
      nb[i * 4 + 2] = v;
      nb[i * 4 + 3] = 255;
    }
    this.noiseTex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, nb, N, N, false);
    // 流向图：每格 rg = 方向（0–1 编码），a = 在不在渠上
    const fm = opts.map;
    if (fm) {
      const mb = new Uint8Array(fm.size * fm.size * 4);
      fm.dirs.forEach((d, i) => {
        if (!d) return;
        mb[i * 4] = Math.round((d[0] * 0.5 + 0.5) * 255);
        mb[i * 4 + 1] = Math.round((d[1] * 0.5 + 0.5) * 255);
        mb[i * 4 + 3] = 255;
      });
      this.mapTex = r.createTexture2D(0, gl.NEAREST, gl.NEAREST, gl.CLAMP_TO_EDGE, gl.CLAMP_TO_EDGE, gl.RGBA, mb, fm.size, fm.size, false);
    }
    const [lx, ly] = M.flow.lake;
    const ll = Math.hypot(lx, ly) || 1;
    const [px, py] = M.flow.pool;
    const pl = Math.hypot(px, py) || 1;
    const tones = new Float32Array(24);
    M.tones.forEach((c, i) => {
      const v = hex(c);
      tones[i * 3] = v.x;
      tones[i * 3 + 1] = v.y;
      tones[i * 3 + 2] = v.z;
    });
    const key = `forge_sea_${serial++}`;
    const frag = FRAG.replace(/DITHER/g, M.dither.toFixed(4));
    const base = new Phaser.Display.BaseShader(key, frag, undefined, {
      uNoise: { type: 'sampler2D', value: null },
      uMap: { type: 'sampler2D', value: null },
      uView: { type: '2f', value: { x: 0, y: 0 } },
      uTime: { type: '1f', value: 0 },
      // 湖：流向、快慢、多烫；圆池、水渠：x = 有流向图，y = 圆池转多快，z = 水渠流多快，w = 水渠多烫（圆池多烫放在 uFlow.w）
      uFlow: fm ? { type: '4f', value: { x: px / pl, y: py / pl, z: pl, w: M.temp.pool } } : { type: '4f', value: { x: lx / ll, y: ly / ll, z: ll, w: M.temp.lake } },
      uSurf: { type: '4f', value: { x: fm ? 1 : 0, y: pl, z: M.flow.channel, w: M.temp.channel } },
      uMapK: { type: '4f', value: fm ? { x: fm.ox / s, y: fm.oy / s, z: fm.cell / s, w: fm.size } : { x: 0, y: 0, z: 1, w: 1 } },
      // x = 噪声图上一个起伏占多少（1 / bumps），y = 泡第几成破开，z = 水渠里的渣块缩成几成大（渠窄）
      uK: { type: '4f', value: { x: 1 / M.noise.bumps, y: M.bubbles.pop, z: M.raftScale.channel, w: 0 } },
      uB: { type: '4fv', value: this.bufB },
      uBL: { type: '1fv', value: this.bufL },
      uE: { type: '1fv', value: new Float32Array(M.edges) },
      uTone: { type: '3fv', value: tones },
    });
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(this.depth - 0.0005).setScrollFactor(0);
    this.shader.uniforms.uNoise.value = this.noiseTex;
    this.shader.uniforms.uMap.value = this.mapTex ?? this.noiseTex;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScale(s).setScrollFactor(0).setDepth(this.depth);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      scene.events.off(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
      this.renderer.deleteTexture(this.noiseTex);
      if (this.mapTex) this.renderer.deleteTexture(this.mapTex);
    });
    // 对位每帧画之前做（镜头这时已经定了）：?view 静态地图观察器不走关卡的 render，铁水照样跟着镜头
    scene.events.on(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
  }

  /** 这一层的美术像素 ↔ 世界坐标：视差 p 的层，世界 = 层 × 2 + 镜头 × (1 − p) */
  private toWorld(ax: number, ay: number): { x: number; y: number } {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    return { x: ax * s + cam.scrollX * (1 - this.par), y: ay * s + cam.scrollY * (1 - this.par) };
  }

  /** 铁水面对到视差位置（每帧画之前；镜头不缩放，FEEL.speed.zoomPerGear = 0。?view 观察器会把贴在镜头上的层都藏起来） */
  private place(): void {
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    // 视差 p 的东西：铁水坐标 X 画在 X − 镜头 × p 的地方；画面左上角往外多算一格
    const sx = cam.scrollX * this.par;
    const sy = cam.scrollY * this.par;
    const ix = Math.floor(sx / s) - 1;
    const iy = Math.floor(sy / s) - 1;
    this.image.setPosition(Math.round(ix * s - sx), Math.round(iy * s - sy));
    const U = this.shader.uniforms;
    U.uView.value.x = ix;
    U.uView.value.y = iy;
  }

  /** 圆池、水渠那一份：遮罩里什么都没有的时候连着色器一起不画 */
  setShown(on: boolean): void {
    this.image.setVisible(on);
    this.shader.setVisible(on);
  }

  /** 这一点（这一层的美术像素）往哪流、流多快（美术像素 / 秒） */
  private flowAt(ax: number, ay: number): { x: number; y: number; v: number } {
    const M = FORGE.melt;
    const fm = this.opts.map;
    if (!fm) {
      const [x, y] = M.flow.lake;
      const l = Math.hypot(x, y) || 1;
      return { x: x / l, y: y / l, v: l };
    }
    const s = PIXEL.scale;
    const cx = Math.floor((ax * s - fm.ox) / fm.cell);
    const cy = Math.floor((ay * s - fm.oy) / fm.cell);
    const d = cx >= 0 && cy >= 0 && cx < fm.size && cy < fm.size ? fm.dirs[cy * fm.size + cx] : null;
    if (d) return { x: d[0], y: d[1], v: M.flow.channel };
    const [x, y] = M.flow.pool;
    const l = Math.hypot(x, y) || 1;
    return { x: x / l, y: y / l, v: l };
  }

  /** 每帧（t = 世界时间，暂停、慢动作跟着停）：推时间、冒泡、偶尔漂过一具尸体 */
  update(t: number): void {
    const dt = t - this.lastT;
    if (this.extras) this.drift(dt, t);
    this.lastT = t;
    this.shader.uniforms.uTime.value = t;
    this.bubble(dt, t);
  }

  /**
   * 冒泡：每秒在画面里随机挑几个点，是铁水（where）就按这种铁水冒得多勤决定冒不冒（rate = 整屏都是它时一秒几个，
   * 所以露出来越多冒得越多）；泡跟着液面漂；破开那一下通知外面（onPop）
   */
  private bubble(dt: number, t: number): void {
    const where = this.opts.where;
    const B = FORGE.melt.bubbles;
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    if (dt > 0 && dt < 1) {
      for (const b of this.bubbles) {
        const f = this.flowAt(b.x, b.y);
        b.x += f.x * f.v * dt;
        b.y += f.y * f.v * dt;
        if (!b.popped && t - b.t0 >= b.life * B.pop) {
          b.popped = true;
          const w = this.toWorld(b.x, b.y);
          this.opts.onPop?.(w.x, w.y, b.kind);
        }
      }
      for (let i = this.bubbles.length - 1; i >= 0; i--) if (t - this.bubbles[i].t0 > this.bubbles[i].life) this.bubbles.splice(i, 1);
      if (where && this.image.visible) {
        // 每秒试 tries 个点；某种铁水冒的概率 = rate / tries
        const tries = 60;
        this.spawnAcc += tries * dt;
        while (this.spawnAcc >= 1) {
          this.spawnAcc -= 1;
          if (this.bubbles.length >= B.max) continue;
          const wx = cam.scrollX + Math.random() * cam.width;
          const wy = cam.scrollY + Math.random() * cam.height;
          const kind = where(wx, wy);
          if (!kind || Math.random() > B.rate[kind] / tries) continue;
          const [r0, r1] = B.r[kind];
          const [l0, l1] = B.life;
          this.bubbles.push({
            x: Math.round((wx - cam.scrollX * (1 - this.par)) / s),
            y: Math.round((wy - cam.scrollY * (1 - this.par)) / s),
            r: r0 + Math.random() * (r1 - r0),
            t0: t,
            life: l0 + Math.random() * (l1 - l0),
            kind,
            popped: false,
          });
        }
      }
    }
    this.bufL.fill(0);
    this.bubbles.forEach((b, i) => {
      this.bufB[i * 4] = Math.round(b.x);
      this.bufB[i * 4 + 1] = Math.round(b.y);
      this.bufB[i * 4 + 2] = b.r;
      this.bufB[i * 4 + 3] = b.t0;
      this.bufL[i] = b.life;
    });
  }

  /**
   * 漂尸：隔一阵从画面左边或右边外面出来一具，慢慢漂过去，漂出画面就收掉。和铁水同一个视差（放在视差空间里），
   * 所以会从平台下面穿过去（被地板挡住），只在铁水露出来的地方看得到
   */
  private drift(dt: number, t: number): void {
    if (dt <= 0 || dt > 1) return;
    const C = FORGE.sea.corpses;
    const cam = this.scene.cameras.main;
    const p = FORGE.sea.parallax;
    const vx0 = cam.scrollX * p;
    const vy0 = cam.scrollY * p;
    for (let i = this.floats.length - 1; i >= 0; i--) {
      const c = this.floats[i];
      c.im.x += c.vx * dt;
      c.im.setFrame(Math.floor(t * c.fps + c.im.y * 0.01) % c.frames);
      if (c.im.x < vx0 - 300 || c.im.x > vx0 + cam.width + 300) {
        c.im.destroy();
        this.floats.splice(i, 1);
      }
    }
    this.floatWait -= dt;
    if (this.floatWait > 0 || this.floats.length >= C.max) return;
    this.floatWait = C.every[0] + Math.random() * (C.every[1] - C.every[0]);
    const keys = C.keys.filter((k) => this.scene.textures.exists(k));
    if (keys.length === 0) return;
    const key = keys[Math.floor(Math.random() * keys.length)];
    const a = ART.get(key) as { frames?: number; fps?: number } | undefined;
    const fromLeft = Math.random() < 0.5;
    const x = fromLeft ? vx0 - 120 : vx0 + cam.width + 120;
    const y = vy0 + 80 + Math.random() * (cam.height - 160);
    const im = this.scene.add.image(Math.round(x / 2) * 2, Math.round(y / 2) * 2, key, 0).setScale(2).setScrollFactor(p).setDepth(FORGE.sea.depth + 0.15).setFlipX(Math.random() < 0.5);
    this.floats.push({ im, vx: fromLeft ? C.speed : -C.speed, fps: a?.fps ?? 2, frames: a?.frames ?? 1 });
  }

  destroy(): void {
    for (const c of this.floats) c.im.destroy();
    this.scene.events.off(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
    this.shader.destroy();
    this.image.destroy();
  }
}

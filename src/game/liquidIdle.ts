import Phaser from 'phaser';
import { LIQUID_IDLE, PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import { even, keepFramebuffer } from './pixelLayer';

/**
 * 液面待机动效的着色器（按美术像素出图，每个输出像素 = 液体图的一个像素）。三层，都只换颜色、不挪形状：
 * ① 起伏：两层慢慢顺风飘的噪声叠起来，高的地方换亮一档、低的地方换暗一档（只用毒液图里原有的颜色），档边用 4×4 网点；
 * ② 涟漪：一个个格子跟着风整格整格地挪，格子里偶尔冒一道 1 像素高的亮短线——冒出来、拉长、中间断开、缩没（Slynyrd 画水面波光的画法）；
 * ③ 岸边轻拍：离岸 2～N 格的像素按「往岸外是哪边」取里边或外边邻居的颜色，深色边带一格一格地进退，一波波沿岸走（最外一圈不动）。
 * 积水没有自己的颜色（画在地面里），只叠半透明的亮档 / 暗档 / 涟漪线。
 * 只输出变了的像素（其余全透明），盖在静态的毒液图上面；液面形状、判定、倒影、血落液面都不受影响。
 * gl_FragCoord 的第 0 行显示出来是这张图最上面一行（和雾一样，2026-11-28 实测）。
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uAcid;
uniform sampler2D uWater;
uniform sampler2D uNoise;
uniform vec2 uTex;
uniform vec2 uView;
uniform float uT;
uniform vec2 uHas;
uniform float uN;
uniform vec3 uSwellA;
uniform vec3 uSwellB;
uniform vec4 uSwellK;
uniform vec2 uLineShift;
uniform vec4 uLineCell;
uniform vec4 uLineLen;
uniform vec4 uLineLife;
uniform vec4 uShore;
uniform vec3 uBody;
uniform vec3 uMid;
uniform vec3 uBright;
uniform vec3 uGlint;
uniform vec4 uWaterHi;
uniform vec4 uWaterLine;
uniform vec2 uWaterK;

float bayer2(vec2 a) { a = floor(a); return fract(a.x / 2.0 + a.y * a.y * 0.75); }
float bayer4(vec2 a) { return bayer2(0.5 * a) * 0.25 + bayer2(a); }
float hash(vec2 c) { return fract(sin(dot(c, vec2(127.1, 311.7))) * 43758.5453); }
bool onTex(vec2 q) { return q.x >= 0.0 && q.y >= 0.0 && q.x < uTex.x && q.y < uTex.y; }
float inA(vec2 q) { return onTex(q) ? step(0.5, texture2D(uAcid, (q + 0.5) / uTex).a) : 0.0; }
float inW(vec2 q) { return onTex(q) ? step(0.5, texture2D(uWater, (q + 0.5) / uTex).a) : 0.0; }
vec3 colA(vec2 q) { return texture2D(uAcid, (q + 0.5) / uTex).rgb; }
float noiseAt(vec2 q) { return texture2D(uNoise, q / uN).r; }

// 起伏：两层噪声（各自顺风飘）叠起来，1 = 亮档，-1 = 暗档，0 = 不变
float swell(vec2 p, vec2 extra) {
  float n = noiseAt((p - uSwellA.xy) / uSwellA.z + extra) * 0.6 + noiseAt((p - uSwellB.xy) / uSwellB.z + extra + vec2(31.0, 7.0)) * 0.4;
  float th = (bayer4(mod(p, 4.0)) - 0.5) * uSwellK.z;
  if (n + th > uSwellK.x) return 1.0;
  if (n + th < uSwellK.y) return -1.0;
  return 0.0;
}

// 涟漪线：0 = 没有，1 = 亮线，2 = 线正中的闪点
float ripple(vec2 p, float seed) {
  vec2 q = p - uLineShift;
  vec2 cell = floor(q / uLineCell.xy);
  vec2 loc = q - cell * uLineCell.xy;
  vec2 cm = mod(cell, 64.0) + seed;
  if (hash(cm) >= uLineCell.z) return 0.0;
  float per = mix(uLineLen.z, uLineLen.w, hash(cm + 3.1));
  float u = fract(uT / per + hash(cm + 7.7));
  if (u >= uLineLife.x) return 0.0;
  float v = u / uLineLife.x;
  float len = floor(mix(uLineLen.x, uLineLen.y, hash(cm + 11.3)) + 0.5);
  float hl = floor(len * sin(3.14159 * v) * 0.5 + 0.5);
  float margin = floor(uLineLen.y * 0.5) + 1.0;
  float cx = floor(mix(margin, uLineCell.x - margin, hash(cm + 5.9)));
  float cy = floor(mix(1.0, uLineCell.y - 2.0, hash(cm + 2.3)) + 0.5);
  if (abs(loc.y - cy) > 0.5) return 0.0;
  float dx = abs(loc.x - cx);
  if (dx > hl) return 0.0;
  // 后半截从中间断开，缺口越来越宽
  float gap = v > uLineLife.y ? floor((v - uLineLife.y) / (1.0 - uLineLife.y) * (hl + 1.0)) : 0.0;
  if (gap > 0.5 && dx < gap) return 0.0;
  if (dx < 0.5 && v > uLineLife.z && v < uLineLife.w) return 2.0;
  return 1.0;
}

void main() {
  vec2 p = uView + floor(gl_FragCoord.xy);
  if (uHas.x > 0.5 && inA(p) > 0.5) {
    vec3 col0 = colA(p);
    vec3 col = col0;
    // 离岸多远（1 = 最外一圈）、往岸外是哪边
    float depth = 7.0;
    vec2 nout = vec2(0.0);
    for (int r = 1; r <= 6; r++) {
      float fr = float(r);
      vec2 acc = vec2(0.0);
      float miss = 0.0;
      for (int k = 0; k < 8; k++) {
        float ang = float(k) * 0.785398;
        vec2 d = floor(vec2(cos(ang), sin(ang)) * fr + 0.5);
        float o = 1.0 - inA(p + d);
        acc += d * o;
        miss += o;
      }
      if (miss > 0.0) { depth = fr; nout = acc; break; }
    }
    // ③ 岸边轻拍
    if (depth >= 2.0 && depth <= uShore.w) {
      float ph = noiseAt(p / uShore.x + vec2(17.0, 5.0)) * 12.566;
      float w = sin(uT * 6.28318 * uShore.y + ph);
      float off = w > uShore.z ? 1.0 : (w < -uShore.z ? -1.0 : 0.0);
      if (off != 0.0) {
        vec2 st = floor(nout / max(length(nout), 0.001) + 0.5);
        vec2 src = p - st * off;
        if (inA(src) > 0.5) col = colA(src);
      }
    }
    // 液面那一大片、和它外面那圈稍暗的：两样都会起伏、出涟漪（池子大多是边带，只算液面的话中间能动的地方很小）
    bool body = distance(col, uBody) < 0.03;
    bool mid = distance(col, uMid) < 0.03;
    // ① 起伏：液面高的亮一档、低的暗一档；外圈只会被涌上来的亮一档
    if ((body || mid) && depth > uSwellK.w) {
      float sw = swell(p, vec2(0.0));
      if (body) { if (sw > 0.5) col = uBright; else if (sw < -0.5) col = uMid; }
      else if (sw > 0.5) col = uBody;
    }
    // ② 涟漪：亮一档，正中闪一下
    if ((body || mid) && depth > uLineCell.w) {
      float rp = ripple(p, 0.0);
      if (rp > 1.5) col = uGlint;
      else if (rp > 0.5) col = body ? uBright : uBody;
    }
    gl_FragColor = distance(col, col0) > 0.004 ? vec4(col, 1.0) : vec4(0.0);
    return;
  }
  if (uHas.y > 0.5 && inW(p) > 0.5) {
    float wd = 4.0;
    for (int r = 1; r <= 3; r++) {
      float fr = float(r);
      float o = 4.0 - inW(p + vec2(fr, 0.0)) - inW(p - vec2(fr, 0.0)) - inW(p + vec2(0.0, fr)) - inW(p - vec2(0.0, fr));
      if (o > 0.0) { wd = fr; break; }
    }
    if (wd > uWaterK.y) {
      float rp = ripple(p, 100.0);
      if (rp > 0.5) { float a = uWaterLine.a * (rp > 1.5 ? 1.4 : 1.0); gl_FragColor = vec4(uWaterLine.rgb * a, a); return; }
      float sw = swell(p, vec2(9.0, 23.0));
      if (sw > 0.5) { gl_FragColor = vec4(uWaterHi.rgb * uWaterHi.a, uWaterHi.a); return; }
      if (sw < -0.5) { gl_FragColor = vec4(0.0, 0.0, 0.0, uWaterK.x); return; }
    }
  }
  gl_FragColor = vec4(0.0);
}
`;

let serial = 0;
const DEG = Math.PI / 180;
const mod = (v: number, m: number): number => ((v % m) + m) % m;
const rgb = (v: number): { x: number; y: number; z: number } => ({ x: ((v >> 16) & 255) / 255, y: ((v >> 8) & 255) / 255, z: (v & 255) / 255 });

/** 液体图（毒液、积水）：和地面同大同对齐的整张图，左上角在世界上的位置 */
export interface LiquidTex {
  acid: string | null;
  water: string | null;
  /** 图多大（美术像素）、左上角在世界上哪（屏幕像素） */
  w: number;
  h: number;
  x0: number;
  y0: number;
}

export class LiquidIdle {
  private readonly renderer: Phaser.Renderer.WebGL.WebGLRenderer;
  private readonly noiseTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly shader: Phaser.GameObjects.Shader;
  private readonly image: Phaser.GameObjects.Image;
  /** 风向（单位向量）：起伏、涟漪往这边漂 */
  private readonly dir: { x: number; y: number };

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly tex: LiquidTex,
    wind: { x: number; y: number },
  ) {
    const I = LIQUID_IDLE;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s) + 2;
    const ah = even(height / s) + 2;
    const len = Math.hypot(wind.x, wind.y) || 1;
    this.dir = { x: wind.x / len, y: wind.y / len };
    this.renderer = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const r = this.renderer;
    const gl = r.gl;
    // 平滑噪声（平铺），起伏和岸边轻拍共用
    const N = I.noise.size;
    const nz = makeFogNoise(N, new Rng(I.noise.seed));
    const nb = new Uint8Array(N * N * 4);
    for (let i = 0; i < nz.length; i++) {
      const v = Math.round(nz[i] * 255);
      nb[i * 4] = v;
      nb[i * 4 + 1] = v;
      nb[i * 4 + 2] = v;
      nb[i * 4 + 3] = 255;
    }
    this.noiseTex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, nb, N, N, false);
    const glTex = (key: string | null) => (key ? scene.textures.get(key).source[0].glTexture : null);
    const acidTex = glTex(tex.acid);
    const waterTex = glTex(tex.water);
    const fallback = acidTex ?? waterTex ?? this.noiseTex;
    const A = I.acid;
    const W = I.water;
    const SW = I.swell;
    const L = I.lines;
    const key = `liquid_idle_${serial++}`;
    const base = new Phaser.Display.BaseShader(key, FRAG, undefined, {
      uAcid: { type: 'sampler2D', value: null },
      uWater: { type: 'sampler2D', value: null },
      uNoise: { type: 'sampler2D', value: null },
      uTex: { type: '2f', value: { x: tex.w, y: tex.h } },
      uView: { type: '2f', value: { x: 0, y: 0 } },
      uT: { type: '1f', value: 0 },
      uHas: { type: '2f', value: { x: acidTex ? 1 : 0, y: waterTex ? 1 : 0 } },
      uN: { type: '1f', value: N },
      uSwellA: { type: '3f', value: { x: 0, y: 0, z: SW.a.scale } },
      uSwellB: { type: '3f', value: { x: 0, y: 0, z: SW.b.scale } },
      uSwellK: { type: '4f', value: { x: SW.up, y: SW.down, z: SW.dither, w: SW.inset } },
      uLineShift: { type: '2f', value: { x: 0, y: 0 } },
      uLineCell: { type: '4f', value: { x: L.cell[0], y: L.cell[1], z: L.chance, w: L.inset } },
      uLineLen: { type: '4f', value: { x: L.len[0], y: L.len[1], z: L.period[0], w: L.period[1] } },
      uLineLife: { type: '4f', value: { x: L.on, y: L.split, z: L.glint[0], w: L.glint[1] } },
      uShore: { type: '4f', value: { x: I.shore.scale, y: I.shore.hz, z: I.shore.thresh, w: I.shore.depth } },
      uBody: { type: '3f', value: rgb(A.body) },
      uMid: { type: '3f', value: rgb(A.mid) },
      uBright: { type: '3f', value: rgb(A.bright) },
      uGlint: { type: '3f', value: rgb(A.glint) },
      uWaterHi: { type: '4f', value: { ...rgb(W.hi), w: W.hiAlpha } },
      uWaterLine: { type: '4f', value: { ...rgb(W.line), w: W.lineAlpha } },
      uWaterK: { type: '2f', value: { x: W.lowAlpha, y: W.inset } },
    });
    // 着色器画进自己的贴图（美术分辨率），再用一张图放大 2 倍贴在世界上，对齐液体图的像素格
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(I.depth - 0.0005);
    this.shader.uniforms.uAcid.value = acidTex ?? fallback;
    this.shader.uniforms.uWater.value = waterTex ?? fallback;
    this.shader.uniforms.uNoise.value = this.noiseTex;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScale(s).setDepth(I.depth);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => this.renderer.deleteTexture(this.noiseTex));
  }

  /** 每帧在镜头定下来之后调用。t：世界时间（秒；卡帧、慢动作、暂停时跟着停） */
  update(t: number): void {
    const I = LIQUID_IDLE;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const ix = Math.floor((cam.scrollX - this.tex.x0) / s) - 1;
    const iy = Math.floor((cam.scrollY - this.tex.y0) / s) - 1;
    this.image.setPosition(this.tex.x0 + ix * s, this.tex.y0 + iy * s);
    const U = this.shader.uniforms;
    U.uView.value.x = ix;
    U.uView.value.y = iy;
    U.uT.value = t;
    const N = I.noise.size;
    const drift = (o: { x: number; y: number; z: number }, P: { scale: number; speed: number; turnDeg: number }) => {
      const a = P.turnDeg * DEG;
      const dx = this.dir.x * Math.cos(a) - this.dir.y * Math.sin(a);
      const dy = this.dir.x * Math.sin(a) + this.dir.y * Math.cos(a);
      // 噪声图每 scale × N 个美术像素重复一次：取模，数不会越来越大
      o.x = mod(dx * P.speed * t, P.scale * N);
      o.y = mod(dy * P.speed * t, P.scale * N);
    };
    drift(U.uSwellA.value, I.swell.a);
    drift(U.uSwellB.value, I.swell.b);
    // 涟漪格子整格整格地挪（整数美术像素）；格子编号按 64 取模，挪满 64 格正好接上
    const L = I.lines;
    U.uLineShift.value.x = mod(Math.round(this.dir.x * L.speed * t), L.cell[0] * 64);
    U.uLineShift.value.y = mod(Math.round(this.dir.y * L.speed * t), L.cell[1] * 64);
  }
}

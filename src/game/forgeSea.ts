import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import { ART } from './assets';
import { even, keepFramebuffer } from './pixelLayer';

/**
 * 第二关地图外的铁水湖（2026-11-29 Jacky：场地是铁水湖上的钢平台，「对，不要墙」）：
 * 一层铺满镜头的铁水面（forge_px_molten 四方平铺），跟着镜头动得慢一点（FORGE.sea.parallax），看着在平台下面很远；
 * 上面散着漂的暗壳（forge_px_crust，和铁水同一个视差）。都垫在地板烤图下面，只在场地外面露出来。
 *
 * 铁水会动的部分只在原地一格格换颜色（Jacky 否过整层平移），和第一关毒液的液面待机一个路数（src/game/liquidIdle.ts），只用铁水图原有的三档颜色：
 * ① 起伏：一层慢慢飘的噪声，高的地方取上面一格的颜色、低的地方取下面一格的（只差 1 像素），亮波纹线在这些地方一格格拱起、塌下，看着在缓缓流；
 * ② 断续：另一层噪声低的地方亮线断开（变回中间那档），高的地方暗纹变淡（变回中间那档）。
 * 不往大片的液面上加亮斑、暗斑（试过：一团团网点和铁水图细线条的画法不是一套）。
 * 着色器按美术像素出图（每个输出像素 = 铁水图的一个像素），再放大 2 倍贴在镜头上。
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTile;
uniform sampler2D uNoise;
uniform vec2 uTileSize;
uniform vec2 uView;
uniform float uN;
uniform vec3 uWobA;
uniform vec2 uWobK;
uniform vec3 uBrkA;
uniform vec2 uBrkK;
uniform vec3 uDark;
uniform vec3 uBody;
uniform vec3 uBright;

float noiseAt(vec2 q) { return texture2D(uNoise, q / uN).r; }
vec3 tileAt(vec2 p) { vec2 q = mod(p, uTileSize); return texture2D(uTile, (q + 0.5) / uTileSize).rgb; }

void main() {
  vec2 p = uView + floor(gl_FragCoord.xy);
  // ① 起伏：取上面 / 下面一格的颜色
  float w = noiseAt((p - uWobA.xy) / uWobA.z);
  float off = w > uWobK.x ? -1.0 : (w < uWobK.y ? 1.0 : 0.0);
  vec3 c = tileAt(p + vec2(0.0, off));
  // 这一格是第几档：0 暗、1 中、2 亮
  float band = distance(c, uDark) < 0.05 ? 0.0 : (distance(c, uBright) < 0.05 ? 2.0 : 1.0);
  // ② 断续：亮线断开、暗纹变淡
  float b = noiseAt((p - uBrkA.xy) / uBrkA.z + vec2(31.0, 7.0));
  if (band > 1.5 && b < uBrkK.x) band = 1.0;
  if (band < 0.5 && b > uBrkK.y) band = 1.0;
  vec3 col = band < 0.5 ? uDark : (band < 1.5 ? uBody : uBright);
  gl_FragColor = vec4(col, 1.0);
}
`;

const DEG = Math.PI / 180;
const mod = (v: number, m: number): number => ((v % m) + m) % m;
const hex = (s: string | undefined, fb: number): number => (s ? parseInt(s.replace('#', ''), 16) : fb);
const rgb = (v: number): { x: number; y: number; z: number } => ({ x: ((v >> 16) & 255) / 255, y: ((v >> 8) & 255) / 255, z: (v & 255) / 255 });

let serial = 0;

export class ForgeSea {
  private readonly renderer: Phaser.Renderer.WebGL.WebGLRenderer;
  private readonly noiseTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly shader: Phaser.GameObjects.Shader;
  /** 显示铁水的那张图（贴在镜头上）；圆池、水渠那一份用遮罩裁成灌满的形状 */
  readonly image: Phaser.GameObjects.Image;
  /** 跟着镜头动多少（海 0.6；圆池、水渠 1 = 和地面一起动）、画在哪一层、有没有暗壳和漂尸（只有海有） */
  private readonly par: number;
  private readonly depth: number;
  private readonly extras: boolean;
  private readonly crusts: Phaser.GameObjects.Image[] = [];
  /** 正在漂的尸体：图、每秒往哪边漂多快（视差空间里的像素） */
  private readonly floats: { im: Phaser.GameObjects.Image; vx: number; fps: number; frames: number }[] = [];
  /** 离下一具还有多久；上一帧的世界时间 */
  private floatWait = 8;
  private lastT = 0;
  private readonly dir: { x: number; y: number };

  /**
   * 没有铁水图（或不是 WebGL）就不建，返回 null。opts 不给 = 地图外的铁水海；圆池、水渠里的铁水用同一套画法（2026-11-29：「相似材质要有相同的物理效果」），
   * 只是 parallax 1（贴着地面）、画在地面那一层、没有暗壳和漂尸
   */
  static make(scene: Phaser.Scene, bounds: { x0: number; y0: number; x1: number; y1: number }, opts?: { parallax: number; depth: number; extras: boolean }): ForgeSea | null {
    if (!scene.textures.exists('forge_px_molten') || !(scene.renderer instanceof Phaser.Renderer.WebGL.WebGLRenderer)) return null;
    return new ForgeSea(scene, bounds, opts ?? { parallax: FORGE.sea.parallax, depth: FORGE.sea.depth, extras: true });
  }

  private constructor(private readonly scene: Phaser.Scene, bounds: { x0: number; y0: number; x1: number; y1: number }, opts: { parallax: number; depth: number; extras: boolean }) {
    const S = FORGE.sea;
    this.par = opts.parallax;
    this.depth = opts.depth;
    this.extras = opts.extras;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s) + 2;
    const ah = even(height / s) + 2;
    const [wx, wy] = S.flow.wind;
    const len = Math.hypot(wx, wy) || 1;
    this.dir = { x: wx / len, y: wy / len };
    this.renderer = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const r = this.renderer;
    const gl = r.gl;
    const N = S.flow.noise;
    const nz = makeFogNoise(N, new Rng(S.flow.seed));
    const nb = new Uint8Array(N * N * 4);
    for (let i = 0; i < nz.length; i++) {
      const v = Math.round(nz[i] * 255);
      nb[i * 4] = v;
      nb[i * 4 + 1] = v;
      nb[i * 4 + 2] = v;
      nb[i * 4 + 3] = 255;
    }
    this.noiseTex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, nb, N, N, false);
    const tile = scene.textures.get('forge_px_molten');
    const src = tile.source[0];
    // 铁水图自己的三档颜色（manifest 的 palette：暗、中、亮）
    const pal = ((ART.get('forge_px_molten') as { palette?: string[] } | undefined)?.palette) ?? [];
    const F = S.flow;
    const key = `forge_sea_${serial++}`;
    const base = new Phaser.Display.BaseShader(key, FRAG, undefined, {
      uTile: { type: 'sampler2D', value: null },
      uNoise: { type: 'sampler2D', value: null },
      uTileSize: { type: '2f', value: { x: src.width, y: src.height } },
      uView: { type: '2f', value: { x: 0, y: 0 } },
      uN: { type: '1f', value: N },
      uWobA: { type: '3f', value: { x: 0, y: 0, z: F.wobble.scale } },
      uWobK: { type: '2f', value: { x: F.wobble.up, y: F.wobble.down } },
      uBrkA: { type: '3f', value: { x: 0, y: 0, z: F.breaks.scale } },
      uBrkK: { type: '2f', value: { x: F.breaks.below, y: F.breaks.darkAbove } },
      uDark: { type: '3f', value: rgb(hex(pal[0], 0xc8481a)) },
      uBody: { type: '3f', value: rgb(hex(pal[1], 0xf08a2a)) },
      uBright: { type: '3f', value: rgb(hex(pal[2], 0xffd27a)) },
    });
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(this.depth - 0.0005).setScrollFactor(0);
    this.shader.uniforms.uTile.value = src.glTexture;
    this.shader.uniforms.uNoise.value = this.noiseTex;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScale(s).setScrollFactor(0).setDepth(this.depth);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      scene.events.off(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
      this.renderer.deleteTexture(this.noiseTex);
    });
    // 对位每帧画之前做（镜头这时已经定了）：?view 静态地图观察器不走关卡的 render，铁水照样跟着镜头
    scene.events.on(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
    if (this.extras) this.scatterCrust(bounds);
  }

  /**
   * 暗壳：在「视差空间」里撒（视差 p 的东西画在 世界坐标 − 镜头 × p 的地方），范围按镜头能走到哪算；
   * 每 every × every 一格一片，格子里随机偏一点、随机帧、随机左右翻
   */
  private scatterCrust(b: { x0: number; y0: number; x1: number; y1: number }): void {
    if (!this.scene.textures.exists('forge_px_crust')) return;
    const S = FORGE.sea;
    const C = S.crust;
    const { width, height } = this.scene.scale;
    const n = (ART.get('forge_px_crust') as { frames?: number } | undefined)?.frames ?? 1;
    const rng = new Rng(C.seed);
    const p = S.parallax;
    // 镜头左上角最远能到场地外 width / height；视差空间里的范围 = 镜头范围 × p，再加一屏
    const x0 = (b.x0 - width) * p - C.every;
    const x1 = b.x1 * p + width + C.every;
    const y0 = (b.y0 - height) * p - C.every;
    const y1 = b.y1 * p + height + C.every;
    for (let y = y0; y < y1; y += C.every) {
      for (let x = x0; x < x1; x += C.every) {
        const px = Math.round((x + (rng.next() - 0.5) * C.every * C.jitter) / 2) * 2;
        const py = Math.round((y + (rng.next() - 0.5) * C.every * C.jitter) / 2) * 2;
        const f = Math.floor(rng.next() * n);
        const im = this.scene.add.image(px, py, 'forge_px_crust', f).setScale(2).setScrollFactor(p).setDepth(S.depth + 0.1).setFlipX(rng.next() < 0.5);
        this.crusts.push(im);
      }
    }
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

  /** 每帧：往前推噪声（t = 世界时间，暂停、慢动作跟着停）；偶尔漂过一具尸体 */
  update(t: number): void {
    if (this.extras) this.drift(t - this.lastT, t);
    this.lastT = t;
    const S = FORGE.sea;
    const U = this.shader.uniforms;
    const N = S.flow.noise;
    const drift = (o: { x: number; y: number; z: number }, P: { scale: number; speed: number; turnDeg: number }) => {
      const a = P.turnDeg * DEG;
      const dx = this.dir.x * Math.cos(a) - this.dir.y * Math.sin(a);
      const dy = this.dir.x * Math.sin(a) + this.dir.y * Math.cos(a);
      o.x = mod(dx * P.speed * t, P.scale * N);
      o.y = mod(dy * P.speed * t, P.scale * N);
    };
    drift(U.uWobA.value, S.flow.wobble);
    drift(U.uBrkA.value, S.flow.breaks);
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
    for (const c of this.crusts) c.destroy();
  }
}

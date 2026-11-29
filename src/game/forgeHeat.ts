import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import { even } from './pixelLayer';

/**
 * 热浪（2026-11-29 Jacky：「我希望你现在在铁水槽和我们地图边缘的这些地方加上热浪的效果」，后来「接着做热浪」）：
 * 镜头上加一道后期（和统一调色 src/game/grade.ts 一样挂在主镜头上，界面在另一个场景里，不受影响）。
 * 每帧把「哪里热」按美术像素画进一张热度图：平台外面那一圈铁水湖、圆池最热、灌了铁水的渠弱一点。
 * 着色器在热的地方按几层往上飘的噪声，把这一格的画面整格错开 1～2 个美术像素（像素不糊；越热错得越多越密）；
 * 噪声按 FORGE.heat.fps 一帧一帧地跳（像像素动画，不是平滑地滑）。数在 FORGE.heat，都是假设。
 * 网址带 ?noheat 不加（前后对比用）；?view 观察器里也不加
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uMainSampler;
uniform sampler2D uHeat;
uniform sampler2D uNoise;
uniform vec2 uScreen;
uniform vec2 uWorld;
uniform float uT;
uniform float uN;
uniform vec4 uK;
uniform float uFlip;
uniform float uHas;
varying vec2 outTexCoord;

void main() {
  vec4 base = texture2D(uMainSampler, outTexCoord);
  if (uHas < 0.5) { gl_FragColor = base; return; }
  vec2 huv = outTexCoord;
  if (uFlip > 0.5) huv.y = 1.0 - huv.y;
  float h = texture2D(uHeat, huv).a;
  if (h < 0.02) { gl_FragColor = base; return; }
  // 这一格是画面上第几个美术像素（y 向上）；对应世界上第几个美术像素（y 向下）：噪声钉在世界上，镜头动它不跟着滑
  vec2 ap = floor(outTexCoord * uScreen);
  vec2 w = vec2(uWorld.x + ap.x, uWorld.y + (uScreen.y - 1.0 - ap.y));
  float L = uK.y * uN;
  float s = uT * uK.z;
  // 三层噪声，往上飘的快慢、方向各不一样，叠起来是一缕缕在变的形状，不是一整片往上平移
  float a = texture2D(uNoise, (w + vec2(0.0, s)) / L).r;
  float b = texture2D(uNoise, (w * 1.7 + vec2(37.0 + s * 0.4, 11.0 + s * 1.6)) / L).r;
  float c = texture2D(uNoise, (w * 1.3 + vec2(71.0 - s * 0.3, 53.0 + s * 1.2)) / L).r;
  vec2 d = vec2(a + b - 1.0, (a + c - 1.0) * 0.5) * uK.x * h;
  vec2 off = vec2(abs(d.x) < uK.w ? 0.0 : floor(d.x + 0.5), abs(d.y) < uK.w ? 0.0 : floor(d.y + 0.5));
  if (off.x == 0.0 && off.y == 0.0) { gl_FragColor = base; return; }
  gl_FragColor = texture2D(uMainSampler, (ap + off + 0.5) / uScreen);
}
`;

const KEY = 'SkForgeHeat';

class HeatPipeline extends Phaser.Renderer.WebGL.Pipelines.PostFXPipeline {
  heat: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper | null = null;
  noise: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper | null = null;
  screen = { x: 640, y: 360 };
  world = { x: 0, y: 0 };
  t = 0;
  n = 128;
  k = { amp: 2, scale: 1, speed: 16, min: 0.6 };
  flip = 1;
  has = 0;

  constructor(game: Phaser.Game) {
    super({ game, name: KEY, fragShader: FRAG });
  }

  override onDraw(target: Phaser.Renderer.WebGL.RenderTarget): void {
    if (this.heat) {
      this.bindTexture(this.heat, 1);
      this.set1i('uHeat', 1);
    }
    if (this.noise) {
      this.bindTexture(this.noise, 2);
      this.set1i('uNoise', 2);
    }
    this.set2f('uScreen', this.screen.x, this.screen.y);
    this.set2f('uWorld', this.world.x, this.world.y);
    this.set1f('uT', this.t);
    this.set1f('uN', this.n);
    this.set4f('uK', this.k.amp, this.k.scale, this.k.speed, this.k.min);
    this.set1f('uFlip', this.flip);
    this.set1f('uHas', this.heat && this.noise ? this.has : 0);
    this.bindAndDraw(target);
  }
}

interface HeatRect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/** 不扭的东西（骑士、怪）：现在显示的这张图 */
export type HeatActor = Phaser.GameObjects.Sprite | Phaser.GameObjects.Image;

/** 这一帧哪里热（世界坐标），heat = 0–1 */
export interface HeatShapes {
  /** 平台外面（holes 以外的地方）多热 */
  outside: number;
  /** 平台本身（这些长方形里不算「外面」） */
  holes: readonly HeatRect[];
  circles: { x: number; y: number; r: number; heat: number }[];
  rects: (HeatRect & { heat: number })[];
}

export class ForgeHeat {
  private readonly pipe: HeatPipeline;
  private readonly map: Phaser.GameObjects.RenderTexture;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly cut: Phaser.GameObjects.Graphics;
  private readonly stamp: Phaser.GameObjects.Image;
  private readonly noiseTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;

  /** 不是 WebGL、网址带 ?noheat 或 ?view：返回 null，画面照旧 */
  static create(scene: Phaser.Scene): ForgeHeat | null {
    if (!(scene.renderer instanceof Phaser.Renderer.WebGL.WebGLRenderer)) return null;
    const q = new URLSearchParams(location.search);
    if (q.has('noheat') || q.has('view')) return null;
    return new ForgeHeat(scene);
  }

  private constructor(private readonly scene: Phaser.Scene) {
    const r = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const pm = r.pipelines;
    if (!pm.postPipelineClasses.has(KEY)) pm.addPostPipeline(KEY, HeatPipeline);
    const cam = scene.cameras.main;
    cam.setPostPipeline(KEY);
    const got = cam.getPostPipeline(KEY);
    this.pipe = (Array.isArray(got) ? got[0] : got) as HeatPipeline;
    const H = FORGE.heat;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s);
    const ah = even(height / s);
    this.map = scene.make.renderTexture({ x: 0, y: 0, width: aw, height: ah }, false).setOrigin(0);
    this.g = scene.make.graphics({ x: 0, y: 0 }, false);
    this.cut = scene.make.graphics({ x: 0, y: 0 }, false);
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    const gl = r.gl;
    const N = H.noise;
    const nz = makeFogNoise(N, new Rng(H.seed), H.octaves);
    const nb = new Uint8Array(N * N * 4);
    for (let i = 0; i < nz.length; i++) {
      const v = Math.round(nz[i] * 255);
      nb[i * 4] = v;
      nb[i * 4 + 1] = v;
      nb[i * 4 + 2] = v;
      nb[i * 4 + 3] = 255;
    }
    this.noiseTex = r.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, nb, N, N, false);
    this.pipe.heat = this.map.texture.source[0].glTexture;
    this.pipe.noise = this.noiseTex;
    this.pipe.screen = { x: aw, y: ah };
    this.pipe.n = N;
    this.pipe.k = { amp: H.amp, scale: H.scale, speed: H.speed, min: H.min };
    // 渲染贴图在后期里读出来上下颠倒（和统一调色的遮罩一样）
    this.pipe.flip = 1;
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      this.map.destroy();
      this.g.destroy();
      this.cut.destroy();
      this.stamp.destroy();
      r.deleteTexture(this.noiseTex);
    });
  }

  /** 每帧镜头定下来以后：把这一帧热的地方画进热度图（美术像素、画面坐标），推时间（按 fps 一跳一跳） */
  update(t: number, shapes: HeatShapes, actors: Iterable<HeatActor>): void {
    const s = PIXEL.scale;
    const H = FORGE.heat;
    const cam = this.scene.cameras.main;
    const ox = cam.scrollX;
    const oy = cam.scrollY;
    const vw = this.pipe.screen.x;
    const vh = this.pipe.screen.y;
    const seen = (x0: number, y0: number, x1: number, y1: number) => x1 >= ox && x0 <= ox + vw * s && y1 >= oy && y0 <= oy + vh * s;
    const map = this.map;
    map.clear();
    let any = false;
    // 平台外面：先整张铺上，再把平台那些长方形抠掉
    if (shapes.outside > 0) {
      const c = this.cut.clear().fillStyle(0xffffff, 1);
      let inside = 0;
      for (const z of shapes.holes) {
        if (!seen(z.x0, z.y0, z.x1, z.y1)) continue;
        c.fillRect((z.x0 - ox) / s, (z.y0 - oy) / s, (z.x1 - z.x0) / s, (z.y1 - z.y0) / s);
        inside++;
      }
      map.fill(0xffffff, shapes.outside);
      if (inside > 0) map.erase(c, 0, 0);
      any = true;
    }
    const g = this.g.clear();
    // 圆池：往外淡出几圈（从外往里一圈圈叠：最外圈 1/(n+1) 热，往里一圈多一份，铁水面上正好是 heat；叠的时候按透明度合成算回去）
    const F = H.soft;
    for (const c of shapes.circles) {
      const R = c.r + F.steps * F.step;
      if (!seen(c.x - R, c.y - R, c.x + R, c.y + R)) continue;
      let prev = 0;
      for (let i = F.steps; i >= 0; i--) {
        const want = (c.heat * (F.steps + 1 - i)) / (F.steps + 1);
        const a = prev >= 1 ? 0 : (want - prev) / (1 - prev);
        prev = want;
        if (a > 0) g.fillStyle(0xffffff, a).fillCircle((c.x - ox) / s, (c.y - oy) / s, (c.r + i * F.step) / s);
      }
      any = true;
    }
    for (const r of shapes.rects) {
      if (!seen(r.x0, r.y0, r.x1, r.y1)) continue;
      g.fillStyle(0xffffff, r.heat).fillRect((r.x0 - ox) / s, (r.y0 - oy) / s, (r.x1 - r.x0) / s, (r.y1 - r.y0) / s);
      any = true;
    }
    map.draw(g, 0, 0);
    if (any) this.cutActors(actors);
    this.pipe.t = Math.floor(t * H.fps) / H.fps;
    this.pipe.world = { x: Math.floor(ox / s), y: Math.floor(oy / s) };
    this.pipe.has = any ? 1 : 0;
  }

  /**
   * 骑士和怪不扭（2026-11-29：骑士站在水渠上时身子跟着抖，看不清；热浪只扭场景）：把它们的剪影从热度图里抠掉，
   * 往四周各多抠 amp 格（不然旁边错过来的像素会把身子边上拖出毛边）
   */
  private cutActors(actors: Iterable<HeatActor>): void {
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const ox = cam.scrollX;
    const oy = cam.scrollY;
    const m = this.map;
    const st = this.stamp;
    const p = Math.ceil(FORGE.heat.amp);
    const q = Math.ceil(FORGE.heat.amp / 2);
    let open = false;
    for (const a of actors) {
      if (!a.visible || !a.active || a.alpha <= 0.05) continue;
      if (a.x < view.x - 200 || a.x > view.right + 200 || a.y < view.y - 200 || a.y > view.bottom + 300) continue;
      if (!open) {
        m.beginDraw();
        open = true;
      }
      st.setTexture(a.texture.key, a.frame.name)
        .setOrigin(a.originX, a.originY)
        .setFlipX(a.flipX)
        .setFlipY(a.flipY)
        .setScale(a.scaleX / s, a.scaleY / s)
        .setRotation(a.rotation)
        .setTintFill(0xffffff);
      const x = (a.x - ox) / s;
      const y = (a.y - oy) / s;
      for (const dx of [-p, 0, p]) for (const dy of [-q, 0, q]) m.batchDraw(st, x + dx, y + dy);
    }
    if (open) m.endDraw(true);
  }
}

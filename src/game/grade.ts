import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { even } from './pixelLayer';

/**
 * 每一关统一调色（2026-11-29 Jacky 看过美术会话的三关调色对照图：「可以，照这个接」「都可以接」）。
 * 游戏镜头加一道后期：整个画面过一遍这一关的调色表（256×16，16×16×16：第 b 块里 x = 红、y = 绿），
 * 场景吃满，骑士、怪、掉落物只吃 actors 那么多（星之海是 25～78%，角色少吃才跳得出来）。界面在 HUD 场景里，不经过这个镜头，不调。
 * 哪里是角色：每帧把它们的剪影按美术像素盖进一张遮罩（mask），着色器按遮罩分开调。
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uMainSampler;
uniform sampler2D uLut;
uniform sampler2D uMask;
uniform float uActor;
uniform float uMaskFlip;
uniform float uHasMask;
varying vec2 outTexCoord;

vec3 grade(vec3 c) {
  c = clamp(c, 0.0, 1.0);
  float b = c.b * 15.0;
  float b0 = floor(b);
  float b1 = min(b0 + 1.0, 15.0);
  vec2 rg = c.rg * 15.0 + 0.5;
  vec3 lo = texture2D(uLut, vec2((b0 * 16.0 + rg.x) / 256.0, rg.y / 16.0)).rgb;
  vec3 hi = texture2D(uLut, vec2((b1 * 16.0 + rg.x) / 256.0, rg.y / 16.0)).rgb;
  return mix(lo, hi, b - b0);
}

void main() {
  vec4 c = texture2D(uMainSampler, outTexCoord);
  vec2 muv = outTexCoord;
  if (uMaskFlip > 0.5) muv.y = 1.0 - muv.y;
  float m = uHasMask > 0.5 ? step(0.5, texture2D(uMask, muv).a) : 0.0;
  float k = mix(1.0, uActor, m);
  gl_FragColor = vec4(mix(c.rgb, grade(c.rgb), k), c.a);
}
`;

const KEY = 'SkGrade';

class GradePipeline extends Phaser.Renderer.WebGL.Pipelines.PostFXPipeline {
  lut: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper | null = null;
  mask: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper | null = null;
  actor = 0.35;
  flip = 0;

  constructor(game: Phaser.Game) {
    super({ game, name: KEY, fragShader: FRAG });
  }

  override onDraw(target: Phaser.Renderer.WebGL.RenderTarget): void {
    if (this.lut) {
      this.bindTexture(this.lut, 1);
      this.set1i('uLut', 1);
    }
    if (this.mask) {
      this.bindTexture(this.mask, 2);
      this.set1i('uMask', 2);
    }
    this.set1f('uHasMask', this.mask ? 1 : 0);
    this.set1f('uActor', this.actor);
    this.set1f('uMaskFlip', this.flip);
    this.bindAndDraw(target);
  }
}

/** 角色剪影要用的：现在显示的这张图（精灵 / 图片） */
export type GradeActor = Phaser.GameObjects.Sprite | Phaser.GameObjects.Image;

export interface GradeOpts {
  /** 调色表的图编号（manifest） */
  lut: string;
  /** 骑士、怪、掉落物吃多少（0 = 不调，1 = 和场景一样） */
  actors: number;
}

/** 遮罩（渲染贴图）在后期里读出来是上下颠倒的，翻过来（2026-11-29 实测：不翻时骑士形状的调色出现在画面上下镜像的位置） */
const MASK_FLIP_Y = true;

export class Grade {
  private readonly pipe: GradePipeline;
  private readonly mask: Phaser.GameObjects.RenderTexture;
  private readonly stamp: Phaser.GameObjects.Image;
  /** 盖在角色上面的层（锻造室的蒸汽、进蒸汽后屏幕上那层）：它盖住的地方不算角色，照场景调满（不然盖在骑士身上那块调色不一样，发蓝） */
  private readonly covers: Phaser.GameObjects.Image[] = [];

  /** 没有调色表的图、或者不是 WebGL：返回 null，画面照旧 */
  static create(scene: Phaser.Scene, opts: GradeOpts): Grade | null {
    if (!(scene.renderer instanceof Phaser.Renderer.WebGL.WebGLRenderer)) return null;
    if (!scene.textures.exists(opts.lut)) return null;
    return new Grade(scene, opts);
  }

  private constructor(private readonly scene: Phaser.Scene, opts: GradeOpts) {
    const r = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const pm = r.pipelines;
    if (!pm.postPipelineClasses.has(KEY)) pm.addPostPipeline(KEY, GradePipeline);
    const cam = scene.cameras.main;
    cam.setPostPipeline(KEY);
    const got = cam.getPostPipeline(KEY);
    this.pipe = (Array.isArray(got) ? got[0] : got) as GradePipeline;
    // 调色表要平滑取色（一块里红、绿两个方向插值；蓝在着色器里两块之间插）
    const lt = scene.textures.get(opts.lut);
    lt.setFilter(Phaser.Textures.FilterMode.LINEAR);
    this.pipe.lut = lt.source[0].glTexture;
    this.pipe.actor = opts.actors;
    this.pipe.flip = MASK_FLIP_Y ? 1 : 0;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    this.mask = scene.make.renderTexture({ x: 0, y: 0, width: even(width / s), height: even(height / s) }, false).setOrigin(0);
    this.pipe.mask = this.mask.texture.source[0].glTexture;
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      this.mask.destroy();
      this.stamp.destroy();
    });
  }

  /** 每帧镜头定下来、角色都摆好以后：把这一帧的骑士、怪、掉落物盖进遮罩 */
  actors(list: Iterable<GradeActor>): void {
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const view = cam.worldView;
    const m = this.mask;
    const st = this.stamp;
    m.clear();
    m.beginDraw();
    for (const a of list) {
      if (!a.visible || !a.active || a.alpha <= 0.05) continue;
      if (a.x < view.x - 200 || a.x > view.right + 200 || a.y < view.y - 200 || a.y > view.bottom + 300) continue;
      st.setTexture(a.texture.key, a.frame.name)
        .setOrigin(a.originX, a.originY)
        .setFlipX(a.flipX)
        .setFlipY(a.flipY)
        .setScale(a.scaleX / s, a.scaleY / s)
        .setRotation(a.rotation)
        .setTintFill(0xffffff);
      m.batchDraw(st, (a.x - cam.scrollX) / s, (a.y - cam.scrollY) / s);
    }
    m.endDraw();
    // 盖在角色上面的层（显示时放大 2 倍、钉在屏幕上）：按它的不透明度把遮罩擦掉。用的是它上一帧画出来的样子（差一帧看不出来）
    for (const img of this.covers) {
      if (!img.visible || !img.active) continue;
      const k = img.scaleX;
      img.setScale(1);
      m.erase(img, 0, 0);
      img.setScale(k);
    }
  }

  /** 登记一张盖在角色上面的层（显示用的图，钉在屏幕上、放大 PIXEL.scale 倍；美术像素大小和遮罩一样） */
  cover(img: Phaser.GameObjects.Image): void {
    if (!this.covers.includes(img)) this.covers.push(img);
  }
}

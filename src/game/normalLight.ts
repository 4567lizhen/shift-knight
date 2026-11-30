import Phaser from 'phaser';
import { NORMAL_LIGHT } from '../data/normalLight';
import { PIXEL } from '../data/pixel';
import type { ShadeLight } from '../rules/normalLight';

/**
 * 人物法线打光的着色器（2026-11-29，Jacky：「给人物上像素的法线贴图……增加人物的立体感」；调研 docs/调研/人物法线打光.md）。
 *
 * 借 Phaser 自带光照管线（LightPipeline）把「这一帧的法线图」绑到第二个贴图单元的那一套（图在加载时和原图装进同一张贴图，
 * 见 assets.ts 的 queueArt），着色器和灯换成我们自己的：不用 Phaser 的灯，灯从我们的光照（Lighting.frameLights）里挑
 * （src/rules/normalLight.ts 的 pickLights），算出来的是一个亮度倍数，乘在原来的颜色上；之后照旧被光照图压暗。
 * 公式和 rules/normalLight.ts 的 shadeFactor 是同一条：正对镜头的面倍数 1（和现在一样），朝灯的面变亮，背灯的面变暗。
 * 没有法线图的贴图拿到的是 Phaser 的平法线（正对镜头），倍数正好是 1，看起来和以前一样。
 */
const KEY = 'SkNormalLight';

const FRAG = `
#define SHADER_NAME SK_NORMAL_LIGHT_FS
precision mediump float;
const int kMax = %MAX%;
uniform sampler2D uMainSampler;
uniform sampler2D uNormSampler;
uniform mat3 uInverseRotationMatrix;
uniform vec3 uLP[kMax];
uniform vec2 uLR[kMax];
uniform int uCount;
uniform float uAmb;
uniform float uStrength;
uniform vec2 uClamp;
uniform float uSnap;
uniform float uGamma;
varying vec2 outTexCoord;
varying float outTexId;
varying float outTintEffect;
varying vec4 outTint;

void main () {
  vec4 texel = vec4(outTint.bgr * outTint.a, outTint.a);
  vec4 tex = texture2D(uMainSampler, outTexCoord);
  vec4 color = tex * texel;
  if (outTintEffect == 1.0) {
    color.rgb = mix(tex.rgb, outTint.bgr * outTint.a, tex.a);
  } else if (outTintEffect == 2.0) {
    color = texel;
  }
  vec3 n = normalize(uInverseRotationMatrix * (texture2D(uNormSampler, outTexCoord).rgb * 2.0 - 1.0));
  vec2 p = uSnap > 1.0 ? (floor(gl_FragCoord.xy / uSnap) + 0.5) * uSnap : gl_FragCoord.xy;
  float acc = uAmb;
  float sum = uAmb;
  for (int i = 0; i < kMax; i++) {
    if (i >= uCount) break;
    vec3 d = vec3(uLP[i].xy - p, uLP[i].z);
    float k = clamp(1.0 - length(d.xy) / uLR[i].x, 0.0, 1.0);
    float w = k * k * uLR[i].y;
    vec3 L = normalize(d);
    float s = dot(n, L) * 0.5 + 0.5;
    float s0 = L.z * 0.5 + 0.5;
    acc += w * (s / s0);
    sum += w;
  }
  float f = clamp(pow(acc / max(sum, 0.0001), uGamma), uClamp.x, uClamp.y);
  f = mix(1.0, f, uStrength);
  gl_FragColor = vec4(color.rgb * f, color.a);
}
`;

/** 对比用（?nlight=a / d / c）：亮度倍数的上下限换成 NORMAL_LIGHT.presets 里的那一档 */
const PRESET = typeof window !== 'undefined' ? NORMAL_LIGHT.presets[new URLSearchParams(window.location.search).get('nlight') ?? ''] : undefined;

/** 这一帧交给着色器的灯（世界坐标）；GameScene 每帧换 */
let frameLights: ShadeLight[] = [];
let strength: number = NORMAL_LIGHT.strength;

class NormalLightPipeline extends Phaser.Renderer.WebGL.Pipelines.LightPipeline {
  private readonly v = new Phaser.Math.Vector2();

  constructor(game: Phaser.Game) {
    super({ game, name: KEY, fragShader: FRAG.replace('%MAX%', String(NORMAL_LIGHT.maxLights)) });
  }

  /** 不用 Phaser 的灯：自己设灯的数组。lightsActive 必须是 true，不然 LightPipeline 不画东西 */
  override onRender(_scene: Phaser.Scene, camera: Phaser.Cameras.Scene2D.Camera): void {
    (this as unknown as { lightsActive: boolean }).lightsActive = true;
    const N = NORMAL_LIGHT;
    const h = this.renderer.height;
    const z = camera.zoom;
    const n = Math.min(N.maxLights, frameLights.length);
    this.set1i('uMainSampler', 0);
    this.set1i('uNormSampler', 1);
    // 普通数组的 uniform 在 Phaser 里只登记了基名（uLP），只能整个数组一起传；
    // Phaser 按「是不是同一个数组对象」判断要不要重传，所以每帧新建
    const lp = new Float32Array(N.maxLights * 3);
    const lr = new Float32Array(N.maxLights * 2);
    for (let i = 0; i < n; i++) {
      const l = frameLights[i];
      // camera.matrix 是 Phaser 内部的（LightPipeline 也这么用），类型里没有
      (camera as unknown as { matrix: Phaser.GameObjects.Components.TransformMatrix }).matrix.transformPoint(l.x, l.y, this.v);
      // 和 LightPipeline 同一种换算：世界坐标 → 帧缓冲坐标（y 朝上）
      lp[i * 3] = this.v.x - camera.scrollX * z;
      lp[i * 3 + 1] = h - (this.v.y - camera.scrollY * z);
      lp[i * 3 + 2] = l.z * z;
      lr[i * 2] = l.r * z;
      lr[i * 2 + 1] = l.w;
    }
    this.set3fv('uLP', lp);
    this.set2fv('uLR', lr);
    this.set1i('uCount', n);
    this.set1f('uAmb', N.ambient);
    this.set1f('uStrength', strength);
    this.set2f('uClamp', PRESET ? PRESET[0] : N.lo, PRESET ? PRESET[1] : N.hi);
    this.set1f('uSnap', N.snapToArt ? PIXEL.scale * z : 1);
    this.set1f('uGamma', N.gamma);
    (this as unknown as { currentNormalMapRotation: number | null }).currentNormalMapRotation = null;
  }
}

/** 网址带 ?flatlight：人物不打法线光（和以前一样的平光），前后对比用 */
export const FLAT_LIGHT = typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('flatlight');

/** 给一个精灵装上法线打光（WebGL 才有；?flatlight 或关掉时什么都不做）。返回装上了没有 */
export function useNormalLight(sprite: Phaser.GameObjects.Sprite): boolean {
  if (!NORMAL_LIGHT.enabled || FLAT_LIGHT) return false;
  const r = sprite.scene.renderer;
  if (!(r instanceof Phaser.Renderer.WebGL.WebGLRenderer)) return false;
  if (!r.pipelines.has(KEY)) r.pipelines.add(KEY, new NormalLightPipeline(sprite.scene.game));
  sprite.setPipeline(KEY);
  return true;
}

/** 这一帧的灯（世界坐标）和法线光占多少（调试时可以临时改） */
export function setNormalLights(lights: ShadeLight[], k: number = NORMAL_LIGHT.strength): void {
  frameLights = lights;
  strength = k;
}

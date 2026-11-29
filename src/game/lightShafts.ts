import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import type { Caster } from './castShadows';
import type { FluidFog } from './fluidFog';
import { frameFeet } from './frameFeet';
import { even, keepFramebuffer } from './pixelLayer';

/**
 * 从天花板漏下来的光柱（丁达尔效应，2026-11-29 Jacky：「月光能不能来点丁达尔效应？……光贴个贴图，然后在这打个光，感觉很奇怪」）
 * 和它投在地上的影子（同日：「人和怪物从这个光照的地方走过去，应该在地上留下影子，这样才真实」）。
 * 一遍着色器按美术像素出图（每个输出像素 = 世界上的一个美术像素），按加亮叠在光照图上面：角色走进光柱身上会亮一下。
 *
 * 月光的方向 light = (x, y)：往上每高 1 个美术像素，光源那头在地面上偏多少（负 = 往左 / 往北，光从左上方照下来）。
 * 地面上 (fx, fy)、高 h 的一点，画面上在 (fx + x·h, fy + y·h − h)（俯视 45° 的画面里，高度就是往上）。
 * 光柱 = 地上那块光斑（mask：白色 = 漏下来的光）沿这个方向一路拉高，画面上一点的亮度 = 沿这条斜线把光斑一层层叠起来（铁条挡住的地方是一条条暗缝）。
 * 越往上越淡；亮度分几档、档边用 4×4 网点（和雾、液面一个画法，不做模糊）；每条亮带各自慢慢变亮变暗。
 * 光柱里飘着 1 像素的灰尘，只在光柱里亮（灰尘自己发光、不跟着光走就不像被照亮，见 docs/调研 的光柱笔记）。
 * 雾浓的地方光柱更明显：读流体雾这一帧的浓度（骑士把雾推开，那一段光柱就淡下去）。
 *
 * 影子：骑士、怪这一帧的剪影顺着光往反方向倒在地上（往右下，长度 = 身高 × |light|），画两份——
 * 一份只留在光斑亮着的格子上、压暗地面（光斑外面没有月光，也就没有月光的影子）；
 * 一份记着「这一点头顶多高以下的光被挡住了」（剪影从脚底到头顶涂一道由暗到亮的渐变），着色器叠光柱时那一截不算：光柱里人身后暗一条
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uMask;
uniform vec2 uMaskSize;
uniform vec2 uView;
uniform vec4 uS0;
uniform vec4 uS1;
uniform vec4 uS2;
uniform vec4 uS3;
uniform vec4 uShape;
uniform sampler2D uOcc;
uniform vec2 uOccSize;
uniform vec3 uOccK;
uniform vec4 uLevels;
uniform vec4 uAlphas;
uniform vec3 uColor;
uniform vec3 uShimmer;
uniform float uT;
uniform sampler2D uFog;
uniform vec2 uFogOrigin;
uniform vec2 uFogGrid;
uniform float uFogCell;
uniform vec4 uFogK;
uniform vec4 uDust;
uniform vec2 uDustFall;
uniform vec3 uDustColor;

float bayer2(vec2 a) { a = floor(a); return fract(a.x / 2.0 + a.y * a.y * 0.75); }
float bayer4(vec2 a) { return bayer2(0.5 * a) * 0.25 + bayer2(a); }
float hash(vec2 c) { return fract(sin(dot(c, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 q) {
  vec2 i = floor(q);
  vec2 f = fract(q);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash(i);
  float b = hash(i + vec2(1.0, 0.0));
  float c = hash(i + vec2(0.0, 1.0));
  float d = hash(i + vec2(1.0, 1.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

// 这一点在这道光柱里有多亮（0～1）：沿斜线把光斑一层层叠起来
float beam(vec2 p, vec4 S) {
  if (S.z < 0.5) return 0.0;
  vec2 c = S.xy;
  vec2 hs = uMaskSize * 0.5;
  float H = uShape.x;
  float lx = uShape.y;
  float up = 1.0 - uShape.w;
  if (p.y > c.y + hs.y || p.y < c.y - hs.y - up * H) return 0.0;
  if (abs(p.x - c.x) > hs.x + abs(lx) * H + 2.0) return 0.0;
  float acc = 0.0;
  for (int k = 0; k < 16; k++) {
    float fy = c.y - hs.y + (float(k) + 0.5) * (uMaskSize.y / 16.0);
    float h = (fy - p.y) / up;
    if (h < 0.0) continue;
    float fx = p.x - lx * h;
    vec2 uv = (vec2(fx, fy) - (c - hs)) / uMaskSize;
    if (uv.x < 0.0 || uv.x >= 1.0) continue;
    float m = texture2D(uMask, uv).a;
    // 被人挡住：地上这一点头顶 zf 以下的光过不来，光柱这一截不算
    if (uOccK.x > 0.5 && m > 0.5) {
      vec2 ouv = (vec2(fx, fy) - uView + 0.5) / uOccSize;
      if (uOccK.z > 0.5) ouv.y = 1.0 - ouv.y;
      vec4 o = texture2D(uOcc, ouv);
      if (o.a > 0.5 && h < o.r * uOccK.y) continue;
    }
    // 越往上越淡（贴着地的那一截满亮，到 fadeFrom 以后慢慢没了）
    float w = 1.0 - smoothstep(H * uShape.z, H, h);
    // 每条亮带各自慢慢变亮变暗（按它落在地上的位置算，同一条带从下到上一起变）
    float sh = 1.0 - uShimmer.x + uShimmer.x * vnoise(vec2(fx * uShimmer.z, uT * uShimmer.y));
    acc += m * w * sh;
  }
  return acc / 16.0;
}

void main() {
  vec2 p = uView + floor(gl_FragCoord.xy);
  float b = beam(p, uS0) + beam(p, uS1) + beam(p, uS2) + beam(p, uS3);
  if (b <= 0.0) { gl_FragColor = vec4(0.0); return; }
  // 雾浓的地方光柱更明显
  if (uFogK.w > 0.5) {
    vec4 t = texture2D(uFog, (p - uFogOrigin + 0.5) / (uFogCell * uFogGrid));
    float dens = t.r * uFogK.x;
    b *= mix(uFogK.z, 1.0, clamp(dens / uFogK.y, 0.0, 1.0));
  }
  // 分档 + 网点
  float th = (bayer4(mod(p, 4.0)) - 0.5) * 0.5;
  float lv = b + th * (uLevels.y - uLevels.x);
  float a = lv > uLevels.w ? uAlphas.w : (lv > uLevels.z ? uAlphas.z : (lv > uLevels.y ? uAlphas.y : (lv > uLevels.x ? uAlphas.x : 0.0)));
  vec3 col = uColor;
  // 灰尘：一格一个，慢慢往下飘、绕个小圈，只在光柱够亮的地方看得见，偶尔闪一下
  vec2 q = p + vec2(0.0, -uT * uDustFall.x);
  vec2 cell = floor(q / uDust.x);
  vec2 cm = mod(cell, 64.0);
  if (hash(cm) < uDust.y && b > uDust.z) {
    float ph = hash(cm + 7.3) * 6.2832;
    vec2 pos = floor(vec2(hash(cm + 1.7), hash(cm + 3.9)) * (uDust.x - 2.0) + 1.0 + vec2(sin(uT * uDustFall.y + ph), cos(uT * uDustFall.y * 0.7 + ph)) * 1.5 + 0.5);
    if (floor(q - cell * uDust.x) == pos) {
      float tw = 0.55 + 0.45 * sin(uT * (1.3 + hash(cm + 5.1) * 2.0) + ph);
      a = max(a, uDust.w * tw);
      col = uDustColor;
    }
  }
  gl_FragColor = vec4(col * a, a);
}
`;

let serial = 0;
const rgb = (v: number): { x: number; y: number; z: number } => ({ x: ((v >> 16) & 255) / 255, y: ((v >> 8) & 255) / 255, z: (v & 255) / 255 });

/** 光柱的样子（数在关卡自己的数据里） */
export interface ShaftLook {
  /** 光柱多高（美术像素）、从多高开始淡（占全高的比例） */
  height: number;
  fadeFrom: number;
  /** 月光的方向：往上每高 1 个美术像素，光源那头在地面上偏多少（负 = 往左 / 往北：光从左上方照下来）。影子往反方向倒 */
  light: { x: number; y: number };
  /** 亮度分档：到这几个门槛各是哪一档；各档的不透明度（加亮叠上去） */
  levels: readonly [number, number, number, number];
  alphas: readonly [number, number, number, number];
  color: number;
  /** 每条亮带变亮变暗：幅度、快慢、条带多宽（噪声尺度，越小越宽） */
  shimmer: { amount: number; speed: number; scale: number };
  /** 跟雾：浓度到 ref 算满，没有雾的地方剩 min 那么亮 */
  fog: { ref: number; min: number };
  /** 灰尘：一格多大（美术像素）、多少格里有、光柱亮过多少才看得见、多亮、往下飘多快（美术像素 / 秒）、绕圈多快、颜色 */
  dust: { cell: number; chance: number; min: number; alpha: number; fall: number; swirl: number; color: number };
  /**
   * 月光影子：压暗多少（亮格子上的影子不透明度）、离光斑中心多远以内的人才算（美术像素）、
   * 「挡到多高」记到多高为止（美术像素，比最高的怪高一点）
   */
  shadow: { alpha: number; range: number; zMax: number };
  /** 光柱画在光照图上面多少 */
  depthAboveLighting: number;
  /** 同时画几道（离镜头最近的几道；着色器里最多 4 道） */
  max: number;
}

/** 渲染贴图在着色器里读出来上下颠倒时翻过来（实测定） */
const OCC_FLIP_Y = false;

export class LightShafts {
  private readonly shader: Phaser.GameObjects.Shader;
  private readonly image: Phaser.GameObjects.Image;
  /** 光斑中心（世界美术像素） */
  private readonly spots: { x: number; y: number }[];
  /** 这一帧画着的几道（世界美术像素） */
  private near: { x: number; y: number }[] = [];
  /** 地上的影子（只留在亮格子上，压暗地面）、「挡到多高」（给光柱用）、「不是亮格子的地方」（擦影子用） */
  private readonly floor: Phaser.GameObjects.RenderTexture;
  private readonly occ: Phaser.GameObjects.RenderTexture;
  private readonly unlit: Phaser.GameObjects.RenderTexture;
  private readonly stamp: Phaser.GameObjects.Image;
  private readonly patch: Phaser.GameObjects.Image;
  private ix = 0;
  private iy = 0;

  constructor(
    private readonly scene: Phaser.Scene,
    maskKey: string,
    /** 光斑中心（世界坐标，屏幕像素） */
    spots: readonly { x: number; y: number }[],
    private readonly look: ShaftLook,
    lightingDepth: number,
    /** 地上影子画在多深（光斑之上、站着的东西之下） */
    floorDepth: number,
    private readonly fog: FluidFog | null,
  ) {
    const s = PIXEL.scale;
    this.spots = spots.map((p) => ({ x: Math.round(p.x / s), y: Math.round(p.y / s) }));
    const { width, height } = scene.scale;
    const aw = even(width / s) + 2;
    const ah = even(height / s) + 2;
    const src = scene.textures.get(maskKey).getSourceImage();
    const L = look;
    const key = `light_shafts_${serial++}`;
    const base = new Phaser.Display.BaseShader(key, FRAG, undefined, {
      uMask: { type: 'sampler2D', value: null },
      uMaskSize: { type: '2f', value: { x: src.width, y: src.height } },
      uView: { type: '2f', value: { x: 0, y: 0 } },
      uS0: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      uS1: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      uS2: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      uS3: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      uShape: { type: '4f', value: { x: L.height, y: L.light.x, z: L.fadeFrom, w: L.light.y } },
      uOcc: { type: 'sampler2D', value: null },
      uOccSize: { type: '2f', value: { x: aw, y: ah } },
      uOccK: { type: '3f', value: { x: 0, y: L.shadow.zMax, z: OCC_FLIP_Y ? 1 : 0 } },
      uLevels: { type: '4f', value: { x: L.levels[0], y: L.levels[1], z: L.levels[2], w: L.levels[3] } },
      uAlphas: { type: '4f', value: { x: L.alphas[0], y: L.alphas[1], z: L.alphas[2], w: L.alphas[3] } },
      uColor: { type: '3f', value: rgb(L.color) },
      uShimmer: { type: '3f', value: { x: L.shimmer.amount, y: L.shimmer.speed, z: L.shimmer.scale } },
      uT: { type: '1f', value: 0 },
      uFog: { type: 'sampler2D', value: null },
      uFogOrigin: { type: '2f', value: { x: 0, y: 0 } },
      uFogGrid: { type: '2f', value: { x: 1, y: 1 } },
      uFogCell: { type: '1f', value: 1 },
      uFogK: { type: '4f', value: { x: 1, y: L.fog.ref, z: L.fog.min, w: 0 } },
      uDust: { type: '4f', value: { x: L.dust.cell, y: L.dust.chance, z: L.dust.min, w: L.dust.alpha } },
      uDustFall: { type: '2f', value: { x: L.dust.fall, y: L.dust.swirl } },
      uDustColor: { type: '3f', value: rgb(L.dust.color) },
    });
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(lightingDepth + L.depthAboveLighting - 0.0005);
    const maskTex = scene.textures.get(maskKey).source[0].glTexture;
    this.shader.uniforms.uMask.value = maskTex;
    const fd = fog?.densityMap();
    this.shader.uniforms.uFog.value = fd ? fd.tex : maskTex;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScale(s).setDepth(lightingDepth + L.depthAboveLighting).setBlendMode(Phaser.BlendModes.ADD);
    // 影子的几张图：都按美术像素、和光柱输出图同一个左上角（世界美术像素 ix, iy）
    this.floor = scene.add.renderTexture(0, 0, aw, ah).setOrigin(0).setScale(s).setDepth(floorDepth).setAlpha(L.shadow.alpha);
    this.occ = scene.make.renderTexture({ x: 0, y: 0, width: aw, height: ah }, false).setOrigin(0);
    this.unlit = scene.make.renderTexture({ x: 0, y: 0, width: aw, height: ah }, false).setOrigin(0);
    this.shader.uniforms.uOcc.value = this.occ.texture.source[0].glTexture;
    this.stamp = scene.make.image({ key: '__WHITE' }, false);
    this.patch = scene.make.image({ key: maskKey }, false).setOrigin(0.5);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      this.occ.destroy();
      this.unlit.destroy();
      this.stamp.destroy();
      this.patch.destroy();
    });
  }

  /** 每帧镜头定下来、雾算完以后。t：世界时间（秒） */
  update(t: number): void {
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const ix = Math.floor(cam.scrollX / s) - 1;
    const iy = Math.floor(cam.scrollY / s) - 1;
    this.ix = ix;
    this.iy = iy;
    this.image.setPosition(ix * s, iy * s);
    this.floor.setPosition(ix * s, iy * s);
    const U = this.shader.uniforms;
    U.uView.value.x = ix;
    U.uView.value.y = iy;
    U.uT.value = t;
    // 离镜头最近的几道（看得见的范围再放宽一道光柱的长度）
    const L = this.look;
    const cx = (cam.scrollX + cam.width / 2) / s;
    const cy = (cam.scrollY + cam.height / 2) / s;
    const hw = cam.width / s / 2 + 40 + Math.abs(L.light.x) * L.height;
    const hh = cam.height / s / 2 + 40 + (1 - L.light.y) * L.height;
    this.near = this.spots
      .filter((p) => Math.abs(p.x - cx) < hw && Math.abs(p.y - cy) < hh)
      .sort((a, b) => (a.x - cx) ** 2 + (a.y - cy) ** 2 - ((b.x - cx) ** 2 + (b.y - cy) ** 2))
      .slice(0, Math.min(4, L.max));
    const slots = [U.uS0.value, U.uS1.value, U.uS2.value, U.uS3.value];
    slots.forEach((v, i) => {
      const p = this.near[i];
      v.x = p ? p.x : 0;
      v.y = p ? p.y : 0;
      v.z = p ? 1 : 0;
    });
    const any = this.near.length > 0;
    this.shader.setVisible(any);
    this.image.setVisible(any);
    const fd = this.fog?.densityMap();
    if (fd) {
      U.uFog.value = fd.tex;
      U.uFogOrigin.value.x = fd.originArtX;
      U.uFogOrigin.value.y = fd.originArtY;
      U.uFogGrid.value.x = fd.gw;
      U.uFogGrid.value.y = fd.gh;
      U.uFogCell.value = fd.cellArt;
      U.uFogK.value.x = fd.dMax;
      U.uFogK.value.w = 1;
    }
  }

  /**
   * 月光影子（每帧在 update 之后、会投影子的名单定下来以后）：离某道光斑够近的骑士、怪，
   * 剪影从脚底顺着光往反方向倒在地上（和 castShadows 一样的盖章法），只留在亮格子上；同时记下「挡到多高」给光柱用
   */
  shadows(casters: readonly Caster[]): void {
    const s = PIXEL.scale;
    const L = this.look;
    const SH = L.shadow;
    const U = this.shader.uniforms;
    const r2 = SH.range * SH.range;
    const list = casters.filter((c) => {
      const sp = c.sprite;
      if (!sp.visible || !sp.active) return false;
      const fx = (c.x ?? sp.x) / s;
      const fy = (c.y ?? sp.y) / s;
      return this.near.some((p) => (p.x - fx) ** 2 + (p.y - fy) ** 2 < r2);
    });
    this.floor.clear();
    this.occ.clear();
    if (list.length === 0) {
      this.floor.setVisible(false);
      U.uOccK.value.x = 0;
      return;
    }
    // 影子往哪倒、多长：光源那头的反方向，往上每高 1 像素倒出 |light| 个像素
    const dx = -L.light.x;
    const dy = -L.light.y;
    const len = Math.hypot(dx, dy);
    const rot = Math.atan2(dy, dx) + Math.PI / 2;
    const ix = this.ix;
    const iy = this.iy;
    const st = this.stamp;
    // 两张图一张画完再画另一张（同时开画会串：2026-11-29 实测「挡到多高」的红色画进了地上的影子）
    const draw = (rt: Phaser.GameObjects.RenderTexture, occ: boolean): void => {
      rt.beginDraw();
      for (const c of list) {
        const sp = c.sprite;
        const fr = sp.frame;
        const feet = frameFeet(fr);
        const fx = c.x ?? sp.x;
        const gy = (c.y ?? sp.y) + (feet - sp.originY * fr.height) * Math.abs(sp.scaleY);
        st.setTexture(sp.texture.key, fr.name)
          .setOrigin(sp.originX, feet / fr.height)
          .setFlipX(sp.flipX)
          .setRotation(rot)
          .setScale(Math.abs(sp.scaleX) / s, (Math.abs(sp.scaleY) / s) * len)
          .setAlpha(1);
        if (occ) {
          // 挡到多高：剪影最上面 = 头顶有多高（美术像素，按 zMax 记进红色），脚底 = 0
          const top = Math.min(1, (feet * Math.abs(sp.scaleY)) / s / SH.zMax);
          const ct = Math.round(top * 255) << 16;
          st.setTintFill(ct, ct, 0x000000, 0x000000);
        } else {
          st.setTintFill(0x000000);
        }
        rt.batchDraw(st, Math.round(fx / s) - ix, Math.round(gy / s) - iy);
      }
      rt.endDraw();
    };
    draw(this.floor, false);
    draw(this.occ, true);
    // 只留在亮格子上：铺满白、按光斑挖掉亮格子 = 「不是亮格子的地方」，再拿它把影子擦掉
    const un = this.unlit;
    un.clear();
    un.fill(0xffffff, 1);
    for (const p of this.near) un.erase(this.patch, p.x - ix, p.y - iy);
    this.floor.erase(un, 0, 0);
    this.floor.setVisible(true);
    U.uOccK.value.x = 1;
  }
}

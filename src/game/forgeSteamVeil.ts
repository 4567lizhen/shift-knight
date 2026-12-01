import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import { Rng } from '../rules/rng';
import type { FluidFog } from './fluidFog';
import { even, keepFramebuffer } from './pixelLayer';

/**
 * 骑士进了蒸汽，屏幕上盖一层蒸汽（2026-11-30 Jacky：「当玩家的角色进入到烟雾范围之内之后，要给玩家的屏幕上加一层被烟雾遮盖的效果。
 * 这个效果具体怎么做，自己上网查。目的就是要为了遮挡玩家的视线，让玩家远离这个区域，或者是摧毁其中的蒸汽装置」）。
 * 调研（docs/调研/锻造室-蒸汽遮挡视线.md）：俯视角游戏的做法都是「视野缩小」——人还看得见自己脚边一小圈，往外整个被盖住
 * （饥荒联机版沙尘暴、流放之路致盲把光照半径压到最小、我的世界失明的雾球、射击游戏的烟雾给「最大视野半径」）。
 * 这里：离骑士 clear 以内只盖薄薄一层，往外越来越厚，far 以外盖到 alpha，屏幕四边再厚一点；
 * 三档颜色、档和档之间 4×4 网点（和流体雾一个画法），纹路钉在世界上慢慢飘（跑起来看得出在蒸汽里穿行）。
 * 进去、出来都是渐变（rateIn / rateOut），越往蒸汽里面盖得越满。按美术像素画，放大 2 倍显示。数在 FORGE.steam.veil
 */
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uNoise;
uniform float uSize;
uniform vec2 uScreen;
uniform vec2 uKnight;
uniform vec2 uWorld;
uniform vec2 uWorld2;
uniform vec2 uOff1;
uniform vec2 uOff2;
uniform float uV;
uniform vec4 uR;
uniform float uEdge;
uniform vec3 uC0;
uniform vec3 uC1;
uniform vec3 uC2;
uniform sampler2D uFog;
uniform vec2 uFogOrigin;
uniform vec2 uFogSize;
uniform vec3 uFogK;

float bayer2(vec2 a) { a = floor(a); return fract(a.x / 2.0 + a.y * a.y * 0.75); }
float bayer4(vec2 a) { return bayer2(0.5 * a) * 0.25 + bayer2(a); }

void main() {
  vec2 px = floor(gl_FragCoord.xy);
  // 离骑士越远盖得越厚（uR = 近处半径、远处半径、近处多厚、远处多厚；美术像素）。
  // 没盖满时（uV < 1）看得见的那一圈更大：从屏幕外面缩进来，不是整屏一起变淡
  float d = distance(px + 0.5, uKnight);
  float grow = length(uScreen) * (1.0 - uV);
  // 近处那层薄的也跟着 uV 变淡（不然快退完时整屏留一层稀稀拉拉的网点）
  float a = mix(uR.z * uV, uR.w, smoothstep(uR.x + grow, uR.y + grow * 1.3, d));
  // 屏幕四边再厚一点
  vec2 e = min(px + 0.5, uScreen - px - 0.5) / uScreen.y;
  a += uEdge * uV * (1.0 - smoothstep(0.0, 0.3, min(e.x, e.y)));
  // 这一点地上的蒸汽有多浓（流体雾的网格，uFogK = 浓淡满格是多少、从多淡开始盖、多浓盖满）：被推开、扇开、炸开的地方这层也开
  float fd = texture2D(uFog, (px + 0.5 + uFogOrigin) / uFogSize).r * uFogK.x;
  a *= smoothstep(uFogK.y, uFogK.z, fd);
  // 一缕一缕：两张噪声各自飘（第二张放大一点），叠起来的纹路慢慢变形
  vec2 wp = px + uWorld;
  float n1 = texture2D(uNoise, (floor(wp + uOff1) + 0.5) / uSize).r;
  float n2 = texture2D(uNoise, (floor(px * 0.6 + uWorld2 + uOff2) + 0.5) / uSize).r;
  float n = (n1 + n2) * 0.5;
  float dens = a * (0.85 + 0.3 * n);
  // 盖多厚分五档（0 = 不盖），档和档之间用网点过渡
  float th = bayer4(mod(wp, 4.0));
  float q = clamp(floor(dens * 5.0 + th * 0.9 - 0.2), 0.0, 5.0) / 5.0;
  if (q <= 0.0) { gl_FragColor = vec4(0.0); return; }
  float al = min(q * 1.02, 0.96);
  // 颜色按纹路分三档：一缕一缕亮的是蒸汽（不是透出底下的暗处，那样像沙尘）
  float w = clamp(floor((n - 0.3) * 4.0 + th * 0.9), 0.0, 2.0);
  vec3 col = w < 0.5 ? uC0 : (w < 1.5 ? uC1 : uC2);
  gl_FragColor = vec4(col * al, al);
}
`;

let serial = 0;
const mod = (v: number, m: number): number => ((v % m) + m) % m;

export class ForgeSteamVeil {
  private readonly shader: Phaser.GameObjects.Shader;
  readonly image: Phaser.GameObjects.Image;
  private readonly noiseTex: Phaser.Renderer.WebGL.Wrappers.WebGLTextureWrapper;
  private readonly renderer: Phaser.Renderer.WebGL.WebGLRenderer;
  private readonly size = 128;
  private t = 0;
  /** 现在盖了多少（0~1；看得见的那一圈从屏幕外缩到 clear 那么大） */
  amount = 0;

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly fog: FluidFog,
  ) {
    const V = FORGE.steam.veil;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const aw = even(width / s);
    const ah = even(height / s);
    this.renderer = scene.renderer as Phaser.Renderer.WebGL.WebGLRenderer;
    const gl = this.renderer.gl;
    const dn = makeFogNoise(this.size, new Rng(97), [[4, 0.45], [8, 0.33], [16, 0.22]]);
    const db = new Uint8Array(this.size * this.size * 4);
    for (let i = 0; i < dn.length; i++) {
      const v = Math.round(dn[i] * 255);
      db[i * 4] = v;
      db[i * 4 + 1] = v;
      db[i * 4 + 2] = v;
      db[i * 4 + 3] = 255;
    }
    this.noiseTex = this.renderer.createTexture2D(0, gl.LINEAR, gl.LINEAR, gl.REPEAT, gl.REPEAT, gl.RGBA, db, this.size, this.size, false);
    const rgb = (v: number) => {
      const c = Phaser.Display.Color.IntegerToColor(v);
      return { x: c.red / 255, y: c.green / 255, z: c.blue / 255 };
    };
    const key = `forge_steam_veil_${serial++}`;
    const base = new Phaser.Display.BaseShader(key, FRAG, undefined, {
      uNoise: { type: 'sampler2D', value: null },
      uSize: { type: '1f', value: this.size },
      uScreen: { type: '2f', value: { x: aw, y: ah } },
      uKnight: { type: '2f', value: { x: aw / 2, y: ah / 2 } },
      uWorld: { type: '2f', value: { x: 0, y: 0 } },
      uWorld2: { type: '2f', value: { x: 0, y: 0 } },
      uOff1: { type: '2f', value: { x: 0, y: 0 } },
      uOff2: { type: '2f', value: { x: 0, y: 0 } },
      uV: { type: '1f', value: 0 },
      uR: { type: '4f', value: { x: V.clear / s, y: V.far / s, z: V.near, w: V.alpha } },
      uEdge: { type: '1f', value: V.edge },
      uC0: { type: '3f', value: rgb(V.colors[0]) },
      uC1: { type: '3f', value: rgb(V.colors[1]) },
      uC2: { type: '3f', value: rgb(V.colors[2]) },
      uFog: { type: 'sampler2D', value: null },
      uFogOrigin: { type: '2f', value: { x: 0, y: 0 } },
      uFogSize: { type: '2f', value: { x: 1, y: 1 } },
      uFogK: { type: '3f', value: { x: 1, y: V.fog[0], z: V.fog[1] } },
    });
    this.shader = scene.add.shader(base, 0, 0, aw, ah).setDepth(V.depth - 0.0005);
    this.shader.uniforms.uNoise.value = this.noiseTex;
    this.shader.uniforms.uFog.value = fog.densityMap().tex;
    this.shader.setRenderToTexture(`${key}_out`);
    keepFramebuffer(this.shader);
    this.image = scene.add.image(0, 0, `${key}_out`).setOrigin(0).setScrollFactor(0).setScale(s).setDepth(V.depth);
    this.shader.setVisible(false);
    this.image.setVisible(false);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => this.renderer.deleteTexture(this.noiseTex));
  }

  /** 每帧：target = 该盖多少（0~1，按骑士脚边蒸汽多浓算好的），往它靠 */
  update(dt: number, target: number): void {
    const V = FORGE.steam.veil;
    const rate = target > this.amount ? V.rateIn : V.rateOut;
    this.amount += (target - this.amount) * (1 - Math.exp(-rate * dt));
    if (this.amount < 0.01 && target <= 0) this.amount = 0;
    this.t += dt;
    const on = this.amount > 0.01;
    this.shader.setVisible(on);
    this.image.setVisible(on);
  }

  /** 画之前（镜头、雾网格这一帧都定了以后）：(kx, ky) = 骑士身子中间（世界坐标） */
  render(kx: number, ky: number): void {
    if (!this.image.visible) return;
    const V = FORGE.steam.veil;
    const s = PIXEL.scale;
    const cam = this.scene.cameras.main;
    const U = this.shader.uniforms;
    const ax = Math.floor(cam.scrollX / s);
    const ay = Math.floor(cam.scrollY / s);
    U.uV.value = this.amount;
    U.uKnight.value.x = (kx - cam.scrollX) / s;
    U.uKnight.value.y = (ky - cam.scrollY) / s;
    U.uWorld.value.x = mod(ax, this.size);
    U.uWorld.value.y = mod(ay, this.size);
    U.uWorld2.value.x = mod(ax * 0.6, this.size);
    U.uWorld2.value.y = mod(ay * 0.6, this.size);
    U.uOff1.value.x = mod(Math.floor(this.t * V.drift[0]), this.size);
    U.uOff1.value.y = mod(Math.floor(this.t * V.drift[1]), this.size);
    U.uOff2.value.x = mod(Math.floor(this.t * -V.drift[1] * 0.7), this.size);
    U.uOff2.value.y = mod(Math.floor(this.t * V.drift[0] * 0.7), this.size);
    const F = this.fog.densityMap();
    U.uFogOrigin.value.x = ax - F.originArtX;
    U.uFogOrigin.value.y = ay - F.originArtY;
    U.uFogSize.value.x = F.cellArt * F.gw;
    U.uFogSize.value.y = F.cellArt * F.gh;
    U.uFogK.value.x = F.dMax;
  }
}

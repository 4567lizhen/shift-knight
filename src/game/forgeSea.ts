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
uniform vec4 uPool;
uniform vec4 uBoil;
uniform vec4 uBoil2;
uniform float uChurn;
uniform vec4 uHeave;
uniform vec4 uRip;
uniform vec4 uImp[8];
uniform vec4 uHead[8];
uniform vec4 uFloodR[4];
uniform float uFloodF[4];
uniform vec4 uLake;
uniform vec4 uB[NBUB];
uniform float uBL[NBUB];
uniform float uE[7];
uniform vec3 uTone[8];

float vn(vec2 v, float s) { return texture2D(uNoise, (v + vec2(s * 17.31, s * 29.17)) * uK.x).r; }
float fbm(vec2 v, float s) { return vn(v, s) * 0.6 + vn(v * 2.1, s + 7.0) * 0.3 + vn(v * 4.3, s + 13.0) * 0.1; }
float h21(vec2 c, float s) { return fract(sin(dot(c, vec2(127.1, 311.7)) + s * 74.7) * 43758.5453); }
float m2(vec2 a) { return mod(2.0 * a.x + 3.0 * a.y, 4.0); }
float bayer(vec2 p) { vec2 a = mod(p, 4.0); return (4.0 * m2(mod(a, 2.0)) + m2(floor(a / 2.0)) + 0.5) / 16.0; }

// 渣块：x = 有没有、y = 离块边多远（美术像素）、z = 这一块的编号（0–1）
// maxR：块最大多大（离块心最远几个美术像素；水渠里按渠宽限，不然一块就横过整条渠）
vec3 raft(vec2 f, vec2 q, vec2 p, float sc, float cover, float seed, float T, float maxR) {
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
  edge = min(edge, maxR - f1 * sc);
  return edge > 0.0 ? vec3(1.0, edge, id) : vec3(0.0);
}

void main() {
  vec2 p = uView + floor(gl_FragCoord.xy);
  float t = uTime;
  vec2 dir = uFlow.xy;
  float spd = uFlow.z;
  float T = uFlow.w;
  float rsc = 1.0;
  float maxR = 999.0;
  bool inPool = false;
  bool noSlag = false;
  bool isChan = false;
  bool floodEdge = false;
  float pr = 999.0;
  // 圆池、水渠：这一格在哪条渠上、往哪流（流向图）；不在渠上就是圆池（uFlow 就是圆池的）
  if (uSurf.x > 0.5) {
    vec2 ci = floor((p - uMapK.xy) / uMapK.z);
    vec4 m = texture2D(uMap, (ci + 0.5) / uMapK.w);
    if (m.a > 0.5) { isChan = true; dir = normalize(m.rg * 2.0 - 1.0); spd = uSurf.z * (m.b > 0.5 ? FALLMUL : 1.0); T = uSurf.w; rsc = uK.z; maxR = uK.w; }
    else {
      // 圆池（和池边接水渠的出水口）里没有渣（2026-11-29 Jacky：「把大池子中的炉渣完全去掉」）
      noSlag = true;
      if (uPool.w > 0.5) { pr = distance(p, uPool.xy); inPool = pr < uPool.z + 6.0; }
    }
  }
  // 沉下去的工段：铁水从四边往中间漫（前沿不齐），漫到的地方就是铁水湖（凉、渣多）；还没漫到的地方透明（露出底下正在沉的地板），渠照旧
  if (uSurf.x > 0.5) {
    bool inZone = false;
    bool flooded = false;
    for (int i = 0; i < 4; i++) {
      float F = uFloodF[i];
      if (F <= 0.0) continue;
      vec4 R = uFloodR[i];
      if (p.x < R.x || p.x >= R.z || p.y < R.y || p.y >= R.w) continue;
      inZone = true;
      float d = min(min(p.x - R.x, R.z - 1.0 - p.x), min(p.y - R.y, R.w - 1.0 - p.y));
      float front = F + (vn(p * 0.09 + vec2(float(i) * 13.0, t * 0.3), 601.0) - 0.5) * 2.0 * FJAG;
      if (d < front) {
        flooded = true;
        if (d > front - 1.5) floodEdge = true;
      }
    }
    if (flooded) { dir = uLake.xy; spd = uLake.z; T = uLake.w; rsc = 1.0; maxR = 999.0; noSlag = false; isChan = false; }
    else if (inZone && !isChan) { gl_FragColor = vec4(0.0); return; }
  }
  // 取噪声的位置：圆池里绕池心来回晃（越往外越晚一拍，翻滚着晃；来回晃，不会越拧越紧）、扭得更快
  vec2 pc = p;
  float wk = 1.0;
  if (inPool) {
    // 要喷发的时候（uChurn 0 → 1）晃得更凶、扭得更快
    float a = uBoil.w * (1.0 + 2.0 * uChurn) * sin(uBoil2.x * (1.0 + uChurn) * t - pr * uBoil2.y);
    vec2 dv = p - uPool.xy;
    float cs = cos(a);
    float sn = sin(a);
    pc = uPool.xy + vec2(dv.x * cs - dv.y * sn, dv.x * sn + dv.y * cs);
    wk = uBoil2.z * (1.0 + 2.0 * uChurn);
  }
  // 要喷发：池心一片往上拱，把旁边的液面往外顶
  float hk = uHeave.w;
  float hd = 999.0;
  if (inPool && hk > 0.0) {
    vec2 dv = p - uHeave.xy;
    hd = length(dv);
    float R = uHeave.z * 2.5;
    if (hd < R && hd > 0.001) pc -= dv / hd * (1.0 - hd / R) * HPUSH * hk;
  }
  // 正在鼓起的泡把旁边的液面往外顶（渣块、流纹被推开）
  for (int i = 0; i < NBUB; i++) {
    float life = uBL[i];
    if (life <= 0.0) continue;
    vec4 b = uB[i];
    float k = (t - b.w) / life;
    if (k < 0.0 || k >= uK.y) continue;
    vec2 dv = p - b.xy;
    float rr = length(dv);
    float R = b.z * 1.8;
    if (rr < R && rr > 0.001) pc -= dv / rr * (1.0 - rr / R) * b.z * 0.4 * (k / uK.y);
  }
  // 顺流的坐标：fx 沿着流向（往前漂），fy 横着
  vec2 side = vec2(-dir.y, dir.x);
  float fx = dot(pc, dir) - spd * t;
  float fy = dot(pc, side);
  // ① 液面
  float qx = fbm(vec2(fx * 0.025 + t * 0.04 * wk, fy * 0.06), 3.0);
  float qy = fbm(vec2(fx * 0.025, fy * 0.06 - t * 0.04 * wk), 9.0);
  float liq = fbm(vec2(fx * 0.022 + qx * 1.6, fy * 0.08 + qy * 1.6), 17.0);
  float streak = 1.0 - min(1.0, abs(fbm(vec2(fx * 0.035 + qx * 2.2, fy * 0.16 + qy * 2.2), 29.0) - 0.5) * 9.0);
  float heat = 0.56 + T * 0.26 + (liq - 0.5) * 0.55 + streak * 0.22;
  // ② 渣块
  float cover = 0.75 - T * 0.65;
  vec2 f = vec2(fx, fy);
  vec2 q = vec2(qx, qy);
  vec3 r = vec3(0.0);
  if (!noSlag) {
    r = raft(f, q, pc, 30.0 * rsc, cover, 101.0, T, maxR);
    if (r.x < 0.5) r = raft(f, q, pc, 13.0 * rsc, cover * 0.8, 201.0, T, maxR);
  }
  if (r.x > 0.5) {
    float crust = 0.06 + 0.1 * fbm(f * 0.07, 61.0) + 0.05 * r.z;
    float rim = max(0.0, 1.0 - r.y / 3.2);
    heat = crust + (min(heat, 0.85) - crust) * rim * rim;
    if (r.y < 1.1) heat = max(heat, 0.8 + 0.1 * T);
  }
  // ⑤ 沸腾：圆池里一格格的小泡（每格隔一阵在格子里随机一点冒一个：鼓起，外圈一圈暗 → 破开荡一圈亮）
  if (inPool && pr < uPool.z - 3.0 && r.x < 0.5) {
    float S = uBoil.x;
    vec2 cell = floor(p / S);
    float per = uBoil.y * (1.0 - 0.6 * uChurn) * (0.6 + 0.8 * h21(cell, 401.0));
    float ph = h21(cell, 402.0) * per;
    float cyc = floor((t + ph) / per);
    float k = fract((t + ph) / per) / uBoil.z;
    // 只有一部分格子在冒（不然满池子一格一个，排得太匀）
    if (k < 1.0 && h21(cell + cyc * 1.37, 406.0) < BOILDENSE + (1.0 - BOILDENSE) * 0.7 * uChurn) {
      vec2 o = vec2(h21(cell + cyc * 7.13, 403.0), h21(cell + cyc * 3.71, 404.0));
      vec2 c = (cell + 0.2 + 0.6 * o) * S;
      float rad = mix(uBoil2.w, BOILRMAX, h21(cell + cyc, 405.0));
      float rr = length(vec2(p.x - c.x, (p.y - c.y) * 1.2));
      if (k < 0.65) {
        float R = rad * (0.5 + 0.5 * k / 0.65);
        if (rr < R) heat = max(heat, 0.97);
        else if (rr < R + 1.0) heat = min(heat, 0.5);
      } else {
        float R = rad * (1.0 + (k - 0.65) / 0.35 * 0.8);
        if (abs(rr - R) < 0.75) heat = max(heat, 0.97);
      }
    }
  }
  // ④ 冒泡
  for (int i = 0; i < NBUB; i++) {
    float life = uBL[i];
    if (life <= 0.0) continue;
    vec4 b = uB[i];
    float age = t - b.w;
    if (age < 0.0 || age > life) continue;
    float rr = length(vec2(p.x - b.x, (p.y - b.y) * 1.2));
    float k = age / life;
    if (k < uK.y) {
      // 鼓起：一个球——橙色的球身（中间亮、往边上暗）、左上一点白高光、外圈一圈暗边（亮的圆池上也看得出鼓）
      float R = b.z * (0.35 + (k / uK.y) * 0.65);
      if (rr < R) {
        vec2 rel = vec2(p.x - b.x, (p.y - b.y) * 1.2) / R;
        heat = length(rel - vec2(-0.35, -0.4)) < 0.3 ? 0.97 : mix(0.86, 0.64, rr / R);
      } else if (rr < R + 1.3) heat = min(heat, 0.2);
    } else {
      // 破开：亮环往外荡，环里面紧贴一圈暗的（溅开的凹坑边），中间亮一下再暗回去
      float kk = (k - uK.y) / (1.0 - uK.y);
      float R = b.z * (1.0 + kk * 1.5);
      if (abs(rr - R) < 1.1) heat = max(heat, 0.95 - kk * 0.4);
      else if (abs(rr - (R - 1.8)) < 0.8) heat = min(heat, 0.5 + kk * 0.3);
      else if (rr < R * 0.7) heat = max(heat, (0.95 - kk * 0.55) * (1.0 - (rr / (R * 0.7)) * 0.6));
    }
  }
  // 漫过来的铁水最前面那一圈最亮
  if (floodEdge) heat = max(heat, 0.93);
  // 水渠、瀑布往前流的头：最前面最亮，往后一小截慢慢回到平常（和漫过来的那圈前沿一样亮）
  for (int i = 0; i < 8; i++) {
    vec4 h = uHead[i];
    if (h.w < 0.5) continue;
    float d = distance(p, h.xy);
    if (d < HHOT) heat = max(heat, 0.95 - 0.22 * d / HHOT);
  }
  // 平台边的铁水落进湖里的地方：落点那一小片被冲得翻亮，一圈圈涟漪往外荡
  for (int i = 0; i < 8; i++) {
    vec4 c = uImp[i];
    if (c.w < 0.5) continue;
    vec2 dv = p - c.xy;
    float d = length(vec2(dv.x, dv.y * IFLAT));
    if (d > IREACH + 2.0) continue;
    if (d < ICHURN * (0.8 + 0.4 * vn(p * 0.3 + vec2(t * 3.0, c.z), 701.0))) heat = max(heat, 0.88 + 0.1 * vn(p * 0.5 + vec2(0.0, t * 6.0), 703.0));
    for (int k = 0; k < IRINGS; k++) {
      float R = fract(t * ISPEED / IREACH + c.z + float(k) / float(IRINGS)) * IREACH;
      float fade = 1.0 - R / IREACH;
      if (R > ICHURN && abs(d - R) < 1.0) heat = max(heat, 0.6 + 0.35 * fade);
      else if (R > ICHURN && abs(d - (R - 2.0)) < 0.8) heat = min(heat, mix(heat, 0.25, fade));
    }
  }
  if (inPool) {
    heat += 0.08 * uChurn;
    // 拱起的那一片：被底下的气顶起来的表层——撑开的表皮颜色深一点，上面裂出白热的缝，边上不规则、一圈暗边（不是光滑的球）
    if (hk > 0.0) {
      vec2 dv = p - uHeave.xy;
      float ang = atan(dv.y, dv.x);
      float R = uHeave.z * (0.45 + 0.55 * hk) * (0.75 + 0.5 * vn(vec2(ang * 3.0, t * 0.8), 501.0));
      if (hd < R) {
        heat = mix(heat, 0.74, hk * 0.85);
        float cr = abs(vn(dv * 0.22 + vec2(t * 0.6, 0.0), 503.0) - 0.5);
        if (cr < 0.035 + 0.04 * hk) heat = 0.98;
      } else if (hd < R + 1.6) heat = min(heat, 0.5);
      // 液面往外推的波：断断续续、歪歪扭扭（跟着噪声错开），离中心越远越弱
      if (pr > R && pr < uPool.z * WREACH) {
        float w = sin((pr + 5.0 * vn(p * 0.07 + vec2(t * 0.4, 0.0), 505.0) - t * WSPEED) * 6.2832 / WLEN);
        float fade = 1.0 - pr / (uPool.z * WREACH);
        if (vn(p * 0.09, 507.0) > 0.35) {
          if (w < -0.93) heat = min(heat, mix(heat, 0.6, hk * fade));
          else if (w > 0.96) heat = max(heat, 0.97);
        }
      }
    }
    // 爆了以后池面荡开几圈涟漪（uRip.w − 1 = 从多大开始荡：接着喷发图里最后那圈）
    if (uRip.w > 0.5) {
      float age = t - uRip.z;
      for (int i = 0; i < RRINGS; i++) {
        float a = age - float(i) * RGAP;
        if (a <= 0.0 || a > RLIFE) continue;
        float R = uRip.w - 1.0 + a * RSPEED;
        float rr = distance(p, uRip.xy);
        if (abs(rr - R) < 1.2) heat = max(heat, 0.97);
        else if (abs(rr - (R - 2.4)) < 1.0) heat = min(heat, 0.55 + 0.4 * a / RLIFE);
      }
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
  /** size × size，每格 [dx, dy]（单位向量；不在渠上是 null）；第三个数 1 = 瀑布（往下流得快） */
  dirs: ([number, number] | [number, number, number] | null)[];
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
  /** 泡破开那一下（世界坐标、泡多大：美术像素）：崩火星、溅铁水、打暖光 */
  onPop?: (x: number, y: number, kind: MeltKind, r: number) => void;
  /** 水渠多宽（屏幕像素）：渠里的渣块最长不超过它（FORGE.melt.channelSlag） */
  channelWidth?: number;
  /** 圆池现在灌到多大（世界坐标的池心、铁水面半径；没灌 = null）：沸腾、翻滚、隔一阵冒一个大泡 */
  pool?: () => { x: number; y: number; r: number } | null;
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
  private readonly bufB = new Float32Array(FORGE.melt.bubbles.max * 4);
  private readonly bufL = new Float32Array(FORGE.melt.bubbles.max);
  private readonly floodR = new Float32Array(16);
  private readonly imp = new Float32Array(32);
  private readonly head = new Float32Array(32);
  /** 这一帧铁水落进湖的地方（世界坐标），冒泡用 */
  private impacts: { x: number; y: number }[] = [];
  private impAcc = 0;
  private readonly floodF = new Float32Array(4);
  private spawnAcc = 0;
  /** 圆池里离下一个大泡还有多久 */
  private burpWait = 1;
  /** 正在漂的尸体：图、每秒往哪边漂多快（视差空间里的像素） */
  private readonly floats: { im: Phaser.GameObjects.Image; ring: Phaser.GameObjects.Image | null; dy: number; fps: number; frames: number; age: number; life: number }[] = [];
  /** 离下一具漂尸还有多久；上一帧的世界时间 */
  private floatWait = 1;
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
        mb[i * 4 + 2] = d[2] ? 255 : 0;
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
    const frag = FRAG.replace(/DITHER/g, M.dither.toFixed(4)).replace(/NBUB/g, String(M.bubbles.max)).replace(/BOILRMAX/g, M.boil.r[1].toFixed(2)).replace(/BOILDENSE/g, M.boil.dense.toFixed(3))
      .replace(/HPUSH/g, M.erupt.heave.push.toFixed(2))
      .replace(/WLEN/g, M.erupt.heave.waves.len.toFixed(2))
      .replace(/WSPEED/g, M.erupt.heave.waves.speed.toFixed(2))
      .replace(/WREACH/g, M.erupt.heave.waves.reach.toFixed(3))
      .replace(/RRINGS/g, String(M.erupt.ripple.rings))
      .replace(/RGAP/g, M.erupt.ripple.gap.toFixed(3))
      .replace(/RLIFE/g, M.erupt.ripple.life.toFixed(3))
      .replace(/RSPEED/g, M.erupt.ripple.speed.toFixed(2))
      .replace(/FJAG/g, FORGE.sinkLook.jag.toFixed(2))
      .replace(/HHOT/g, FORGE.molten.stream.hot.toFixed(2))
      .replace(/FALLMUL/g, FORGE.pourArt.fall.speed.toFixed(2))
      .replace(/IFLAT/g, FORGE.pourImpact.flat.toFixed(2))
      .replace(/IREACH/g, FORGE.pourImpact.reach.toFixed(2))
      .replace(/ICHURN/g, FORGE.pourImpact.churn.toFixed(2))
      .replace(/IRINGS/g, String(FORGE.pourImpact.rings))
      .replace(/ISPEED/g, FORGE.pourImpact.speed.toFixed(2));
    // 水渠里渣块离块心最远几个美术像素：渠宽（美术像素）× channelSlag 的一半
    const slagR = opts.channelWidth ? (opts.channelWidth / s) * M.channelSlag * 0.5 : 999;
    const Bo = M.boil;
    const base = new Phaser.Display.BaseShader(key, frag, undefined, {
      uNoise: { type: 'sampler2D', value: null },
      uMap: { type: 'sampler2D', value: null },
      uView: { type: '2f', value: { x: 0, y: 0 } },
      uTime: { type: '1f', value: 0 },
      // 湖：流向、快慢、多烫；圆池、水渠：x = 有流向图，y = 圆池转多快，z = 水渠流多快，w = 水渠多烫（圆池多烫放在 uFlow.w）
      uFlow: fm ? { type: '4f', value: { x: px / pl, y: py / pl, z: pl, w: M.temp.pool } } : { type: '4f', value: { x: lx / ll, y: ly / ll, z: ll, w: M.temp.lake } },
      uSurf: { type: '4f', value: { x: fm ? 1 : 0, y: pl, z: M.flow.channel, w: M.temp.channel } },
      uMapK: { type: '4f', value: fm ? { x: fm.ox / s, y: fm.oy / s, z: fm.cell / s, w: fm.size } : { x: 0, y: 0, z: 1, w: 1 } },
      // x = 噪声图上一个起伏占多少（1 / bumps），y = 泡第几成破开，z = 水渠里的渣块缩成几成大（渠窄），w = 水渠里渣块最大半径（美术像素）
      uK: { type: '4f', value: { x: 1 / M.noise.bumps, y: M.bubbles.pop, z: M.raftScale.channel, w: slagR } },
      // 圆池（这一层的美术像素）：池心、现在铁水面多大、有没有
      uPool: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      // 沸腾：x 小泡格子多大、y 每格平均几秒冒一个、z 一个周期里泡占几成；w 翻滚来回晃多少（弧度）
      uBoil: { type: '4f', value: { x: Bo.cell, y: Bo.every, z: Bo.life, w: Bo.swirl } },
      // x 晃得多快（弧度 / 秒）、y 越往外晚多少拍（每美术像素）、z 圆池里液面扭得快几倍、w 小泡最小半径
      uBoil2: { type: '4f', value: { x: Bo.swirlSpeed, y: Bo.ripple, z: Bo.warp, w: Bo.r[0] } },
      // 圆池要喷发了（0 平时 → 1 喷的那一下）：翻滚、沸腾都更凶
      uChurn: { type: '1f', value: 0 },
      // 要喷发时池心拱起那一片（这一层的美术像素：中心、半径、拱到几成）；爆了以后的涟漪（中心、几时开始、有没有）
      uHeave: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
      // 沉下去的工段（这一层的美术像素：左上右下）、铁水从四边漫进来多深（0 = 没有）；漫到的地方按铁水湖画（流向、快慢、多烫）
      // 平台边铁水落进湖的地方（这一层的美术像素：x、y、错开的相位、有没有）
      uImp: { type: '4fv', value: this.imp },
      // 水渠、瀑布往前流的头（这一层的美术像素：x、y、—、有没有）
      uHead: { type: '4fv', value: this.head },
      uFloodR: { type: '4fv', value: this.floodR },
      uFloodF: { type: '1fv', value: this.floodF },
      uLake: { type: '4f', value: { x: lx / ll, y: ly / ll, z: ll, w: M.temp.lake } },
      uRip: { type: '4f', value: { x: 0, y: 0, z: 0, w: 0 } },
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

  /**
   * 这一帧平台边的铁水落进湖的地方（世界坐标，最多 FORGE.pourImpact.max 个）：湖面在那里翻亮、荡涟漪、多冒泡。
   * 湖有视差：世界上一点 W 在湖这一层的位置 = W − 镜头 × (1 − 视差)，每帧跟着镜头重算，看着就一直在那股铁水底下
   */
  setImpacts(pts: { x: number; y: number; seed: number }[]): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    this.imp.fill(0);
    this.impacts = pts;
    pts.forEach((q, i) => {
      if (i >= 8) return;
      this.imp[i * 4] = (q.x - cam.scrollX * (1 - this.par)) / s;
      this.imp[i * 4 + 1] = (q.y - cam.scrollY * (1 - this.par)) / s;
      this.imp[i * 4 + 2] = (q.seed * 0.618) % 1;
      this.imp[i * 4 + 3] = 1;
    });
  }

  /** 这一帧往前流的头（世界坐标）：最多 8 个，挑离镜头中心最近的 */
  setHeads(pts: { x: number; y: number }[]): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    const cx = cam.scrollX + cam.width / 2;
    const cy = cam.scrollY + cam.height / 2;
    const near = pts.length > 8 ? [...pts].sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy)).slice(0, 8) : pts;
    this.head.fill(0);
    near.forEach((q, i) => {
      this.head[i * 4] = (q.x - cam.scrollX * (1 - this.par)) / s;
      this.head[i * 4 + 1] = (q.y - cam.scrollY * (1 - this.par)) / s;
      this.head[i * 4 + 3] = 1;
    });
  }

  /** 第 i 块沉下去的工段（世界坐标的长方形；null = 没有）：铁水从四边往里漫了 front 像素（世界像素） */
  setFlood(i: number, r: { x0: number; y0: number; x1: number; y1: number } | null, front: number): void {
    const s = PIXEL.scale;
    if (!r || front <= 0) {
      this.floodF[i] = 0;
      return;
    }
    this.floodR[i * 4] = r.x0 / s;
    this.floodR[i * 4 + 1] = r.y0 / s;
    this.floodR[i * 4 + 2] = r.x1 / s;
    this.floodR[i * 4 + 3] = r.y1 / s;
    this.floodF[i] = front / s;
  }

  /** 圆池翻滚得多凶（0 平时 → 1 喷发那一下） */
  setChurn(k: number): void {
    this.shader.uniforms.uChurn.value = k;
  }

  /** 要喷发：池心（世界坐标）拱到几成（0 = 没拱） */
  setHeave(x: number, y: number, k: number): void {
    const v = this.shader.uniforms.uHeave.value;
    const s = PIXEL.scale;
    v.x = (x - this.scene.cameras.main.scrollX * (1 - this.par)) / s;
    v.y = (y - this.scene.cameras.main.scrollY * (1 - this.par)) / s;
    v.z = FORGE.melt.erupt.heave.r;
    v.w = k;
  }

  /** 喷发爆开：从这一点（世界坐标）荡开几圈涟漪，从 r0 美术像素那么大开始 */
  startRipple(x: number, y: number, r0 = 0): void {
    const v = this.shader.uniforms.uRip.value;
    const s = PIXEL.scale;
    v.x = (x - this.scene.cameras.main.scrollX * (1 - this.par)) / s;
    v.y = (y - this.scene.cameras.main.scrollY * (1 - this.par)) / s;
    v.z = this.lastT;
    v.w = 1 + r0;
  }

  /** 指定地方冒一个泡（世界坐标、美术像素的半径、活多久）：铁水滴落回池子冒一下。名额满了挤掉最早的 */
  addBubble(x: number, y: number, r: number, life: number, kind: MeltKind): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    if (this.bubbles.length >= FORGE.melt.bubbles.max) this.bubbles.shift();
    this.bubbles.push({ x: (x - cam.scrollX * (1 - this.par)) / s, y: (y - cam.scrollY * (1 - this.par)) / s, r, t0: this.lastT, life, kind, popped: false });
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
    // 圆池现在多大（只有圆池、水渠那一份有）
    const P = this.opts.pool?.() ?? null;
    const UP = this.shader.uniforms.uPool.value;
    const s = PIXEL.scale;
    UP.w = P ? 1 : 0;
    if (P) {
      UP.x = P.x / s;
      UP.y = P.y / s;
      UP.z = P.r / s;
    }
    this.bubble(dt, t);
    if (P) this.burp(dt, t, P);
  }

  /** 圆池隔一阵冒一个大泡（翻滚）：池里随机一点，整个泡在铁水面里面 */
  private burp(dt: number, t: number, P: { x: number; y: number; r: number }): void {
    if (dt <= 0 || dt > 1 || !this.image.visible) return;
    const G = FORGE.melt.boil.big;
    this.burpWait -= dt;
    if (this.burpWait > 0) return;
    this.burpWait = G.every[0] + Math.random() * (G.every[1] - G.every[0]);
    if (this.bubbles.length >= FORGE.melt.bubbles.max) return;
    const s = PIXEL.scale;
    const r = G.r[0] + Math.random() * (G.r[1] - G.r[0]);
    const room = P.r / s - r * 1.6 - 4;
    if (room <= 0) return;
    const a = Math.random() * Math.PI * 2;
    const d = Math.sqrt(Math.random()) * room;
    this.bubbles.push({ x: P.x / s + Math.cos(a) * d, y: P.y / s + Math.sin(a) * d, r, t0: t, life: G.life[0] + Math.random() * (G.life[1] - G.life[0]), kind: 'pool', popped: false });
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
          this.opts.onPop?.(w.x, w.y, b.kind, b.r);
        }
      }
      for (let i = this.bubbles.length - 1; i >= 0; i--) if (t - this.bubbles[i].t0 > this.bubbles[i].life) this.bubbles.splice(i, 1);
      // 铁水落进湖的地方多冒泡
      if (this.impacts.length > 0) {
        this.impAcc += FORGE.pourImpact.bubbles * this.impacts.length * dt;
        while (this.impAcc >= 1) {
          this.impAcc -= 1;
          if (this.bubbles.length >= B.max) continue;
          const q = this.impacts[Math.floor(Math.random() * this.impacts.length)];
          const a = Math.random() * Math.PI * 2;
          const d = 10 + Math.random() * 40;
          const wx = q.x + Math.cos(a) * d;
          const wy = q.y + Math.sin(a) * d * 0.6;
          this.bubbles.push({ x: (wx - cam.scrollX * (1 - this.par)) / s, y: (wy - cam.scrollY * (1 - this.par)) / s, r: 3 + Math.random() * 3, t0: t, life: 0.6 + Math.random() * 0.4, kind: 'lake', popped: false });
        }
      }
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
   * 漂尸：画面里露出铁水湖、看得到的漂尸又不到 visible 具时，隔 every 秒在露出来的湖面上浮上来一具（fade 秒慢慢显形），
   * 跟着湖面的铁水一起漂（和着色器里铁水流的方向、快慢一样），漂够 life 秒或者离镜头很远了就沉下去收掉；同时最多 max 具。
   * 放在视差空间里（视差 p 的东西画在 位置 − 镜头 × p），所以会从平台下面漂过去（被地板挡住）
   */
  private drift(dt: number, t: number): void {
    if (dt <= 0 || dt > 1) return;
    const C = FORGE.sea.corpses;
    const cam = this.scene.cameras.main;
    const p = FORGE.sea.parallax;
    const fl = this.flowAt(0, 0);
    const s = PIXEL.scale;
    // 视差空间的点现在看着在世界的哪
    const seen = (x: number, y: number) => ({ x: x + cam.scrollX * (1 - p), y: y + cam.scrollY * (1 - p) });
    let visible = 0;
    for (let i = this.floats.length - 1; i >= 0; i--) {
      const c = this.floats[i];
      c.age += dt;
      c.im.x += fl.x * fl.v * s * dt;
      c.im.y += fl.y * fl.v * s * dt;
      c.im.setFrame(Math.floor(t * c.fps + c.life) % c.frames);
      const w = seen(c.im.x, c.im.y);
      const far = Math.abs(w.x - cam.midPoint.x) > cam.width * 1.5 || Math.abs(w.y - cam.midPoint.y) > cam.height * 1.5;
      if (far && c.age < c.life - C.fade) c.life = c.age + C.fade;
      const a = Math.min(1, c.age / C.fade, (c.life - c.age) / C.fade);
      c.im.setAlpha(Math.max(0, a));
      c.ring?.setPosition(c.im.x, c.im.y + c.dy).setAlpha(Math.max(0, a));
      if (c.age >= c.life) {
        c.im.destroy();
        c.ring?.destroy();
        this.floats.splice(i, 1);
        continue;
      }
      if (w.x > cam.scrollX && w.x < cam.scrollX + cam.width && w.y > cam.scrollY && w.y < cam.scrollY + cam.height && this.opts.where?.(w.x, w.y)) visible++;
    }
    this.floatWait -= dt;
    if (this.floatWait > 0 || visible >= C.visible || this.floats.length >= C.max || !this.opts.where) return;
    const keys = C.keys.filter((k) => this.scene.textures.exists(k));
    if (keys.length === 0) return;
    // 画面里露出来的湖面上挑一点（离画面边留一点，免得一冒出来就只露半截）
    let spot: { x: number; y: number } | null = null;
    for (let k = 0; k < 24 && !spot; k++) {
      const x = cam.scrollX + 60 + Math.random() * (cam.width - 120);
      const y = cam.scrollY + 60 + Math.random() * (cam.height - 120);
      if (this.opts.where(x, y) && this.opts.where(x - 40, y) && this.opts.where(x + 40, y)) spot = { x, y };
    }
    if (!spot) return;
    this.floatWait = C.every[0] + Math.random() * (C.every[1] - C.every[0]);
    const key = keys[Math.floor(Math.random() * keys.length)];
    const a = ART.get(key) as { frames?: number; fps?: number } | undefined;
    const x = spot.x - cam.scrollX * (1 - p);
    const y = spot.y - cam.scrollY * (1 - p);
    const im = this.scene.add.image(Math.round(x / 2) * 2, Math.round(y / 2) * 2, key, 0).setScale(2).setScrollFactor(p).setDepth(FORGE.sea.depth + 0.15).setFlipX(Math.random() < 0.5).setAlpha(0);
    // 底下一圈被烫亮、被挤开的铁水（漂尸是暗的铁块，不然混在湖面的黑渣里看不出来）
    // 圈比漂尸宽一截、落在它下半身（吃水线）那里
    const ring = this.scene.add.image(im.x, im.y, this.floatRing(Math.round(im.width) + 18)).setOrigin(0.5, 0.5).setScrollFactor(p).setDepth(FORGE.sea.depth + 0.14).setScale(2).setAlpha(0);
    this.floats.push({ im, ring, dy: Math.round(im.height * 0.25) * 2, fps: a?.fps ?? 2, frames: a?.frames ?? 1, age: 0, life: C.life[0] + Math.random() * (C.life[1] - C.life[0]) });
  }

  /** 漂尸底下那圈亮铁水的图（W 美术像素宽，代码画一次存着：一个美术像素一格的椭圆环，外橙内黄两档） */
  private floatRing(W: number): string {
    const key = `forge_float_ring_${W}`;
    if (this.scene.textures.exists(key)) return key;
    const H = Math.max(8, Math.round(W * 0.4));
    const g = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const band = (rx: number, ry: number, th: number, color: number) => {
      g.fillStyle(color, 1);
      for (let y = 0; y < H; y++) {
        const fy = (y + 0.5 - H / 2) / ry;
        if (Math.abs(fy) >= 1) continue;
        const w = Math.round(rx * Math.sqrt(1 - fy * fy));
        const fi = (y + 0.5 - H / 2) / (ry - th);
        const wi = Math.abs(fi) < 1 ? Math.round((rx - th) * Math.sqrt(1 - fi * fi)) : 0;
        if (wi <= 0) g.fillRect(W / 2 - w, y, w * 2, 1);
        else {
          g.fillRect(W / 2 - w, y, w - wi, 1);
          g.fillRect(W / 2 + wi, y, w - wi, 1);
        }
      }
    };
    band(W / 2, H / 2, 3, 0xf08a2a);
    band(W / 2 - 1, H / 2 - 0.6, 1.4, 0xffd27a);
    g.generateTexture(key, W, H);
    g.destroy();
    this.scene.textures.get(key).setFilter(Phaser.Textures.FilterMode.NEAREST);
    return key;
  }

  destroy(): void {
    for (const c of this.floats) {
      c.im.destroy();
      c.ring?.destroy();
    }
    this.scene.events.off(Phaser.Scenes.Events.PRE_RENDER, this.place, this);
    this.shader.destroy();
    this.image.destroy();
  }
}

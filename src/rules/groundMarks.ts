import { lightFalloff } from './lightBands';
import { band, hash, noise1, noise2, noiseLoop, rasterize, type PixelRun } from './pixelNoise';

/**
 * 地上的两样东西，都按美术像素算（不依赖 Phaser）：
 * 1. 物件脚下的接地影子（groundingRuns）：2026-11-25 Jacky 说场景里的物件「太突兀了，就感觉好像是直接用 Photoshop 贴上去的一样」。
 *    我们之前的调研（docs/调研/research_notes/…/01_像素地牢场景美术.md）：Enter the Gungeon 的木箱、木桶「各自还有一小块深色落影」；
 *    Slynyrd 的做法是影子做成一层通用的阴影块，落在物体一侧稍微偏下，用硬台阶或抖点过渡，不用平滑渐变。
 *    这里画三样：贴着底边最深的一条、外面一圈浅一点的落影（往右下偏一点）、四周零星的碎土和小石子，让物件「压」在地上。
 * 2. 爆炸坑（craterRuns）：2026-11-25 Jacky：「这个坑里面可以多做点细节……让每次炸出来的坑都不太一样……随机的这种纹理的堆叠」。
 *    原来的焦痕是三圈平涂的暗色，像大色块。现在一个坑由几层叠出来：不规则的轮廓（每次的瓣数、拉伸、转角都不同）、
 *    最深的坑底、往外变浅的坡、一圈翻起来的碎石边（左上受光、右下有影）、从中心裂出去的几道缝、往外喷的焦黑条纹、
 *    坑外散落的碎块；色阶之间用抖点过渡（4×4 有序抖动），不是一块块平涂。种子不同，坑就不同。
 */

const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

/** 有序抖动的门槛（0–1），按像素位置固定 */
export function bayer(x: number, y: number): number {
  return BAYER4[((y & 3) << 2) | (x & 3)];
}

/** 一张小格子：先往里画，最后变成横条。同一格后画的盖前画的 */
class Grid {
  readonly size: number;
  readonly cells: Int8Array;
  constructor(readonly ext: number) {
    this.size = ext * 2;
    this.cells = new Int8Array(this.size * this.size).fill(-1);
  }
  set(x: number, y: number, tone: number): void {
    const gx = x + this.ext;
    const gy = y + this.ext;
    if (gx < 0 || gy < 0 || gx >= this.size || gy >= this.size) return;
    this.cells[gy * this.size + gx] = tone;
  }
  get(x: number, y: number): number {
    const gx = x + this.ext;
    const gy = y + this.ext;
    if (gx < 0 || gy < 0 || gx >= this.size || gy >= this.size) return -1;
    return this.cells[gy * this.size + gx];
  }
  runs(): PixelRun[] {
    const out: PixelRun[] = [];
    const n = this.size;
    for (let gy = 0; gy < n; gy++) {
      let tone = -1;
      let start = 0;
      for (let gx = 0; gx <= n; gx++) {
        const t = gx < n ? this.cells[gy * n + gx] : -1;
        if (t !== tone) {
          if (tone >= 0) out.push({ x: start - this.ext, y: gy - this.ext, len: gx - start, tone });
          tone = t;
          start = gx;
        }
      }
    }
    return out;
  }
}

// ———————————————————————— 接地影子 ————————————————————————

/** 着地那一圈相对物件底边中点的位置（美术像素，y 向下为正，底边上方是负的） */
export interface Footprint {
  dx: number;
  dy: number;
  rx: number;
  ry: number;
}

export interface GroundingLook {
  /** 有着地圈时落影比它放大多少 */
  footGrow: number;
  /** 落影的半宽、半高（占物件宽的比例），往右、往下偏多少（占物件宽的比例） */
  rx: number;
  ry: number;
  dx: number;
  dy: number;
  /** 最深那一条：半宽占物件宽的比例、高几个像素 */
  coreRx: number;
  coreH: number;
  /** 四周的碎土：撒在落影外圈多远以内（占半宽的倍数）、多密 */
  dirtReach: number;
  dirt: number;
}

/** 一盏固定在场景里的灯（火盆、火把、蜡烛）：在地上的位置、照多远（屏幕像素）、多亮（0–1） */
export interface FixedLight {
  x: number;
  y: number;
  r: number;
  a: number;
}

/** 往背光那边拖出去的落影用第几级色阶（比脚下那一圈深一点；调用方的颜色表里要有这一级） */
export const CAST_TONE = 4;

/** 落影往哪倒：方向（屏幕上的单位向量）、多长（美术像素） */
export interface GroundCast {
  dx: number;
  dy: number;
  len: number;
}

export interface CastLook {
  /** 灯照到它身上至少这么亮才倒影子（落在它身上的那一档 × 灯的亮度） */
  minStrength: number;
  /** 离灯这么近以内不倒（屏幕像素；贴着灯的东西影子方向乱跳） */
  selfDist: number;
  /** 影子多长：贴着灯时 lenMin 倍物件高，在灯光边上 lenMax 倍 */
  lenMin: number;
  lenMax: number;
  /** 地面是斜着看的：影子往上、往下倒时压扁到这么多 */
  squash: number;
  /** 影子往远处收窄多少（0 = 一样宽）、往远处变稀多少（抖点） */
  taper: number;
  fade: number;
}

/**
 * 这件东西的落影往哪倒、多长：挑照在它身上最亮的一盏固定灯，往背光的一边倒；没有灯照到就 null（只留脚下那一圈）。
 * 只看固定在场景里的灯——骑士身上的灯跟着人走，拿它算的话影子会跟着转、到处飞
 * （2026-11-28 Jacky：「箱子的阴影会直接脱离主体，到处乱飞，非常不真实」）。摆的时候算一次，之后不变。
 * (x, y) = 物件脚底（屏幕像素），heightArt = 物件多高（美术像素）
 */
export function castFrom(lights: readonly FixedLight[], x: number, y: number, heightArt: number, C: CastLook): GroundCast | null {
  let best: FixedLight | null = null;
  let bk = 0;
  let bd = 0;
  for (const l of lights) {
    const d = Math.hypot(x - l.x, y - l.y);
    if (d < C.selfDist || d >= l.r) continue;
    const k = lightFalloff(d / l.r) * l.a;
    if (k >= C.minStrength && k > bk) {
      best = l;
      bk = k;
      bd = d;
    }
  }
  if (!best) return null;
  return { dx: (x - best.x) / bd, dy: (y - best.y) / bd, len: heightArt * (C.lenMin + (C.lenMax - C.lenMin) * Math.min(1, bd / best.r)) };
}

/**
 * 物件脚下的接地影子。坐标原点 = 物件底边中点（美术像素）。色阶：0 最深（贴底边），1 落影，2 碎土（暗），3 小石子（亮），
 * 4 往背光那边拖出去的落影（CAST_TONE）。
 * 调用方给每一级配颜色和不透明度（0、1、4 是半透明的黑，压暗地面；2、3 是不透明的土色）。
 * cast = 再从脚下那一圈往背光的一边拖出一截落影（castFrom 算的）；castLook 是它的样子。不给就只有脚下那一圈
 */
export function groundingRuns(width: number, seed: number, look: GroundingLook, foot?: Footprint, cast?: GroundCast | null, castLook?: CastLook): PixelRun[] {
  // 有美术量的着地圈：落影就是这一圈稍放大、往右下偏一格（只从前脚和两侧露出来）；没有就按物件宽度估
  const rx = foot ? foot.rx * look.footGrow + 1 : Math.max(3, width * look.rx);
  const ry = foot ? foot.ry * look.footGrow + 1 : Math.max(2, width * look.ry);
  const cx = foot ? foot.dx + 1 : width * look.dx;
  const cy = foot ? foot.dy + 1 : width * look.dy;
  // 拖出去的那一截：从脚下那一圈的中心扫到 (vx, vy)，按「落影的两个半径」量距离
  const sweep = cast && castLook ? { vx: (cast.dx * cast.len) / rx, vy: (cast.dy * cast.len * castLook.squash) / ry } : null;
  const reach = cast && castLook ? Math.ceil(cast.len) : 0;
  const ext = Math.ceil(rx * look.dirtReach + Math.abs(cx) + reach + 3);
  const g = new Grid(ext);
  for (let y = -ext; y < ext; y++) {
    for (let x = -ext; x < ext; x++) {
      const px = x + 0.5;
      const py = y + 0.5;
      // 落影：偏右下的扁圆，边上用抖点过渡
      const d = Math.hypot((px - cx) / rx, (py - cy) / ry);
      if (d < 1) {
        const edge = (1 - d) * 3; // 0 在边上
        if (edge > bayer(x, y)) g.set(x, y, 1);
      }
      // 往背光那边拖出去的一截：越远越窄、越稀
      if (sweep && castLook) {
        const ux = (px - cx) / rx;
        const uy = (py - cy) / ry;
        const vv = sweep.vx * sweep.vx + sweep.vy * sweep.vy;
        const along = ux * sweep.vx + uy * sweep.vy;
        const t = vv > 0 ? Math.max(0, Math.min(1, along / vv)) : 0;
        const ds = Math.hypot(ux - sweep.vx * t, uy - sweep.vy * t) / (1 - castLook.taper * t);
        // 只画背光的那一半：朝着灯的那半圈还是脚下原来那一圈
        // 中间是实的，只有最外一圈和最远那一头用抖点收掉
        if (along > 0 && ds < 1 && (1 - ds) * 6 * (1 - castLook.fade * t * t) > bayer(x, y)) g.set(x, y, CAST_TONE);
      }
      // 最深的一条：贴着底边，往下 coreH 像素
      if (Math.abs(px) < width * look.coreRx * (1 - Math.max(0, py) / (look.coreH + 1) * 0.35) && py > -1 && py < look.coreH) g.set(x, y, 0);
    }
  }
  // 碎土和小石子：撒在落影外圈
  const n = Math.round(rx * look.dirt);
  for (let i = 0; i < n; i++) {
    const a = hash(i, 1, seed) * Math.PI * 2;
    const r = 0.75 + (look.dirtReach - 0.75) * Math.sqrt(hash(i, 2, seed));
    const x = Math.round(cx * 0.5 + Math.cos(a) * rx * r);
    const y = Math.round(cy * 0.5 + Math.sin(a) * ry * r);
    const pebble = hash(i, 3, seed) < 0.35;
    g.set(x, y, pebble ? 3 : 2);
    // 小石子：下面一个暗点当影子
    if (pebble) g.set(x, y + 1, 2);
    else if (hash(i, 4, seed) < 0.4) g.set(x + 1, y, 2);
  }
  return g.runs();
}

// ———————————————————————— 爆炸坑 ————————————————————————

export interface CraterLook {
  /** 轮廓：几瓣、起伏多大；整体拉伸范围（长轴 / 短轴） */
  lobes: [number, number];
  lobeAmp: number;
  stretch: [number, number];
  /** 坑底到多大（占半径的比例）、碎石边从哪里开始 */
  bowl: number;
  rim: number;
  /** 几道裂缝、每道多长（占半径的比例） */
  cracks: [number, number];
  crackLen: [number, number];
  /** 往外喷的焦黑条纹：几道、最远到半径的几倍 */
  rays: number;
  rayReach: number;
  /** 坑外散落的碎块：每单位半径几块 */
  rubble: number;
  /** 碎石边上每块石头多大（美术像素）、坑底零星灰烬多密 */
  rockCell: number;
  ash: number;
  /** 抖点的强度（0 = 不抖，色阶之间是硬边） */
  dither: number;
  /** 一共几个色阶（0 最暗 … tones-1 最亮） */
  tones: number;
}

interface CraterShape {
  rot: number;
  stretch: number;
  lobes: number;
  cracks: { a: number; len: number; seed: number }[];
  rubble: { x: number; y: number; s: number }[];
}

/**
 * 碎石：把平面按 cell 大小分格，每格撒一个点，像素归最近的点所在的那块石头。
 * gap：离最近和第二近的点差多少（小 = 在两块石头的缝上）；shade：这个像素在石头的左上（亮，+1）还是右下（暗，−1）；tint：这块石头本身深浅（−0.5–0.5）
 */
function rockAt(x: number, y: number, cell: number, seed: number): { gap: number; shade: number; tint: number } {
  const gx = Math.floor(x / cell);
  const gy = Math.floor(y / cell);
  let d1 = Infinity;
  let d2 = Infinity;
  let fx = 0;
  let fy = 0;
  let id = 0;
  for (let j = -1; j <= 1; j++) {
    for (let i = -1; i <= 1; i++) {
      const cx = gx + i;
      const cy = gy + j;
      const px = (cx + 0.15 + 0.7 * hash(cx, cy, seed)) * cell;
      const py = (cy + 0.15 + 0.7 * hash(cx, cy, seed + 1)) * cell;
      const d = Math.hypot(x - px, y - py);
      if (d < d1) {
        d2 = d1;
        d1 = d;
        fx = px;
        fy = py;
        id = cx * 7919 + cy;
      } else if (d < d2) {
        d2 = d;
      }
    }
  }
  const dx = (x - fx) / cell;
  const dy = (y - fy) / cell;
  const side = dx + dy;
  return { gap: d2 - d1, shade: side < -0.35 ? 1 : side > 0.35 ? -1 : 0, tint: hash(id, 3, seed) - 0.5 };
}

function craterShape(R: number, seed: number, look: CraterLook): CraterShape {
  const [l0, l1] = look.lobes;
  const [s0, s1] = look.stretch;
  const [c0, c1] = look.cracks;
  const [cl0, cl1] = look.crackLen;
  const nCracks = c0 + Math.floor(hash(1, 9, seed) * (c1 - c0 + 1));
  const cracks: CraterShape['cracks'] = [];
  for (let i = 0; i < nCracks; i++) {
    cracks.push({ a: ((i + hash(i, 10, seed) * 0.8) / nCracks) * Math.PI * 2, len: (cl0 + (cl1 - cl0) * hash(i, 11, seed)) * R, seed: seed + 100 + i });
  }
  const nRubble = Math.round(R * look.rubble);
  const rubble: CraterShape['rubble'] = [];
  for (let i = 0; i < nRubble; i++) {
    const a = hash(i, 12, seed) * Math.PI * 2;
    const d = (1.02 + 0.55 * hash(i, 13, seed)) * R;
    rubble.push({ x: Math.round(Math.cos(a) * d), y: Math.round(Math.sin(a) * d), s: hash(i, 14, seed) < 0.3 ? 2 : 1 });
  }
  return {
    rot: hash(1, 5, seed) * Math.PI,
    stretch: s0 + (s1 - s0) * hash(1, 6, seed),
    lobes: l0 + Math.floor(hash(1, 7, seed) * (l1 - l0 + 1)),
    cracks,
    rubble,
  };
}

/** 一道裂缝在第 t 个像素处的位置（往外走，左右扭一扭） */
function crackPoint(c: { a: number; seed: number }, t: number): [number, number] {
  const a = c.a + (noise1(t / 5, c.seed) - 0.5) * 0.7;
  return [Math.cos(a) * t, Math.sin(a) * t];
}

/**
 * 一个爆炸坑。R 是半径（美术像素），fade 0–1 是消失了多少（一块块被吃掉）。色阶 0 最暗 … look.tones − 1 最亮。
 */
export function craterRuns(R: number, seed: number, fade: number, look: CraterLook): PixelRun[] {
  const sh = craterShape(R, seed, look);
  const ext = Math.ceil(R * Math.max(look.rayReach, 1.6) + 3);
  const g = new Grid(ext);
  const cos = Math.cos(sh.rot);
  const sin = Math.sin(sh.rot);
  const top = look.tones - 1;
  const quant = (v: number, x: number, y: number): number => Math.max(0, Math.min(top, Math.floor(v * look.tones + (bayer(x, y) - 0.5) * look.dither)));
  for (let y = -ext; y < ext; y++) {
    for (let x = -ext; x < ext; x++) {
      const px = x + 0.5;
      const py = y + 0.5;
      // 转一下、拉伸一下，再看离中心多远（占半径的比例）
      const u = (px * cos + py * sin) / sh.stretch;
      const v = (-px * sin + py * cos) * sh.stretch;
      const ang = (Math.atan2(v, u) / (Math.PI * 2) + 1) % 1;
      const edge = 1 + look.lobeAmp * (noiseLoop(ang * sh.lobes, sh.lobes, seed + 1) * 2 - 1) + 0.06 * (noise2(px / 3, py / 3, seed + 2) - 0.5);
      const r = Math.hypot(u, v) / (R * edge);
      if (r > 1) {
        // 坑外：焦黑条纹往外喷
        if (r < look.rayReach) {
          const ray = Math.pow(noiseLoop(ang * look.rays, look.rays, seed + 3), 3);
          const k = ray * (1 - (r - 1) / (look.rayReach - 1)) * 1.6;
          if (k > bayer(x, y) + 0.15) g.set(x, y, k > 0.75 ? 1 : 2);
        }
        continue;
      }
      const n = noise2(px / 2.6, py / 2.6, seed + 4);
      let val: number;
      if (r < look.bowl) {
        // 坑底：最暗，带一点斑驳和零星的灰烬
        val = 0.04 + 0.16 * n + (hash(x, y, seed + 8) < look.ash ? 0.45 : 0);
      } else if (r < look.rim) {
        // 坡：往外变浅
        const k = (r - look.bowl) / (look.rim - look.bowl);
        val = 0.12 + 0.32 * k + 0.16 * (n - 0.5);
      } else {
        // 碎石边：一块块石头（按格子撒点、找最近的点分块），块和块之间一条暗缝，每块左上受光、右下有影
        const rock = rockAt(px, py, look.rockCell, seed + 6);
        const k = (r - look.rim) / (1 - look.rim);
        if (rock.gap < 0.55) val = 0.08 + 0.1 * k;
        else val = 0.58 + 0.24 * rock.shade + 0.22 * rock.tint - 0.16 * k;
      }
      g.set(x, y, quant(Math.max(0, Math.min(0.999, val)), x, y));
    }
  }
  // 裂缝：从中心往外，越往外越细、断断续续
  for (const c of sh.cracks) {
    for (let t = R * 0.12; t < c.len; t += 0.7) {
      const [cx, cy] = crackPoint(c, t);
      const rx = Math.round(cx * sh.stretch * cos - (cy / sh.stretch) * sin);
      const ry = Math.round(cx * sh.stretch * sin + (cy / sh.stretch) * cos);
      const k = t / c.len;
      if (k > 0.55 && hash(Math.round(t), 1, c.seed) < (k - 0.55) * 1.6) continue;
      g.set(rx, ry, 0);
      if (k < 0.35) g.set(rx + 1, ry, 0);
    }
  }
  // 坑外的碎块：亮的一两个像素，右下一个暗点当影子
  for (const b of sh.rubble) {
    for (let dy = 0; dy < b.s; dy++) for (let dx = 0; dx < b.s; dx++) g.set(b.x + dx, b.y + dy, top - (dx + dy > 0 ? 1 : 0));
    g.set(b.x + b.s, b.y + b.s, 1);
  }
  // 消失：一块块被吃掉，先吃外圈
  if (fade > 0) {
    for (let y = -ext; y < ext; y++) {
      for (let x = -ext; x < ext; x++) {
        if (g.get(x, y) < 0) continue;
        const r = Math.hypot(x, y) / (R * 1.3);
        if (noise2(x / 3, y / 3, seed + 23) < fade * (0.7 + r)) g.set(x, y, -1);
      }
    }
  }
  return g.runs();
}

/**
 * 坑里还在发红的裂缝（画在光照上面，自己发光）：沿着裂缝靠中心的一段，t 0–1 越往后越短，最后全灭。
 * 色阶 0 亮橙、1 暗红。
 */
export function craterGlowRuns(R: number, seed: number, t: number, look: CraterLook): PixelRun[] {
  const sh = craterShape(R, seed, look);
  const cos = Math.cos(sh.rot);
  const sin = Math.sin(sh.rot);
  const out: PixelRun[] = [];
  const seen = new Set<number>();
  for (const c of sh.cracks) {
    const reach = c.len * 0.6 * (1 - t);
    for (let s = R * 0.12; s < reach; s += 0.7) {
      const [cx, cy] = crackPoint(c, s);
      const rx = Math.round(cx * sh.stretch * cos - (cy / sh.stretch) * sin);
      const ry = Math.round(cx * sh.stretch * sin + (cy / sh.stretch) * cos);
      const key = (rx + 4096) * 8192 + (ry + 4096);
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({ x: rx, y: ry, len: 1, tone: s / Math.max(1, reach) < 0.5 ? 0 : 1 });
    }
  }
  return out;
}

// ———————————————————————— 落地扬尘 ————————————————————————

export interface DustFrame {
  /** 停几个游戏帧；这一帧土团多大（乘半径）、往上飘了多少（占半径）、被吃掉多少（0 = 实心，1 = 全没） */
  hold: number;
  grow: number;
  rise: number;
  erode: number;
}

export interface DustLook {
  frames: readonly DustFrame[];
  /** 几团、横着铺多开（占半径）、压多扁（竖直方向乘这个）、往滑出去的方向偏多少（占半径） */
  puffs: number;
  spread: number;
  squash: number;
  lead: number;
  /** 色阶分界：上面受光亮、下面暗，再加一点噪声；超过最后一道不画 */
  bands: readonly number[];
}

/**
 * 被炸飞的怪砸到地上扬起的一团土（2026-11-25，Jacky 要的「被冲击波冲飞出去」的落地那一下）。
 * 原来用的是冲锋烟尘的粒子（软边圆团），和刀光、爆炸的逐像素画法不搭；这里是一团扁扁的土：几团拼成的疙瘩边、
 * 上亮下暗三个色阶，往两边铺开、往上飘一点，后几帧一小团一小团地被吃掉（像素画里的「散开」，不淡出）。
 * dir：怪滑出去的方向，土团往那边多偏一点。r：美术像素
 */
export function dustRuns(r: number, dir: number, seed: number, frame: number, look: DustLook): PixelRun[] {
  const F = look.frames[frame];
  if (!F) return [];
  const lx = Math.cos(dir) * look.lead * r;
  const ly = Math.sin(dir) * look.lead * r * look.squash;
  const puffs: { x: number; y: number; r: number }[] = [];
  for (let i = 0; i < look.puffs; i++) {
    const k = look.puffs === 1 ? 0 : (i / (look.puffs - 1)) * 2 - 1;
    puffs.push({
      x: lx + k * look.spread * r * F.grow + (hash(i, 1, seed) - 0.5) * r * 0.4,
      y: ly + (hash(i, 2, seed) - 0.5) * r * 0.3 * look.squash,
      r: r * F.grow * (0.5 + 0.3 * hash(i, 3, seed)) * (1 - Math.abs(k) * 0.3),
    });
  }
  const lift = F.rise * r;
  const ext = Math.ceil(r * (look.spread * F.grow + look.lead + 1)) + 2;
  return rasterize(ext, (x, y) => {
    const yy = y + lift;
    const wob = 1 + 0.35 * (noise2(x / 3, yy / 3, seed + 4) * 2 - 1);
    let shape = 0;
    for (const p of puffs) {
      const d = (Math.hypot(x - p.x, (yy - p.y) / look.squash) / p.r) * wob;
      if (1 - d > shape) shape = 1 - d;
    }
    if (shape <= 0) return -1;
    // 散开：按一小团一小团的噪声吃掉（不是整齐的棋盘格），边上先没
    if (F.erode > 0 && noise2(x / 1.8, y / 1.8, seed + 11) * 0.75 + hash(x, y, seed + 12) * 0.25 < F.erode * (1.3 - shape)) return -1;
    // 上面亮、下面暗：竖直位置占一半，鼓包占一半
    const top = Math.max(-1, Math.min(1, (yy - ly) / Math.max(1, r * F.grow * look.squash)));
    const v = 0.5 * (top * 0.5 + 0.5) + 0.5 * (1 - shape) + (noise2(x / 2, y / 2, seed + 7) - 0.5) * 0.2;
    return band(v, look.bands);
  });
}

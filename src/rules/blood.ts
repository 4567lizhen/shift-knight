/**
 * 血（2026-11-28 Jacky：「怪物被击中时的血液不真实，最好重做，加上更真实和暴力的血液粒子特效」）。
 * 纯规则：喷出去的血滴（有高度、按抛物线落地）、落地溅开的形状、击杀的一摊血、地上血迹怎么变暗变干变淡。画在 src/game/bloodFx.ts，数在 src/data/feel.ts 的 BLOOD。
 * 坐标：x、y 是地面上的位置（世界像素），z 是离地多高；画的时候在 (x, y − z)。形状的格子单位是美术像素。
 */

/** 一滴血。px / py / pz 是上一步的位置（画拖尾用）；mist = 血雾（不落地成迹、活得短） */
export interface Drop {
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  px: number;
  py: number;
  pz: number;
  /** 边长（美术像素）1 ~ 3 */
  size: number;
  mist: boolean;
  /** 血雾还能活多久（秒）；血滴不用 */
  life: number;
}

/** 一次喷血怎么喷（速度：世界像素 / 秒，角度：度） */
export interface SprayLook {
  /** 一股血线：几滴、速度、左右张角、往上的速度；越往前的越大越快（连成一道） */
  jet: { n: number; speed: readonly [number, number]; spreadDeg: number; up: readonly [number, number] };
  /** 散开的血滴：几滴、速度、左右张角、往上的速度 */
  spray: { n: number; speed: readonly [number, number]; spreadDeg: number; up: readonly [number, number] };
  /** 血雾：几粒、速度、张角、活多久 */
  mist: { n: number; speed: readonly [number, number]; spreadDeg: number; life: readonly [number, number] };
  /** 散开的血滴各种大小的比例：[1 格, 2 格, 3 格] */
  sizeWeights: readonly [number, number, number];
}

const DEG = Math.PI / 180;
const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
const pick = (r: () => number, [a, b]: readonly [number, number]): number => lerp(a, b, r());

/**
 * 从 (x, y) 离地 z 高的地方，朝 dir（弧度，刀砍过去的方向）喷一次血。mul：速度倍数（重击喷得远），count：数量倍数（满屏血太多时减量）
 */
export function spray(r: () => number, x: number, y: number, z: number, dir: number, L: SprayLook, mul = 1, count = 1): Drop[] {
  const out: Drop[] = [];
  const make = (ang: number, sp: number, up: number, size: number, mist: boolean, life = 0): void => {
    const vx = Math.cos(ang) * sp;
    const vy = Math.sin(ang) * sp;
    out.push({ x, y, z, vx, vy, vz: up, px: x, py: y, pz: z, size, mist, life });
  };
  // 血线：同一个方向上一串，越靠前（越快）越大
  const nj = Math.round(L.jet.n * count);
  const jetDir = dir + (r() * 2 - 1) * L.jet.spreadDeg * 0.5 * DEG;
  for (let i = 0; i < nj; i++) {
    const t = nj > 1 ? i / (nj - 1) : 1;
    const sp = lerp(L.jet.speed[0], L.jet.speed[1], t) * mul * (0.92 + 0.16 * r());
    const ang = jetDir + (r() * 2 - 1) * L.jet.spreadDeg * DEG * (1 - t * 0.6);
    make(ang, sp, pick(r, L.jet.up), t > 0.6 ? 3 : t > 0.25 ? 2 : 1, false);
  }
  // 散开的血滴
  const ns = Math.round(L.spray.n * count);
  const [w1, w2, w3] = L.sizeWeights;
  const wt = w1 + w2 + w3;
  for (let i = 0; i < ns; i++) {
    const q = r() * wt;
    const size = q < w1 ? 1 : q < w1 + w2 ? 2 : 3;
    // 张角里偏中间多一点（两个随机数平均）
    const off = (r() + r() - 1) * L.spray.spreadDeg * DEG;
    make(dir + off, pick(r, L.spray.speed) * mul, pick(r, L.spray.up), size, false);
  }
  // 血雾：一下子喷开的细点，几乎不往上，很快没了
  const nm = Math.round(L.mist.n * count);
  for (let i = 0; i < nm; i++) {
    const off = (r() * 2 - 1) * L.mist.spreadDeg * DEG;
    make(dir + off, pick(r, L.mist.speed) * mul, 0, 1, true, pick(r, L.mist.life));
  }
  return out;
}

/**
 * 往前算 dt 秒：重力只往下拉高度，空气阻力 drag（每秒）拖慢水平速度。落地的血滴交给 land（落地点、落地时的水平速度），
 * 血雾到时间就没了。在原数组里删，返回还在飞的个数
 */
export function stepDrops(drops: Drop[], dt: number, gravity: number, drag: number, land: (d: Drop) => void): number {
  const k = Math.exp(-drag * dt);
  for (let i = drops.length - 1; i >= 0; i--) {
    const d = drops[i];
    d.px = d.x;
    d.py = d.y;
    d.pz = d.z;
    d.x += d.vx * dt;
    d.y += d.vy * dt;
    d.vx *= k;
    d.vy *= k;
    let gone = false;
    if (d.mist) {
      d.life -= dt;
      gone = d.life <= 0;
    } else {
      d.vz -= gravity * dt;
      d.z += d.vz * dt;
      if (d.z <= 0) {
        d.z = 0;
        land(d);
        gone = true;
      }
    }
    if (gone) {
      drops[i] = drops[drops.length - 1];
      drops.pop();
    }
  }
  return drops.length;
}

/** 地上的一格血（美术像素，相对落点）；hi = 湿的时候亮一点的那几格 */
export interface Cell {
  dx: number;
  dy: number;
  hi: boolean;
}

/**
 * 一滴血落地溅开：顺着它飞的方向拉长（落得越快拖得越长），前面再甩出几颗小点。
 * size：血滴大小（格），speed：落地时的水平速度（世界像素 / 秒），streakPer：每多少速度多拖一格
 */
export function splatCells(r: () => number, size: number, vx: number, vy: number, streakPer: number): Cell[] {
  const sp = Math.hypot(vx, vy);
  const ux = sp > 1e-6 ? vx / sp : 1;
  const uy = sp > 1e-6 ? vy / sp : 0;
  const len = Math.min(6, Math.floor(sp / streakPer));
  const seen = new Set<string>();
  const out: Cell[] = [];
  const put = (dx: number, dy: number, hi: boolean): void => {
    const k = `${dx},${dy}`;
    if (seen.has(k)) return;
    seen.add(k);
    out.push({ dx, dy, hi });
  };
  // 落点本身：size × size 的一块（大滴缺个角，不是方块）
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      if (size >= 3 && (i === 0 || i === size - 1) && (j === 0 || j === size - 1) && r() < 0.6) continue;
      put(i - (size >> 1), j - (size >> 1), i === 0 && j === 0);
    }
  }
  // 顺着方向拖一条，越往前越细
  for (let s = 1; s <= len; s++) {
    const w = s <= len / 2 && size >= 2 ? 1 : 0;
    const cx = Math.round(ux * s);
    const cy = Math.round(uy * s);
    put(cx, cy, false);
    if (w) put(cx + Math.round(-uy), cy + Math.round(ux), false);
  }
  // 前面甩出去的小点
  const sats = size >= 2 ? 1 + Math.floor(r() * 2) : r() < 0.3 ? 1 : 0;
  for (let s = 0; s < sats; s++) {
    const d = len + 2 + Math.floor(r() * 3);
    const side = (r() * 2 - 1) * 1.5;
    put(Math.round(ux * d - uy * side), Math.round(uy * d + ux * side), false);
  }
  return out;
}

/**
 * 击杀倒下的地方的一摊血：半径 radius 格的一团，边缘参差（角度上几道起伏），往 dir 那边多淌出去一点。
 * 返回的格子按离中心由近到远排（画的时候按 grow 进度只画前面一部分 = 慢慢洇开）
 */
export function poolCells(r: () => number, radius: number, dir: number): Cell[] {
  const R = Math.max(1, radius);
  const ux = Math.cos(dir);
  const uy = Math.sin(dir);
  // 边缘起伏：三道不同频率的正弦叠起来，相位随机
  const ph = [r() * 6.28, r() * 6.28, r() * 6.28];
  const edge = (a: number): number => 1 + 0.18 * Math.sin(3 * a + ph[0]) + 0.12 * Math.sin(5 * a + ph[1]) + 0.08 * Math.sin(7 * a + ph[2]);
  const cells: (Cell & { d: number })[] = [];
  const ext = Math.ceil(R * 1.8);
  for (let dy = -ext; dy <= ext; dy++) {
    for (let dx = -ext; dx <= ext; dx++) {
      // 俯视：横向比纵向宽一点；往 dir 那边拉长
      const along = dx * ux + dy * uy;
      const ex = dx;
      const ey = dy / 0.75;
      const stretch = along > 0 ? 1 + 0.5 * (along / ext) : 1;
      const d = Math.hypot(ex, ey) / stretch;
      const a = Math.atan2(ey, ex);
      if (d > R * edge(a)) continue;
      cells.push({ dx, dy, hi: false, d });
    }
  }
  // 几格亮的（湿的反光）：中心偏上那一小撮
  for (const c of cells) c.hi = c.dy <= -Math.floor(R * 0.3) && c.dy >= -Math.ceil(R * 0.6) && Math.abs(c.dx) <= Math.max(1, R * 0.3) && r() < 0.6;
  cells.sort((a, b) => a.d - b.d);
  return cells.map(({ dx, dy, hi }) => ({ dx, dy, hi }));
}

/** 血迹怎么老：wet 秒以内是湿的（本色 + 亮格），到 dry 秒变暗，之后是干的颜色；fade 秒内分 steps 档变淡到没 */
export interface StainAge {
  wet: number;
  dry: number;
  hold: number;
  fade: number;
  steps: number;
}

/** 现在用哪个颜色（0 湿 / 1 暗 / 2 干）、不透明度多少（按档跳，不平滑）；alpha 0 = 该删了 */
export function stainLook(age: number, A: StainAge): { tone: 0 | 1 | 2; alpha: number } {
  const tone: 0 | 1 | 2 = age < A.wet ? 0 : age < A.dry ? 1 : 2;
  const fadeAt = A.dry + A.hold;
  if (age < fadeAt) return { tone, alpha: 1 };
  const k = (age - fadeAt) / A.fade;
  if (k >= 1) return { tone, alpha: 0 };
  const step = Math.floor(k * A.steps);
  return { tone, alpha: 1 - (step + 1) / (A.steps + 1) };
}

/** 一种血的四个颜色：亮（湿的反光）、本色、暗（快干了）、干（发褐、发黑） */
export function bloodTones(base: number): [number, number, number, number] {
  const rgb: [number, number, number] = [(base >> 16) & 255, (base >> 8) & 255, base & 255];
  const to = (v: [number, number, number]): number => (Math.round(v[0]) << 16) | (Math.round(v[1]) << 8) | Math.round(v[2]);
  const mix = (a: [number, number, number], b: [number, number, number], t: number): [number, number, number] => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
  const hi = mix(rgb, [255, 236, 220], 0.32);
  const dark = mix(rgb, [0, 0, 0], 0.42);
  const dry = mix(mix(rgb, [42, 26, 18], 0.55), [0, 0, 0], 0.25);
  return [to(hi), base, to(dark), to(dry)];
}

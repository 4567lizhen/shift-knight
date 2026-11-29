/**
 * 降档时脚跟喷出的散热蒸汽（2026-11-29 Jacky：「现在骑士降档时候的散热蒸汽……还是非常规矩的圆形，非常的不美观。按照我们现有的美术标准，
 * 把它这个脚上这个蒸汽重新做一遍」）。原来是粒子（软边圆点放大变淡），一团团规矩的圆。
 * 这里照「怪落地扬土」（groundMarks.ts 的 dustRuns）那一套逐像素画，不透明、分几档色阶、不淡出：
 * - 形状：从脚跟往身后喷出去一串主烟团（离脚跟越远的越大、飘得越高），每团上半边再长几个小鼓包——像素画里「菜花云」的轮廓；
 * - 明暗：每个鼓包自己左上亮、右下暗，整团再下面暗一点，看得出一团团的体积；
 * - 散：每个鼓包按各自的快慢缩小直到没了，一串拆成几小团再一个个消失（不留一粒粒散点和细丝，也不整块挪）。
 * 坐标 = 相对脚跟的美术像素；dir = 喷出去的方向（骑士朝向的反方向）
 */
import { band, hash, noise2, rasterize, type PixelRun } from './pixelNoise';

export interface SteamFrame {
  /** 这一帧停几个游戏帧 */
  hold: number;
  /** 每团多大（× 基准半径） */
  grow: number;
  /** 往身后喷出去多远（× 整串的长度） */
  drift: number;
  /** 往上飘多高（× 基准半径；离脚跟越远的飘得越高） */
  rise: number;
  /** 散了多少（0 = 完整；到 1 左右鼓包基本都缩没了） */
  erode: number;
}

export interface SteamLook {
  frames: readonly SteamFrame[];
  /** 一串几团主烟 */
  puffs: number;
  /** 每团主烟上长几个小鼓包 */
  bumps: number;
  /** 整串多长（× 基准半径） */
  len: number;
  /** 地面透视：沿地面的前后方向压扁多少 */
  squash: number;
  /** 每团竖着压多扁（1 = 圆） */
  round: number;
  /** 轮廓的细碎起伏（0 = 纯圆弧） */
  wobble: number;
  /** 色阶分界（亮到暗，升序）；超过最后一道不画 */
  bands: readonly number[];
}

export interface SteamBlob {
  x: number;
  y: number;
  r: number;
}

/** 这一帧所有的圆（主烟团 + 小鼓包，已经按「散」缩过），相对脚跟的美术像素；还有整串的竖直范围（给整体明暗用） */
export function steamBlobs(r: number, dir: number, seed: number, frame: number, look: SteamLook): SteamBlob[] {
  const F = look.frames[frame];
  if (!F) return [];
  const ux = Math.cos(dir);
  const uy = Math.sin(dir) * look.squash;
  // 横着（垂直于喷出方向）
  const vx = -Math.sin(dir);
  const vy = Math.cos(dir) * look.squash;
  const out: SteamBlob[] = [];
  const n = look.puffs;
  let j = 0;
  const shrink = (rr: number): number => {
    // 每个圆散得快慢不一样（0.6～1.4 倍），缩到 0 就没了
    const k = 1 - F.erode * (0.6 + 0.8 * hash(j++, 9, seed));
    return k <= 0 ? 0 : rr * Math.pow(k, 0.7);
  };
  for (let i = 0; i < n; i++) {
    const k = n === 1 ? 0 : i / (n - 1);
    const along = (0.12 + 0.88 * k) * look.len * r * F.drift + (hash(i, 1, seed) - 0.5) * r * 0.5;
    const side = (hash(i, 2, seed) - 0.5) * r * (0.5 + 0.9 * k);
    const pr = r * F.grow * (0.42 + 0.62 * k) * (0.8 + 0.4 * hash(i, 3, seed));
    const lift = F.rise * r * (0.35 + 0.9 * k) * (0.8 + 0.4 * hash(i, 4, seed));
    const cx = ux * along + vx * side;
    const cy = uy * along + vy * side - lift - pr * 0.35;
    const main = shrink(pr);
    // 缩到半径不到 1.5 格就不画了（免得剩一两格的小点）
    if (main >= 1.5) out.push({ x: cx, y: cy, r: main });
    // 上半边的小鼓包：在主烟团边上，朝上偏左右散开
    for (let b = 0; b < look.bumps; b++) {
      const a = -Math.PI / 2 + (hash(i * 7 + b, 5, seed) - 0.5) * Math.PI * 1.25;
      const br = pr * (0.42 + 0.22 * hash(i * 7 + b, 6, seed));
      const d = pr * (0.62 + 0.15 * hash(i * 7 + b, 7, seed));
      const rr = shrink(br);
      if (rr >= 1.5) out.push({ x: cx + Math.cos(a) * d, y: cy + Math.sin(a) * d * look.round, r: rr });
    }
  }
  return out;
}

/** 这一帧的蒸汽画成像素横条（色阶 0 = 最亮） */
export function steamRuns(r: number, dir: number, seed: number, frame: number, look: SteamLook): PixelRun[] {
  const blobs = steamBlobs(r, dir, seed, frame, look);
  if (blobs.length === 0) return [];
  let ext = 2;
  let y0 = Infinity;
  let y1 = -Infinity;
  for (const p of blobs) {
    ext = Math.max(ext, Math.abs(p.x) + p.r * 1.2, Math.abs(p.y) + p.r * 1.2);
    y0 = Math.min(y0, p.y - p.r);
    y1 = Math.max(y1, p.y + p.r);
  }
  const span = Math.max(1, y1 - y0);
  return rasterize(Math.ceil(ext) + 2, (x, y) => {
    const wob = 1 + look.wobble * (noise2(x / 4, y / 4, seed + 4) * 2 - 1);
    // 哪个圆盖着这一格（最鼓的那个）
    let shape = 0;
    let top: SteamBlob | null = null;
    for (const p of blobs) {
      const d = (Math.hypot(x - p.x, (y - p.y) / look.round) / p.r) * wob;
      if (1 - d > shape) {
        shape = 1 - d;
        top = p;
      }
    }
    if (shape <= 0 || !top) return -1;
    // 受光从左上来：这个鼓包里越靠上、越靠左越亮，越靠边越暗；整团越往下越暗
    const dy = Math.max(-1, Math.min(1, (y - top.y) / top.r));
    const dx = Math.max(-1, Math.min(1, (x - top.x) / top.r));
    const whole = (y - y0) / span;
    const v = 0.45 * (dy * 0.5 + 0.5) + 0.12 * (dx * 0.5 + 0.5) + 0.2 * (1 - Math.min(1, shape * 2)) + 0.23 * whole;
    return band(v, look.bands);
  });
}

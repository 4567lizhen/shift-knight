/**
 * 蒸汽陷阱喷出来的一团蒸汽（2026-11-30 Jacky：「蒸汽陷阱的蒸汽扩大到三倍，然后蒸汽浓度进一步提升。蒸汽的高度……需要漫过所有的敌人和主角本身……
 * 目的就是要为了遮挡玩家的视线，让玩家远离这个区域，或者是摧毁其中的蒸汽装置」）。
 *
 * 原来机关只往流体雾里喷一下，雾只在镜头附近那块网格里算：机关在镜头外喷就什么都没有，镜头走开再回来雾也没了，喷完靠自己慢慢散。
 * 现在一团蒸汽是钉在世界上的一块「原始浓淡」（流体雾往它靠，src/rules/fogFluid.ts 的 base / relax）：镜头在哪都在；
 * 骑士跑过、挥刀照样把雾推开，过后流回来。机关喷的时候从中间往外长到满（growSec），机关立着时一直在；
 * 机关自己缩回地下以后 fadeSec 散完，被打坏 brokenFadeSec 散完（打坏机关 = 解掉这团雾）。
 * 边按世界上的噪声起伏（不是正圆），里面也有浓有淡。纯 TypeScript，数在 FORGE.trap.cloud。
 */
import { sampleFogNoise } from './fogFluid';

export interface SteamCloudCfg {
  /** 长满的半径（世界像素，按中线算；边上起伏另算） */
  radius: number;
  /** 中间多浓（流体雾的浓淡，平常的雾最浓 0.7） */
  peak: number;
  /** 从喷开始多久长满 */
  growSec: number;
  /** 机关缩回去以后多久散完；被打坏多久散完 */
  fadeSec: number;
  brokenFadeSec: number;
  /** 散完以后再多留几秒继续把雾往 0 拉（拉干净再拿掉） */
  linger: number;
  /** 从多远开始变淡（× 半径） */
  edge: number;
  /** 边起伏多大（× 半径） */
  lumps: number;
  /** 里面浓淡起伏（± 多少成） */
  inner: number;
  /** 噪声上一格 = 世界上多少像素（越大起伏越大块） */
  noisePx: number;
  /** 起伏每秒在噪声上挪多少格（边慢慢变形） */
  noiseDrift: number;
  /** 雾的浓淡每秒往这团蒸汽靠多少（越大越快长满、被推开后越快补上）；散的时候用 fadeRelax */
  relax: number;
  fadeRelax: number;
  /**
   * 长满（growSec）再过 holdAfter 秒以后，只按 hold 往回靠（慢：被推开的地方主要靠两边堆起来的雾流回来，和第一关的雾一样）；
   * 喷嘴周围 nozzleR（世界像素）以内一直按 relax 补
   */
  hold: number;
  holdAfter: number;
  nozzleR: number;
}

export interface SteamCloud {
  x: number;
  y: number;
  /** 喷了多久（秒） */
  age: number;
  /** 开始散了多久（秒）；null = 还没开始散 */
  fade: number | null;
  /** 这一次散要多久 */
  fadeDur: number;
  /** 噪声上的偏移（每团不一样） */
  seed: number;
}

const smooth = (a: number, b: number, v: number): number => {
  const k = Math.max(0, Math.min(1, (v - a) / (b - a)));
  return k * k * (3 - 2 * k);
};

/** 现在多大（世界像素）：一开始长得快、快满时慢下来 */
export function cloudRadius(c: SteamCloud, cfg: SteamCloudCfg): number {
  const k = Math.min(1, c.age / cfg.growSec);
  return cfg.radius * (1 - (1 - k) ** 3);
}

/** 现在多浓（0~1）：散的时候慢慢淡到 0 */
export function cloudStrength(c: SteamCloud): number {
  if (c.fade === null) return 1;
  return 1 - smooth(0, Math.max(0.01, c.fadeDur), c.fade);
}

/**
 * 雾这一刻往这团蒸汽靠多快（每秒）：rate = 整团（长的时候 relax，长满一会儿以后 hold，散的时候 fadeRelax）；
 * nozzle = 喷嘴周围那一小圈（立着时一直 relax，散的时候 0：整团一起散）
 */
export function cloudRelax(c: SteamCloud, cfg: SteamCloudCfg): { rate: number; nozzle: number } {
  if (c.fade !== null) return { rate: cfg.fadeRelax, nozzle: 0 };
  return { rate: c.age < cfg.growSec + cfg.holdAfter ? cfg.relax : cfg.hold, nozzle: cfg.relax };
}

/** 散完、也拉干净了：可以拿掉 */
export function cloudDone(c: SteamCloud, cfg: SteamCloudCfg): boolean {
  return c.fade !== null && c.fade >= c.fadeDur + cfg.linger;
}

/** 边上最远到哪（世界像素；画、拉雾都只管这个圈里） */
export function cloudReach(c: SteamCloud, cfg: SteamCloudCfg): number {
  return cloudRadius(c, cfg) * (1 + cfg.lumps);
}

/**
 * 这团蒸汽在世界上 (wx, wy) 这一点有多浓（还没乘 strength）。n = 那里的噪声（0~1）
 */
export function cloudDensity(c: SteamCloud, cfg: SteamCloudCfg, wx: number, wy: number, n: number): number {
  const r = cloudRadius(c, cfg);
  if (r <= 0) return 0;
  const q = Math.hypot(wx - c.x, wy - c.y) / r + (n - 0.5) * 2 * cfg.lumps;
  if (q >= 1) return 0;
  const v = 1 - smooth(cfg.edge, 1, q);
  return cfg.peak * v * (1 - cfg.inner + 2 * cfg.inner * n);
}

/**
 * 把这团蒸汽加进流体雾的原始浓淡（取大的那个）：窗口左上角那一格在世界上是第 (ox, oy) 格，一格 cellPx 世界像素；
 * noise = makeFogNoise 出的可平铺噪声（边长 size），t = 秒（边慢慢变形）
 */
export function stampCloud(
  base: Float32Array, w: number, h: number, ox: number, oy: number, cellPx: number,
  c: SteamCloud, cfg: SteamCloudCfg, noise: Float32Array, size: number, t: number,
): void {
  const k = cloudStrength(c);
  if (k <= 0) return;
  const reach = cloudReach(c, cfg);
  const x0 = Math.max(0, Math.floor((c.x - reach) / cellPx) - ox);
  const x1 = Math.min(w - 1, Math.ceil((c.x + reach) / cellPx) - ox);
  const y0 = Math.max(0, Math.floor((c.y - reach) / cellPx) - oy);
  const y1 = Math.min(h - 1, Math.ceil((c.y + reach) / cellPx) - oy);
  const np = 1 / cfg.noisePx;
  const drift = t * cfg.noiseDrift;
  for (let y = y0; y <= y1; y++) {
    const wy = (y + oy + 0.5) * cellPx;
    for (let x = x0; x <= x1; x++) {
      const wx = (x + ox + 0.5) * cellPx;
      const n = sampleFogNoise(noise, size, wx * np + c.seed + drift, wy * np + c.seed * 0.61 - drift * 0.4);
      const v = cloudDensity(c, cfg, wx, wy, n) * k;
      const i = y * w + x;
      if (v > base[i]) base[i] = v;
    }
  }
}

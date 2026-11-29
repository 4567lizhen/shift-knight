import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { frameAt } from '../rules/burstRaster';
import { clipRuns, type PixelRun } from '../rules/pixelNoise';

/**
 * 按像素算的特效怎么画到画面上（升档、过热爆炸、焦痕、余烬、烧地；画法在 rules/burstRaster.ts）。
 * 每个特效是一串帧（每帧停几个游戏帧）+ 一个「第几帧长什么样」的函数；换帧的那一刻才算一次，按色阶分好缓存起来，
 * 之后每个游戏帧只把横条画进对应图层的 Graphics（落在美术像素格上，图层负责把它变成 2×2 的像素块）。
 * 图层：fx = 光照上面（自己发光，盖在所有东西上）；under = 骑士正下面（跟着骑士的前后）；floor = 角色下面、地面上面；ground = 地面（被光照压暗）。
 */
export type RasterLayer = 'fx' | 'under' | 'floor' | 'ground';

export interface RasterFxSpec {
  /** 中心（世界坐标，屏幕像素） */
  x: number;
  y: number;
  layer: RasterLayer;
  /** 每帧停几个游戏帧 */
  holds: readonly { hold: number }[];
  /** 第几帧长什么样（相对中心的美术像素横条） */
  build: (frame: number) => PixelRun[];
  tones: readonly number[];
  /** 晚几个游戏帧才出 */
  delay?: number;
  /** 按真实时间播（不跟卡帧、慢动作一起停 / 变慢）。过热爆炸的火球用：卡帧会让第一帧的白色实心圆停太久 */
  realtime?: boolean;
  /** 跟着谁走：每帧取一次中心（旋风斩跟着骑士转，不留在原地） */
  follow?: () => { x: number; y: number };
  /**
   * 只画这个范围里的：给一个「这一点（世界坐标）画不画」的函数，换帧时裁一次。
   * 留在地上的痕迹（爆炸坑、余烬、烧着的地）用它裁在场地里，不画到墙上和地图外面
   */
  clip?: (x: number, y: number) => boolean;
}

interface Item extends RasterFxSpec {
  t: number;
  frame: number;
  byTone: PixelRun[][];
  /** 这一帧亮着的那些格子的中心、离中心最远多远（美术像素，相对 x、y）、亮格子有多少（给灯用） */
  cx: number;
  cy: number;
  ext: number;
  lit: number;
}

export class RasterFx {
  private items: Item[] = [];

  add(spec: RasterFxSpec): void {
    this.items.push({ ...spec, t: 0, frame: -1, byTone: [], cx: 0, cy: 0, ext: 0, lit: 0 });
  }

  get count(): number {
    return this.items.length;
  }

  /** dt：世界时间（秒），卡帧时停在当前这一帧、慢动作时跟着慢；realDt：真实时间（realtime 的特效用） */
  update(dt: number, realDt: number = dt): void {
    for (let i = this.items.length - 1; i >= 0; i--) {
      const it = this.items[i];
      if (it.follow) {
        const p = it.follow();
        it.x = p.x;
        it.y = p.y;
      }
      it.t += (it.realtime ? realDt : dt) * 60;
      const local = it.t - (it.delay ?? 0);
      if (local < 0) continue;
      const f = frameAt(it.holds, local);
      if (f < 0) {
        this.items[i] = this.items[this.items.length - 1];
        this.items.pop();
        continue;
      }
      if (f !== it.frame) {
        it.frame = f;
        it.byTone = it.tones.map(() => []);
        let sx = 0;
        let sy = 0;
        let n = 0;
        let runs = it.build(f);
        if (it.clip) {
          const S = PIXEL.scale;
          const ox = Math.round(it.x / S) * S;
          const oy = Math.round(it.y / S) * S;
          const clip = it.clip;
          runs = clipRuns(runs, (ax, ay) => clip(ox + ax * S, oy + ay * S));
        }
        for (const r of runs) {
          it.byTone[Math.min(it.tones.length - 1, r.tone)]?.push(r);
          // 只算亮的几档（暗红、焦黑那几档不发光）
          if (r.tone <= 2) {
            sx += (r.x + r.len / 2) * r.len;
            sy += r.y * r.len;
            n += r.len;
          }
        }
        it.lit = n;
        it.cx = n > 0 ? sx / n : 0;
        it.cy = n > 0 ? sy / n : 0;
        let ext = 0;
        for (const r of runs) if (r.tone <= 2) ext = Math.max(ext, Math.hypot(r.x - it.cx, r.y - it.cy), Math.hypot(r.x + r.len - it.cx, r.y - it.cy));
        it.ext = ext;
      }
    }
  }

  draw(layers: Record<RasterLayer, Phaser.GameObjects.Graphics | null>): void {
    const S = PIXEL.scale;
    for (const it of this.items) {
      if (it.frame < 0) continue;
      const g = layers[it.layer];
      if (!g) continue;
      const ox = Math.round(it.x / S) * S;
      const oy = Math.round(it.y / S) * S;
      for (let t = 0; t < it.byTone.length; t++) {
        const list = it.byTone[t];
        if (list.length === 0) continue;
        g.fillStyle(it.tones[t], 1);
        for (const r of list) g.fillRect(ox + r.x * S, oy + r.y * S, r.len * S, S);
      }
    }
  }

  /**
   * 发光特效的灯（光照上面那层的：刀光、升档火、爆炸、余烬……）：光心在这一帧亮格子的中心，半径跟着特效大小，
   * 亮度跟着亮格子多少、播到第几帧往下落。add 和 Lighting.add 一样（世界坐标、半径屏幕像素）
   */
  lights(add: (x: number, y: number, r: number, color: number, a: number) => void, spec: { radiusMul: number; minRadius: number; intensity: number; fullAt: number }): void {
    const S = PIXEL.scale;
    for (const it of this.items) {
      if (it.layer !== 'fx' || it.frame < 0 || it.lit === 0) continue;
      const fade = 1 - it.frame / Math.max(1, it.holds.length);
      const a = spec.intensity * fade * Math.min(1, it.lit / spec.fullAt);
      if (a <= 0.02) continue;
      const color = it.tones[Math.min(it.tones.length - 1, 2)];
      add(it.x + it.cx * S, it.y + it.cy * S, Math.max(spec.minRadius, it.ext * S * spec.radiusMul), color, a);
    }
  }

  clear(): void {
    this.items = [];
  }
}

import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { frameAt } from '../rules/burstRaster';
import type { PixelRun } from '../rules/pixelNoise';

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
}

interface Item extends RasterFxSpec {
  t: number;
  frame: number;
  byTone: PixelRun[][];
}

export class RasterFx {
  private items: Item[] = [];

  add(spec: RasterFxSpec): void {
    this.items.push({ ...spec, t: 0, frame: -1, byTone: [] });
  }

  get count(): number {
    return this.items.length;
  }

  /** dt：世界时间（秒），卡帧时停在当前这一帧、慢动作时跟着慢；realDt：真实时间（realtime 的特效用） */
  update(dt: number, realDt: number = dt): void {
    for (let i = this.items.length - 1; i >= 0; i--) {
      const it = this.items[i];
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
        for (const r of it.build(f)) it.byTone[Math.min(it.tones.length - 1, r.tone)]?.push(r);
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

  clear(): void {
    this.items = [];
  }
}

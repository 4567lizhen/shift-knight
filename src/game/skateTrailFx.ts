import Phaser from 'phaser';
import { FEEL } from '../data/feel';
import { PIXEL } from '../data/pixel';
import { SkateTrail } from '../rules/skateTrail';
import { PixelLayer } from './pixelLayer';

/** 小圆点每一行多宽（直径 1–7 个美术像素）：像素画里手点的那种圆，不是算出来的锯齿圆 */
const DISC: readonly (readonly number[])[] = [
  [],
  [1],
  [2, 2],
  [1, 3, 1],
  [2, 4, 4, 2],
  [3, 5, 5, 5, 3],
  [2, 4, 6, 6, 4, 2],
  [3, 5, 7, 7, 7, 5, 3],
];

/**
 * 两只滑轮身后的火带（规则在 rules/skateTrail.ts）：这里负责把算好的小团画进一张半分辨率图层。
 * 图层放在地面之上、所有角色之下：火是贴着地的，骑士朝屏幕下方跑时会被自己的身体挡住，怪也能踩在上面。
 * 颜色用刀光那套色阶（FEEL.slash.tones，按现在的档位），全游戏的火是同一套颜色。
 */
export class SkateTrailFx {
  private readonly trails: [SkateTrail, SkateTrail];
  private readonly g: Phaser.GameObjects.Graphics;
  readonly layer: PixelLayer;

  constructor(scene: Phaser.Scene, depth: number) {
    const s = PIXEL.scale;
    this.trails = [new SkateTrail(FEEL.trail, s, 0), new SkateTrail(FEEL.trail, s, 5000)];
    this.g = scene.add.graphics().setDepth(depth);
    this.layer = new PixelLayer(scene, this.g, depth);
  }

  /** feet：两只滑轮的世界坐标；emit = false 时不喷新的（过热锁档、结算） */
  update(now: number, feet: { lx: number; ly: number; rx: number; ry: number }, gear: number, emit: boolean): void {
    this.trails[0].update(now, feet.lx, feet.ly, gear, emit);
    this.trails[1].update(now, feet.rx, feet.ry, gear, emit);
  }

  draw(now: number, gear: number): void {
    const s = PIXEL.scale;
    const g = this.g;
    const T = FEEL.slash.tones;
    const tones = T[Phaser.Math.Clamp(gear - 1, 0, T.length - 1)];
    const nFire = FEEL.trail.coreStart.length;
    // 火的 4 级从里到外用色阶 0–3；余烬两级用 3（暗橙红）和 4（最暗）
    const colorOf = (tone: number): number => (tone < nFire ? tones[tone] : tones[Math.min(tones.length - 1, tone - 1)]);
    g.clear();
    for (const t of this.trails) {
      let cur = -1;
      for (const b of t.blobs(now)) {
        if (b.tone !== cur) {
          cur = b.tone;
          g.fillStyle(colorOf(cur), 1);
        }
        const rows = DISC[Math.min(DISC.length - 1, b.d)];
        // 落在美术像素格上：圆心取整到格子，再按行往两边铺
        const cx = Math.round(b.x / s);
        const cy = Math.round(b.y / s);
        const top = cy - Math.floor(rows.length / 2);
        for (let i = 0; i < rows.length; i++) {
          const w = rows[i];
          g.fillRect((cx - Math.floor(w / 2)) * s, (top + i) * s, w * s, s);
        }
      }
    }
  }

  /** 沿着还在烧的火带给几盏灯（只取一只脚的，两只脚离得很近） */
  lights(now: number, add: (x: number, y: number, k: number) => void): void {
    for (const p of this.trails[0].lightPoints(now, FEEL.trail.light.everyPts)) add(p.x, p.y, p.k);
  }

  reset(): void {
    for (const t of this.trails) t.reset();
    this.g.clear();
  }
}

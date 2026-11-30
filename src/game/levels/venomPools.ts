import Phaser from 'phaser';
import { ACID } from '../../data/balance';
import { ACID_LOOK, VENOM_POOL } from '../../data/pixel';
import { COLORS } from '../../data/placeholders';
import { TAU } from '../../rules/geometry';
import { displayScale, originOf } from '../assets';
import { snap } from '../lighting';
import { erodeSteps } from '../pixelVariants';
import type { GameScene } from '../scenes/GameScene';
import type { AddLight } from './level';

interface Pool {
  x: number;
  y: number;
  r: number;
  /** 还剩几秒（≤ 0 = 毒液没了，只剩腐蚀痕） */
  t: number;
  life: number;
  frame: number;
  flip: boolean;
  img: Phaser.GameObjects.Image | null;
  scar: Phaser.GameObjects.Image | null;
  /** 毒液没了以后又过了几秒（腐蚀痕留着、再淡掉） */
  after: number;
  bubbleT: number;
  seed: number;
}

/**
 * 第一关：巨蛇吐的毒液池（VENOM_POOL）。地上原本那些毒池的同一种液体：同样冒泡、同样发绿光、踩进去同样溅水掉血，
 * 再加两样：冒毒气（流体雾里的绿雾），底下一圈腐蚀焦痕（毒池干了以后留一会儿再淡掉）。
 * 图没到之前毒池画椭圆占位（和原来一样），焦痕不画
 */
export class VenomPools {
  private readonly pools: Pool[] = [];
  readonly bubbles: { x: number; y: number; r: number; t: number }[] = [];
  private seed = 0;
  /** 上一摊用的是第几种形状 */
  private nextFrame = Math.floor(Math.random() * 4);

  constructor(private readonly g: GameScene) {
    // 开场先把每种形状变干、焦痕淡掉的那几张算好（吐出来时现算会卡一下）
    const V = VENOM_POOL;
    for (const [id, steps] of [[V.puddleId, V.drySteps], [V.scarId, V.scarSteps]] as const) {
      if (!g.textures.exists(id)) continue;
      const n = Math.max(1, g.textures.get(id).frameTotal - 1);
      for (let f = 0; f < n; f++) erodeSteps(g, id, f, steps, V.erodeNoise, 0);
    }
  }

  add(x: number, y: number, r: number, sec: number): void {
    const V = VENOM_POOL;
    const g = this.g;
    const has = g.textures.exists(V.puddleId);
    const frames = has ? Math.max(1, g.textures.get(V.puddleId).frameTotal - 1) : 1;
    // 轮换着挑形状（一口吐出来的几摊不重样），起点随机
    this.nextFrame = (this.nextFrame + 1 + Math.floor(Math.random() * Math.max(1, frames - 1))) % frames;
    const frame = this.nextFrame;
    const flip = Math.random() < 0.5;
    const depth = ACID_LOOK.depth + 0.02;
    const img = has ? g.add.image(snap(x), snap(y), V.puddleId, frame).setOrigin(...originOf(V.puddleId)).setScale(displayScale(g, V.puddleId)).setFlipX(flip).setDepth(depth) : null;
    const scar = g.textures.exists(V.scarId)
      ? g.add.image(snap(x), snap(y), V.scarId, frame).setOrigin(...originOf(V.scarId)).setScale(displayScale(g, V.scarId)).setFlipX(flip).setDepth(depth - 0.01)
      : null;
    this.pools.push({ x, y, r, t: sec, life: sec, frame, flip, img, scar, after: 0, bubbleT: Math.random() * 0.3, seed: ++this.seed });
    g.atmosphere?.fluid?.gas(x, y, r * 1.2, V.gas.burst, V.gas.burstSpeed);
  }

  /** (x, y) 在不在哪一摊还没干的毒液里（往里收 inset 像素；地上按 ACID.squash 压扁的椭圆） */
  inside(x: number, y: number, inset: number): boolean {
    for (const p of this.pools) {
      if (p.t <= 0) continue;
      const rx = p.r - inset;
      if (rx <= 0) continue;
      const dx = (x - p.x) / rx;
      const dy = (y - p.y) / (rx * ACID.squash);
      if (dx * dx + dy * dy <= 1) return true;
    }
    return false;
  }

  update(dt: number): void {
    const V = VENOM_POOL;
    const g = this.g;
    const fog = g.atmosphere?.fluid;
    for (let i = this.pools.length - 1; i >= 0; i--) {
      const p = this.pools[i];
      if (p.t > 0) {
        p.t -= dt;
        // 活着：冒毒气；最后 drySec 秒冒得越来越少
        const k = Math.min(1, Math.max(0, p.t) / V.drySec);
        fog?.gas(p.x, p.y, p.r * V.gas.rMul, V.gas.rate * dt * k);
        // 冒泡（和地上的毒池一样），泡破了冒一小团毒气
        p.bubbleT -= dt;
        if (p.bubbleT <= 0 && p.t > V.drySec) {
          p.bubbleT = Phaser.Math.FloatBetween(...ACID_LOOK.bubbleEverySec) * 0.6;
          const a = Math.random() * TAU;
          const d = Math.sqrt(Math.random()) * 0.6;
          const bx = p.x + Math.cos(a) * p.r * d;
          const by = p.y + Math.sin(a) * p.r * d * ACID.squash;
          this.bubbles.push({ x: bx, y: by, r: Phaser.Math.FloatBetween(...ACID_LOOK.bubbleRadius) * 0.8, t: 0 });
          fog?.gas(bx, by, V.gas.bubbleR, V.gas.bubble);
        }
        // 变干：最后 drySec 秒从边上一格格干掉
        if (p.img) {
          if (p.t <= 0) {
            p.img.destroy();
            p.img = null;
          } else if (p.t < V.drySec) {
            const keys = erodeSteps(g, V.puddleId, p.frame, V.drySteps, V.erodeNoise, 0);
            const s = Math.min(keys.length - 1, Math.floor((1 - p.t / V.drySec) * keys.length));
            if (s >= 0 && keys[s]) p.img.setTexture(keys[s]);
          }
        }
        continue;
      }
      // 毒液没了：腐蚀痕留 scarHoldSec 秒，再 scarFadeSec 秒一格格淡掉
      p.after += dt;
      const fade = p.after - V.scarHoldSec;
      if (!p.scar || fade >= V.scarFadeSec) {
        p.scar?.destroy();
        this.pools.splice(i, 1);
        continue;
      }
      if (fade > 0) {
        const keys = erodeSteps(g, V.scarId, p.frame, V.scarSteps, V.erodeNoise, 0);
        const s = Math.min(keys.length - 1, Math.floor((fade / V.scarFadeSec) * keys.length));
        if (s >= 0 && keys[s]) p.scar.setTexture(keys[s]);
      }
    }
    for (let i = this.bubbles.length - 1; i >= 0; i--) {
      this.bubbles[i].t += dt;
      if (this.bubbles[i].t >= ACID_LOOK.bubbleLife) this.bubbles.splice(i, 1);
    }
  }

  /** 图没到之前的占位：和原来一样的椭圆（快干时变淡）；泡（图到没到都画） */
  drawGround(gg: Phaser.GameObjects.Graphics): void {
    for (const p of this.pools) {
      if (p.t <= 0 || p.img) continue;
      const a = Math.min(1, p.t / VENOM_POOL.drySec);
      gg.fillStyle(0x000000, 0.5 * a).fillEllipse(snap(p.x), snap(p.y), snap(p.r * 2 + 4), snap(p.r * 2 * ACID.squash + 4));
      gg.fillStyle(ACID_LOOK.bodyColor, 0.85 * a).fillEllipse(snap(p.x), snap(p.y), snap(p.r * 2), snap(p.r * 2 * ACID.squash));
      gg.fillStyle(ACID_LOOK.coreColor, 0.5 * a).fillEllipse(snap(p.x - p.r * 0.2), snap(p.y - p.r * 0.1), snap(p.r * 1.1), snap(p.r * 1.1 * ACID.squash));
    }
    for (const b of this.bubbles) {
      const q = b.t / ACID_LOOK.bubbleLife;
      const r = b.r * (0.4 + 0.6 * q);
      gg.lineStyle(2, ACID_LOOK.glintColor, 0.8 * (1 - q)).strokeEllipse(b.x, b.y, r * 2, r * 2 * ACID.squash);
    }
  }

  /** 每摊发一盏绿光（和地上的毒池同一个算法），快干的时候跟着暗下去 */
  lights(add: AddLight, elapsed: number): void {
    const A = ACID_LOOK.light;
    for (const p of this.pools) {
      if (p.t <= 0) continue;
      const k = Math.min(1, p.t / VENOM_POOL.drySec);
      add(p.x, p.y, p.r * A.radiusMul, COLORS.toxic, k * A.intensity * (1 + A.flicker * Math.sin(elapsed * TAU * A.flickerHz + p.seed * 1.7)));
    }
  }
}


import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { frameAt } from '../rules/burstRaster';
import type { SpinBladeSpec, SpinParticleSpec } from '../rules/spinRaster';

interface Spin {
  x: number;
  y: number;
  follow?: () => { x: number; y: number };
  spec: SpinBladeSpec;
  holds: readonly { hold: number }[];
  palette: readonly number[];
  P: SpinParticleSpec;
  t: number;
  acc: number;
  tw: number;
  sm: number;
}

interface Part {
  x: number;
  y: number;
  vx: number;
  vy: number;
  t: number;
  life: number;
  tone: number;
  drag: number;
  palette: readonly number[];
  /** 几个美术像素见方（火星 1，烟 2） */
  size: number;
  /** 烟：颜色不随寿命变（一直是暗色），火星按寿命变暗 */
  smoke: boolean;
}

/**
 * 旋风斩第二版的细碎粒子（2026-11-27 Jacky：「没有细碎的这种特效，粒子特效其实是很加分的」）：
 * 刀光转着的时候，每道刀的刀头一路往外喷火星（顺着转的方向飞、往外甩、很快慢下来），漩涡里还一闪一闪冒亮点。
 * 刀光本身在 rasterFx 里画（rules/spinRaster.ts），这里只管粒子；按真实时间走，和刀光同步。坐标：世界坐标（屏幕像素），落在美术像素格上。
 */
export class SpinFx {
  private spins: Spin[] = [];
  private parts: Part[] = [];
  private seed = 4441;

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  /** follow：喷点跟着谁走（旋风斩跟着骑士）；喷出去的粒子留在世界里自己飞 */
  add(x: number, y: number, spec: SpinBladeSpec, holds: readonly { hold: number }[], palette: readonly number[], P: SpinParticleSpec, follow?: () => { x: number; y: number }): void {
    this.spins.push({ x, y, follow, spec, holds, palette, P, t: 0, acc: 0, tw: 0, sm: 0 });
  }

  update(realDt: number): void {
    const S = PIXEL.scale;
    for (let i = this.spins.length - 1; i >= 0; i--) {
      const s = this.spins[i];
      if (s.follow) {
        const p = s.follow();
        s.x = p.x;
        s.y = p.y;
      }
      s.t += realDt * 60;
      const f = frameAt(s.holds, s.t);
      if (f < 0) {
        this.spins.splice(i, 1);
        continue;
      }
      const sp = s.spec;
      const P = s.P;
      const rot = sp.rot[Math.min(sp.rot.length - 1, f)] * sp.side;
      // 刀头喷火星
      s.acc += P.perFrame * realDt * 60;
      while (s.acc >= 1) {
        s.acc -= 1;
        for (let b = 0; b < sp.blades; b++) {
          const k = sp.blades > 1 ? b / (sp.blades - 1) : 1;
          const r = sp.rMin + (sp.rMax - sp.rMin) * k;
          // 刀头在 dir + side × half，喷点在刀头往回一小段、刀锋往里一点
          const a = sp.dir + (b * Math.PI * 2) / sp.blades + rot + sp.side * sp.half * (1 - 0.35 * this.rand());
          const rr = r - sp.width * this.rand();
          const tang = a + (sp.side * Math.PI) / 2;
          const v = P.speed[0] + (P.speed[1] - P.speed[0]) * this.rand();
          this.parts.push({
            x: s.x / S + Math.cos(a) * rr,
            y: s.y / S + Math.sin(a) * rr,
            vx: Math.cos(tang) * v + Math.cos(a) * v * P.outward,
            vy: Math.sin(tang) * v + Math.sin(a) * v * P.outward,
            t: 0,
            life: P.life[0] + (P.life[1] - P.life[0]) * this.rand(),
            tone: Math.round(P.startTone[0] + (P.startTone[1] - P.startTone[0]) * this.rand()),
            drag: P.drag,
            palette: s.palette,
            size: 1,
            smoke: false,
          });
        }
      }
      // 漩涡里一闪一闪的亮点
      s.tw += P.twinkles * realDt * 60;
      while (s.tw >= 1) {
        s.tw -= 1;
        const a = this.rand() * Math.PI * 2;
        const rr = sp.rMax * Math.sqrt(0.08 + 0.92 * this.rand());
        const tone = Math.round(P.twinkleTone[0] + (P.twinkleTone[1] - P.twinkleTone[0]) * this.rand());
        this.parts.push({ x: s.x / S + Math.cos(a) * rr, y: s.y / S + Math.sin(a) * rr, vx: 0, vy: 0, t: 0, life: P.twinkleLife, tone, drag: 0, palette: s.palette, size: 1, smoke: false });
      }
      // 刀尾冒烟（5 档）：从刀尾慢慢往上飘
      const SM = P.smoke;
      if (SM) {
        s.sm += SM.perFrame * realDt * 60;
        while (s.sm >= 1) {
          s.sm -= 1;
          const b = Math.floor(this.rand() * sp.blades);
          const k = sp.blades > 1 ? b / (sp.blades - 1) : 1;
          const r = sp.rMin + (sp.rMax - sp.rMin) * k - sp.width * this.rand();
          const a = sp.dir + (b * Math.PI * 2) / sp.blades + rot - sp.side * sp.half * (0.6 + 0.4 * this.rand());
          const tone = Math.round(SM.tone[0] + (SM.tone[1] - SM.tone[0]) * this.rand());
          this.parts.push({
            x: s.x / S + Math.cos(a) * r, y: s.y / S + Math.sin(a) * r,
            vx: (this.rand() - 0.5) * 8, vy: -SM.rise * (0.6 + 0.4 * this.rand()),
            t: 0, life: SM.life[0] + (SM.life[1] - SM.life[0]) * this.rand(), tone, drag: 0.6, palette: s.palette, size: SM.size, smoke: true,
          });
        }
      }
    }
    for (let i = this.parts.length - 1; i >= 0; i--) {
      const p = this.parts[i];
      p.t += realDt;
      if (p.t >= p.life) {
        this.parts[i] = this.parts[this.parts.length - 1];
        this.parts.pop();
        continue;
      }
      const k = Math.exp(-p.drag * realDt);
      p.vx *= k;
      p.vy *= k;
      p.x += p.vx * realDt;
      p.y += p.vy * realDt;
    }
  }

  /** 画到 fx 那层：1 个美术像素一颗，飞得快的往后拖一格；颜色按寿命一级级变暗 */
  draw(g: Phaser.GameObjects.Graphics): void {
    const S = PIXEL.scale;
    for (const p of this.parts) {
      const n = p.palette.length;
      if (p.smoke) {
        // 烟：一团 size×size 的暗块，最后三成寿命缺一角（不是方块一下没了）
        g.fillStyle(p.palette[Math.min(n - 1, p.tone)], 1);
        const sx = Math.round(p.x);
        const sy = Math.round(p.y);
        g.fillRect(sx * S, sy * S, p.size * S, p.size * S);
        if (p.t / p.life > 0.7) {
          g.fillStyle(p.palette[n - 1], 1);
          g.fillRect((sx + p.size - 1) * S, sy * S, S, S);
        }
        continue;
      }
      const tone = Math.min(n - 1, p.tone + Math.floor((p.t / p.life) * (n - p.tone)));
      g.fillStyle(p.palette[tone], 1);
      const x = Math.round(p.x);
      const y = Math.round(p.y);
      g.fillRect(x * S, y * S, S, S);
      const sp = Math.hypot(p.vx, p.vy);
      if (sp > 40) {
        const bx = Math.round(p.x - (p.vx / sp) * 1.5);
        const by = Math.round(p.y - (p.vy / sp) * 1.5);
        if (bx !== x || by !== y) {
          g.fillStyle(p.palette[Math.min(n - 1, tone + 2)], 1);
          g.fillRect(bx * S, by * S, S, S);
        }
      }
    }
  }

  clear(): void {
    this.spins = [];
    this.parts = [];
  }
}

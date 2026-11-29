import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { displayScale, originOf } from './assets';
import { snap } from './lighting';
import { PixelLayer } from './pixelLayer';
import type { ForgeLevel } from './forgeLevel';
import type { GameScene } from './scenes/GameScene';

/**
 * 圆池喷发（2026-11-29 重做；Jacky 嫌第一版「中间这个大泡是什么鬼……浪的顶上还有个圆形球体……完全不符合物理学」，
 * 方案「可以，按这个做」）。照真实熔岩湖冒大泡的样子：
 * - 憋（ForgeLevel + 着色器）：池心一片液面往上拱、发白，液面一圈圈往外推，小泡越冒越密——不鼓成光滑的球；
 * - 爆（这里）：美术的逐帧图 forge_px_erupt（拱起的表层撕开甩成一圈冠、中间冲起一股断成铁水滴的喷流）；图没到时用铁水滴顶着：
 *   一圈从池心四周往外甩的（冠）+ 一串从池心一颗接一颗往上冲、越冲越低的（喷流断成的一串滴）；
 * - 落（这里）：每颗铁水滴按抛物线飞（地上的位置 + 离地多高，一个美术像素一格），落回池子冒一下，落在池边地板上留一小块发红的斑几秒冷掉；
 *   池面一圈圈涟漪荡到池边（着色器）。
 * 只是画面，不伤人（Jacky 定）。数在 FORGE.melt.erupt，都是假设
 */

interface Drop {
  /** 地上的位置、地上的速度（世界像素）；上一帧画在哪（拖尾） */
  x: number;
  y: number;
  px: number;
  py: number;
  vx: number;
  vy: number;
  /** 离地多高、往上的速度 */
  z: number;
  vz: number;
  /** 几个美术像素大 */
  size: number;
  age: number;
}

interface Spot {
  x: number;
  y: number;
  size: number;
  age: number;
}

export class ForgeErupt {
  private readonly drops: Drop[] = [];
  private readonly spots: Spot[] = [];
  private readonly air: Phaser.GameObjects.Graphics;
  private readonly ground: Phaser.GameObjects.Graphics;
  private readonly airLayer: PixelLayer;
  private readonly groundLayer: PixelLayer;
  private readonly sparks: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 爆的逐帧图（美术的 forge_px_erupt；没有就不建） */
  private sprite: Phaser.GameObjects.Sprite | null = null;
  /** 爆了多久（-1 = 没在爆）；喷流还要往外冒几颗；冠冲到最高那下（闪光、震屏、炸响）、池面大涟漪放过了没；那下是几时 */
  private burstT = -1;
  private jetAcc = 0;
  private popped = false;
  private rippled = false;
  private popT = -1;

  constructor(
    private readonly g: GameScene,
    private readonly f: ForgeLevel,
    sparks: Phaser.GameObjects.Particles.ParticleEmitter,
  ) {
    this.sparks = sparks;
    // 飞着的铁水滴画在光照上面（自己发光）；地上冷却的斑贴着地面，在地面光照图上面一点（和池里的铁水一样只被主光照压一次）
    this.air = g.add.graphics();
    this.ground = g.add.graphics();
    this.airLayer = new PixelLayer(g, this.air, 25);
    this.groundLayer = new PixelLayer(g, this.ground, FORGE.molten.surfaceDepth + 0.0002);
    const key = FORGE.melt.erupt.sprite;
    if (g.textures.exists(key)) {
      this.sprite = g.add.sprite(0, 0, key, 0).setOrigin(...originOf(key)).setScale(displayScale(g, key)).setDepth(25).setVisible(false);
    }
  }

  /** 憋完了：逐帧图从头播（没有图就直接爆开：铁水滴的冠、喷流） */
  burst(): void {
    const P = this.f.pool;
    if (!P) return;
    this.burstT = 0;
    this.jetAcc = 0;
    this.popped = false;
    this.rippled = false;
    if (this.sprite) this.sprite.setPosition(snap(P.x), snap(P.y)).setFrame(0).setAlpha(1).setVisible(true);
    else this.pop();
  }

  /** 冠撕开冲到最高那一下（有图时对准第 popFrame 帧）：一大把火星、镜头震、闪光、炸响，甩出画框的铁水滴 */
  private pop(): void {
    const P = this.f.pool;
    if (!P) return;
    const E = FORGE.melt.erupt;
    const D = E.drops;
    this.popped = true;
    this.popT = this.burstT;
    const near = this.g.nearCamera(P.x, P.y);
    if (!this.sprite) {
      this.rippled = true;
      this.f.poolRipple(0);
    }
    // 冠：池心四周一圈往外、往上甩（有图时图里已经有冠，这里只甩飞出画框的那些）
    const n = this.sprite ? D.crown.withArt : D.crown.n;
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const r0 = D.crown.r[0] + Math.random() * (D.crown.r[1] - D.crown.r[0]);
      const sp = D.crown.speed[0] + Math.random() * (D.crown.speed[1] - D.crown.speed[0]);
      this.add(P.x + Math.cos(a) * r0, P.y + Math.sin(a) * r0 * D.flat, Math.cos(a) * sp, Math.sin(a) * sp * D.flat, D.crown.up[0] + Math.random() * (D.crown.up[1] - D.crown.up[0]));
    }
    if (!near) return;
    this.sparks.explode(E.sparks, P.x, P.y);
    this.g.feel.trauma(E.trauma);
    this.g.sfxOr('sfx_forge_erupt', 'sfx_forge_bomb_boom', { volume: 0.9 });
  }

  /** 冠冲到最高那一下的大闪光（很快灭） */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    const P = this.f.pool;
    if (!P || this.burstT < 0 || !this.popped) return;
    const F = FORGE.melt.erupt.flash;
    const k = 1 - (this.burstT - this.popT) / F.sec;
    if (k > 0) add(P.x, P.y, F.radius, FORGE.melt.bubbles.light.color, F.k * k);
  }

  private add(x: number, y: number, vx: number, vy: number, vz: number): void {
    const D = FORGE.melt.erupt.drops;
    if (this.drops.length >= D.max) return;
    const size = D.size[0] + Math.floor(Math.random() * (D.size[1] - D.size[0] + 1));
    this.drops.push({ x, y, px: x, py: y, vx, vy, z: 0, vz, size, age: 0 });
  }

  /** 每帧：喷流一颗接一颗往上冲、铁水滴飞和落、地上的斑冷掉、逐帧图往下播；然后画 */
  update(dt: number): void {
    const E = FORGE.melt.erupt;
    const D = E.drops;
    const P = this.f.pool;
    if (dt > 0 && P) {
      if (this.burstT >= 0) {
        this.burstT += dt;
        // 喷流：一开始冲得最高最密，越往后越低越稀（一股往上冲、断成一串的铁水）
        const J = D.jet;
        const k = this.burstT / J.sec;
        if (k < 1 && !this.sprite) {
          this.jetAcc += J.perSec * (1 - k * 0.6) * dt;
          while (this.jetAcc >= 1) {
            this.jetAcc -= 1;
            const a = Math.random() * Math.PI * 2;
            const sp = J.speed[0] + Math.random() * (J.speed[1] - J.speed[0]);
            const up = J.up[1] - (J.up[1] - J.up[0]) * k + (Math.random() - 0.5) * 60;
            this.add(P.x + (Math.random() - 0.5) * 8, P.y + (Math.random() - 0.5) * 4, Math.cos(a) * sp, Math.sin(a) * sp * D.flat, up);
          }
        }
        if (this.sprite) {
          const a = E.spriteFps;
          const f = this.burstT * a;
          const total = this.sprite.texture.frameTotal - 1;
          if (!this.popped && f >= E.popFrame) this.pop();
          if (!this.rippled && f >= E.rippleFrame) {
            this.rippled = true;
            this.f.poolRipple(E.rippleFrom);
          }
          // 放完停在最后一帧、很快淡掉（最后一帧还悬着几颗铁水滴）
          const over = this.burstT - total / a;
          if (over >= E.fade) this.sprite.setVisible(false);
          else this.sprite.setFrame(Math.min(total - 1, Math.floor(f))).setAlpha(over > 0 ? 1 - over / E.fade : 1);
        }
        if (this.burstT > E.burstSec + E.calmSec) this.burstT = -1;
      }
      for (let i = this.drops.length - 1; i >= 0; i--) {
        const d = this.drops[i];
        d.age += dt;
        d.x += d.vx * dt;
        d.y += d.vy * dt;
        d.vz -= D.gravity * dt;
        d.z += d.vz * dt;
        if (d.z > 0) continue;
        this.drops.splice(i, 1);
        this.land(d);
      }
      for (let i = this.spots.length - 1; i >= 0; i--) {
        this.spots[i].age += dt;
        if (this.spots[i].age > D.spotSec + D.fadeSec) this.spots.splice(i, 1);
      }
    }
    this.draw();
  }

  /** 落地：落回池子冒一下（池面一个小泡），落在池边地板上留一块发红的斑，落到平台外面就没了 */
  private land(d: Drop): void {
    const P = this.f.pool;
    const D = FORGE.melt.erupt.drops;
    if (P && Math.hypot(d.x - P.x, d.y - P.y) < P.r - 4) {
      if (Math.random() < D.poolSplash) this.f.dropSplash(d.x, d.y);
      return;
    }
    if (!this.f.shape.inside(d.x, d.y)) return;
    if (this.spots.length >= D.maxSpots) this.spots.shift();
    this.spots.push({ x: d.x, y: d.y, size: d.size + 1, age: 0 });
  }

  private draw(): void {
    const D = FORGE.melt.erupt.drops;
    const [OUT, ...T] = D.colors;
    const a = this.air.clear();
    for (const d of this.drops) {
      const s = d.size * 2;
      const sx = snap(d.x);
      const sy = snap(d.y - d.z);
      // 刚甩出来最亮，越飞越凉（从橙黄凉到暗红，不用白：亮黄的池面上白的看不见）
      const ci = Math.min(T.length - 1, 1 + Math.floor((d.age / D.coolSec) * (T.length - 1)));
      const c = T[ci];
      // 拖尾：从上一帧的位置拉一条暗一档的线（飞得快的才看得出）
      const tx = snap(d.px);
      const ty = snap(d.py);
      const n = Math.max(Math.abs(tx - sx), Math.abs(ty - sy)) / 2;
      if (n >= 2) {
        const tc = T[Math.min(T.length - 1, ci + 1)];
        for (let k = 1; k < n; k++) a.fillStyle(tc, 1).fillRect(snap(sx + ((tx - sx) * k) / n), snap(sy + ((ty - sy) * k) / n), 2, 2);
      }
      // 铁水滴：圆一点的小团（2 格以上的去掉四个角），外面一圈暗边
      if (d.size >= 2) {
        a.fillStyle(OUT, 1).fillRect(sx - s / 2 - 2, sy - s / 2, s + 4, s).fillRect(sx - s / 2, sy - s / 2 - 2, s, s + 4);
        a.fillStyle(c, 1).fillRect(sx - s / 2, sy - s / 2, s, s);
      } else a.fillStyle(c, 1).fillRect(sx - 1, sy - 1, 2, 2);
      d.px = d.x;
      d.py = d.y - d.z;
    }
    this.airLayer.render();
    const g = this.ground.clear();
    for (const p of this.spots) {
      // 先发红，再暗下去，最后淡掉
      const k = p.age / D.spotSec;
      const c = k < 0.25 ? T[2] : k < 0.6 ? T[3] : T[4];
      const alpha = p.age < D.spotSec ? 1 : 1 - (p.age - D.spotSec) / D.fadeSec;
      const s = p.size * 2;
      g.fillStyle(c, alpha).fillRect(snap(p.x) - s / 2, snap(p.y) - s / 4, s, Math.max(2, s / 2));
    }
    this.groundLayer.render();
  }
}

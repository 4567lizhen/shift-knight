import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { ART, displayScale, originOf } from './assets';
import { ysort } from './lighting';
import { VILLAGE, VILLAGE_FX } from '../data/tutorial';
import { bayer } from '../rules/groundMarks';
import { hash, noise2 } from '../rules/pixelNoise';

const S = PIXEL.scale;
const TUFTS = ['village_px_tuft_short', 'village_px_tuft_tall', 'village_px_tuft_seed', 'village_px_tuft_wide', 'village_px_tuft_short'];
const BLOOMS = ['village_px_bloom_daisy', 'village_px_bloom_poppy', 'village_px_bloom_cornflower', 'village_px_bloom_buttercup'];
const FLIES = ['village_px_butterfly_orange', 'village_px_butterfly_white'];
const snap = (v: number): number => Math.round(v / S) * S;

/**
 * 村庄白天的「活气」（2026-11-25 Jacky：教学关「根本没法看……多用多维度的提升一下这个质感」）。全部按美术像素一格格画（完美像素）：
 * - 暖色阳光：整屏乘一层很淡的暖色；
 * - 云影：几大团抖点边的淡影子，慢慢飘过地面（云是整团移动的，影子跟着整团走，不是「整块挪动的特效」那类）；
 * - 草丛：栅栏外和栅栏边一丛丛草，草尖按风一格格晃；小花一簇簇撒在草地上；
 * - 花粉 / 光尘：阳光里往上飘的小亮点；
 * - 蝴蝶：两种颜色，扇翅（张开 / 合上两帧）、慢慢乱飞；
 * - 鸟影：每隔一阵一群鸟的影子从地上掠过。
 * 美术的蝴蝶、草丛、鸟到了以后换成图（编号见 VILLAGE_FX），没到前用这里的代码画。
 */
export class VillageFx {
  private readonly ground: Phaser.GameObjects.Graphics;
  private readonly flowers: Phaser.GameObjects.Graphics;
  private readonly air: Phaser.GameObjects.Graphics;
  private readonly warm: Phaser.GameObjects.Rectangle;
  private readonly clouds: { img: Phaser.GameObjects.Image; x: number; y: number; vx: number }[] = [];
  private readonly tufts: { x: number; y: number; blades: { dx: number; h: number; c: number }[]; phase: number }[] = [];
  private readonly motes: { x: number; y: number; vy: number; ph: number; t: number; life: number }[] = [];
  private readonly flies: { x: number; y: number; tx: number; ty: number; ph: number; c: number; wait: number }[] = [];
  private readonly bunting: { g: Phaser.GameObjects.Graphics; pts: [number, number][] }[] = [];
  private birds: { x: number; y: number; vx: number; vy: number; n: number; spr: Phaser.GameObjects.Sprite[]; shadow: Phaser.GameObjects.Sprite[] } | null = null;
  /** 美术的会动的小东西（草丛、小花丛、蝴蝶）：进村时摆好，出村一起收 */
  private readonly sprites: Phaser.GameObjects.Sprite[] = [];
  private readonly flySpr: Phaser.GameObjects.Sprite[] = [];
  /** 橡树落叶：地上的落点（gx, gy）、离地多高（h）、落地后留了多久（-1 = 还在空中） */
  private readonly leaves: { spr: Phaser.GameObjects.Sprite; gx: number; gy: number; h: number; ph: number; vh: number; t: number; landed: number }[] = [];
  private leafT = 0;
  private readonly bloomAt: [number, number][] = [];
  /** 北边远景树根那一行（再往北是远景里的天和山，地上的草和花不长到那里） */
  private get northEdge(): number {
    const b = VILLAGE.decor.find((d) => d.id === 'village_px_backdrop');
    return b && this.scene.textures.exists(b.id) ? this.cy + b.y - 8 : -Infinity;
  }
  private birdT: number;
  private t = 0;
  private seed = 7;

  constructor(private readonly scene: Phaser.Scene, private readonly cx: number, private readonly cy: number, private readonly yardR: number) {
    const F = VILLAGE_FX;
    this.flowers = scene.add.graphics().setDepth(F.depth.flowers);
    this.ground = scene.add.graphics().setDepth(F.depth.tufts);
    this.air = scene.add.graphics().setDepth(F.depth.air);
    const { width, height } = scene.scale;
    this.warm = scene.add.rectangle(0, 0, width, height, F.warm.color).setOrigin(0).setScrollFactor(0).setDepth(F.depth.warm).setBlendMode(Phaser.BlendModes.MULTIPLY);
    this.birdT = F.birds.everySec[0];
    this.scatter();
    this.makeClouds();
    this.makeBunting();
    this.useArt();
  }

  /**
   * 美术的会动的小东西到了就换上：草丛 / 小花丛每丛一只精灵（按风逐帧重画的循环，起始帧按 x 错开，看起来是一阵阵风从西往东推过去），
   * 蝴蝶换成扇翅 4 帧的精灵。代码画的那份就不画了
   */
  private useArt(): void {
    const sc = this.scene;
    const wave = (x: number): number => Math.floor((((x * 0.0035 + this.rand() * 0.25) % 1) + 1) % 1 * 6);
    const plant = (id: string, x: number, y: number, depth: number): void => {
      const spr = sc.add.sprite(snap(x), snap(y), id).setOrigin(...originOf(id)).setScale(displayScale(sc, id)).setDepth(depth);
      if (sc.anims.exists(`${id}:loop`)) spr.play({ key: `${id}:loop`, startFrame: wave(x) % (ART.get(id)?.frames ?? 1) });
      this.sprites.push(spr);
    };
    if (sc.textures.exists(TUFTS[0])) {
      for (const t of this.tufts) plant(TUFTS[Math.floor(this.rand() * TUFTS.length)], t.x, t.y, VILLAGE_FX.depth.tufts);
      this.tufts.length = 0;
    }
    for (const [x, y] of this.bloomAt) {
      const id = BLOOMS[Math.floor(this.rand() * BLOOMS.length)];
      plant(id, x, y, VILLAGE_FX.depth.flowers);
      // 一丛旁边常常再长一两丛同一种
      if (this.rand() < 0.6) plant(id, x + (this.rand() < 0.5 ? -1 : 1) * (14 + this.rand() * 12), y + (this.rand() - 0.5) * 10, VILLAGE_FX.depth.flowers);
    }
    if (sc.textures.exists(FLIES[0])) {
      this.flies.forEach((_, i) => {
        const id = FLIES[i % FLIES.length];
        const spr = sc.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(sc, id)).setDepth(VILLAGE_FX.depth.air);
        if (sc.anims.exists(`${id}:loop`)) spr.play({ key: `${id}:loop`, startFrame: i % 4 });
        this.flySpr.push(spr);
      });
    }
  }

  /** 橡树落叶：从树冠里随机一点放出来，往下飘、左右荡、在空中翻；落地停在那一帧，过一会儿几步淡掉 */
  private updateLeaves(dt: number): void {
    const L = VILLAGE_FX.leaves;
    const sc = this.scene;
    const oak = VILLAGE.decor.find((d) => d.id === 'village_px_oak_canopy');
    if (!oak || !sc.textures.exists(L.ids[0])) return;
    this.leafT -= dt;
    if (this.leafT <= 0 && this.leaves.length < L.max) {
      this.leafT = L.everySec[0] + this.rand() * (L.everySec[1] - L.everySec[0]);
      const id = L.ids[this.rand() < 0.7 ? 0 : 1];
      const gx = this.cx + oak.x + (this.rand() * 2 - 1) * L.spread[0];
      // 落点在树干前面那片树荫里（落在树根后面会被树干挡住，看不见）
      const gy = this.cy + oak.y + L.spread[1][0] + this.rand() * (L.spread[1][1] - L.spread[1][0]);
      const spr = sc.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(sc, id)).setDepth(VILLAGE_FX.depth.air);
      if (sc.anims.exists(`${id}:loop`)) spr.play({ key: `${id}:loop`, startFrame: Math.floor(this.rand() * 6) });
      this.leaves.push({ spr, gx, gy, h: L.height[0] + this.rand() * (L.height[1] - L.height[0]), ph: this.rand() * 6, vh: L.fall * (0.8 + 0.4 * this.rand()), t: 0, landed: -1 });
    }
    for (let i = this.leaves.length - 1; i >= 0; i--) {
      const f = this.leaves[i];
      f.t += dt;
      if (f.landed < 0) {
        f.h -= f.vh * dt;
        // 荡：往一边飘过去再荡回来
        f.gx += Math.sin(f.t * L.swayHz * Math.PI * 2 + f.ph) * L.sway * dt;
        if (f.h <= 0) {
          f.h = 0;
          f.landed = 0;
          f.spr.anims.pause();
          f.spr.setDepth(VILLAGE_FX.depth.tufts + 0.001);
        }
      } else {
        f.landed += dt;
        if (f.landed > L.stay) {
          // 几步淡掉（不平滑淡出）
          const k = Math.floor((f.landed - L.stay) / 0.15);
          if (k >= 3) {
            f.spr.destroy();
            this.leaves.splice(i, 1);
            continue;
          }
          f.spr.setAlpha(1 - (k + 1) * 0.25);
        }
      }
      f.spr.setPosition(snap(f.gx), snap(f.gy - f.h));
    }
  }

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  /** 草丛、小花、蝴蝶的位置（固定种子，每次进村一样） */
  private scatter(): void {
    const F = VILLAGE_FX;
    const [hw, hh] = F.area;
    const G = F.tufts;
    for (let i = 0; i < G.count; i++) {
      const x = this.cx + (this.rand() * 2 - 1) * hw;
      const y = this.cy + (this.rand() * 2 - 1) * hh;
      const d = Math.hypot(x - this.cx, (y - this.cy));
      // 练武场里只在边上长一点（踩秃了），外面到处都是；北边远景树排后面（天和山上）不长
      if (d < this.yardR - G.edge || y < this.northEdge) continue;
      this.addTuft(x, y);
    }
    // 练武场中间也零星有几丛（照定稿：泥地上一小块一小块的短草）
    for (let i = 0; i < G.yard; i++) {
      const a = this.rand() * Math.PI * 2;
      const r = Math.sqrt(this.rand()) * (this.yardR - G.edge);
      const x = this.cx + Math.cos(a) * r;
      const y = this.cy + Math.sin(a) * r;
      for (let k = 0; k < 4 + Math.floor(this.rand() * 4); k++) this.addTuft(x + (this.rand() - 0.5) * 18, y + (this.rand() - 0.5) * 10, 4);
    }
    // 泥地上的小石子：1–2 格宽、2 格高，画一次
    const P = F.pebbles;
    for (let i = 0; i < P.count; i++) {
      const a = this.rand() * Math.PI * 2;
      const r = Math.sqrt(this.rand()) * (this.yardR - 10);
      const x = snap(this.cx + Math.cos(a) * r);
      const y = snap(this.cy + Math.sin(a) * r);
      const w = this.rand() < 0.3 ? 2 : 1;
      // 本体两行，左上一格亮；底下和右边一格暗（太阳在左上）
      this.flowers.fillStyle(P.colors[0], 1).fillRect(x, y + S * 2, w * S, S).fillRect(x + w * S, y + S, S, S);
      this.flowers.fillStyle(P.colors[1], 1).fillRect(x, y, w * S, S * 2);
      this.flowers.fillStyle(P.colors[2], 1).fillRect(x, y, S, S);
    }
    // 小花：一簇 3–6 朵，静止的，画一次
    const FL = F.flowers;
    const g = this.flowers;
    for (let i = 0; i < FL.clusters; i++) {
      const x = this.cx + (this.rand() * 2 - 1) * hw;
      const y = this.cy + (this.rand() * 2 - 1) * hh;
      if (Math.hypot(x - this.cx, y - this.cy) < this.yardR + 30 || y < this.northEdge) continue;
      const col = FL.colors[Math.floor(this.rand() * FL.colors.length)];
      const n = 3 + Math.floor(this.rand() * 4);
      if (this.scene.textures.exists(BLOOMS[0])) {
        this.bloomAt.push([x, y]);
        continue;
      }
      for (let k = 0; k < n; k++) {
        const fx = snap(x + (this.rand() - 0.5) * 30);
        const fy = snap(y + (this.rand() - 0.5) * 18);
        g.fillStyle(FL.stem, 1).fillRect(fx, fy, S, S * 2);
        g.fillStyle(col, 1).fillRect(fx - S, fy - S, S * 3, S);
        g.fillRect(fx, fy - S * 2, S, S * 3);
        g.fillStyle(FL.center, 1).fillRect(fx, fy - S, S, S);
      }
    }
    for (let i = 0; i < F.butterflies.count; i++) {
      const x = this.cx + (this.rand() * 2 - 1) * hw * 0.8;
      const y = this.cy + (this.rand() * 2 - 1) * hh * 0.8;
      this.flies.push({ x, y, tx: x, ty: y, ph: this.rand() * 10, c: F.butterflies.colors[i % F.butterflies.colors.length], wait: 0 });
    }
  }

  /** 一丛草：3–5 根草叶（maxH：最高几格） */
  private addTuft(x: number, y: number, maxH = 7): void {
    const G = VILLAGE_FX.tufts;
    const n = 3 + Math.floor(this.rand() * 3);
    const blades = Array.from({ length: n }, () => ({ dx: Math.round((this.rand() - 0.5) * 6), h: 2 + Math.floor(this.rand() * (maxH - 1)), c: Math.floor(this.rand() * G.colors.length) }));
    this.tufts.push({ x: snap(x), y: snap(y), blades, phase: this.rand() * Math.PI * 2 });
  }

  /** 栅栏上挂的三角旗：沿着几段栅栏的桩顶拉一根往下垂的绳，绳上一面面小旗（风吹时旗尖一格格摆） */
  private makeBunting(): void {
    if (this.scene.textures.exists('village_px_bunting_mid')) return;
    const fence = ART.get('village_px_fence') as unknown as { layout?: [number, number, number][] } | undefined;
    const L = fence?.layout;
    if (!L) return;
    const B = VILLAGE_FX.bunting;
    for (const [a, b] of B.segments) {
      if (b + 1 >= L.length) continue;
      const pts: [number, number][] = [];
      for (let k = a; k <= b + 1; k++) pts.push([this.cx + L[k][0] * S, this.cy + (L[k][1] - B.postH) * S]);
      const front = Math.max(...pts.map((p) => p[1]));
      const g = this.scene.add.graphics().setDepth(ysort(front + B.postH * S) + 0.0002);
      this.bunting.push({ g, pts });
    }
  }

  private drawBunting(): void {
    const B = VILLAGE_FX.bunting;
    let flag = 0;
    for (const { g, pts } of this.bunting) {
      g.clear();
      for (let i = 0; i + 1 < pts.length; i++) {
        const [x0, y0] = pts[i];
        const [x1, y1] = pts[i + 1];
        const len = Math.hypot(x1 - x0, y1 - y0) / S;
        const steps = Math.max(2, Math.round(len));
        for (let k = 0; k <= steps; k++) {
          const u = k / steps;
          const x = snap(x0 + (x1 - x0) * u);
          const y = snap(y0 + (y1 - y0) * u + 4 * u * (1 - u) * B.sag * S);
          g.fillStyle(B.rope, 1).fillRect(x, y, S, S);
          if (k > 0 && k < steps && k % B.gap === 0) {
            const col = B.colors[flag++ % B.colors.length];
            const sway = Math.round(Math.sin(this.t * 2.2 + x * 0.01 + i) * 1.2);
            // 一面三角旗：上沿 5 格宽，往下 5 行收成尖（5、5、3、3、1）；下面两行跟风摆一格
            const rows = [5, 5, 3, 3, 1];
            rows.forEach((w, r) => {
              const off = r >= 3 ? sway : r >= 2 ? Math.round(sway / 2) : 0;
              g.fillStyle(0x2a1a10, 1).fillRect(x + (off - Math.floor(w / 2) - 1) * S, y + (r + 1) * S, (w + 2) * S, S * 2);
            });
            rows.forEach((w, r) => {
              const off = r >= 3 ? sway : r >= 2 ? Math.round(sway / 2) : 0;
              g.fillStyle(col, 1).fillRect(x + (off - Math.floor(w / 2)) * S, y + (r + 1) * S, w * S, S);
            });
            // 上沿一格亮（布被太阳照到）
            g.fillStyle(0xffffff, 0.35).fillRect(x - 2 * S, y + S, 5 * S, S);
          }
        }
      }
    }
  }

  /** 云影：几团抖点边的扁圆拼起来，画成一张图，之后整团慢慢飘 */
  private makeClouds(): void {
    const C = VILLAGE_FX.clouds;
    for (let i = 0; i < C.count; i++) {
      const key = `vfx_cloud_shadow_${i}`;
      const w = C.size[0];
      const h = C.size[1];
      if (!this.scene.textures.exists(key)) {
        const g = this.scene.make.graphics({ x: 0, y: 0 }, false);
        const puffs = Array.from({ length: 4 }, (_, k) => ({ x: w * (0.25 + 0.5 * hash(k, 1, i + 3)), y: h * (0.35 + 0.3 * hash(k, 2, i + 3)), r: Math.min(w, h * 2) * (0.22 + 0.16 * hash(k, 3, i + 3)) }));
        g.fillStyle(C.color, 1);
        for (let y = 0; y < h; y++) {
          let run = -1;
          for (let x = 0; x <= w; x++) {
            let v = 0;
            if (x < w) {
              for (const p of puffs) v = Math.max(v, 1 - Math.hypot((x - p.x) / p.r, (y - p.y) / (p.r * 0.55)));
              v += (noise2(x / 9, y / 9, i * 13 + 5) - 0.5) * 0.25;
            }
            const on = x < w && v > 0 && v * 2.2 > bayer(x, y);
            if (on && run < 0) run = x;
            if (!on && run >= 0) {
              g.fillRect(run * S, y * S, (x - run) * S, S);
              run = -1;
            }
          }
        }
        g.generateTexture(key, w * S, h * S);
        g.destroy();
      }
      const x = this.cx + (this.rand() * 2 - 1) * VILLAGE_FX.area[0];
      const y = this.cy + (this.rand() * 2 - 1) * VILLAGE_FX.area[1];
      const img = this.scene.add.image(snap(x), snap(y), key).setAlpha(C.alpha).setDepth(VILLAGE_FX.depth.clouds);
      this.clouds.push({ img, x, y, vx: C.speed * (0.8 + 0.4 * this.rand()) });
    }
  }

  update(dt: number): void {
    const F = VILLAGE_FX;
    this.t += dt;
    const cam = this.scene.cameras.main;
    const v = cam.worldView;
    // 云影：往东南飘，出了区域从另一头绕回来
    const [hw, hh] = F.area;
    for (const c of this.clouds) {
      c.x += c.vx * dt;
      c.y += c.vx * 0.35 * dt;
      if (c.x > this.cx + hw + 400) c.x -= hw * 2 + 800;
      if (c.y > this.cy + hh + 300) c.y -= hh * 2 + 600;
      c.img.setPosition(snap(c.x), snap(c.y));
    }
    // 草丛：只画镜头里的；草尖跟着风一格格晃（风是一阵一阵从西往东推过去的）
    const g = this.ground;
    g.clear();
    const G = F.tufts;
    for (const t of this.tufts) {
      if (t.x < v.x - 20 || t.x > v.right + 20 || t.y < v.y - 20 || t.y > v.bottom + 40) continue;
      const gust = Math.sin(this.t * G.windHz * Math.PI * 2 - t.x * 0.004 + t.phase * 0.2);
      for (const b of t.blades) {
        const lean = Math.round(gust * Math.min(2, b.h / 3));
        for (let k = 0; k < b.h; k++) {
          const off = k >= b.h - 2 ? lean : k >= b.h - 4 ? Math.round(lean / 2) : 0;
          const col = k === b.h - 1 ? G.tip : G.colors[b.c];
          g.fillStyle(col, 1).fillRect(t.x + (b.dx + off) * S, t.y - k * S, S, S);
        }
      }
    }
    this.drawBunting();
    this.updateLeaves(dt);
    // 空中：花粉、蝴蝶、鸟影
    const a = this.air;
    a.clear();
    const M = F.motes;
    while (this.motes.length < M.count) {
      this.motes.push({ x: v.x + this.rand() * v.width, y: v.y + this.rand() * v.height, vy: M.rise * (0.6 + 0.8 * this.rand()), ph: this.rand() * 6, t: 0, life: M.life[0] + this.rand() * (M.life[1] - M.life[0]) });
    }
    for (let i = this.motes.length - 1; i >= 0; i--) {
      const m = this.motes[i];
      m.t += dt;
      m.y -= m.vy * dt;
      m.x += Math.sin(this.t * 1.3 + m.ph) * 6 * dt;
      if (m.t >= m.life || m.x < v.x - 40 || m.x > v.right + 40 || m.y < v.y - 40 || m.y > v.bottom + 40) {
        this.motes.splice(i, 1);
        continue;
      }
      const k = m.t / m.life;
      // 一亮一暗地闪，开头结尾是暗的那档（不淡入淡出）
      const bright = k > 0.15 && k < 0.8 && Math.sin(this.t * 4 + m.ph * 3) > -0.3;
      a.fillStyle(bright ? M.colors[0] : M.colors[1], 1).fillRect(snap(m.x), snap(m.y), S, S);
    }
    const B = F.butterflies;
    for (const f of this.flies) {
      if (f.wait > 0) f.wait -= dt;
      else {
        const dx = f.tx - f.x;
        const dy = f.ty - f.y;
        const d = Math.hypot(dx, dy);
        if (d < 8) {
          f.tx = f.x + (this.rand() - 0.5) * 260;
          f.ty = f.y + (this.rand() - 0.5) * 180;
          f.wait = this.rand() < 0.3 ? 0.4 + this.rand() * 0.8 : 0;
        } else {
          f.x += (dx / d) * B.speed * dt + Math.sin(this.t * 5 + f.ph) * 20 * dt;
          f.y += (dy / d) * B.speed * dt + Math.cos(this.t * 7 + f.ph) * 26 * dt;
        }
      }
      if (f.x < v.x - 20 || f.x > v.right + 20 || f.y < v.y - 20 || f.y > v.bottom + 20) continue;
      const x = snap(f.x);
      const y = snap(f.y - B.height);
      const spr = this.flySpr[this.flies.indexOf(f)];
      if (spr) {
        a.fillStyle(0x000000, 0.18).fillRect(snap(f.x), snap(f.y), S * 2, S);
        spr.setPosition(x, y);
        // 停在花上时翅膀扇得慢
        spr.anims.timeScale = f.wait > 0 ? 0.3 : 1;
        continue;
      }
      const open = Math.floor((this.t + f.ph) / (f.wait > 0 ? 0.3 : 0.09)) % 2 === 0;
      // 身体 1 格，翅膀张开左右各两格、合上各一格；地上一点影子
      a.fillStyle(0x000000, 0.18).fillRect(snap(f.x), snap(f.y), S * 2, S);
      a.fillStyle(B.body, 1).fillRect(x, y, S, S * 2);
      a.fillStyle(f.c, 1);
      if (open) {
        a.fillRect(x - S * 2, y - S, S * 2, S * 2);
        a.fillRect(x + S, y - S, S * 2, S * 2);
      } else {
        a.fillRect(x - S, y, S, S);
        a.fillRect(x + S, y, S, S);
      }
    }
    // 鸟影：每隔一阵一群（V 字）从地上掠过
    const BI = F.birds;
    if (!this.birds) {
      this.birdT -= dt;
      if (this.birdT <= 0) {
        this.birdT = BI.everySec[0] + this.rand() * (BI.everySec[1] - BI.everySec[0]);
        const ang = (this.rand() - 0.5) * 0.8;
        const n = 4 + Math.floor(this.rand() * 4);
        const spr: Phaser.GameObjects.Sprite[] = [];
        const shadow: Phaser.GameObjects.Sprite[] = [];
        if (this.scene.textures.exists('village_px_bird')) {
          for (let i = 0; i < n; i++) {
            const start = Math.floor(this.rand() * 4);
            const b = this.scene.add.sprite(0, 0, 'village_px_bird').setScale(displayScale(this.scene, 'village_px_bird')).setDepth(F.depth.air + 0.1);
            const sh = this.scene.add.sprite(0, 0, 'village_px_bird_shadow').setScale(displayScale(this.scene, 'village_px_bird_shadow')).setDepth(F.depth.clouds + 0.01);
            if (this.scene.anims.exists('village_px_bird:loop')) b.play({ key: 'village_px_bird:loop', startFrame: start });
            if (this.scene.anims.exists('village_px_bird_shadow:loop')) sh.play({ key: 'village_px_bird_shadow:loop', startFrame: start });
            spr.push(b);
            shadow.push(sh);
          }
        }
        this.birds = { x: v.x - 200, y: v.y + v.height * (0.2 + 0.6 * this.rand()), vx: Math.cos(ang) * BI.speed, vy: Math.sin(ang) * BI.speed, n, spr, shadow };
      }
    } else {
      const b = this.birds;
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      const flap = Math.floor(this.t * 8) % 2 === 0;
      for (let i = 0; i < b.n; i++) {
        const row = Math.ceil(i / 2);
        const side = i % 2 === 0 ? 1 : -1;
        const bx = snap(b.x - row * 34);
        const by = snap(b.y + (i === 0 ? 0 : side * row * 22));
        if (b.spr[i]) {
          // 鸟在天上（画在影子左上一截），影子贴在地上
          b.spr[i].setPosition(bx - BI.lift[0], by - BI.lift[1]);
          b.shadow[i].setPosition(bx, by);
          continue;
        }
        g.fillStyle(0x000000, BI.alpha);
        // 一只鸟的影子：中间一格，两边翅膀（扇起来时往上翘一格）
        g.fillRect(bx, by, S, S);
        g.fillRect(bx - S * 3, by + (flap ? -S : 0), S * 3, S);
        g.fillRect(bx + S, by + (flap ? -S : 0), S * 3, S);
      }
      if (b.x > v.right + 300 + BI.lift[0]) {
        for (const o of [...b.spr, ...b.shadow]) o.destroy();
        this.birds = null;
      }
    }
  }

  destroy(): void {
    this.ground.destroy();
    this.flowers.destroy();
    this.air.destroy();
    this.warm.destroy();
    for (const c of this.clouds) c.img.destroy();
    for (const b of this.bunting) b.g.destroy();
    for (const o of [...this.sprites, ...this.flySpr, ...this.leaves.map((l) => l.spr), ...(this.birds ? [...this.birds.spr, ...this.birds.shadow] : [])]) o.destroy();
  }
}

import Phaser from 'phaser';
import { BURROW } from '../data/burrow';
import { DEPTH, ENEMY_GLOW, LIGHTING, PIXEL } from '../data/pixel';
import { ceilingChunk, cutLine, erupt, fallRate, stepChunks, type Chunk, type EruptSpec, type Hole } from '../rules/burrow';
import { ART, displayScale, originOf } from './assets';
import { frameFeet } from './frameFeet';
import { snap, ysort } from './lighting';
import type { FeelDirector } from './feel';

type Img = Phaser.GameObjects.Image;
type Spr = Phaser.GameObjects.Sprite;

interface Host extends Phaser.Scene {
  feel: FeelDirector;
}

/**
 * 钻地 BOSS 破土出场的画面（规则 src/rules/burrow.ts，数值 src/data/burrow.ts 的 BURROW）：
 * 预警的最后一段地面裂开（裂纹几帧）→ 破土炸成一个洞（洞底在蛇下面、前洞沿在刚出洞的那几节上面）、往外抛土块碎石 →
 * 蛇头和每一节从洞沿后面升出来（rise：往下沉、洞口前沿以下裁掉）→ 整条出完，洞留在地上。
 * 从预警到蛇出完，天花板一直往下掉土渣和碎砖（只是画面，不伤人、不挡路）。
 * 洞、裂纹、碎块的图由美术会话出（BURROW.art）；图没到之前这里用代码画占位的。
 */
export class BurrowFx {
  hole: Hole | null = null;
  /** 相对破土那一刻的时间（负 = 还在预警）；null = 没在出场 */
  private t: number | null = null;
  private rumbleSec = 0;
  private opened = false;
  private settled = false;
  private lockT = 0;
  private lockLen = 1;
  private back: Img | null = null;
  private front: Img | null = null;
  private crack: Img | null = null;
  /** 裂纹缝里的毒绿光（有 <裂纹编号>_glow 这张图才有）：画在光照图上面，暗处也亮 */
  private crackGlow: Img | null = null;
  private readonly chunks: Chunk[] = [];
  private readonly pool: Img[] = [];
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly sg: Phaser.GameObjects.Graphics;
  private readonly keys: { back: string; front: string; crack: string; debris: string };
  private readonly debrisFrames: number;
  private readonly rand = (): number => Math.random();
  private fallAcc = 0;
  private burstLeft = 0;
  private crumbleT = 0;

  /** inArena：这一点在场地里吗（天花板的碎块只往场地里掉） */
  constructor(private readonly scene: Host, private readonly inArena: (x: number, y: number) => boolean) {
    this.keys = this.ensureTextures();
    this.debrisFrames = Math.max(1, scene.textures.get(this.keys.debris).frameTotal - 1);
    // 土渣：站着的东西上面、主光照下面（会被灯照亮、被环境压暗）；影子：地面那一层
    this.g = scene.add.graphics().setDepth(LIGHTING.depth - 0.6);
    this.sg = scene.add.graphics().setDepth(DEPTH.onGround - 0.0005);
  }

  get active(): boolean {
    return this.t !== null;
  }

  /** 蛇还在往外游（洞口前沿还压在它上面） */
  get rising(): boolean {
    return this.opened && !this.settled;
  }

  /** 预警开始（地面开始震）：rumbleSec 秒后破土 */
  begin(rumbleSec: number): void {
    this.t = -rumbleSec;
    this.rumbleSec = rumbleSec;
    this.opened = false;
    this.settled = false;
    this.fallAcc = 0;
    this.burstLeft = 0;
    this.clearHole();
  }

  /** 洞口定下来了（还有 left 秒破土）：地面在这里裂开 */
  lock(x: number, y: number, left: number): void {
    this.hole = this.holeAt(x, y);
    this.lockLen = Math.max(0.05, left);
    this.lockT = 0;
    this.crack = this.scene.add.image(snap(x), snap(y), this.keys.crack, 0).setOrigin(...this.origin(this.keys.crack)).setScale(this.scale(this.keys.crack)).setDepth(BURROW.depth.back);
    const gk = this.keys.crack + ENEMY_GLOW.suffix;
    if (this.scene.textures.exists(gk)) {
      this.crackGlow = this.scene.add.image(snap(x), snap(y), gk, 0).setOrigin(...this.origin(gk)).setScale(this.scale(gk)).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
    }
  }

  /** 破土：洞炸开，往外抛土块碎石、一圈尘土，天花板掉一大波 */
  open(x: number, y: number): void {
    this.hole = this.holeAt(x, y);
    this.t = 0;
    this.opened = true;
    this.crack?.destroy();
    this.crackGlow?.destroy();
    this.crack = this.crackGlow = null;
    const K = this.keys;
    this.back = this.scene.add.image(snap(x), snap(y), K.back).setOrigin(...this.origin(K.back)).setScale(this.scale(K.back)).setDepth(BURROW.depth.back);
    this.front = this.scene.add.image(snap(x), snap(y), K.front).setOrigin(...this.origin(K.front)).setScale(this.scale(K.front)).setDepth(BURROW.depth.front);
    this.throw(BURROW.erupt.n, BURROW.erupt);
    this.scene.feel.dustRing(x, y, this.hole.rx, this.hole.ry, BURROW.dust.burst, BURROW.dust.color);
    this.burstLeft = BURROW.fall.burst;
  }

  /** 蛇头 / 一节身体出洞的那一下：洞口再喷一小把土 */
  spray(): void {
    if (!this.hole) return;
    this.throw(BURROW.segSpray.n, BURROW.segSpray);
    this.scene.feel.dustRing(this.hole.x, this.hole.y, this.hole.rx * 0.8, this.hole.ry * 0.8, BURROW.dust.seg, BURROW.dust.color);
  }

  /** 整条蛇都出来了：洞口不再掉渣，洞留在场上 */
  settle(): void {
    this.settled = true;
  }

  /** 这张图贴地的那一点在锚点下面多远（屏幕像素）：蛇的图锚点在球心，球底在下面一个半径 */
  contact(sp: Spr | Img): number {
    const fr = sp.frame;
    return (frameFeet(fr) - fr.height * sp.originY) * (Math.abs(sp.scaleY) || 1);
  }

  /**
   * 还沉在洞里的蛇头 / 体节：往下挪 sink、被地面挡住的那一截裁掉、排到前洞沿下面（前洞沿的石板盖在它上面）。
   * 裁到哪条线由 rules/burrow.ts 的 cutLine 定：埋在地下的藏起来，但还在洞口里时，地下那一截能从洞口看到、一直到洞口前沿。
   * inPit = 贴地的那一点还在洞口里面：排在前洞沿下面；已经翻过洞沿的（还埋着最后一点点）站在洞沿的石头前面，
   * 用正常的前后顺序 depth——不然往镜头方向出洞时，球的下半截一直被洞沿的石头盖着，升完那一下才突然翻到前面来。
   * sink = 0（升到地面了）就恢复原样、用正常的前后顺序 depth。返回图里还露出来几行（-1 = 没裁），发光件照着裁
   */
  rise(sp: Spr | Img, x: number, y: number, sink: number, depth: number, inPit = true): number {
    if (sink <= 0 || !this.hole) {
      if (sp.isCropped) sp.setCrop();
      sp.setPosition(snap(x), snap(y)).setDepth(depth);
      return -1;
    }
    const sy = snap(y + sink);
    sp.setPosition(snap(x), sy).setDepth(inPit ? BURROW.depth.sunk : depth);
    const fr = sp.frame;
    const k = Math.abs(sp.scaleY) || 1;
    const line = cutLine(x, y + this.contact(sp), sink, this.hole, BURROW.rise.band);
    const top = sy - fr.height * k * sp.originY;
    const rows = Math.max(0, Math.min(fr.height, Math.round((line - top) / k)));
    sp.setCrop(0, 0, fr.width, rows);
    return rows;
  }

  /** 发光件照着本体裁（rows 是 rise 返回的） */
  cropGlow(glow: Img | null | undefined, rows: number): void {
    if (!glow) return;
    if (rows < 0) {
      if (glow.isCropped) glow.setCrop();
    } else glow.setCrop(0, 0, glow.frame.width, rows);
  }

  /** 每帧（世界时间）：天花板掉东西、洞口掉渣、碎块往下落 */
  update(dt: number): void {
    if (this.t !== null) {
      this.t += dt;
      const F = BURROW.fall;
      // 裂纹：从定下来到破土，一帧帧裂开
      if (this.crack) {
        this.lockT += dt;
        const n = this.scene.textures.get(this.keys.crack).frameTotal - 1;
        const f = Math.min(n - 1, Math.floor((this.lockT / this.lockLen) * n));
        this.crack.setFrame(f);
        this.crackGlow?.setFrame(f);
      }
      this.fallAcc += fallRate(this.t, this.rumbleSec, F) * dt;
      if (this.burstLeft > 0) {
        const k = Math.min(this.burstLeft, (F.burst / F.burstSpreadSec) * dt);
        this.burstLeft -= k;
        this.fallAcc += k;
      }
      while (this.fallAcc >= 1) {
        this.fallAcc -= 1;
        this.dropFromCeiling();
      }
      // 蛇还在往外游：洞口不停地掉渣
      if (this.rising && this.hole) {
        this.crumbleT -= dt;
        if (this.crumbleT <= 0) {
          this.crumbleT = BURROW.crumble.everySec;
          this.throw(BURROW.crumble.n, BURROW.crumble);
        }
      }
      if (this.settled && this.t > F.fadeSec && this.burstLeft <= 0) this.t = null;
    }
    if (this.chunks.length > 0) {
      stepChunks(this.chunks, dt, BURROW.chunk, this.rand, (c, first) => {
        // 砖石第一次砸到地上：冒一小团尘（占每帧的粒子预算，砸得多的时候自己会少）
        if (first && !c.dust) this.scene.feel.chargeDust(c.x, c.y, Math.PI / 2, 2);
      });
    }
    this.draw();
  }

  /** 洞口的光：地面裂开到蛇出完，洞里透毒绿光 */
  lights(add: (x: number, y: number, r: number, color: number, intensity: number) => void): void {
    if (!this.hole || this.t === null || this.settled) return;
    const L = BURROW.light;
    const k = this.opened ? 1 : Math.min(1, this.lockT / this.lockLen);
    add(this.hole.x, this.hole.y, L.radius, L.color, L.intensity * k);
  }

  private clearHole(): void {
    this.back?.destroy();
    this.front?.destroy();
    this.crack?.destroy();
    this.crackGlow?.destroy();
    this.back = this.front = this.crack = this.crackGlow = null;
    this.hole = null;
  }

  private throw(n: number, E: EruptSpec): void {
    if (!this.hole) return;
    const room = BURROW.chunk.max - this.chunks.length;
    if (room <= 0) return;
    for (const c of erupt(this.rand, this.hole, Math.min(n, room), E, this.debrisFrames * 2)) this.chunks.push(c);
  }

  private dropFromCeiling(): void {
    if (this.chunks.length >= BURROW.chunk.max) return;
    const F = BURROW.fall;
    const v = this.scene.cameras.main.worldView;
    const x = v.x - F.margin + (v.width + F.margin * 2) * this.rand();
    const y = v.y + (v.height + F.margin) * this.rand();
    if (!this.inArena(x, y)) return;
    // 从画面上沿以外开始掉
    const z = y - v.y + F.above[0] + (F.above[1] - F.above[0]) * this.rand();
    this.chunks.push(ceilingChunk(this.rand, x, y, z, F.dustFrac, this.debrisFrames * 2));
  }

  /** 画：土渣（一小串细灰）和影子画进两张图层；砖石土块用一池子图片，每帧按顺序摆 */
  private draw(): void {
    const g = this.g;
    const sg = this.sg;
    g.clear();
    sg.clear();
    const S = PIXEL.scale;
    const C = BURROW.chunk;
    const SH = BURROW.shadow;
    const DG = BURROW.dustGrain;
    const key = this.keys.debris;
    const scale = this.scale(key);
    let used = 0;
    for (const c of this.chunks) {
      if (c.dust) {
        // 一小串细灰：上下排几粒，一粒 1 个美术像素
        const n = DG.trail[0] + (c.frame % (DG.trail[1] - DG.trail[0] + 1));
        g.fillStyle(DG.colors[c.frame % DG.colors.length], 1);
        for (let i = 0; i < n; i++) g.fillRect(snap(c.x + ((c.frame * 7 + i * 3) % 3) * S - S), snap(c.y - c.z - i * DG.gap), S, S);
        continue;
      }
      // 影子：离地近了才有，越近越深
      if (c.z > 0 && c.z < SH.from) {
        const a = SH.alpha * (1 - c.z / SH.from);
        sg.fillStyle(0x000000, a).fillRect(snap(c.x - 3 * S), snap(c.y - S), 6 * S, 2 * S);
      }
      let im = this.pool[used];
      if (!im) {
        im = this.scene.add.image(0, 0, key, 0).setOrigin(0.5, 0.8).setScale(scale);
        this.pool.push(im);
      }
      used++;
      const f = c.frame % this.debrisFrames;
      const resting = c.rest >= 0;
      const alpha = resting && c.rest < C.fadeSec ? Math.ceil((c.rest / C.fadeSec) * 3) / 3 : 1;
      im.setFrame(f).setFlipX(c.frame >= this.debrisFrames).setPosition(snap(c.x), snap(c.y - c.z)).setAlpha(alpha).setVisible(true)
        .setDepth(resting ? DEPTH.onGround : ysort(c.y) + 0.0015);
    }
    for (let i = used; i < this.pool.length; i++) this.pool[i].setVisible(false);
  }

  private scale(key: string): number {
    return ART.get(key) ? displayScale(this.scene, key) : PIXEL.scale;
  }

  private origin(key: string): [number, number] {
    return ART.get(key) ? originOf(key) : [0.5, 0.5];
  }

  /** 洞口在世界上的椭圆：有图按 manifest 的 ground（图里的像素）换算，没有按 BURROW.hole */
  private holeAt(x: number, y: number): Hole {
    const g = ART.get(BURROW.art.back)?.ground;
    if (g && this.scene.textures.exists(BURROW.art.back)) {
      const k = this.scale(BURROW.art.back);
      return { x, y, rx: g[2] * k, ry: g[3] * k };
    }
    return { x, y, rx: BURROW.hole.rx, ry: BURROW.hole.ry };
  }

  // ———————————————————————— 占位图（美术的图没到之前） ————————————————————————

  /** 四张图各用哪张贴图：有美术的用美术的，没有就画一张占位的（只画一次，贴图跟着游戏走） */
  private ensureTextures(): { back: string; front: string; crack: string; debris: string } {
    const T = this.scene.textures;
    const A = BURROW.art;
    const P = BURROW.placeholder;
    const S = PIXEL.scale;
    const rx = Math.round(BURROW.hole.rx / S);
    const ry = Math.round(BURROW.hole.ry / S);
    const pad = 14;
    const W = rx * 2 + pad * 2;
    const H = ry * 2 + pad * 2;
    const cx = W / 2;
    const cy = H / 2;
    const hex = (c: number): string => `#${c.toString(16).padStart(6, '0')}`;
    // 固定种子的小随机数：每次画出来一样
    let seed = 20261129;
    const rnd = (): number => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };
    const canvas = (key: string, w: number, h: number, paint: (c: CanvasRenderingContext2D) => void): string => {
      if (T.exists(key)) return key;
      const tex = T.createCanvas(key, w, h)!;
      paint(tex.getContext());
      tex.refresh();
      tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
      return key;
    };
    const inside = (x: number, y: number, k = 1): boolean => ((x - cx) / (rx * k)) ** 2 + ((y - cy) / (ry * k)) ** 2 <= 1;
    const block = (c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, tone: number): void => {
      c.fillStyle = '#000000';
      c.fillRect(x - 1, y - 1, w + 2, h + 2);
      c.fillStyle = hex(P.stone[Math.min(2, tone + 1)]);
      c.fillRect(x, y, w, h);
      c.fillStyle = hex(P.stone[tone]);
      c.fillRect(x, y, w, Math.max(1, Math.floor(h / 2)));
    };

    const back = T.exists(A.back) ? A.back : canvas('burrow_ph_back', W, H, (c) => {
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          if (!inside(x + 0.5, y + 0.5, 1.04)) continue;
          // 外面一圈黑边；里面是洞，靠后（上）那一侧露出两层内壁
          let col = '#000000';
          if (inside(x + 0.5, y + 0.5)) {
            const wall = y - cy + ry;
            col = hex(inside(x + 0.5, y + 0.5 - 7) ? (inside(x + 0.5, y + 0.5 - 14) ? P.pit : P.wall[1]) : P.wall[0]);
            if (wall < 0) col = hex(P.pit);
          }
          c.fillStyle = col;
          c.fillRect(x, y, 1, 1);
        }
      }
      // 靠后那半圈洞沿：几块翻起来的石板
      for (let i = 0; i < 9; i++) {
        const a = Math.PI + (Math.PI * (i + 0.5 + (rnd() - 0.5) * 0.5)) / 9;
        const w = 5 + Math.floor(rnd() * 6);
        const h = 3 + Math.floor(rnd() * 3);
        block(c, Math.round(cx + Math.cos(a) * (rx + 1) - w / 2), Math.round(cy + Math.sin(a) * (ry + 1) - h), w, h, Math.floor(rnd() * 2));
      }
    });

    const front = T.exists(A.front) ? A.front : canvas('burrow_ph_front', W, H, (c) => {
      // 靠镜头那半圈洞沿：一排翻起来的石板、碎砖，比洞口下沿高出一截（挡住刚出洞的蛇的下半截）
      for (let i = 0; i < 15; i++) {
        const a = (Math.PI * (i + 0.5 + (rnd() - 0.5) * 0.6)) / 15;
        const w = 6 + Math.floor(rnd() * 8);
        const h = 5 + Math.floor(rnd() * 6);
        block(c, Math.round(cx + Math.cos(a) * (rx + 1) - w / 2), Math.round(cy + Math.sin(a) * (ry + 2) - h + 3), w, h, Math.floor(rnd() * 2));
      }
    });

    let crack: string = A.crack;
    if (!T.exists(A.crack)) {
      crack = 'burrow_ph_crack';
      if (!T.exists(crack)) {
        const frames = 4;
        const tex = T.createCanvas(crack, W * frames, H)!;
        const c = tex.getContext();
        // 八道裂纹从中心往外爬，一帧比一帧长；最后一帧到洞口那么大
        const rays = Array.from({ length: 8 }, (_, i) => ({ a: (i / 8) * Math.PI * 2 + (rnd() - 0.5) * 0.5, jig: Array.from({ length: 40 }, () => rnd() - 0.5) }));
        for (let f = 0; f < frames; f++) {
          const reach = [0.3, 0.55, 0.8, 1][f];
          for (const r of rays) {
            let px = cx;
            let py = cy;
            const steps = Math.round(rx * reach);
            for (let s = 0; s < steps; s++) {
              const a = r.a + r.jig[s % r.jig.length] * 1.4;
              px += Math.cos(a);
              py += Math.sin(a) * (ry / rx);
              c.fillStyle = hex(P.crack);
              c.fillRect(f * W + Math.round(px), Math.round(py), 2, 1);
              if (s % 9 === 4) {
                c.fillStyle = hex(P.glow);
                c.fillRect(f * W + Math.round(px), Math.round(py), 1, 1);
              }
            }
          }
        }
        tex.refresh();
        tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
        for (let f = 0; f < frames; f++) tex.add(f, 0, f * W, 0, W, H);
      }
    }

    let debris: string = A.debris;
    if (!T.exists(A.debris)) {
      debris = 'burrow_ph_debris';
      if (!T.exists(debris)) {
        const n = 8;
        const cell = 12;
        const tex = T.createCanvas(debris, cell * n, cell)!;
        const c = tex.getContext();
        for (let i = 0; i < n; i++) {
          const w = 3 + Math.floor(rnd() * 6);
          const h = 3 + Math.floor(rnd() * 5);
          block(c, i * cell + Math.floor((cell - w) / 2), Math.floor((cell - h) / 2) + 1, w, h, i % 2);
        }
        tex.refresh();
        tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
        for (let i = 0; i < n; i++) tex.add(i, 0, i * cell, 0, cell, cell);
      }
    }
    return { back, front, crack, debris };
  }
}

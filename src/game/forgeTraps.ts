import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import { makeFogNoise } from '../rules/fogFluid';
import type { FloorSocket } from '../rules/forgeSocket';
import { Rng } from '../rules/rng';
import { cloudDone, cloudReach, cloudRelax, stampCloud, type SteamCloud } from '../rules/steamCloud';
import { ART, displayScale, originOf } from './assets';
import type { ForgeFabs } from './forgeFabs';
import type { ForgeLevel } from './forgeLevel';
import type { ForgeSockets } from './forgeSockets';
import { ForgeSteamVeil } from './forgeSteamVeil';
import type { FogSource } from './fluidFog';
import { snap } from './lighting';
import type { Enemy, GameScene } from './scenes/GameScene';

/**
 * 蒸汽陷阱的图：正式图（美术会话 2026-11-29）forge_px_trap（站着）/ _charge（蓄压，循环）/ _spray（喷，播一遍）/ _broken（打坏），同画布、锚点底边中点。
 * 怪的图按规矩是 enemy_steam_trap：没有正式图时就是这里画的占位，有正式图时刷出来马上换成 forge_px_trap 那一套
 */
const TRAP_TEX = 'enemy_steam_trap';
/** 蒸汽里机关那团光晕的图（代码画的：白色、三档网点，画的时候染色） */
const HALO_TEX = 'forge_trap_halo';
const ART_TEX = 'forge_px_trap';

interface Trap {
  x: number;
  y: number;
  socket: FloorSocket;
  state: 'rising' | 'up' | 'windup' | 'spray' | 'hold' | 'closing';
  /** 这一段还剩多久（秒） */
  t: number;
  e: Enemy | null;
  /** 它喷出来的那团蒸汽（喷了才有） */
  cloud: SteamCloud | null;
}

/** 蒸汽团的噪声（边的起伏）：一张 128 格见方的可平铺噪声 */
const CLOUD_NOISE = 128;

/**
 * 第二关的蒸汽陷阱（2026-11-29 Jacky 定：「蒸汽机关全部重做，用从地面上升起来那种机关的形式」「地板突然打开，从中间升起蒸汽机关，
 * 蒸汽机关向四周喷射大量的浓雾……这个浓雾不是一开始就有的，而是从机关中喷出来的」；数「可以，按这组数做」，在 FORGE.trap）：
 * 圆池浇满后 firstSec 秒开始，在骑士附近的空地上从地下井口升起一台矮胖的蒸汽锅（同时最多 max 台）→ 等一会儿 → 憋气（锅身抖、冒小股气）
 * → 一圈往四周喷浓雾（第一关的流体雾，只挡视线、不掉血）→ 缩回地下，过一阵在别处再升。能打坏：漏一小股气、沉回去。BOSS 战不升新的
 */
export class ForgeTraps {
  private readonly traps: Trap[] = [];
  /** 离下一台还有多久 */
  private wait: number = FORGE.trap.firstSec;
  private t = 0;
  /** 场上的蒸汽团（机关缩回去、打坏以后还在，散完才拿掉）和它们在流体雾里的源：src = 整团，nozzle = 喷嘴周围一直快补的那一小圈 */
  private readonly clouds: { c: SteamCloud; src: FogSource; nozzle: FogSource }[] = [];
  private readonly noise = makeFogNoise(CLOUD_NOISE, new Rng(4242));
  /** 骑士进了蒸汽，屏幕上那层（有流体雾才建） */
  private veil: ForgeSteamVeil | null = null;
  /** 蒸汽里机关的光晕（每台一张，按需要建） */
  private readonly halos: Phaser.GameObjects.Image[] = [];

  constructor(
    private readonly g: GameScene,
    private readonly f: ForgeLevel,
    private readonly sockets: ForgeSockets,
    private readonly fabs: ForgeFabs,
  ) {
    if (f.pool) this.makePlaceholder();
  }

  /** 井口里升起来 / 沉下去时那张图：有正式图用正式图 */
  private get loadKey(): string {
    return this.g.textures.exists(ART_TEX) ? ART_TEX : TRAP_TEX;
  }

  /** 一段逐帧的帧数、每秒几帧（manifest 里写的） */
  private sheet(id: string): { n: number; fps: number } {
    const a = ART.get(id) as { frames?: number; fps?: number } | undefined;
    return { n: a?.frames ?? 1, fps: a?.fps ?? 10 };
  }

  /** 占位（美术像素 64×56）：矮胖的铸铁锅，顶上一圈朝外的喷嘴，正面一个压力表，1 格黑边 */
  private makePlaceholder(): void {
    const tex = this.g.textures;
    if (tex.exists(TRAP_TEX)) return;
    const W = 64;
    const H = 56;
    const c = tex.createCanvas(TRAP_TEX, W, H);
    if (!c) return;
    const ctx = c.getContext();
    const img = ctx.createImageData(W, H);
    const put = (x: number, y: number, col: number) => {
      if (x < 0 || y < 0 || x >= W || y >= H) return;
      const o = (y * W + x) * 4;
      img.data[o] = (col >> 16) & 255;
      img.data[o + 1] = (col >> 8) & 255;
      img.data[o + 2] = col & 255;
      img.data[o + 3] = 255;
    };
    const cx = 32;
    for (let y = 1; y < H - 1; y++) {
      for (let x = 1; x < W - 1; x++) {
        const dx = (x + 0.5 - cx) / 28;
        if (Math.abs(dx) > 1) continue;
        const rim = Math.sqrt(1 - dx * dx);
        const top = 18 - rim * 10;
        const bot = 44 + rim * 9;
        if (y < top || y > bot) continue;
        const onTop = y < 18 + rim * 10;
        let col = onTop ? 0x5a6170 : dx < -0.5 ? 0x262933 : 0x34373f;
        if (onTop && Math.abs(dx) < 0.4 && y > 12 && y < 24) col = 0x3c4150;
        if (!onTop && Math.abs(y - 30) < 2) col = 0x97773a;
        put(x, y, col);
      }
    }
    // 一圈喷嘴
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2;
      const x = Math.round(cx + Math.cos(a) * 22);
      const y = Math.round(18 + Math.sin(a) * 8);
      for (let k = -2; k <= 2; k++) for (let j = -2; j <= 1; j++) put(x + k, y + j, 0x8c94a2);
    }
    // 压力表
    for (let y = 33; y <= 41; y++) for (let x = 27; x <= 37; x++) if ((x - 32) ** 2 + (y - 37) ** 2 <= 20) put(x, y, (x - 32) ** 2 + (y - 37) ** 2 <= 9 ? 0xd6d8d2 : 0x97773a);
    put(32, 37, 0xc8481a);
    put(33, 36, 0xc8481a);
    // 黑边
    const a = img.data;
    const solid = (x: number, y: number) => x >= 0 && y >= 0 && x < W && y < H && a[(y * W + x) * 4 + 3] > 0;
    const edge: [number, number][] = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (!solid(x, y) && (solid(x - 1, y) || solid(x + 1, y) || solid(x, y - 1) || solid(x, y + 1))) edge.push([x, y]);
    for (const [x, y] of edge) put(x, y, 0x000000);
    ctx.putImageData(img, 0, 0);
    c.refresh();
    c.setFilter(Phaser.Textures.FilterMode.NEAREST);
  }

  /** 每帧（场景动过以后） */
  update(dt: number): void {
    if (!this.f.pool) return;
    this.t += dt;
    const T = FORGE.trap;
    const ready = (this.f.pour?.poolFill ?? 1) >= 1;
    if (ready) {
      this.wait -= dt;
      const live = this.traps.filter((q) => q.state !== 'closing').length;
      if (this.wait <= 0 && live < T.max && !this.f.calm && !this.g.bossSpawned) {
        if (this.raise()) this.wait = T.again[0] + this.g.rng.next() * (T.again[1] - T.again[0]);
        else this.wait = 1;
      }
    }
    for (let i = this.traps.length - 1; i >= 0; i--) {
      const q = this.traps[i];
      const z = this.f.shape.zoneAt(q.x, q.y);
      const sinking = !!z && this.f.floors.phase(z.id) !== 'up';
      if (q.state === 'rising') {
        if (sinking) this.close(q);
        else if (q.socket.phase === 'up') this.stand(q);
        continue;
      }
      if (q.state === 'closing') {
        if (q.socket.phase === 'closed') {
          this.sockets.remove(q.socket);
          this.traps.splice(i, 1);
        }
        continue;
      }
      this.work(q, dt);
    }
    this.updateClouds(dt);
  }

  /** 喷：在机关脚下生一团蒸汽（钉在世界上，往外长） */
  private startCloud(q: Trap, x: number, y: number): void {
    const fog = this.g.atmosphere.fluid;
    if (!fog || q.cloud) return;
    const C = FORGE.trap.cloud;
    const c: SteamCloud = { x, y, age: 0, fade: null, fadeDur: C.fadeSec, seed: this.g.rng.next() * CLOUD_NOISE };
    const src: FogSource = {
      stamp: (base, w, h, ox, oy, cellPx) => stampCloud(base, w, h, ox, oy, cellPx, c, C, this.noise, CLOUD_NOISE, this.t),
      relax: { x, y, r: 0, rate: C.relax },
    };
    const nozzle: FogSource = { stamp: () => {}, relax: { x, y, r: 0, rate: C.relax } };
    q.cloud = c;
    this.clouds.push({ c, src, nozzle });
    fog.sources.push(src, nozzle);
  }

  /** 这团蒸汽开始散（sec 秒散完；已经在散、剩下的比这短就不管） */
  private fadeCloud(q: Trap, sec: number): void {
    const c = q.cloud;
    if (!c) return;
    if (c.fade === null) {
      c.fade = 0;
      c.fadeDur = sec;
    } else if (c.fadeDur - c.fade > sec) {
      c.fadeDur = c.fade + sec;
    }
  }

  /** 每帧：蒸汽团长大 / 散，散完从雾里拿掉；骑士在蒸汽里就给屏幕盖一层 */
  private updateClouds(dt: number): void {
    const C = FORGE.trap.cloud;
    const fog = this.g.atmosphere.fluid;
    for (let i = this.clouds.length - 1; i >= 0; i--) {
      const { c, src, nozzle } = this.clouds[i];
      c.age += dt;
      if (c.fade !== null) c.fade += dt;
      // 长满一会儿以后整团慢慢补（被推开的地方像第一关的雾那样流回来），喷嘴周围一直快补
      const R = cloudRelax(c, C);
      const reach = cloudReach(c, C);
      if (src.relax) {
        src.relax.r = reach + 24;
        src.relax.rate = R.rate;
      }
      if (nozzle.relax) {
        nozzle.relax.r = Math.min(C.nozzleR, reach);
        nozzle.relax.rate = R.nozzle;
      }
      if (cloudDone(c, C)) {
        this.clouds.splice(i, 1);
        if (fog) {
          for (const s of [src, nozzle]) {
            const k = fog.sources.indexOf(s);
            if (k >= 0) fog.sources.splice(k, 1);
          }
        }
        for (const q of this.traps) if (q.cloud === c) q.cloud = null;
      }
    }
    if (!fog) return;
    const g = this.g;
    if (!this.veil && this.clouds.length > 0) {
      this.veil = new ForgeSteamVeil(g, fog);
      g.gradeCover(this.veil.image);
    }
    if (!this.veil) return;
    const V = FORGE.steam.veil;
    // 在不在蒸汽里看这团蒸汽本来有多浓（骑士自己推开的那一圈不算，不然一跑起来遮盖就退了）；推开的地方遮盖自己会开（读雾网格）
    const inside = g.intro || g.dying ? 0 : fog.densityNear(g.kx, g.ky, V.sample, true);
    const k = Math.max(0, Math.min(1, (inside - V.enter[0]) / (V.enter[1] - V.enter[0])));
    this.veil.update(dt, k * k * (3 - 2 * k));
  }

  /** 在骑士附近挑一块空地升一台：地板好好的、不压水渠 / 圆池 / 拉杆 / 制造仓 / 别的陷阱，离骑士不太近 */
  private raise(): boolean {
    const T = FORGE.trap;
    const M = FORGE.molten.cell;
    const g = this.g;
    for (let k = 0; k < 30; k++) {
      const a = g.rng.next() * Math.PI * 2;
      const d = T.ring[0] + g.rng.next() * (T.ring[1] - T.ring[0]);
      const x = Math.round((g.kx + Math.cos(a) * d) / M) * M;
      const y = Math.round((g.ky + Math.sin(a) * d) / M) * M;
      if (!this.spotOk(x, y)) continue;
      const socket = this.sockets.add(x, y, this.loadKey);
      if (!socket || !socket.raise()) return false;
      this.traps.push({ x, y, socket, state: 'rising', t: 0, e: null, cloud: null });
      if (g.nearCamera(x, y)) g.sfxOr('sfx_forge_trap_rise', 'sfx_forge_floor_warn', { volume: 0.5 });
      return true;
    }
    return false;
  }

  private spotOk(x: number, y: number): boolean {
    const C = FORGE.trap.clear;
    const f = this.f;
    // 井口 192×128 整个在一块好好的地板上（离边再让开 margin）
    const z = f.shape.zones.find((q) => x - 96 - C.edge > q.x0 && x + 96 + C.edge < q.x1 && y - 64 - C.edge > q.y0 && y + 64 + C.edge < q.y1);
    if (!z || f.floors.phase(z.id) !== 'up') return false;
    if (f.nearPool(x, y, C.pool)) return false;
    if (f.nearTrough(x, y, C.trough)) return false;
    if (f.levers.some((l) => Math.hypot(l.x - x, l.y - y) < C.lever)) return false;
    if (this.fabs.nearSpot(x, y, C.fab)) return false;
    if (this.traps.some((q) => Math.hypot(q.x - x, q.y - y) < C.trap)) return false;
    return Math.hypot(this.g.kx - x, this.g.ky - y) > FORGE.trap.ring[0] * 0.8;
  }

  /** 升到头：换成一只能挨打的怪站在同一个地方 */
  private stand(q: Trap): void {
    const p = this.sockets.standPoint(q.socket);
    if (!p) {
      this.close(q);
      return;
    }
    const e = this.g.spawnEnemy('steam_trap', false, snap(p.x), snap(p.y));
    e.sprite.anims.stop();
    if (this.g.textures.exists(ART_TEX)) this.dress(e, ART_TEX, 0);
    else {
      e.baseScale = PIXEL.scale;
      e.sprite.setScale(PIXEL.scale).setOrigin(0.5, 1);
    }
    q.e = e;
    q.state = 'up';
    q.t = FORGE.trap.waitSec;
    this.sockets.hideLoad(q.socket, true);
  }

  /** 换成正式图的某一段某一帧（锚点、放大按 manifest） */
  private dress(e: Enemy, key: string, frame: number): void {
    if (!this.g.textures.exists(key)) return;
    if (e.sprite.texture.key !== key) e.sprite.setTexture(key, frame).setOrigin(...originOf(key));
    else e.sprite.setFrame(frame);
    e.baseTex = key;
    e.baseScale = displayScale(this.g, key);
    e.sprite.setScale(e.baseScale);
  }

  /** 光晕的图：一圈圈往外淡的三档，档和档之间 4×4 网点（美术像素，半径 FORGE.trap.halo.r） */
  private makeHalo(): void {
    const tex = this.g.textures;
    if (tex.exists(HALO_TEX)) return;
    const R = FORGE.trap.halo.r;
    const W = R * 2;
    const c = tex.createCanvas(HALO_TEX, W, W);
    if (!c) return;
    const ctx = c.getContext();
    const img = ctx.createImageData(W, W);
    const bayer = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
    for (let y = 0; y < W; y++) {
      for (let x = 0; x < W; x++) {
        const d = Math.hypot(x + 0.5 - R, y + 0.5 - R) / R;
        if (d >= 1) continue;
        const v = (1 - d) * 3 + (bayer[(y % 4) * 4 + (x % 4)] / 16 - 0.5) * 0.9;
        const band = Math.max(0, Math.min(3, Math.floor(v)));
        if (band <= 0) continue;
        const o = (y * W + x) * 4;
        img.data[o] = img.data[o + 1] = img.data[o + 2] = 255;
        img.data[o + 3] = [0, 90, 170, 255][band];
      }
    }
    ctx.putImageData(img, 0, 0);
    c.refresh();
    c.setFilter(Phaser.Textures.FilterMode.NEAREST);
  }

  /** 蒸汽里的机关光晕：画在蒸汽和屏幕那层上面，机关周围蒸汽越浓越亮，憋气时最亮、跳得快 */
  private renderHalos(): void {
    const fog = this.g.atmosphere.fluid;
    const H = FORGE.trap.halo;
    const L = FORGE.trap.light;
    let n = 0;
    if (fog) {
      for (const q of this.traps) {
        const e = q.e;
        if (!e || !e.active) continue;
        const k = Math.min(1, fog.densityNear(e.x, e.y, H.sample) / H.full);
        if (k <= 0.02) continue;
        if (!this.g.textures.exists(HALO_TEX)) this.makeHalo();
        let img = this.halos[n];
        if (!img) {
          img = this.g.add.image(0, 0, HALO_TEX).setScale(PIXEL.scale).setBlendMode(Phaser.BlendModes.ADD).setDepth(FORGE.steam.veil.depth + 0.01);
          this.halos.push(img);
        }
        const windup = q.state === 'windup';
        const fl = 1 - L.flicker + L.flicker * Math.sin(this.t * (windup ? 23 : 9) + q.x * 0.01);
        img.setVisible(true).setPosition(snap(e.x), snap(e.y - L.y)).setTint(H.color).setAlpha(k * fl * (windup ? H.windupAlpha : H.alpha));
        n++;
      }
    }
    for (let i = n; i < this.halos.length; i++) this.halos[i].setVisible(false);
  }

  /** 每帧（GameScene 画完怪以后）：按在干什么换帧（站着 / 蓄压循环 / 喷那段），不跟着骑士左右翻 */
  render(): void {
    // 屏幕上那层按镜头、骑士、雾网格这一帧最后的位置摆（关卡 update 在镜头和雾之前跑）
    this.veil?.render(this.g.kx, this.g.ky - 40);
    this.renderHalos();
    if (!this.g.textures.exists(ART_TEX)) return;
    const T = FORGE.trap;
    for (const q of this.traps) {
      const e = q.e;
      if (!e || !e.active) continue;
      if (q.state === 'windup') {
        const C = this.sheet('forge_px_trap_charge');
        this.dress(e, 'forge_px_trap_charge', Math.floor((T.windupSec - q.t) * C.fps) % C.n);
      } else if (q.state === 'spray') {
        const S = this.sheet('forge_px_trap_spray');
        this.dress(e, 'forge_px_trap_spray', Math.min(S.n - 1, Math.floor((T.sprayDur - q.t) * S.fps)));
      } else this.dress(e, ART_TEX, 0);
      e.sprite.setFlipX(false);
    }
  }

  /** 立着：等 → 憋气（抖、冒小股气）→ 喷 → 喷完停一会儿 → 缩回去 */
  private work(q: Trap, dt: number): void {
    const T = FORGE.trap;
    const e = q.e;
    if (!e || !e.active) return;
    const p = this.sockets.standPoint(q.socket);
    const fog = this.g.atmosphere.fluid;
    q.t -= dt;
    let jx = 0;
    if (q.state === 'windup') {
      // 憋气：锅身左右抖（越到最后越凶）、喷嘴缝里冒小股气
      const k = 1 - q.t / T.windupSec;
      jx = (Math.floor(this.t * 30) % 2 === 0 ? 1 : -1) * Math.round(1 + k) * PIXEL.scale;
      if (fog && Math.floor(this.t * 6) !== Math.floor((this.t - dt) * 6)) fog.emit(e.x + (this.g.rng.next() - 0.5) * 60, e.y - T.nozzleY, 20, T.puff.amount, T.puff.speed);
    } else if (q.state === 'spray') {
      // 喷：从喷嘴那一圈往四周喷浓雾（正式图喷那段第 sprayFrom 帧起），喷的时候锅身往下一顿
      const S = this.sheet('forge_px_trap_spray');
      const started = !this.g.textures.exists(ART_TEX) || (T.sprayDur - q.t) * S.fps >= T.sprayFrom;
      if (fog && started) {
        // 往外冲的那股气在地上、机关脚边（蒸汽有高度了，从地上往上盖到喷嘴那么高）；蒸汽团从这一刻开始长
        fog.emit(e.x, e.y, T.spray.radius, T.spray.amount * dt, T.spray.speed);
        this.startCloud(q, e.x, e.y);
      }
    }
    if (p) {
      e.x = snap(p.x) + jx;
      e.y = snap(p.y) + (q.state === 'spray' ? PIXEL.scale : 0);
    }
    e.kvx = e.kvy = 0;
    e.shove = null;
    if (q.t > 0) return;
    if (q.state === 'up') {
      q.state = 'windup';
      q.t = T.windupSec;
      if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_steam_hiss', 'sfx_cooldown', { volume: 0.5 });
    } else if (q.state === 'windup') {
      q.state = 'spray';
      q.t = T.sprayDur;
      if (this.g.nearCamera(e.x, e.y)) {
        this.g.sfxOr('sfx_forge_steam_burst', 'sfx_cooldown', { volume: 0.8 });
        this.g.feel.trauma(0.12);
      }
    } else if (q.state === 'spray') {
      q.state = 'hold';
      q.t = T.holdSec;
    } else if (q.state === 'hold') {
      // 缩回去：怪悄悄拿掉，井口里那张图跟着降下去
      e.active = false;
      e.sprite.setVisible(false).setActive(false);
      q.e = null;
      this.fadeCloud(q, FORGE.trap.cloud.fadeSec);
      this.sockets.setLoad(q.socket, this.loadKey, 0);
      this.sockets.hideLoad(q.socket, false);
      q.state = 'closing';
      if (!q.socket.lower()) this.sockets.hideLoad(q.socket, true);
    }
  }

  /** 收回去（地板要沉了、没法站）：井口里不画东西，盖板合上 */
  private close(q: Trap): void {
    q.e = null;
    this.fadeCloud(q, FORGE.trap.cloud.fadeSec);
    q.state = 'closing';
    this.sockets.hideLoad(q.socket, true);
    if (!q.socket.lower() && q.socket.phase !== 'closed') {
      q.socket.phase = 'closing';
      q.socket.t = 0;
    }
  }

  /** 一只怪倒了：是蒸汽陷阱就漏一小股气、沉回去。返回是不是蒸汽陷阱 */
  killed(e: Enemy): boolean {
    const q = this.traps.find((t) => t.e === e);
    if (!q) return false;
    // 打坏机关 = 解掉这团蒸汽：很快散掉
    this.fadeCloud(q, FORGE.trap.cloud.brokenFadeSec);
    const fog = this.g.atmosphere.fluid;
    if (fog) fog.emit(e.x, e.y - FORGE.trap.nozzleY, 30, FORGE.trap.puff.amount * 3, FORGE.trap.puff.speed);
    this.g.feel.burst(e.x, e.y - 30, 12, [0xd6d8d2, 0x8c94a2, 0x3c4150]);
    if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_trap_break', 'sfx_forge_steam_hiss', { volume: 0.7 });
    // 有打坏的图：喷嘴歪断的那台跟着沉回井里；没有就直接合上
    if (this.g.textures.exists('forge_px_trap_broken')) {
      q.e = null;
      q.state = 'closing';
      this.sockets.setLoad(q.socket, 'forge_px_trap_broken', 0);
      this.sockets.hideLoad(q.socket, false);
      if (!q.socket.lower()) this.close(q);
    } else this.close(q);
    return true;
  }

  /** 立着的机关锅膛里的火光（FORGE.trap.light）：隔着蒸汽也看得到亮处在哪 */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    const L = FORGE.trap.light;
    for (const q of this.traps) {
      const e = q.e;
      if (!e || !e.active) continue;
      const hot = q.state === 'windup' ? L.windupK : L.k;
      const fl = 1 - L.flicker + L.flicker * Math.sin(this.t * (q.state === 'windup' ? 23 : 9) + q.x * 0.01);
      add(e.x, e.y - L.y, L.radius, L.color, hot * fl);
    }
  }

  /** 场上有陷阱的地方（铁柱别砸在上面） */
  near(x: number, y: number, pad: number): boolean {
    return this.traps.some((q) => Math.hypot(q.x - x, q.y - y) < pad);
  }
}

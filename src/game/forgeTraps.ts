import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import type { FloorSocket } from '../rules/forgeSocket';
import { ART, displayScale, originOf } from './assets';
import type { ForgeFabs } from './forgeFabs';
import type { ForgeLevel } from './forgeLevel';
import type { ForgeSockets } from './forgeSockets';
import { snap } from './lighting';
import type { Enemy, GameScene } from './scenes/GameScene';

/**
 * 蒸汽陷阱的图：正式图（美术会话 2026-11-29）forge_px_trap（站着）/ _charge（蓄压，循环）/ _spray（喷，播一遍）/ _broken（打坏），同画布、锚点底边中点。
 * 怪的图按规矩是 enemy_steam_trap：没有正式图时就是这里画的占位，有正式图时刷出来马上换成 forge_px_trap 那一套
 */
const TRAP_TEX = 'enemy_steam_trap';
const ART_TEX = 'forge_px_trap';

interface Trap {
  x: number;
  y: number;
  socket: FloorSocket;
  state: 'rising' | 'up' | 'windup' | 'spray' | 'hold' | 'closing';
  /** 这一段还剩多久（秒） */
  t: number;
  e: Enemy | null;
}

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
      this.traps.push({ x, y, socket, state: 'rising', t: 0, e: null });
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

  /** 每帧（GameScene 画完怪以后）：按在干什么换帧（站着 / 蓄压循环 / 喷那段），不跟着骑士左右翻 */
  render(): void {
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
      if (fog && started) fog.emit(e.x, e.y - T.nozzleY, T.spray.radius, T.spray.amount * dt, T.spray.speed);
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
      this.sockets.setLoad(q.socket, this.loadKey, 0);
      this.sockets.hideLoad(q.socket, false);
      q.state = 'closing';
      if (!q.socket.lower()) this.sockets.hideLoad(q.socket, true);
    }
  }

  /** 收回去（地板要沉了、没法站）：井口里不画东西，盖板合上 */
  private close(q: Trap): void {
    q.e = null;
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

  /** 场上有陷阱的地方（铁柱别砸在上面） */
  near(x: number, y: number, pad: number): boolean {
    return this.traps.some((q) => Math.hypot(q.x - x, q.y - y) < pad);
  }
}

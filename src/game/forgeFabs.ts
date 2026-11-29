import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { FORGE_ENEMY_MOVES } from '../data/forgeEnemies';
import { PIXEL } from '../data/pixel';
import { FabBuild, FabSchedule } from '../rules/forgeFabs';
import type { FloorSocket } from '../rules/forgeSocket';
import { ART, displayScale, originOf } from './assets';
import type { ForgeLevel } from './forgeLevel';
import type { ForgeSockets } from './forgeSockets';
import type { ForgeEnemies } from './levels/forgeEnemies';
import type { AddLight } from './levels/level';
import { snap } from './lighting';
import type { Enemy, GameScene } from './scenes/GameScene';

/** 制造仓、铁人的图（正式图等美术会话；没有就用这里画的占位，编号一样，到了直接换） */
const FAB_TEX = 'enemy_forge_fab';
const IRON_TEX = 'enemy_iron_man';

interface Spot {
  x: number;
  y: number;
  socket: FloorSocket | null;
  state: 'idle' | 'rising' | 'up' | 'closing';
  fab: Enemy | null;
  build: FabBuild | null;
  own: Enemy[];
  /** 刚放了一个铁人出来：门口亮一下（秒） */
  flash: number;
  /** 正在开门放铁人：开了多久（秒；-1 = 没在开）；这一回的铁人放出来了没有 */
  openT: number;
  released: boolean;
  /** 打坏了：炸开那段播了多久（秒；-1 = 没炸）；炸完停在最后一帧一会儿，再沉回井里 */
  burstT: number;
}

/**
 * 第二关的制造仓（2026-11-29 Jacky 定；规则 src/rules/forgeFabs.ts，数在 FORGE.fab 和 FORGE_ENEMIES.forge_fab）：
 * 圆池浇满以后隔一段时间，从一个制造仓的位子（工段里、支渠尽头）的地下井口升起一个铸铁圆柱体；升到头就是一只不会动、能打坏的「怪」，
 * 隔一段时间从正面放一个铁人出来。打坏（或者它在的那块地板沉下去）：炸开，原地淌一摊铁水，井口合上。BOSS 来了不再升新的。
 * 升起来的样子用井口那一套（src/game/forgeSockets.ts）：升的时候是井口里的一张图，升到头换成怪站在同一个地方
 */
export class ForgeFabs {
  private readonly spots: Spot[];
  private readonly schedule = new FabSchedule(FORGE.fab);
  private t = 0;

  constructor(
    private readonly g: GameScene,
    private readonly f: ForgeLevel,
    private readonly sockets: ForgeSockets,
    private readonly mechs: ForgeEnemies,
  ) {
    this.spots = (f.layout.fabSpots ?? []).map(([x, y]) => ({ x: x + f.cx, y: y + f.cy, socket: null, state: 'idle' as const, fab: null, build: null, own: [], flash: 0, openT: -1, released: false, burstT: -1 }));
    if (this.spots.length > 0) this.makePlaceholders();
  }

  /**
   * 占位（美术像素，原样放大 2 倍）：制造仓 = 铸铁圆柱体（顶面一圈、几道铁箍、正面两道发红的窄缝、中间一对门）；
   * 铁人 = 粗笨的方头铸铁人形（暗红裂缝、毒绿眼睛）。都是 1 格黑边。正式图到了（manifest 里有这个编号）就不画
   */
  private makePlaceholders(): void {
    const tex = this.g.textures;
    const draw = (key: string, w: number, h: number, paint: (put: (x: number, y: number, c: number) => void) => void) => {
      if (tex.exists(key)) return;
      const c = tex.createCanvas(key, w, h);
      if (!c) return;
      const ctx = c.getContext();
      const img = ctx.createImageData(w, h);
      const put = (x: number, y: number, col: number) => {
        if (x < 0 || y < 0 || x >= w || y >= h) return;
        const o = (y * w + x) * 4;
        img.data[o] = (col >> 16) & 255;
        img.data[o + 1] = (col >> 8) & 255;
        img.data[o + 2] = col & 255;
        img.data[o + 3] = 255;
      };
      paint(put);
      // 1 格黑边
      const a = img.data;
      const solid = (x: number, y: number) => x >= 0 && y >= 0 && x < w && y < h && a[(y * w + x) * 4 + 3] > 0;
      const edge: [number, number][] = [];
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (!solid(x, y) && (solid(x - 1, y) || solid(x + 1, y) || solid(x, y - 1) || solid(x, y + 1))) edge.push([x, y]);
      for (const [x, y] of edge) put(x, y, 0x000000);
      ctx.putImageData(img, 0, 0);
      c.refresh();
      c.setFilter(Phaser.Textures.FilterMode.NEAREST);
    };
    // 制造仓：74 × 104，顶面是一个扁椭圆（24 行），身子往下
    draw(FAB_TEX, 74, 104, (put) => {
      const cx = 37;
      const R = 34;
      for (let y = 1; y < 103; y++) {
        for (let x = 1; x < 73; x++) {
          const dx = (x + 0.5 - cx) / R;
          const topY = 12 - Math.sqrt(Math.max(0, 1 - dx * dx)) * 11;
          const botY = 92 + Math.sqrt(Math.max(0, 1 - dx * dx)) * 10;
          if (Math.abs(dx) > 1 || y < topY || y > botY) continue;
          const onTop = y < 12 + Math.sqrt(Math.max(0, 1 - dx * dx)) * 11;
          let col = onTop ? 0x3c4150 : dx < -0.55 ? 0x1c1e26 : dx > 0.6 ? 0x262933 : 0x2b2d34;
          if (onTop && Math.abs(dx) < 0.45 && y > 6 && y < 18) col = 0x14151b;
          if (!onTop && (Math.abs(y - 34) < 2 || Math.abs(y - 62) < 2 || Math.abs(y - 86) < 2)) col = 0x4b5160;
          if (!onTop && Math.abs(y - 34) < 1 && Math.round(x) % 8 === 0) col = 0x97773a;
          // 正面两道发红的窄缝、中间一对门
          if (!onTop && y > 40 && y < 58 && (Math.abs(x - 24) < 2 || Math.abs(x - 50) < 2)) col = 0xc8481a;
          if (!onTop && y > 66 && y < 90 && Math.abs(x - cx) < 11) col = Math.abs(x - cx) < 1 ? 0x14151b : 0x34302e;
          put(x, y, col);
        }
      }
    });
    // 铁人：30 × 42
    draw(IRON_TEX, 30, 42, (put) => {
      const fill = (x0: number, y0: number, x1: number, y1: number, col: number) => {
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) put(x, y, col);
      };
      fill(9, 1, 20, 10, 0x3c4150); // 方头
      fill(10, 5, 12, 6, 0x5fd13a);
      fill(17, 5, 19, 6, 0x5fd13a);
      fill(4, 11, 25, 26, 0x2b2d34); // 身子
      fill(1, 12, 5, 28, 0x262933); // 胳膊
      fill(24, 12, 28, 28, 0x262933);
      fill(0, 27, 6, 32, 0x3c4150); // 拳头
      fill(23, 27, 29, 32, 0x3c4150);
      fill(7, 27, 13, 40, 0x262933); // 腿
      fill(16, 27, 22, 40, 0x262933);
      fill(14, 11, 15, 26, 0x4b5160); // 模子的合缝
      for (const [x, y] of [[8, 15], [9, 16], [10, 17], [20, 19], [21, 20], [19, 21]] as const) put(x, y, 0xc8481a); // 裂缝
      fill(4, 18, 25, 18, 0x97773a); // 铁箍
    });
  }

  /** 每帧（场景动过以后）：升新的、升到头换成怪、钉在原地、造铁人；收回去的合上 */
  update(dt: number): void {
    if (this.spots.length === 0) return;
    this.t += dt;
    const pour = this.f.pour;
    const ready = !pour || pour.poolFill >= 1;
    const alive = this.spots.filter((s) => s.state === 'rising' || s.state === 'up').length;
    if (ready && this.schedule.update(dt, alive, !this.g.bossSpawned)) this.raiseOne();
    for (const s of this.spots) {
      s.flash = Math.max(0, s.flash - dt);
      s.own = s.own.filter((e) => e.active && e.kind === 'iron_man');
      if (!s.socket) continue;
      if (s.burstT >= 0) this.bursting(s, dt);
      else if (s.state === 'rising' && s.socket.phase === 'up') this.stand(s);
      else if (s.state === 'up' && s.fab) this.work(s, dt);
      else if (s.state === 'closing' && s.socket.phase === 'closed') s.state = 'idle';
    }
  }

  /** 挑一个能用的位子升一个：没被占、那块地板好好的、离骑士不太近 */
  private raiseOne(): void {
    const F = FORGE.fab;
    const free = this.spots.filter((s) => {
      if (s.state !== 'idle') return false;
      const z = this.f.shape.zoneAt(s.x, s.y);
      if (z && this.f.floors.phase(z.id) !== 'up') return false;
      return Math.hypot(s.x - this.g.kx, s.y - this.g.ky) > F.awayFromKnight;
    });
    if (free.length === 0) return;
    const s = free[Math.floor(this.g.rng.next() * free.length)];
    if (!s.socket) s.socket = this.sockets.add(s.x, s.y, FAB_TEX);
    if (!s.socket) return;
    this.sockets.setLoad(s.socket, FAB_TEX, 0);
    this.sockets.hideLoad(s.socket, false);
    if (!s.socket.raise()) return;
    s.state = 'rising';
    if (this.g.nearCamera(s.x, s.y)) this.g.sfxOr('sfx_forge_fab_rise', 'sfx_forge_floor_warn', { volume: 0.7 });
  }

  /** 升到头：在同一个地方放一只能挨打的怪，井口里那张图不画了；那块地板正在沉就不放、直接收回去 */
  private stand(s: Spot): void {
    const sock = s.socket!;
    const p = this.sockets.standPoint(sock);
    const z = this.f.shape.zoneAt(s.x, s.y);
    if (!p || (z && this.f.floors.phase(z.id) !== 'up')) {
      this.close(s);
      return;
    }
    const e = this.g.spawnEnemy('forge_fab', false, snap(p.x), snap(p.y));
    this.fit(e, FAB_TEX);
    e.sprite.anims.stop();
    s.fab = e;
    s.state = 'up';
    s.build = new FabBuild(FORGE.fab);
    s.openT = -1;
    this.sockets.hideLoad(sock, true);
  }

  /** 占位图不在 manifest 里（游戏按 1 倍画）：按美术像素放大 2 倍、脚底对到站的位置 */
  private fit(e: Enemy, key: string): void {
    if (ART.get(key)) return;
    e.baseScale = PIXEL.scale;
    e.sprite.setScale(PIXEL.scale).setOrigin(0.5, 1);
  }

  /** 井口里那张图的脚底（图底边）到怪的脚底（锚点）差多少：正式图的锚点不在最底下一行，换成怪的时候往上挪这么多，不跳 */
  private footLift(key: string): number {
    const a = ART.get(key) as { frameHeight?: number; height?: number } | undefined;
    if (!a) return 0;
    const h = a.frameHeight ?? a.height ?? 0;
    return Math.round((1 - originOf(key)[1]) * h) * PIXEL.scale;
  }

  /** 立着：钉在原地（不吃击退、不被推）；到点放一个铁人出来 */
  private work(s: Spot, dt: number): void {
    const e = s.fab!;
    const p = this.sockets.standPoint(s.socket!);
    if (p) {
      e.x = snap(p.x);
      e.y = snap(p.y) - this.footLift(FAB_TEX);
    }
    e.kvx = e.kvy = 0;
    e.shove = null;
    // 开门放铁人：门开到 FORGE.fab.releaseFrame 那一帧时铁人走出来，门开完停一会儿再回去接着造
    if (s.openT >= 0) {
      s.openT += dt;
      const O = this.sheet('enemy_forge_fab_open');
      if (!s.released && s.openT * O.fps >= FORGE.fab.releaseFrame) this.release(s, e);
      if (s.openT >= O.n / O.fps + FORGE.fab.openHold) s.openT = -1;
      return;
    }
    if (!s.build!.update(dt, s.own.length)) return;
    s.released = false;
    if (this.g.textures.exists('enemy_forge_fab_open')) {
      s.openT = 0;
      if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_fab_open', 'sfx_forge_lever', { volume: 0.6 });
    } else this.release(s, e);
  }

  /** 铁人从门口走出来（门洞比铁人窄一点：闪一下、冒一股火星遮一下） */
  private release(s: Spot, e: Enemy): void {
    s.released = true;
    const m = this.g.spawnEnemy('iron_man', false, e.x, e.y + FORGE.fab.exitDy);
    this.fit(m, IRON_TEX);
    s.own.push(m);
    s.flash = 0.4;
    this.g.feel.burst(e.x, e.y + FORGE.fab.exitDy - 20, 12, [0xffd27a, 0xf08a2a, 0xc8481a]);
    if (!this.g.textures.exists('enemy_forge_fab_open') && this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_fab_open', 'sfx_forge_lever', { volume: 0.6 });
  }

  /** 一段逐帧的帧数、每秒几帧（manifest 里写的） */
  private sheet(id: string): { n: number; fps: number } {
    const a = ART.get(id) as { frames?: number; fps?: number } | undefined;
    return { n: a?.frames ?? 1, fps: a?.fps ?? 10 };
  }

  /** 炸开那段：在井口里播完（停在最后一帧一会儿），再沉回井里 */
  private bursting(s: Spot, dt: number): void {
    s.burstT += dt;
    const B = this.sheet('enemy_forge_fab_burst');
    if (s.socket) this.sockets.setLoad(s.socket, 'enemy_forge_fab_burst', Math.min(B.n - 1, Math.floor(s.burstT * B.fps)));
    if (s.burstT < B.n / B.fps + FORGE.fab.burstHold) return;
    s.burstT = -1;
    this.close(s, true);
  }

  /**
   * 每帧（GameScene 画完怪以后）：制造仓按现在在干什么换帧——开门（开门那段）> 挨打的几档裂纹（按血量）> 工作（门缝一明一暗）；
   * 不跟着骑士左右翻（机器朝镜头）
   */
  render(): void {
    for (const s of this.spots) {
      const e = s.fab;
      if (!e || !e.active || s.state !== 'up') continue;
      let key = FAB_TEX;
      let f = 0;
      const frac = e.hp / Math.max(1, e.maxHp);
      const crack = frac < 0.25 ? 'enemy_forge_fab_crack3' : frac < 0.5 ? 'enemy_forge_fab_crack2' : frac < 0.75 ? 'enemy_forge_fab_crack1' : '';
      if (s.openT >= 0 && this.g.textures.exists('enemy_forge_fab_open')) {
        const O = this.sheet('enemy_forge_fab_open');
        key = 'enemy_forge_fab_open';
        f = Math.min(O.n - 1, Math.floor(s.openT * O.fps));
      } else if (crack && this.g.textures.exists(crack)) key = crack;
      else if (this.g.textures.exists('enemy_forge_fab_work')) {
        const W = this.sheet('enemy_forge_fab_work');
        key = 'enemy_forge_fab_work';
        f = Math.floor((this.t + s.x * 0.01) * W.fps) % W.n;
      }
      if (e.sprite.texture.key !== key || String(e.sprite.frame.name) !== String(f)) {
        e.sprite.setTexture(key, f);
        if (ART.get(key)) e.sprite.setOrigin(...originOf(key));
      }
      e.baseTex = key;
      e.sprite.setFlipX(false);
      if (ART.get(key)) e.baseScale = displayScale(this.g, key);
    }
  }

  /** 收回去：井口里也不画东西了（keep = 井口里那张图留着跟着沉下去，炸剩的废铁），盖板合上 */
  private close(s: Spot, keep = false): void {
    s.fab = null;
    s.build = null;
    s.state = 'closing';
    if (!s.socket) return;
    this.sockets.hideLoad(s.socket, !keep);
    if (!s.socket.lower()) s.state = s.socket.phase === 'closed' ? 'idle' : 'closing';
  }

  /** 一只怪倒了：是制造仓就炸开、淌一摊铁水、井口合上。返回是不是制造仓 */
  killed(e: Enemy): boolean {
    const s = this.spots.find((q) => q.fab === e);
    if (!s) return false;
    const F = FORGE.fab;
    this.mechs.addPuddle(e.x, e.y - 10, F.puddleR, F.puddleSec);
    this.g.feel.burst(e.x, e.y - 60, 22, [0xffd27a, 0xf08a2a, 0x3c4150, 0x2b2d34]);
    this.g.feel.burst(e.x, e.y - 20, 14, [0x2b2d34, 0x3c4150, 0x14151b]);
    if (this.g.nearCamera(e.x, e.y)) {
      this.g.feel.bigTrauma(0.35);
      this.g.sfxOr('sfx_forge_fab_break', 'sfx_barrel_explode', { volume: 0.9 });
    }
    // 炸开那段在井口里播（正式图有的话），播完再沉回去；没图直接收
    if (s.socket && this.g.textures.exists('enemy_forge_fab_burst')) {
      s.fab = null;
      s.build = null;
      s.state = 'closing';
      s.burstT = 0;
      this.sockets.setLoad(s.socket, 'enemy_forge_fab_burst', 0);
      this.sockets.hideLoad(s.socket, false);
    } else this.close(s);
    return true;
  }

  /** 离哪个制造仓的位子（不管有没有升起来）不到 pad（蒸汽陷阱让开这些位子） */
  nearSpot(x: number, y: number, pad: number): boolean {
    return this.spots.some((s) => Math.hypot(s.x - x, s.y - y) < pad);
  }

  /** 场上立着的制造仓（铁柱别砸在上面） */
  near(x: number, y: number, pad: number): boolean {
    return this.spots.some((s) => s.state !== 'idle' && Math.hypot(s.x - x, s.y - y) < pad);
  }

  /** 正面的窄缝一明一暗发红光；刚放铁人出来时门口亮一下 */
  lights(add: AddLight): void {
    const R = FORGE_ENEMY_MOVES.iron;
    for (const s of this.spots) {
      if (s.state !== 'up' || !s.fab) continue;
      add(s.fab.x, s.fab.y - 90, 180, 0xc8481a, 0.4 + 0.15 * Math.sin(this.t * 5 + s.x));
      if (s.flash > 0) add(s.fab.x, s.fab.y + 10, R.slamR, 0xf08a2a, s.flash * 2);
    }
  }
}

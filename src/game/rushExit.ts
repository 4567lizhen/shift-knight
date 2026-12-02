import type Phaser from 'phaser';
import type { Extent } from '../rules/rush';
import { ENEMY_GLOW, LIGHTING } from '../data/pixel';
import { ART, displayScale, originOf } from './assets';
import { snap, ysort } from './lighting';

type Img = Phaser.GameObjects.Image;
type Range = readonly [number, number];

/** 群袭的出口长什么样（第一关猛犬：src/data/pixel.ts 的 HOUND_EXIT）；哪一关有、用哪一份，看 Level.rushExit */
export interface RushExitLook {
  /** 贴地那一层：manifest 里用 phases 写 open（裂开摊开）/ bubble（冒泡循环）/ dry（干掉）三段的首尾帧 */
  readonly groundId: string;
  /** 从裂缝里喷起来那一层（只播一遍） */
  readonly gushId: string;
  /** 地上那张播到第几帧开始喷 */
  readonly gushAtFrame: number;
  /** 喷发第几帧最高：第一只这时窜出来 */
  readonly peakFrame: number;
  /** 最后一只窜出来以后再冒几秒泡 */
  readonly bubbleAfterSec: number;
  /** 贴地那一层的 depth */
  readonly depth: number;
  /** 裂缝中心离场景物件至少多远（px） */
  readonly clearPx: number;
  /** 裂缝上的一盏灯：不给 = 不打灯 */
  readonly light?: { readonly color: number; readonly radius: number; readonly intensity: number; readonly peakMul: number; readonly flicker: number; readonly flickerHz: number };
}

interface Exit {
  /** 第几群（RushEvent.index） */
  index: number;
  x: number;
  y: number;
  /** 裂开以后过了几秒 */
  t: number;
  ground: Img;
  groundGlow: Img | null;
  gush: Img | null;
  gushGlow: Img | null;
  gushDone: boolean;
  /** 从第几秒开始干（冒完那一圈泡）；null = 还有狗没出来，一直冒 */
  dryAt: number | null;
}

/**
 * 群袭的出口（2026-12-02 Jacky：地上突然裂开一道口子，喷出毒泥，泥在地上摊开、咕噜咕噜冒泡，大家就知道狗是从这道缝里出来的）。
 * 只是画面，不伤人、不挡路。时间线：地上那张从第 0 帧播 → 播到 gushAtFrame 开始喷 → 喷到 peakFrame 第一只窜出来（lead 秒，RushClock 按它提前裂开）→
 * 地上播完 open 停在冒泡循环 → 最后一只出来以后再冒 bubbleAfterSec 秒、冒完这一圈 → 播 dry、播完拿掉。帧都按 manifest 的 fps 手动推（跟着游戏的 dt，暂停就停）。
 * 发光层（<编号>_glow）和怪的一样画在光照图上面。
 */
export class RushExit {
  /** 裂开到第一只窜出来几秒 */
  readonly lead: number;
  private readonly exits: Exit[] = [];
  private readonly fps: number;
  private readonly gushFps: number;
  private readonly gushFrames: number;
  private readonly open: Range;
  private readonly bubble: Range;
  private readonly dry: Range;
  private readonly gushAt: number;

  /** 两张图都到了才有出口；没到就是 null（狗照旧原地显形窜出来） */
  static create(scene: Phaser.Scene, look: RushExitLook | undefined): RushExit | null {
    if (!look || !scene.textures.exists(look.groundId) || !scene.textures.exists(look.gushId)) return null;
    return new RushExit(scene, look);
  }

  private constructor(private readonly scene: Phaser.Scene, private readonly L: RushExitLook) {
    const ga = ART.get(L.groundId);
    const ua = ART.get(L.gushId);
    const n = ga?.frames ?? Math.max(1, scene.textures.get(L.groundId).frameTotal - 1);
    const last = n - 1;
    this.fps = ga?.fps ?? 14;
    this.gushFps = ua?.fps ?? this.fps;
    this.gushFrames = ua?.frames ?? Math.max(1, scene.textures.get(L.gushId).frameTotal - 1);
    const ph = ga?.phases;
    this.open = ph?.open ?? [0, last];
    this.bubble = ph?.bubble ?? [last, last];
    this.dry = ph?.dry ?? [last, last];
    this.gushAt = L.gushAtFrame / this.fps;
    this.lead = this.gushAt + L.peakFrame / this.gushFps;
  }

  /** 贴地那张图从锚点往四边伸出多少（px）：出口尽量整个落在画面里用 */
  extent(): Extent {
    const id = this.L.groundId;
    const f = this.scene.textures.getFrame(id, 0);
    const s = displayScale(this.scene, id);
    const [ox, oy] = originOf(id);
    const w = f.width * s;
    const h = f.height * s;
    return { l: ox * w, r: (1 - ox) * w, t: oy * h, b: (1 - oy) * h };
  }

  /** 第 index 群的出口在 (x, y) 裂开 */
  start(index: number, x: number, y: number): void {
    const s = this.scene;
    const L = this.L;
    const gx = snap(x);
    const gy = snap(y);
    const ground = this.image(L.groundId, gx, gy, this.open[0]).setDepth(L.depth);
    const glowId = L.groundId + ENEMY_GLOW.suffix;
    const groundGlow = s.textures.exists(glowId) ? this.image(glowId, gx, gy, this.open[0]).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting) : null;
    this.exits.push({ index, x: gx, y: gy, t: 0, ground, groundGlow, gush: null, gushGlow: null, gushDone: false, dryAt: null });
  }

  /** 第 index 群最后一只出来了：再冒一阵泡就干掉 */
  release(index: number): void {
    const e = this.exits.find((x) => x.index === index && x.dryAt === null);
    if (!e) return;
    const fps = this.fps;
    const openLen = (this.open[1] - this.open[0] + 1) / fps;
    const loop = (this.bubble[1] - this.bubble[0] + 1) / fps;
    // 冒完正在冒的这一圈再干，泡不会冒到一半断掉
    const want = Math.max(openLen, e.t + this.L.bubbleAfterSec);
    e.dryAt = openLen + Math.ceil((want - openLen) / loop - 1e-9) * loop;
  }

  update(dt: number): void {
    const fps = this.fps;
    const openLen = (this.open[1] - this.open[0] + 1) / fps;
    const bubbleLen = this.bubble[1] - this.bubble[0] + 1;
    for (let i = this.exits.length - 1; i >= 0; i--) {
      const e = this.exits[i];
      e.t += dt;
      // 地上那张
      let f: number;
      if (e.t < openLen) f = this.open[0] + Math.floor(e.t * fps);
      else if (e.dryAt === null || e.t < e.dryAt) f = this.bubble[0] + (Math.floor((e.t - openLen) * fps) % bubbleLen);
      else {
        const k = Math.floor((e.t - e.dryAt) * fps);
        if (k > this.dry[1] - this.dry[0]) {
          this.remove(i);
          continue;
        }
        f = this.dry[0] + k;
      }
      e.ground.setFrame(f);
      e.groundGlow?.setFrame(f);
      // 喷发那张：按锚点的 y 和狗排前后
      const gt = e.t - this.gushAt;
      if (gt >= 0 && !e.gushDone) {
        const k = Math.floor(gt * this.gushFps);
        if (k >= this.gushFrames) {
          e.gush?.destroy();
          e.gushGlow?.destroy();
          e.gush = e.gushGlow = null;
          e.gushDone = true;
        } else {
          if (!e.gush) {
            const L = this.L;
            e.gush = this.image(L.gushId, e.x, e.y, 0).setDepth(ysort(e.y));
            const gid = L.gushId + ENEMY_GLOW.suffix;
            if (this.scene.textures.exists(gid)) e.gushGlow = this.image(gid, e.x, e.y, 0).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
          }
          e.gush.setFrame(k);
          e.gushGlow?.setFrame(k);
        }
      }
    }
  }

  /** 每个出口一盏灯：裂开时亮起来、喷得最高时最亮、冒泡时稳住慢慢闪、干的时候淡掉 */
  lights(add: (x: number, y: number, r: number, color: number, intensity: number) => void, elapsed: number): void {
    const L = this.L.light;
    if (!L) return;
    const gushEnd = this.gushAt + this.gushFrames / this.gushFps;
    const dryLen = (this.dry[1] - this.dry[0] + 1) / this.fps;
    for (const e of this.exits) {
      let k: number;
      if (e.t < this.lead) k = (e.t / this.lead) * L.peakMul;
      else if (e.t < gushEnd) k = L.peakMul + (1 - L.peakMul) * ((e.t - this.lead) / Math.max(1e-6, gushEnd - this.lead));
      else k = 1;
      if (e.dryAt !== null && e.t >= e.dryAt) k *= Math.max(0, 1 - (e.t - e.dryAt) / dryLen);
      if (k <= 0) continue;
      const flick = 1 + L.flicker * Math.sin(elapsed * Math.PI * 2 * L.flickerHz + e.index * 1.7);
      add(e.x, e.y, L.radius, L.color, L.intensity * k * flick);
    }
  }

  private image(id: string, x: number, y: number, frame: number): Img {
    return this.scene.add.image(x, y, id, frame).setOrigin(...originOf(id)).setScale(displayScale(this.scene, id));
  }

  private remove(i: number): void {
    const e = this.exits[i];
    e.ground.destroy();
    e.groundGlow?.destroy();
    e.gush?.destroy();
    e.gushGlow?.destroy();
    this.exits.splice(i, 1);
  }
}

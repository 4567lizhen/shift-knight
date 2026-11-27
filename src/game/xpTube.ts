import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { PICKUPS } from '../data/sprites';
import { ART } from './assets';
import { artBox } from './hudLayout';

type Box = [number, number, number, number];

/** 经验罐的图到了才画 */
export function xpArtReady(scene: Phaser.Scene): boolean {
  return scene.textures.exists(UI.xp.frameId);
}

interface Part {
  img: Phaser.GameObjects.Sprite;
  /** 落到哪个堆放位（slots 里第几个） */
  slot: number;
  y: number;
  vy: number;
  landed: boolean;
}

/**
 * 右下角经验罐（2026-11-27 Jacky：「每当玩家吸到这些机械零部件的时候，就……一个零件从顶上掉下去，然后积累在底下……条变满的话，玩家就可以升级」）。
 * 罐子能装 capacity 个零件（按玻璃内腔大小、零件交错叠着排出来的堆放位）；进度 = 现在的经验 / 这一级要的经验，
 * 堆里该有 floor(进度 × capacity) 个。每捡一个零件（GameScene 发 'part' 事件，带零件的图）就从漏斗口掉一个同样的零件下去，
 * 落到下一个空位停住；一次捡很多时排着队一个个掉。升级时整罐往下倒空（掉出玻璃底被裁掉），再按新进度重新攒。
 * 零件裁在玻璃里（GeometryMask），玻璃上一道竖反光压在零件上面。
 */
export class XpTube {
  private readonly frame: Phaser.GameObjects.Image;
  private readonly parts: Part[] = [];
  private readonly box: Box;
  private readonly mouthY: number;
  private readonly slots: { x: number; y: number }[] = [];
  private readonly c: Phaser.GameObjects.Container;
  private readonly maskG: Phaser.GameObjects.Graphics;
  private readonly glint: Phaser.GameObjects.Graphics;
  private readonly queue: string[] = [];
  private spawnWait = 0;
  private level = -1;
  /** 升级倒空：还剩几秒（倒空期间不往里加） */
  private flushT = 0;
  private seed = 977;

  constructor(private readonly scene: Phaser.Scene) {
    const X = UI.xp;
    const s = PIXEL.scale;
    const W = scene.scale.width / s;
    const H = scene.scale.height / s;
    // 看得见的轮廓贴右下角，留 UI.inset（原来按 X.right / X.bottom 摆画布）
    const box = artBox(scene, X.frameId);
    const fx = W - UI.inset - box[2];
    const fy = H - UI.inset - box[3];
    this.frame = scene.add.image(fx * s, fy * s, X.frameId).setOrigin(0).setScale(s);
    const meta = ART.get(X.frameId) as unknown as { glass?: Box; mouth?: [number, number] } | undefined;
    const gl = meta?.glass ?? [16, 22, 25, 63];
    this.box = [fx + gl[0], fy + gl[1], gl[2], gl[3]];
    this.mouthY = this.box[1] - 8;
    this.c = scene.add.container(0, 0);
    this.maskG = scene.make.graphics({}, false);
    this.maskG.fillStyle(0xffffff, 1).fillRect(this.box[0] * s, this.box[1] * s, this.box[2] * s, this.box[3] * s);
    this.c.setMask(this.maskG.createGeometryMask());
    this.glint = scene.add.graphics();
    this.layoutSlots();
    this.drawGlint();
  }

  /** 升级（罐子倒空）那一下调一次（HudScene 用来让四件一起闪金光） */
  onLevel: (() => void) | null = null;

  /** 四件一起闪（HudPulse）用的主图 */
  get pulseTargets(): Phaser.GameObjects.Image[] {
    return [this.frame];
  }

  /** 堆里能放几个 */
  get capacity(): number {
    return this.slots.length;
  }

  setVisible(v: boolean): void {
    this.frame.setVisible(v);
    this.c.setVisible(v);
    this.glint.setVisible(v);
  }

  /** 捡到一个零件（key = 零件图的编号） */
  addPart(key: string): void {
    if (this.queue.length < 40) this.queue.push(key);
  }

  update(dt: number, frac: number, level: number): void {
    const X = UI.xp;
    if (this.level < 0) {
      // 开局 / 重开：按现在的进度直接摆好，不演掉落
      this.level = level;
      const n = Math.floor(Phaser.Math.Clamp(frac, 0, 1) * this.capacity);
      for (let i = 0; i < n; i++) this.spawn(this.randomKey(), true);
    }
    if (level > this.level) {
      // 升级：整罐倒空，再按新进度攒
      this.level = level;
      this.onLevel?.();
      this.flushT = X.flushSec;
      for (const p of this.parts) {
        p.landed = false;
        p.vy = 30 + this.rand() * 40;
      }
      this.queue.length = 0;
    }
    if (this.flushT > 0) {
      this.flushT -= dt;
      for (const p of this.parts) {
        p.vy += X.gravity * dt;
        p.y += p.vy * dt;
        p.img.y = Math.round(p.y) * PIXEL.scale;
      }
      if (this.flushT <= 0) {
        for (const p of this.parts) p.img.destroy();
        this.parts.length = 0;
      }
      return;
    }
    // 堆里该有几个：不够就从漏斗口掉（优先用刚捡到的那种零件），排着队一个个掉
    const target = Math.min(this.capacity, Math.floor(Phaser.Math.Clamp(frac, 0, 1) * this.capacity));
    this.spawnWait -= dt;
    if (this.parts.length < target && this.spawnWait <= 0) {
      this.spawn(this.queue.shift() ?? this.randomKey(), false);
      this.spawnWait = X.spawnGap;
    } else if (this.parts.length >= target) {
      this.queue.length = 0;
    }
    for (const p of this.parts) {
      if (p.landed) continue;
      p.vy += X.gravity * dt;
      p.y += p.vy * dt;
      const sy = this.slots[p.slot].y;
      if (p.y >= sy) {
        p.y = sy;
        p.landed = true;
        // 落地那一下停在第 0 帧（零件图是转动的 4 帧，堆里不转）
        p.img.anims.stop();
      }
      p.img.y = Math.round(p.y) * PIXEL.scale;
    }
  }

  destroy(): void {
    this.frame.destroy();
    this.c.destroy();
    this.glint.destroy();
    this.maskG.destroy();
  }

  // ————————————————————————————————————————————————

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  private randomKey(): string {
    const keys = PICKUPS.small.filter((k) => this.scene.textures.exists(k));
    return keys.length ? keys[Math.floor(this.rand() * keys.length)] : PICKUPS.small[0];
  }

  /** 堆放位：从底往上一层层，相邻两层错开半格，每格左右上下随机挪 1 格（看着是乱堆的）；同一层里打乱顺序 */
  private layoutSlots(): void {
    const X = UI.xp;
    const [bx, by, bw, bh] = this.box;
    const half = 5.5;
    const rows = Math.max(1, Math.floor((bh - 11) / X.pitchY) + 1);
    for (let r = 0; r < rows; r++) {
      const off = r % 2 === 1 ? X.pitchX / 2 : 0;
      const row: { x: number; y: number }[] = [];
      for (let x = bx + half + off; x <= bx + bw - half + 0.01; x += X.pitchX) {
        row.push({ x: Math.round(x + (this.rand() - 0.5) * 2), y: Math.round(by + bh - half - r * X.pitchY + (this.rand() - 0.5) * 2) });
      }
      for (let i = row.length - 1; i > 0; i--) {
        const j = Math.floor(this.rand() * (i + 1));
        [row[i], row[j]] = [row[j], row[i]];
      }
      this.slots.push(...row);
    }
  }

  private spawn(key: string, settled: boolean): void {
    const slot = this.parts.length;
    if (slot >= this.slots.length) return;
    const s = PIXEL.scale;
    const { x, y } = this.slots[slot];
    const sy = settled ? y : this.mouthY;
    const img = this.scene.add.sprite(x * s, sy * s, key, Math.floor(this.rand() * 4)).setScale(s);
    // 大零件（核心，16 格）也按小零件的格子放，用它自己的大小
    if (!settled && this.scene.anims.exists(key)) img.play({ key, startFrame: Math.floor(this.rand() * 3) });
    this.c.add(img);
    this.parts.push({ img, slot, y: sy, vy: settled ? 0 : 20, landed: settled });
  }

  /** 玻璃上一道竖反光（压在零件上面，半透明） */
  private drawGlint(): void {
    const s = PIXEL.scale;
    const [bx, by, , bh] = this.box;
    this.glint.fillStyle(0xffffff, UI.xp.glint).fillRect((bx + 2) * s, (by + 3) * s, s, (bh - 10) * s);
    this.glint.fillStyle(0xffffff, UI.xp.glint * 0.6).fillRect((bx + 4) * s, (by + 5) * s, s, Math.round(bh * 0.3) * s);
  }
}

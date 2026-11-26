import Phaser from 'phaser';
import { HOWTO } from '../data/menu';
import { UI } from '../data/hud';
import { COLORS } from '../data/placeholders';
import { FEEL } from '../data/feel';
import { KNIGHT_DIRS } from '../data/sprites';
import { PxText } from './pixelFont';
import { PixelLayer } from './pixelLayer';
import { displayScale, originOf } from './assets';
import { settings } from './settings';
import { hoverCursor } from './cursor';

/** 屏幕像素对齐到美术像素格 */
const g2 = (v: number): number => Math.round(v / 2) * 2;

interface Cell {
  x: number;
  y: number;
  knight: Phaser.GameObjects.Sprite | null;
}

/**
 * HOW TO PLAY 图解页（2026-11-25 Jacky：「一页图解就够」）：四格会动的小示意，每格一个键位图标 + 一行字。
 * 1 按住 Shift 升档：脚跟火焰一档档变长；2 短按 Shift 降档：火焰变短、喷灰烟；3 转向：骑士跟着转；4 别过热：背包核心橙 → 红 → 白闪，然后炸开。
 * 动的部分每帧画进半分辨率图层（完美像素）。
 */
export class HowToPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly layer: PixelLayer;
  private readonly cells: Cell[] = [];
  private readonly keys: { box: Phaser.GameObjects.Graphics; label: PxText; bx: number; by: number; bw: number; bh: number }[] = [];
  private t = 0;
  private steerDir = -1;

  constructor(private readonly scene: Phaser.Scene, onBack: () => void) {
    const { width, height } = scene.scale;
    const P = HOWTO.panel;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const dim = scene.add.rectangle(0, 0, width, height, 0x07060a, 0.88).setOrigin(0);
    dim.setInteractive();
    parts.push(dim);
    parts.push(new PxText(scene, width / 2, HOWTO.title.y, HOWTO.title.text, { size: HOWTO.title.size, color: UI.accent, origin: [0.5, 0.5], shadow: true }).obj);

    const frame = scene.add.graphics();
    parts.push(frame);
    const specs = [HOWTO.gearUp, HOWTO.gearDown, HOWTO.steer, HOWTO.heat];
    specs.forEach((spec, i) => {
      const x = g2(P.x + (i % 2) * (P.w + P.gapX));
      const y = g2(P.y + Math.floor(i / 2) * (P.h + P.gapY));
      // 格子：深色底 + 一圈亮一点的边（实心大一圈的底板，转角不会落在半个美术像素上）
      frame.fillStyle(P.border, 1).fillRect(x - 2, y - 2, P.w + 4, P.h + 4);
      frame.fillStyle(P.fill, 1).fillRect(x, y, P.w, P.h);
      parts.push(new PxText(scene, x + HOWTO.caption.x, y + HOWTO.caption.y, spec.text, { size: HOWTO.caption.size, color: 0xe6e1d8, origin: [0.5, 0.5], shadow: true }).obj);
      let knight: Phaser.GameObjects.Sprite | null = null;
      const id = `${KNIGHT_DIRS.prefixes[0]}east`;
      if (scene.textures.exists(id)) {
        knight = scene.add.sprite(x + HOWTO.knight.x, y + HOWTO.knight.y, id).setOrigin(...originOf(id)).setScale(displayScale(scene, id));
        if (scene.anims.exists(`${id}:loop`)) knight.play(`${id}:loop`);
        parts.push(knight);
      }
      this.cells.push({ x, y, knight });
      if ('key' in spec) {
        const label = new PxText(scene, 0, 0, spec.key, { size: 1, font: 'body', color: 0x1a1420, origin: [0.5, 0.5] });
        const bw = g2(label.width + 28);
        const bh = 34;
        const bx = g2(x + HOWTO.key.x - bw / 2);
        const by = g2(y + HOWTO.key.y - bh / 2);
        const box = scene.add.graphics();
        parts.push(box, label.obj);
        this.keys.push({ box, label, bx, by, bw, bh });
      }
    });

    const back = new PxText(scene, width / 2, HOWTO.back.y, HOWTO.back.text, { size: 3, color: UI.accent, origin: [0.5, 0.5], shadow: true });
    const bb = back.obj.getBounds();
    const hit = scene.add.rectangle(bb.x - 20, bb.y - 8, bb.width + 40, bb.height + 16, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    hit.on('pointerdown', onBack);
    parts.push(back.obj, hit);

    this.g = scene.add.graphics();
    this.container = scene.add.container(0, 0, parts).setDepth(50);
    this.layer = new PixelLayer(scene, this.g, 51);
    this.drawKeys(0, 0, -1);
  }

  /** 键帽：浅色面 + 深色下沿；按下时整块往下沉 2 像素、下沿变薄 */
  private drawKeys(pressUp: number, pressDown: number, steerKey: number): void {
    this.keys.forEach((k, i) => {
      const pressed = i === 0 ? pressUp > 0 : i === 1 ? pressDown > 0 : false;
      const hi = i === 2 && steerKey >= 0;
      const sink = pressed ? 4 : 0;
      k.box.clear();
      k.box.fillStyle(0x4a4450, 1).fillRect(k.bx, k.by + 4, k.bw, k.bh);
      k.box.fillStyle(hi || pressed ? 0xf3d9a4 : 0xe6e1d8, 1).fillRect(k.bx, k.by + sink, k.bw, k.bh - 2);
      k.label.at(k.bx + k.bw / 2, k.by + sink + k.bh / 2 - 2);
      // 按住的进度条（第 1 格：按满一次升一档）
      if (i === 0 && pressUp > 0) k.box.fillStyle(UI.accent, 1).fillRect(k.bx, k.by + k.bh + 8, g2(k.bw * Math.min(1, pressUp)), 4);
    });
  }

  /** 脚跟火焰：往身后（左边）喷，档位越高越长；几行长短不一、每帧抖一下 */
  private flames(cx: number, cy: number, gear: number, t: number): void {
    const g = this.g;
    const len = 10 + gear * 12;
    for (let r = 0; r < 3; r++) {
      const jitter = ((Math.sin(t * 40 + r * 2.1) + 1) / 2) * 8;
      const l = g2(len - r * 6 + jitter);
      const y = g2(cy - 6 + r * 4);
      g.fillStyle(COLORS.heat1, 1).fillRect(g2(cx - 8 - l), y, l, 4);
      g.fillStyle(COLORS.heat0, 1).fillRect(g2(cx - 8 - l * 0.6), y, g2(l * 0.6), 4);
      g.fillStyle(0xffffff, 1).fillRect(cx - 14, y, 6, 4);
    }
  }

  /** 背包核心：和局内一样画在背后上方的一小块，颜色跟热量走 */
  private core(cx: number, cy: number, color: number): void {
    const C = FEEL.body.core;
    const s = 8;
    this.g.fillStyle(0x1a1420, 1).fillRect(g2(cx - C.back - s / 2 - 2), g2(cy + C.lift - s / 2 - 2), s + 4, s + 4);
    this.g.fillStyle(color, 1).fillRect(g2(cx - C.back - s / 2), g2(cy + C.lift - s / 2), s, s);
  }

  update(dt: number): void {
    this.t += dt;
    const t = this.t;
    const g = this.g;
    g.clear();
    const H = HOWTO;

    // 1 升档：每 stepSec 一档，按住进度条跟着走
    const c1 = this.cells[0];
    const upStep = Math.floor(t / H.gearUp.stepSec) % 6;
    const gearUp = Math.min(5, upStep + 1);
    const upProg = upStep < 5 ? (t % H.gearUp.stepSec) / H.gearUp.stepSec : 0;
    this.flames(c1.x + H.knight.x, c1.y + H.knight.y, gearUp, t);

    // 2 降档：每 stepSec 短按一下，降一档、喷一团灰烟
    const c2 = this.cells[1];
    const dnStep = Math.floor(t / H.gearDown.stepSec) % 5;
    const dnPhase = (t % H.gearDown.stepSec) / H.gearDown.stepSec;
    const gearDn = 5 - dnStep;
    const tapping = dnPhase < 0.15 ? 1 : 0;
    this.flames(c2.x + H.knight.x, c2.y + H.knight.y, gearDn, t);
    if (dnStep > 0 && dnPhase < 0.6) {
      // 灰烟：三团往身后上方飘，按三档变大变淡（硬边、不半透明）
      const k = Math.floor(dnPhase / 0.2);
      for (let i = 0; i < 3; i++) {
        const r = g2(6 + k * 4 + i * 2);
        g.fillStyle(k < 2 ? 0x9a948a : 0x6f6a66, 1).fillCircle(g2(c2.x + H.knight.x - 30 - i * 12 - k * 6), g2(c2.y + H.knight.y - 8 - i * 6 - k * 6), r);
      }
    }

    // 3 转向：骑士一圈圈转，键帽跟着亮
    const c3 = this.cells[2];
    const dir = Math.floor(t / H.steer.stepSec) % KNIGHT_DIRS.names.length;
    if (dir !== this.steerDir && c3.knight) {
      this.steerDir = dir;
      const id = `${KNIGHT_DIRS.prefixes[0]}${KNIGHT_DIRS.names[dir]}`;
      if (this.scene.textures.exists(id)) {
        c3.knight.setTexture(id).setOrigin(...originOf(id));
        if (this.scene.anims.exists(`${id}:loop`)) c3.knight.play(`${id}:loop`, true);
      }
    }

    // 4 别过热：核心橙 → 红，涨满后白闪，然后炸开一圈
    const c4 = this.cells[3];
    const T = H.heat;
    const loop = T.heatSec + T.blinkSec + T.boomSec;
    const p = t % loop;
    const kx = c4.x + H.knight.x;
    const ky = c4.y + H.knight.y;
    let color: number = COLORS.heat0;
    if (p < T.heatSec) {
      const u = p / T.heatSec;
      color = u < 0.5 ? COLORS.heat0 : COLORS.heat1;
    } else if (p < T.heatSec + T.blinkSec) {
      color = Math.floor(p * 16) % 2 === 0 ? 0xffffff : COLORS.heat1;
    } else {
      // 炸开：细环往外扩，三档变细；骑士那一下发白
      const u = (p - T.heatSec - T.blinkSec) / T.boomSec;
      const w = u < 0.4 ? 6 : u < 0.7 ? 4 : 2;
      g.lineStyle(w, COLORS.heat1, 1).strokeCircle(g2(kx), g2(ky - 30), g2(30 + u * 80));
      if (u < 0.3) g.lineStyle(w, 0xffffff, 1).strokeCircle(g2(kx), g2(ky - 30), g2(20 + u * 60));
      color = 0xffffff;
    }
    this.core(kx, ky, color);
    this.flames(kx, ky, p < T.heatSec + T.blinkSec ? 4 : 1, t);
    // 炸开那一下骑士整个闪白（和局内受击的白剪影一样）
    const boomFlash = p >= T.heatSec + T.blinkSec && p < T.heatSec + T.blinkSec + 0.08;
    if (boomFlash && settings().flashes) c4.knight?.setTintFill(0xffffff);
    else c4.knight?.clearTint();

    // 第 1、2 格也画核心（热量跟档位走），和局内一样
    this.core(c1.x + H.knight.x, c1.y + H.knight.y, gearUp >= 4 ? COLORS.heat1 : COLORS.heat0);
    this.core(c2.x + H.knight.x, c2.y + H.knight.y, gearDn >= 4 ? COLORS.heat1 : COLORS.heat0);

    this.drawKeys(upStep < 5 ? Math.max(0.01, upProg) : 0, tapping, dir);
    this.layer.render();
  }

  destroy(): void {
    this.container.destroy();
    this.g.destroy();
    this.layer.destroy();
  }
}

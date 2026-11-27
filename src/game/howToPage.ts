import Phaser from 'phaser';
import { HOWTO } from '../data/menu';
import { UI } from '../data/hud';
import { COLORS } from '../data/placeholders';
import { KNIGHT_DIRS } from '../data/sprites';
import { PxText } from './pixelFont';
import { PixelLayer } from './pixelLayer';
import { displayScale, originOf } from './assets';
import { settings } from './settings';
import { hoverCursor } from './cursor';
import { Flames } from './flames';

/** 屏幕像素对齐到美术像素格 */
const g2 = (v: number): number => Math.round(v / 2) * 2;

interface Cell {
  x: number;
  y: number;
  knight: Phaser.GameObjects.Sprite | null;
  /** 现在用的骑士图编号（换姿势 / 朝向时才换图） */
  tex: string;
  flames: Flames;
}

/** 一个键帽（美术图；没图时代码画的浅色方块） */
interface Key {
  img: Phaser.GameObjects.Image | null;
  box: Phaser.GameObjects.Graphics | null;
  label: PxText | null;
  x: number;
  y: number;
}

/**
 * HOW TO PLAY 图解页（2026-11-25 Jacky：「一页图解就够」）：四格会动的小示意，每格一个标题 + 键位。
 * 1 按住 Shift 升档：骑士姿势滑行 → 前探 → 冲刺，脚跟火星一档比一档旺；2 短按 Shift 降档：倒过来，每降一档喷一团灰烟；
 * 3 转向：骑士一圈圈转，鼠标和 WASD 跟着亮；4 别过热：高档跑着背包冒蒸汽、崩火星，然后炸开、熄火冒灰烟。
 * 2026-11-27 Jacky：「把里面的这个人物模型更新一下……人物模型身上还有那个小红点和小黄点……按照我们现在最新的操作来把它们更新一下」——
 * 骑士换成局内同一套按档位的姿势（KNIGHT_DIRS.poses），背上的热量小方块和脚下代码画的火焰条去掉（局内早没了），
 * 脚跟火换成局内同一个火星粒子（Flames），键位换成教学关那套美术键帽（ui_tut_key_*、ui_tut_mouse）。
 * 动的部分（灰烟、蒸汽、火星、炸开的环）每帧画进半分辨率图层（完美像素）。
 */
export class HowToPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly layer: PixelLayer;
  private readonly flameLayer: PixelLayer;
  private readonly cells: Cell[] = [];
  private readonly shiftKeys: Key[] = [];
  private readonly wasd: Record<string, Key> = {};
  private mouse: Phaser.GameObjects.Image | null = null;
  private holdBar: { x: number; y: number; w: number } | null = null;
  private t = 0;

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
    const emitters: Phaser.GameObjects.Particles.ParticleEmitter[] = [];
    specs.forEach((spec, i) => {
      const x = g2(P.x + (i % 2) * (P.w + P.gapX));
      const y = g2(P.y + Math.floor(i / 2) * (P.h + P.gapY));
      // 格子：外面一圈纯黑 + 亮一点的边 + 深色底（实心大一圈的底板，转角不会落在半个美术像素上）
      frame.fillStyle(0x000000, 1).fillRect(x - 4, y - 4, P.w + 8, P.h + 8);
      frame.fillStyle(P.border, 1).fillRect(x - 2, y - 2, P.w + 4, P.h + 4);
      frame.fillStyle(P.fill, 1).fillRect(x, y, P.w, P.h);
      parts.push(new PxText(scene, x + HOWTO.caption.x, y + HOWTO.caption.y, spec.text, { size: HOWTO.caption.size, color: 0xe6e1d8, origin: [0.5, 0.5], shadow: true, capCenter: true }).obj);
      const flames = new Flames(scene, 52);
      emitters.push(flames.emitter, flames.behind);
      const cell: Cell = { x, y, knight: null, tex: '', flames };
      const tex = this.poseTex(0, i === 0 ? 1 : i === 1 ? 5 : i === 3 ? 4 : 1);
      if (tex) {
        cell.knight = scene.add.sprite(x + HOWTO.knight.x, y + HOWTO.knight.y, tex).setOrigin(...originOf(tex)).setScale(displayScale(scene, tex));
        this.setKnight(cell, tex);
        parts.push(cell.knight);
      }
      this.cells.push(cell);
    });

    // 键位：1、2 格是 Shift 键帽（按住 / 点按），3 格是鼠标 + WASD，第 4 格没有键（别过热）
    const kx = (i: number) => this.cells[i].x + HOWTO.key.x;
    const ky = (i: number) => this.cells[i].y + HOWTO.key.y;
    for (const i of [0, 1]) {
      const k = this.key(parts, 'ui_tut_key_shift', 'SHIFT', kx(i), ky(i));
      this.shiftKeys.push(k);
      // 键帽旁边写按法
      const word = i === 0 ? HOWTO.gearUp.how : HOWTO.gearDown.how;
      parts.push(new PxText(scene, kx(i) + HOWTO.key.howDx, ky(i), word, { font: 'body', color: 0xd8ccb4, origin: [0, 0.5], edge: true, capCenter: true }).obj);
    }
    this.holdBar = { x: g2(kx(0) - 36), y: g2(ky(0) + 26), w: 72 };
    // 鼠标在左，WASD 倒 T 字在右
    if (scene.textures.exists('ui_tut_mouse')) {
      this.mouse = scene.add.image(g2(kx(2) - HOWTO.key.mouseDx), ky(2), 'ui_tut_mouse', 0).setScale(displayScale(scene, 'ui_tut_mouse'));
      parts.push(this.mouse);
    }
    const kw = 32;
    const kh = 42;
    const wx = g2(kx(2) + HOWTO.key.wasdDx);
    this.wasd.w = this.key(parts, 'ui_tut_key_w', 'W', wx, g2(ky(2) - kh / 2));
    this.wasd.a = this.key(parts, 'ui_tut_key_a', 'A', wx - kw, g2(ky(2) + kh / 2));
    this.wasd.s = this.key(parts, 'ui_tut_key_s', 'S', wx, g2(ky(2) + kh / 2));
    this.wasd.d = this.key(parts, 'ui_tut_key_d', 'D', wx + kw, g2(ky(2) + kh / 2));

    const back = new PxText(scene, width / 2, HOWTO.back.y, HOWTO.back.text, { size: 3, color: UI.accent, origin: [0.5, 0.5], shadow: true });
    const bb = back.obj.getBounds();
    const hit = scene.add.rectangle(bb.x - 20, bb.y - 8, bb.width + 40, bb.height + 16, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    hit.on('pointerdown', onBack);
    parts.push(back.obj, hit);
    this.g = scene.add.graphics();
    this.container = scene.add.container(0, 0, parts).setDepth(50);
    this.layer = new PixelLayer(scene, this.g, 51);
    // 脚跟火星：和局内同一个粒子（叠加发光，按美术像素画）
    this.flameLayer = new PixelLayer(scene, emitters, 52).setBlendMode(Phaser.BlendModes.ADD);
  }

  update(dt: number): void {
    this.t += dt;
    const t = this.t;
    const g = this.g;
    g.clear();
    const H = HOWTO;

    // 1 升档：每 stepSec 一档，1 → 5 档；按住的进度条跟着走，键帽一直按着
    const c1 = this.cells[0];
    const upStep = Math.floor(t / H.gearUp.stepSec) % 6;
    const gearUp = Math.min(5, upStep + 1);
    const upProg = upStep < 5 ? (t % H.gearUp.stepSec) / H.gearUp.stepSec : 0;
    this.setKnight(c1, this.poseTex(0, gearUp));
    c1.flames.update(dt, c1.x + H.knight.x, c1.y + H.knight.y, 0, gearUp, false, upProg);
    this.press(this.shiftKeys[0], upStep < 5);
    if (this.holdBar && upStep < 5) {
      const b = this.holdBar;
      g.fillStyle(0x000000, 1).fillRect(b.x - 2, b.y - 2, b.w + 4, 8);
      g.fillStyle(UI.accent, 1).fillRect(b.x, b.y, g2(b.w * upProg), 4);
    }

    // 2 降档：每 stepSec 短按一下，降一档、喷一团灰烟
    const c2 = this.cells[1];
    const dnStep = Math.floor(t / H.gearDown.stepSec) % 5;
    const dnPhase = (t % H.gearDown.stepSec) / H.gearDown.stepSec;
    const gearDn = 5 - dnStep;
    this.setKnight(c2, this.poseTex(0, gearDn));
    c2.flames.update(dt, c2.x + H.knight.x, c2.y + H.knight.y, 0, gearDn, false, 0);
    this.press(this.shiftKeys[1], dnPhase < 0.15);
    if (dnStep > 0 && dnPhase < 0.6) {
      // 灰烟：三团往身后上方飘，按三档变大变淡（硬边、不半透明）
      const k = Math.floor(dnPhase / 0.2);
      for (let i = 0; i < 3; i++) {
        const r = g2(6 + k * 4 + i * 2);
        g.fillStyle(k < 2 ? 0x9a948a : 0x6f6a66, 1).fillCircle(g2(c2.x + H.knight.x - 30 - i * 12 - k * 6), g2(c2.y + H.knight.y - 8 - i * 6 - k * 6), r);
      }
    }

    // 3 转向：骑士一圈圈转，鼠标一动一动、WASD 里对应的键亮
    const c3 = this.cells[2];
    const n = KNIGHT_DIRS.names.length;
    const dir = Math.floor(t / H.steer.stepSec) % n;
    this.setKnight(c3, this.poseTex(dir, 1));
    c3.flames.update(dt, c3.x + H.knight.x, c3.y + H.knight.y, (dir / n) * Math.PI * 2, 1, false, 0);
    this.mouse?.setFrame(Math.floor(t * 4) % 2);
    const name = KNIGHT_DIRS.names[dir];
    this.press(this.wasd.w, name.includes('north'));
    this.press(this.wasd.s, name.includes('south'));
    this.press(this.wasd.d, name.includes('east'));
    this.press(this.wasd.a, name.includes('west'));

    // 4 别过热：4 档跑着，热量涨：背包先冒蒸汽、越来越多，快满时崩火星、骑士一闪一闪；然后炸开一圈，熄火冒灰烟一会儿
    const c4 = this.cells[3];
    const T = H.heat;
    const loop = T.heatSec + T.blinkSec + T.boomSec;
    const p = t % loop;
    const kx = c4.x + H.knight.x;
    const ky = c4.y + H.knight.y;
    const locked = p >= T.heatSec + T.blinkSec;
    this.setKnight(c4, this.poseTex(0, locked ? 1 : 4));
    c4.flames.update(dt, kx, ky, 0, locked ? 1 : 4, locked, 0);
    const packX = kx - 10;
    const packY = ky - 46;
    if (!locked) {
      const heat = Math.min(1, p / T.heatSec);
      // 蒸汽：几团往上飘，热量越高团数越多
      const puffs = 1 + Math.floor(heat * 4);
      for (let i = 0; i < puffs; i++) {
        const ph = (t * 1.4 + i / puffs) % 1;
        const r = g2(4 + ph * 8);
        g.fillStyle(ph < 0.5 ? 0xd8d0c4 : 0x9a948a, 1).fillCircle(g2(packX - 4 + Math.sin(i * 2.3 + t * 3) * 6), g2(packY - ph * 40), r);
      }
      // 快满时崩火星
      if (p > T.heatSec * 0.6) {
        for (let i = 0; i < 6; i++) {
          const ph = (t * 2.2 + i / 6) % 1;
          const a = -Math.PI / 2 + (i - 2.5) * 0.45;
          g.fillStyle(ph < 0.5 ? 0xffe08a : COLORS.heat1, 1).fillRect(g2(packX + Math.cos(a) * ph * 34), g2(packY + Math.sin(a) * ph * 34), 4, 4);
        }
      }
    } else {
      // 炸开：细环往外扩，三档变细
      const u = (p - T.heatSec - T.blinkSec) / T.boomSec;
      const w = u < 0.4 ? 6 : u < 0.7 ? 4 : 2;
      g.lineStyle(w, COLORS.heat1, 1).strokeCircle(g2(kx), g2(ky - 30), g2(30 + u * 80));
      if (u < 0.3) g.lineStyle(w, 0xffffff, 1).strokeCircle(g2(kx), g2(ky - 30), g2(20 + u * 60));
    }
    // 快炸之前骑士一闪一闪、炸开那一下整个闪白（和局内受击的白剪影一样）
    const blink = p >= T.heatSec && p < T.heatSec + T.blinkSec && Math.floor(p * 16) % 2 === 0;
    const boomFlash = locked && p < T.heatSec + T.blinkSec + 0.08;
    if ((blink || boomFlash) && settings().flashes) c4.knight?.setTintFill(0xffffff);
    else c4.knight?.clearTint();

    this.layer.render();
    this.flameLayer.render();
  }

  destroy(): void {
    this.container.destroy();
    this.g.destroy();
    this.layer.destroy();
    this.flameLayer.destroy();
    for (const c of this.cells) {
      c.flames.emitter.destroy();
      c.flames.behind.destroy();
    }
  }

  // ————————————————————————————————————————————————

  /** 局内同一套姿势：4–5 档冲刺、3 档前探、其余滑行；哪套没图就往下找，都没有用旧的滑行图 */
  private poseTex(dir: number, gear: number): string {
    const P = KNIGHT_DIRS.poses;
    const name = KNIGHT_DIRS.names[dir];
    const order = gear >= P.dashFromGear ? [P.dash, P.sprint, P.skate] : gear >= P.sprintFromGear ? [P.sprint, P.skate] : [P.skate];
    for (const pre of [...order, ...KNIGHT_DIRS.prefixes]) if (this.scene.textures.exists(pre + name)) return pre + name;
    return '';
  }

  private setKnight(c: Cell, tex: string): void {
    if (!c.knight || !tex || c.tex === tex) return;
    c.tex = tex;
    c.knight.setTexture(tex).setOrigin(...originOf(tex)).setScale(displayScale(this.scene, tex));
    if (this.scene.anims.exists(`${tex}:loop`)) c.knight.play(`${tex}:loop`, true);
  }

  /** 一个键帽：有美术图用图（第 0 帧平时、第 1 帧按下），没有就代码画 */
  private key(parts: Phaser.GameObjects.GameObject[], id: string, text: string, x: number, y: number): Key {
    if (this.scene.textures.exists(id)) {
      const img = this.scene.add.image(x, y, id, 0).setScale(displayScale(this.scene, id));
      parts.push(img);
      return { img, box: null, label: null, x, y };
    }
    const box = this.scene.add.graphics();
    const label = new PxText(this.scene, x, y, text, { font: 'body', color: 0x1a1420, origin: [0.5, 0.5] });
    parts.push(box, label.obj);
    const k = { img: null, box, label, x, y };
    this.press(k, false);
    return k;
  }

  private press(k: Key | undefined, down: boolean): void {
    if (!k) return;
    if (k.img) {
      k.img.setFrame(down ? 1 : 0);
      return;
    }
    const w = g2((k.label?.width ?? 20) + 20);
    const h = 30;
    const sink = down ? 4 : 0;
    k.box!.clear();
    k.box!.fillStyle(0x4a4450, 1).fillRect(g2(k.x - w / 2), g2(k.y - h / 2) + 4, w, h);
    k.box!.fillStyle(down ? 0xf3d9a4 : 0xe6e1d8, 1).fillRect(g2(k.x - w / 2), g2(k.y - h / 2) + sink, w, h - 2);
    k.label?.at(k.x, k.y + sink - 2);
  }
}

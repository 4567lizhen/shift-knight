import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { PxText } from './pixelFont';
import type { UpgradeBook } from '../rules/upgrades';
import { upgradeLook } from './backpacks/look';
import { SETTING_ROWS, settings, updateSettings, type Settings } from './settings';
import { hoverCursor } from './cursor';
import { dot, lamp, line, needle } from './pixelDraw';
import { Tooltip } from './tooltip';

type Box = [number, number, number, number];

/** 读 manifest 里这张图记的空位，没有就用默认 */
function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as unknown as Record<string, unknown> | undefined)?.[key];
  return (v as T) ?? def;
}

/** 暂停界面的美术都到了才用新界面 */
export function pauseArtReady(scene: Phaser.Scene): boolean {
  const P = UI.pause;
  return [P.showcaseId, P.panelId, P.packId, P.litId, P.buttonId, P.plateId, P.trackId, P.knobId, P.toggleId, P.iconsId].every((k) => scene.textures.exists(k));
}

export interface PauseActions {
  resume(): void;
  restart(): void;
  menu(): void;
  /** 设置改了（调用方去套音量、出一声） */
  changed(s: Settings): void;
  /** 键盘 / 手柄换了一项（出一声） */
  tick(): void;
}

/** 背包上的四个部件（引线铭牌的顺序：左上、左下、右上、右下） */
const PARTS = [
  { key: 'gearbox', lit: 0, icon: 0, side: 'left', row: 0 },
  { key: 'core', lit: 3, icon: 3, side: 'left', row: 1 },
  { key: 'blast', lit: 2, icon: 2, side: 'right', row: 0 },
  { key: 'cooler', lit: 1, icon: 1, side: 'right', row: 1 },
] as const;

interface Item {
  kind: 'button' | 'slider' | 'toggle';
  /** 按钮：0 继续、1 重开、2 回主菜单；设置：SETTING_ROWS 里第几行 */
  index: number;
  img?: Phaser.GameObjects.Image;
  text?: PxText;
  label?: PxText;
  knob?: Phaser.GameObjects.Image;
  /** 滑条槽能填的那段（屏幕坐标，美术像素）：左、上、宽、高 */
  groove?: Box;
}

/**
 * 暂停界面（2026-11-27 Jacky 选 B 版「背包工作台」，概念图 docs/调研/暂停和结算/concept_b_pause.png）。
 * 左边大框：骑士背包剖面，这一局装上的部件点亮（变速箱齿轮 / 冷却散热片 / 爆破阀门烟囱 / 核心），四块引线铭牌标等级灯；
 * 底下一排五个核心属性徽章和三个机械改造图标，拿过的亮、没拿的暗，下面一排小灯是等级。
 * 右边铁板：顶上压力表（表针平时停在低压微微抖，改设置时冲一下），上格三个按钮，下格设置（短名 + 滑条 / 开关）。
 * 键盘 ↑↓ 选、←→ 改值、回车 / 空格确认；鼠标点、拖；手柄十字键 + A（HudScene 转过来）。
 */
export class PauseMenu {
  private readonly root: Phaser.GameObjects.Container;
  private readonly gStatic: Phaser.GameObjects.Graphics;
  private readonly gNeedle: Phaser.GameObjects.Graphics;
  private readonly gFill: Phaser.GameObjects.Graphics;
  private readonly items: Item[] = [];
  private cursor = 0;
  private t = 0;
  private angle: number;
  private vel = 0;
  private drawnAngle = NaN;
  private dragRow = -1;
  /** 技能条：可见范围、能滚多远、现在滚到哪、正在拖 */
  private stripView: Box = [0, 0, 0, 0];
  private stripMax = 0;
  private scrollX = 0;
  private stripDrag: { x: number; scroll: number } | null = null;
  private stripC!: Phaser.GameObjects.Container;
  private maskG!: Phaser.GameObjects.Graphics;
  private gArrows!: Phaser.GameObjects.Graphics;
  private tip!: Tooltip;
  private readonly downHandler: (p: Phaser.Input.Pointer) => void;
  private readonly wheelHandler: (p: Phaser.Input.Pointer, o: unknown, dx: number, dy: number) => void;
  private readonly gauge: [number, number, number];
  private readonly keyHandler: (e: KeyboardEvent) => void;
  private readonly moveHandler: (p: Phaser.Input.Pointer) => void;
  private readonly upHandler: () => void;

  constructor(
    private readonly scene: Phaser.Scene,
    book: UpgradeBook,
    /** 这一局的背包（升级的颜色、类别名按背包查） */
    packId: string,
    private readonly act: PauseActions,
  ) {
    const P = UI.pause;
    const s = PIXEL.scale;
    const W = scene.scale.width / s;
    const H = scene.scale.height / s;
    const sc = scene.textures.get(P.showcaseId).get();
    const pn = scene.textures.get(P.panelId).get();
    const total = sc.width + P.gap + pn.width;
    const sx = Math.round((W - total) / 2);
    const sy = Math.round((H - sc.height) / 2);
    const px = sx + sc.width + P.gap;
    const py = Math.round((H - pn.height) / 2);
    this.angle = P.needle.rest;

    const parts: Phaser.GameObjects.GameObject[] = [];
    const img = (x: number, y: number, key: string, frame?: number) => {
      const o = scene.add.image(x * s, y * s, key, frame).setOrigin(0).setScale(s);
      parts.push(o);
      return o;
    };
    const dim = scene.add.rectangle(0, 0, scene.scale.width, scene.scale.height, 0x000000, P.dim).setOrigin(0).setInteractive();
    parts.push(dim);
    // 两块框外面一圈纯黑（UI 统一黑边）：整块染黑的副本错开 1 格垫在下面
    for (const [k, x, y] of [[P.showcaseId, sx, sy], [P.panelId, px, py]] as const) {
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) img(x + dx, y + dy, k).setTintFill(0x000000);
    }
    img(sx, sy, P.showcaseId);
    img(px, py, P.panelId);
    this.gStatic = scene.add.graphics();

    // ———— 标题牌：PAUSED ————
    const [tx, ty, tw, th] = slot<Box>(P.showcaseId, 'title', [113, 50, 138, 20]);
    parts.push(new PxText(scene, (sx + tx + tw / 2) * s, (sy + ty + th / 2) * s, 'PAUSED', { font: 'title', color: P.titleColor, origin: [0.5, 0.5], edge: true, capCenter: true }).obj);

    // ———— 构筑展示：背包 + 点亮的部件 ————
    const [ix, iy, iw, ih] = slot<Box>(P.showcaseId, 'inner', [34, 79, 291, 180]);
    const pk = scene.textures.get(P.packId).get();
    const packX = sx + ix + Math.round((iw - pk.width) / 2);
    const packY = sy + iy + P.packDy;
    const lv = (id: string) => book.levelOf(id);
    const coreLv = book.pool.filter((u) => u.route === 'base').reduce((n, u) => n + lv(u.id), 0);
    const levelOf = (key: string) => (key === 'core' ? coreLv : lv(key));
    /** 铭牌的颜色、名字：核心 = 共用属性，其余是背包的路线 */
    const partLook = (key: string) => (key === 'core' ? upgradeLook(packId, 'base', '') : upgradeLook(packId, key, key));
    img(packX, packY, P.packId, 0);
    // 点亮层：核心先叠（它那层边上带一点被照暖的壳），别的盖在上面
    for (const p of [...PARTS].sort((a, b) => (a.key === 'core' ? -1 : b.key === 'core' ? 1 : 0))) {
      if (levelOf(p.key) > 0) img(packX, packY, P.litId, p.lit);
    }
    // 四块引线铭牌：左边两块、右边两块，上下错开；引线从铭牌连到部件
    const pl = scene.textures.get(P.plateId).get();
    const [pix, piy, , pih] = slot<Box>(P.plateId, 'inner', [23, 5, 52, 17]);
    const [sox, soy, sow, soh] = slot<Box>(P.plateId, 'socket', [6, 5, 16, 16]);
    const anchors = slot<Record<string, [number, number]>>(P.packId, 'anchors', { gearbox: [36, 79], cooler: [94, 77], blast: [59, 22], core: [59, 71] });
    const plateYs = [iy + 10, iy + 10 + pl.height + 34];
    const plates: { x: number; y: number; key: string; level: number; max: number; side: string }[] = [];
    for (const p of PARTS) {
      const x = sx + (p.side === 'left' ? ix + 3 : ix + iw - 3 - pl.width);
      const y = sy + plateYs[p.row];
      const u = book.pool.find((d) => d.id === p.key);
      plates.push({ x, y, key: p.key, level: levelOf(p.key), max: u ? u.levels.length : 0, side: p.side });
    }
    // 先画引线（压在铭牌下面）
    for (const q of plates) {
      const a = anchors[q.key];
      const ex = q.side === 'left' ? q.x + pl.width - 1 : q.x;
      const ey = q.y + Math.floor(pl.height / 2);
      const color = q.level > 0 ? P.line : P.lineDim;
      const ax = packX + a[0];
      const ay = packY + a[1];
      // 黑边：上下各压一条黑，再画中间那条亮的
      line(this.gStatic, ex, ey - 1, ax, ay - 1, 0x000000);
      line(this.gStatic, ex, ey + 1, ax, ay + 1, 0x000000);
      line(this.gStatic, ex, ey, ax, ay, color);
      for (const [dx, dy] of [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]]) dot(this.gStatic, ax + dx, ay + dy, 0x000000);
      dot(this.gStatic, ax, ay, q.level > 0 ? 0xffe08a : P.lineDim);
    }
    parts.push(this.gStatic);
    const gPlates = scene.add.graphics();
    for (const q of plates) {
      const plate = img(q.x, q.y, P.plateId);
      if (q.level === 0) plate.setTint(0x8a8078);
      const icon = scene.add.image((q.x + sox + sow / 2) * s, (q.y + soy + soh / 2) * s, P.iconsId, PARTS.find((p) => p.key === q.key)!.icon).setScale(s);
      if (q.level === 0) icon.setTint(0x4a4038);
      parts.push(icon);
      const color = partLook(q.key).color;
      if (q.key === 'core') {
        parts.push(new PxText(scene, (q.x + pix + 4) * s, (q.y + piy + pih / 2) * s, `LV ${q.level}`, { font: 'body', color: q.level > 0 ? color : 0x8a8078, origin: [0, 0.5], edge: true, capCenter: true }).obj);
      } else {
        // 等级灯：一排 max 颗，已经有的亮
        for (let i = 0; i < q.max; i++) lamp(gPlates, q.x + pix + 8 + i * 10, q.y + piy + pih / 2, 3, i < q.level ? color : 0x2a2228, i < q.level);
      }
    }
    parts.push(gPlates);
    // 铭牌悬停：写这是哪个部件、几级
    this.tip = new Tooltip(scene, 0);
    for (const q of plates) {
      const name = partLook(q.key).label;
      const label = q.key === 'core' ? `${name}  LV ${q.level}` : `${name}  ${q.level}/${q.max}`;
      parts.push(scene.add.rectangle(q.x * s, q.y * s, pl.width * s, pl.height * s, 0xffffff, 0.001).setOrigin(0).setInteractive()
        .on('pointerover', () => this.tip.show(label, q.x + pl.width / 2, q.y))
        .on('pointerout', () => this.tip.hide()));
    }

    // ———— 底下一排：五个核心属性徽章 + 三个机械改造图标，拿过的亮，下面一排小灯是等级 ————
    // 2026-11-27 Jacky：小灯跑到框外、图标压在框上；以后技能多了要能横着滚。所以这一排装在一个裁到框内腔的条里，
    // 放不下时滚轮 / 拖动横着滚，滚出去的部分被裁掉（看着就是滑进框下面）；鼠标停上去冒名牌
    const strip: { key: string; frame?: number; level: number; max: number; color: number; name: string }[] = [];
    book.pool.filter((u) => u.route === 'base').forEach((u) => {
      const f = UI.card.glyphFrame[u.id];
      if (f !== undefined && this.scene.textures.get(UI.card.glyphId).has(String(f))) strip.push({ key: UI.card.glyphId, frame: f, level: lv(u.id), max: u.levels.length, color: UI.card.color.base, name: u.levels[0].title });
    });
    book.pool.filter((u) => u.route === 'mod').forEach((u) => strip.push({
      key: `ui_mod_${u.id}_${Math.max(1, lv(u.id))}`, level: lv(u.id), max: u.levels.length, color: UI.card.color.mod,
      name: u.levels[Math.max(0, lv(u.id) - 1)].title,
    }));
    const cell = 32;
    const lampH = 7;
    const pad = 3;
    const view: Box = [sx + ix + pad, sy + iy + ih - pad - cell - lampH - 2, iw - pad * 2, cell + lampH + 2];
    this.stripView = view;
    const stripW = strip.length * cell + (strip.length - 1) * P.stripGap;
    this.stripMax = Math.max(0, stripW - view[2]);
    const stripX = this.stripMax > 0 ? view[0] : view[0] + Math.round((view[2] - stripW) / 2);
    const stripY = view[1] + 1;
    const sparts: Phaser.GameObjects.GameObject[] = [];
    const gStrip = scene.add.graphics();
    strip.forEach((e, i) => {
      const x = stripX + i * (cell + P.stripGap);
      if (!scene.textures.exists(e.key)) return;
      const o = scene.add.image(x * s, stripY * s, e.key, e.frame).setOrigin(0).setScale(s);
      if (e.level === 0) o.setTint(0x3a3230).setAlpha(0.8);
      sparts.push(o);
      const r = 1.5;
      const pitch = 5;
      const lx = x + cell / 2 - ((e.max - 1) * pitch) / 2;
      for (let k = 0; k < e.max; k++) lamp(gStrip, lx + k * pitch, stripY + cell + 3.5, r, k < e.level ? e.color : 0x2a2228, k < e.level);
      const label = `${e.name}  ${e.level}/${e.max}`;
      sparts.push(scene.add.rectangle(x * s, stripY * s, cell * s, (cell + lampH) * s, 0xffffff, 0.001).setOrigin(0).setInteractive()
        .on('pointerover', (p: Phaser.Input.Pointer) => {
          if (this.inView(p)) this.tip.show(label, x + cell / 2 - this.scrollX, stripY);
        })
        .on('pointerout', () => this.tip.hide()));
    });
    sparts.push(gStrip);
    this.stripC = scene.add.container(0, 0, sparts);
    const maskG = scene.make.graphics({}, false);
    maskG.fillStyle(0xffffff, 1).fillRect(view[0] * s, view[1] * s, view[2] * s, view[3] * s);
    this.stripC.setMask(maskG.createGeometryMask());
    this.maskG = maskG;
    parts.push(this.stripC);
    // 能滚时两头各一个小箭头（滚到头的那边暗）
    this.gArrows = scene.add.graphics();
    parts.push(this.gArrows);

    // ———— 右边铁板：压力表、三个按钮、设置 ————
    this.gauge = slot<[number, number, number]>(P.panelId, 'gauge', [74, 32, 14]);
    this.gauge = [px + this.gauge[0], py + this.gauge[1], this.gauge[2]];
    this.gNeedle = scene.add.graphics();
    parts.push(this.gNeedle);
    const [ux, uy, uw, uh] = slot<Box>(P.panelId, 'upper', [15, 64, 120, 102]);
    const bt = scene.textures.get(P.buttonId).get();
    const btnTotal = P.buttons.length * bt.height + (P.buttons.length - 1) * P.btnGap;
    P.buttons.forEach((label, i) => {
      const bx = px + ux + Math.round((uw - bt.width) / 2);
      const by = py + uy + Math.round((uh - btnTotal) / 2) + i * (bt.height + P.btnGap);
      const b = img(bx, by, P.buttonId, 0);
      const text = new PxText(scene, (bx + bt.width / 2) * s, (by + bt.height / 2) * s, label, { font: 'title', color: P.textColor, origin: [0.5, 0.5], capCenter: true });
      parts.push(text.obj);
      const index = this.items.length;
      b.setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => this.select(index))
        .on('pointerdown', () => this.activate(index));
      this.items.push({ kind: 'button', index: i, img: b, text });
    });
    const [lx, ly, lw] = slot<Box>(P.panelId, 'lower', [15, 179, 120, 104]);
    const tk = scene.textures.get(P.trackId).get();
    const [gx, gy, gw, gh] = slot<Box>(P.trackId, 'groove', [11, 6, 66, 4]);
    const [c0, c1] = slot<[number, number]>(P.trackId, 'cut', [26, 42]);
    const cutW = c1 - c0;
    const trackW = tk.width - cutW;
    const tg = scene.textures.get(P.toggleId).get();
    this.gFill = scene.add.graphics();
    SETTING_ROWS.forEach((row, i) => {
      const ry = py + ly + 4 + i * P.rowPitch;
      const cy = ry + Math.floor(tk.height / 2);
      const label = new PxText(scene, (px + lx + 3) * s, cy * s, P.labels[row.key] ?? row.label, { font: 'body', color: P.labelColor, origin: [0, 0.5], edge: true, capCenter: true });
      parts.push(label.obj);
      const index = this.items.length;
      const item: Item = { kind: row.kind === 'toggle' ? 'toggle' : 'slider', index: i, label };
      if (row.kind === 'toggle') {
        item.img = img(px + lx + lw - 3 - tg.width, cy - Math.floor(tg.height / 2), P.toggleId, 0);
      } else {
        // 滑条：空槽那帧，中间去掉一节分隔格（左段 [0, c0)，右段 [c1, 宽)），拼成 trackW 宽
        const tx0 = px + lx + lw - 3 - trackW;
        const ty0 = ry;
        img(tx0, ty0, P.trackId, 0).setCrop(0, 0, c0, tk.height);
        img(tx0 - cutW, ty0, P.trackId, 0).setCrop(c1, 0, tk.width - c1, tk.height);
        item.groove = [tx0 + gx, ty0 + gy, gw - cutW, gh];
        item.knob = scene.add.image(0, 0, P.knobId).setScale(s);
      }
      // 整行都能点；点在滑条上直接设值，按住拖
      const hit = scene.add.rectangle((px + lx) * s, (ry - 2) * s, lw * s, P.rowPitch * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
      hit.on('pointerover', () => this.select(index));
      hit.on('pointerdown', (p: Phaser.Input.Pointer) => {
        this.select(index);
        if (item.kind === 'toggle') this.change(1);
        else {
          this.dragRow = index;
          this.setFromPointer(item, p);
        }
      });
      parts.splice(1, 0, hit);
      this.items.push(item);
    });
    parts.push(this.gFill);
    for (const it of this.items) if (it.knob) parts.push(it.knob);
    parts.push(this.tip.obj);

    this.root = scene.add.container(0, 0, parts).setDepth(200);

    this.keyHandler = (e: KeyboardEvent) => {
      const k = e.key;
      if (k === 'ArrowUp' || k === 'w' || k === 'W') this.move(-1);
      else if (k === 'ArrowDown' || k === 's' || k === 'S') this.move(1);
      else if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.change(-1);
      else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.change(1);
      else if (k === 'Enter' || k === ' ') this.activate(this.cursor);
    };
    this.moveHandler = (p: Phaser.Input.Pointer) => {
      if (this.dragRow >= 0 && p.isDown) this.setFromPointer(this.items[this.dragRow], p);
      // 在技能条上按住拖：横着滚
      if (this.stripDrag && p.isDown) this.scrollTo(this.stripDrag.scroll - (p.x - this.stripDrag.x) / PIXEL.scale);
    };
    this.upHandler = () => {
      this.dragRow = -1;
      this.stripDrag = null;
    };
    this.downHandler = (p: Phaser.Input.Pointer) => {
      if (this.stripMax > 0 && this.inView(p)) this.stripDrag = { x: p.x, scroll: this.scrollX };
    };
    this.wheelHandler = (p: Phaser.Input.Pointer, _o: unknown, dx: number, dy: number) => {
      if (this.stripMax > 0 && this.inView(p)) this.scrollTo(this.scrollX + (Math.abs(dx) > Math.abs(dy) ? dx : dy) * 0.25);
    };
    scene.input.on('pointerdown', this.downHandler);
    scene.input.on('wheel', this.wheelHandler);
    scene.input.keyboard?.on('keydown', this.keyHandler);
    scene.input.on('pointermove', this.moveHandler);
    scene.input.on('pointerup', this.upHandler);
    // 直接重开 / 回主菜单时场景整个关掉，监听也要摘
    scene.events.once('shutdown', () => {
      scene.input.keyboard?.off('keydown', this.keyHandler);
      scene.input.off('pointermove', this.moveHandler);
      scene.input.off('pointerup', this.upHandler);
      scene.input.off('pointerdown', this.downHandler);
      scene.input.off('wheel', this.wheelHandler);
    });
    this.render();
    this.scrollTo(0);
    this.update(0);
  }

  /** 手柄：十字键 / 摇杆 + A（HudScene 按边沿转过来） */
  pad(dir: 'up' | 'down' | 'left' | 'right' | 'a'): void {
    if (dir === 'up') this.move(-1);
    else if (dir === 'down') this.move(1);
    else if (dir === 'left') this.change(-1);
    else if (dir === 'right') this.change(1);
    else this.activate(this.cursor);
  }

  update(dt: number): void {
    const N = UI.pause.needle;
    this.t += dt;
    const target = N.rest + Math.sin(this.t * N.trembleHz * Math.PI * 2) * N.tremble;
    if (dt > 0) {
      const steps = Math.max(1, Math.ceil(dt / (1 / 120)));
      const h = dt / steps;
      for (let i = 0; i < steps; i++) {
        this.vel += (N.stiffness * (target - this.angle) - N.damping * this.vel) * h;
        this.angle += this.vel * h;
      }
    }
    const a = Math.round(this.angle);
    if (a !== this.drawnAngle) {
      this.drawnAngle = a;
      const [gx, gy, len] = this.gauge;
      needle(this.gNeedle.clear(), gx, gy, len, a, N.color, N.tip, N.cap);
    }
  }

  destroy(): void {
    this.scene.input.keyboard?.off('keydown', this.keyHandler);
    this.scene.input.off('pointermove', this.moveHandler);
    this.scene.input.off('pointerup', this.upHandler);
    this.scene.input.off('pointerdown', this.downHandler);
    this.scene.input.off('wheel', this.wheelHandler);
    this.root.destroy();
    this.maskG.destroy();
  }

  /** 鼠标在技能条的可见范围里 */
  private inView(p: Phaser.Input.Pointer): boolean {
    const s = PIXEL.scale;
    const [x, y, w, h] = this.stripView;
    return p.x >= x * s && p.x < (x + w) * s && p.y >= y * s && p.y < (y + h) * s;
  }

  /** 技能条横着滚到 v（美术像素，0 = 最左）；按格子取整 */
  private scrollTo(v: number): void {
    this.scrollX = Math.round(Phaser.Math.Clamp(v, 0, this.stripMax));
    this.stripC.x = -this.scrollX * PIXEL.scale;
    this.tip.hide();
    // 两头的小箭头：还能往那边滚就亮
    const g = this.gArrows.clear();
    if (this.stripMax <= 0) return;
    const [x, y, w, h] = this.stripView;
    const cy = y + Math.floor(h / 2) - 4;
    const arrow = (ax: number, dir: number, on: boolean) => {
      const c = on ? UI.pause.line : UI.pause.lineDim;
      for (let i = 0; i < 4; i++) for (let j = -i; j <= i; j++) dot(g, ax + dir * (3 - i), cy + j, i === 3 || Math.abs(j) === i ? 0x000000 : c);
    };
    arrow(x + 1, -1, this.scrollX > 0);
    arrow(x + w - 2, 1, this.scrollX < this.stripMax);
  }

  // ————————————————————————————————————————————————

  private select(i: number): void {
    if (i === this.cursor) return;
    this.cursor = i;
    this.render();
  }

  private move(d: number): void {
    const n = this.items.length;
    this.cursor = (this.cursor + d + n) % n;
    this.render();
    this.act.tick();
  }

  private activate(i: number): void {
    const it = this.items[i];
    if (!it) return;
    if (it.kind === 'button') {
      if (it.index === 0) this.act.resume();
      else if (it.index === 1) this.act.restart();
      else this.act.menu();
    } else if (it.kind === 'toggle') {
      this.change(1);
    }
  }

  private change(d: number): void {
    const it = this.items[this.cursor];
    if (!it || it.kind === 'button') return;
    const row = SETTING_ROWS[it.index];
    const s = settings();
    if (row.kind === 'toggle') updateSettings({ [row.key]: !s[row.key] } as Partial<Settings>);
    else updateSettings({ [row.key]: Phaser.Math.Clamp(Math.round(((s[row.key] as number) + d * 0.1) * 10) / 10, 0, 1) } as Partial<Settings>);
    this.kick();
    this.render();
    this.act.changed(settings());
  }

  private setFromPointer(it: Item, p: Phaser.Input.Pointer): void {
    if (!it.groove) return;
    const s = PIXEL.scale;
    const [gx, , gw] = it.groove;
    const v = Phaser.Math.Clamp((p.x / s - gx) / gw, 0, 1);
    const row = SETTING_ROWS[it.index];
    const nv = Math.round(v * 10) / 10;
    if (settings()[row.key] === nv) return;
    updateSettings({ [row.key]: nv } as Partial<Settings>);
    this.kick();
    this.render();
    this.act.changed(settings());
  }

  /** 改设置时表针往高压那边冲一下 */
  private kick(): void {
    const N = UI.pause.needle;
    this.vel += (N.kick - N.rest) * 4;
  }

  private render(): void {
    const P = UI.pause;
    const s = settings();
    this.gFill.clear();
    this.items.forEach((it, i) => {
      const on = i === this.cursor;
      if (it.kind === 'button') {
        it.img!.setFrame(on ? 1 : 0);
        it.text!.color(on ? P.textSel : P.textColor);
        return;
      }
      it.label!.color(on ? P.labelSel : P.labelColor);
      const row = SETTING_ROWS[it.index];
      if (it.kind === 'toggle') {
        it.img!.setFrame(s[row.key] ? 1 : 0);
        return;
      }
      // 滑条填充：按满槽那帧的琥珀色，一列列画到值那里；槽里原来的分隔格位置画深一档
      const [gx, gy, gw, gh] = it.groove!;
      const v = s[row.key] as number;
      const n = Math.round(gw * v);
      const F = P.fill;
      for (let x = 0; x < n; x++) {
        const div = (x + 1) % 8 === 0 && x < gw - 1;
        for (let y = 0; y < gh; y++) {
          const c = div ? F.div : y === 0 ? F.hi : y === gh - 1 ? F.lo : F.body;
          dot(this.gFill, gx + x, gy + y, c);
        }
      }
      const sc = PIXEL.scale;
      it.knob!.setPosition((gx + Math.min(gw - 1, n) + 0.5) * sc, (gy + gh / 2) * sc);
    });
  }
}

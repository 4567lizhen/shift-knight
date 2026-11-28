import Phaser from 'phaser';
import { PIXEL } from '../../data/pixel';
import { UI } from '../../data/hud';
import { MAP } from '../../data/map';
import { BOSS, ENEMIES, SERPENT, SHIFT } from '../../data/balance';
import { BESTIARY, LEVELS, LEVEL_UI, type LevelDef } from '../../data/levels';
import { endlessUnlocked, enemyKnown, levelEnemies, levelKnown, levelPlayable } from '../../rules/levels';
import { progress } from '../progress';
import { displayScale } from '../assets';
import { AudioBus } from '../audioBus';
import { PxText } from '../pixelFont';
import { hoverCursor, setCursorMode } from '../cursor';
import { artBox } from '../hudLayout';
import { MenuBackdrop } from '../menuBackdrop';
import { Tooltip } from '../tooltip';

type Box = readonly [number, number, number, number];

interface ScrollView {
  level: LevelDef;
  root: Phaser.GameObjects.Container;
  x: number;
  playable: boolean;
  frame: Phaser.GameObjects.Graphics;
}

interface Btn {
  img: Phaser.GameObjects.Image | null;
  g: Phaser.GameObjects.Graphics | null;
  text: PxText;
  enabled: boolean;
  run: () => void;
}

/**
 * 关卡选择（2026-11-27 Jacky）：主菜单 START → 这里。四个竖挂的卷轴（封面 = 这一关的画 + 名字），点一个就展开，
 * 写这一关的地形、会出哪些敌人（一个个小方块，点开看详情）、BOSS、最高分，下面 PLAY / ENDLESS。
 * 解锁规则在 src/rules/levels.ts：教学关和第一关一直能玩，打通前一关解锁下一关；关卡信息进过才显示，敌人杀过才显示（没解锁的是黑剪影 + 锁）。
 * 美术（ui_lvl_*）到了就用图，没到画占位。键盘 ←→ 选、回车 / 空格打开和开打、E 无尽、Esc 收起 / 回主菜单；短按 Shift 也是换下一个。
 */
export class LevelSelectScene extends Phaser.Scene {
  private scrolls: ScrollView[] = [];
  private cursor = 1;
  private sheet: Phaser.GameObjects.Container | null = null;
  private sheetT = 0;
  private sheetMask: Phaser.GameObjects.Graphics | null = null;
  private card: Phaser.GameObjects.Container | null = null;
  private buttons: Btn[] = [];
  private bus!: AudioBus;
  private tip!: Tooltip;
  private backdrop: MenuBackdrop | null = null;
  private leaving = false;
  private shiftDownAt = -1;
  private padPrev = { left: false, right: false, a: false, b: false };

  constructor() {
    super('levels');
  }

  create(): void {
    const s = PIXEL.scale;
    const L = LEVEL_UI;
    const { width, height } = this.scale;
    this.scrolls = [];
    this.sheet = null;
    this.card = null;
    this.buttons = [];
    this.leaving = false;
    this.bus = new AudioBus(this);
    setCursorMode(this, 'menu');
    this.backdrop = MenuBackdrop.create(this);
    if (!this.backdrop) this.add.rectangle(0, 0, width, height, 0x14100e, 1).setOrigin(0);
    this.add.rectangle(0, 0, width, height, 0x000000, L.dim).setOrigin(0).setDepth(1);
    new PxText(this, width / 2, L.titleY * s, 'CHOOSE A FLOOR', { font: 'title', color: UI.accent, origin: [0.5, 0.5], edge: true, capCenter: true }).setDepth(2);
    this.tip = new Tooltip(this, 50);
    // 左上角返回
    const back = new PxText(this, 10 * s, L.titleY * s, '< MENU', { font: 'body', color: L.dimInk, origin: [0, 0.5], edge: true, capCenter: true }).setDepth(2);
    back.obj.setInteractive({ cursor: hoverCursor() })
      .on('pointerover', () => back.color(L.ink))
      .on('pointerout', () => back.color(L.dimInk))
      .on('pointerdown', () => this.toMenu());

    const p = progress();
    const W = width / s;
    const total = LEVELS.length * L.scroll.w + (LEVELS.length - 1) * L.scroll.gap;
    const x0 = Math.round((W - total) / 2);
    LEVELS.forEach((lv, i) => this.scrolls.push(this.buildScroll(lv, x0 + i * (L.scroll.w + L.scroll.gap), levelPlayable(lv.id, p))));
    // 默认选第一个还没打通、能玩的关
    const firstOpen = LEVELS.find((lv) => levelPlayable(lv.id, p) && !p.cleared.includes(lv.id));
    this.cursor = firstOpen ? firstOpen.id : 1;
    this.refreshScrolls();

    this.bus.playMusic('music_menu');
    const kb = this.input.keyboard!;
    kb.on('keydown', (e: KeyboardEvent) => this.onKey(e));
    kb.on('keyup-SHIFT', () => this.onShiftUp());
    this.events.once('shutdown', () => this.bus.destroy());
    this.cameras.main.fadeIn(200, 0, 0, 0);
  }

  override update(_t: number, deltaMs: number): void {
    const dt = Math.min(deltaMs / 1000, 0.1);
    this.backdrop?.update(dt);
    // 展开动画：从中间往两边一格格露出来
    if (this.sheet && this.sheetMask && this.sheetT < 1) {
      this.sheetT = Math.min(1, this.sheetT + dt / LEVEL_UI.sheet.openSec);
      this.drawSheetMask();
    }
    this.pollPad();
  }

  // ———————————————————————————— 收起的卷轴 ————————————————————————————

  private buildScroll(lv: LevelDef, x: number, playable: boolean): ScrollView {
    const s = PIXEL.scale;
    const L = LEVEL_UI.scroll;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const hasArt = this.textures.exists(L.id);
    const [px, py, pw, ph] = L.paint;
    // 封面画（垫在卷轴框下面）
    if (this.textures.exists(lv.coverId)) {
      parts.push(this.add.image(px * s, py * s, lv.coverId).setOrigin(0).setScale(displayScale(this, lv.coverId)));
    } else {
      parts.push(this.placeholderCover(lv, px, py, pw, ph));
    }
    if (hasArt) {
      parts.push(this.add.image(0, 0, L.id).setOrigin(0).setScale(displayScale(this, L.id)));
    } else {
      parts.push(this.placeholderScrollFrame());
    }
    // 名字
    const [nx, ny, nw, nh] = L.plate;
    parts.push(new PxText(this, (nx + nw / 2) * s, (ny + nh / 2) * s, lv.tutorial ? 'TUTORIAL' : lv.name.replace(/^THE /, ''), {
      font: 'body', color: LEVEL_UI.ink, origin: [0.5, 0.5], edge: true, capCenter: true,
    }).obj);
    // 没解锁：压暗 + 锁
    if (!playable) {
      parts.push(this.add.rectangle(px * s, py * s, pw * s, ph * s, 0x000000, 0.6).setOrigin(0));
      const lock = this.lockImage((px + pw / 2) * s, (py + ph / 2) * s);
      if (lock) parts.push(lock);
    }
    // 最高分（打过才有）
    const best = Math.max(progress().best[`${lv.id}:normal`] ?? 0, progress().best[`${lv.id}:endless`] ?? 0);
    if (best > 0) parts.push(new PxText(this, (L.w / 2) * s, (L.h + 8) * s, `BEST ${best}`, { font: 'body', color: LEVEL_UI.dimInk, origin: [0.5, 0.5], edge: true, capCenter: true }).obj);
    // 打通过：右上角一枚印章（借教学关的盖章图最后一帧）
    if (progress().cleared.includes(lv.id) && this.textures.exists('ui_tut_stamp')) {
      const n = this.textures.get('ui_tut_stamp').frameTotal - 1;
      parts.push(this.add.image((L.w - 14) * s, (py + 10) * s, 'ui_tut_stamp', Math.max(0, n - 1)).setScale(s));
    }
    const sel = this.add.graphics();
    parts.push(sel);
    const root = this.add.container(x * s, L.y * s, parts).setDepth(3);
    const hit = this.add.rectangle(x * s, L.y * s, L.w * s, L.h * s, 0xffffff, 0.001).setOrigin(0).setDepth(4).setInteractive({ cursor: hoverCursor() });
    const view: ScrollView = { level: lv, root, x, playable, frame: sel };
    hit.on('pointerover', () => {
      if (this.sheet || this.cursor === lv.id) return;
      this.cursor = lv.id;
      this.refreshScrolls();
      this.bus.sfx('sfx_ui_move', { volume: 0.5 });
    });
    hit.on('pointerdown', () => {
      if (this.sheet) return;
      this.cursor = lv.id;
      this.openSheet();
    });
    return view;
  }

  /** 选中的卷轴往上提一点、外面一圈金边 */
  private refreshScrolls(): void {
    const s = PIXEL.scale;
    const L = LEVEL_UI.scroll;
    for (const v of this.scrolls) {
      const on = v.level.id === this.cursor;
      v.root.setY((L.y - (on ? L.lift : 0)) * s);
      // 选中：画面区外一圈金边（卷轴框自己有黑边，金边套在画面上）
      v.frame.clear();
      if (on) {
        const [px, py, pw, ph] = L.paint;
        v.frame.lineStyle(s, UI.accent, 1).strokeRect((px - 1.5) * s, (py - 1.5) * s, (pw + 3) * s, (ph + 3) * s);
      }
    }
  }

  // ———————————————————————————— 展开的卷轴 ————————————————————————————

  private openSheet(): void {
    const lv = LEVELS[this.cursor];
    const v = this.scrolls[this.cursor];
    if (!v.playable) {
      this.sfx('sfx_ui_locked', 'sfx_heat_warning', 0.6);
      this.tweens.add({ targets: v.root, x: { from: v.root.x - 6, to: v.root.x }, duration: 180, ease: 'Bounce.Out' });
      return;
    }
    this.sfx('sfx_scroll_open', 'sfx_ui_confirm', 0.9);
    const s = PIXEL.scale;
    const S = LEVEL_UI.sheet;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const sx = Math.round((W - S.w) / 2);
    const sy = Math.round((H - S.h) / 2) + 6;
    const parts: Phaser.GameObjects.GameObject[] = [];
    parts.push(this.add.rectangle(-sx * s, -sy * s, this.scale.width, this.scale.height, 0x000000, 0.55).setOrigin(0).setInteractive().on('pointerdown', () => this.closeSheet()));
    if (this.textures.exists(S.id)) parts.push(this.add.image(0, 0, S.id).setOrigin(0).setScale(displayScale(this, S.id)).setInteractive());
    else parts.push(this.placeholderSheet());
    const [cx, cy, cw, ch] = S.content;
    const p = progress();
    const known = levelKnown(lv.id, p);
    const ink = LEVEL_UI.ink;
    const text = (x: number, y: number, t: string, o: ConstructorParameters<typeof PxText>[4] = {}) => {
      const pt = new PxText(this, x * s, y * s, t, { font: 'body', color: ink, origin: [0, 0], ...o });
      parts.push(pt.obj);
      return pt;
    };
    // 标题
    text(cx + cw / 2, cy + 8, lv.name, { font: 'title', color: lv.color, origin: [0.5, 0.5], edge: true, capCenter: true });
    // 左栏：地形
    const lx = cx + 4;
    const ty = cy + 24;
    text(lx, ty, 'TERRAIN', { color: UI.accent });
    const tw = 150;
    const th = 84;
    if (known && this.textures.exists(lv.terrainId)) {
      parts.push(this.add.image(lx * s, (ty + 12) * s, lv.terrainId).setOrigin(0).setScale(displayScale(this, lv.terrainId)));
    } else {
      parts.push(known ? this.placeholderCover(lv, lx, ty + 12, tw, th) : this.unknownBox(lx, ty + 12, tw, th));
    }
    text(lx, ty + 12 + th + 6, known ? lv.terrain : 'Enter this floor once to learn more about it.', { maxWidth: tw * s, lineSpacing: 1, color: known ? ink : LEVEL_UI.dimInk });
    // 右栏：敌人、BOSS
    const rx = lx + tw + 18;
    text(rx, ty, 'ENEMIES', { color: UI.accent });
    const kinds = lv.tutorial ? ['dummy'] : levelEnemies(MAP.difficulty[lv.floor - 1].timeOffset, MAP.floorSec, ENEMIES as unknown as Record<string, { appearAt: number; weight: number; fadeTo?: number; floors?: readonly number[] }>, lv.floor);
    const T = LEVEL_UI.tile;
    const perRow = 6;
    kinds.forEach((k, i) => {
      const x = rx + (i % perRow) * (T.size + T.gap);
      const y = ty + 12 + Math.floor(i / perRow) * (T.size + T.gap);
      parts.push(...this.enemyTile(k, x, y, T.size, T.inner, enemyKnown(k, p), lv));
    });
    if (!lv.tutorial) {
      const by = ty + 12 + Math.ceil(kinds.length / perRow) * (T.size + T.gap) + 8;
      text(rx, by, 'BOSS', { color: UI.accent });
      const B = LEVEL_UI.bossTile;
      parts.push(...this.enemyTile(lv.boss, rx, by + 12, B.size, B.inner, enemyKnown(lv.boss, p), lv));
      // 最高分
      const bn = p.best[`${lv.id}:normal`] ?? 0;
      const be = p.best[`${lv.id}:endless`] ?? 0;
      text(rx + B.size + 14, by + 16, `BEST  ${bn || '-'}`, { color: bn ? ink : LEVEL_UI.dimInk });
      text(rx + B.size + 14, by + 30, `ENDLESS  ${be || '-'}`, { color: be ? ink : LEVEL_UI.dimInk });
    }
    // 下面的按钮
    this.buttons = [];
    const labels: [string, boolean, () => void][] = [['PLAY', true, () => this.play(lv.id, 'normal')]];
    if (!lv.tutorial) labels.push(['ENDLESS', endlessUnlocked(lv.id, p), () => this.play(lv.id, 'endless')]);
    labels.push(['BACK', true, () => this.closeSheet()]);
    const bw = 112;
    const bh = 27;
    const gap = LEVEL_UI.button.gap;
    const bx0 = Math.round(cx + cw / 2 - (labels.length * bw + (labels.length - 1) * gap) / 2);
    const by = cy + ch - bh - 2;
    labels.forEach(([label, enabled, run], i) => {
      const bx = bx0 + i * (bw + gap);
      const has = this.textures.exists(LEVEL_UI.button.id);
      const img = has ? this.add.image(bx * s, by * s, LEVEL_UI.button.id, 0).setOrigin(0).setScale(s) : null;
      const g = has ? null : this.add.graphics();
      if (img) parts.push(img);
      if (g) parts.push(g);
      const t = new PxText(this, (bx + bw / 2) * s, (by + bh / 2) * s, label, { font: 'title', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
      parts.push(t.obj);
      const b: Btn = { img, g, text: t, enabled, run };
      const target = (img ?? this.add.rectangle(bx * s, by * s, bw * s, bh * s, 0xffffff, 0.001).setOrigin(0)) as Phaser.GameObjects.GameObject;
      if (!img) parts.push(target);
      (target as Phaser.GameObjects.Image).setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => this.paintButton(b, true))
        .on('pointerout', () => this.paintButton(b, false))
        .on('pointerdown', () => this.pressButton(b));
      if (!enabled) {
        const lock = this.lockImage((bx + bw - 12) * s, (by + bh / 2) * s);
        if (lock) parts.push(lock);
        (target as Phaser.GameObjects.Image).on('pointerover', () => this.tip.show('BEAT THIS FLOOR FIRST', bx + bw / 2, by));
        (target as Phaser.GameObjects.Image).on('pointerout', () => this.tip.hide());
      }
      this.paintButton(b, false, bx, by, bw, bh);
      this.buttons.push(b);
    });
    this.sheet = this.add.container(sx * s, sy * s, parts).setDepth(20);
    this.sheetMask = this.make.graphics({}, false);
    this.sheet.setMask(this.sheetMask.createGeometryMask());
    this.sheetT = 0;
    this.drawSheetMask();
  }

  /** 展开：遮罩从中间往两边按美术像素一格格变宽（卷轴两头的轴跟着露出来） */
  private drawSheetMask(): void {
    if (!this.sheet || !this.sheetMask) return;
    const s = PIXEL.scale;
    const S = LEVEL_UI.sheet;
    const k = 1 - Math.pow(1 - this.sheetT, 3);
    const half = Math.max(6, Math.round((S.w / 2) * k));
    const cx = this.sheet.x / s + S.w / 2;
    this.sheetMask.clear().fillStyle(0xffffff, 1);
    if (this.sheetT >= 1) {
      this.sheetMask.fillRect(0, 0, this.scale.width, this.scale.height);
      return;
    }
    this.sheetMask.fillRect(Math.round(cx - half) * s, 0, half * 2 * s, this.scale.height);
  }

  private closeSheet(): void {
    if (!this.sheet) return;
    this.closeCard();
    this.sfx('sfx_scroll_close', 'sfx_ui_move', 0.7);
    this.tip.hide();
    this.sheet.destroy();
    this.sheetMask?.destroy();
    this.sheet = null;
    this.sheetMask = null;
    this.buttons = [];
  }

  // ———————————————————————————— 敌人方块和详情卡 ————————————————————————————

  /** 一个敌人小方块：框 + 框里这只怪的图（原大小，裁在框里，看头身那一块）；没解锁 = 黑剪影 + 锁 */
  private enemyTile(kind: string, x: number, y: number, size: number, inner: number, known: boolean, lv: LevelDef): Phaser.GameObjects.GameObject[] {
    const s = PIXEL.scale;
    const out: Phaser.GameObjects.GameObject[] = [];
    const boss = kind === 'boss' || kind === 'serpent';
    const frameId = boss ? LEVEL_UI.bossTile.id : LEVEL_UI.tile.id;
    const bg = this.add.graphics();
    out.push(bg);
    bg.fillStyle(0x000000, 1).fillRect(x * s, y * s, size * s, size * s);
    bg.fillStyle(0x1a1214, 1).fillRect((x + 1) * s, (y + 1) * s, (size - 2) * s, (size - 2) * s);
    const tex = LEVEL_UI.enemyTex[kind] ?? `enemy_${kind}`;
    if (this.textures.exists(tex)) {
      const [bx0, by0, bx1, by1] = artBox(this, tex);
      const ccx = Math.round((bx0 + bx1) / 2);
      const ccy = Math.round((by0 + by1) / 2);
      const pad = Math.round((size - inner) / 2);
      const img = this.add.image((x + pad) * s, (y + pad) * s, tex, 0).setOrigin(0).setScale(s);
      // 裁到框里：以看得见的部分正中为中心，取 inner × inner
      const fx = Math.max(0, ccx - Math.floor(inner / 2));
      const fy = Math.max(0, Math.min(ccy - Math.floor(inner / 2), by1 - inner));
      img.setPosition((x + pad - fx) * s, (y + pad - fy) * s).setCrop(fx, fy, inner, inner);
      if (!known) img.setTintFill(0x050505);
      out.push(img);
    }
    if (this.textures.exists(frameId)) out.push(this.add.image(x * s, y * s, frameId).setOrigin(0).setScale(displayScale(this, frameId)));
    else {
      const f = this.add.graphics();
      f.lineStyle(s, boss ? UI.accent : LEVEL_UI.brass, 1).strokeRect((x + 0.5) * s, (y + 0.5) * s, (size - 1) * s, (size - 1) * s);
      out.push(f);
    }
    if (!known) {
      const lock = this.lockImage((x + size / 2) * s, (y + size / 2) * s);
      if (lock) out.push(lock);
    }
    const hl = this.add.graphics();
    out.push(hl);
    const hit = this.add.rectangle(x * s, y * s, size * s, size * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    out.push(hit);
    const name = known ? BESTIARY[kind]?.name ?? kind : '???';
    hit.on('pointerover', () => {
      hl.clear().lineStyle(s, UI.accent, 1).strokeRect((x - 0.5) * s, (y - 0.5) * s, (size + 1) * s, (size + 1) * s);
      this.tip.show(name, (this.sheet?.x ?? 0) / s + x + size / 2, (this.sheet?.y ?? 0) / s + y);
    });
    hit.on('pointerout', () => {
      hl.clear();
      this.tip.hide();
    });
    hit.on('pointerdown', () => {
      if (!known) {
        this.sfx('sfx_ui_locked', 'sfx_heat_warning', 0.5);
        return;
      }
      this.sfx('sfx_ui_tile', 'sfx_ui_move', 0.8);
      this.openCard(kind, lv);
    });
    return out;
  }

  /** 敌人详情卡：大图（原大小）+ 名字 + 一句话 + 生命 / 速度 / 伤害 */
  private openCard(kind: string, lv: LevelDef): void {
    this.closeCard();
    const s = PIXEL.scale;
    const C = LEVEL_UI.card;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const x = Math.round((W - C.w) / 2);
    const y = Math.round((H - C.h) / 2);
    const parts: Phaser.GameObjects.GameObject[] = [];
    parts.push(this.add.rectangle(0, 0, this.scale.width, this.scale.height, 0x000000, 0.4).setOrigin(0).setInteractive().on('pointerdown', () => this.closeCard()));
    if (this.textures.exists(C.id)) parts.push(this.add.image(x * s, y * s, C.id).setOrigin(0).setScale(displayScale(this, C.id)));
    else {
      const g = this.add.graphics();
      g.fillStyle(0x000000, 1).fillRect((x - 1) * s, (y - 1) * s, (C.w + 2) * s, (C.h + 2) * s);
      g.fillStyle(LEVEL_UI.brass, 1).fillRect(x * s, y * s, C.w * s, C.h * s);
      g.fillStyle(LEVEL_UI.parchment, 1).fillRect((x + 2) * s, (y + 2) * s, (C.w - 4) * s, (C.h - 4) * s);
      parts.push(g);
    }
    const info = BESTIARY[kind] ?? { name: kind, blurb: '' };
    const tex = LEVEL_UI.enemyTex[kind] ?? `enemy_${kind}`;
    const pic = 84;
    if (this.textures.exists(tex)) {
      const [bx0, by0, bx1, by1] = artBox(this, tex);
      const bw = bx1 - bx0;
      const bh = by1 - by0;
      const img = this.add.image(0, 0, tex, 0).setOrigin(0).setScale(s);
      // 放在左半边正中；太大就裁
      const cw = Math.min(bw, pic);
      const ch = Math.min(bh, pic + 20);
      const ox = bx0 + Math.floor((bw - cw) / 2);
      const oy = by0 + Math.floor((bh - ch) / 2);
      img.setCrop(ox, oy, cw, ch).setPosition((x + 8 + Math.floor((pic - cw) / 2) - ox) * s, (y + 22 + Math.floor((pic + 20 - ch) / 2) - oy) * s);
      parts.push(img);
    }
    const ink = LEVEL_UI.ink;
    parts.push(new PxText(this, (x + C.w / 2) * s, (y + 11) * s, info.name.toUpperCase(), { font: 'title', color: UI.accent, origin: [0.5, 0.5], edge: true, capCenter: true }).obj);
    const tx = x + 8 + pic + 8;
    const tw = C.w - (pic + 24);
    parts.push(new PxText(this, tx * s, (y + 24) * s, info.blurb, { font: 'body', color: ink, origin: [0, 0], maxWidth: tw * s, lineSpacing: 1 }).obj);
    const diff = lv.tutorial ? null : MAP.difficulty[lv.floor - 1];
    const spec = kind === 'boss' || kind === 'serpent' ? null : ENEMIES[kind as keyof typeof ENEMIES];
    const serp = kind === 'serpent';
    const hp = Math.round(spec ? spec.hp * (diff?.hpMul ?? 1) : serp ? (SERPENT.segs * SERPENT.segHp + SERPENT.headHp) * (diff?.hpMul ?? 1) : BOSS.hp * (diff?.bossHpMul ?? 1));
    const speed = spec ? spec.speed : serp ? SERPENT.speed : BOSS.speed;
    const dmg = spec ? spec.contactDamage : serp ? SERPENT.contactHead : BOSS.contactDamage;
    const killed = progress().kills[kind] ?? 0;
    const stats = [`HP ${hp}`, `SPEED ${speed}`, `DAMAGE ${dmg}`, `DEFEATED ${killed}`];
    parts.push(new PxText(this, tx * s, (y + C.h - 48) * s, stats.join('\n'), { font: 'body', color: LEVEL_UI.dimInk, origin: [0, 0], lineSpacing: 1 }).obj);
    this.card = this.add.container(0, 0, parts).setDepth(40);
  }

  private closeCard(): void {
    this.card?.destroy();
    this.card = null;
  }

  // ———————————————————————————— 按钮、输入 ————————————————————————————

  private paintButton(b: Btn, on: boolean, x?: number, y?: number, w?: number, h?: number): void {
    const s = PIXEL.scale;
    if (b.img) b.img.setFrame(on && b.enabled ? 1 : 0).setAlpha(b.enabled ? 1 : 0.55);
    if (b.g && x !== undefined && y !== undefined && w !== undefined && h !== undefined) {
      b.g.clear();
      b.g.fillStyle(0x000000, 1).fillRect((x - 1) * s, (y - 1) * s, (w + 2) * s, (h + 2) * s);
      b.g.fillStyle(LEVEL_UI.brass, 1).fillRect(x * s, y * s, w * s, h * s);
      b.g.fillStyle(0x2a1e1a, 1).fillRect((x + 2) * s, (y + 2) * s, (w - 4) * s, (h - 4) * s);
    }
    b.text.color(on && b.enabled ? UI.pause.textSel : b.enabled ? UI.pause.textColor : LEVEL_UI.dimInk);
    if (b.g) b.g.setAlpha(b.enabled ? 1 : 0.55);
  }

  private pressButton(b: Btn): void {
    if (!b.enabled) {
      this.sfx('sfx_ui_locked', 'sfx_heat_warning', 0.5);
      return;
    }
    b.run();
  }

  private play(level: number, mode: 'normal' | 'endless'): void {
    if (this.leaving) return;
    this.leaving = true;
    this.bus.sfx('sfx_ui_confirm');
    this.bus.stopMusic();
    const cam = this.cameras.main;
    cam.fadeOut(220, 0, 0, 0);
    cam.once(Phaser.Cameras.Scene2D.Events.FADE_OUT_COMPLETE, () => this.scene.start('game', { level, mode }));
  }

  private toMenu(): void {
    if (this.leaving) return;
    this.leaving = true;
    this.scene.start('menu');
  }

  private move(d: number): void {
    if (this.sheet) return;
    const n = LEVELS.length;
    this.cursor = (this.cursor + d + n) % n;
    this.refreshScrolls();
    this.bus.sfx('sfx_ui_move', { volume: 0.6 });
  }

  private onKey(e: KeyboardEvent): void {
    const k = e.key;
    if (k === 'Shift') {
      if (!e.repeat && this.shiftDownAt < 0) this.shiftDownAt = this.time.now;
      return;
    }
    if (k === 'Escape') {
      if (this.card) this.closeCard();
      else if (this.sheet) this.closeSheet();
      else this.toMenu();
      return;
    }
    if (this.card) {
      if (k === 'Enter' || k === ' ') this.closeCard();
      return;
    }
    if (this.sheet) {
      if (k === 'Enter' || k === ' ') this.pressButton(this.buttons[0]);
      else if ((k === 'e' || k === 'E') && this.buttons.length > 2) this.pressButton(this.buttons[1]);
      return;
    }
    if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.move(-1);
    else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.move(1);
    else if (k === 'Enter' || k === ' ') this.openSheet();
  }

  /** Shift：短按换下一个卷轴 / 收起；长按打开 / 开打（游戏里 Shift 是唯一的功能键） */
  private onShiftUp(): void {
    if (this.shiftDownAt < 0) return;
    const held = (this.time.now - this.shiftDownAt) / 1000;
    this.shiftDownAt = -1;
    const long = held >= SHIFT.holdThresholdSec;
    if (this.card) this.closeCard();
    else if (this.sheet) {
      if (long) this.pressButton(this.buttons[0]);
      else this.closeSheet();
    } else if (long) this.openSheet();
    else this.move(1);
  }

  private pollPad(): void {
    const pad = this.input.gamepad?.pad1;
    if (!pad) return;
    const now = { left: pad.left || pad.leftStick.x < -0.6, right: pad.right || pad.leftStick.x > 0.6, a: pad.A, b: pad.B };
    const edge = (k: keyof typeof now) => now[k] && !this.padPrev[k];
    if (edge('left')) this.move(-1);
    if (edge('right')) this.move(1);
    if (edge('a')) {
      if (this.card) this.closeCard();
      else if (this.sheet) this.pressButton(this.buttons[0]);
      else this.openSheet();
    }
    if (edge('b')) {
      if (this.card) this.closeCard();
      else if (this.sheet) this.closeSheet();
      else this.toMenu();
    }
    this.padPrev = now;
  }

  private sfx(id: string, fallback: string, volume: number): void {
    this.bus.sfx(this.bus.has(id) ? id : fallback, { volume });
  }

  // ———————————————————————————— 占位（美术没到之前） ————————————————————————————

  private lockImage(x: number, y: number): Phaser.GameObjects.Image | null {
    const L = LEVEL_UI.lock;
    if (this.textures.exists(L.id)) return this.add.image(x, y, L.id).setScale(displayScale(this, L.id));
    if (this.textures.exists(L.fallbackId)) return this.add.image(x, y, L.fallbackId, L.fallbackFrame).setScale(PIXEL.scale);
    return null;
  }

  /** 封面占位：这一关的代表色从上往下一条条变暗 */
  private placeholderCover(lv: LevelDef, x: number, y: number, w: number, h: number): Phaser.GameObjects.Graphics {
    const s = PIXEL.scale;
    const g = this.add.graphics();
    const bands = 8;
    const c = Phaser.Display.Color.IntegerToColor(lv.color);
    for (let i = 0; i < bands; i++) {
      const k = 0.15 + 0.35 * (1 - i / bands);
      g.fillStyle(Phaser.Display.Color.GetColor(c.red * k, c.green * k, c.blue * k), 1);
      const y0 = Math.round((h * i) / bands);
      const y1 = Math.round((h * (i + 1)) / bands);
      g.fillRect(x * s, (y + y0) * s, w * s, (y1 - y0) * s);
    }
    return g;
  }

  private unknownBox(x: number, y: number, w: number, h: number): Phaser.GameObjects.GameObject {
    const s = PIXEL.scale;
    const g = this.add.graphics();
    g.fillStyle(0x0c0a0a, 1).fillRect(x * s, y * s, w * s, h * s);
    g.lineStyle(s, 0x3a3028, 1).strokeRect((x + 0.5) * s, (y + 0.5) * s, (w - 1) * s, (h - 1) * s);
    const t = new PxText(this, (x + w / 2) * s, (y + h / 2) * s, '?', { font: 'title', color: 0x5a5048, origin: [0.5, 0.5], capCenter: true });
    return this.add.container(0, 0, [g, t.obj]);
  }

  /** 卷轴框占位：上下两根木轴（两头黄铜帽）、两边细边、下面铭牌 */
  private placeholderScrollFrame(): Phaser.GameObjects.Graphics {
    const s = PIXEL.scale;
    const L = LEVEL_UI.scroll;
    const g = this.add.graphics();
    const rod = (y: number) => {
      g.fillStyle(0x000000, 1).fillRect(0, (y - 1) * s, L.w * s, 12 * s);
      g.fillStyle(LEVEL_UI.wood, 1).fillRect(4 * s, y * s, (L.w - 8) * s, 10 * s);
      g.fillStyle(LEVEL_UI.brass, 1).fillRect(0, y * s, 6 * s, 10 * s).fillRect((L.w - 6) * s, y * s, 6 * s, 10 * s);
    };
    const [px, py, pw, ph] = L.paint;
    g.lineStyle(s, 0x000000, 1).strokeRect((px - 0.5) * s, (py - 0.5) * s, (pw + 1) * s, (ph + 1) * s);
    rod(py - 12);
    rod(py + ph + 2);
    const [nx, ny, nw, nh] = L.plate as Box;
    g.fillStyle(0x000000, 1).fillRect((nx - 1) * s, (ny - 1) * s, (nw + 2) * s, (nh + 2) * s);
    g.fillStyle(LEVEL_UI.brass, 1).fillRect(nx * s, ny * s, nw * s, nh * s);
    g.fillStyle(0x2a1e1a, 1).fillRect((nx + 2) * s, (ny + 2) * s, (nw - 4) * s, (nh - 4) * s);
    return g;
  }

  /** 展开的卷轴占位：深色纸面 + 黄铜边 + 左右木轴 */
  private placeholderSheet(): Phaser.GameObjects.Graphics {
    const s = PIXEL.scale;
    const S = LEVEL_UI.sheet;
    const g = this.add.graphics();
    g.fillStyle(0x000000, 1).fillRect(8 * s, 0, (S.w - 16) * s, S.h * s);
    g.fillStyle(LEVEL_UI.brass, 1).fillRect(9 * s, 1 * s, (S.w - 18) * s, (S.h - 2) * s);
    g.fillStyle(LEVEL_UI.parchment, 1).fillRect(11 * s, 3 * s, (S.w - 22) * s, (S.h - 6) * s);
    for (const x of [0, S.w - 16]) {
      g.fillStyle(0x000000, 1).fillRect(x * s, -6 * s, 16 * s, (S.h + 12) * s);
      g.fillStyle(LEVEL_UI.wood, 1).fillRect((x + 1) * s, -5 * s, 14 * s, (S.h + 10) * s);
      g.fillStyle(LEVEL_UI.brass, 1).fillRect((x + 1) * s, -5 * s, 14 * s, 5 * s).fillRect((x + 1) * s, S.h * s, 14 * s, 5 * s);
    }
    return g;
  }
}

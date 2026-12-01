import Phaser from 'phaser';
import { BACKPACK_LOOK, BACKPACK_PAGE } from '../data/backpacks';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { BACKPACK_SLOTS, equippedPack, packUnlocked, packWearable } from '../rules/backpack';
import { ART } from './assets';
import { hoverCursor } from './cursor';
import { PxText } from './pixelFont';
import { progress, updateProgress } from './progress';

type Box = [number, number, number, number];

/** 素材清单里写的位置；没写就用默认的 */
function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as Record<string, unknown> | undefined)?.[key];
  return (v as T | undefined) ?? def;
}

interface Row {
  id: string;
  frame: Phaser.GameObjects.Rectangle;
  name: PxText;
  state: PxText;
  icon: Phaser.GameObjects.Image | null;
}

/**
 * 背包界面（docs/设计/模块化改造方案.md 第 4 步；从关卡选择右下角进）：换背包、以后在这里升级每个背包。
 * 全按数据画：背包的顺序和解锁条件在 BACKPACK_SLOTS（src/rules/backpack/），名字、介绍、图在 BACKPACK_LOOK，位置在 BACKPACK_PAGE。
 * 加一个背包不用改这里。左边一列背包（背着的 / 能背的 / 没解锁的写解锁条件），右边是选中那个的名字、介绍、背上按钮、它自己的升级栏
 * （每个背包的局外升级等 Jacky 定，现在是空位）。
 * 现在是样子先行的版本：图全是现有的（关卡选择的钢板、标题牌、返回键、菜单按钮、升级卡的背包剖面），Jacky 点头后再请美术会话出正式的。
 * 键盘：↑↓ 选、回车背上、Esc 返回。
 */
export class BackpackPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly rows: Row[] = [];
  private cursor = 0;
  private readonly title: PxText;
  private readonly blurb: PxText;
  private readonly status: PxText;
  private readonly upgrades: PxText;
  private readonly equipBtn: Phaser.GameObjects.Image | Phaser.GameObjects.Rectangle;
  private readonly equipText: PxText;
  private readonly big: Phaser.GameObjects.Image | null;
  private readonly bigBox: Phaser.GameObjects.Rectangle;
  private readonly bigMark: PxText;

  constructor(private readonly scene: Phaser.Scene, private readonly o: { depth?: number; onBack: () => void; sfx?: (id: string) => void }) {
    const P = BACKPACK_PAGE;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const W = width / s;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const has = (id: string): boolean => scene.textures.exists(id);
    const img = (x: number, y: number, id: string, frame?: number): Phaser.GameObjects.Image => {
      const im = scene.add.image(x * s, y * s, id, frame).setOrigin(0).setScale(s);
      parts.push(im);
      return im;
    };
    const text = (x: number, y: number, t: string, color: number, o2: { origin?: [number, number]; font?: 'title' | 'body'; maxWidth?: number } = {}): PxText => {
      const p = new PxText(scene, x * s, y * s, t, { font: o2.font ?? 'body', color, origin: o2.origin ?? [0, 0], capCenter: true, maxWidth: o2.maxWidth ? o2.maxWidth * s : undefined });
      parts.push(p.obj);
      return p;
    };

    parts.push(scene.add.rectangle(0, 0, width, height, 0x07060a, P.dim).setOrigin(0).setInteractive());
    // 钢板
    const sheetW = has(P.sheetId) ? scene.textures.get(P.sheetId).get().width : 549;
    const x0 = Math.round((W - sheetW) / 2);
    const y0 = P.sheetY;
    if (has(P.sheetId)) img(x0, y0, P.sheetId);
    else parts.push(scene.add.rectangle(x0 * s, y0 * s, sheetW * s, 300 * s, 0x241a1c, 1).setOrigin(0).setStrokeStyle(4, 0x000000));
    const [cx, cy, cw, ch] = slot<Box>(P.sheetId, 'content', [40, 24, 469, 231]);
    const left = x0 + cx;
    const top = y0 + cy;

    // 标题牌
    if (has(P.titleId)) {
      const tw = scene.textures.get(P.titleId).get().width;
      const tx = Math.round((W - tw) / 2);
      const ty = y0 + P.titleDy;
      img(tx, ty, P.titleId);
      const [sx, sy, sw, sh] = slot<Box>(P.titleId, 'text', [54, 21, 93, 15]);
      text(tx + sx + sw / 2, ty + sy + sh / 2, 'BACKPACKS', UI.accent, { origin: [0.5, 0.5] });
    } else {
      text(W / 2, y0 - 10, 'BACKPACKS', UI.accent, { origin: [0.5, 0.5], font: 'title' });
    }

    // 返回键
    const backAt: [number, number] = [x0 + P.back[0], y0 + P.back[1]];
    const back = has(P.backId) ? img(backAt[0], backAt[1], P.backId) : null;
    const backHit = scene.add.rectangle((backAt[0] - 4) * s, (backAt[1] - 4) * s, 36 * s, 26 * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    backHit.on('pointerover', () => back?.setTint(0xfff0c8)).on('pointerout', () => back?.clearTint()).on('pointerdown', () => o.onBack());
    parts.push(backHit);
    if (!back) text(backAt[0], backAt[1], '<', UI.accent, { font: 'title' });

    // 左边一列：每个背包一行（小图 + 名字 + 状态）
    const L = P.list;
    BACKPACK_SLOTS.forEach((sl, i) => {
      const look = BACKPACK_LOOK[sl.id];
      const ry = top + L.y + i * (L.rowH + L.gap);
      const frame = scene.add.rectangle(left * s, ry * s, L.w * s, L.rowH * s, P.rowColor, 1).setOrigin(0).setStrokeStyle(s, P.rowEdge);
      parts.push(frame);
      const icon = this.packIcon(left + L.iconX, ry + (L.rowH - L.icon) / 2, L.icon, look?.icon ?? null, parts);
      const name = text(left + L.textX, ry + L.nameY, look?.name ?? sl.id.toUpperCase(), P.nameColor);
      const state = text(left + L.textX, ry + L.stateY, '', P.dimColor);
      frame.setInteractive({ cursor: hoverCursor() }).on('pointerdown', () => {
        if (this.cursor !== i) this.o.sfx?.('sfx_ui_move');
        this.cursor = i;
        this.refresh();
      });
      this.rows.push({ id: sl.id, frame, name, state, icon });
    });

    // 右边：选中那个的大图、名字、介绍、背上按钮、它自己的升级栏
    const D = P.detail;
    const dx = left + D.x;
    const dw = cw - D.x;
    this.bigBox = scene.add.rectangle(dx * s, (top + D.artY) * s, D.art * s, D.art * s, P.rowColor, 1).setOrigin(0).setStrokeStyle(s, P.rowEdge);
    parts.push(this.bigBox);
    this.big = has('ui_card_backpack') ? img(dx, top + D.artY, 'ui_card_backpack', 0) : null;
    this.bigMark = text(dx + D.art / 2, top + D.artY + D.art / 2, '?', P.dimColor, { origin: [0.5, 0.5], font: 'title' });
    const tx = dx + D.art + D.gap;
    this.title = text(tx, top + D.artY, '', P.nameColor, { font: 'title' });
    this.blurb = text(tx, top + D.artY + D.blurbDy, '', P.textColor, { maxWidth: cw - D.x - D.art - D.gap });
    this.status = text(tx, top + D.artY + D.art - 10, '', P.dimColor);
    // 背上按钮
    const bw = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).width : 112;
    const bh = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).height : 27;
    const bx = left + cw - bw;
    const by = top + D.artY + D.art - bh;
    this.equipBtn = has(P.buttonId) ? img(bx, by, P.buttonId, 0) : scene.add.rectangle(bx * s, by * s, bw * s, bh * s, 0x2a2228, 1).setOrigin(0);
    if (!has(P.buttonId)) parts.push(this.equipBtn);
    this.equipText = text(bx + bw / 2, by + bh / 2, 'EQUIP', UI.pause.textColor, { origin: [0.5, 0.5] });
    this.equipBtn.setInteractive({ cursor: hoverCursor() }).on('pointerdown', () => this.equip());
    // 这个背包自己的升级（局外成长）：栏位先留着，内容等 Jacky 定
    const uy = top + D.upgradesY;
    parts.push(scene.add.rectangle(dx * s, uy * s, dw * s, s, P.rowEdge, 1).setOrigin(0));
    text(dx, uy + 6, 'PACK UPGRADES', P.headColor);
    this.upgrades = text(dx, uy + 22, '', P.dimColor, { maxWidth: dw });
    void ch;

    this.container = scene.add.container(0, 0, parts).setDepth(o.depth ?? 60);
    const eq = equippedPack(progress());
    this.cursor = Math.max(0, this.rows.findIndex((r) => r.id === eq));
    this.refresh();
  }

  /** 背包的小图：有图画图（缩进 size 的框里，只缩成整数分之一，不糊），没图画一个暗框 + 问号 */
  private packIcon(x: number, y: number, size: number, icon: [string, number] | null, parts: Phaser.GameObjects.GameObject[]): Phaser.GameObjects.Image | null {
    const s = PIXEL.scale;
    if (icon && this.scene.textures.exists(icon[0])) {
      const f = this.scene.textures.get(icon[0]).get(icon[1]);
      const k = Math.max(1, Math.ceil(Math.max(f.width, f.height) / size));
      const im = this.scene.add.image((x + size / 2) * s, (y + size / 2) * s, icon[0], icon[1]).setScale(s / k);
      parts.push(im);
      return im;
    }
    parts.push(this.scene.add.rectangle(x * s, y * s, size * s, size * s, 0x0c0a0c, 1).setOrigin(0).setStrokeStyle(s, BACKPACK_PAGE.rowEdge));
    parts.push(new PxText(this.scene, (x + size / 2) * s, (y + size / 2) * s, '?', { font: 'title', color: BACKPACK_PAGE.dimColor, origin: [0.5, 0.5], capCenter: true }).obj);
    return null;
  }

  /** 按存档重画：每行的状态、选中框、右边详情、背上按钮 */
  private refresh(): void {
    const P = BACKPACK_PAGE;
    const p = progress();
    const eq = equippedPack(p);
    this.rows.forEach((r, i) => {
      const sl = BACKPACK_SLOTS.find((x) => x.id === r.id)!;
      const unlocked = packUnlocked(r.id, p);
      const sel = i === this.cursor;
      r.frame.setStrokeStyle(PIXEL.scale, sel ? P.selEdge : P.rowEdge).setFillStyle(sel ? P.rowSel : P.rowColor, 1);
      r.name.color(unlocked ? P.nameColor : P.dimColor);
      r.icon?.setTint(unlocked ? 0xffffff : 0x3a3230);
      if (r.id === eq) r.state.set('EQUIPPED').color(P.equipColor);
      else if (!unlocked) r.state.set(sl.clearLevel !== null ? `CLEAR LEVEL ${sl.clearLevel}` : 'LOCKED').color(P.dimColor);
      else if (!packWearable(r.id, p)) r.state.set('COMING SOON').color(P.dimColor);
      else r.state.set('READY').color(P.textColor);
    });
    const r = this.rows[this.cursor];
    if (!r) return;
    const look = BACKPACK_LOOK[r.id];
    const unlocked = packUnlocked(r.id, p);
    const sl = BACKPACK_SLOTS.find((x) => x.id === r.id)!;
    this.title.set(look?.name ?? r.id.toUpperCase()).color(unlocked ? P.nameColor : P.dimColor);
    this.blurb.set(unlocked ? (look?.blurb ?? '') : sl.clearLevel !== null ? `Clear level ${sl.clearLevel} to unlock.` : 'Locked.');
    const art = look?.icon ?? null;
    if (this.big) {
      const show = !!art && this.scene.textures.exists(art[0]);
      this.big.setVisible(show);
      if (show) this.big.setTexture(art![0], art![1]).setTint(unlocked ? 0xffffff : 0x3a3230);
      this.bigMark.setVisible(!show);
    }
    const wearable = packWearable(r.id, p);
    const isOn = r.id === eq;
    this.status.set(isOn ? 'EQUIPPED' : '').color(P.equipColor);
    this.equipBtn.setVisible(wearable && !isOn);
    this.equipText.setVisible(wearable && !isOn);
    // 局外升级：这个背包的升级表还没有（等 Jacky 定），先空着
    this.upgrades.set(unlocked ? 'Coming soon.' : '');
  }

  /** 背上选中的背包（存进存档，下一局开局就是它） */
  private equip(): void {
    const r = this.rows[this.cursor];
    if (!r || !packWearable(r.id, progress()) || equippedPack(progress()) === r.id) return;
    updateProgress((p) => { p.packs.equipped = r.id; });
    this.o.sfx?.('sfx_ui_confirm');
    this.refresh();
  }

  /** 键盘：↑↓ 选、回车 / 空格背上、Esc 返回。处理了返回 true */
  key(e: KeyboardEvent): boolean {
    const k = e.key;
    if (k === 'Escape') {
      this.o.onBack();
      return true;
    }
    const d = k === 'ArrowUp' || k === 'w' || k === 'W' ? -1 : k === 'ArrowDown' || k === 's' || k === 'S' ? 1 : 0;
    if (d) {
      const next = Phaser.Math.Clamp(this.cursor + d, 0, this.rows.length - 1);
      if (next !== this.cursor) {
        this.cursor = next;
        this.o.sfx?.('sfx_ui_move');
        this.refresh();
      }
      return true;
    }
    if (k === 'Enter' || k === ' ') {
      this.equip();
      return true;
    }
    return false;
  }

  destroy(): void {
    this.container.destroy();
  }
}

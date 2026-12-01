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

/** 素材清单里写的位置（行框里放图 / 写字的地方、舷窗的窗口）；没写就用默认的 */
function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as Record<string, unknown> | undefined)?.[key];
  return (v as T | undefined) ?? def;
}

interface Row {
  id: string;
  /** 行框（有图是 ui_bp_row 的 0 / 1 / 2 帧；没图是代码画的方块） */
  frame: Phaser.GameObjects.Image | Phaser.GameObjects.Rectangle;
  name: PxText;
  state: PxText;
  icon: Phaser.GameObjects.Image | null;
}

/**
 * 背包界面（docs/设计/模块化改造方案.md 第 4 步；从关卡选择右下角进）：换背包、以后在这里升级每个背包。
 * 2026-12-01 Jacky 选了 A「舷窗铭牌」：左边一列铆钉铁铭牌，每行前面一个圆舷窗放背包小图；右边一个大黄铜舷窗放选中背包的大图，
 * 旁边写名字、介绍、EQUIP；下面一排小舷窗是这个背包自己的局外升级槽（内容还没定，先是空槽 + 全灭的等级灯）。
 * 全按数据画：背包的顺序和解锁条件在 BACKPACK_SLOTS（src/rules/backpack/），名字、介绍、图在 BACKPACK_LOOK，图和位置在 BACKPACK_PAGE；
 * 行框、舷窗里放东西的位置读 manifest 里记的空位。加一个背包不用改这里。
 * 键盘：↑↓ 选、回车背上、Esc 返回。
 */
export class BackpackPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly rows: Row[] = [];
  private cursor = 0;
  private readonly title: PxText;
  private readonly blurb: PxText;
  private readonly status: PxText;
  private readonly soon: PxText;
  private readonly equipBtn: Phaser.GameObjects.Image | Phaser.GameObjects.Rectangle;
  private readonly equipText: PxText;
  private readonly big: Phaser.GameObjects.Image | null;

  constructor(private readonly scene: Phaser.Scene, private readonly o: { depth?: number; onBack: () => void; sfx?: (id: string) => void }) {
    const P = BACKPACK_PAGE;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const W = width / s;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const has = (id: string): boolean => scene.textures.exists(id);
    const size = (id: string, fw: number, fh: number): [number, number] => {
      if (!has(id)) return [fw, fh];
      const f = scene.textures.get(id).get(0);
      return [f.width, f.height];
    };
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
    const [cx, cy, cw] = slot<Box>(P.sheetId, 'content', [40, 24, 469, 231]);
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

    // 左边一列：每个背包一块铭牌（行框 + 舷窗里的小图 + 名字 + 状态）
    const L = P.list;
    const [rw, rh] = size(P.rowId, L.w, L.rowH);
    const [ix, iy, iw, ih] = slot<Box>(P.rowId, 'icon', [13, 13, 38, 38]);
    const [tx0, ty0, , th0] = slot<Box>(P.rowId, 'text', [57, 14, 106, 34]);
    BACKPACK_SLOTS.forEach((sl, i) => {
      const look = BACKPACK_LOOK[sl.id];
      const rx = left;
      const ry = top + L.y + i * (rh + L.gap);
      const frame = has(P.rowId)
        ? img(rx, ry, P.rowId, 0)
        : (() => {
          const r = scene.add.rectangle(rx * s, ry * s, rw * s, rh * s, P.rowColor, 1).setOrigin(0).setStrokeStyle(s, P.rowEdge);
          parts.push(r);
          return r;
        })();
      // 小图：先画图，再盖行框（舷窗框压住图的边）
      const icon = this.packImage(rx + ix + iw / 2, ry + iy + ih / 2, look?.art?.small ?? P.locked.small, parts);
      if (icon && frame instanceof Phaser.GameObjects.Image) {
        parts.splice(parts.indexOf(icon), 1);
        parts.splice(parts.indexOf(frame), 0, icon);
      }
      const name = text(rx + tx0 + 2, ry + ty0 + th0 * 0.3, look?.name ?? sl.id.toUpperCase(), P.nameColor, { origin: [0, 0.5] });
      const state = text(rx + tx0 + 2, ry + ty0 + th0 * 0.75, '', P.dimColor, { origin: [0, 0.5] });
      frame.setInteractive({ cursor: hoverCursor() }).on('pointerdown', () => {
        if (this.cursor !== i) this.o.sfx?.('sfx_ui_move');
        this.cursor = i;
        this.refresh();
      });
      this.rows.push({ id: sl.id, frame, name, state, icon });
    });

    // 右边：大舷窗里的大图、名字、介绍、背上按钮
    const D = P.detail;
    const dx = left + D.x;
    const dy = top + D.y;
    const [pw, ph] = size(P.portholeId, 107, 108);
    const [wx, wy, ww, wh] = slot<Box>(P.portholeId, 'window', [14, 14, 80, 81]);
    this.big = this.packImage(dx + wx + ww / 2, dy + wy + wh / 2, P.locked.big, parts);
    if (has(P.portholeId)) img(dx, dy, P.portholeId);
    else parts.push(scene.add.rectangle(dx * s, dy * s, pw * s, ph * s, 0x000000, 0).setOrigin(0).setStrokeStyle(s * 2, P.selEdge));
    const tx = dx + pw + D.gap;
    const textW = left + cw - tx;
    this.title = text(tx, dy + 4, '', P.nameColor, { font: 'title' });
    this.blurb = text(tx, dy + D.blurbDy, '', P.textColor, { maxWidth: textW });
    // 背上按钮：贴着舷窗底；背着的时候按钮那里写 EQUIPPED
    const bw = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).width : 112;
    const bh = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).height : 27;
    const by = dy + ph - bh - D.buttonUp;
    this.equipBtn = has(P.buttonId) ? img(tx, by, P.buttonId, 0) : scene.add.rectangle(tx * s, by * s, bw * s, bh * s, 0x2a2228, 1).setOrigin(0);
    if (!has(P.buttonId)) parts.push(this.equipBtn);
    this.equipText = text(tx + bw / 2, by + bh / 2, 'EQUIP', UI.pause.textColor, { origin: [0.5, 0.5] });
    this.equipBtn.setInteractive({ cursor: hoverCursor() }).on('pointerdown', () => this.equip());
    this.status = text(tx, by + bh / 2, '', P.equipColor, { origin: [0, 0.5] });

    // 这个背包自己的升级（局外成长）：内容等 Jacky 定，先画空槽 + 全灭的等级灯
    const U = P.upgrades;
    const uy = dy + ph + U.gapY;
    text(dx, uy, 'PACK UPGRADES', P.headColor);
    this.soon = text(left + cw, uy, '', P.dimColor, { origin: [1, 0] });
    const [sw, sh] = size(P.slotId, 30, 31);
    const [lw] = size(P.lampId, 12, 12);
    for (let k = 0; k < U.slots; k++) {
      const sx = dx + k * (sw + U.slotGap);
      const sy = uy + U.headH;
      if (has(P.slotId)) img(sx, sy, P.slotId);
      else parts.push(scene.add.rectangle(sx * s, sy * s, sw * s, sh * s, 0x0c0a0c, 1).setOrigin(0).setStrokeStyle(s, P.rowEdge));
      if (!has(P.lampId)) continue;
      const lx0 = sx + sw / 2 - ((U.lamps - 1) * U.lampGap + lw) / 2;
      for (let j = 0; j < U.lamps; j++) img(lx0 + j * U.lampGap, sy + sh + U.lampDy, P.lampId, 0);
    }

    this.container = scene.add.container(0, 0, parts).setDepth(o.depth ?? 60);
    const eq = equippedPack(progress());
    this.cursor = Math.max(0, this.rows.findIndex((r) => r.id === eq));
    this.refresh();
  }

  /** 背包图：原样大小（美术按窗口画好的），中心放在 (x, y)；图没到就不画 */
  private packImage(x: number, y: number, id: string, parts: Phaser.GameObjects.GameObject[]): Phaser.GameObjects.Image | null {
    if (!this.scene.textures.exists(id)) return null;
    const s = PIXEL.scale;
    const f = this.scene.textures.get(id).get(0);
    // 落在美术像素格上：左上角取整
    const im = this.scene.add.image(Math.round(x - f.width / 2) * s, Math.round(y - f.height / 2) * s, id).setOrigin(0).setScale(s);
    parts.push(im);
    return im;
  }

  /** 按存档重画：每行的框和状态、右边详情、背上按钮 */
  private refresh(): void {
    const P = BACKPACK_PAGE;
    const p = progress();
    const eq = equippedPack(p);
    const rowArt = this.scene.textures.exists(P.rowId);
    this.rows.forEach((r, i) => {
      const sl = BACKPACK_SLOTS.find((x) => x.id === r.id)!;
      const look = BACKPACK_LOOK[r.id];
      const unlocked = packUnlocked(r.id, p);
      const sel = i === this.cursor;
      // 行框：选中 1（亮），没解锁 2（暗），其余 0
      if (rowArt && r.frame instanceof Phaser.GameObjects.Image) r.frame.setFrame(sel ? 1 : unlocked ? 0 : 2);
      else if (r.frame instanceof Phaser.GameObjects.Rectangle) r.frame.setStrokeStyle(PIXEL.scale, sel ? P.selEdge : P.rowEdge).setFillStyle(sel ? P.rowSel : P.rowColor, 1);
      // 小图：解锁了、有图的放自己的图，其余放剪影
      const small = unlocked && look?.art ? look.art.small : P.locked.small;
      if (r.icon && this.scene.textures.exists(small) && r.icon.texture.key !== small) r.icon.setTexture(small);
      r.name.color(unlocked ? P.nameColor : P.dimColor);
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
    const big = unlocked && look?.art ? look.art.big : P.locked.big;
    if (this.big && this.scene.textures.exists(big) && this.big.texture.key !== big) {
      const s = PIXEL.scale;
      const f = this.scene.textures.get(big).get(0);
      const cx = this.big.x / s + this.big.width / 2;
      const cy = this.big.y / s + this.big.height / 2;
      this.big.setTexture(big).setPosition(Math.round(cx - f.width / 2) * s, Math.round(cy - f.height / 2) * s);
    }
    const wearable = packWearable(r.id, p);
    const isOn = r.id === eq;
    this.status.set(isOn ? 'EQUIPPED' : '');
    this.equipBtn.setVisible(wearable && !isOn);
    this.equipText.setVisible(wearable && !isOn);
    // 局外升级：这个背包的升级表还没有（等 Jacky 定）
    this.soon.set(unlocked ? 'COMING SOON' : '');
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

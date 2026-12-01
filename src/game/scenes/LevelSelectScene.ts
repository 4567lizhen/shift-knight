import Phaser from 'phaser';
import { PIXEL } from '../../data/pixel';
import { UI } from '../../data/hud';
import { MAP } from '../../data/map';
import { BOSS, ENEMIES, SERPENT, SHIFT, type EnemySpec } from '../../data/balance';
import { MK2 } from '../../data/mk2';
import { BESTIARY, LEVELS, LEVEL_UI, type LevelDef } from '../../data/levels';
import { endlessUnlocked, enemyKnown, levelEnemies, levelKnown, levelOpen } from '../../rules/levels';
import { progress } from '../progress';
import { ART, displayScale } from '../assets';
import { AudioBus } from '../audioBus';
import { PxText } from '../pixelFont';
import { hoverCursor, setCursorMode } from '../cursor';
import { artBox } from '../hudLayout';
import { MenuBackdrop } from '../menuBackdrop';
import { BackpackPage } from '../backpackPage';
import { BACKPACK_PAGE } from '../../data/backpacks';
import { Tooltip } from '../tooltip';
import { ScrollBox } from '../scrollBox';

type Box = [number, number, number, number];

/** manifest 条目里美术量好的区域（卷轴的画面窗口、卡片的名字区……），没有就用 def */
function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as unknown as Record<string, unknown> | undefined)?.[key];
  return (v as T) ?? def;
}

interface ScrollView {
  level: LevelDef;
  root: Phaser.GameObjects.Container;
  x: number;
  playable: boolean;
  frame: Phaser.GameObjects.Graphics;
}

interface Btn {
  img: Phaser.GameObjects.Image;
  text: PxText;
  enabled: boolean;
  run: () => void;
}

/**
 * 关卡选择（2026-11-27 Jacky）：主菜单 START → 这里。素材是 Jacky 选的 B 版「铆钉铁板 + 铜管」（关卡选择美术会话 2026-11-28，
 * 交付说明 docs/调研/关卡选择/交付.md，各图的留空区域写在 manifest 条目里，这里直接读）。
 * 收起：顶上标题牌，四个铜管卷轴（封面画 + 铭牌），没解锁的压暗加大锁；左下返回键。
 * 点一个展开：铁板从中间往两边展开（两根铜管轴往外走），里面左边地形框 + 地形图 + 一段说明，右边一排敌人小方块、BOSS 方块、最高分，右下 START / ENDLESS / BACK。
 * 点敌人方块弹详情卡（大图 + 名字 + 说明 + 数值）。解锁规则在 src/rules/levels.ts：关卡信息进过才显示，敌人杀过才显示（没解锁的是黑剪影 + 锁）。
 * 键盘 ←→ 选、回车 / 空格打开和开打、E 无尽、Esc 收起 / 回主菜单；短按 Shift 换下一个、长按打开 / 开打；手柄 ←→ + A / B。
 */
export class LevelSelectScene extends Phaser.Scene {
  private scrolls: ScrollView[] = [];
  private cursor = 1;
  private sheet: Phaser.GameObjects.Container | null = null;
  private sheetT = 0;
  private sheetMask: Phaser.GameObjects.Graphics | null = null;
  private rollers: Phaser.GameObjects.Image[] = [];
  private sheetBox: Box = [0, 0, 0, 0];
  private card: Phaser.GameObjects.Container | null = null;
  /** 展开的卷轴、详情卡里能滚的说明文字（方向键上下滚） */
  private sheetScroll: ScrollBox | null = null;
  private cardScroll: ScrollBox | null = null;
  private buttons: Btn[] = [];
  private bus!: AudioBus;
  private tip!: Tooltip;
  private backdrop: MenuBackdrop | null = null;
  /** 背包界面开着时（右下角进）：键盘、Shift、手柄都交给它 */
  private packPage: BackpackPage | null = null;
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
    const W = width / s;
    const H = height / s;
    this.scrolls = [];
    this.sheet = null;
    this.card = null;
    this.buttons = [];
    this.rollers = [];
    this.leaving = false;
    this.bus = new AudioBus(this);
    setCursorMode(this, 'menu');
    this.backdrop = MenuBackdrop.create(this);
    if (!this.backdrop) this.add.rectangle(0, 0, width, height, 0x14100e, 1).setOrigin(0);
    this.add.rectangle(0, 0, width, height, 0x000000, L.dim).setOrigin(0).setDepth(1);
    this.tip = new Tooltip(this, 50);
    // 标题牌
    this.titlePlate(Math.round(W / 2), L.title.y, 'SELECT LEVEL', 2);
    // 左下返回键（箭头画在图里）
    const bk = this.add.image(L.back.x * s, (H - L.back.bottom) * s, L.back.id).setOrigin(0, 1).setScale(s).setDepth(2);
    bk.setInteractive({ cursor: hoverCursor() })
      .on('pointerover', () => { bk.setTint(0xfff0c0); this.tip.show('MENU', L.back.x + 14, H - L.back.bottom - 18); })
      .on('pointerout', () => { bk.clearTint(); this.tip.hide(); })
      .on('pointerdown', () => this.toMenu());
    // 右下角背包入口（和左下的返回键对称；docs/设计/模块化改造方案.md 第 4 步）：换背包、以后升级背包
    this.packPage = null;
    // 有正式图（ui_bp_entry：小铜牌上一只背包，0 平常 / 1 悬停）就用图、鼠标停上去冒名字；没图退回写着 BACKPACK 的菜单按钮
    const E = BACKPACK_PAGE.entry;
    const icon = this.textures.exists(BACKPACK_PAGE.entryId);
    const hasBtn = icon || this.textures.exists(BACKPACK_PAGE.buttonId);
    const eid = icon ? BACKPACK_PAGE.entryId : BACKPACK_PAGE.buttonId;
    const ebw = hasBtn ? this.textures.get(eid).get(0).width : 112;
    const ebh = hasBtn ? this.textures.get(eid).get(0).height : 27;
    const ex = W - E.right - ebw;
    const ey = H - E.bottom - ebh;
    const eb = hasBtn
      ? this.add.image(ex * s, ey * s, eid, 0).setOrigin(0).setScale(s).setDepth(2)
      : this.add.rectangle(ex * s, ey * s, ebw * s, ebh * s, 0x2a2228, 1).setOrigin(0).setDepth(2);
    const et = icon ? null : new PxText(this, (ex + ebw / 2) * s, (ey + ebh / 2) * s, 'BACKPACK', { font: 'body', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
    et?.setDepth(2.1);
    eb.setInteractive({ cursor: hoverCursor() })
      .on('pointerover', () => {
        if (hasBtn) (eb as Phaser.GameObjects.Image).setFrame(1);
        et?.color(UI.pause.textSel);
        if (icon) this.tip.show('BACKPACK', ex + ebw / 2, ey - 4);
      })
      .on('pointerout', () => {
        if (hasBtn) (eb as Phaser.GameObjects.Image).setFrame(0);
        et?.color(UI.pause.textColor);
        this.tip.hide();
      })
      .on('pointerdown', () => this.openPacks());

    const p = progress();
    const sw = this.textures.get(L.scroll.id).getSourceImage().width as number;
    const total = LEVELS.length * sw + (LEVELS.length - 1) * L.scroll.gap;
    const x0 = Math.round((W - total) / 2);
    const open = (id: number): boolean => levelOpen(id, LEVELS[id].sealed, LEVEL_UI.openUpTo, p);
    LEVELS.forEach((lv, i) => this.scrolls.push(this.buildScroll(lv, x0 + i * (sw + L.scroll.gap), open(lv.id))));
    // 默认选第一个还没打通、能玩的关
    const firstOpen = LEVELS.find((lv) => open(lv.id) && !p.cleared.includes(lv.id));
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
    if (this.sheet && this.sheetMask && this.sheetT < 1) {
      this.sheetT = Math.min(1, this.sheetT + dt / LEVEL_UI.sheet.openSec);
      this.drawSheetMask();
    }
    if (!this.packPage) this.pollPad();
  }

  /** 标题牌（ui_lvl_title）：上沿中点在 (cx, y)，字写在牌子的深色区里 */
  private titlePlate(cx: number, y: number, text: string, depth: number, parts?: Phaser.GameObjects.GameObject[]): void {
    const s = PIXEL.scale;
    const id = LEVEL_UI.title.id;
    const w = this.textures.get(id).getSourceImage().width as number;
    const x = Math.round(cx - w / 2);
    const img = this.add.image(x * s, y * s, id).setOrigin(0).setScale(s).setDepth(depth);
    const [tx, ty, tw, th] = slot<Box>(id, 'text', [54, 21, 93, 15]);
    const t = new PxText(this, (x + tx + tw / 2) * s, (y + ty + th / 2) * s, text, { font: 'body', color: LEVEL_UI.ink, origin: [0.5, 0.5], capCenter: true }).setDepth(depth + 0.1);
    parts?.push(img, t.obj);
  }

  // ———————————————————————————— 收起的卷轴 ————————————————————————————

  private buildScroll(lv: LevelDef, x: number, playable: boolean): ScrollView {
    const s = PIXEL.scale;
    const L = LEVEL_UI.scroll;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const [px, py] = slot<Box>(L.id, 'paint', [17, 46, 82, 167]);
    const [wx, wy, ww, wh] = slot<Box>(L.id, 'window', [18, 47, 80, 165]);
    // 封面画垫在卷轴框下面
    const cover = this.add.image(px * s, py * s, lv.coverId).setOrigin(0).setScale(displayScale(this, lv.coverId));
    parts.push(cover);
    const frame = this.add.image(0, 0, L.id).setOrigin(0).setScale(displayScale(this, L.id));
    parts.push(frame);
    // 名字写在铭牌的深色区（铭牌只有 70 格宽，名字去掉 THE）
    const [nx, ny, nw, nh] = slot<Box>(L.id, 'plateText', [23, 217, 70, 10]);
    parts.push(new PxText(this, (nx + nw / 2) * s, (ny + nh / 2) * s, lv.name.replace(/^THE /, ''), {
      font: 'body', color: playable ? LEVEL_UI.ink : LEVEL_UI.dimInk, origin: [0.5, 0.5], capCenter: true,
    }).obj);
    // 没解锁：封面压暗，窗口正中一把大锁
    if (!playable) {
      cover.setTint(0x3a3438);
      const lock = this.add.image((wx + ww / 2) * s, (wy + wh / 2) * s, LEVEL_UI.lockBig).setScale(s);
      parts.push(lock);
    }
    // 打通过：窗口右上一枚印章（借教学关的盖章图最后一帧）
    if (progress().cleared.includes(lv.id) && this.textures.exists('ui_tut_stamp')) {
      const n = this.textures.get('ui_tut_stamp').frameTotal - 1;
      parts.push(this.add.image((wx + ww - 12) * s, (wy + 12) * s, 'ui_tut_stamp', Math.max(0, n - 1)).setScale(s));
    }
    // 最高分（打过才有）
    const fh = this.textures.get(L.id).getSourceImage().height as number;
    const fw = this.textures.get(L.id).getSourceImage().width as number;
    const best = Math.max(progress().best[`${lv.id}:normal`] ?? 0, progress().best[`${lv.id}:endless`] ?? 0);
    if (best > 0) parts.push(new PxText(this, (fw / 2) * s, (fh + 7) * s, `BEST ${best}`, { font: 'body', color: LEVEL_UI.dimInk, origin: [0.5, 0.5], edge: true, capCenter: true }).obj);
    const sel = this.add.graphics();
    parts.push(sel);
    const root = this.add.container(x * s, L.y * s, parts).setDepth(3);
    const hit = this.add.rectangle(x * s, L.y * s, fw * s, fh * s, 0xffffff, 0.001).setOrigin(0).setDepth(4).setInteractive({ cursor: hoverCursor() });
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

  /** 选中的卷轴往上提一点，画面窗口外描一圈金边 */
  private refreshScrolls(): void {
    const s = PIXEL.scale;
    const L = LEVEL_UI.scroll;
    const [wx, wy, ww, wh] = slot<Box>(L.id, 'window', [18, 47, 80, 165]);
    for (const v of this.scrolls) {
      const on = v.level.id === this.cursor;
      v.root.setY((L.y - (on ? L.lift : 0)) * s);
      v.frame.clear();
      if (on) v.frame.lineStyle(s, UI.accent, 1).strokeRect((wx - 1.5) * s, (wy - 1.5) * s, (ww + 3) * s, (wh + 3) * s);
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
    const SH = LEVEL_UI.sheet;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const sheetImg = this.textures.get(SH.id).getSourceImage();
    const shw = sheetImg.width as number;
    const shh = sheetImg.height as number;
    const sx = Math.round((W - shw) / 2);
    const sy = Math.round((H - shh) / 2) + SH.dy;
    this.sheetBox = [sx, sy, shw, shh];
    const parts: Phaser.GameObjects.GameObject[] = [];
    // 底下压暗、点空白处收起
    parts.push(this.add.rectangle(0, 0, this.scale.width, this.scale.height, 0x000000, 0.55).setOrigin(0).setInteractive().on('pointerdown', () => this.closeSheet()));
    parts.push(this.add.image(sx * s, sy * s, SH.id).setOrigin(0).setScale(s).setInteractive());
    // 标题牌压在铁板上沿正中
    this.titlePlate(Math.round(sx + shw / 2), sy + SH.titleDy, lv.name, 21, parts);
    const [cx0, cy0, cw, ch] = slot<Box>(SH.id, 'content', [40, 24, 469, 231]);
    const cx = sx + cx0;
    const cy = sy + cy0;
    const p = progress();
    const known = levelKnown(lv.id, p);
    const ink = LEVEL_UI.ink;
    const text = (x: number, y: number, t: string, o: ConstructorParameters<typeof PxText>[4] = {}) => {
      const pt = new PxText(this, x * s, y * s, t, { font: 'body', color: ink, origin: [0, 0], ...o });
      parts.push(pt.obj);
      return pt;
    };

    // 左栏：地形框（先画地形图再画框）+ 说明
    const TF = LEVEL_UI.terrainFrame;
    const tfw = this.textures.get(TF).getSourceImage().width as number;
    const tfh = this.textures.get(TF).getSourceImage().height as number;
    const tx = cx;
    const ty = cy + 4;
    const [ppx, ppy] = slot<Box>(TF, 'paint', [10, 23, 154, 74]);
    const terrain = this.add.image((tx + ppx) * s, (ty + ppy) * s, lv.terrainId).setOrigin(0).setScale(displayScale(this, lv.terrainId));
    if (!known) terrain.setTint(0x18141a);
    parts.push(terrain);
    parts.push(this.add.image(tx * s, ty * s, TF).setOrigin(0).setScale(s));
    if (!known) {
      const [wx, wy, ww, wh] = slot<Box>(TF, 'window', [11, 24, 152, 72]);
      text(tx + wx + ww / 2, ty + wy + wh / 2, '?', { font: 'title', color: 0x5a5048, origin: [0.5, 0.5], capCenter: true });
    }
    // 说明：框到右下按钮上沿为止，放不下就挡住、出滚动条（2026-11-28 Jacky）
    const textTop = ty + tfh + 5;
    const btnH = this.textures.get(LEVEL_UI.button.id).get(0).height;
    const boxH = cy + ch - btnH - 4 - textTop;
    const terrText = text(tx + 2, textTop, known ? lv.terrain : 'Enter this floor once to learn more about it.', {
      maxWidth: (tfw - 4) * s, lineSpacing: 1, color: known ? ink : LEVEL_UI.dimInk, clip: [(tfw - 4) * s, boxH * s],
    });
    this.sheetScroll = new ScrollBox(this, terrText, [(tx + 2) * s, textTop * s, (tfw - 4) * s, boxH * s], LEVEL_UI.scrollBar);
    parts.push(...this.sheetScroll.parts);

    // 右栏：敌人方块（一排 perRow 个）、BOSS 方块 + 最高分
    const T = LEVEL_UI.tile;
    const rx = tx + tfw + 14;
    const kinds = lv.tutorial ? ['dummy'] : levelEnemies(MAP.difficulty[lv.floor - 1].timeOffset, MAP.timelineSec, lv.enemies ?? ENEMIES);
    kinds.forEach((k, i) => {
      const x = rx + (i % T.perRow) * (T.size + T.gap);
      const y = cy + 6 + Math.floor(i / T.perRow) * (T.size + T.gap);
      parts.push(...this.enemyTile(k, x, y, T.id, enemyKnown(k, p), lv));
    });
    if (!lv.tutorial) {
      const by = cy + 6 + Math.ceil(kinds.length / T.perRow) * (T.size + T.gap) + 4;
      parts.push(...this.enemyTile(lv.boss, rx, by, LEVEL_UI.bossTile.id, enemyKnown(LEVEL_UI.killKey[lv.boss] ?? lv.boss, p), lv));
      const bw = this.textures.get(LEVEL_UI.bossTile.id).getSourceImage().width as number;
      const bn = p.best[`${lv.id}:normal`] ?? 0;
      const be = p.best[`${lv.id}:endless`] ?? 0;
      text(rx + bw + 10, by + 16, `BEST  ${bn || '-'}`, { color: bn ? ink : LEVEL_UI.dimInk });
      text(rx + bw + 10, by + 32, `ENDLESS  ${be || '-'}`, { color: be ? ink : LEVEL_UI.dimInk });
    }

    // 右下按钮：START（金色那帧）/ ENDLESS / BACK
    this.buttons = [];
    const labels: [string, boolean, () => void][] = [['START', true, () => this.play(lv.id, 'normal')]];
    if (!lv.tutorial) labels.push(['ENDLESS', endlessUnlocked(lv.id, p), () => this.play(lv.id, 'endless')]);
    labels.push(['BACK', true, () => this.closeSheet()]);
    const btn = this.textures.get(LEVEL_UI.button.id).get(0);
    const bwid = btn.width;
    const bhei = btn.height;
    const gap = LEVEL_UI.button.gap;
    const bx0 = Math.round(cx + cw - (labels.length * bwid + (labels.length - 1) * gap));
    const by = cy + ch - bhei;
    labels.forEach(([label, enabled, run], i) => {
      const bx = bx0 + i * (bwid + gap);
      const img = this.add.image(bx * s, by * s, LEVEL_UI.button.id, 0).setOrigin(0).setScale(s);
      parts.push(img);
      const t = new PxText(this, (bx + bwid / 2) * s, (by + bhei / 2) * s, label, { font: 'title', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
      parts.push(t.obj);
      const b: Btn = { img, text: t, enabled, run };
      img.setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => { this.paintButton(b, true); if (!enabled) this.tip.show('BEAT THIS FLOOR FIRST', bx + bwid / 2, by); })
        .on('pointerout', () => { this.paintButton(b, false); this.tip.hide(); })
        .on('pointerdown', () => this.pressButton(b));
      // 没解锁的按钮：右端盖一把小锁（原大小）
      if (!enabled) parts.push(this.add.image((bx + bwid - 12) * s, (by + bhei / 2) * s, LEVEL_UI.lock.id).setScale(s));
      this.paintButton(b, i === 0);
      this.buttons.push(b);
    });

    this.sheet = this.add.container(0, 0, parts).setDepth(20);
    this.sheetMask = this.make.graphics({}, false);
    this.sheet.setMask(this.sheetMask.createGeometryMask());
    // 展开动画用的两根铜管轴（铁板图里自带两根，展开完就藏起来）
    const rid = SH.rollerId;
    this.rollers = [
      this.add.image(0, sy * s, rid).setOrigin(0).setScale(s).setDepth(22),
      this.add.image(0, sy * s, rid).setOrigin(0).setScale(s).setFlipX(true).setDepth(22),
    ];
    this.sheetT = 0;
    this.drawSheetMask();
  }

  /** 展开：两根铜管轴从中间往两边走，铁板跟着一格格露出来（按美术像素） */
  private drawSheetMask(): void {
    if (!this.sheet || !this.sheetMask) return;
    const s = PIXEL.scale;
    const [sx, , shw] = this.sheetBox;
    const rw = this.textures.get(LEVEL_UI.sheet.rollerId).getSourceImage().width as number;
    const k = 1 - Math.pow(1 - this.sheetT, 3);
    const full = shw / 2 - rw / 2;
    const half = Math.max(rw / 2, Math.round(full * k));
    const mid = sx + shw / 2;
    this.sheetMask.clear().fillStyle(0xffffff, 1);
    if (this.sheetT >= 1) {
      this.sheetMask.fillRect(0, 0, this.scale.width, this.scale.height);
      for (const r of this.rollers) r.setVisible(false);
      return;
    }
    // 压暗的底整屏都盖（不跟着展开），铁板只露两根轴中间那段
    this.sheetMask.fillRect(Math.round(mid - half) * s, 0, half * 2 * s, this.scale.height);
    this.rollers[0].setX(Math.round(mid - half - rw / 2) * s).setVisible(true);
    this.rollers[1].setX(Math.round(mid + half - rw / 2) * s).setVisible(true);
  }

  private closeSheet(): void {
    if (!this.sheet) return;
    this.closeCard();
    this.sfx('sfx_scroll_close', 'sfx_ui_move', 0.7);
    this.tip.hide();
    this.sheet.destroy();
    this.sheetMask?.destroy();
    for (const r of this.rollers) r.destroy();
    this.rollers = [];
    this.sheet = null;
    this.sheetMask = null;
    this.sheetScroll = null;
    this.buttons = [];
  }

  // ———————————————————————————— 敌人方块和详情卡 ————————————————————————————

  /**
   * 一个敌人方块（ui_lvl_tile / ui_lvl_tile_boss）：框里透明窗口（manifest inner）放这只怪的图——原大小、裁在窗口里，
   * 以看得见那块的中心偏上（头身）为准；没解锁 = 黑剪影 + 小锁。悬停换成亮金框（ui_lvl_tile_sel；BOSS 方块没有金框图，描一圈金边）、冒名字
   */
  private enemyTile(kind: string, x: number, y: number, frameId: string, known: boolean, lv: LevelDef): Phaser.GameObjects.GameObject[] {
    const s = PIXEL.scale;
    const out: Phaser.GameObjects.GameObject[] = [];
    const fw = this.textures.get(frameId).getSourceImage().width as number;
    const fh = this.textures.get(frameId).getSourceImage().height as number;
    const [ix, iy, iw, ih] = slot<Box>(frameId, 'inner', [6, 6, fw - 12, fh - 12]);
    const bg = this.add.graphics();
    bg.fillStyle(0x140e0c, 1).fillRect((x + ix) * s, (y + iy) * s, iw * s, ih * s);
    out.push(bg);
    const tex = LEVEL_UI.enemyTex[kind] ?? `enemy_${kind}`;
    if (this.textures.exists(tex)) {
      const [bx0, by0, bx1, by1] = artBox(this, tex);
      const ccx = Math.round((bx0 + bx1) / 2);
      const ccy = Math.round(by0 + (by1 - by0) * 0.42);
      const fx = Math.max(0, ccx - Math.floor(iw / 2));
      const fy = Math.max(0, Math.min(ccy - Math.floor(ih / 2), by1 - ih));
      const img = this.add.image((x + ix - fx) * s, (y + iy - fy) * s, tex, 0).setOrigin(0).setScale(s).setCrop(fx, fy, iw, ih);
      if (!known) img.setTintFill(0x050505);
      out.push(img);
    }
    const frame = this.add.image(x * s, y * s, frameId).setOrigin(0).setScale(s);
    out.push(frame);
    const selId = frameId === LEVEL_UI.tile.id && this.textures.exists(LEVEL_UI.tile.selId) ? LEVEL_UI.tile.selId : null;
    if (!known) out.push(this.add.image((x + ix + iw / 2) * s, (y + iy + ih / 2) * s, LEVEL_UI.lock.id).setScale(s));
    const hl = this.add.graphics();
    out.push(hl);
    const hit = this.add.rectangle(x * s, y * s, fw * s, fh * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    out.push(hit);
    const name = known ? BESTIARY[kind]?.name ?? kind : '???';
    hit.on('pointerover', () => {
      // 选中：普通方块换亮金框；BOSS 方块（没有金框图）在框外描一圈金边
      if (selId) frame.setTexture(selId);
      else hl.clear().lineStyle(s, UI.accent, 1).strokeRect((x - 0.5) * s, (y - 0.5) * s, (fw + 1) * s, (fh + 1) * s);
      this.tip.show(name, x + fw / 2, y);
    });
    hit.on('pointerout', () => {
      frame.setTexture(frameId);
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

  /** 详情卡（ui_lvl_card）：左边大图框放原大小的图，右上名牌写名字，右下一句话 + 生命 / 速度 / 伤害 / 打倒过几只 */
  private openCard(kind: string, lv: LevelDef): void {
    this.closeCard();
    const s = PIXEL.scale;
    const id = LEVEL_UI.card.id;
    const cw = this.textures.get(id).getSourceImage().width as number;
    const chh = this.textures.get(id).getSourceImage().height as number;
    const W = this.scale.width / s;
    const H = this.scale.height / s;
    const x = Math.round((W - cw) / 2);
    const y = Math.round((H - chh) / 2);
    const parts: Phaser.GameObjects.GameObject[] = [];
    parts.push(this.add.rectangle(0, 0, this.scale.width, this.scale.height, 0x000000, 0.4).setOrigin(0).setInteractive().on('pointerdown', () => this.closeCard()));
    // 卡是实心铁板（大图框里面也是不透明的），先画卡，怪的图压在上面
    parts.push(this.add.image(x * s, y * s, id).setOrigin(0).setScale(s));
    const [px, py, pw, ph] = slot<Box>(id, 'picture', [19, 21, 84, 113]);
    const tex = LEVEL_UI.enemyTex[kind] ?? `enemy_${kind}`;
    if (this.textures.exists(tex)) {
      const [bx0, by0, bx1, by1] = artBox(this, tex);
      const bw = bx1 - bx0;
      const bh = by1 - by0;
      const cwid = Math.min(bw, pw);
      const chei = Math.min(bh, ph);
      const ox = bx0 + Math.floor((bw - cwid) / 2);
      const oy = by0 + Math.floor((bh - chei) / 2);
      const img = this.add.image(0, 0, tex, 0).setOrigin(0).setScale(s).setCrop(ox, oy, cwid, chei);
      img.setPosition((x + px + Math.floor((pw - cwid) / 2) - ox) * s, (y + py + Math.floor((ph - chei) / 2) - oy) * s);
      parts.push(img);
    }
    const info = BESTIARY[kind] ?? { name: kind, blurb: '' };
    // 名字：名牌只有 73 格宽，太长就只写最后一个词（如 SERPENT），全名写在说明第一行
    const [nx, ny, nw, nh] = slot<Box>(id, 'name', [122, 18, 73, 9]);
    const full = info.name.toUpperCase();
    const nameText = new PxText(this, (x + nx + nw / 2) * s, (y + ny + nh / 2) * s, full, { font: 'body', color: LEVEL_UI.ink, origin: [0.5, 0.5], capCenter: true });
    const tooLong = nameText.width > nw * s;
    if (tooLong) nameText.set(full.split(' ').pop() ?? full);
    parts.push(nameText.obj);
    const [tx0, ty0, tw0, th0] = slot<Box>(id, 'text', [110, 30, 93, 112]);
    const [inX, inY] = LEVEL_UI.cardTextInset;
    const tx = tx0 + inX;
    const ty = ty0 + inY;
    const tw = tw0 - inX;
    const th = th0 - inY;
    const diff = lv.tutorial ? null : MAP.difficulty[lv.floor - 1];
    const serp = kind === 'serpent';
    // 这一关自己的怪表（锻造室的机器在 LEVELS 的 enemies 里），不写就是第一关那批
    const table: Readonly<Record<string, EnemySpec>> = lv.enemies ?? ENEMIES;
    const mk2 = kind === 'mk2';
    const spec = kind === 'boss' || serp || mk2 ? null : table[kind];
    // MK II：三个阶段加起来的血（两只脚 + 驾驶舱的护甲 + 内核，和 src/game/levels/mk2.ts 的 total 一样）、第一阶段走路的速度、撞到最疼的那下
    const mk2Hp = 2 * MK2.p1.foot.hp + MK2.p2.plates * MK2.p2.plateHp + MK2.p3.hp;
    const hp = Math.round(
      spec ? spec.hp * (diff?.hpMul ?? 1)
        : serp ? (SERPENT.segs * SERPENT.segHp + SERPENT.headHp) * (diff?.bossHpMul ?? 1)
          : mk2 ? mk2Hp * (MAP.difficulty[1]?.bossHpMul ?? 1)
            : BOSS.hp * (diff?.bossHpMul ?? 1),
    );
    const speed = spec ? spec.speed : serp ? SERPENT.speed : mk2 ? MK2.p1.speed : BOSS.speed;
    const dmg = spec ? Math.round(spec.contactDamage * (diff?.dmgMul ?? 1)) : serp ? SERPENT.contactHead : mk2 ? Math.max(MK2.p1.contact, MK2.p2.contact, MK2.p3.contact) : BOSS.contactDamage;
    const killed = progress().kills[LEVEL_UI.killKey[kind] ?? kind] ?? 0;
    const body = `${tooLong ? `${full}\n` : ''}${info.blurb}\n\nHP ${hp}\nSPEED ${speed}\nDAMAGE ${dmg}\nDEFEATED ${killed}`;
    // 放不下就挡住、出滚动条（2026-11-28 Jacky：原来字从卡底下漏出去，压到按钮上）
    const bodyText = new PxText(this, (x + tx) * s, (y + ty) * s, body, { font: 'body', color: LEVEL_UI.ink, origin: [0, 0], maxWidth: tw * s, lineSpacing: 1, clip: [tw * s, th * s] });
    parts.push(bodyText.obj);
    this.cardScroll = new ScrollBox(this, bodyText, [(x + tx) * s, (y + ty) * s, tw * s, th * s], LEVEL_UI.scrollBar);
    parts.push(...this.cardScroll.parts);
    this.card = this.add.container(0, 0, parts).setDepth(40);
  }

  private closeCard(): void {
    this.card?.destroy();
    this.card = null;
    this.cardScroll = null;
  }

  // ———————————————————————————— 按钮、输入 ————————————————————————————

  private paintButton(b: Btn, on: boolean): void {
    b.img.setFrame(on && b.enabled ? 1 : 0).setAlpha(b.enabled ? 1 : 0.55);
    b.text.color(on && b.enabled ? UI.pause.textSel : b.enabled ? UI.pause.textColor : LEVEL_UI.dimInk);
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

  /** 打开背包界面（覆盖在关卡选择上面，和排行榜一样的做法） */
  private openPacks(): void {
    if (this.packPage || this.leaving) return;
    if (this.card) this.closeCard();
    if (this.sheet) this.closeSheet();
    this.sfx('sfx_ui_confirm', 'sfx_ui_move', 0.8);
    this.tip.hide();
    this.packPage = new BackpackPage(this, { depth: 60, onBack: () => this.closePacks(), sfx: (id) => this.bus.sfx(id) });
  }

  private closePacks(): void {
    if (!this.packPage) return;
    this.packPage.destroy();
    this.packPage = null;
    this.sfx('sfx_ui_move', 'sfx_ui_move', 0.8);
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
    if (this.packPage) {
      this.packPage.key(e);
      return;
    }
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
    // 说明文字放不下时：方向键上下 / W S 滚
    const scrollDir = k === 'ArrowUp' || k === 'w' || k === 'W' ? -1 : k === 'ArrowDown' || k === 's' || k === 'S' ? 1 : 0;
    if (this.card) {
      if (k === 'Enter' || k === ' ') this.closeCard();
      else if (scrollDir) this.cardScroll?.scrollBy(scrollDir);
      return;
    }
    if (this.sheet) {
      if (scrollDir) this.sheetScroll?.scrollBy(scrollDir);
      else if (k === 'Enter' || k === ' ') this.pressButton(this.buttons[0]);
      else if ((k === 'e' || k === 'E') && this.buttons.length > 2) this.pressButton(this.buttons[1]);
      return;
    }
    if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.move(-1);
    else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.move(1);
    else if (k === 'Enter' || k === ' ') this.openSheet();
  }

  /** Shift：短按换下一个卷轴 / 收起；长按打开 / 开打（游戏里 Shift 是唯一的功能键） */
  private onShiftUp(): void {
    if (this.packPage) {
      this.shiftDownAt = -1;
      return;
    }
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
}

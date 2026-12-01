import Phaser from 'phaser';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import type { UpgradeDef } from '../rules/upgrades';
import { upgradeLook } from './backpacks/look';
import { hoverCursor } from './cursor';
import { PxText } from './pixelFont';
import { lamp, line, dot } from './pixelDraw';

/** 面板要用到的：这一局能拿的升级和背包、现在每条几级、调一条、关掉、放个音效 */
export interface WorkbenchHooks {
  pool: readonly UpgradeDef[];
  packId: string;
  levels: () => Record<string, number>;
  set: (id: string, lv: number) => void;
  done: () => void;
  sfx: (key: string) => void;
}

type Route = 'gearbox' | 'cooler' | 'blast';

/** 一组控件：等级灯一排 + 加减一对（美术像素坐标） */
interface Group {
  id: string;
  color: number;
  max: number;
  /** 灯：第一颗的圆心、间距、半径 */
  lx: number;
  ly: number;
  step: number;
  r: number;
  /** 减号按钮左上角（加号在它右边 15 格） */
  bx: number;
  by: number;
}

/**
 * 练武场改装台的面板（数在 UI.workbench；2026-11-28 Jacky 点头的第二版样图）。
 * 坐标都按美术像素算，画的时候 × PIXEL.scale。改一下立刻生效（hooks.set），关掉时调 hooks.done。
 */
export class WorkbenchPanel {
  private readonly s = PIXEL.scale;
  private readonly root: Phaser.GameObjects.Container;
  /** 不变的线（分隔线、引线） */
  private readonly gs: Phaser.GameObjects.Graphics;
  /** 每次改完重画的（灯、按钮） */
  private readonly gd: Phaser.GameObjects.Graphics;
  /** 引线（画在背包上面） */
  private readonly gl: Phaser.GameObjects.Graphics;
  private readonly groups: Group[] = [];
  /** 加减按钮的点击区（建控件时 root 还没建，建完一起放进去） */
  private readonly pendingZones: Phaser.GameObjects.Zone[] = [];
  private readonly packLit = new Map<Route, Phaser.GameObjects.Image>();
  private readonly modIcons = new Map<string, Phaser.GameObjects.Image>();
  private readonly coreIcons = new Map<string, Phaser.GameObjects.Image>();
  private readonly tipG: Phaser.GameObjects.Graphics;
  private readonly tipTitle: PxText;
  private readonly tipDesc: PxText;
  private readonly fx: number;
  private readonly fy: number;

  constructor(private readonly scene: Phaser.Scene, private readonly hooks: WorkbenchHooks) {
    const s = this.s;
    const W = UI.workbench;
    const C = UI.card.color;
    /** 锅炉三条路线的颜色、类别名（左边这一块还是锅炉的背包剖面） */
    const R = (r: Route) => upgradeLook(hooks.packId, r, r);
    // 机械改造、核心属性两栏按这一局的升级池排：改造照池里的顺序，核心属性按徽章帧号（伤害、范围、血量、拾取、回血、攻速）
    const MODS = hooks.pool.filter((u) => u.route === 'mod').map((u) => u.id);
    const CORE = hooks.pool.filter((u) => u.route === 'base')
      .sort((a, b) => (UI.card.glyphFrame[a.id] ?? 99) - (UI.card.glyphFrame[b.id] ?? 99))
      .map((u) => u.id);
    const { width, height } = scene.scale;
    const hasFrame = scene.textures.exists(W.frameId);
    const fw = hasFrame ? scene.textures.get(W.frameId).getSourceImage().width : 360;
    const fh = hasFrame ? scene.textures.get(W.frameId).getSourceImage().height : 304;
    this.fx = Math.round((width / s - fw) / 2);
    this.fy = Math.round((height / s - fh) / 2);
    const fx = this.fx;
    const fy = this.fy;
    const parts: Phaser.GameObjects.GameObject[] = [];
    parts.push(scene.add.rectangle(0, 0, width, height, 0x000000, 0.55).setOrigin(0).setInteractive());
    if (hasFrame) parts.push(scene.add.image(fx * s, fy * s, W.frameId).setOrigin(0).setScale(s));
    else parts.push(scene.add.rectangle(fx * s, fy * s, fw * s, fh * s, 0x1a1214).setOrigin(0).setStrokeStyle(s * 2, 0xc8913a));
    this.gs = scene.add.graphics();
    this.gd = scene.add.graphics();
    this.gl = scene.add.graphics();
    parts.push(this.gs);
    const text = (x: number, y: number, t: string, color: number, o: Partial<{ origin: [number, number]; font: 'title' | 'body'; edge: boolean }> = {}) => {
      const p = new PxText(scene, x * s, y * s, t, { font: o.font ?? 'body', color, origin: o.origin ?? [0, 0], edge: o.edge ?? true });
      parts.push(p.obj);
      return p;
    };
    text(fx + 180, fy + W.titleY, 'WORKBENCH', W.title, { origin: [0.5, 0.5], font: 'title' });

    const [i0, j0, i1, j1] = W.inner;
    const IX0 = fx + i0;
    const IY0 = fy + j0;
    const IX1 = fx + i1;
    const IY1 = fy + j1;
    const LW = W.shiftW;
    const MW = W.modW;
    // 三个区的名字 + 底线、两条竖分隔线
    const heads: [number, number, string, number][] = [
      [IX0, LW, 'SHIFT', W.title],
      [IX0 + LW, MW, 'MECH MOD', C.mod],
      [IX0 + LW + MW, IX1 - IX0 - LW - MW, 'CORE', C.base],
    ];
    for (const [x0, w, t, c] of heads) {
      text(x0 + 4, IY0 + 1, t, c);
      line(this.gs, x0 + 4, IY0 + 11, x0 + w - 6, IY0 + 11, W.rule);
    }
    for (const x of [IX0 + LW - 2, IX0 + LW + MW - 2]) line(this.gs, x, IY0 + 4, x, IY1 - 6, W.rule);

    // ① 整个背包：全暗那一帧打底，有等级的部件盖一张「只有那个部件亮」的图
    const bx = IX0 + Math.floor((LW - 80) / 2) - 2;
    const by = IY0 + W.packTop;
    const packReady = scene.textures.exists(UI.card.backpackId);
    if (packReady) {
      parts.push(scene.add.image(bx * s, by * s, UI.card.backpackId, 0).setOrigin(0).setScale(s));
      for (const r of ['gearbox', 'cooler', 'blast'] as Route[]) {
        const key = this.litPart(r);
        if (!key) continue;
        const img = scene.add.image(bx * s, by * s, key).setOrigin(0).setScale(s).setVisible(false);
        this.packLit.set(r, img);
        parts.push(img);
      }
    }
    // 引线和控件：烟囱阀门（顶）→ 上面一组；齿轮（左）→ 左下；散热片（右）→ 右下。引线画在背包上面
    parts.push(this.gl);
    const A = W.anchor;
    const GY = IY0 + W.lowerY;
    const blast = this.group('blast', R('blast').color, 3, bx + 40 - 13, IY0 + 14, null, 'left', text);
    text(bx + 40 + 17, IY0 + 15, R('blast').label, R('blast').color);
    this.leader([[bx + A.blast[0], by + A.blast[1]], [bx + A.blast[0], blast.bottom + 2]], R('blast').color);
    this.group('gearbox', R('gearbox').color, 3, IX0 + 4, GY, R('gearbox').label, 'left', text);
    this.leader([[bx + A.gearbox[0], by + A.gearbox[1]], [IX0 + 16, by + A.gearbox[1]], [IX0 + 16, GY - 2]], R('gearbox').color);
    this.group('cooler', R('cooler').color, 3, IX0 + LW - 8, GY, R('cooler').label, 'right', text);
    this.leader([[bx + A.cooler[0], by + A.cooler[1]], [IX0 + LW - 20, by + A.cooler[1]], [IX0 + LW - 20, GY - 2]], R('cooler').color);
    // 背包部件上的悬停区
    this.hoverZone(parts, 'gearbox', bx + A.gearbox[0] - 14, by + A.gearbox[1] - 16, 28, 30);
    this.hoverZone(parts, 'cooler', bx + A.cooler[0] - 12, by + A.cooler[1] - 18, 26, 34);
    this.hoverZone(parts, 'blast', bx + A.blast[0] - 18, by, 36, 20);

    // ② 机械改造：图标（当前级的图；0 级用 1 级的图压暗）+ 灯 + 加减
    MODS.forEach((id, i) => {
      const x = IX0 + LW + 1;
      const y = IY0 + 18 + i * W.modRow;
      const key = `ui_mod_${id}_1`;
      if (scene.textures.exists(key)) {
        const img = scene.add.image(x * s, y * s, key).setOrigin(0).setScale(s);
        this.modIcons.set(id, img);
        parts.push(img);
      }
      this.group(id, C.mod, 3, x + 34, y + 7, null, 'left', text);
      this.hoverZone(parts, id, x, y, 32, 32);
    });
    // ③ 核心属性：徽章 + 灯 + 加减
    CORE.forEach((id, i) => {
      const x = IX0 + LW + MW + 2;
      // 一行多高：原来 5 条每行 coreRow；2026-11-30 加了攻速是 6 条，按条数压到放得进框里（不超过 coreRow）
      const row = Math.min(W.coreRow, Math.floor((IY1 - IY0 - 15) / CORE.length));
      const y = IY0 + 15 + i * row;
      const gf = UI.card.glyphFrame[id] ?? i;
      if (scene.textures.exists(UI.card.glyphId) && scene.textures.get(UI.card.glyphId).has(String(gf))) {
        const img = scene.add.image(x * s, y * s, UI.card.glyphId, gf).setOrigin(0).setScale(s);
        this.coreIcons.set(id, img);
        parts.push(img);
      }
      const max = hooks.pool.find((u) => u.id === id)?.levels.length ?? 5;
      this.group(id, C.base, max, x + 35, y + 3, null, 'left', text, 7, 2);
      this.hoverZone(parts, id, x, y, 32, 32);
    });
    parts.push(this.gd);

    // 底下的按钮：全部满级、全部清空、关掉
    const P = W.plates;
    const plate = (cx: number, cy: number, label: string, act: () => void): void => {
      const x = fx + cx - P.w / 2;
      const y = fy + cy - 8;
      const b = W.button;
      this.gs.fillStyle(0x000000, 1).fillRect(x * s, y * s, (P.w + 1) * s, 17 * s);
      this.gs.fillStyle(b.face, 1).fillRect((x + 1) * s, (y + 1) * s, (P.w - 1) * s, 15 * s);
      this.gs.fillStyle(b.hi, 1).fillRect((x + 1) * s, (y + 1) * s, (P.w - 1) * s, s);
      this.gs.fillStyle(b.lo, 1).fillRect((x + 1) * s, (y + 15) * s, (P.w - 1) * s, s);
      text(fx + cx, fy + cy, label, b.sym, { origin: [0.5, 0.5], edge: false });
      const z = scene.add.zone(x * s, y * s, (P.w + 1) * s, 17 * s).setOrigin(0).setInteractive({ cursor: hoverCursor() });
      z.on('pointerdown', act);
      parts.push(z);
    };
    plate(P.maxAll[0], P.maxAll[1], 'MAX ALL', () => this.setAll(true));
    plate(P.clear[0], P.clear[1], 'CLEAR', () => this.setAll(false));
    plate(P.done[0], P.done[1], 'DONE', () => this.close());

    // 悬停说明：名字 + 几级（类别色）、下面一段说明
    this.tipG = scene.add.graphics();
    this.tipTitle = new PxText(scene, 0, 0, '', { font: 'body', color: 0xffffff, origin: [0, 0], edge: true });
    this.tipDesc = new PxText(scene, 0, 0, '', { font: 'body', color: W.tipText, origin: [0, 0], maxWidth: (W.tipW - 10) * s, lineSpacing: -2 });
    parts.push(this.tipG, this.tipTitle.obj, this.tipDesc.obj);
    this.hideTip();

    this.root = scene.add.container(0, 0, parts).setDepth(400);
    // 加减按钮的点击区放在最上面（建控件时 root 还没建）
    for (const z of this.pendingZones) this.root.add(z);
    this.refresh();
  }

  /** 背包剖面某个部件单独亮的那张图：第 i 帧和全暗那一帧不一样的像素（只做一次，存成贴图） */
  private litPart(r: Route): string | null {
    const key = `workbench_pack_${r}`;
    const tex = this.scene.textures;
    if (tex.exists(key)) return key;
    const src = tex.get(UI.card.backpackId).getSourceImage() as HTMLImageElement | HTMLCanvasElement;
    const n = 80;
    const grab = (i: number): ImageData | null => {
      const c = document.createElement('canvas');
      c.width = n;
      c.height = n;
      const ctx = c.getContext('2d', { willReadFrequently: true });
      if (!ctx) return null;
      ctx.drawImage(src, i * n, 0, n, n, 0, 0, n, n);
      return ctx.getImageData(0, 0, n, n);
    };
    const base = grab(0);
    const lit = grab(upgradeLook(this.hooks.packId, r, r).cutaway ?? 0);
    if (!base || !lit) return null;
    const out = new ImageData(n, n);
    for (let k = 0; k < n * n * 4; k += 4) {
      const diff = Math.abs(lit.data[k] - base.data[k]) + Math.abs(lit.data[k + 1] - base.data[k + 1]) + Math.abs(lit.data[k + 2] - base.data[k + 2]) + Math.abs(lit.data[k + 3] - base.data[k + 3]);
      if (diff > 24) out.data.set(lit.data.subarray(k, k + 4), k);
    }
    const c = tex.createCanvas(key, n, n);
    if (!c) return null;
    c.context.putImageData(out, 0, 0);
    c.refresh();
    return key;
  }

  /** 一组控件（可选类别名 + 灯一排 + 加减）。x 是左边（align = 'right' 时是右边）。返回这一组的下边 */
  private group(
    id: string, color: number, max: number, x: number, y: number, label: string | null, align: 'left' | 'right',
    text: (x: number, y: number, t: string, c: number, o?: Partial<{ origin: [number, number] }>) => PxText, step = 9, r = 3,
  ): { bottom: number } {
    const width = Math.max(max * step - (step - 2 * r - 2), 26);
    const left = align === 'right' ? x - width : x;
    let yy = y;
    if (label) {
      text(align === 'left' ? left : left + width, yy, label, color, { origin: [align === 'left' ? 0 : 1, 0] });
      yy += 10;
    }
    const g: Group = { id, color, max, lx: left + r + 1, ly: yy + r + 1, step, r, bx: align === 'left' ? left : left + width - 26, by: yy + 2 * r + 5 };
    this.groups.push(g);
    const s = this.s;
    for (const [dx, d] of [[0, -1], [15, 1]] as const) {
      const z = this.scene.add.zone((g.bx + dx) * s, g.by * s, 12 * s, 12 * s).setOrigin(0).setInteractive({ cursor: hoverCursor() });
      z.on('pointerdown', () => this.bump(id, d));
      this.pendingZones.push(z);
    }
    return { bottom: g.by + 11 };
  }

  /** 引线：折线（下面垫一格黑影）+ 起点一颗 3×3 的亮点 */
  private leader(pts: [number, number][], color: number): void {
    for (let i = 1; i < pts.length; i++) {
      line(this.gl, pts[i - 1][0], pts[i - 1][1] + 1, pts[i][0], pts[i][1] + 1, 0x000000);
      line(this.gl, pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], color);
    }
    const [x, y] = pts[0];
    const s = this.s;
    this.gl.fillStyle(0x000000, 1).fillRect((x - 2) * s, (y - 2) * s, 5 * s, 5 * s);
    this.gl.fillStyle(color, 1).fillRect((x - 1) * s, (y - 1) * s, 3 * s, 3 * s);
    dot(this.gl, x - 1, y - 1, 0xffffff);
  }

  private hoverZone(parts: Phaser.GameObjects.GameObject[], id: string, x: number, y: number, w: number, h: number): void {
    const s = this.s;
    const z = this.scene.add.zone(x * s, y * s, w * s, h * s).setOrigin(0).setInteractive();
    z.on('pointerover', () => this.showTip(id, x, y, w, h));
    z.on('pointerout', () => this.hideTip());
    parts.push(z);
  }

  private bump(id: string, d: number): void {
    const lv = this.hooks.levels()[id] ?? 0;
    const max = this.hooks.pool.find((u) => u.id === id)?.levels.length ?? 0;
    const next = Math.max(0, Math.min(max, lv + d));
    if (next === lv) return;
    this.hooks.set(id, next);
    this.hooks.sfx(d > 0 ? 'sfx_ui_confirm' : 'sfx_ui_move');
    this.refresh();
  }

  private setAll(max: boolean): void {
    for (const u of this.hooks.pool) this.hooks.set(u.id, max ? u.levels.length : 0);
    this.hooks.sfx('sfx_ui_confirm');
    this.refresh();
  }

  close(): void {
    this.hooks.sfx('sfx_ui_confirm');
    this.destroy();
    this.hooks.done();
  }

  /** 按现在的等级重画灯、按钮，换背包亮的部件和改造图标 */
  private refresh(): void {
    const lv = this.hooks.levels();
    const g = this.gd.clear();
    const s = this.s;
    const B = UI.workbench.button;
    for (const gr of this.groups) {
      const n = lv[gr.id] ?? 0;
      for (let i = 0; i < gr.max; i++) lamp(g, gr.lx + i * gr.step, gr.ly, gr.r, i < n ? gr.color : UI.card.lamp.off, i < n);
      // 减号到 0 级、加号到满级就变灰
      for (const [dx, plus, on] of [[0, false, n > 0], [15, true, n < gr.max]] as const) {
        const x = gr.bx + dx;
        const y = gr.by;
        g.fillStyle(0x000000, 1).fillRect(x * s, y * s, 12 * s, 12 * s);
        g.fillStyle(on ? B.face : B.off, 1).fillRect((x + 1) * s, (y + 1) * s, 10 * s, 10 * s);
        g.fillStyle(on ? B.hi : B.offHi, 1).fillRect((x + 1) * s, (y + 1) * s, 10 * s, s);
        g.fillStyle(on ? B.lo : B.offLo, 1).fillRect((x + 1) * s, (y + 10) * s, 10 * s, s);
        const c = on ? B.sym : B.offSym;
        g.fillStyle(c, 1).fillRect((x + 3) * s, (y + 5) * s, 6 * s, 2 * s);
        if (plus) g.fillRect((x + 5) * s, (y + 3) * s, 2 * s, 6 * s);
      }
    }
    for (const [r, img] of this.packLit) img.setVisible((lv[r] ?? 0) > 0);
    for (const [id, img] of this.modIcons) {
      const n = lv[id] ?? 0;
      const key = `ui_mod_${id}_${Math.max(1, n)}`;
      if (this.scene.textures.exists(key) && img.texture.key !== key) img.setTexture(key);
      if (n > 0) img.clearTint();
      else img.setTint(UI.workbench.dimTint);
    }
    for (const [id, img] of this.coreIcons) {
      if ((lv[id] ?? 0) > 0) img.clearTint();
      else img.setTint(UI.workbench.dimTint);
    }
  }

  /** 悬停说明：挂在 (x, y, w, h) 那块的右边（放不下就放左边），可以伸出面板 */
  private showTip(id: string, x: number, y: number, w: number, h: number): void {
    const u = this.hooks.pool.find((q) => q.id === id);
    if (!u) return;
    const W = UI.workbench;
    const s = this.s;
    const n = this.hooks.levels()[id] ?? 0;
    const def = u.levels[Math.max(0, n - 1)];
    const color = upgradeLook(this.hooks.packId, u.route, u.id).color;
    this.tipTitle.set(`${def.title.toUpperCase()}  ${n}/${u.levels.length}`).color(color);
    this.tipDesc.set(def.desc);
    const tw = W.tipW;
    const th = 16 + Math.ceil(this.tipDesc.height / s);
    const screenW = this.scene.scale.width / s;
    let left = x + w + 4;
    if (left + tw > screenW - 2) left = x - tw - 4;
    const top = Math.round(Phaser.Math.Clamp(y + h / 2 - th / 2, 2, this.scene.scale.height / s - th - 2));
    const g = this.tipG.clear();
    g.fillStyle(0x000000, 1).fillRect((left - 1) * s, (top - 1) * s, (tw + 2) * s, (th + 2) * s);
    g.fillStyle(color, 1).fillRect(left * s, top * s, tw * s, th * s);
    g.fillStyle(W.tipBg, 1).fillRect((left + 1) * s, (top + 1) * s, (tw - 2) * s, (th - 2) * s);
    this.tipTitle.at((left + 5) * s, (top + 3) * s).setVisible(true);
    this.tipDesc.at((left + 5) * s, (top + 14) * s).setVisible(true);
    this.tipG.setVisible(true);
  }

  private hideTip(): void {
    this.tipG.setVisible(false);
    this.tipTitle.setVisible(false);
    this.tipDesc.setVisible(false);
  }

  destroy(): void {
    this.root.destroy(true);
  }

}

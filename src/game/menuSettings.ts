import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { PxText } from './pixelFont';
import { SETTING_ROWS, settings, updateSettings, type Settings } from './settings';
import { hoverCursor } from './cursor';
import { dot } from './pixelDraw';

type Box = [number, number, number, number];

function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as unknown as Record<string, unknown> | undefined)?.[key];
  return (v as T) ?? def;
}

/** 主菜单美术版设置要的图（和暂停界面同一套）都到了才用 */
export function menuSettingsArtReady(scene: Phaser.Scene): boolean {
  const P = UI.pause;
  return [P.showcaseId, P.buttonId, P.trackId, P.knobId, P.toggleId].every((k) => scene.textures.exists(k));
}

interface Row {
  label: PxText;
  value: PxText | null;
  toggle: Phaser.GameObjects.Image | null;
  knob: Phaser.GameObjects.Image | null;
  groove: Box | null;
}

/**
 * 主菜单的设置（2026-11-27 Jacky：「主菜单的设置界面也稍微做一下美术化调整」）：和暂停界面同一套美术——
 * 带王冠和标题牌的大铁框（ui_pause_showcase，标题写 SETTINGS），框里每行「全名 + 黄铜滑条 + 百分比」，屏幕闪光用开关；框下面一个黄铜 BACK 按钮。
 * 键盘 ↑↓ 选、←→ 改、回车切开关 / 按 BACK；鼠标点、拖；Esc 由 MenuScene 退回。接口和旧的 SettingsPanel 一样（setVisible / destroy）。
 */
export class MenuSettings {
  readonly container: Phaser.GameObjects.Container;
  private readonly fill: Phaser.GameObjects.Graphics;
  private readonly rows: Row[] = [];
  private readonly back: { img: Phaser.GameObjects.Image; text: PxText };
  private cursor = 0;
  private drag = -1;
  private readonly keyHandler: (e: KeyboardEvent) => void;
  private readonly moveHandler: (p: Phaser.Input.Pointer) => void;
  private readonly upHandler: () => void;

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly onChange: (s: Settings) => void,
    private readonly onBack: () => void,
  ) {
    const P = UI.pause;
    const M = UI.menuSettings;
    const s = PIXEL.scale;
    const W = scene.scale.width / s;
    const H = scene.scale.height / s;
    const fr = scene.textures.get(P.showcaseId).get();
    const bt = scene.textures.get(P.buttonId).get();
    const fx = Math.round((W - fr.width) / 2);
    const fy = Math.round((H - fr.height - M.backGap - bt.height) / 2);
    const parts: Phaser.GameObjects.GameObject[] = [];
    const img = (x: number, y: number, key: string, frame?: number) => {
      const o = scene.add.image(x * s, y * s, key, frame).setOrigin(0).setScale(s);
      parts.push(o);
      return o;
    };
    parts.push(scene.add.rectangle(0, 0, scene.scale.width, scene.scale.height, 0x000000, M.dim).setOrigin(0).setInteractive());
    // 外面一圈纯黑（UI 统一黑边，1 格）
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) img(fx + dx, fy + dy, P.showcaseId).setTintFill(0x000000);
    img(fx, fy, P.showcaseId);
    const [tx, ty, tw, th] = slot<Box>(P.showcaseId, 'title', [113, 50, 138, 20]);
    parts.push(new PxText(scene, (fx + tx + tw / 2) * s, (fy + ty + th / 2) * s, 'SETTINGS', { font: 'title', color: P.titleColor, origin: [0.5, 0.5], edge: true, capCenter: true }).obj);

    const [ix, iy, iw, ih] = slot<Box>(P.showcaseId, 'inner', [34, 79, 291, 180]);
    const tk = scene.textures.get(P.trackId).get();
    const [gx, gy, gw, gh] = slot<Box>(P.trackId, 'groove', [11, 6, 66, 4]);
    const tg = scene.textures.get(P.toggleId).get();
    const n = SETTING_ROWS.length;
    const top = iy + Math.round((ih - n * M.rowPitch) / 2);
    const trackX = fx + ix + iw - M.pad - M.valueW - tk.width;
    this.fill = scene.add.graphics();
    const knobs: Phaser.GameObjects.Image[] = [];
    SETTING_ROWS.forEach((row, i) => {
      const ry = top + i * M.rowPitch;
      const cy = ry + Math.floor(M.rowPitch / 2);
      const label = new PxText(scene, (fx + ix + M.pad) * s, cy * s, row.label, { font: 'body', color: P.labelColor, origin: [0, 0.5], edge: true, capCenter: true });
      parts.push(label.obj);
      const r: Row = { label, value: null, toggle: null, knob: null, groove: null };
      if (row.kind === 'toggle') {
        r.toggle = img(trackX + tk.width - tg.width, cy - Math.floor(tg.height / 2), P.toggleId, 0);
      } else {
        const ty0 = cy - Math.floor(tk.height / 2);
        img(trackX, ty0, P.trackId, 0);
        r.groove = [trackX + gx, ty0 + gy, gw, gh];
        r.knob = scene.add.image(0, 0, P.knobId).setScale(s);
        knobs.push(r.knob);
        r.value = new PxText(scene, (fx + ix + iw - M.pad) * s, cy * s, '', { font: 'body', color: P.labelSel, origin: [1, 0.5], edge: true, capCenter: true });
        parts.push(r.value.obj);
      }
      const hit = scene.add.rectangle((fx + ix) * s, ry * s, iw * s, M.rowPitch * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
      hit.on('pointerover', () => this.select(i));
      hit.on('pointerdown', (p: Phaser.Input.Pointer) => {
        this.select(i);
        if (row.kind === 'toggle') this.change(1);
        else {
          this.drag = i;
          this.fromPointer(i, p);
        }
      });
      parts.splice(1, 0, hit);
      this.rows.push(r);
    });
    parts.push(this.fill, ...knobs);

    // 框下面的 BACK
    const bx = Math.round((W - bt.width) / 2);
    const by = fy + fr.height + M.backGap;
    const b = img(bx, by, P.buttonId, 0);
    const text = new PxText(scene, (bx + bt.width / 2) * s, (by + bt.height / 2) * s, 'BACK', { font: 'title', color: P.textColor, origin: [0.5, 0.5], capCenter: true });
    parts.push(text.obj);
    b.setInteractive({ cursor: hoverCursor() })
      .on('pointerover', () => this.select(n))
      .on('pointerdown', () => this.onBack());
    this.back = { img: b, text };

    this.container = scene.add.container(0, 0, parts).setDepth(100);
    this.keyHandler = (e: KeyboardEvent) => {
      if (!this.container.visible) return;
      const k = e.key;
      if (k === 'ArrowUp' || k === 'w' || k === 'W') this.select((this.cursor + n) % (n + 1), true);
      else if (k === 'ArrowDown' || k === 's' || k === 'S') this.select((this.cursor + 1) % (n + 1), true);
      else if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.change(-1);
      else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.change(1);
      else if (k === 'Enter' || k === ' ') {
        if (this.cursor === n) this.onBack();
        else if (SETTING_ROWS[this.cursor].kind === 'toggle') this.change(1);
      }
    };
    this.moveHandler = (p: Phaser.Input.Pointer) => {
      if (this.drag >= 0 && p.isDown && this.container.visible) this.fromPointer(this.drag, p);
    };
    this.upHandler = () => { this.drag = -1; };
    scene.input.keyboard?.on('keydown', this.keyHandler);
    scene.input.on('pointermove', this.moveHandler);
    scene.input.on('pointerup', this.upHandler);
    scene.events.once('shutdown', () => this.unhook());
    this.render();
  }

  setVisible(v: boolean): void {
    this.container.setVisible(v);
    this.render();
  }

  destroy(): void {
    this.unhook();
    this.container.destroy();
  }

  // ————————————————————————————————————————————————

  private unhook(): void {
    this.scene.input.keyboard?.off('keydown', this.keyHandler);
    this.scene.input.off('pointermove', this.moveHandler);
    this.scene.input.off('pointerup', this.upHandler);
  }

  private select(i: number, sound = false): void {
    if (i === this.cursor) return;
    this.cursor = i;
    this.render();
    if (sound) this.onChange(settings());
  }

  private change(d: number): void {
    const row = SETTING_ROWS[this.cursor];
    if (!row) return;
    const s = settings();
    if (row.kind === 'toggle') updateSettings({ [row.key]: !s[row.key] } as Partial<Settings>);
    else updateSettings({ [row.key]: Phaser.Math.Clamp(Math.round(((s[row.key] as number) + d * 0.1) * 10) / 10, 0, 1) } as Partial<Settings>);
    this.render();
    this.onChange(settings());
  }

  private fromPointer(i: number, p: Phaser.Input.Pointer): void {
    const g = this.rows[i].groove;
    if (!g) return;
    const v = Math.round(Phaser.Math.Clamp((p.x / PIXEL.scale - g[0]) / g[2], 0, 1) * 10) / 10;
    const row = SETTING_ROWS[i];
    if (settings()[row.key] === v) return;
    updateSettings({ [row.key]: v } as Partial<Settings>);
    this.render();
    this.onChange(settings());
  }

  private render(): void {
    const P = UI.pause;
    const s = settings();
    const F = P.fill;
    this.fill.clear();
    this.rows.forEach((r, i) => {
      r.label.color(i === this.cursor ? P.labelSel : P.labelColor);
      const row = SETTING_ROWS[i];
      if (r.toggle) {
        r.toggle.setFrame(s[row.key] ? 1 : 0);
        return;
      }
      const [gx, gy, gw, gh] = r.groove!;
      const v = s[row.key] as number;
      const n = Math.round(gw * v);
      for (let x = 0; x < n; x++) {
        for (let y = 0; y < gh; y++) dot(this.fill, gx + x, gy + y, y === 0 ? F.hi : y === gh - 1 ? F.lo : F.body);
      }
      r.knob!.setPosition((gx + Math.min(gw - 1, n) + 0.5) * PIXEL.scale, (gy + gh / 2) * PIXEL.scale);
      r.value!.set(`${Math.round(v * 100)}%`);
    });
    const onBack = this.cursor === this.rows.length;
    this.back.img.setFrame(onBack ? 1 : 0);
    this.back.text.color(onBack ? P.textSel : P.textColor);
  }
}

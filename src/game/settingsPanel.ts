import Phaser from 'phaser';
import { UI } from '../data/hud';
import { PxText } from './pixelFont';
import { SETTING_ROWS, settings, updateSettings, type Settings } from './settings';
import { hoverCursor } from './cursor';


/**
 * 设置面板：键盘（↑↓ 选行，←→ 改值）、鼠标（点 −/+ 或开关）、手柄（十字键 + A）都能用。
 * 改动立即生效并存盘，通过 onChange 通知调用方（比如立刻改音量）。
 */
export class SettingsPanel {
  readonly container: Phaser.GameObjects.Container;
  private cursor = 0;
  private readonly rows: { label: PxText; value: PxText; bar: Phaser.GameObjects.Graphics; y: number }[] = [];
  private readonly keyHandler: (e: KeyboardEvent) => void;

  constructor(private readonly scene: Phaser.Scene, x: number, y: number, private readonly onChange: (s: Settings) => void) {
    this.container = scene.add.container(x, y).setDepth(100);
    const w = 560;
    const rowH = 54;
    // 边框用一块大一圈的实心底板（描边的转角会落在半个美术像素上）
    const h = SETTING_ROWS.length * rowH + 30;
    // 面板边框：纯黑（UI 统一黑边，2026-11-27；原来是 COLORS.outline 深紫）
    const border = scene.add.rectangle(0, -2, w + 4, h + 4, 0x000000).setOrigin(0.5, 0);
    const bg = scene.add.rectangle(0, 0, w, h, 0x241f2a).setOrigin(0.5, 0);
    this.container.add([border, bg]);
    SETTING_ROWS.forEach((row, i) => {
      const ry = 22 + i * rowH;
      const label = new PxText(scene, -w / 2 + 24, ry + 14, row.label, { color: 0xffffff, origin: [0, 0.5], edge: true });
      const bar = scene.add.graphics();
      const value = new PxText(scene, w / 2 - 24, ry + 14, '', { color: UI.accent, origin: [1, 0.5], edge: true });
      const hit = scene.add.rectangle(0, ry + 14, w - 20, rowH - 6, 0xffffff, 0.001).setInteractive({ cursor: hoverCursor() });
      hit.on('pointerover', () => { this.cursor = i; this.render(); });
      hit.on('pointerdown', (p: Phaser.Input.Pointer) => {
        this.cursor = i;
        if (row.kind === 'toggle') this.change(1);
        else {
          // 点在滑条上直接设值
          const local = p.x - (this.container.x - w / 2 + 230);
          const v = Phaser.Math.Clamp(local / 220, 0, 1);
          updateSettings({ [row.key]: Math.round(v * 10) / 10 } as Partial<Settings>);
          this.onChange(settings());
          this.render();
        }
      });
      this.container.add([hit, label.obj, bar, value.obj]);
      this.rows.push({ label, value, bar, y: ry + 14 });
    });
    this.keyHandler = (e: KeyboardEvent) => {
      if (!this.container.visible) return;
      if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') this.move(-1);
      else if (e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') this.move(1);
      else if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') this.change(-1);
      else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D' || e.key === 'Enter') this.change(1);
    };
    scene.input.keyboard?.on('keydown', this.keyHandler);
    scene.events.once('shutdown', () => scene.input.keyboard?.off('keydown', this.keyHandler));
    this.render();
  }

  move(d: number): void {
    this.cursor = (this.cursor + d + SETTING_ROWS.length) % SETTING_ROWS.length;
    this.render();
  }

  change(d: number): void {
    const row = SETTING_ROWS[this.cursor];
    const s = settings();
    if (row.kind === 'toggle') updateSettings({ [row.key]: !s[row.key] } as Partial<Settings>);
    else updateSettings({ [row.key]: Phaser.Math.Clamp(Math.round(((s[row.key] as number) + d * 0.1) * 10) / 10, 0, 1) } as Partial<Settings>);
    this.onChange(settings());
    this.render();
  }

  setVisible(v: boolean): void {
    this.container.setVisible(v);
  }

  destroy(): void {
    this.scene.input.keyboard?.off('keydown', this.keyHandler);
    this.container.destroy();
  }

  private render(): void {
    const s = settings();
    SETTING_ROWS.forEach((row, i) => {
      const r = this.rows[i];
      const sel = i === this.cursor;
      r.label.color(sel ? UI.accent : 0xffffff);
      r.bar.clear();
      const ry = r.y;
      if (row.kind === 'slider') {
        const v = s[row.key] as number;
        // 完美像素：条的位置和大小都取偶数（1 个美术像素 = 2 屏幕像素）
        const by = Math.round((ry - 8) / 2) * 2;
        r.bar.fillStyle(0x000000, 1).fillRect(-52, by - 2, 224, 20);
        r.bar.fillStyle(0x1a1420, 1).fillRect(-50, by, 220, 16);
        r.bar.fillStyle(sel ? UI.accent : 0x9aa3ae, 1).fillRect(-50, by, Math.round((220 * v) / 2) * 2, 16);
        r.value.set(`${Math.round(v * 100)}%`);
      } else {
        r.value.set(s[row.key] ? 'ON' : 'OFF');
      }
    });
  }
}

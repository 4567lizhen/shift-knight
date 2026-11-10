import Phaser from 'phaser';
import { COLORS } from '../data/placeholders';
import { SETTING_ROWS, settings, updateSettings, type Settings } from './settings';

const FONT = 'Arial Black, Impact, Arial';
const hex = (c: number) => `#${c.toString(16).padStart(6, '0')}`;

/**
 * 设置面板：键盘（↑↓ 选行，←→ 改值）、鼠标（点 −/+ 或开关）、手柄（十字键 + A）都能用。
 * 改动立即生效并存盘，通过 onChange 通知调用方（比如立刻改音量）。
 */
export class SettingsPanel {
  readonly container: Phaser.GameObjects.Container;
  private cursor = 0;
  private readonly rows: { label: Phaser.GameObjects.Text; value: Phaser.GameObjects.Text; bar: Phaser.GameObjects.Graphics }[] = [];
  private readonly keyHandler: (e: KeyboardEvent) => void;

  constructor(private readonly scene: Phaser.Scene, x: number, y: number, private readonly onChange: (s: Settings) => void) {
    this.container = scene.add.container(x, y).setDepth(100);
    const w = 560;
    const rowH = 54;
    const bg = scene.add.rectangle(0, 0, w, SETTING_ROWS.length * rowH + 30, 0x241f2a, 0.96).setOrigin(0.5, 0).setStrokeStyle(4, COLORS.outline);
    this.container.add(bg);
    SETTING_ROWS.forEach((row, i) => {
      const ry = 22 + i * rowH;
      const label = scene.add.text(-w / 2 + 24, ry + 14, row.label, { fontFamily: FONT, fontSize: '18px', color: '#ffffff' }).setOrigin(0, 0.5);
      const bar = scene.add.graphics();
      const value = scene.add.text(w / 2 - 24, ry + 14, '', { fontFamily: FONT, fontSize: '18px', color: hex(COLORS.comicYellow) }).setOrigin(1, 0.5);
      const hit = scene.add.rectangle(0, ry + 14, w - 20, rowH - 6, 0xffffff, 0.001).setInteractive({ useHandCursor: true });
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
      this.container.add([hit, label, bar, value]);
      this.rows.push({ label, value, bar });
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
      r.label.setColor(sel ? hex(COLORS.comicYellow) : '#ffffff');
      r.bar.clear();
      const ry = r.label.y;
      if (row.kind === 'slider') {
        const v = s[row.key] as number;
        r.bar.fillStyle(0x1a1420, 1).fillRect(-50, ry - 7, 220, 14);
        r.bar.fillStyle(sel ? COLORS.comicYellow : 0x9aa3ae, 1).fillRect(-50, ry - 7, 220 * v, 14);
        r.value.setText(`${Math.round(v * 100)}%`);
      } else {
        r.value.setText(s[row.key] ? 'ON' : 'OFF');
      }
    });
  }
}

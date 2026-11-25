import Phaser from 'phaser';
import { UI } from '../../data/hud';
import { GROUND, PIXEL } from '../../data/pixel';
import { MENU, type MenuItemId } from '../../data/menu';
import { PxText } from '../pixelFont';
import { PixelLayer, even } from '../pixelLayer';
import { Rng } from '../../rules/rng';
import { SHIFT } from '../../data/balance';
import { AudioBus } from '../audioBus';
import { applyAudioSettings } from '../audioSettings';
import { settings } from '../settings';
import { SettingsPanel } from '../settingsPanel';
import { displayScale } from '../assets';

type Mode = 'menu' | 'settings' | 'howto' | 'quit';

/**
 * 主菜单（2026-11-25 Jacky 改）：START / SETTINGS / HOW TO PLAY / QUIT 四个按钮，画面上不放操作说明。
 * 鼠标、方向键 / WASD + 回车 / 空格、手柄（十字键 + A，B 返回）都能用；Shift 短按换下一项、长按确认。
 * 背景和标题字等美术样图定了再换（见 data/menu.ts）。
 */
export class MenuScene extends Phaser.Scene {
  private cursor = 0;
  private mode: Mode = 'menu';
  private items: PxText[] = [];
  private marker!: Phaser.GameObjects.Graphics;
  private markerLayer!: PixelLayer;
  private panel: SettingsPanel | null = null;
  private overlay: Phaser.GameObjects.Container | null = null;
  private starting = false;
  /** Shift / 手柄 A 按住了多久（秒），null = 没按 */
  private holdT: number | null = null;
  private holdFired = false;
  private padPrev = { up: false, down: false, a: false, b: false };
  private bus!: AudioBus;

  constructor() {
    super('menu');
  }

  create(): void {
    const { width } = this.scale;
    this.cursor = 0;
    this.mode = 'menu';
    this.items = [];
    this.panel = null;
    this.overlay = null;
    this.starting = false;
    this.holdT = null;
    this.holdFired = false;
    applyAudioSettings(this.game);

    // 主菜单曲：浏览器要等玩家第一次点按才允许出声，所以等声音解锁后再放
    this.bus = new AudioBus(this);
    const playMenu = () => { if (!this.starting) this.bus.playMusic('music_menu'); };
    if (this.sound.locked) this.sound.once(Phaser.Sound.Events.UNLOCKED, playMenu);
    else playMenu();
    this.events.once('shutdown', () => {
      this.sound.off(Phaser.Sound.Events.UNLOCKED, playMenu);
      this.bus.destroy();
    });

    const art = this.textures.exists(MENU.bg.id);
    if (art) this.add.image(0, 0, MENU.bg.id).setOrigin(0).setScale(displayScale(this, MENU.bg.id));
    else this.drawBackground();
    if (!art || !MENU.bg.hasTitle) new PxText(this, width / 2, MENU.title.y, 'SHIFT KNIGHT', { size: MENU.title.size, color: UI.accent, origin: [0.5, 0.5], shadow: true });

    MENU.items.forEach((it, i) => {
      const t = new PxText(this, MENU.x, MENU.y + i * MENU.gap, it.label, { size: MENU.size, color: MENU.color, origin: [0, 0.5], shadow: true });
      const b = t.obj.getBounds();
      // 点击区比字大一圈，往左包住选中三角
      const hit = this.add.rectangle(b.x - 30, b.y - 8, b.width + 60, b.height + 16, 0xffffff, 0.001).setOrigin(0).setInteractive({ useHandCursor: true });
      hit.on('pointerover', () => { if (this.mode === 'menu' && this.cursor !== i) { this.cursor = i; this.refresh(true); } });
      hit.on('pointerdown', () => { if (this.mode === 'menu') { this.cursor = i; this.confirm(); } });
      this.items.push(t);
    });
    this.marker = this.add.graphics();
    this.markerLayer = new PixelLayer(this, this.marker, 2);
    this.refresh(false);

    const kb = this.input.keyboard!;
    kb.on('keydown', (e: KeyboardEvent) => this.onKey(e));
    kb.on('keyup-SHIFT', () => this.onShiftUp());
  }

  // ———————————————————————————— 输入 ————————————————————————————

  private onKey(e: KeyboardEvent): void {
    if (this.mode === 'quit') {
      this.closeOverlay();
      return;
    }
    if (e.key === 'Escape') {
      this.back();
      return;
    }
    if (e.key === 'Shift') {
      // 键盘自动连发的不算新的一下
      if (!e.repeat && this.holdT === null) {
        this.holdT = 0;
        this.holdFired = false;
      }
      return;
    }
    if (this.mode === 'howto') {
      if (e.key === 'Enter' || e.key === ' ') this.back();
      return;
    }
    if (this.mode !== 'menu') return;
    if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') this.move(-1);
    else if (e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') this.move(1);
    else if (e.key === 'Enter' || e.key === ' ') this.confirm();
  }

  /** Shift 松开：没到长按阈值 = 短按 = 换下一项 */
  private onShiftUp(): void {
    const short = this.holdT !== null && !this.holdFired && this.holdT < SHIFT.holdThresholdSec;
    this.holdT = null;
    if (!short || !MENU.shiftNav) return;
    if (this.mode === 'menu') this.move(1);
    else if (this.mode === 'howto') this.back();
  }

  private move(d: number): void {
    const n = MENU.items.length;
    this.cursor = (this.cursor + d + n) % n;
    this.refresh(true);
  }

  private confirm(): void {
    if (this.starting) return;
    const id: MenuItemId = MENU.items[this.cursor].id;
    this.bus.sfx('sfx_ui_confirm');
    if (id === 'start') this.start();
    else if (id === 'settings') this.openSettings();
    else if (id === 'howto') this.openHowTo();
    else this.quit();
  }

  /** ESC / 手柄 B：从设置、操作说明退回菜单 */
  private back(): void {
    if (this.mode === 'settings') {
      this.panel?.setVisible(false);
      this.mode = 'menu';
      this.refresh(false);
    } else if (this.mode === 'howto' || this.mode === 'quit') {
      this.closeOverlay();
    }
  }

  // ———————————————————————————— 四个按钮 ————————————————————————————

  private start(): void {
    this.starting = true;
    if (settings().flashes) this.cameras.main.flash(120, 255, 210, 63);
    this.time.delayedCall(140, () => this.scene.start('game'));
  }

  private openSettings(): void {
    this.mode = 'settings';
    if (!this.panel) {
      this.panel = new SettingsPanel(this, this.scale.width / 2, 260, () => {
        applyAudioSettings(this.game);
        this.bus.applySettings();
        this.bus.sfx('sfx_ui_move');
      });
    } else {
      this.panel.setVisible(true);
    }
    this.refresh(false);
  }

  /**
   * 操作说明（临时版）：三行，每行一个键位图 + 两三个词。真正的「教学操作」怎么做（能玩的教学关还是一页说明）还没定，Jacky 定了再换。
   */
  private openHowTo(): void {
    this.mode = 'howto';
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x07060a, 0.86).setOrigin(0);
    const g = this.add.graphics();
    const rows: [string, string][] = [
      ['HOLD SHIFT', 'GEAR UP'],
      ['TAP SHIFT', 'GEAR DOWN'],
      ['MOUSE / WASD', 'STEER'],
    ];
    const parts: Phaser.GameObjects.GameObject[] = [dim, g];
    rows.forEach(([key, what], i) => {
      const y = 260 + i * 80;
      const k = new PxText(this, width / 2 - 40, y, key, { size: 2, color: 0x1a1420, origin: [1, 0.5] });
      const b = k.obj.getBounds();
      // 键帽：浅色底 + 深色下沿
      g.fillStyle(0x6a6270, 1).fillRect(Math.round((b.x - 14) / 2) * 2, Math.round((b.y - 8) / 2) * 2, Math.round((b.width + 28) / 2) * 2, Math.round((b.height + 22) / 2) * 2);
      g.fillStyle(0xe6e1d8, 1).fillRect(Math.round((b.x - 14) / 2) * 2, Math.round((b.y - 10) / 2) * 2, Math.round((b.width + 28) / 2) * 2, Math.round((b.height + 18) / 2) * 2);
      const w = new PxText(this, width / 2 + 10, y, what, { size: 3, color: UI.accent, origin: [0, 0.5], shadow: true });
      parts.push(k.obj, w.obj);
      k.obj.setDepth(1);
    });
    g.setDepth(0.5);
    this.overlay = this.add.container(0, 0, parts).setDepth(50);
    dim.setInteractive().on('pointerdown', () => this.back());
    this.refresh(false);
  }

  /** 网页里不能真的关掉页面：退出全屏，黑屏道别，按任意键 / 点一下回菜单 */
  private quit(): void {
    this.mode = 'quit';
    if (this.scale.isFullscreen) this.scale.stopFullscreen();
    this.bus.stopMusic();
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0);
    const t = new PxText(this, width / 2, height / 2, MENU.quitText, { size: 3, color: 0xb8b0a2, origin: [0.5, 0.5] });
    this.overlay = this.add.container(0, 0, [dim, t.obj]).setDepth(60);
    dim.setInteractive().on('pointerdown', () => this.closeOverlay());
    this.refresh(false);
  }

  private closeOverlay(): void {
    const wasQuit = this.mode === 'quit';
    this.overlay?.destroy();
    this.overlay = null;
    this.mode = 'menu';
    if (wasQuit) this.bus.playMusic('music_menu');
    this.refresh(false);
  }

  // ———————————————————————————— 画 ————————————————————————————

  /** 选中项变色，左边画一个小三角；sound = 换项时响一声 */
  private refresh(sound: boolean): void {
    if (sound) this.bus.sfx('sfx_ui_move');
    const show = this.mode === 'menu';
    this.items.forEach((t, i) => {
      t.color(i === this.cursor ? UI.accent : MENU.color);
      // 设置面板和退出黑屏时藏起按钮（面板摆在中间会压住半个按钮）
      t.obj.setVisible(this.mode !== 'quit' && this.mode !== 'settings');
    });
    const g = this.marker;
    g.clear();
    if (!show) return;
    const b = this.items[this.cursor].obj.getBounds();
    const cy = Math.round((b.y + b.height / 2) / 2) * 2;
    const x = Math.round((b.x - 26) / 2) * 2;
    g.fillStyle(UI.accent, 1).fillTriangle(x - 4, cy - 12, x - 4, cy + 12, x + 12, cy);
  }

  /** 背景：地牢石板随机铺（和游戏里一样每行错开），压暗。美术的主菜单背景定了再换 */
  private drawBackground(): void {
    const { width, height } = this.scale;
    if (!this.textures.exists(GROUND.tileId)) return;
    const s = PIXEL.scale;
    const t = this.textures.get(GROUND.tileId).get(0).width;
    const n = Math.max(1, this.textures.get(GROUND.tileId).frameTotal - 1);
    const cols = Math.ceil(width / s / t) + 2;
    const rows = Math.ceil(height / s / t) + 1;
    const rt = this.add.renderTexture(0, 0, even(width / s), even(height / s)).setOrigin(0).setScale(s);
    const rng = new Rng(GROUND.seed);
    rt.beginDraw();
    for (let r = 0; r < rows; r++) {
      const shift = GROUND.rowShiftArt * Math.floor(rng.next() * GROUND.rowShiftSteps);
      for (let c = -1; c < cols; c++) rt.stamp(GROUND.tileId, Math.floor(rng.next() * n), c * t + shift, r * t, { originX: 0, originY: 0, skipBatch: true });
    }
    rt.endDraw();
    this.add.rectangle(0, 0, width, height, 0x07060a, 0.78).setOrigin(0);
  }

  override update(_t: number, deltaMs: number): void {
    this.markerLayer.render();
    // Shift / 手柄 A 长按 = 确认
    if (this.holdT !== null && !this.holdFired) {
      this.holdT += deltaMs / 1000;
      if (this.holdT >= SHIFT.holdThresholdSec && MENU.shiftNav) {
        this.holdFired = true;
        if (this.mode === 'menu') this.confirm();
        else if (this.mode === 'howto' || this.mode === 'quit') this.back();
      }
    }
    this.pollPad();
  }

  private pollPad(): void {
    const pad = this.input.gamepad?.pad1;
    if (!pad) return;
    const now = { up: pad.up || pad.leftStick.y < -0.6, down: pad.down || pad.leftStick.y > 0.6, a: pad.A, b: pad.B };
    if (this.mode === 'menu') {
      if (now.up && !this.padPrev.up) this.move(-1);
      if (now.down && !this.padPrev.down) this.move(1);
      if (now.a && !this.padPrev.a) this.confirm();
    } else if ((now.b && !this.padPrev.b) || (this.mode !== 'settings' && now.a && !this.padPrev.a)) {
      this.back();
    }
    this.padPrev = now;
  }
}

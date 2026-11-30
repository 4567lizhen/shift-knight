import { COMICS } from '../../data/levels';
import { progress } from '../progress';
import { comicReady } from './ComicScene';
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
import { MenuSettings, menuSettingsArtReady } from '../menuSettings';
import { displayScale } from '../assets';
import { HowToPage } from '../howToPage';
import { LeaderboardPage } from '../leaderboardPage';
import { MenuBackdrop } from '../menuBackdrop';
import { hoverCursor, setCursorMode } from '../cursor';

type Mode = 'menu' | 'settings' | 'howto' | 'board' | 'quit';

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
  /** 设置：美术版（MenuSettings，图齐了才用）或原来代码画的 SettingsPanel */
  private panel: SettingsPanel | MenuSettings | null = null;
  private overlay: Phaser.GameObjects.Container | null = null;
  private howTo: HowToPage | null = null;
  private board: LeaderboardPage | null = null;
  private backdrop: MenuBackdrop | null = null;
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
    setCursorMode(this, 'menu');
    const { width } = this.scale;
    this.cursor = 0;
    this.mode = 'menu';
    this.items = [];
    this.panel = null;
    this.overlay = null;
    this.howTo = null;
    this.board = null;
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

    // 分层会动的背景（美术拆好的 13 层）；缺层就退回整张 menu_bg，再没有就是旧的石板底
    this.backdrop = MenuBackdrop.create(this);
    const art = this.backdrop !== null || this.textures.exists(MENU.bg.id);
    if (!this.backdrop && art) this.add.image(0, 0, MENU.bg.id).setOrigin(0).setScale(displayScale(this, MENU.bg.id));
    else if (!art) this.drawBackground();
    if (!art || !MENU.bg.hasTitle) new PxText(this, width / 2, MENU.title.y, 'SHIFT KNIGHT', { size: MENU.title.size, color: UI.accent, origin: [0.5, 0.5], shadow: true });

    MENU.items.forEach((it, i) => {
      const t = new PxText(this, MENU.x, MENU.y + i * MENU.gap, it.label, { size: MENU.size, color: MENU.color, origin: [0, 0.5], shadow: true });
      const b = t.obj.getBounds();
      // 点击区比字大一圈，往左包住选中三角
      const hit = this.add.rectangle(b.x - 30, b.y - 8, b.width + 60, b.height + 16, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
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
      // 2026-11-30 HOW TO PLAY 有两页了：左右键翻页，Enter / 空格退回
      if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') this.howTo?.turn(-1);
      else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') this.howTo?.turn(1);
      else if (e.key === 'Enter' || e.key === ' ') this.back();
      return;
    }
    if (this.mode === 'board') {
      this.board?.key(e);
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
    // HOW TO PLAY：短按翻下一页（长按照旧退回）
    else if (this.mode === 'howto') this.howTo?.nextPage();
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
    else if (id === 'board') this.openBoard();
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
    } else if (this.mode === 'howto' || this.mode === 'board' || this.mode === 'quit') {
      this.closeOverlay();
    }
  }

  // ———————————————————————————— 四个按钮 ————————————————————————————

  /**
   * START（2026-11-27 Jacky：「玩家在主菜单点击开始游戏之后不会直接进入到场景当中，而是会进入到一个关卡选择界面」）：
   * 进关卡选择；第一次按 START 先放开场漫画（有图才放，src/game/scenes/ComicScene.ts）
   */
  private start(): void {
    this.starting = true;
    if (settings().flashes) this.cameras.main.flash(120, 255, 210, 63);
    const first = !progress().comics.includes(COMICS.opening) && comicReady(COMICS.opening);
    this.time.delayedCall(140, () => {
      if (first) this.scene.start('comic', { group: COMICS.opening, next: { scene: 'levels' } });
      else this.scene.start('levels');
    });
  }

  private openSettings(): void {
    this.mode = 'settings';
    if (!this.panel) {
      const changed = (): void => {
        applyAudioSettings(this.game);
        this.bus.applySettings();
        this.bus.sfx('sfx_ui_move');
      };
      this.panel = menuSettingsArtReady(this) ? new MenuSettings(this, changed, () => this.back()) : new SettingsPanel(this, this.scale.width / 2, 260, changed);
    } else {
      this.panel.setVisible(true);
    }
    this.refresh(false);
  }

  /** 操作说明：一页四格的图解（2026-11-25 Jacky：「一页图解就够」，见 howToPage.ts） */
  private openHowTo(): void {
    this.mode = 'howto';
    this.howTo = new HowToPage(this, () => this.back());
    this.refresh(false);
  }

  /** 排行榜：直接在游戏里看（2026-11-29 Jacky：不要跳到别的网站），见 leaderboardPage.ts */
  private openBoard(): void {
    this.mode = 'board';
    this.board = new LeaderboardPage(this, { onBack: () => this.back(), sfx: (id) => this.bus.sfx(id) });
    this.refresh(false);
  }

  /** 网页里不能真的关掉页面：退出全屏，黑屏道别，按任意键 / 点一下回菜单 */
  private quit(): void {
    this.mode = 'quit';
    if (this.scale.isFullscreen) this.scale.stopFullscreen();
    this.bus.stopMusic();
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 1).setOrigin(0);
    const t = new PxText(this, width / 2, height / 2, MENU.quitText, { size: 3, color: 0xb8b0a2, origin: [0.5, 0.5], edge: true });
    this.overlay = this.add.container(0, 0, [dim, t.obj]).setDepth(60);
    dim.setInteractive().on('pointerdown', () => this.closeOverlay());
    this.refresh(false);
  }

  private closeOverlay(): void {
    const wasQuit = this.mode === 'quit';
    this.overlay?.destroy();
    this.overlay = null;
    this.howTo?.destroy();
    this.howTo = null;
    this.board?.destroy();
    this.board = null;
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
      // 只在菜单本身显示按钮：设置面板摆在中间会压住半个按钮，图解页和退出黑屏后面也不该透出来
      t.obj.setVisible(this.mode === 'menu');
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
    this.backdrop?.update(deltaMs / 1000);
    this.howTo?.update(deltaMs / 1000);
    this.board?.update(deltaMs / 1000);
    // Shift / 手柄 A 长按 = 确认
    if (this.holdT !== null && !this.holdFired) {
      this.holdT += deltaMs / 1000;
      if (this.holdT >= SHIFT.holdThresholdSec && MENU.shiftNav) {
        this.holdFired = true;
        if (this.mode === 'menu') this.confirm();
        else if (this.mode === 'howto' || this.mode === 'board' || this.mode === 'quit') this.back();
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

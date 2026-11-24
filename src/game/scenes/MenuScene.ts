import Phaser from 'phaser';
import { COLORS } from '../../data/placeholders';
import { UI } from '../../data/hud';
import { GROUND, PIXEL } from '../../data/pixel';
import { PxText } from '../pixelFont';
import { PixelLayer, even } from '../pixelLayer';
import { Rng } from '../../rules/rng';
import { SHIFT } from '../../data/balance';
import { AudioBus } from '../audioBus';
import { applyAudioSettings } from '../audioSettings';
import { settings } from '../settings';
import { SettingsPanel } from '../settingsPanel';


/** 主菜单：长按 Shift 开始（顺便教会唯一的操作），也可以点按钮或按手柄 A。 */
export class MenuScene extends Phaser.Scene {
  /** 按住 Shift 的累计秒数，null = 没按（用每帧 delta 累加，不依赖时钟的绝对值） */
  private holdStart: number | null = null;
  private ring!: Phaser.GameObjects.Graphics;
  private ringLayer!: PixelLayer;
  private panel: SettingsPanel | null = null;
  private starting = false;
  private padPrev = false;
  private bus!: AudioBus;

  constructor() {
    super('menu');
  }

  create(): void {
    const { width, height } = this.scale;
    this.holdStart = null;
    this.starting = false;
    this.panel = null;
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

    this.drawBackground();

    const title = new PxText(this, width / 2, 170, 'SHIFT KNIGHT', { size: 6, color: UI.accent, origin: [0.5, 0.5], shadow: true }).obj;
    this.tweens.add({ targets: title, alpha: 0.82, duration: 1400, yoyo: true, repeat: -1, ease: 'Sine.InOut' });
    new PxText(this, width / 2, 262, 'ONE KEY. FIVE GEARS. DON’T BLOW UP.', { size: 2, color: 0xffffff, origin: [0.5, 0.5], shadow: true });

    // 蓄力圈是代码画的：画进半分辨率图层，落在美术像素格上
    this.ring = this.add.graphics();
    this.ringLayer = new PixelLayer(this, this.ring, 1);
    new PxText(this, width / 2, 400, 'HOLD  SHIFT  TO  START', { size: 2, color: 0xffffff, origin: [0.5, 0.5], shadow: true });

    const help = [
      'STEER  —  MOUSE  /  WASD  /  LEFT STICK',
      'HOLD SHIFT  —  GEAR UP        TAP SHIFT  —  GEAR DOWN',
      'HIGH GEARS RUN HOT.  OVERHEAT  =  BIG BOOM  (IT HURTS YOU TOO)',
    ];
    new PxText(this, width / 2, 530, help.join('\n'), { color: 0xe8e2d6, origin: [0.5, 0.5], align: 1, shadow: true });

    const settingsBtn = new PxText(this, width - 30, height - 30, 'SETTINGS', { size: 2, color: COLORS.energy, origin: [1, 1], shadow: true }).obj.setInteractive({ useHandCursor: true });
    settingsBtn.on('pointerdown', () => this.toggleSettings());
    const startBtn = new PxText(this, width / 2, 452, '[ CLICK TO START ]', { color: 0x9aa3ae, origin: [0.5, 0.5] }).obj.setInteractive({ useHandCursor: true });
    startBtn.on('pointerdown', () => this.start());

    const kb = this.input.keyboard!;
    kb.on('keydown-SHIFT', () => { if (!this.panel?.container.visible && this.holdStart === null) this.holdStart = 0; });
    kb.on('keyup-SHIFT', () => { this.holdStart = null; });
    kb.on('keydown-ESC', () => { if (this.panel?.container.visible) this.toggleSettings(); });
  }

  /** 背景：地牢石板随机铺（和游戏里一样每行错开），压暗。没有石板图就是纯黑 */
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

  private toggleSettings(): void {
    if (!this.panel) {
      this.panel = new SettingsPanel(this, this.scale.width / 2, 300, () => {
        applyAudioSettings(this.game);
        this.bus.applySettings();
        this.bus.sfx('sfx_ui_move');
      });
      return;
    }
    this.panel.setVisible(!this.panel.container.visible);
  }

  private start(): void {
    if (this.starting) return;
    this.starting = true;
    this.bus.sfx('sfx_ui_confirm');
    if (settings().flashes) this.cameras.main.flash(120, 255, 210, 63);
    this.time.delayedCall(140, () => this.scene.start('game'));
  }

  override update(_t: number, deltaMs: number): void {
    const { width } = this.scale;
    const g = this.ring;
    g.clear();
    const pad = this.input.gamepad?.pad1;
    const padA = !!pad && (pad.A || (pad.buttons[5]?.pressed ?? false));
    if (padA && !this.padPrev && this.holdStart === null) this.holdStart = 0;
    if (!padA && this.padPrev) this.holdStart = null;
    this.padPrev = padA;

    if (this.holdStart !== null) this.holdStart += deltaMs / 1000;
    const p = this.holdStart === null ? 0 : Math.min(1, this.holdStart / (SHIFT.holdThresholdSec * 2));
    g.lineStyle(10, 0x1a1420, 0.8).strokeCircle(width / 2, 330, 34);
    if (p > 0) {
      g.lineStyle(10, UI.accent, 1);
      g.beginPath().arc(width / 2, 330, 34, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2, false).strokePath();
    }
    g.fillStyle(COLORS.knight, 1).fillCircle(width / 2, 330, 18);
    this.ringLayer.render();
    if (p >= 1) this.start();
  }
}

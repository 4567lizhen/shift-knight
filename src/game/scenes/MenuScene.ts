import Phaser from 'phaser';
import { COLORS } from '../../data/placeholders';
import { SHIFT } from '../../data/balance';
import { AudioBus } from '../audioBus';
import { applyAudioSettings } from '../audioSettings';
import { settings } from '../settings';
import { SettingsPanel } from '../settingsPanel';

const FONT = 'Arial Black, Impact, Arial';
const hex = (c: number) => `#${c.toString(16).padStart(6, '0')}`;

/** 主菜单：长按 Shift 开始（顺便教会唯一的操作），也可以点按钮或按手柄 A。 */
export class MenuScene extends Phaser.Scene {
  /** 按住 Shift 的累计秒数，null = 没按（用每帧 delta 累加，不依赖时钟的绝对值） */
  private holdStart: number | null = null;
  private ring!: Phaser.GameObjects.Graphics;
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

    this.add.tileSprite(0, 0, width, height, 'tile_ground_stone').setOrigin(0).setAlpha(0.35);
    this.add.rectangle(0, 0, width, height, 0x120e16, 0.55).setOrigin(0);

    const title = this.add.text(width / 2, 170, 'SHIFT KNIGHT', { fontFamily: FONT, fontSize: '96px', color: hex(COLORS.comicYellow), stroke: '#1a1420', strokeThickness: 14 }).setOrigin(0.5).setAngle(-4);
    this.tweens.add({ targets: title, scale: 1.04, duration: 430, yoyo: true, repeat: -1, ease: 'Sine.InOut' });
    this.add.text(width / 2, 262, 'ONE KEY. FIVE GEARS. DON’T BLOW UP.', { fontFamily: FONT, fontSize: '22px', color: '#ffffff', stroke: '#1a1420', strokeThickness: 5 }).setOrigin(0.5);

    this.ring = this.add.graphics();
    this.add.text(width / 2, 400, 'HOLD  SHIFT  TO  START', { fontFamily: FONT, fontSize: '30px', color: '#ffffff', stroke: '#1a1420', strokeThickness: 6 }).setOrigin(0.5);

    const help = [
      'STEER  —  MOUSE  /  WASD  /  LEFT STICK',
      'HOLD SHIFT  —  GEAR UP        TAP SHIFT  —  GEAR DOWN',
      'HIGH GEARS RUN HOT.  OVERHEAT  =  BIG BOOM  (IT HURTS YOU TOO)',
    ];
    this.add.text(width / 2, 520, help.join('\n'), { fontFamily: 'Arial', fontSize: '18px', color: '#e8e2d6', align: 'center', lineSpacing: 10 }).setOrigin(0.5);

    const settingsBtn = this.add.text(width - 30, height - 30, 'SETTINGS', { fontFamily: FONT, fontSize: '20px', color: hex(COLORS.energy), stroke: '#1a1420', strokeThickness: 5 })
      .setOrigin(1, 1).setInteractive({ useHandCursor: true });
    settingsBtn.on('pointerdown', () => this.toggleSettings());
    const startBtn = this.add.text(width / 2, 452, '[ CLICK TO START ]', { fontFamily: FONT, fontSize: '16px', color: '#9aa3ae' }).setOrigin(0.5).setInteractive({ useHandCursor: true });
    startBtn.on('pointerdown', () => this.start());

    const kb = this.input.keyboard!;
    kb.on('keydown-SHIFT', () => { if (!this.panel?.container.visible && this.holdStart === null) this.holdStart = 0; });
    kb.on('keyup-SHIFT', () => { this.holdStart = null; });
    kb.on('keydown-ESC', () => { if (this.panel?.container.visible) this.toggleSettings(); });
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
      g.lineStyle(10, COLORS.comicYellow, 1);
      g.beginPath().arc(width / 2, 330, 34, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2, false).strokePath();
    }
    g.fillStyle(COLORS.knight, 1).fillCircle(width / 2, 330, 18);
    if (p >= 1) this.start();
  }
}

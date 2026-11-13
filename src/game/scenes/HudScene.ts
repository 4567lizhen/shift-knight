import Phaser from 'phaser';
import { GEARS, HEAT } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import type { UpgradeChoice } from '../../rules/upgrades';
import type { GameScene, RunSummary } from './GameScene';
import { SettingsPanel } from '../settingsPanel';
import { applyAudioSettings } from '../audioSettings';

const FONT = 'Arial Black, Impact, Arial';
const ROUTE_COLOR: Record<string, number> = { gearbox: 0xe8a93a, cooler: 0x5fb8ff, blast: 0xff4a1c, base: 0x9aa3ae };
const ROUTE_LABEL: Record<string, string> = { gearbox: 'GEARBOX', cooler: 'COOLER', blast: 'BLAST', base: 'CORE' };

const hex = (c: number) => `#${c.toString(16).padStart(6, '0')}`;

/** 屏幕上的所有 UI：生命、能量、档位表、热量条、计时、击杀、连击、升级三选一、暂停、结算。 */
export class HudScene extends Phaser.Scene {
  private game_!: GameScene;
  private g!: Phaser.GameObjects.Graphics;
  private timerText!: Phaser.GameObjects.Text;
  private killText!: Phaser.GameObjects.Text;
  private comboText!: Phaser.GameObjects.Text;
  private levelText!: Phaser.GameObjects.Text;
  private gearTexts: Phaser.GameObjects.Text[] = [];
  private lockText!: Phaser.GameObjects.Text;
  private debugText!: Phaser.GameObjects.Text;
  private bossLabel!: Phaser.GameObjects.Text;
  private cards: Phaser.GameObjects.Container[] = [];
  private choices: UpgradeChoice[] = [];
  private cursor = 0;
  private overlay: Phaser.GameObjects.Container | null = null;
  private paused = false;
  private panel: SettingsPanel | null = null;
  private endShown = false;
  private padPrev = { left: false, right: false, a: false, start: false };
  private lastGear = 1;
  private gearPop = 0;

  constructor() {
    super('hud');
  }

  create(): void {
    this.game_ = this.scene.get('game') as GameScene;
    this.cards = [];
    this.choices = [];
    this.overlay = null;
    this.paused = false;
    this.panel = null;
    this.endShown = false;
    this.g = this.add.graphics();
    const { width } = this.scale;

    this.timerText = this.add.text(width / 2, 30, '00:00', this.style(30, COLORS.comicYellow)).setOrigin(0.5);
    this.killText = this.add.text(width - 24, 22, '0', this.style(34, 0xffffff)).setOrigin(1, 0);
    this.add.text(width - 24, 62, 'KILLS', this.style(14, 0x9aa3ae)).setOrigin(1, 0);
    this.comboText = this.add.text(width - 24, 86, '', this.style(26, COLORS.comicYellow)).setOrigin(1, 0);
    this.levelText = this.add.text(24, 46, 'LV 1', this.style(16, COLORS.energy));
    this.lockText = this.add.text(width / 2, 600, '', this.style(18, COLORS.heat1)).setOrigin(0.5);
    this.debugText = this.add.text(12, 700, '', { fontFamily: 'Consolas, monospace', fontSize: '12px', color: '#c8c8c8' }).setOrigin(0, 1);
    this.bossLabel = this.add.text(width / 2, 70, '', this.style(16, COLORS.danger)).setOrigin(0.5);
    this.gearTexts = GEARS.map((_, i) => this.add.text(0, 0, String(i + 1), this.style(22, 0xffffff)).setOrigin(0.5));

    const ev = this.game_.events;
    const onLevel = (choices: UpgradeChoice[]) => this.showCards(choices);
    const onAnnounce = (text: string, color: number, size: number) => this.announce(text, color, size);
    const onEnd = (s: RunSummary) => this.showEnd(s);
    ev.on('levelup', onLevel);
    ev.on('announce', onAnnounce);
    ev.on('end', onEnd);
    this.events.once('shutdown', () => {
      ev.off('levelup', onLevel);
      ev.off('announce', onAnnounce);
      ev.off('end', onEnd);
    });

    const kb = this.input.keyboard!;
    kb.on('keydown-ESC', () => this.togglePause());
    kb.on('keydown-P', () => this.togglePause());
    kb.on('keydown-R', () => { if (this.endShown || this.paused) this.restart(); });
    kb.on('keydown-M', () => { if (this.endShown || this.paused) this.toMenu(); });
    kb.on('keydown-ONE', () => this.pick(0));
    kb.on('keydown-TWO', () => this.pick(1));
    kb.on('keydown-THREE', () => this.pick(2));
    kb.on('keydown-LEFT', () => this.moveCursor(-1));
    kb.on('keydown-RIGHT', () => this.moveCursor(1));
    kb.on('keydown-A', () => this.moveCursor(-1));
    kb.on('keydown-D', () => this.moveCursor(1));
    kb.on('keydown-ENTER', () => this.pick(this.cursor));
    kb.on('keydown-SPACE', () => this.pick(this.cursor));

    this.announce('SHIFT KNIGHT', COLORS.comicYellow, 56);
    this.time.delayedCall(900, () => this.announce('HOLD SHIFT: UP   ·   TAP SHIFT: DOWN', 0xffffff, 22));
  }

  private style(size: number, color: number): Phaser.Types.GameObjects.Text.TextStyle {
    return { fontFamily: FONT, fontSize: `${size}px`, color: hex(color), stroke: '#1a1420', strokeThickness: Math.max(3, size / 6) };
  }

  override update(): void {
    const gm = this.game_;
    if (!gm.drive) return;
    this.pollPad();
    const g = this.g;
    g.clear();
    const { width, height } = this.scale;

    // 生命
    const hpFrac = Math.max(0, gm.hp / gm.stats.maxHp);
    this.bar(g, 24, 20, 280, 18, hpFrac, hpFrac > 0.3 ? 0x3fd46b : COLORS.comicRed);
    // 能量条（顶部细条，青色）
    this.bar(g, 0, 0, width, 8, gm.progression.frac, COLORS.energy, false);
    this.levelText.setText(`LV ${gm.progression.level}`);

    // 计时与击杀
    const t = Math.floor(gm.elapsed);
    this.timerText.setText(`${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`);
    this.killText.setText(String(gm.kills));
    this.comboText.setText(gm.combo.count >= 2 ? `${gm.combo.count} COMBO` : '');
    if (gm.combo.count >= 2) this.bar(g, width - 184, 120, 160, 5, gm.combo.remainingFrac, COLORS.comicYellow, false);

    // 档位表（屏幕下方中央）
    const maxGear = gm.stats.maxGear;
    const gearN = GEARS.length;
    const box = 52;
    const gap = 10;
    const totalW = gearN * box + (gearN - 1) * gap;
    const x0 = width / 2 - totalW / 2;
    const y0 = height - 112;
    const hold = gm.controls.holdProgress();
    // 换档时当前档位格弹一下
    if (gm.drive.gear !== this.lastGear) {
      this.lastGear = gm.drive.gear;
      this.gearPop = 0.18;
    }
    this.gearPop = Math.max(0, this.gearPop - this.game.loop.delta / 1000);
    for (let i = 0; i < gearN; i++) {
      const gear = i + 1;
      const current = gear === gm.drive.gear;
      const grow = current ? Math.sin((this.gearPop / 0.18) * Math.PI) * 12 : 0;
      const x = x0 + i * (box + gap) - grow / 2;
      const yb = y0 - grow / 2;
      const bs = box + grow;
      const avail = gear <= maxGear;
      const fill = !avail ? 0x2a2630 : current ? (gm.drive.locked ? 0x444444 : COLORS.knight) : 0x3a3540;
      g.fillStyle(fill, avail ? 1 : 0.5).fillRoundedRect(x, yb, bs, bs, 8);
      g.lineStyle(current ? 4 : 2, COLORS.outline, 1).strokeRoundedRect(x, yb, bs, bs, 8);
      // 按住 Shift 时，下一档的蓄力进度
      if (hold > 0 && gear === gm.drive.gear + 1 && avail && !gm.drive.locked) {
        g.fillStyle(COLORS.comicYellow, 0.75).fillRect(x + 4, y0 + box - 4 - (box - 8) * hold, box - 8, (box - 8) * hold);
      }
      this.gearTexts[i].setPosition(x + bs / 2, yb + bs / 2).setScale(bs / box).setAlpha(avail ? 1 : 0.35).setColor(current ? '#1a1420' : '#ffffff');
    }

    // 热量条
    const hw = totalW;
    const hy = y0 + box + 12;
    const heat = gm.drive.heatFrac;
    const heatColor = heat < 0.5 ? COLORS.heat0 : heat < HEAT.warnAt / HEAT.max ? COLORS.heat1 : COLORS.heat2;
    g.fillStyle(0x1a1420, 0.85).fillRect(x0 - 3, hy - 3, hw + 6, 22);
    g.fillStyle(heatColor, 1).fillRect(x0, hy, hw * heat, 16);
    g.lineStyle(2, COLORS.danger, 0.9).lineBetween(x0 + hw * (HEAT.warnAt / HEAT.max), hy - 2, x0 + hw * (HEAT.warnAt / HEAT.max), hy + 18);
    if (heat >= HEAT.warnAt / HEAT.max && !gm.drive.locked && Math.floor(gm.elapsed * 8) % 2 === 0) {
      g.lineStyle(6, COLORS.heat1, 0.5).strokeRect(3, 3, width - 6, height - 6);
    }
    this.lockText.setPosition(width / 2, y0 - 22).setText(gm.drive.locked ? 'OVERHEATED — COOLING' : '');

    // BOSS 血条
    const bf = gm.bossFrac;
    if (bf !== null) {
      this.bar(g, width / 2 - 300, 84, 600, 16, bf, COLORS.danger);
      this.bossLabel.setPosition(width / 2, 70).setText('MALVEX');
    } else {
      this.bossLabel.setText('');
    }

    this.debugText.setText(`FPS ${this.game.loop.actualFps.toFixed(0)} · enemies ${gm.enemyCount} · gear ${gm.drive.gear} · heat ${gm.drive.heat.toFixed(0)}`);
  }

  private bar(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, frac: number, color: number, frame = true): void {
    if (frame) g.fillStyle(0x1a1420, 0.85).fillRect(x - 3, y - 3, w + 6, h + 6);
    else g.fillStyle(0x1a1420, 0.6).fillRect(x, y, w, h);
    g.fillStyle(color, 1).fillRect(x, y, w * Phaser.Math.Clamp(frac, 0, 1), h);
  }

  // ———————————————————————————— 播报大字 ————————————————————————————

  private announce(text: string, color: number, size: number): void {
    const { width, height } = this.scale;
    const t = this.add.text(width / 2, height * 0.28, text, this.style(size, color)).setOrigin(0.5).setAngle(-4).setScale(0.4);
    this.tweens.add({ targets: t, scale: 1, duration: 140, ease: 'Back.Out' });
    this.tweens.add({ targets: t, alpha: 0, y: t.y - 30, delay: 700, duration: 400, onComplete: () => t.destroy() });
  }

  // ———————————————————————————— 升级三选一 ————————————————————————————

  private showCards(choices: UpgradeChoice[]): void {
    this.clearCards();
    this.choices = choices;
    this.cursor = 0;
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 0.55).setOrigin(0);
    const title = this.add.text(width / 2, 150, 'LEVEL UP — PICK ONE', this.style(34, COLORS.energy)).setOrigin(0.5);
    const holder = this.add.container(0, 0, [dim, title]);
    this.cards.push(holder);
    const cw = 300;
    const ch = 300;
    const gap = 36;
    const x0 = width / 2 - (choices.length * cw + (choices.length - 1) * gap) / 2;
    choices.forEach((c, i) => {
      const x = x0 + i * (cw + gap);
      const y = 210;
      const bg = this.add.rectangle(0, 0, cw, ch, 0x241f2a).setOrigin(0).setStrokeStyle(4, COLORS.outline);
      const band = this.add.rectangle(0, 0, cw, 40, ROUTE_COLOR[c.route]).setOrigin(0);
      const route = this.add.text(14, 8, `${ROUTE_LABEL[c.route]}${c.route === 'base' ? '' : `  LV ${c.nextLevel}`}`, this.style(18, 0x1a1420)).setStroke('#ffffff', 0);
      const name = this.add.text(cw / 2, 100, c.title, this.style(26, 0xffffff)).setOrigin(0.5).setWordWrapWidth(cw - 30).setAlign('center');
      const desc = this.add.text(cw / 2, 180, c.desc, { fontFamily: 'Arial', fontSize: '18px', color: '#e8e2d6', align: 'center', wordWrap: { width: cw - 40 } }).setOrigin(0.5);
      const key = this.add.text(cw / 2, ch - 30, `[${i + 1}]`, this.style(18, 0x9aa3ae)).setOrigin(0.5);
      const card = this.add.container(x, y, [bg, band, route, name, desc, key]);
      card.setSize(cw, ch);
      bg.setInteractive({ useHandCursor: true })
        .on('pointerover', () => { this.cursor = i; this.highlight(); })
        .on('pointerdown', () => this.pick(i));
      this.cards.push(card);
    });
    this.highlight();
  }

  private highlight(): void {
    this.cards.slice(1).forEach((card, i) => {
      const bg = card.list[0] as Phaser.GameObjects.Rectangle;
      bg.setStrokeStyle(i === this.cursor ? 6 : 4, i === this.cursor ? COLORS.comicYellow : COLORS.outline);
      card.setScale(i === this.cursor ? 1.04 : 1);
    });
  }

  private moveCursor(d: number): void {
    if (this.choices.length === 0) return;
    this.game_.audio.sfx('sfx_ui_move');
    this.cursor = (this.cursor + d + this.choices.length) % this.choices.length;
    this.highlight();
  }

  private pick(i: number): void {
    if (this.choices.length === 0 || i >= this.choices.length) return;
    const id = this.choices[i].id;
    this.game_.audio.sfx('sfx_ui_confirm');
    this.clearCards();
    this.game_.chooseUpgrade(id);
  }

  private clearCards(): void {
    this.cards.forEach((c) => c.destroy());
    this.cards = [];
    this.choices = [];
  }

  // ———————————————————————————— 暂停与结算 ————————————————————————————

  private togglePause(): void {
    if (this.endShown || this.choices.length > 0) return;
    const { width, height } = this.scale;
    if (!this.paused) {
      this.paused = true;
      this.game_.controls.cancelHold();
      this.game_.setDucked(true);
      this.scene.pause('game');
      const dim = this.add.rectangle(0, 0, width, height, 0x000000, 0.6).setOrigin(0);
      const t = this.add.text(width / 2, 120, 'PAUSED', this.style(64, COLORS.comicYellow)).setOrigin(0.5);
      const h = this.add.text(width / 2, 190, 'ESC resume   ·   R restart   ·   M main menu', this.style(20, 0xffffff)).setOrigin(0.5);
      this.overlay = this.add.container(0, 0, [dim, t, h]);
      this.panel = new SettingsPanel(this, width / 2, 240, () => {
        applyAudioSettings(this.game);
        // 游戏场景暂停着不会自己刷新混音，这里手动套一次新音量
        this.game_.setDucked(true);
        this.game_.audio.sfx('sfx_ui_move');
      });
    } else {
      this.paused = false;
      this.overlay?.destroy();
      this.overlay = null;
      this.panel?.destroy();
      this.panel = null;
      this.scene.resume('game');
    }
  }

  private showEnd(s: RunSummary): void {
    this.endShown = true;
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 0.65).setOrigin(0);
    const title = this.add.text(width / 2, 200, s.victory ? 'VICTORY!' : 'KNIGHT DOWN', this.style(72, s.victory ? COLORS.comicYellow : COLORS.comicRed)).setOrigin(0.5).setAngle(-3);
    const mm = Math.floor(s.time / 60);
    const ss = Math.floor(s.time % 60);
    const lines = [
      `TIME  ${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')}`,
      `KILLS  ${s.kills}`,
      `LEVEL  ${s.level}`,
      `BEST COMBO  ${s.maxCombo}`,
      `OVERHEATS  ${s.overheats}`,
    ];
    const body = this.add.text(width / 2, 340, lines.join('\n'), { ...this.style(26, 0xffffff), align: 'center', lineSpacing: 8 }).setOrigin(0.5, 0);
    const hint = this.add.text(width / 2, height - 90, 'R / CLICK / (A) TO PLAY AGAIN   ·   M MAIN MENU', this.style(22, COLORS.energy)).setOrigin(0.5);
    this.overlay = this.add.container(0, 0, [dim, title, body, hint]);
    dim.setInteractive().on('pointerdown', () => this.restart());
  }

  private toMenu(): void {
    this.scene.stop('game');
    this.scene.start('menu');
  }

  private restart(): void {
    this.scene.stop('hud');
    this.scene.stop('game');
    this.scene.start('game');
  }

  // ———————————————————————————— 手柄菜单操作 ————————————————————————————

  private pollPad(): void {
    const pad = this.input.gamepad?.pad1;
    if (!pad) return;
    const now = { left: pad.left || pad.leftStick.x < -0.6, right: pad.right || pad.leftStick.x > 0.6, a: pad.A, start: pad.buttons[9]?.pressed ?? false };
    if (this.choices.length > 0) {
      if (now.left && !this.padPrev.left) this.moveCursor(-1);
      if (now.right && !this.padPrev.right) this.moveCursor(1);
      if (now.a && !this.padPrev.a) this.pick(this.cursor);
    } else if (this.endShown && now.a && !this.padPrev.a) {
      this.restart();
    }
    if (now.start && !this.padPrev.start) this.togglePause();
    this.padPrev = now;
  }
}

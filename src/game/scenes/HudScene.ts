import { PIXEL } from '../../data/pixel';
const PIXEL_SCALE = PIXEL.scale;
import { RUN, newRun } from '../runState';
import Phaser from 'phaser';
import { COLORS } from '../../data/placeholders';
import { HEAT, gearSpec } from '../../data/balance';
import { UI } from '../../data/hud';
import { ShiftGauge } from '../shiftGauge';
import { ComboMeter } from '../comboMeter';
import { PxText } from '../pixelFont';
import type { UpgradeChoice } from '../../rules/upgrades';
import type { GameScene, RunSummary } from './GameScene';
import { SettingsPanel } from '../settingsPanel';
import { applyAudioSettings } from '../audioSettings';

const ROUTE_COLOR: Record<string, number> = { gearbox: 0xe8a93a, cooler: 0x5fb8ff, blast: 0xff4a1c, base: 0x9aa3ae, mod: 0x7cff4f };
const ROUTE_LABEL: Record<string, string> = { gearbox: 'GEARBOX', cooler: 'COOLER', blast: 'BLAST', base: 'CORE', mod: 'MECH MOD' };


/**
 * 屏幕上的 UI。2026-11-24 按地牢目标画面 A 减到只剩：顶上细能量条、小计时、BOSS 血条（BOSS 战时）。
 * 生命画在骑士脚下（GameScene），档位和热量画在骑士身上。另外还有升级三选一、暂停、结算。
 */
export class HudScene extends Phaser.Scene {
  private game_!: GameScene;
  private g!: Phaser.GameObjects.Graphics;
  private timerText!: PxText;
  /** 只有网址带 ?debug 才显示 */
  private debugText: Phaser.GameObjects.Text | null = null;
  private bossLabel!: PxText;
  private gauge!: ShiftGauge;
  private comboMeter!: ComboMeter;
  private cards: Phaser.GameObjects.Container[] = [];
  private choices: UpgradeChoice[] = [];
  /** -1 = 没有选中（弹出时不默认选第一张，免得误按） */
  private cursor = -1;
  /** 卡片弹出的时刻（场景时钟，毫秒）；UI.cardLockSec 以内不收输入 */
  private cardsAt = 0;
  private overlay: Phaser.GameObjects.Container | null = null;
  private paused = false;
  private panel: SettingsPanel | null = null;
  private endShown = false;
  private padPrev = { left: false, right: false, a: false, start: false };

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
    // 左下角的档位 + 热量表：先建，升级卡、暂停面板都盖在它上面
    const audio = this.game_.audio;
    const play = (id: string, volume = 1): void => {
      if (audio.has(id)) audio.sfx(id, { volume });
    };
    this.gauge = new ShiftGauge(this, {
      lock: (locked) => play(locked ? UI.gauge.sfxLock : UI.gauge.sfxUnlock),
      // 齿轮跳一格「嘎哒」一声：只在前几档响
      tick: (gear) => {
        const v = UI.gauge.tick.volume[gear - 1];
        if (v) play(UI.gauge.tick.id, v);
      },
      ignite: () => play(UI.gauge.sfxIgnite),
    });
    // 右上角的连击数：升档那一下响一声（按档升调），断了「咔」一声
    this.comboMeter = new ComboMeter(this, {
      tier: (tier) => {
        if (audio.has(UI.combo.sfxTier)) audio.sfx(UI.combo.sfxTier, { detune: (tier - 1) * 200 });
      },
      broke: () => play(UI.combo.sfxBreak, 0.8),
    });
    const { width } = this.scale;

    const { height } = this.scale;
    this.timerText = new PxText(this, width / 2, UI.timer.y, '00:00', { color: UI.text, origin: [0.5, 0.5], shadow: true });
    this.debugText = new URLSearchParams(window.location.search).has('debug')
      ? this.add.text(12, height - 8, '', { fontFamily: 'Consolas, monospace', fontSize: '12px', color: '#c8c8c8' }).setOrigin(0, 1)
      : null;
    this.bossLabel = new PxText(this, width / 2, height - UI.boss.bottom - UI.boss.labelGap, '', { color: COLORS.danger, origin: [0.5, 0.5], shadow: true });

    const ev = this.game_.events;
    const onLevel = (choices: UpgradeChoice[]) => this.showCards(choices);
    const onAnnounce = (text: string, color: number, size: number) => this.announce(text, color, size);
    const onEnd = (s: RunSummary) => this.showEnd(s);
    // 骑士每出一刀，表上的剑亮一下 / 枪开一枪
    const onStrike = () => this.gauge.strike();
    // 新手教学关：屏幕上方画这一步的键帽和一两个词（null = 收起来）
    const onTutorial = (st: { key: string | null; label: string } | null) => this.setTutorialHint(st);
    ev.on('tutorial', onTutorial);
    this.events.once('shutdown', () => ev.off('tutorial', onTutorial));
    ev.on('strike', onStrike);
    this.events.once('shutdown', () => ev.off('strike', onStrike));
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

  }

  override update(_time: number, delta: number): void {
    const gm = this.game_;
    if (!gm.drive) return;
    this.pollPad();
    const g = this.g;
    g.clear();
    const { width } = this.scale;

    // 能量条（左上细条，青色）
    const E = UI.energy;
    this.bar(g, E.x, E.y, width * E.widthFrac, E.height, gm.progression.frac, COLORS.energy, false);

    // 档位 + 热量表（游戏停在升级卡、暂停时表也停）
    const live = this.scene.isActive('game');
    const locked = gm.drive.locked;
    this.gauge.update(live ? Math.min(delta / 1000, 1 / 20) : 0, {
      gear: gm.drive.gear,
      maxGear: gm.stats.maxGear,
      heatFrac: gm.drive.heatFrac,
      warn: !locked && gm.drive.heat >= HEAT.warnAt,
      locked,
      hold: gm.shiftHold,
      gun: gearSpec(gm.drive.gear).attack.kind === 'thrust',
    });

    this.comboMeter.update(live ? Math.min(delta / 1000, 1 / 20) : 0, gm.combo.count);
    this.drawTutorialKey();

    // 计时
    const t = Math.floor(gm.elapsed);
    this.timerText.set(`${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`);

    // BOSS 血条
    const bf = gm.bossFrac;
    const B = UI.boss;
    if (bf !== null) {
      this.bar(g, width / 2 - B.width / 2, this.scale.height - B.bottom, B.width, B.height, bf, COLORS.danger, false);
      this.bossLabel.set('MALVEX');
    } else {
      this.bossLabel.set('');
    }

    this.debugText?.setText(`FPS ${this.game.loop.actualFps.toFixed(0)} · enemies ${gm.enemyCount} · gear ${gm.drive.gear} · heat ${gm.drive.heat.toFixed(0)} · hp ${gm.hp.toFixed(0)} · kills ${gm.kills}`);
  }

  private bar(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, frac: number, color: number, frame = true): void {
    if (frame) g.fillStyle(UI.track, 0.85).fillRect(x - 3, y - 3, w + 6, h + 6);
    else g.fillStyle(UI.track, 0.6).fillRect(x, y, w, h);
    g.fillStyle(color, 1).fillRect(x, y, w * Phaser.Math.Clamp(frac, 0, 1), h);
  }

  // ———————————————————————————— 播报大字 ————————————————————————————

  /** 大字播报默认关（UI.announcements），见 data/hud.ts */
  private announce(text: string, color: number, size: number): void {
    if (!UI.announcements) return;
    const { width, height } = this.scale;
    const t = new PxText(this, width / 2, height * 0.28, text, { size: Math.max(1, Math.round(size / 16)), color, origin: [0.5, 0.5], shadow: true }).obj.setAlpha(0);
    this.tweens.add({ targets: t, alpha: 1, duration: 140 });
    this.tweens.add({ targets: t, alpha: 0, y: t.y - 30, delay: 700, duration: 400, onComplete: () => t.destroy() });
  }

  // ———————————————————————————— 升级三选一 ————————————————————————————

  private tutHint: Phaser.GameObjects.Container | null = null;
  private tutKey: { box: Phaser.GameObjects.Graphics; w: number; h: number; hold: boolean } | null = null;

  /** 教学关的提示：一个键帽（按住类的下面有一条跟着涨的进度条）+ 一两个词，不写说明句子 */
  private setTutorialHint(st: { key: string | null; label: string } | null): void {
    this.tutHint?.destroy();
    this.tutHint = null;
    this.tutKey = null;
    if (!st) return;
    const { width } = this.scale;
    const parts: Phaser.GameObjects.GameObject[] = [];
    let y = 70;
    if (st.key) {
      const t = new PxText(this, 0, 0, st.key, { color: 0x1a1420, origin: [0.5, 0.5] });
      const w = Math.max(120, t.width + 40);
      const h = 44;
      const box = this.add.graphics();
      parts.push(box, t.obj);
      t.at(width / 2, y + h / 2 - 2);
      this.tutKey = { box, w, h, hold: st.key.startsWith('HOLD') };
      y += h + 22;
    }
    const label = new PxText(this, width / 2, y, st.label, { size: 2, color: UI.accent, origin: [0.5, 0], shadow: true, font: 'title' });
    parts.push(label.obj);
    this.tutHint = this.add.container(0, 0, parts).setDepth(30);
  }

  /** 每帧画键帽：按住 Shift 时整块往下沉、下面的进度条跟着涨 */
  private drawTutorialKey(): void {
    const k = this.tutKey;
    if (!k) return;
    const { width } = this.scale;
    const x = Math.round((width / 2 - k.w / 2) / 2) * 2;
    const y = 70;
    const held = this.game_.controls?.shift.holding ?? false;
    const sink = held ? 4 : 0;
    k.box.clear();
    k.box.fillStyle(0x4a4450, 1).fillRect(x, y + 4, k.w, k.h);
    k.box.fillStyle(held ? 0xf3d9a4 : 0xe6e1d8, 1).fillRect(x, y + sink, k.w, k.h - 2);
    if (k.hold && held) k.box.fillStyle(UI.accent, 1).fillRect(x, y + k.h + 8, Math.round((k.w * this.game_.shiftHold) / 2) * 2, 4);
  }

  private showCards(choices: UpgradeChoice[]): void {
    this.clearCards();
    this.choices = choices;
    this.cursor = -1;
    this.cardsAt = this.time.now;
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 0.55).setOrigin(0);
    // 机械改造卡更高：上面一个大图标，名字和说明往下排，说明比普通卡长
    const mod = choices[0]?.route === 'mod';
    const title = new PxText(this, width / 2, mod ? 90 : 150, choices[0]?.route === 'mod' ? 'MECH MOD - PICK ONE' : 'LEVEL UP - PICK ONE', { size: 2, color: COLORS.energy, origin: [0.5, 0.5], shadow: true }).obj;
    const holder = this.add.container(0, 0, [dim, title]);
    this.cards.push(holder);
    const cw = mod ? 330 : 300;
    const ch = mod ? 440 : 300;
    const gap = 36;
    const x0 = width / 2 - (choices.length * cw + (choices.length - 1) * gap) / 2;
    choices.forEach((c, i) => {
      const x = x0 + i * (cw + gap);
      const y = mod ? 140 : 210;
      // 边框用一块大一圈的实心底板（描边的转角会落在半个美术像素上）
      const border = this.add.rectangle(-2, -2, cw + 4, ch + 4, COLORS.outline).setOrigin(0);
      const bg = this.add.rectangle(0, 0, cw, ch, 0x241f2a).setOrigin(0);
      const band = this.add.rectangle(0, 0, cw, 40, ROUTE_COLOR[c.route]).setOrigin(0);
      const route = new PxText(this, 14, 20, `${ROUTE_LABEL[c.route]}${c.route === 'base' ? '' : `  LV ${c.nextLevel}`}`, { color: 0x1a1420, origin: [0, 0.5] }).obj;
      const icon = `ui_mod_${c.id}_${c.nextLevel}`;
      const hasIcon = mod && this.textures.exists(icon);
      const name = new PxText(this, cw / 2, hasIcon ? 200 : 100, c.title, { size: 2, color: 0xffffff, origin: [0.5, 0.5], maxWidth: cw - 30, align: 1 }).obj;
      const desc = new PxText(this, cw / 2, hasIcon ? 250 : 190, c.desc, { color: 0xe8e2d6, origin: [0.5, hasIcon ? 0 : 0.5], maxWidth: hasIcon ? (cw - 40) * 2.2 : cw - 40, align: 1 }).obj;
      const key = new PxText(this, cw / 2, ch - 30, `[${i + 1}]`, { color: 0x9aa3ae, origin: [0.5, 0.5] }).obj;
      const parts: Phaser.GameObjects.GameObject[] = [border, bg, band, route, name, desc, key];
      // 机械改造的卡面图标（美术到了就有）
      if (hasIcon) parts.push(this.add.image(cw / 2, 112, icon).setScale(PIXEL_SCALE * 2));
      const card = this.add.container(x, y, parts);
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
      // 完美像素：选中只换边框颜色，不放大
      const border = card.list[0] as Phaser.GameObjects.Rectangle;
      border.setFillStyle(i === this.cursor ? UI.accent : COLORS.outline);
    });
  }

  /** 卡片刚弹出、还在输入锁里 */
  private cardsLocked(): boolean {
    return this.time.now - this.cardsAt < UI.cardLockSec * 1000;
  }

  private moveCursor(d: number): void {
    if (this.choices.length === 0 || this.cardsLocked()) return;
    this.game_.audio.sfx('sfx_ui_move');
    const n = this.choices.length;
    this.cursor = this.cursor < 0 ? (d > 0 ? 0 : n - 1) : (this.cursor + d + n) % n;
    this.highlight();
  }

  private pick(i: number): void {
    if (this.choices.length === 0 || i < 0 || i >= this.choices.length || this.cardsLocked()) return;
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
      const t = new PxText(this, width / 2, 120, 'PAUSED', { size: 4, color: UI.accent, origin: [0.5, 0.5], shadow: true }).obj;
      const h = new PxText(this, width / 2, 190, 'ESC RESUME  ·  R RESTART  ·  M MAIN MENU', { color: 0xffffff, origin: [0.5, 0.5], shadow: true }).obj;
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
    const title = new PxText(this, width / 2, 200, s.victory ? 'VICTORY!' : 'KNIGHT DOWN', { size: 5, color: s.victory ? UI.accent : COLORS.heat1, origin: [0.5, 0.5], shadow: true }).obj;
    const mm = Math.floor(s.time / 60);
    const ss = Math.floor(s.time % 60);
    const lines = [
      `TIME  ${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')}`,
      `KILLS  ${s.kills}`,
      `LEVEL  ${s.level}`,
      `BEST COMBO  ${s.maxCombo}`,
      `OVERHEATS  ${s.overheats}`,
    ];
    const body = new PxText(this, width / 2, 320, lines.join('\n'), { size: 2, color: 0xffffff, origin: [0.5, 0], align: 1, shadow: true }).obj;
    const hint = new PxText(this, width / 2, height - 90, 'R / CLICK / (A) TO PLAY AGAIN  ·  M MAIN MENU', { color: COLORS.energy, origin: [0.5, 0.5], shadow: true }).obj;
    this.overlay = this.add.container(0, 0, [dim, title, body, hint]);
    dim.setInteractive().on('pointerdown', () => this.restart());
  }

  private toMenu(): void {
    RUN.active = false;
    this.scene.stop('game');
    this.scene.start('menu');
  }

  /** 再来一局：走地图的局回到村庄重新选；调试参数直接开的局照旧直接重开 */
  private restart(): void {
    const mapRun = !!this.game_.stage;
    this.scene.stop('hud');
    this.scene.stop('game');
    if (mapRun) {
      newRun(Date.now());
      this.scene.start('map');
    } else {
      this.scene.start('game');
    }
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

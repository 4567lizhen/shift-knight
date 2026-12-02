import { PIXEL } from '../../data/pixel';
const PIXEL_SCALE = PIXEL.scale;
import { RUN, advance, newRun } from '../runState';
import { pointerLock } from '../pointerLock';
import Phaser from 'phaser';
import { COLORS } from '../../data/placeholders';
import { HEAT, gearSpec } from '../../data/balance';
import { UI } from '../../data/hud';
import { ShiftGauge } from '../shiftGauge';
import { BoilerGauge } from '../boilerGauge';
import { ComboMeter } from '../comboMeter';
import { TutorialBoard, type BoardStep } from '../tutorialBoard';
import { PxText } from '../pixelFont';
import { WorkbenchPanel } from '../workbenchPanel';
import type { UpgradeChoice } from '../../rules/upgrades';
import { upgradeLook } from '../backpacks/look';
import type { GameScene, RunSummary } from './GameScene';
import { SettingsPanel } from '../settingsPanel';
import { applyAudioSettings } from '../audioSettings';
import { hoverCursor } from '../cursor';
import { UpgradeCard, cardArtReady, cardArtSize } from '../upgradeCard';
import { PauseMenu, pauseArtReady } from '../pauseMenu';
import { EndScreen, endArtReady } from '../endScreen';
import { HpBar, hpArtReady } from '../hpBar';
import { XpTube, xpArtReady } from '../xpTube';
import { HudPulse, type PulseKind } from '../hudPulse';
import { LEVELS } from '../../data/levels';
import { comicReady } from './ComicScene';
import { LiquidFill } from '../liquidFill';
import type { ViewRect } from '../../rules/rush';

/** 回放对照（src/game/replay.ts）：回放自己选升级卡、关改装台，HUD 不弹；浏览器面板在后台一直失焦，不能自动暂停 */
const REPLAY = import.meta.env.DEV && new URLSearchParams(window.location.search).has('replay');

/** 代码画的旧升级卡（卡面美术缺一张时才用）：共用属性那条色带是灰的，别的照 upgradeLook */
const FALLBACK_BASE_BAND = 0x9aa3ae;


/**
 * 屏幕上的 UI。2026-11-24 按地牢目标画面 A 减到只剩：顶上细能量条、小计时、BOSS 血条（BOSS 战时）。
 * 生命画在骑士脚下（GameScene），档位和热量画在骑士身上。另外还有升级三选一、暂停、结算。
 */
export class HudScene extends Phaser.Scene {
  private game_!: GameScene;
  private g!: Phaser.GameObjects.Graphics;
  private timerText!: PxText;
  /** 分数（计时下面；关卡选择开的局才显示） */
  private scoreText!: PxText;
  private tutActive = false;
  /** 只有网址带 ?debug 才显示 */
  private debugText: Phaser.GameObjects.Text | null = null;
  private bossLabel!: PxText;
  /** 巨蛇的专属血条框（有图才建） */
  private bossFrame: Phaser.GameObjects.Image | null = null;
  /** 巨蛇血条框的前景层（栅栏、铁箍，压在绿液上面） */
  private bossFront: Phaser.GameObjects.Image | null = null;
  /** 巨蛇血条槽里的绿液（BOSS 出场时建，BOSS 没了清掉，下次从满的开始） */
  private bossLiquid: LiquidFill | null = null;
  private bossLiquidG: Phaser.GameObjects.Graphics | null = null;
  private gauge!: ShiftGauge | BoilerGauge;
  private comboMeter!: ComboMeter;
  private cards: Phaser.GameObjects.Container[] = [];
  /** 美术版升级卡（三张卡面图都到了才用；否则 cards 里是代码画的旧卡） */
  private cardViews: UpgradeCard[] = [];
  private choices: UpgradeChoice[] = [];
  /** -1 = 没有选中（弹出时不默认选第一张，免得误按） */
  private cursor = -1;
  /** 卡片弹出的时刻（场景时钟，毫秒）；UI.cardLockSec 以内不收输入 */
  private cardsAt = 0;
  private overlay: Phaser.GameObjects.Container | null = null;
  private paused = false;
  private panel: SettingsPanel | null = null;
  /** 美术版暂停 / 结算（素材齐了才用；否则还是 overlay + panel 那套文字版） */
  private pauseMenu: PauseMenu | null = null;
  private endScreen: EndScreen | null = null;
  /** 左上角血条、右下角经验罐（图到了才有；经验罐没图时退回原来左上角的细能量条） */
  private hpBar: HpBar | null = null;
  private xpTube: XpTube | null = null;
  /** 四个角一起动（方案 C） */
  private hudPulse: HudPulse | null = null;
  private endShown = false;
  private padPrev = { left: false, right: false, up: false, down: false, a: false, start: false };

  constructor() {
    super('hud');
  }

  /** 四个角的界面（左下档位表、左上血条、右上连击、右下经验罐）各占屏幕哪一块：每个角的主框（pulseTargets）合起来的外框，看不见的不算 */
  private cornerRects(): ViewRect[] {
    const groups = [
      'pulseTargets' in this.gauge ? this.gauge.pulseTargets : [],
      this.hpBar?.pulseTargets ?? [],
      this.comboMeter.pulseTargets,
      this.xpTube?.pulseTargets ?? [],
    ];
    const out: ViewRect[] = [];
    for (const parts of groups) {
      let x0 = Infinity;
      let y0 = Infinity;
      let x1 = -Infinity;
      let y1 = -Infinity;
      for (const o of parts) {
        if (!o.visible) continue;
        const b = o.getBounds();
        x0 = Math.min(x0, b.x);
        y0 = Math.min(y0, b.y);
        x1 = Math.max(x1, b.right);
        y1 = Math.max(y1, b.bottom);
      }
      if (x1 > x0 && y1 > y0) out.push({ x: x0, y: y0, width: x1 - x0, height: y1 - y0 });
    }
    return out;
  }

  create(): void {
    this.game_ = this.scene.get('game') as GameScene;
    this.cards = [];
    this.cardViews = [];
    this.choices = [];
    this.overlay = null;
    this.paused = false;
    this.panel = null;
    // 重开一局时这个场景对象会再跑一遍 create：上一局建的 BOSS 血条框、绿液已经随旧显示列表销毁了，要重建
    this.bossFrame = null;
    this.bossFront = null;
    this.bossLiquid = null;
    this.bossLiquidG = null;
    this.pauseMenu = null;
    this.endScreen = null;
    this.hpBar = hpArtReady(this) ? new HpBar(this) : null;
    this.xpTube = xpArtReady(this) ? new XpTube(this) : null;
    this.endShown = false;
    this.g = this.add.graphics();
    // 左下角的档位 + 热量表：先建，升级卡、暂停面板都盖在它上面
    const audio = this.game_.audio;
    const play = (id: string, volume = 1): void => {
      if (audio.has(id)) audio.sfx(id, { volume });
    };
    // 有锅炉核心那两张图就用新表（UI.boiler），没有退回圆表
    const sounds = {
      lock: (locked: boolean) => play(locked ? UI.gauge.sfxLock : UI.gauge.sfxUnlock),
      // 齿轮跳一格「嘎哒」一声：只在前几档响
      tick: (gear: number) => {
        const v = UI.gauge.tick.volume[gear - 1];
        if (v) play(UI.gauge.tick.id, v);
      },
      ignite: () => play(UI.gauge.sfxIgnite),
    };
    this.gauge = this.textures.exists(UI.boiler.id) && this.textures.exists(UI.boiler.bladeId) ? new BoilerGauge(this, sounds) : new ShiftGauge(this, sounds);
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
    this.scoreText = new PxText(this, width / 2, UI.timer.y + UI.timer.scoreDy, '0', { color: UI.timer.scoreColor, origin: [0.5, 0.5], shadow: true });
    this.debugText = new URLSearchParams(window.location.search).has('debug')
      ? this.add.text(12, height - 8, '', { fontFamily: 'Consolas, monospace', fontSize: '12px', color: '#c8c8c8' }).setOrigin(0, 1)
      : null;
    this.bossLabel = new PxText(this, width / 2, height - UI.boss.bottom - UI.boss.labelGap, '', { color: COLORS.danger, origin: [0.5, 0.5], shadow: true });

    const ev = this.game_.events;
    const onLevel = (choices: UpgradeChoice[]) => {
      if (!REPLAY) this.showCards(choices);
    };
    const onAnnounce = (text: string, color: number, size: number) => this.announce(text, color, size);
    const onEnd = (s: RunSummary) => this.showEnd(s);
    // 骑士每出一刀，表上的剑亮一下 / 枪开一枪
    const onStrike = () => this.gauge.strike();
    // 新手教学关：屏幕上方画这一步的键帽和一两个词（null = 收起来）
    const onTutorial = (st: BoardStep | { done: true } | null) => this.setTutorialHint(st);
    ev.on('tutorial', onTutorial);
    // 这一步又做完一件（木牌下面亮一颗宝石）
    const onTutProgress = (done: number) => this.tutBoard?.progress(done);
    ev.on('tutorial-progress', onTutProgress);
    this.events.once('shutdown', () => {
      ev.off('tutorial', onTutorial);
      ev.off('tutorial-progress', onTutProgress);
    });
    ev.on('strike', onStrike);
    this.events.once('shutdown', () => ev.off('strike', onStrike));
    // 零档冷却中想进 0 档：档位表猛抖一下、闪红
    const onDeny = () => { if ('deny' in this.gauge) this.gauge.deny(); };
    ev.on('gaugedeny', onDeny);
    this.events.once('shutdown', () => ev.off('gaugedeny', onDeny));
    ev.on('levelup', onLevel);
    // 练武场改装台：开进圈时弹改装面板
    const onWorkbench = () => {
      if (!REPLAY) this.showWorkbench();
    };
    ev.on('workbench', onWorkbench);
    this.events.once('shutdown', () => {
      ev.off('workbench', onWorkbench);
      this.workbench = null;
    });
    // 四个角一起闪：顺序是左下档位、左上血条、右上连击、右下经验
    this.hudPulse = new HudPulse(this, () => [
      'pulseTargets' in this.gauge ? this.gauge.pulseTargets : [],
      this.hpBar?.pulseTargets ?? [],
      this.comboMeter.pulseTargets,
      this.xpTube?.pulseTargets ?? [],
    ]);
    // 群袭的出口尽量别压在四个角的界面底下：GameScene 要用时现量
    this.game_.hudCovers = () => this.cornerRects();
    this.events.once('shutdown', () => {
      this.game_.hudCovers = () => [];
    });
    const onPulse = (kind: PulseKind, gear: number) => this.hudPulse?.pulse(kind, gear);
    ev.on('hudpulse', onPulse);
    this.events.once('shutdown', () => {
      ev.off('hudpulse', onPulse);
      this.hudPulse?.destroy();
      this.hudPulse = null;
    });
    if (this.xpTube) this.xpTube.onLevel = () => this.hudPulse?.pulse('level');
    // 捡到零件：经验罐里掉一个同样的
    const onPart = (key: string) => this.xpTube?.addPart(key);
    ev.on('part', onPart);
    this.events.once('shutdown', () => ev.off('part', onPart));
    ev.on('announce', onAnnounce);
    ev.on('end', onEnd);
    this.events.once('shutdown', () => {
      ev.off('levelup', onLevel);
      ev.off('announce', onAnnounce);
      ev.off('end', onEnd);
    });

    const kb = this.input.keyboard!;
    // 鼠标锁在画面里时按 Esc：浏览器先把锁解了，我们在解锁那一下已经暂停了（见下），这一下 Esc 就别再把暂停切回去
    kb.on('keydown-ESC', () => {
      if (performance.now() - pointerLock.lostAt < 500) return;
      // 改装面板开着：Esc = DONE
      if (this.workbench) {
        this.workbench.close();
        return;
      }
      this.togglePause();
    });
    // 游戏进行中被浏览器强制解锁（Esc、切出窗口），或者网页失去焦点（点到 itch 页面别处、切出窗口、按了 Windows 键）：
    // 自动暂停、放出鼠标，不然鼠标又能跑出画面、转向乱掉，按键也进不来；点一下画面回来（2026-11-30 Jacky：误按 Tab 翻页后回不到游戏）
    const autoPause = (): void => {
      if (REPLAY) return;
      if (!this.paused && !this.endShown && this.choices.length === 0 && !this.workbench && this.scene.isActive('game')) this.togglePause();
    };
    pointerLock.onLost = autoPause;
    const onBlur = (): void => {
      pointerLock.lostAt = performance.now();
      autoPause();
    };
    window.addEventListener('blur', onBlur);
    this.events.once('shutdown', () => {
      pointerLock.onLost = null;
      window.removeEventListener('blur', onBlur);
    });
    kb.on('keydown-P', () => this.togglePause());
    // 结算界面上正在打排行榜名字时，R / M 是字母，不是快捷键
    kb.on('keydown-R', () => { if (this.endScreen?.typing) return; if (this.endShown || this.paused) this.restart(); });
    kb.on('keydown-M', () => { if (this.endScreen?.typing) return; if (this.endShown || this.paused) this.toMenu(); });
    kb.on('keydown-ONE', () => this.pick(0));
    kb.on('keydown-TWO', () => this.pick(1));
    kb.on('keydown-THREE', () => this.pick(2));
    kb.on('keydown-LEFT', () => this.moveCursor(-1));
    kb.on('keydown-RIGHT', () => this.moveCursor(1));
    kb.on('keydown-A', () => this.moveCursor(-1));
    kb.on('keydown-D', () => this.moveCursor(1));
    kb.on('keydown-ENTER', () => this.pick(this.cursor));
    kb.on('keydown-SPACE', () => this.pick(this.cursor));

    // ?shot=hud / ?shot=world：截图拼界面预览用（无头浏览器截全分辨率）。hud = 只画界面、底色洋红（好抠）；world = 只画场景
    const shot = new URLSearchParams(window.location.search).get('shot');
    if (shot === 'hud') {
      this.game_.cameras.main.setVisible(false);
      this.cameras.main.setBackgroundColor(0xff00ff);
    } else if (shot === 'world') this.cameras.main.setVisible(false);
  }

  override update(_time: number, delta: number): void {
    const gm = this.game_;
    if (!gm.drive) return;
    this.pollPad();
    const g = this.g;
    g.clear();
    const { width } = this.scale;

    // 能量条：有经验罐的图就画右下角的经验罐（2026-11-27 Jacky），没有退回左上角的细青条
    const E = UI.energy;
    if (!this.xpTube && !this.tutActive) this.bar(g, E.x, E.y, width * E.widthFrac, E.height, gm.progression.frac, COLORS.energy, false);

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
      combo: gm.combo.count,
      blood: gm.killBlood,
    });

    this.comboMeter.update(live ? Math.min(delta / 1000, 1 / 20) : 0, gm.combo.count);
    // 升级卡上的表针、等级灯、宝石（游戏停着也要动）；暂停、结算界面的表针、计数轮、火和烟
    const uiDt = Math.min(delta / 1000, 1 / 20);
    for (const v of this.cardViews) v.update(uiDt);
    this.pauseMenu?.update(uiDt);
    this.endScreen?.update(uiDt);
    // 左上角血条、右下角经验罐（教学关不攒经验，经验罐收起来）
    this.hpBar?.update(uiDt, gm.hp, gm.stats.maxHp);
    this.xpTube?.setVisible(!this.tutActive);
    this.xpTube?.update(uiDt, gm.progression.frac, gm.progression.level);
    this.hudPulse?.update(uiDt);
    this.drawTutorialKey();

    // 计时
    const t = Math.floor(gm.elapsed);
    this.timerText.obj.setVisible(!this.tutActive);
    this.scoreText.obj.setVisible(!this.tutActive && gm.levelId !== null);
    if (gm.levelId !== null) this.scoreText.set(String(gm.score.total));
    this.timerText.set(`${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`);

    // BOSS 血条：巨蛇是一排格子（每节身体一格 + 蛇头一格，打爆一节灭一格），下面一条细的总血量；机械狂人照旧一条
    const bf = gm.bossFrac;
    const bi = gm.bossInfo;
    const B = UI.boss;
    // 关卡自己画专属血条（锻造室 MK II，levels/mk2Bar.ts）：画了就不画通用的
    const ownBar = gm.level?.bossHud?.(this, uiDt) ?? false;
    if (ownBar) {
      this.bossFrame?.setVisible(false);
      this.bossFront?.setVisible(false);
      this.bossLiquidG?.setVisible(false);
      this.bossLabel.set('');
    } else if (bf !== null && bi) {
      const y = this.scale.height - B.bottom;
      // 巨蛇有专属血条框（serpent_bar：锈铁管 + 绿灯，槽里每节一格）；没图就代码画格子
      const art = bi.cells && this.textures.exists(B.serpentBar.id);
      if (art) {
        const s = PIXEL.scale;
        const SB = B.serpentBar;
        const fw = this.textures.get(SB.id).getSourceImage().width as number;
        const fh = this.textures.get(SB.id).getSourceImage().height as number;
        const fx = Math.round(width / 2 / s - fw / 2);
        const fy = Math.round(this.scale.height / s - SB.bottom - fh);
        if (!this.bossFrame) this.bossFrame = this.add.image(0, 0, SB.id).setOrigin(0).setScale(s).setDepth(-1);
        this.bossFrame.setVisible(true).setPosition(fx * s, fy * s);
        // 前景：栅栏、铁箍压在绿液上面（槽里的暗底抠掉了）
        if (!this.bossFront) {
          const key = this.serpentBarFront();
          this.bossFront = key ? this.add.image(0, 0, key).setOrigin(0).setScale(s).setDepth(1) : null;
        }
        this.bossFront?.setVisible(true).setPosition(fx * s, fy * s);
        // 槽里一截流动的绿液，按总血量从左往右灌、挨打往回退（原来一节一格的绿块 Jacky 嫌简陋）
        const [sx, sy, sw, sh] = SB.slot;
        if (!this.bossLiquid) this.bossLiquid = new LiquidFill(SB.look);
        if (!this.bossLiquidG) this.bossLiquidG = this.add.graphics();
        this.bossLiquid.place(fx + sx, fy + sy, sw, sh);
        this.bossLiquid.update(uiDt, bf);
        this.bossLiquidG.setVisible(true);
        this.bossLiquid.draw(this.bossLiquidG.clear());
        this.bossLabel.set(bi.name);
        this.bossLabel.obj.setY(fy * s - B.labelGap);
      } else {
        this.bossFrame?.setVisible(false);
        this.bossFront?.setVisible(false);
        this.bossLiquidG?.setVisible(false);
        if (bi.cells) this.bossCells(g, width / 2 - B.width / 2, y - B.cellH - 4, B.width, B.cellH, bi.cells);
        this.bar(g, width / 2 - B.width / 2, y, B.width, B.height, bf, COLORS.danger, false);
        this.bossLabel.set(bi.name);
        this.bossLabel.obj.setY(y - (bi.cells ? B.cellH + 4 : 0) - B.labelGap);
      }
    } else {
      this.bossFrame?.setVisible(false);
      this.bossFront?.setVisible(false);
      this.bossLiquidG?.setVisible(false);
      this.bossLiquid = null;
      this.bossLabel.set('');
    }

    this.debugText?.setText(`FPS ${this.game.loop.actualFps.toFixed(0)} · enemies ${gm.enemyCount} · gear ${gm.drive.gear} · heat ${gm.drive.heat.toFixed(0)} · hp ${gm.hp.toFixed(0)} · kills ${gm.kills}`);
  }

  /**
   * 巨蛇血条框的前景贴图：把框图槽里（多一圈）的暗底按颜色抠成透明，剩下栅栏、铁箍、框边。只做一次，存成贴图。
   * 原图照旧当后层（空管子的暗底），绿液夹在中间
   */
  private serpentBarFront(): string | null {
    const SB = UI.boss.serpentBar;
    const key = `${SB.id}__front`;
    if (this.textures.exists(key)) return key;
    const src = this.textures.get(SB.id).getSourceImage() as HTMLImageElement;
    const tex = this.textures.createCanvas(key, src.width, src.height);
    if (!tex) return null;
    const ctx = tex.getContext();
    ctx.drawImage(src, 0, 0);
    const [sx, sy, sw, sh] = SB.slot;
    const img = ctx.getImageData(0, 0, src.width, src.height);
    const d = img.data;
    const [ir, ig, ib] = SB.interior;
    for (let y = sy - 1; y <= sy + sh; y++) {
      for (let x = sx - 1; x <= sx + sw; x++) {
        const i = (y * src.width + x) * 4;
        if (Math.abs(d[i] - ir) <= SB.tol && Math.abs(d[i + 1] - ig) <= SB.tol && Math.abs(d[i + 2] - ib) <= SB.tol) d[i + 3] = 0;
      }
    }
    ctx.putImageData(img, 0, 0);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    return key;
  }

  /** 巨蛇血条的一排格子：每格黑边 + 填色（还在 = 毒绿、打掉 = 暗），最后一格是蛇头（打不动时金边暗芯、能打了变红） */
  private bossCells(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, cells: { alive: boolean; head: boolean; open: boolean }[]): void {
    const gap = 4;
    const n = cells.length;
    const headW = h * 2.2;
    const cw = (w - headW - gap * (n - 1)) / Math.max(1, n - 1);
    let cx = x;
    for (const c of cells) {
      const cwid = c.head ? headW : cw;
      g.fillStyle(0x000000, 1).fillRect(Math.round(cx), y, Math.round(cwid), h);
      const fill = !c.alive ? 0x2a2420 : c.head ? (c.open ? COLORS.danger : 0x6a5a30) : COLORS.toxic;
      g.fillStyle(fill, 1).fillRect(Math.round(cx) + 2, y + 2, Math.round(cwid) - 4, h - 4);
      if (c.head && c.alive && !c.open) g.lineStyle(2, UI.accent, 1).strokeRect(Math.round(cx) + 1, y + 1, Math.round(cwid) - 2, h - 2);
      cx += cwid + gap;
    }
  }

  private bar(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, frac: number, color: number, frame = true): void {
    // 外面一圈纯黑（UI 统一黑边，2026-11-27），1 个美术像素
    const e = frame ? 5 : 2;
    g.fillStyle(0x000000, 1).fillRect(x - e, y - e, w + e * 2, h + e * 2);
    if (frame) g.fillStyle(UI.track, 0.85).fillRect(x - 3, y - 3, w + 6, h + 6);
    else g.fillStyle(UI.track, 1).fillRect(x, y, w, h);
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

  private tutBoard: TutorialBoard | null = null;

  /** 教学关的木牌：新的一步出牌、完成一步盖章（done）、练完收起（null） */
  private setTutorialHint(st: BoardStep | { done: true } | null): void {
    if (!this.tutBoard) this.tutBoard = new TutorialBoard(this);
    if (!st) this.tutBoard.hide();
    else if ('done' in st) this.tutBoard.complete();
    else this.tutBoard.show(st);
    // 教学关不计时、不攒经验：计时和能量条收起来，屏幕上只留木牌和档位表
    this.tutActive = !!st;
  }

  private drawTutorialKey(): void {
    this.tutBoard?.update(1 / 60, this.game_.controls?.shift.holding ?? false, this.game_.shiftHold);
  }

  private showCards(choices: UpgradeChoice[]): void {
    this.clearCards();
    this.choices = choices;
    this.cursor = -1;
    this.cardsAt = this.time.now;
    if (cardArtReady(this)) {
      this.showArtCards(choices);
      return;
    }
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
      // 最外面一圈纯黑（UI 统一黑边，2026-11-27）；选中时上面那圈边换成金色，外面还是黑的
      const edge = this.add.rectangle(-4, -4, cw + 8, ch + 8, 0x000000).setOrigin(0);
      const bg = this.add.rectangle(0, 0, cw, ch, 0x241f2a).setOrigin(0);
      const look = upgradeLook(this.game_.pack.id, c.route, c.id);
      const band = this.add.rectangle(0, 0, cw, 40, c.route === 'base' ? FALLBACK_BASE_BAND : look.color).setOrigin(0);
      const route = new PxText(this, 14, 20, `${look.label}${c.route === 'base' ? '' : `  LV ${c.nextLevel}`}`, { color: 0x1a1420, origin: [0, 0.5] }).obj;
      const icon = `ui_mod_${c.id}_${c.nextLevel}`;
      const hasIcon = mod && this.textures.exists(icon);
      const name = new PxText(this, cw / 2, hasIcon ? 200 : 100, c.title, { size: 2, color: 0xffffff, origin: [0.5, 0.5], maxWidth: cw - 30, align: 1, edge: true }).obj;
      const desc = new PxText(this, cw / 2, hasIcon ? 250 : 190, c.desc, { color: 0xe8e2d6, origin: [0.5, hasIcon ? 0 : 0.5], maxWidth: cw - 40, align: 1, edge: true }).obj;
      const key = new PxText(this, cw / 2, ch - 30, `[${i + 1}]`, { color: 0x9aa3ae, origin: [0.5, 0.5], edge: true }).obj;
      // 黑边在最底下，上面是（选中时变金的）边框，再上面是卡面
      const parts: Phaser.GameObjects.GameObject[] = [edge, border, bg, band, route, name, desc, key];
      // 机械改造的卡面图标（美术到了就有）：图标下面垫一圈黑（几份整块染黑、往四周错开 1 个图标像素的副本，一起放进卡片里）
      if (hasIcon) {
        const sc = PIXEL_SCALE * 2;
        for (const [dx, dy] of [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]]) parts.push(this.add.image(cw / 2 + dx * sc, 112 + dy * sc, icon).setScale(sc).setTintFill(0x000000));
        parts.push(this.add.image(cw / 2, 112, icon).setScale(sc));
      }
      const card = this.add.container(x, y, parts);
      card.setSize(cw, ch);
      bg.setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => { this.cursor = i; this.highlight(); })
        .on('pointerdown', () => this.pick(i));
      this.cards.push(card);
    });
    this.highlight();
  }

  /**
   * 美术版升级卡（2026-11-27 Jacky 选 B 版：铁板铆钉框 + 压力表，中间背包剖面按类别点亮；见 src/game/upgradeCard.ts）。
   * 普通升级和机械改造用同一个框，改造卡窗口里放改造图标。三张卡横排居中，卡下面一行 [1] [2] [3]
   */
  private showArtCards(choices: UpgradeChoice[]): void {
    const C = UI.card;
    const s = PIXEL_SCALE;
    const { width, height } = this.scale;
    const dim = this.add.rectangle(0, 0, width, height, 0x000000, 0.55).setOrigin(0);
    const mod = choices[0]?.route === 'mod';
    const head = new PxText(this, width / 2, C.headY * s, mod ? 'MECH MOD - PICK ONE' : 'LEVEL UP - PICK ONE', { size: 2, color: COLORS.energy, origin: [0.5, 0.5], shadow: true }).obj;
    this.cards.push(this.add.container(0, 0, [dim, head]));
    const { w, h } = cardArtSize(this);
    const total = choices.length * w + (choices.length - 1) * C.gap;
    const x0 = Math.round((width / s - total) / 2);
    choices.forEach((c, i) => {
      const x = (x0 + i * (w + C.gap)) * s;
      const view = new UpgradeCard(this, x, C.top * s, c, upgradeLook(this.game_.pack.id, c.route, c.id));
      view.hit
        .setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => { this.cursor = i; this.highlight(); })
        .on('pointerdown', () => this.pick(i));
      this.cardViews.push(view);
      const key = new PxText(this, x + (w / 2) * s, (C.top + h + C.keyGap) * s, `[${i + 1}]`, { color: 0x9aa3ae, origin: [0.5, 0], edge: true }).obj;
      this.cards.push(this.add.container(0, 0, [key]));
    });
    this.highlight();
  }

  private highlight(): void {
    if (this.cardViews.length > 0) {
      this.cardViews.forEach((v, i) => v.setSelected(i === this.cursor));
      return;
    }
    this.cards.slice(1).forEach((card, i) => {
      // 完美像素：选中只换边框颜色，不放大
      const border = card.list[1] as Phaser.GameObjects.Rectangle;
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
    this.cardViews.forEach((v) => v.destroy());
    this.cardViews = [];
    this.choices = [];
  }

  // ———————————————————————————— 暂停与结算 ————————————————————————————

  /** 练武场改装台的面板（开着时不让暂停菜单弹） */
  private workbench: WorkbenchPanel | null = null;

  private showWorkbench(): void {
    this.workbench?.destroy();
    const game = this.game_;
    this.workbench = new WorkbenchPanel(this, {
      pool: game.book.pool,
      packId: game.pack.id,
      levels: () => game.upgradeLevels(),
      set: (id, lv) => game.setUpgradeLevel(id, lv),
      done: () => {
        this.workbench = null;
        game.closeWorkbench();
      },
      sfx: (k) => game.audio.sfx(k),
    });
  }

  private togglePause(): void {
    if (this.endShown || this.choices.length > 0 || this.workbench) return;
    const { width, height } = this.scale;
    if (!this.paused) {
      this.paused = true;
      this.game_.controls.cancelHold();
      this.game_.setDucked(true);
      this.scene.pause('game');
      if (pauseArtReady(this)) {
        this.pauseMenu = new PauseMenu(this, this.game_.book, this.game_.pack.id, {
          resume: () => this.togglePause(),
          restart: () => this.restart(),
          menu: () => this.toMenu(),
          changed: () => {
            applyAudioSettings(this.game);
            // 游戏场景暂停着不会自己刷新混音，这里手动套一次新音量
            this.game_.setDucked(true);
            this.game_.audio.sfx('sfx_ui_move');
          },
          tick: () => this.game_.audio.sfx('sfx_ui_move'),
        });
        return;
      }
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
      this.pauseMenu?.destroy();
      this.pauseMenu = null;
      this.overlay?.destroy();
      this.overlay = null;
      this.panel?.destroy();
      this.panel = null;
      this.scene.resume('game');
    }
  }

  private showEnd(s: RunSummary): void {
    this.endShown = true;
    // 普通模式通关：先放这一关的漫画（有图才放），放完再出结算
    const lv = s.levelId !== null ? LEVELS[s.levelId] : null;
    if (s.victory && s.mode === 'normal' && lv?.comicAfter && comicReady(lv.comicAfter)) {
      this.scene.launch('comic', { group: lv.comicAfter, onDone: () => this.showEndScreen(s) });
      this.scene.bringToTop('comic');
      return;
    }
    this.showEndScreen(s);
  }

  private showEndScreen(s: RunSummary): void {
    if (endArtReady(this)) {
      this.endScreen = new EndScreen(this, s, {
        restart: () => this.restart(),
        menu: () => this.toMenu(),
        endless: () => this.continueEndless(),
        fanfare: () => { if (this.game_.audio.has('sfx_score_new')) this.game_.audio.sfx('sfx_score_new'); },
        tick: (volume) => {
          const id = UI.gauge.tick.id;
          if (this.game_.audio.has(id)) this.game_.audio.sfx(id, { volume });
          else this.game_.audio.sfx('sfx_ui_move', { volume });
        },
      });
      return;
    }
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

  /** 结算界面的 LEVELS / MENU：关卡选择开的局回关卡选择，调试开的局回主菜单 */
  private toMenu(): void {
    RUN.active = false;
    const levels = this.game_.levelId !== null;
    this.scene.stop('game');
    this.scene.start(levels ? 'levels' : 'menu');
  }

  /** 普通模式通关后接着打无尽（结算界面 ENDLESS）：关掉结算，游戏接着跑 */
  private continueEndless(): void {
    this.endScreen?.destroy();
    this.endScreen = null;
    this.overlay?.destroy();
    this.overlay = null;
    this.endShown = false;
    this.game_.continueEndless();
  }

  /** 再来一局：按关卡走的局从第一层重开（2026-11-27 取消了世界地图）；调试参数直接开的局照旧直接重开 */
  private restart(): void {
    const gm = this.game_;
    const mapRun = !!gm.stage;
    const level = gm.levelId;
    const mode = gm.startMode;
    this.scene.stop('hud');
    this.scene.stop('game');
    if (level !== null) {
      // 关卡选择开的局：同一关、同一个模式重开（教学关练完进了第一关的，按第一关算）
      this.scene.start('game', { level, mode });
    } else if (mapRun) {
      newRun(Date.now());
      this.scene.start('game', { node: advance() });
    } else {
      this.scene.start('game');
    }
  }

  // ———————————————————————————— 手柄菜单操作 ————————————————————————————

  private pollPad(): void {
    const pad = this.input.gamepad?.pad1;
    if (!pad) return;
    const now = {
      left: pad.left || pad.leftStick.x < -0.6,
      right: pad.right || pad.leftStick.x > 0.6,
      up: pad.up || pad.leftStick.y < -0.6,
      down: pad.down || pad.leftStick.y > 0.6,
      a: pad.A,
      start: pad.buttons[9]?.pressed ?? false,
    };
    const edge = (k: 'left' | 'right' | 'up' | 'down' | 'a') => now[k] && !this.padPrev[k];
    if (this.pauseMenu) {
      for (const k of ['up', 'down', 'left', 'right', 'a'] as const) if (edge(k)) this.pauseMenu.pad(k);
    } else if (this.endScreen) {
      for (const k of ['left', 'right', 'a'] as const) if (edge(k)) this.endScreen.pad(k);
    } else if (this.choices.length > 0) {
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

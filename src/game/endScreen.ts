import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { glyphDots, PxText } from './pixelFont';
import { Tooltip } from './tooltip';
import { hoverCursor } from './cursor';
import { dot, needle } from './pixelDraw';
import { FireSmoke } from './fireSmoke';
import { NoiseFire } from '../rules/noiseFire';
import { fireTone } from '../rules/pixelFire';
import { leaderboardUrl, submitScore, type ScoreEntry } from './leaderboard';
import { LeaderboardPage } from './leaderboardPage';
import { progress, updateProgress } from './progress';
import { cleanName } from '../rules/levels';

type Box = [number, number, number, number];

function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as unknown as Record<string, unknown> | undefined)?.[key];
  return (v as T) ?? def;
}

/** 结算界面的美术都到了才用新界面 */
export function endArtReady(scene: Phaser.Scene): boolean {
  const E = UI.end;
  return [E.doorId, E.glassId, E.statsId, E.counterId, E.buttonId].every((k) => scene.textures.exists(k));
}

export interface EndSummary {
  victory: boolean;
  time: number;
  kills: number;
  level: number;
  maxCombo: number;
  overheats: number;
  /** 关卡选择开的局才有：分数、最高分、破没破纪录、第几关、能不能继续无尽 */
  score?: number;
  best?: number;
  newBest?: boolean;
  levelId?: number | null;
  mode?: 'normal' | 'endless';
  canEndless?: boolean;
}

export interface EndActions {
  restart(): void;
  menu(): void;
  /** 普通模式通关后接着打无尽 */
  endless?(): void;
  /** 破了最高分，分数滚完那一下（放 sfx_score_new） */
  fanfare?(): void;
  /** 计数轮跳一格 / 换按钮（出一声；volume 0–1） */
  tick(volume: number): void;
}

/** 一行战绩：滚到 target；time = 按「分:秒」显示 */
interface Row {
  target: number;
  time: boolean;
  x: number;
  y: number;
  shown: number;
}

/**
 * 结算界面（2026-11-27 Jacky 选 A 版「炉门」，概念图 docs/调研/暂停和结算/concept_a_end.png）。
 * 一扇圆炉门：顶上标题牌写 KNIGHT DOWN / VICTORY!；圈里五行战绩——铜牌图标（沙漏 / 骷髅 / 星 / 火 / 炸开的锅炉）+ 机械计数轮，
 * 数字像里程表一样一行接一行滚上去，个位是连续滚的；前面补的 0 颜色浅。
 * 失败：裂开的冷玻璃，王冠炉口冒冷烟；胜利：完好的玻璃，后面烧着火。门下面两个按钮（再来一局 / 回主菜单）。
 * 键盘 ←→ 选、回车 / 空格确认（R、M 照旧直接用）；手柄 ←→ + A。弹出后 lockSec 秒内不收确认。
 */
export class EndScreen {
  private readonly root: Phaser.GameObjects.Container;
  private readonly gDigits: Phaser.GameObjects.Graphics;
  private readonly gFx: Phaser.GameObjects.Graphics;
  private readonly rows: Row[] = [];
  private readonly windows: Box[];
  private readonly buttons: { img: Phaser.GameObjects.Image; text: PxText; act: 'restart' | 'menu' | 'endless' }[] = [];
  /** 右边的分数面板：分数从 0 滚上去、表针按「这一局 / 最高分」摆、破纪录一闪一闪 */
  /**
   * 面板下半格的排行榜（2026-11-27 Jacky：玩家自愿上传）：名字框（点一下打字，回车交、Esc 停）、SUBMIT、名次 / 出错提示、VIEW BOARD（在游戏里打开榜单，不跳到别的网站）。
   * 排行榜没上线（data/leaderboard.ts 的 url 空）就整格不显示
   */
  private board: { nameText: PxText; status: PxText; btn: Phaser.GameObjects.Image; btnText: PxText; field: Phaser.GameObjects.Graphics; editing: boolean; name: string; sent: boolean; busy: boolean; entry: Omit<ScoreEntry, 'name'> } | null = null;
  private scorePanel: { fanfare?: boolean; text: PxText; target: number; best: number; newBest: PxText | null; gauge: [number, number, number]; g: Phaser.GameObjects.Graphics; shown: number; angle: number } | null = null;
  /** 游戏里的榜单页（点 VIEW BOARD 打开，盖在结算界面上面；开着的时候结算界面不收键） */
  private boardPage: LeaderboardPage | null = null;
  private cursor = 0;
  private t = 0;
  private lastTick = -1;
  private readonly smoke = new FireSmoke();
  private readonly fire: NoiseFire | null;
  private fireAcc = 0;
  private readonly hole: [number, number, number];
  private readonly vent: [number, number];
  private readonly keyHandler: (e: KeyboardEvent) => void;
  private readonly tip: Tooltip;

  constructor(
    private readonly scene: Phaser.Scene,
    sum: EndSummary,
    private readonly act: EndActions,
  ) {
    const E = UI.end;
    const s = PIXEL.scale;
    const W = scene.scale.width / s;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const img = (x: number, y: number, key: string, frame?: number) => {
      const o = scene.add.image(x * s, y * s, key, frame).setOrigin(0).setScale(s);
      parts.push(o);
      return o;
    };
    parts.push(scene.add.rectangle(0, 0, scene.scale.width, scene.scale.height, 0x000000, E.dim).setOrigin(0).setInteractive());

    const door = scene.textures.get(E.doorId).get();
    const [hcx, hcy, hr] = slot<[number, number, number]>(E.doorId, 'hole', [192.5, 149.5, 85]);
    // 炉圈对准屏幕正中（门左边多一截剑柄，所以门本身偏右）
    const dx0 = Math.round(W / 2 - hcx);
    const dy0 = E.top;
    this.hole = [dx0 + hcx, dy0 + hcy, hr];
    const v = slot<[number, number]>(E.doorId, 'vent', [193, 14]);
    this.vent = [dx0 + v[0], dy0 + v[1]];

    // 玻璃垫在门下面（失败 = 裂的冷玻璃，胜利 = 完好的）
    parts.push(scene.add.image(this.hole[0] * s, this.hole[1] * s, E.glassId, sum.victory ? 1 : 0).setScale(s));
    // 胜利：玻璃上烧火（看着像隔着玻璃）
    this.fire = sum.victory ? new NoiseFire(Math.round(hr * 2), Math.round(hr * 2), 71) : null;
    this.gFx = scene.add.graphics();
    parts.push(this.gFx);
    // 门（图自带一圈黑描边；原来代码在外面又垫了一圈黑，2026-11-27 Jacky：结算界面「黑边有点太粗」，去掉）
    img(dx0, dy0, E.doorId);

    // 标题牌
    const [tx, ty, tw, th] = slot<Box>(E.doorId, 'title', [126, 56, 130, 16]);
    parts.push(new PxText(scene, (dx0 + tx + tw / 2) * s, (dy0 + ty + th / 2) * s, sum.victory ? E.titleWin : E.titleDefeat, {
      font: 'title', color: sum.victory ? E.colorWin : E.colorDefeat, origin: [0.5, 0.5], edge: true, capCenter: true,
    }).obj);

    // 五行战绩：铜牌 + 计数轮，摆在炉圈正中
    const st = scene.textures.get(E.statsId).get();
    const ct = scene.textures.get(E.counterId).get();
    this.windows = slot<Box[]>(E.counterId, 'windows', [[13, 5, 5, 9], [21, 5, 5, 9], [29, 5, 6, 9], [38, 5, 5, 9], [46, 5, 5, 9]]);
    this.tip = new Tooltip(scene, 0);
    const rowW = st.width + 4 + ct.width;
    const n = 5;
    const blockH = (n - 1) * E.rowPitch + Math.max(st.height, ct.height);
    const rx = Math.round(this.hole[0] - rowW / 2);
    // 洞顶上被标题牌压住一截，整块往下挪 1 格（再多下面那行的角就压到炉圈上了）
    const ry0 = Math.round(this.hole[1] - blockH / 2) + 1;
    const values = [sum.time, sum.kills, sum.level, sum.maxCombo, sum.overheats];
    values.forEach((val, i) => {
      const y = ry0 + i * E.rowPitch;
      // 铜牌悬停：写这一行是什么
      img(rx, y, E.statsId, i).setInteractive()
        .on('pointerover', () => this.tip.show(E.statNames[i], rx + st.width / 2, y))
        .on('pointerout', () => this.tip.hide());
      const cx = rx + st.width + 4;
      const cy = y + Math.round((st.height - ct.height) / 2);
      img(cx, cy, E.counterId);
      this.rows.push({ target: Math.max(0, Math.floor(val)), time: i === 0, x: cx, y: cy, shown: -1 });
    });
    this.gDigits = scene.add.graphics();
    parts.push(this.gDigits);

    // 门下面的按钮：关卡选择开的局 = （通关时）ENDLESS + PLAY AGAIN + LEVELS；调试开的局照旧 PLAY AGAIN + MENU
    const bt = scene.textures.get(E.buttonId).get();
    const by = dy0 + door.height + E.btnDy;
    const levelRun = sum.levelId !== undefined && sum.levelId !== null;
    const btns: [string, 'restart' | 'menu' | 'endless'][] = levelRun
      ? [...(sum.canEndless && act.endless ? [['ENDLESS', 'endless'] as [string, 'endless']] : []), ['PLAY AGAIN', 'restart'], ['LEVELS', 'menu']]
      : [[E.buttons[0], 'restart'], [E.buttons[1], 'menu']];
    const bx0 = Math.round(W / 2 - (btns.length * bt.width + (btns.length - 1) * E.btnGap) / 2);
    btns.forEach(([label, what], i) => {
      const bx = bx0 + i * (bt.width + E.btnGap);
      const b = img(bx, by, E.buttonId, 0);
      const text = new PxText(scene, (bx + bt.width / 2) * s, (by + bt.height / 2) * s, label, { font: 'title', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
      parts.push(text.obj);
      b.setInteractive({ cursor: hoverCursor() })
        .on('pointerover', () => this.select(i))
        .on('pointerdown', () => this.activate(i));
      this.buttons.push({ img: b, text, act: what });
    });

    // 右边的分数面板（借暂停菜单的铆钉面板 + 顶上的压力表）：SCORE、分数、BEST，破纪录闪 NEW BEST!；下半格留给排行榜
    const P = UI.end.score;
    if (sum.score !== undefined && scene.textures.exists(P.panelId)) {
      const pt = scene.textures.get(P.panelId).get();
      const px = Math.min(Math.round(W - pt.width - 4), dx0 + door.width + P.gapX);
      const py = E.top + P.dy;
      img(px, py, P.panelId);
      const [ux, uy, uw] = slot<Box>(P.panelId, 'upper', [15, 64, 120, 102]);
      const cxp = px + ux + uw / 2;
      const label = (y: number, t: string, color: number, font: 'title' | 'body' = 'body', size = 1) => {
        const o = new PxText(scene, cxp * s, (py + uy + y) * s, t, { font, size, color, origin: [0.5, 0.5], edge: true, capCenter: true });
        parts.push(o.obj);
        return o;
      };
      label(P.labelY, sum.mode === 'endless' ? 'ENDLESS SCORE' : 'SCORE', UI.accent, 'title');
      const text = label(P.numberY, '0', 0xfff2c8, 'title', P.numberSize);
      const best = Math.max(sum.best ?? 0, sum.score);
      label(P.bestY, `BEST ${best}`, P.bestColor);
      const nb = sum.newBest ? label(P.newY, 'NEW BEST!', 0xffd25a, 'title') : null;
      nb?.setVisible(false);
      const gg = scene.add.graphics();
      parts.push(gg);
      const gauge = slot<[number, number, number]>(P.panelId, 'gauge', [74, 32, 14]);
      this.scorePanel = { text, target: sum.score, best, newBest: nb, gauge: [px + gauge[0], py + gauge[1], gauge[2]], g: gg, shown: -1, angle: P.needleFrom };
      // 下半格：排行榜（关卡 1–3、排行榜上线了才有）
      if (leaderboardUrl() && sum.levelId !== undefined && sum.levelId !== null && sum.levelId >= 1) {
        const [lx, ly, lw] = slot<Box>(P.panelId, 'lower', [15, 179, 120, 104]);
        const x0 = px + lx;
        const y0 = py + ly;
        const B = UI.end.board;
        const head = new PxText(scene, (x0 + lw / 2) * s, (y0 + B.headY) * s, 'LEADERBOARD', { font: 'title', color: UI.accent, origin: [0.5, 0.5], edge: true, capCenter: true });
        parts.push(head.obj);
        // 名字框
        const fw = lw - 12;
        const fx = x0 + 6;
        const fy = y0 + B.fieldY;
        const field = scene.add.graphics();
        parts.push(field);
        const nameText = new PxText(scene, (fx + fw / 2) * s, (fy + B.fieldH / 2) * s, '', { font: 'body', color: 0xf0e2c0, origin: [0.5, 0.5], capCenter: true });
        parts.push(nameText.obj);
        const fieldHit = scene.add.rectangle(fx * s, fy * s, fw * s, B.fieldH * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
        fieldHit.on('pointerdown', () => this.startNaming());
        parts.push(fieldHit);
        // SUBMIT
        const bx = Math.round(x0 + (lw - bt.width) / 2);
        const byy = y0 + B.btnY;
        const btn = img(bx, byy, E.buttonId, 0);
        const btnText = new PxText(scene, (bx + bt.width / 2) * s, (byy + bt.height / 2) * s, 'SUBMIT', { font: 'title', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
        parts.push(btnText.obj);
        btn.setInteractive({ cursor: hoverCursor() })
          .on('pointerover', () => { if (!this.board?.sent && !this.board?.busy) { btn.setFrame(1); btnText.color(UI.pause.textSel); } })
          .on('pointerout', () => { btn.setFrame(0); btnText.color(this.board?.sent ? 0x8a7a68 : UI.pause.textColor); })
          .on('pointerdown', () => this.submit());
        const status = new PxText(scene, (x0 + lw / 2) * s, (y0 + B.statusY) * s, '', { font: 'body', color: B.statusColor, origin: [0.5, 0.5], edge: true, capCenter: true });
        parts.push(status.obj);
        const link = new PxText(scene, (x0 + lw / 2) * s, (y0 + B.linkY) * s, 'VIEW BOARD', { font: 'body', color: 0x8a7a68, origin: [0.5, 0.5], edge: true, capCenter: true });
        link.obj.setInteractive({ cursor: hoverCursor() })
          .on('pointerover', () => link.color(UI.accent))
          .on('pointerout', () => link.color(0x8a7a68))
          .on('pointerdown', () => this.openBoard(sum.levelId as number, sum.mode ?? 'normal'));
        parts.push(link.obj);
        this.board = {
          nameText, status, btn, btnText, field, editing: false, name: progress().name, sent: false, busy: false,
          entry: { score: sum.score, level: sum.levelId, mode: sum.mode ?? 'normal', time: sum.time, kills: sum.kills },
        };
        this.drawField(fx, fy, fw, B.fieldH);
        (this.board as { fieldBox?: number[] }).fieldBox = [fx, fy, fw, B.fieldH];
      }
    }

    parts.push(this.tip.obj);
    this.root = scene.add.container(0, 0, parts).setDepth(200);
    this.keyHandler = (e: KeyboardEvent) => {
      const k = e.key;
      // 榜单页开着：键都给它，Esc 关掉
      if (this.boardPage) {
        if (k === 'Escape') this.closeBoard();
        else this.boardPage.key(e);
        return;
      }
      // 正在打名字：键都给名字框
      if (this.board?.editing) {
        this.typeKey(e);
        return;
      }
      if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.move(-1);
      else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.move(1);
      else if (k === 'Enter' || k === ' ') this.activate(this.cursor);
    };
    scene.input.keyboard?.on('keydown', this.keyHandler);
    scene.events.once('shutdown', () => scene.input.keyboard?.off('keydown', this.keyHandler));
    this.renderButtons();
    this.update(0);
  }

  pad(dir: 'left' | 'right' | 'a'): void {
    if (this.boardPage) return;
    if (dir === 'left') this.move(-1);
    else if (dir === 'right') this.move(1);
    else this.activate(this.cursor);
  }

  update(dt: number): void {
    const E = UI.end;
    const s = PIXEL.scale;
    this.t += dt;
    this.boardPage?.update(dt);
    // ———— 计数轮 ————
    const g = this.gDigits.clear();
    let moved = false;
    this.rows.forEach((r, i) => {
      const p = Phaser.Math.Clamp((this.t - E.roll.delay - i * E.roll.stagger) / E.roll.sec, 0, 1);
      const k = 1 - Math.pow(1 - p, 3);
      const c = r.target * k;
      if (Math.floor(c) !== r.shown) {
        if (r.shown >= 0) moved = true;
        r.shown = Math.floor(c);
      }
      this.drawCounter(g, r, c);
    });
    // 名字框的光标闪
    if (this.board?.editing) this.refreshName();
    else if (this.board && this.t < 0.05) this.refreshName();
    // 分数：最后一行滚完再滚（滚的时候也响）；表针跟着摆
    const sp = this.scorePanel;
    if (sp) {
      const P = UI.end.score;
      const p = Phaser.Math.Clamp((this.t - E.roll.delay - this.rows.length * E.roll.stagger) / P.rollSec, 0, 1);
      const v = Math.floor(sp.target * (1 - Math.pow(1 - p, 3)));
      if (v !== sp.shown) {
        if (sp.shown >= 0 && v > sp.shown) moved = true;
        sp.shown = v;
        sp.text.set(String(v));
      }
      if (sp.newBest) sp.newBest.setVisible(p >= 1 && Math.floor(this.t * 3) % 2 === 0);
      // 破纪录：分数滚完那一下放一声号角（只一次）
      if (sp.newBest && p >= 1 && !sp.fanfare) {
        sp.fanfare = true;
        this.act.fanfare?.();
      }
      const k = sp.best > 0 ? Math.min(1, v / sp.best) : 0;
      const a = Math.round(P.needleFrom + (P.needleTo - P.needleFrom) * k);
      if (a !== sp.angle) {
        sp.angle = a;
        const N = UI.card.needle;
        needle(sp.g.clear(), sp.gauge[0], sp.gauge[1], sp.gauge[2], a, N.color, N.tip, N.cap);
      }
    }
    if (moved && this.t - this.lastTick >= E.roll.tickEvery) {
      this.lastTick = this.t;
      this.act.tick(0.35);
    }
    // ———— 胜利的火 / 失败的冷烟 ————
    const f = this.gFx.clear();
    const box = (x: number, y: number, w: number, h: number, c: number) => f.fillStyle(c, 1).fillRect(Math.round(x) * s, Math.round(y) * s, Math.max(1, Math.round(w)) * s, Math.max(1, Math.round(h)) * s);
    if (this.fire) {
      const F = E.fire;
      this.fireAcc += dt * F.stepsPerSec;
      const [hx, hy, hr] = this.hole;
      while (this.fireAcc >= 1) {
        this.fireAcc -= 1;
        this.fire.step(F.source, hr * F.width, F.decay, F.taper);
      }
      const R = Math.round(hr);
      const ox = Math.round(hx - R);
      const oy = Math.round(hy - R);
      for (let y = 0; y < R * 2; y++) {
        const dyc = y + 0.5 - R;
        const half = Math.sqrt(Math.max(0, (R - 2) * (R - 2) - dyc * dyc));
        const x0 = Math.ceil(R - half);
        const x1 = Math.floor(R + half);
        let run = -1;
        let start = x0;
        for (let x = x0; x <= x1; x++) {
          const tone = x < x1 ? fireTone(this.fire.at(x, y), F.levels) : -1;
          if (tone !== run) {
            if (run >= 0) f.fillStyle(F.tones[Math.min(F.tones.length - 1, run)], 0.85).fillRect((ox + start) * s, (oy + y) * s, (x - start) * s, s);
            run = tone;
            start = x;
          }
        }
      }
      this.smoke.update(dt, E.smokePerSec * 0.5, this.vent[0], this.vent[1]);
    } else {
      this.smoke.update(dt, E.smokePerSec, this.vent[0], this.vent[1]);
    }
    // 烟团放大一倍（原来是档位表顶上那种小烟，压在暗底上看不见）
    this.smoke.draw((x, y, w, h, c) => box(x - w / 2, y - h / 2, w * 2, h * 2, c));
  }

  destroy(): void {
    this.scene.input.keyboard?.off('keydown', this.keyHandler);
    this.boardPage?.destroy();
    this.boardPage = null;
    this.root.destroy();
  }

  /** 正在往名字框里打字、或者榜单页开着（HudScene 这时不处理 R / M 这些快捷键） */
  get typing(): boolean {
    return !!this.board?.editing || !!this.boardPage;
  }

  /** 在游戏里打开榜单（2026-11-29 Jacky：不要跳到别的网站）：先停在刚打完的这一关、这个模式 */
  private openBoard(level: number, mode: 'normal' | 'endless'): void {
    if (this.boardPage) return;
    if (this.board) this.board.editing = false;
    this.boardPage = new LeaderboardPage(this.scene, { level, mode, depth: 300, onBack: () => this.closeBoard(), sfx: () => this.act.tick(1) });
  }

  private closeBoard(): void {
    this.boardPage?.destroy();
    this.boardPage = null;
  }

  // ———————————————————————————— 排行榜 ————————————————————————————

  private startNaming(): void {
    const b = this.board;
    if (!b || b.sent || b.busy) return;
    b.editing = true;
    this.refreshName();
    this.act.tick(0.6);
  }

  private typeKey(e: KeyboardEvent): void {
    const b = this.board!;
    const k = e.key;
    if (k === 'Enter') {
      b.editing = false;
      this.submit();
      return;
    }
    if (k === 'Escape') {
      b.editing = false;
      this.refreshName();
      return;
    }
    if (k === 'Backspace') b.name = b.name.slice(0, -1);
    else if (k.length === 1 && /[a-zA-Z0-9 _-]/.test(k)) b.name = (b.name + k.toUpperCase()).replace(/^\s+/, '').slice(0, 12);
    else return;
    this.refreshName();
  }

  /** 名字框里的字：打字时末尾有闪的下划线；没名字时写 YOUR NAME（暗色） */
  private refreshName(): void {
    const b = this.board;
    if (!b) return;
    const caret = b.editing && Math.floor(this.t * 2.5) % 2 === 0 ? '_' : ' ';
    if (!b.name && !b.editing) {
      b.nameText.set('YOUR NAME').color(0x8a7a68);
    } else {
      b.nameText.set(b.editing ? `${b.name}${caret}` : b.name).color(0xf0e2c0);
    }
    const fb = (b as { fieldBox?: number[] }).fieldBox;
    if (fb) this.drawField(fb[0], fb[1], fb[2], fb[3]);
  }

  private drawField(x: number, y: number, w: number, h: number): void {
    const b = this.board;
    if (!b) return;
    const s = PIXEL.scale;
    const g = b.field.clear();
    g.fillStyle(0x000000, 1).fillRect((x - 1) * s, (y - 1) * s, (w + 2) * s, (h + 2) * s);
    g.fillStyle(b.editing ? UI.accent : 0x8a5a30, 1).fillRect(x * s, y * s, w * s, h * s);
    g.fillStyle(0x140e0c, 1).fillRect((x + 1) * s, (y + 1) * s, (w - 2) * s, (h - 2) * s);
  }

  /** 交分数：没名字先让玩家打名字；交过了就不再交 */
  private submit(): void {
    const b = this.board;
    if (!b || b.sent || b.busy) return;
    const name = cleanName(b.name);
    if (!name) {
      this.startNaming();
      return;
    }
    b.name = name;
    b.editing = false;
    b.busy = true;
    this.refreshName();
    updateProgress((p) => {
      p.name = name;
    });
    b.status.set('SENDING...').color(UI.end.board.statusColor);
    b.btnText.color(0x8a7a68);
    this.act.tick(1);
    void submitScore({ ...b.entry, name }).then((r) => {
      if (!this.board) return;
      b.busy = false;
      if (r.ok) {
        b.sent = true;
        b.btnText.set('SENT').color(0x8a7a68);
        b.status.set(`RANK #${r.rank} OF ${r.total}`).color(UI.accent);
      } else {
        const why: Record<string, string> = { 'too many': 'TRY AGAIN LATER', offline: 'OFFLINE', implausible: 'SCORE REJECTED' };
        b.status.set(why[r.error] ?? 'COULD NOT SEND').color(0xff6a2a);
        b.btnText.color(UI.pause.textColor);
      }
    });
  }

  // ————————————————————————————————————————————————

  /** 一行计数轮：五个窗口，c 是现在滚到的数（带小数，个位按小数往上滚） */
  private drawCounter(g: Phaser.GameObjects.Graphics, r: Row, c: number): void {
    const D = UI.end.digit;
    const whole = Math.floor(c);
    const frac = c - whole;
    let chars: string[];
    if (r.time) {
      const mm = Math.min(99, Math.floor(whole / 60));
      const ss = whole % 60;
      chars = [...String(mm).padStart(2, '0'), ':', ...String(ss).padStart(2, '0')];
    } else {
      chars = [...String(Math.min(99999, whole)).padStart(5, '0')];
    }
    // 前面补的 0（不算个位）用浅色
    const leadCount = r.time ? 0 : Math.max(0, chars.length - String(Math.min(99999, whole)).length);
    chars.forEach((ch, i) => {
      const [wx, wy, ww, wh] = this.windows[i];
      const top = r.y + wy;
      const color = i < leadCount ? D.lead : D.color;
      // 个位往上滚：这一位往上挪 frac 个窗口高，下一位从底下跟上来
      const roll = i === chars.length - 1 && r.target > 0 && whole < r.target ? Math.round(frac * wh) : 0;
      const next = ch === ':' ? ':' : String((Number(ch) + 1) % 10);
      this.glyph(g, ch, r.x + wx, top - roll, ww, wh, top, top + wh, color);
      if (roll > 0) this.glyph(g, next, r.x + wx, top - roll + wh, ww, wh, top, top + wh, color);
    });
  }

  /** 一个字放在 (x, y, w, h) 这格正中，只画落在 [clipTop, clipBottom) 这几行里的点 */
  private glyph(g: Phaser.GameObjects.Graphics, ch: string, x: number, y: number, w: number, h: number, clipTop: number, clipBottom: number, color: number): void {
    const rows = glyphDots(this.scene, UI.end.digit.font, ch);
    const gw = rows[0]?.length ?? 0;
    const x0 = x + Math.floor((w - gw) / 2);
    const y0 = y + Math.floor((h - rows.length) / 2);
    rows.forEach((line, dy) => {
      const yy = y0 + dy;
      if (yy < clipTop || yy >= clipBottom) return;
      for (let dx = 0; dx < line.length; dx++) if (line[dx] === '#') dot(g, x0 + dx, yy, color);
    });
  }

  private select(i: number): void {
    if (i === this.cursor) return;
    this.cursor = i;
    this.renderButtons();
  }

  private move(d: number): void {
    const n = this.buttons.length;
    this.cursor = (this.cursor + d + n) % n;
    this.renderButtons();
    this.act.tick(1);
  }

  private activate(i: number): void {
    if (this.t < UI.end.lockSec) return;
    const b = this.buttons[i];
    if (!b) return;
    if (b.act === 'endless') this.act.endless?.();
    else if (b.act === 'restart') this.act.restart();
    else this.act.menu();
  }

  private renderButtons(): void {
    this.buttons.forEach((b, i) => {
      const on = i === this.cursor;
      b.img.setFrame(on ? 1 : 0);
      b.text.color(on ? UI.pause.textSel : UI.pause.textColor);
    });
  }
}

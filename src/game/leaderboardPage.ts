import Phaser from 'phaser';
import { UI } from '../data/hud';
import { BOARD_PAGE, LEADERBOARD } from '../data/leaderboard';
import { LEVELS, LEVEL_UI } from '../data/levels';
import { PIXEL } from '../data/pixel';
import { boardName, boardTime, clampScroll, scrollThumb, type BoardRow } from '../rules/boardView';
import { ART } from './assets';
import { hoverCursor } from './cursor';
import { fetchTop, type BoardMode } from './leaderboard';
import { PxText } from './pixelFont';
import { progress } from './progress';

type Box = [number, number, number, number];

/** 素材清单里写的位置（比如卷轴上能放东西的那一块）；没写就用默认的 */
function slot<T>(id: string, key: string, def: T): T {
  const v = (ART.get(id) as Record<string, unknown> | undefined)?.[key];
  return (v as T | undefined) ?? def;
}

interface Tab {
  img: Phaser.GameObjects.Image;
  text: PxText;
}

/**
 * 游戏里的排行榜（2026-11-29 Jacky：「游戏内 leaderboard，不需要跳转到其他网站，可以直接在主菜单和结算界面进入的游戏内专属 leaderboard」）。
 * 原来结算界面有一个 VIEW ONLINE，点了开新标签页去看网页版；现在榜单就画在游戏里，主菜单、结算界面都能进。
 * 界面用关卡选择那一套现成的图拼（铆钉钢板 + 两根黄铜轴 ui_lvl_sheet、标题牌 ui_lvl_title、返回键 ui_lvl_back、按钮 ui_menu_button），没出新图。
 * 上面一排：每一关一个按钮（只列已经开放的关）+ 普通 / 无尽切换；下面十行一屏，滚轮 / ↑↓ 往下翻，最多看前 LEADERBOARD.viewLimit 名。
 * 自己的名字（存档里上次交分用的）标成琥珀色；前三名金银铜。数据从同一个服务读（GET /api/scores），读不到写 OFFLINE。
 * 键盘：←→ 换关，Tab 换模式，↑↓ / PageUp / PageDown 翻，Esc 返回。位置都在 BOARD_PAGE（美术像素）。
 */
export class LeaderboardPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly levels: number[];
  private level: number;
  private mode: BoardMode;
  private readonly levelTabs: Tab[] = [];
  private modeTab: Tab | null = null;
  private readonly cells: PxText[][] = [];
  private readonly status: PxText;
  private rows: BoardRow[] = [];
  private offset = 0;
  private state: 'loading' | 'ready' | 'offline' = 'loading';
  private t = 0;
  /** 每换一次榜加一：晚回来的旧请求不认 */
  private ticket = 0;
  private readonly cache = new Map<string, BoardRow[]>();
  private readonly me: string;
  private readonly wheel: (p: Phaser.Input.Pointer, o: unknown, dx: number, dy: number) => void;
  /** 列表那一块（屏幕像素）：行底纹、滚动条画在这里面 */
  private readonly list: { x: number; y: number; w: number };

  constructor(private readonly scene: Phaser.Scene, o: { level?: number; mode?: BoardMode; depth?: number; onBack: () => void; sfx?: (id: string) => void }) {
    const P = BOARD_PAGE;
    const s = PIXEL.scale;
    const { width, height } = scene.scale;
    const W = width / s;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const has = (id: string): boolean => scene.textures.exists(id);
    const img = (x: number, y: number, id: string, frame?: number): Phaser.GameObjects.Image => {
      const im = scene.add.image(x * s, y * s, id, frame).setOrigin(0).setScale(s);
      parts.push(im);
      return im;
    };
    this.me = boardName(progress().name);
    // 只列已经开放的关（第 0 关是教学，没有榜）
    const open = Math.max(1, LEVEL_UI.openUpTo);
    this.levels = LEVELS.filter((l) => !l.tutorial && !l.sealed && l.id >= 1 && l.id <= Math.max(open, o.level ?? 1)).map((l) => l.id).slice(0, P.maxLevels);
    this.level = o.level && this.levels.includes(o.level) ? o.level : this.levels[0];
    this.mode = o.mode ?? 'normal';

    const dim = scene.add.rectangle(0, 0, width, height, 0x07060a, P.dim).setOrigin(0).setInteractive();
    parts.push(dim);

    // 钢板：有图用图，没图画一块深色板
    const sheetW = has(P.sheetId) ? scene.textures.get(P.sheetId).get().width : 549;
    const x0 = Math.round((W - sheetW) / 2);
    const y0 = P.sheetY;
    if (has(P.sheetId)) img(x0, y0, P.sheetId);
    else parts.push(scene.add.rectangle(x0 * s, y0 * s, sheetW * s, 300 * s, 0x241a1c, 1).setOrigin(0).setStrokeStyle(4, 0x000000));
    const [cx, cy, cw] = slot<Box>(P.sheetId, 'content', [40, 24, 469, 231]);
    const left = x0 + cx;
    const top = y0 + cy;

    // 标题牌
    if (has(P.titleId)) {
      const tw = scene.textures.get(P.titleId).get().width;
      const tx = Math.round((W - tw) / 2);
      const ty = y0 + P.titleDy;
      img(tx, ty, P.titleId);
      const [sx, sy, sw, sh] = slot<Box>(P.titleId, 'text', [54, 21, 93, 15]);
      // 牌子上写字的那一格只有 93 宽：标题字体的 LEADERBOARD 会压到两头的齿轮上，用正文字体（窄一点）
      parts.push(new PxText(scene, (tx + sx + sw / 2) * s, (ty + sy + sh / 2) * s, 'LEADERBOARD', { font: 'body', color: UI.accent, origin: [0.5, 0.5], capCenter: true }).obj);
    } else {
      parts.push(new PxText(scene, width / 2, (y0 - 10) * s, 'LEADERBOARD', { size: 2, color: UI.accent, origin: [0.5, 0.5], shadow: true }).obj);
    }

    // 返回键
    const backAt: [number, number] = [x0 + P.back[0], y0 + P.back[1]];
    const back = has(P.backId) ? img(backAt[0], backAt[1], P.backId) : null;
    const backHit = scene.add.rectangle((backAt[0] - 4) * s, (backAt[1] - 4) * s, 36 * s, 26 * s, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    backHit.on('pointerover', () => back?.setTint(0xfff0c8)).on('pointerout', () => back?.clearTint()).on('pointerdown', () => o.onBack());
    parts.push(backHit);
    if (!back) parts.push(new PxText(scene, backAt[0] * s, backAt[1] * s, '<', { size: 2, color: UI.accent, shadow: true }).obj);

    // 上面一排按钮：每关一个 + 普通 / 无尽
    const bw = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).width : 112;
    const bh = has(P.buttonId) ? scene.textures.get(P.buttonId).get(0).height : 27;
    const tab = (x: number, label: string, act: () => void): Tab => {
      const im = has(P.buttonId) ? img(x, top + P.tabsY, P.buttonId, 0) : (scene.add.rectangle(x * s, (top + P.tabsY) * s, bw * s, bh * s, 0x2a2228, 1).setOrigin(0) as unknown as Phaser.GameObjects.Image);
      if (!has(P.buttonId)) parts.push(im);
      const text = new PxText(scene, (x + bw / 2) * s, (top + P.tabsY + bh / 2) * s, label, { font: 'body', color: UI.pause.textColor, origin: [0.5, 0.5], capCenter: true });
      parts.push(text.obj);
      im.setInteractive({ cursor: hoverCursor() }).on('pointerdown', () => {
        o.sfx?.('sfx_ui_move');
        act();
      });
      return { img: im, text };
    };
    this.levels.forEach((id, i) => {
      const name = (LEVELS.find((l) => l.id === id)?.name ?? `LEVEL ${id}`).replace(/^THE /, '');
      this.levelTabs.push(tab(left + i * (bw + P.tabGap), name, () => this.pick(id, this.mode)));
    });
    this.modeTab = tab(left + cw - bw, '', () => this.pick(this.level, this.mode === 'normal' ? 'endless' : 'normal'));

    // 行底纹、滚动条
    this.g = scene.add.graphics();
    parts.push(this.g);
    this.list = { x: left * s, y: (top + P.rowsY) * s, w: cw * s };

    // 表头 + 十行
    const col = P.cols;
    const head = (x: number, text: string, right: boolean): void => {
      parts.push(new PxText(scene, (left + x) * s, (top + P.headY) * s, text, { font: 'body', color: P.headColor, origin: [right ? 1 : 0, 0.5], capCenter: true }).obj);
    };
    head(col.rank, 'RANK', false);
    head(col.name, 'NAME', false);
    head(col.score, 'SCORE', true);
    head(col.time, 'TIME', true);
    head(col.kills, 'KILLS', true);
    for (let i = 0; i < P.rows; i++) {
      const y = (top + P.rowsY + i * P.rowH + P.rowH / 2) * s;
      const mk = (x: number, right: boolean): PxText => {
        const t = new PxText(scene, (left + x) * s, y, '', { font: 'body', color: P.textColor, origin: [right ? 1 : 0, 0.5], capCenter: true });
        parts.push(t.obj);
        return t;
      };
      this.cells.push([mk(col.rank, false), mk(col.name, false), mk(col.score, true), mk(col.time, true), mk(col.kills, true)]);
    }
    this.status = new PxText(scene, (left + cw / 2) * s, (top + P.rowsY + (P.rows * P.rowH) / 2) * s, '', { font: 'title', color: P.headColor, origin: [0.5, 0.5], capCenter: true });
    parts.push(this.status.obj);

    this.container = scene.add.container(0, 0, parts).setDepth(o.depth ?? 60);
    this.wheel = (_p, _o, _dx, dy) => this.scroll(dy > 0 ? P.wheelRows : -P.wheelRows);
    scene.input.on('wheel', this.wheel);
    this.pick(this.level, this.mode);
  }

  /** 换一张榜（哪一关、哪个模式）：看过的直接显示，没看过的去读 */
  private pick(level: number, mode: BoardMode): void {
    this.level = level;
    this.mode = mode;
    this.offset = 0;
    this.levelTabs.forEach((t, i) => {
      const on = this.levels[i] === level;
      if (t.img.setFrame && this.scene.textures.exists(BOARD_PAGE.buttonId)) t.img.setFrame(on ? 1 : 0);
      t.text.color(on ? UI.pause.textSel : UI.pause.textColor);
    });
    this.modeTab?.text.set(mode === 'normal' ? 'NORMAL' : 'ENDLESS');
    const key = `${level}:${mode}`;
    const hit = this.cache.get(key);
    const ticket = ++this.ticket;
    if (hit) {
      this.rows = hit;
      this.state = 'ready';
      this.render();
      return;
    }
    this.rows = [];
    this.state = 'loading';
    this.render();
    void fetchTop(level, mode, LEADERBOARD.viewLimit).then((r) => {
      if (ticket !== this.ticket || !this.container.scene) return;
      if (r.ok) {
        this.cache.set(key, r.rows);
        this.rows = r.rows;
        this.state = 'ready';
      } else {
        this.state = 'offline';
      }
      this.render();
    });
  }

  private scroll(d: number): void {
    const next = clampScroll(this.offset + d, this.rows.length, BOARD_PAGE.rows);
    if (next === this.offset) return;
    this.offset = next;
    this.render();
  }

  /** 键盘（调用方把按键转过来）：返回 true = 这个键我用了 */
  key(e: KeyboardEvent): boolean {
    const k = e.key;
    const i = this.levels.indexOf(this.level);
    if (k === 'ArrowLeft' || k === 'a' || k === 'A') this.pick(this.levels[(i - 1 + this.levels.length) % this.levels.length], this.mode);
    else if (k === 'ArrowRight' || k === 'd' || k === 'D') this.pick(this.levels[(i + 1) % this.levels.length], this.mode);
    else if (k === 'Tab') this.pick(this.level, this.mode === 'normal' ? 'endless' : 'normal');
    else if (k === 'ArrowUp' || k === 'w' || k === 'W') this.scroll(-1);
    else if (k === 'ArrowDown' || k === 's' || k === 'S') this.scroll(1);
    else if (k === 'PageUp') this.scroll(-BOARD_PAGE.rows);
    else if (k === 'PageDown') this.scroll(BOARD_PAGE.rows);
    else return false;
    if (k === 'Tab') e.preventDefault();
    return true;
  }

  /** 每帧：读的时候那几个点一个个亮 */
  update(dt: number): void {
    this.t += dt;
    if (this.state === 'loading') this.status.set('LOADING' + '.'.repeat(1 + (Math.floor(this.t * 3) % 3)));
  }

  private render(): void {
    const P = BOARD_PAGE;
    const s = PIXEL.scale;
    const g = this.g.clear();
    const n = this.rows.length;
    this.status.set(this.state === 'loading' ? 'LOADING.' : this.state === 'offline' ? 'OFFLINE' : n === 0 ? 'NO SCORES YET' : '');
    for (let i = 0; i < P.rows; i++) {
      const r = this.state === 'ready' ? this.rows[this.offset + i] : undefined;
      const cells = this.cells[i];
      if (!r) {
        for (const c of cells) c.set('');
        continue;
      }
      const rank = this.offset + i + 1;
      const mine = this.me !== '' && r.name === this.me;
      const color = mine ? UI.accent : P.rankColors[rank - 1] ?? P.textColor;
      // 隔一行垫一条深色底，自己那一行垫亮一点的
      const y = this.list.y + i * P.rowH * s;
      if (mine) g.fillStyle(UI.accent, P.mineAlpha).fillRect(this.list.x, y, this.list.w - P.scrollW * s, P.rowH * s);
      else if (i % 2 === 0) g.fillStyle(0x000000, P.stripeAlpha).fillRect(this.list.x, y, this.list.w - P.scrollW * s, P.rowH * s);
      cells[0].set(String(rank)).color(color);
      cells[1].set(r.name).color(color);
      cells[2].set(String(r.score)).color(color);
      cells[3].set(boardTime(r.time)).color(mine ? UI.accent : P.dimColor);
      cells[4].set(String(r.kills)).color(mine ? UI.accent : P.dimColor);
    }
    // 滚动条：一屏放不下才有
    const th = scrollThumb(this.offset, n, P.rows);
    if (this.state === 'ready' && th) {
      const x = this.list.x + this.list.w - (P.scrollW - 2) * s;
      const h = P.rows * P.rowH * s;
      g.fillStyle(0x000000, 0.5).fillRect(x, this.list.y, (P.scrollW - 2) * s, h);
      const a = Math.round((th.from * h) / s) * s;
      const b = Math.round((th.to * h) / s) * s;
      g.fillStyle(UI.accent, 1).fillRect(x, this.list.y + a, (P.scrollW - 2) * s, Math.max(s * 2, b - a));
    }
  }

  destroy(): void {
    this.ticket++;
    this.scene.input.off('wheel', this.wheel);
    this.container.destroy();
  }
}

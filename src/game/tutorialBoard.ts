import Phaser from 'phaser';
import { TUTORIAL_UI } from '../data/tutorial';
import { PxText } from './pixelFont';
import { SpriteOutline } from './spriteOutline';
import { ART, displayScale, originOf } from './assets';
import { stretchPeriods } from '../rules/boardFit';

const g2 = (v: number): number => Math.round(v / 2) * 2;

export interface BoardStep {
  key: string | null;
  label: string;
  id: string;
  /**
   * 这一步要做几件事、已经做了几件（木牌下面那排宝石）：转向 = 穿过几面旗，攻击 = 打倒几个木头人，升档 / 降档 = 换几次档。
   * total = 0 不画宝石（只有一件事的步骤）。2026-12-01 起；原来是整个教学的第几步 / 共几步，玩家转向时看着五个点一直不动，不知道怎么填满。
   * 不能叫 done：HUD 靠 'done' in 消息 认「这一步做完了，盖章」
   */
  count: number;
  total: number;
}

/**
 * 教学关屏幕上方那块木牌（2026-11-25 Jacky：教学关「根本没法看……多维度的提升一下这个质感」）：
 * 一块挂着的木牌（几道木板缝、深色描边、黄铜包角和铆钉，和档位表剑格同一套黄铜），左边一个像素键位图标（Shift 键 / 鼠标 + WASD / 剑 / 城门箭头），
 * 右边一两个词；下面一排进度宝石：这一步要做的几件事（做完的金、正在做的闪、没到的暗，见 BoardStep.count）；每完成一步，牌子上盖一个勾的印章（几步缩回去，不淡入）。
 * 美术的木牌和图标（ui_tut_*）到了再换；没到前这里全用整格方块画（完美像素，1 格 = 2 屏幕像素）。
 */
export class TutorialBoard {
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly label: PxText;
  private readonly keyText: PxText;
  private step: BoardStep | null = null;
  private stampT = -1;
  private done = 0;
  private t = 0;
  private dropT = 0;
  /** 美术的木牌和图标（ui_tut_*）：有就用，木牌、键帽、鼠标、印章都是图；剑、箭头、进度宝石还是代码画 */
  private readonly art: {
    board: Phaser.GameObjects.Image;
    slot: [number, number, number, number];
    shift: Phaser.GameObjects.Sprite;
    mouse: Phaser.GameObjects.Sprite;
    keys: Phaser.GameObjects.Sprite[];
    stamp: Phaser.GameObjects.Sprite;
  } | null = null;

  constructor(private readonly scene: Phaser.Scene) {
    if (scene.textures.exists('ui_tut_board')) {
      const mk = (id: string): Phaser.GameObjects.Sprite => scene.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(scene, id)).setDepth(31);
      const slot = ((ART.get('ui_tut_board') as unknown as { slot?: [number, number, number, number] } | undefined)?.slot ?? [37, 20, 155, 24]) as [number, number, number, number];
      this.art = {
        board: scene.add.image(0, 0, 'ui_tut_board').setOrigin(...originOf('ui_tut_board')).setScale(displayScale(scene, 'ui_tut_board')).setDepth(30),
        slot,
        shift: mk('ui_tut_key_shift'),
        mouse: mk('ui_tut_mouse'),
        keys: ['w', 'a', 's', 'd'].map((k) => mk(`ui_tut_key_${k}`)),
        stamp: mk('ui_tut_stamp').setDepth(32),
      };
    }
    // 木牌、键帽、鼠标、印章的图描边不黑（深棕 / 没有），垫一圈纯黑（UI 统一黑边，2026-11-27）
    if (this.art) for (const o of [this.art.board, this.art.shift, this.art.mouse, ...this.art.keys, this.art.stamp]) this.edges.push(new SpriteOutline(scene, o));
    this.g = scene.add.graphics().setDepth(31);
    this.label = new PxText(scene, 0, 0, '', { size: 2, color: TUTORIAL_UI.text, origin: [0, 0.5], shadow: true, font: 'title' });
    this.keyText = new PxText(scene, 0, 0, '', { color: 0x2a1a10, origin: [0.5, 0.5] });
    this.label.obj.setDepth(31);
    this.keyText.obj.setDepth(31);
    this.setVisible(false);
  }

  private setVisible(v: boolean): void {
    this.g.setVisible(v);
    this.label.obj.setVisible(v);
    this.keyText.obj.setVisible(v && !this.art && !!this.step?.key?.includes('SHIFT'));
    if (this.art) {
      const A = this.art;
      A.board.setVisible(v);
      for (const o of [A.shift, A.mouse, ...A.keys, A.stamp]) o.setVisible(false);
    }
    for (const e of this.edges) e.sync();
  }

  show(st: BoardStep): void {
    this.step = st;
    this.done = st.count;
    this.stampT = -1;
    this.dropT = TUTORIAL_UI.dropSec;
    this.label.set(st.label);
    this.keyText.set('SHIFT');
    this.setVisible(true);
  }

  /** 这一步又做完了一件（穿过一面旗、打倒一个木头人、换了一次档）：亮一颗宝石。盖过章的牌子不管（下一步的牌子还没出来） */
  progress(done: number): void {
    if (!this.step || this.stampT >= 0) return;
    this.done = Math.min(done, this.step.total);
  }

  /** 这一步完成：盖章，宝石全亮 */
  complete(): void {
    if (!this.step) return;
    this.stampT = 0;
    this.done = this.step.total;
    // 美术的印章：5 帧砸下去、回弹、停在最后一帧
    if (this.art && this.scene.anims.exists('ui_tut_stamp:loop')) this.art.stamp.setVisible(true).play({ key: 'ui_tut_stamp:loop', repeat: 0 });
  }

  hide(): void {
    this.step = null;
    this.setVisible(false);
  }

  private holdFrac = 0;

  private readonly edges: SpriteOutline[] = [];

  update(dt: number, held: boolean, hold: number): void {
    this.updateBoard(dt, held, hold);
    for (const e of this.edges) e.sync();
  }

  private updateBoard(dt: number, held: boolean, hold: number): void {
    this.t += dt;
    this.holdFrac = hold;
    const st = this.step;
    const g = this.g;
    g.clear();
    if (!st) return;
    const U = TUTORIAL_UI;
    const { width } = this.scene.scale;
    // 牌子从上面掉下来晃一下（几格一跳，不是平滑滑动）
    this.dropT = Math.max(0, this.dropT - dt);
    const drop = this.dropT > 0 ? -Math.round((this.dropT / U.dropSec) * 6) * 8 : 0;
    if (this.art) {
      this.updateArt(g, st, width, drop, held);
      return;
    }
    // 最后一步不放图标，字放正中（和美术木牌一样）
    const noIcon = st.id === 'exit';
    const iconW = noIcon ? 0 : 96;
    const iconGap = noIcon ? 0 : 16;
    const textW = Math.ceil(this.label.width);
    const w = g2(Math.max(U.minW, 24 + iconW + iconGap + textW + 28));
    const h = U.h;
    const x = g2(width / 2 - w / 2);
    const y = g2(U.y + drop);
    this.plank(g, x, y, w, h);
    // 图标
    const ix = noIcon ? g2(x + (w - textW) / 2) : x + 24;
    const iy = y + h / 2;
    if (!noIcon) this.icon(g, st.key, st.id, ix, iy, held, hold);
    this.label.at(ix + iconW + iconGap, iy);
    this.keyText.obj.setVisible(!!st.key?.includes('SHIFT'));
    // 进度宝石
    this.pips(g, st, width, y + h + 14);
    // 盖章：一个勾，三步从大缩到正常，停一会儿
    if (this.stampT >= 0) {
      this.stampT += dt;
      const k = this.stampT < 0.05 ? 3 : this.stampT < 0.1 ? 2 : 1;
      this.check(g, x + w - 44, y + h / 2, k);
    }
  }

  /**
   * 美术木牌：牌子在屏幕上方正中（锚点 = 顶边中点），图标 + 一行字整组放在 slot 空位里居中；
   * Shift 键按住停在按下那帧、点按那步自己一按一按；鼠标两帧来回（动线）、WASD 轮着亮；剑和箭头还是代码画
   */
  private updateArt(g: Phaser.GameObjects.Graphics, st: BoardStep, width: number, drop: number, held: boolean): void {
    const A = this.art!;
    const S = 2;
    const bx = g2(width / 2);
    const by = g2(TUTORIAL_UI.y + drop);
    const [sx0, sy0, sw0, sh0] = A.slot;
    const key = st.key;
    const shift = !!key?.includes('SHIFT');
    const steer = !!key && !shift;
    // 最后一步「Start your adventure」不放图标，字放正中（2026-11-29 Jacky：把左边的箭头去掉、字移到框的正中间）
    const noIcon = st.id === 'exit';
    const keyW = A.keys[0].displayWidth;
    const iconW = noIcon ? 0 : shift ? A.shift.displayWidth : steer ? A.mouse.displayWidth + 8 + keyW * 4 + 2 * 3 : 84;
    const textW = Math.ceil(this.label.width);
    const gap = noIcon ? 0 : 14;
    const contentW = iconW + gap + textW;
    // 一行（图标 + 字）放不下（两边留够边）：木牌在冠饰两边各插几段木板拉长（TUTORIAL_UI.boardStretch）。
    // 2026-12-01 起每一步都写要做的事（句子比原来的课名长），所以每一步都按整行算，不只是最后一步
    const BS = TUTORIAL_UI.boardStretch;
    const n = stretchPeriods(contentW, sw0 * S, BS.pad, BS.period * S);
    const tex = this.boardKey(n);
    if (A.board.texture.key !== tex) A.board.setTexture(tex);
    A.board.setPosition(bx, by);
    const left = bx - A.board.displayWidth * A.board.originX;
    const sx = left + sx0 * S;
    const sy = by + sy0 * S;
    const sw = (sw0 + 2 * n * BS.period) * S;
    const cy = sy + (sh0 * S) / 2;
    const x0 = g2(sx + Math.max(0, (sw - contentW) / 2));
    this.label.at(x0 + iconW + gap, cy);
    A.shift.setVisible(shift);
    A.mouse.setVisible(steer);
    for (const k of A.keys) k.setVisible(steer);
    if (shift) {
      const tap = key!.startsWith('TAP');
      const down = held || (tap && Math.floor(this.t * 2.5) % 2 === 0);
      A.shift.setFrame(down ? 1 : 0).setPosition(g2(x0 + A.shift.displayWidth / 2), g2(cy));
      if (!tap) {
        // 按住：键帽下面一条细进度条（按住多久）
        const bw = A.shift.displayWidth;
        g.fillStyle(0x1a1008, 1).fillRect(x0, cy + 22, bw, 4);
        g.fillStyle(TUTORIAL_UI.pip.done, 1).fillRect(x0, cy + 22, g2(bw * Math.min(1, held ? this.holdFrac : 0)), 4);
      }
    } else if (steer) {
      A.mouse.setFrame(Math.floor(this.t * 2.5) % 2).setPosition(g2(x0 + A.mouse.displayWidth / 2), g2(cy));
      const lit = Math.floor(this.t * 3) % 4;
      A.keys.forEach((k, i) => k.setFrame(i === lit ? 1 : 0).setPosition(g2(x0 + A.mouse.displayWidth + 8 + i * (keyW + 2) + keyW / 2), g2(cy)));
    } else if (!noIcon) {
      this.icon(g, key, st.id, x0, cy, held, 0);
    }
    // 印章盖在图标上（没图标的盖在字中间）
    A.stamp.setPosition(g2(x0 + (noIcon ? textW / 2 : Math.min(iconW, 80) / 2)), g2(cy));
    // 进度宝石：木牌下面一排
    this.pips(g, st, width, by + A.board.displayHeight + 10);
    if (this.stampT >= 0) this.stampT += 1 / 60;
  }

  /** 进度宝石：这一步要做的几件事一排（做完的金、下一件闪、没到的暗）；total = 0 不画 */
  private pips(g: Phaser.GameObjects.Graphics, st: BoardStep, width: number, pipY: number): void {
    const U = TUTORIAL_UI;
    for (let i = 0; i < st.total; i++) {
      const px = g2(width / 2 + (i - (st.total - 1) / 2) * 22);
      const cur = i === this.done && this.stampT < 0;
      const color = i < this.done ? U.pip.done : cur ? (Math.floor(this.t * 4) % 2 ? U.pip.cur : U.pip.dim) : U.pip.dim;
      g.fillStyle(0x1a1008, 1).fillRect(px - 6, pipY - 2, 12, 8).fillRect(px - 2, pipY - 6, 4, 16);
      g.fillStyle(color, 1).fillRect(px - 4, pipY, 8, 4).fillRect(px - 2, pipY - 4, 4, 12);
    }
  }

  /**
   * 拉长 n 段的木牌贴图（n = 0 用原图）：在 boardStretch.insertAt 两处各插 n 段 period 宽的木板（复制插入点前面那一段），
   * 第一次用到时画一张新贴图存起来
   */
  private boardKey(n: number): string {
    if (n <= 0) return 'ui_tut_board';
    const key = `ui_tut_board+${n}`;
    if (this.scene.textures.exists(key)) return key;
    const B = TUTORIAL_UI.boardStretch;
    const src = this.scene.textures.get('ui_tut_board').getSourceImage() as HTMLImageElement | HTMLCanvasElement;
    const W = src.width;
    const H = src.height;
    const P = B.period;
    const [L, R] = B.insertAt;
    const tex = this.scene.textures.createCanvas(key, W + 2 * n * P, H);
    if (!tex) return 'ui_tut_board';
    const ctx = tex.getContext();
    ctx.imageSmoothingEnabled = false;
    let x = 0;
    const put = (a: number, b: number): void => {
      ctx.drawImage(src, a, 0, b - a, H, x, 0, b - a, H);
      x += b - a;
    };
    put(0, L);
    for (let i = 0; i < n; i++) put(L - P, L);
    put(L, R);
    for (let i = 0; i < n; i++) put(R - P, R);
    put(R, W);
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    return key;
  }

  /** 木牌：深色描边、几块木板（上亮下暗、板缝）、黄铜包角 + 铆钉、上面两个挂环 */
  private plank(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number): void {
    const W = TUTORIAL_UI.wood;
    // 挂环和链子
    for (const cx of [x + 30, x + w - 34]) {
      g.fillStyle(W.brassDark, 1).fillRect(cx, y - 18, 4, 18);
      g.fillStyle(W.brass, 1).fillRect(cx - 4, y - 6, 12, 4);
    }
    g.fillStyle(W.outline, 1).fillRect(x - 4, y - 4, w + 8, h + 8);
    const planks = 3;
    const ph = h / planks;
    for (let i = 0; i < planks; i++) {
      const py = y + Math.round(i * ph);
      g.fillStyle(i % 2 ? W.base2 : W.base, 1).fillRect(x, py, w, Math.ceil(ph));
      g.fillStyle(W.light, 1).fillRect(x, py, w, 2);
      g.fillStyle(W.seam, 1).fillRect(x, py + Math.ceil(ph) - 2, w, 2);
      // 木纹：几道短的暗线
      for (let k = 0; k < 6; k++) {
        const gx = x + g2(((k * 97 + i * 53) % 100) / 100 * (w - 40) + 12);
        g.fillStyle(W.grain, 1).fillRect(gx, py + 8 + ((k + i) % 3) * 6, 18 + (k % 3) * 8, 2);
      }
    }
    // 黄铜包角
    for (const [cx, cy, sx, sy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]] as [number, number, number, number][]) {
      g.fillStyle(W.brassDark, 1);
      g.fillRect(sx > 0 ? cx - 4 : cx - 18, sy > 0 ? cy - 4 : cy - 18, 22, 22);
      g.fillStyle(W.brass, 1);
      g.fillRect(sx > 0 ? cx - 2 : cx - 16, sy > 0 ? cy - 2 : cy - 16, 18, 18);
      g.fillStyle(W.wood ?? W.base, 1);
      g.fillRect(sx > 0 ? cx + 6 : cx - 16, sy > 0 ? cy + 6 : cy - 16, 10, 10);
      g.fillStyle(W.rivet, 1).fillRect(sx > 0 ? cx + 2 : cx - 6, sy > 0 ? cy + 2 : cy - 6, 4, 4);
    }
  }

  /** 图标：Shift 键帽（按下会沉、按住下面有进度条；短按那步会自己一按一按）/ 鼠标 + WASD / 剑 / 往上的箭头 */
  private icon(g: Phaser.GameObjects.Graphics, key: string | null, id: string, x: number, y: number, held: boolean, hold: number): void {
    const K = TUTORIAL_UI.key;
    if (key?.includes('SHIFT')) {
      const tap = key.startsWith('TAP');
      const auto = tap && Math.floor(this.t * 2.5) % 2 === 0;
      const down = held || auto;
      const w = 92;
      const hh = 34;
      const sink = down ? 4 : 0;
      g.fillStyle(K.side, 1).fillRect(x, y - hh / 2 + 4, w, hh);
      g.fillStyle(down ? K.down : K.face, 1).fillRect(x, y - hh / 2 + sink, w, hh - 4);
      g.fillStyle(K.light, 1).fillRect(x + 2, y - hh / 2 + sink, w - 4, 2);
      this.keyText.at(x + w / 2, y + sink - 2);
      if (!tap) {
        // 按住：下面一条进度条
        g.fillStyle(0x1a1008, 1).fillRect(x, y + hh / 2 + 8, w, 6);
        g.fillStyle(TUTORIAL_UI.pip.done, 1).fillRect(x + 2, y + hh / 2 + 10, g2((w - 4) * Math.min(1, held ? hold : 0)), 2);
      }
      return;
    }
    if (key) {
      // 鼠标：圆角的身子、中线、左键亮一下；旁边 WASD 四个小键
      const mx = x + 6;
      const my = y - 18;
      g.fillStyle(K.side, 1).fillRect(mx + 2, my, 20, 36).fillRect(mx, my + 2, 24, 32);
      g.fillStyle(K.face, 1).fillRect(mx + 4, my + 2, 16, 32).fillRect(mx + 2, my + 4, 20, 28);
      g.fillStyle(K.side, 1).fillRect(mx + 11, my + 2, 2, 12).fillRect(mx + 2, my + 14, 20, 2);
      if (Math.floor(this.t * 2) % 2 === 0) g.fillStyle(TUTORIAL_UI.pip.done, 1).fillRect(mx + 4, my + 4, 6, 8);
      const kx = x + 40;
      const ky = y - 18;
      const k = (cx: number, cy: number, lit: boolean): void => {
        g.fillStyle(K.side, 1).fillRect(cx, cy + 2, 16, 16);
        g.fillStyle(lit ? K.down : K.face, 1).fillRect(cx, cy, 16, 14);
      };
      const lit = Math.floor(this.t * 3) % 4;
      k(kx + 18, ky, lit === 0);
      k(kx, ky + 20, lit === 1);
      k(kx + 18, ky + 20, lit === 2);
      k(kx + 36, ky + 20, lit === 3);
      return;
    }
    if (id === 'exit') {
      // 往上的箭头（去北门）
      const bob = Math.floor(this.t * 3) % 2 === 0 ? 0 : -4;
      g.fillStyle(TUTORIAL_UI.pip.done, 1);
      for (let i = 0; i < 9; i++) g.fillRect(x + 40 - i * 2, y - 16 + i * 2 + bob, 4 + i * 4, 2);
      g.fillRect(x + 34, y + 2 + bob, 16, 16);
      return;
    }
    // 自动攻击：一把剑，剑身一闪一闪（自己会砍）
    // 斜着举起来的剑（剑尖朝右上），描边 + 剑身两面明暗 + 中间血槽，剑身每隔一会儿从剑格到剑尖扫过一道白光
    const ink = 0x2a1a10;
    const sweep = (this.t * 1.6) % 1.6;
    const cells: [number, number, number][] = [];
    // 剑身：从 (5,10) 往右上 10 格，宽 3 格（亮面、中间、暗面）
    for (let i = 0; i < 10; i++) {
      const bx = 5 + i;
      const by = 10 - i;
      const lit = sweep < 1 && Math.abs(i / 9 - sweep) < 0.15;
      cells.push([bx, by - 1, lit ? 0xffffff : 0xe8ecf2]);
      cells.push([bx, by, lit ? 0xffffff : 0xb8bcc8]);
      cells.push([bx + 1, by, lit ? 0xffffff : 0x8a90a0]);
    }
    cells.push([15, 0, 0xffffff]);
    // 剑格（黄铜，斜着横过去）、握把、圆头
    for (let i = -2; i <= 2; i++) cells.push([3 + i, 10 + i, i === 0 ? TUTORIAL_UI.wood.rivet : TUTORIAL_UI.wood.brass]);
    for (let i = 1; i <= 2; i++) cells.push([3 - i, 11 + i, 0x6a4424]);
    cells.push([0, 14, TUTORIAL_UI.wood.brass]);
    const u = 4;
    const ox = x + 20;
    const oy = y - 30;
    g.fillStyle(ink, 1);
    for (const [cx, cy] of cells) g.fillRect(ox + cx * u - 2, oy + cy * u - 2, u + 4, u + 4);
    for (const [cx, cy, c] of cells) g.fillStyle(c, 1).fillRect(ox + cx * u, oy + cy * u, u, u);
  }

  /** 勾的印章：粗的两段折线，k 倍大小（3 → 2 → 1，盖下去的那一下） */
  private check(g: Phaser.GameObjects.Graphics, cx: number, cy: number, k: number): void {
    const C = TUTORIAL_UI.stamp;
    const s = 4 * k;
    const pts: [number, number][] = [];
    for (let i = 0; i <= 3; i++) pts.push([-3 + i, i]);
    for (let i = 1; i <= 6; i++) pts.push([0 + i, 3 - i]);
    for (const [px, py] of pts) {
      g.fillStyle(C.edge, 1).fillRect(g2(cx + px * s) - 2, g2(cy + py * s) - 2, s + 4, s + 4);
    }
    for (const [px, py] of pts) {
      g.fillStyle(C.color, 1).fillRect(g2(cx + px * s), g2(cy + py * s), s, s);
    }
  }

  destroy(): void {
    if (this.art) for (const o of [this.art.board, this.art.shift, this.art.mouse, ...this.art.keys, this.art.stamp]) o.destroy();
    for (const e of this.edges) e.destroy();
    this.g.destroy();
    this.label.obj.destroy();
    this.keyText.obj.destroy();
  }
}

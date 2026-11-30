import Phaser from 'phaser';
import { HOWTO, type HowToPanelId } from '../data/menu';
import { UI } from '../data/hud';
import { COLORS } from '../data/placeholders';
import { FEEL } from '../data/feel';
import { KNIGHT_DIRS } from '../data/sprites';
import { PxText } from './pixelFont';
import { PixelLayer } from './pixelLayer';
import { displayScale, originOf } from './assets';
import { settings } from './settings';
import { hoverCursor } from './cursor';
import { Flames } from './flames';
import { bootPoints } from './knightBoots';

/** 屏幕像素对齐到美术像素格 */
const g2 = (v: number): number => Math.round(v / 2) * 2;

interface Cell {
  id: HowToPanelId;
  x: number;
  y: number;
  knight: Phaser.GameObjects.Sprite | null;
  /** 现在用的骑士图编号（换姿势 / 朝向时才换图） */
  tex: string;
  flames: Flames;
  /** 这一格的木头人（示意攻击、射击、连斩的目标） */
  dummies: Phaser.GameObjects.Image[];
  /** 这一格的 Shift 键帽（没有 = null） */
  shift: Key | null;
  /** 键帽旁边那行小字（有的格子按时间换字） */
  how: PxText | null;
  /** 这一格所有的东西：翻页时一起藏 / 显示 */
  parts: Phaser.GameObjects.GameObject[];
}

/** 一个键帽（美术图；没图时代码画的浅色方块） */
interface Key {
  img: Phaser.GameObjects.Image | null;
  box: Phaser.GameObjects.Graphics | null;
  label: PxText | null;
  x: number;
  y: number;
}

/**
 * HOW TO PLAY 图解页（2026-11-25 Jacky：「一页图解就够」；2026-11-30 Jacky：「主菜单 how to play 中加入更多的详细操作方式，
 * 并将其中的美术更新到我们的最新版本」）。两页，每页四格会动的小示意，每格一个标题 + 键帽 + 一两个词：
 * - 第 1 页 BASICS：按住 Shift 升档、短按降档、转向、别过热；
 * - 第 2 页 SKILLS：自动攻击（方向圈 = 攻击距离，档位越高圈越大），和升级里三条改造的放法：零档射击、火箭冲刺、过热斩击 / 连锁斩击。
 * 骑士用局内正式的滑行循环（转弯时换缓转 / 急转的图、零档停住用站姿），火从两只靴底冒（knightBoots），脚下画一圈局内那样的方向圈。
 * 动的部分（圈、刀光、射击、烟、火星、爆炸）每帧画进半分辨率图层（完美像素）。
 * 翻页：底下的 ◀ ▶、方向键左右、短按 Shift（菜单那边转过来，nextPage）
 */
export class HowToPage {
  readonly container: Phaser.GameObjects.Container;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly layer: PixelLayer;
  private readonly flameLayer: PixelLayer;
  private readonly cells: Cell[] = [];
  private readonly wasd: Record<string, Key> = {};
  private mouse: Phaser.GameObjects.Image | null = null;
  private readonly pageText: PxText;
  private page = 0;
  private t = 0;

  constructor(private readonly scene: Phaser.Scene, onBack: () => void) {
    const { width, height } = scene.scale;
    const P = HOWTO.panel;
    const parts: Phaser.GameObjects.GameObject[] = [];
    const dim = scene.add.rectangle(0, 0, width, height, 0x07060a, 0.88).setOrigin(0);
    dim.setInteractive();
    parts.push(dim);
    parts.push(new PxText(scene, width / 2, HOWTO.title.y, HOWTO.title.text, { size: HOWTO.title.size, color: UI.accent, origin: [0.5, 0.5], shadow: true }).obj);

    const emitters: Phaser.GameObjects.Particles.ParticleEmitter[] = [];
    HOWTO.pages.forEach((ids) => {
      ids.forEach((id, i) => {
        const x = g2(P.x + (i % 2) * (P.w + P.gapX));
        const y = g2(P.y + Math.floor(i / 2) * (P.h + P.gapY));
        const cp: Phaser.GameObjects.GameObject[] = [];
        // 格子：外面一圈纯黑 + 亮一点的边 + 深色底（实心大一圈的底板，转角不会落在半个美术像素上）
        const frame = scene.add.graphics();
        frame.fillStyle(0x000000, 1).fillRect(x - 4, y - 4, P.w + 8, P.h + 8);
        frame.fillStyle(P.border, 1).fillRect(x - 2, y - 2, P.w + 4, P.h + 4);
        frame.fillStyle(P.fill, 1).fillRect(x, y, P.w, P.h);
        cp.push(frame);
        const spec = HOWTO.cells[id];
        cp.push(new PxText(scene, x + HOWTO.caption.x, y + HOWTO.caption.y, spec.text, { size: HOWTO.caption.size, color: 0xe6e1d8, origin: [0.5, 0.5], shadow: true, capCenter: true }).obj);
        // 升级里的三条改造：左上角摆它的图标，右上角一块小牌子「升级时选」
        if ('icon' in spec && scene.textures.exists(spec.icon)) {
          cp.push(scene.add.image(x + HOWTO.icon.x, y + HOWTO.icon.y, spec.icon).setScale(HOWTO.icon.scale));
        }
        if ('skill' in spec && spec.skill) {
          cp.push(new PxText(scene, x + P.w - 12, y + 12, HOWTO.skillTag, { font: 'body', color: UI.accent, origin: [1, 0.5], edge: true, capCenter: true }).obj);
        }
        const flames = new Flames(scene, 52);
        emitters.push(flames.emitter, flames.behind);
        const cell: Cell = { id, x, y, knight: null, tex: '', flames, dummies: [], shift: null, how: null, parts: cp };
        const tex = this.poseTex(0, 'move');
        if (tex) {
          cell.knight = scene.add.sprite(x + HOWTO.knight.x, y + HOWTO.knight.y, tex).setOrigin(...originOf(tex)).setScale(displayScale(scene, tex));
          this.setKnight(cell, tex);
          cp.push(cell.knight);
        }
        // 键位：要按 Shift 的格子摆一个 Shift 键帽，右边写按法；不按 Shift 的（自动攻击）按法字直接写在键位那里
        if ('how' in spec && spec.how) {
          const kx = x + HOWTO.key.x;
          const ky = y + HOWTO.key.y;
          if (id !== 'attack') cell.shift = this.key(cp, 'ui_tut_key_shift', 'SHIFT', kx, ky);
          cell.how = cell.shift
            ? new PxText(scene, kx + HOWTO.key.howDx, ky, spec.how, { font: 'body', color: 0xd8ccb4, origin: [0, 0.5], edge: true, capCenter: true })
            : new PxText(scene, kx, ky, spec.how, { font: 'body', color: 0xd8ccb4, origin: [0.5, 0.5], edge: true, capCenter: true });
          cp.push(cell.how.obj);
        }
        // 木头人：自动攻击 / 零档射击 / 连锁斩击的目标
        const D = HOWTO.dummy;
        const spots: readonly (readonly [number, number])[] = id === 'attack' ? D.attack : id === 'zero' ? D.zero : id === 'slash' ? D.slash : [];
        for (const [dx, dy] of spots) {
          if (!scene.textures.exists(D.id)) break;
          const im = scene.add.image(x + HOWTO.knight.x + dx, y + HOWTO.knight.y + dy, D.id).setOrigin(...originOf(D.id)).setScale(displayScale(scene, D.id) * D.scale);
          cell.dummies.push(im);
          cp.push(im);
        }
        parts.push(...cp);
        this.cells.push(cell);
      });
    });

    // 转向那一格：鼠标在左，WASD 倒 T 字在右
    const steer = this.cells.find((c) => c.id === 'steer')!;
    const kx = steer.x + HOWTO.key.x;
    // WASD 有两排，往下挪一点，不顶到标题
    const ky = steer.y + HOWTO.key.y + HOWTO.cells.steer.keyDy;
    if (scene.textures.exists('ui_tut_mouse')) {
      this.mouse = scene.add.image(g2(kx - HOWTO.key.mouseDx), ky, 'ui_tut_mouse', 0).setScale(displayScale(scene, 'ui_tut_mouse'));
      steer.parts.push(this.mouse);
      parts.push(this.mouse);
    }
    const kw = 32;
    const kh = 42;
    const wx = g2(kx + HOWTO.key.wasdDx);
    this.wasd.w = this.key(steer.parts, 'ui_tut_key_w', 'W', wx, g2(ky - kh / 2));
    this.wasd.a = this.key(steer.parts, 'ui_tut_key_a', 'A', wx - kw, g2(ky + kh / 2));
    this.wasd.s = this.key(steer.parts, 'ui_tut_key_s', 'S', wx, g2(ky + kh / 2));
    this.wasd.d = this.key(steer.parts, 'ui_tut_key_d', 'D', wx + kw, g2(ky + kh / 2));
    for (const k of Object.values(this.wasd)) {
      if (k.img) parts.push(k.img);
      if (k.box) parts.push(k.box);
      if (k.label) parts.push(k.label.obj);
    }
    // steer.how 是在 WASD 之前建的；WASD 键帽后加进 parts，显示顺序没关系

    // 翻页：◀ 1 / 2 ▶（点箭头、方向键左右、短按 Shift）
    const N = HOWTO.nav;
    this.pageText = new PxText(scene, width / 2, N.y, '', { size: 2, color: UI.text, origin: [0.5, 0.5], shadow: true, capCenter: true });
    parts.push(this.pageText.obj);
    const arrow = (dir: -1 | 1): void => {
      const ax = width / 2 + dir * N.gap;
      const t = new PxText(scene, ax, N.y, dir < 0 ? '<' : '>', { size: 3, color: UI.accent, origin: [0.5, 0.5], shadow: true, capCenter: true });
      const hit = scene.add.rectangle(ax - 30, N.y - 26, 60, 52, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
      hit.on('pointerdown', () => this.turn(dir));
      parts.push(t.obj, hit);
    };
    arrow(-1);
    arrow(1);

    const back = new PxText(scene, width / 2, HOWTO.back.y, HOWTO.back.text, { size: 3, color: UI.accent, origin: [0.5, 0.5], shadow: true });
    const bb = back.obj.getBounds();
    const hit = scene.add.rectangle(bb.x - 20, bb.y - 8, bb.width + 40, bb.height + 16, 0xffffff, 0.001).setOrigin(0).setInteractive({ cursor: hoverCursor() });
    hit.on('pointerdown', onBack);
    parts.push(back.obj, hit);
    this.g = scene.add.graphics();
    this.container = scene.add.container(0, 0, parts).setDepth(50);
    this.layer = new PixelLayer(scene, this.g, 51);
    // 脚跟火星：和局内同一个粒子（叠加发光，按美术像素画）
    this.flameLayer = new PixelLayer(scene, emitters, 52).setBlendMode(Phaser.BlendModes.ADD);
    this.showPage(0);
  }

  /** 翻页：dir = 1 下一页，-1 上一页（到头了绕回去） */
  turn(dir: number): void {
    const n = HOWTO.pages.length;
    this.showPage((this.page + dir + n) % n);
  }

  /** 菜单里短按 Shift：翻到下一页 */
  nextPage(): void {
    this.turn(1);
  }

  private showPage(p: number): void {
    this.page = p;
    this.t = 0;
    const ids = HOWTO.pages[p];
    for (const c of this.cells) {
      const on = (ids as readonly string[]).includes(c.id);
      for (const o of c.parts) (o as unknown as Phaser.GameObjects.Components.Visible).setVisible(on);
      if (!on) {
        c.flames.emitter.killAll();
        c.flames.behind.killAll();
      }
    }
    this.pageText.set(`${HOWTO.pageNames[p]}  ${p + 1} / ${HOWTO.pages.length}`);
  }

  update(dt: number): void {
    this.t += dt;
    const g = this.g;
    g.clear();
    for (const c of this.cells) {
      if (!(HOWTO.pages[this.page] as readonly string[]).includes(c.id)) continue;
      this.updateCell(c, dt);
    }
    this.layer.render();
    this.flameLayer.render();
  }

  destroy(): void {
    this.container.destroy();
    this.g.destroy();
    this.layer.destroy();
    this.flameLayer.destroy();
    for (const c of this.cells) {
      c.flames.emitter.destroy();
      c.flames.behind.destroy();
    }
  }

  // ———————————————————————— 每一格怎么动 ————————————————————————

  private updateCell(c: Cell, dt: number): void {
    const H = HOWTO;
    const t = this.t;
    const g = this.g;
    const kx = c.x + H.knight.x;
    const ky = c.y + H.knight.y;
    // 每格的默认：朝东、1 档滑行、Shift 没按
    let dir = 0;
    let gear = 1;
    let pose: 'move' | 'stand' | 'bankR' | 'driftR' = 'move';
    let hold = 0;
    let locked = false;
    let flamesOn = true;
    let ring: { gear: number; alpha?: number } | null = { gear: 1 };
    let kxNow = kx;
    let kyNow = ky;
    if (c.id === 'gearUp') {
      // 每 stepSec 一档，1 → 5 档；键帽一直按着，按住的进度条跟着走
      const step = Math.floor(t / H.cells.gearUp.stepSec) % 6;
      gear = Math.min(5, step + 1);
      hold = step < 5 ? (t % H.cells.gearUp.stepSec) / H.cells.gearUp.stepSec : 0;
      this.press(c.shift, step < 5);
      if (step < 5) {
        const bx = g2(c.x + H.key.x - 36);
        const by = g2(c.y + H.key.y + 26);
        g.fillStyle(0x000000, 1).fillRect(bx - 2, by - 2, 76, 8);
        g.fillStyle(UI.accent, 1).fillRect(bx, by, g2(72 * hold), 4);
      }
      ring = { gear };
    } else if (c.id === 'gearDown') {
      // 每 stepSec 短按一下，降一档，背后喷一团灰烟，圈收一下
      const step = Math.floor(t / H.cells.gearDown.stepSec) % 5;
      const ph = (t % H.cells.gearDown.stepSec) / H.cells.gearDown.stepSec;
      gear = 5 - step;
      this.press(c.shift, ph < 0.15);
      if (step > 0 && ph < 0.6) {
        const k = Math.floor(ph / 0.2);
        for (let i = 0; i < 3; i++) {
          const r = g2(6 + k * 4 + i * 2);
          g.fillStyle(k < 2 ? 0x9a948a : 0x6f6a66, 1).fillCircle(g2(kx - 30 - i * 12 - k * 6), g2(ky - 8 - i * 6 - k * 6), r);
        }
      }
      ring = { gear, alpha: step > 0 && ph < 0.25 ? 0.25 : undefined };
    } else if (c.id === 'steer') {
      // 骑士一圈圈转：刚转过来那一下换缓转倾身的图；鼠标一动一动、WASD 里对应的键亮；圈上的表针指着去的方向
      const n = KNIGHT_DIRS.names.length;
      const step = Math.floor(t / H.cells.steer.stepSec);
      dir = step % n;
      pose = t % H.cells.steer.stepSec < H.cells.steer.bankSec ? 'bankR' : 'move';
      this.mouse?.setFrame(Math.floor(t * 4) % 2);
      const name = KNIGHT_DIRS.names[dir];
      this.press(this.wasd.w, name.includes('north'));
      this.press(this.wasd.s, name.includes('south'));
      this.press(this.wasd.d, name.includes('east'));
      this.press(this.wasd.a, name.includes('west'));
      ring = { gear: 2 };
    } else if (c.id === 'heat') {
      // 4 档跑着，热量涨：背包冒蒸汽、越来越多，快满时崩火星、骑士一闪一闪；然后炸开一圈，熄火冒灰烟
      const T = H.cells.heat;
      const loop = T.heatSec + T.blinkSec + T.boomSec;
      const p = t % loop;
      locked = p >= T.heatSec + T.blinkSec;
      gear = locked ? 1 : 4;
      const packX = kx - 10;
      const packY = ky - 46;
      if (!locked) {
        const heat = Math.min(1, p / T.heatSec);
        const puffs = 1 + Math.floor(heat * 4);
        for (let i = 0; i < puffs; i++) {
          const ph = (t * 1.4 + i / puffs) % 1;
          g.fillStyle(ph < 0.5 ? 0xd8d0c4 : 0x9a948a, 1).fillCircle(g2(packX - 4 + Math.sin(i * 2.3 + t * 3) * 6), g2(packY - ph * 40), g2(4 + ph * 8));
        }
        if (p > T.heatSec * 0.6) {
          for (let i = 0; i < 6; i++) {
            const ph = (t * 2.2 + i / 6) % 1;
            const a = -Math.PI / 2 + (i - 2.5) * 0.45;
            g.fillStyle(ph < 0.5 ? 0xffe08a : COLORS.heat1, 1).fillRect(g2(packX + Math.cos(a) * ph * 34), g2(packY + Math.sin(a) * ph * 34), 4, 4);
          }
        }
        this.heatBar(kx, ky, heat);
      } else {
        const u = (p - T.heatSec - T.blinkSec) / T.boomSec;
        const w = u < 0.4 ? 6 : u < 0.7 ? 4 : 2;
        g.lineStyle(w, COLORS.heat1, 1).strokeCircle(g2(kx), g2(ky - 30), g2(30 + u * 80));
        if (u < 0.3) g.lineStyle(w, 0xffffff, 1).strokeCircle(g2(kx), g2(ky - 30), g2(20 + u * 60));
      }
      const blink = p >= T.heatSec && p < T.heatSec + T.blinkSec && Math.floor(p * 16) % 2 === 0;
      const boomFlash = locked && p < T.heatSec + T.blinkSec + 0.08;
      this.flash(c.knight, (blink || boomFlash) && settings().flashes);
      ring = null;
    } else if (c.id === 'attack') {
      // 自动攻击：圈 = 攻击距离。档位一档档往上，圈变大，够到哪个木头人就砍哪个
      const A = H.cells.attack;
      const step = Math.floor(t / A.stepSec) % 6;
      gear = Math.min(5, step + 1);
      const R = H.ring.r0 + H.ring.perGear * gear;
      ring = { gear };
      c.dummies.forEach((d, i) => {
        const [dx, dy] = H.dummy.attack[i];
        const inRange = Math.hypot(dx, dy * 1.4) <= R;
        const swing = (t * A.swingsPerSec + i * 0.37) % 1;
        const hit = inRange && swing < 0.25;
        this.dummyHit(d, hit);
        if (hit) this.slashArc(kx, ky - 18, Math.atan2(dy - 10, dx), 46, swing / 0.25);
      });
    } else if (c.id === 'zero') {
      // 零档射击：1 档滑着 → 短按 Shift 进 0 档 → 停稳、圈撑开蓄力 → 朝四周开火 → 回 1 档
      const Z = H.cells.zero;
      const loop = Z.glideSec + Z.stopSec + Z.chargeSec + Z.fireSec;
      const p = t % loop;
      const tap = p >= Z.glideSec - 0.12 && p < Z.glideSec;
      this.press(c.shift, tap);
      if (p < Z.glideSec) {
        gear = 1;
        ring = { gear: 1 };
      } else {
        gear = 0;
        pose = p < Z.glideSec + Z.stopSec * 0.6 ? 'move' : 'stand';
        flamesOn = p < Z.glideSec + Z.stopSec * 0.6;
        const q = p - Z.glideSec - Z.stopSec;
        // 蓄力：圈一点点撑大、发亮；开火：每 0.1 秒挑一个木头人打一发（光束 + 命中火球），木头人闪白
        const charge = Phaser.Math.Clamp(q / Z.chargeSec, 0, 1);
        ring = { gear: q < 0 ? 1 : 1 + charge * 3, alpha: q < 0 ? undefined : 0.5 + charge * 0.4 };
        const firing = q >= Z.chargeSec;
        const shot = firing ? Math.floor((q - Z.chargeSec) / 0.1) : -1;
        c.dummies.forEach((d, i) => {
          const mine = firing && shot % c.dummies.length === i && (q - Z.chargeSec) % 0.1 < 0.06;
          this.dummyHit(d, mine);
          if (mine) this.beam(kx, ky - 30, d.x, d.y - 16);
        });
      }
    } else if (c.id === 'rocket') {
      // 火箭冲刺：4 档跑着热量涨到警戒线（表变红）→ 按住 Shift → 像导弹一样冲出去 → 就地爆炸 → 回原地
      const R = H.cells.rocket;
      const loop = R.heatSec + R.holdSec + R.dashSec + R.boomSec + R.restSec;
      const p = t % loop;
      gear = 4;
      if (p < R.heatSec + R.holdSec) {
        const heat = 0.45 + 0.55 * Math.min(1, p / R.heatSec);
        this.heatBar(kx, ky, heat);
        hold = p >= R.heatSec ? (p - R.heatSec) / R.holdSec : 0;
        this.press(c.shift, p >= R.heatSec);
      } else if (p < R.heatSec + R.holdSec + R.dashSec) {
        const u = (p - R.heatSec - R.holdSec) / R.dashSec;
        kxNow = kx + u * R.dashPx;
        gear = 5;
        // 身后一股长长的火
        for (let i = 0; i < 8; i++) {
          const fx = kxNow - 20 - i * 14;
          g.fillStyle(i < 2 ? 0xffffff : i < 4 ? 0xffe08a : i < 6 ? 0xffb040 : 0xf0601e, 1).fillRect(g2(fx), g2(ky - 14 - (i % 2) * 2), g2(14), g2(6 - i * 0.5));
        }
        this.press(c.shift, false);
      } else if (p < R.heatSec + R.holdSec + R.dashSec + R.boomSec) {
        const u = (p - R.heatSec - R.holdSec - R.dashSec) / R.boomSec;
        kxNow = kx + R.dashPx;
        locked = true;
        gear = 1;
        const w = u < 0.4 ? 6 : u < 0.7 ? 4 : 2;
        g.lineStyle(w, COLORS.heat1, 1).strokeCircle(g2(kxNow), g2(ky - 30), g2(20 + u * 56));
        if (u < 0.35) g.fillStyle(0xffe08a, 1).fillCircle(g2(kxNow), g2(ky - 30), g2(28 * (1 - u)));
      } else {
        // 歇一下，回到原地
        gear = 1;
        locked = true;
        flamesOn = false;
        c.knight?.setVisible(false);
      }
      if (p < R.heatSec + R.holdSec + R.dashSec + R.boomSec) c.knight?.setVisible(true);
      ring = null;
    } else if (c.id === 'slash') {
      // 过热斩击：前半段 = 每次升档身边转一圈斩；后半段 = 前面有怪时按住 Shift，一只只跳过去砍（连锁斩击），最后再转一圈
      const S = H.cells.slash;
      const half = S.spinSec;
      const loop = half + S.chainSec;
      const p = t % loop;
      const D = H.dummy.slash;
      if (p < half) {
        c.how?.set(S.howSpin);
        c.dummies.forEach((d) => d.setVisible(false));
        const press = p >= S.spinAt && p < S.spinAt + 0.35;
        this.press(c.shift, press);
        gear = p >= S.spinAt + 0.35 ? 3 : 2;
        const u = (p - S.spinAt - 0.35) / 0.3;
        if (u >= 0 && u < 1) this.spin(kx, ky - 18, 62, u);
        ring = { gear };
      } else {
        c.how?.set(S.howChain);
        const q = p - half;
        c.dummies.forEach((d) => d.setVisible(true));
        this.press(c.shift, q >= S.holdAt && q < S.holdAt + 0.2);
        gear = 3;
        ring = q < S.holdAt + 0.2 ? { gear: 3 } : null;
        // 前面一片扇形指示区（局内那样的点线）
        if (q < S.holdAt + 0.2) this.zone(kx, ky);
        const hopStart = S.holdAt + 0.2;
        const hop = Math.floor((q - hopStart) / S.hopSec);
        if (q >= hopStart && hop < D.length) {
          const [dx, dy] = D[hop];
          const [px, py] = hop > 0 ? D[hop - 1] : [0, 0];
          const u = ((q - hopStart) % S.hopSec) / S.hopSec;
          kxNow = kx + px + (dx - 18 - px) * Math.min(1, u * 2);
          kyNow = ky + py + (dy - py) * Math.min(1, u * 2);
          g.lineStyle(4, 0xffe08a, 1).lineBetween(g2(kx + px), g2(ky + py - 18), g2(kxNow), g2(kyNow - 18));
          c.dummies.forEach((d, i) => this.dummyHit(d, i === hop && u > 0.4));
          pose = 'driftR';
        } else if (q >= hopStart) {
          const [lx, ly] = D[D.length - 1];
          kxNow = kx + lx - 18;
          kyNow = ky + ly;
          const u = (q - hopStart - D.length * S.hopSec) / 0.35;
          if (u < 1) this.spin(kxNow, kyNow - 18, 70, u);
          c.dummies.forEach((d) => this.dummyHit(d, u < 0.3));
        } else {
          c.dummies.forEach((d) => this.dummyHit(d, false));
        }
      }
    }

    // 骑士：位置、姿势、播放倍率；火从两只靴底冒
    const k = c.knight;
    if (k) {
      k.setPosition(g2(kxNow), g2(kyNow));
      const tex = this.poseTex(dir, pose);
      this.setKnight(c, tex);
      const MR = KNIGHT_DIRS.poses.move.rate;
      k.anims.timeScale = MR[Math.min(MR.length - 1, Math.max(0, gear - 1))] ?? 1;
      if (c.id !== 'heat') this.flash(k, false);
    }
    const heading = (dir / KNIGHT_DIRS.names.length) * Math.PI * 2;
    if (k && flamesOn && k.visible) {
      c.flames.update(dt, kxNow, kyNow, heading, Math.max(1, Math.round(gear)), locked, hold, bootPoints(k, heading, FEEL.flame.bootSplit));
    } else {
      c.flames.update(dt, kxNow, kyNow, heading, 1, true, 0);
    }
    if (ring) this.ring(kxNow, kyNow, heading, ring.gear, ring.alpha);
  }

  // ———————————————————————— 画的小零件 ————————————————————————

  /** 骑士脚下的方向圈（局内 UI.steerRing 的缩小版）：大小跟档位走，表针指着去的方向 */
  private ring(x: number, y: number, heading: number, gear: number, alpha?: number): void {
    const R = HOWTO.ring;
    const g = this.g;
    const r = R.r0 + R.perGear * Math.max(0, gear);
    const a = alpha ?? R.alpha;
    const n = Math.max(24, Math.round((Math.PI * 2 * r) / 6));
    for (let i = 0; i < n; i++) {
      const t = (i / n) * Math.PI * 2;
      const near = Math.abs(Phaser.Math.Angle.Wrap(t - heading)) < 0.7;
      g.fillStyle(near ? 0xffb040 : UI.steerRing.ringColor, near ? Math.min(1, a + 0.4) : a);
      g.fillRect(g2(x + Math.cos(t) * r), g2(y + Math.sin(t) * r * R.squash), 2, 2);
    }
    // 表针：一个小三角
    const u = Math.cos(heading);
    const v = Math.sin(heading);
    const bx = x + u * r;
    const by = y + v * r * R.squash;
    g.fillStyle(0xffb040, 1).fillTriangle(bx - v * 6, by + u * 6, bx + v * 6, by - u * 6, bx + u * 14, by + v * 14);
  }

  /** 背包上方一根小热量表：黄 → 橙 → 红，快满时红色一闪一闪 */
  private heatBar(kx: number, ky: number, heat: number): void {
    const g = this.g;
    const x = g2(kx - 30);
    const y = g2(ky - 128);
    g.fillStyle(0x000000, 1).fillRect(x - 2, y - 2, 64, 10);
    const warn = heat >= 0.85;
    const c = heat < 0.5 ? COLORS.heat0 : heat < 0.85 ? COLORS.heat1 : Math.floor(this.t * 10) % 2 ? COLORS.heat2 : 0xffffff;
    g.fillStyle(c, 1).fillRect(x, y, g2(60 * heat), 6);
    if (warn) g.fillStyle(COLORS.heat2, 1).fillRect(x + 60, y - 2, 4, 10);
  }

  /** 一道弧形刀光（u：0 刚出 → 1 消失） */
  private slashArc(x: number, y: number, ang: number, r: number, u: number): void {
    const g = this.g;
    const span = 1.4;
    const steps = 9;
    for (let i = 0; i <= steps; i++) {
      const a = ang - span / 2 + (span * i) / steps;
      const w = g2(6 * (1 - u) * (1 - Math.abs(i / steps - 0.5) * 1.4) + 2);
      g.fillStyle(u < 0.4 ? 0xffffff : 0xffe08a, 1).fillRect(g2(x + Math.cos(a) * r), g2(y + Math.sin(a) * r * 0.8), w, w);
    }
  }

  /** 一圈 360° 斩（u：0 → 1 扫完一圈） */
  private spin(x: number, y: number, r: number, u: number): void {
    const g = this.g;
    const n = 28;
    const head = u * n;
    for (let i = 0; i < n; i++) {
      if (i > head) break;
      const a = (i / n) * Math.PI * 2;
      const fresh = head - i < 6;
      g.fillStyle(fresh ? 0xffffff : 0xffb040, fresh ? 1 : 0.7).fillRect(g2(x + Math.cos(a) * r), g2(y + Math.sin(a) * r * 0.75), 4, 4);
    }
  }

  /** 零档的一发：枪口到目标一道亮光 + 命中一团小火 */
  private beam(x0: number, y0: number, x1: number, y1: number): void {
    const g = this.g;
    g.lineStyle(4, 0xffb040, 1).lineBetween(g2(x0), g2(y0), g2(x1), g2(y1));
    g.lineStyle(2, 0xffffff, 1).lineBetween(g2(x0), g2(y0), g2(x1), g2(y1));
    g.fillStyle(0xffffff, 1).fillCircle(g2(x1), g2(y1), 6);
    g.fillStyle(0xffb040, 1).fillCircle(g2(x1), g2(y1), 4);
  }

  /** 连锁斩击的指示区：前面一片扇形点线 */
  private zone(x: number, y: number): void {
    const g = this.g;
    const Z = HOWTO.cells.slash;
    g.fillStyle(0xe6e1d8, 0.6);
    for (let r = 40; r <= Z.zoneR; r += 20) {
      for (let a = -Z.zoneHalf; a <= Z.zoneHalf + 1e-6; a += 0.14) {
        g.fillRect(g2(x + Math.cos(a) * r), g2(y - 10 + Math.sin(a) * r * 0.8), 2, 2);
      }
    }
  }

  /** 木头人被打中：换挨打那张图（没有就闪白） */
  private dummyHit(d: Phaser.GameObjects.Image, hit: boolean): void {
    const H = HOWTO.dummy;
    const want = hit && this.scene.textures.exists(H.hitId) ? H.hitId : H.id;
    if (d.texture.key !== want) d.setTexture(want);
    if (hit && want === H.id && settings().flashes) d.setTintFill(0xffffff);
    else d.clearTint();
  }

  private flash(k: Phaser.GameObjects.Sprite | null, on: boolean): void {
    if (!k) return;
    if (on) k.setTintFill(0xffffff);
    else k.clearTint();
  }

  /** 局内同一套图：滑行循环（move）、零档站姿（stand）、缓转 / 急转（右手边）；没有就往下找 */
  private poseTex(dir: number, pose: 'move' | 'stand' | 'bankR' | 'driftR'): string {
    const P = KNIGHT_DIRS.poses;
    const name = KNIGHT_DIRS.names[dir];
    const first = pose === 'stand' ? P.move.stand : pose === 'bankR' ? P.bank.r : pose === 'driftR' ? P.drift.r : P.move.prefix;
    for (const pre of [first, P.move.prefix, P.skate, ...KNIGHT_DIRS.prefixes]) if (this.scene.textures.exists(pre + name)) return pre + name;
    return '';
  }

  private setKnight(c: Cell, tex: string): void {
    if (!c.knight || !tex || c.tex === tex) return;
    c.tex = tex;
    c.knight.setTexture(tex).setOrigin(...originOf(tex)).setScale(displayScale(this.scene, tex));
    if (this.scene.anims.exists(`${tex}:loop`)) c.knight.play(`${tex}:loop`, true);
    else c.knight.anims.stop();
  }

  /** 一个键帽：有美术图用图（第 0 帧平时、第 1 帧按下），没有就代码画 */
  private key(parts: Phaser.GameObjects.GameObject[], id: string, text: string, x: number, y: number): Key {
    if (this.scene.textures.exists(id)) {
      const img = this.scene.add.image(x, y, id, 0).setScale(displayScale(this.scene, id));
      parts.push(img);
      return { img, box: null, label: null, x, y };
    }
    const box = this.scene.add.graphics();
    const label = new PxText(this.scene, x, y, text, { font: 'body', color: 0x1a1420, origin: [0.5, 0.5] });
    parts.push(box, label.obj);
    const k = { img: null, box, label, x, y };
    this.press(k, false);
    return k;
  }

  private press(k: Key | null | undefined, down: boolean): void {
    if (!k) return;
    if (k.img) {
      k.img.setFrame(down ? 1 : 0);
      return;
    }
    const w = g2((k.label?.width ?? 20) + 20);
    const h = 30;
    const sink = down ? 4 : 0;
    k.box!.clear();
    k.box!.fillStyle(0x4a4450, 1).fillRect(g2(k.x - w / 2), g2(k.y - h / 2) + 4, w, h);
    k.box!.fillStyle(down ? 0xf3d9a4 : 0xe6e1d8, 1).fillRect(g2(k.x - w / 2), g2(k.y - h / 2) + sink, w, h - 2);
    k.label?.at(k.x, k.y + sink - 2);
  }
}

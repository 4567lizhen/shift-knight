import Phaser from 'phaser';
import { MK2 } from '../../data/mk2';
import { PIXEL } from '../../data/pixel';
import { cursorModeNow } from '../cursor';
import { LiquidFill } from '../liquidFill';
import { PxText } from '../pixelFont';
import { Tooltip } from '../tooltip';

/** BOSS 告诉血条的：哪一阶段、两只脚各还剩几成、护甲还剩几块（正在打的那块还剩几成）、内核还剩几成 */
export interface Mk2BarState {
  form: 'walker' | 'cockpit' | 'core';
  feet: [number, number];
  plates: number;
  plateFrac: number;
  core: number;
}

/**
 * MK II 专属血条（2026-11-28 Jacky：「可以，出正式图」，样图 review/美术样张/锻造室/样图_MKII_血条.png）。画在 HUD 场景里，底部正中。
 * 三种状态各一张框（PixelLab，tools/art/px_mk2_bar.py）：
 *   双足：窗中间一个铜箍分成左右两截，左脚、右脚各一截橙色铁水；
 *   驾驶舱：窗里四块护甲片、三个铜箍隔开，从右往左碎（正在打的那块掉过一半就换成裂的，碎了换成碎的）；
 *   内核：一整条毒绿液，框烧红。
 * 液体是 LiquidFill（同左上角血条、巨蛇血条），夹在框（空管子）和前景（窗里暗底抠掉）之间。顶上一块黄铜铭牌，MK II 用像素字体写。
 * 鼠标放开的时候（暂停、菜单）停在只有图案的地方冒名字（左脚、右脚、护甲片、内核）；游戏进行中鼠标在管方向，不冒。
 * 坐标都是美术像素（乘 PIXEL.scale 才是屏幕像素）。
 */
export class Mk2Bar {
  private form: Mk2BarState['form'] | null = null;
  private back: Phaser.GameObjects.Image | null = null;
  private front: Phaser.GameObjects.Image | null = null;
  private readonly clamps: Phaser.GameObjects.Image[] = [];
  private readonly plates: Phaser.GameObjects.Image[] = [];
  private readonly name: Phaser.GameObjects.Image;
  private readonly label: PxText;
  private readonly g: Phaser.GameObjects.Graphics;
  private liquids: LiquidFill[] = [];
  private readonly tip: Tooltip;
  private dead = false;
  /** 这一帧能停的地方：矩形（美术像素）和名字 */
  private spots: { x: number; y: number; w: number; h: number; label: string }[] = [];

  constructor(readonly scene: Phaser.Scene) {
    const s = PIXEL.scale;
    this.g = scene.add.graphics().setDepth(0);
    this.name = scene.add.image(0, 0, 'mk2_bar_name').setOrigin(0).setScale(s).setDepth(2);
    this.label = new PxText(scene, 0, 0, MK2.name, { color: MK2.bar.nameColor, origin: [0.5, 0.5], capCenter: true });
    this.label.obj.setDepth(3);
    // 名牌要压在暂停面板（200）上面：暂停时血条大半被面板挡住，露出来的那截停上去也得看得到
    this.tip = new Tooltip(scene, 250);
    scene.events.once('shutdown', () => {
      this.dead = true;
    });
  }

  get alive(): boolean {
    return !this.dead;
  }

  /** st = null：收起来 */
  update(dt: number, st: Mk2BarState | null): void {
    if (this.dead) return;
    const B = MK2.bar;
    const s = PIXEL.scale;
    const show = st !== null;
    this.g.setVisible(show);
    this.name.setVisible(show);
    this.label.obj.setVisible(show);
    if (!show) {
      this.back?.setVisible(false);
      this.front?.setVisible(false);
      for (const o of [...this.clamps, ...this.plates]) o.setVisible(false);
      this.tip.hide();
      return;
    }
    if (st.form !== this.form) this.build(st.form);
    const fw = this.back!.width;
    const fh = this.back!.height;
    const fx = Math.round(this.scene.scale.width / s / 2 - fw / 2);
    const fy = Math.round(this.scene.scale.height / s - B.bottom - fh);
    this.back!.setVisible(true).setPosition(fx * s, fy * s);
    this.front?.setVisible(true).setPosition(fx * s, fy * s);
    const [wx, wy, ww, wh] = B.window[st.form];
    const ly = fy + wy + B.liquidInset;
    const lh = wh - 2 * B.liquidInset;
    this.g.clear();
    this.spots = [];
    if (st.form === 'walker') {
      // 左右两截：铜箍在窗正中
      const cx = fx + wx + ww / 2;
      const half = Math.ceil(B.clampW / 2);
      const lw = Math.round(cx - half - (fx + wx));
      this.liquids[0].place(fx + wx, ly, lw, lh);
      this.liquids[1].place(Math.round(cx + half), ly, lw, lh);
      for (let i = 0; i < 2; i++) {
        this.liquids[i].update(dt, st.feet[i]);
        this.liquids[i].draw(this.g);
      }
      this.clamps[0].setVisible(true).setPosition(Math.round(cx - B.clampW / 2) * s, (fy + B.clampTop) * s);
      this.spots.push({ x: fx, y: fy, w: fw / 2, h: fh, label: 'LEFT FOOT' }, { x: fx + fw / 2, y: fy, w: fw / 2, h: fh, label: 'RIGHT FOOT' });
    } else if (st.form === 'cockpit') {
      // 四块护甲片：从右往左碎；正在打的那块（最右边还在的）掉过一半换成裂的
      for (let i = 0; i < 4; i++) {
        const c = fx + wx + (ww * (2 * i + 1)) / 8;
        const frame = i < st.plates - 1 ? 0 : i === st.plates - 1 ? (st.plateFrac < B.plateCrackAt ? 1 : 0) : 2;
        this.plates[i].setVisible(true).setFrame(frame).setPosition(Math.round(c - B.plateW / 2) * s, (fy + wy) * s);
        this.spots.push({ x: Math.round(c - ww / 8), y: fy + wy, w: Math.round(ww / 4), h: wh, label: i < st.plates ? 'ARMOR PLATE' : 'BROKEN PLATE' });
      }
      for (let i = 1; i < 4; i++) {
        const c = fx + wx + (ww * i) / 4;
        this.clamps[i - 1].setVisible(true).setPosition(Math.round(c - B.clampW / 2) * s, (fy + B.clampTop) * s);
      }
    } else {
      this.liquids[0].place(fx + wx, ly, ww, lh);
      this.liquids[0].update(dt, st.core);
      this.liquids[0].draw(this.g);
      this.spots.push({ x: fx, y: fy, w: fw, h: fh, label: 'REACTOR CORE' });
    }
    // 铭牌：挂在框顶正中，压住框顶几格
    const nw = this.name.width;
    const nh = this.name.height;
    const nx = Math.round(fx + fw / 2 - nw / 2);
    const ny = fy - nh + B.nameOverlap;
    this.name.setPosition(nx * s, ny * s);
    this.label.at((nx + nw / 2) * s, (ny + B.nameTextY) * s);
    this.hover();
  }

  /** 换状态：换框、前景、铜箍、护甲片、液体 */
  private build(form: Mk2BarState['form']): void {
    const s = PIXEL.scale;
    const B = MK2.bar;
    this.form = form;
    this.back?.destroy();
    this.front?.destroy();
    for (const o of [...this.clamps, ...this.plates]) o.destroy();
    this.clamps.length = 0;
    this.plates.length = 0;
    this.back = this.scene.add.image(0, 0, `mk2_bar_${form}`).setOrigin(0).setScale(s).setDepth(-1);
    const fk = `mk2_bar_${form}_front`;
    this.front = this.scene.textures.exists(fk) ? this.scene.add.image(0, 0, fk).setOrigin(0).setScale(s).setDepth(1) : null;
    const nClamp = form === 'walker' ? 1 : form === 'cockpit' ? 3 : 0;
    for (let i = 0; i < nClamp; i++) this.clamps.push(this.scene.add.image(0, 0, 'mk2_bar_clamp').setOrigin(0).setScale(s).setDepth(1.5));
    if (form === 'cockpit') for (let i = 0; i < 4; i++) this.plates.push(this.scene.add.image(0, 0, 'mk2_bar_plate', 0).setOrigin(0).setScale(s).setDepth(0.5));
    this.liquids = form === 'walker' ? [new LiquidFill(B.molten), new LiquidFill(B.molten)] : form === 'core' ? [new LiquidFill(B.core)] : [];
  }

  /** 鼠标放开的时候（暂停、菜单）停在只有图案的地方冒名字 */
  private hover(): void {
    if (cursorModeNow() !== 'menu') {
      this.tip.hide();
      return;
    }
    const s = PIXEL.scale;
    const p = this.scene.input.activePointer;
    const px = p.x / s;
    const py = p.y / s;
    const hit = this.spots.find((r) => px >= r.x && px < r.x + r.w && py >= r.y && py < r.y + r.h);
    if (hit) this.tip.show(hit.label, hit.x + hit.w / 2, hit.y);
    else this.tip.hide();
  }

  destroy(): void {
    this.dead = true;
    this.back?.destroy();
    this.front?.destroy();
    for (const o of [...this.clamps, ...this.plates]) o.destroy();
    this.name.destroy();
    this.label.obj.destroy();
    this.g.destroy();
    this.tip.obj.destroy();
  }
}

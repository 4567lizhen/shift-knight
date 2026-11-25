import Phaser from 'phaser';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { arcFrame, chargeHeight, digitFrame, gearBars, litSegments } from '../rules/gauge';
import { ART } from './assets';
import { PxText } from './pixelFont';

export interface GaugeState {
  gear: number;
  maxGear: number;
  /** 热量 0–1 */
  heatFrac: number;
  /** 快过热（该闪了） */
  warn: boolean;
  /** 过热锁档中 */
  locked: boolean;
  /** 按住 Shift 蓄力的进度 0–1 */
  hold: number;
}

type Rect = [number, number, number, number];

/**
 * 左下角的「档位 + 热量」表（UI.gauge；规则在 rules/gauge.ts）。
 * 左边一只圆表：一圈分段灯是热量，表心的大数字是档位；右边一排直线排开的档位格子：几档亮几格，
 * 按住 Shift 时下一格从下往上涨，换挡成功那一格亮起来；还没解锁的档位是封死的；过热时格子全灭、卡扣扣住、数字锁死。
 * （第一版右边是汽车的 H 型换挡槽，Jacky 2026-11-25 否了：不直观。）
 * 有美术的整套图（hud_px_gauge 开头）就用图，各零件摆在哪从 manifest 读；图还没到时用代码按同样的布局画一个占位的。
 * 所有东西都落在美术像素格上（1 美术像素 = PIXEL.scale 个屏幕像素），不缩放、不旋转。
 */
export class ShiftGauge {
  private readonly useArt: boolean;
  private readonly x0: number;
  private readonly y0: number;
  /** 5 个格子里能亮的那块矩形（美术像素，相对底板左上角） */
  private readonly bars: Rect[];
  private shownGear = 1;
  private rollFrom = 1;
  private rollT = 0;
  private clock = 0;
  private wasLocked = false;

  // 用图时
  private arcImg: Phaser.GameObjects.Image | null = null;
  private digitImg: Phaser.GameObjects.Image | null = null;
  private gearsImg: Phaser.GameObjects.Image | null = null;
  private sealImgs: Phaser.GameObjects.Image[] = [];
  private lockSpr: Phaser.GameObjects.Sprite | null = null;
  private steamSpr: Phaser.GameObjects.Sprite | null = null;
  // 占位时的全部内容；用图时只用来画蓄力的填充
  private readonly g: Phaser.GameObjects.Graphics;
  private digitText: PxText | null = null;

  /** onLock：卡扣扣上 / 弹开的那一下（给声音用） */
  constructor(private readonly scene: Phaser.Scene, private readonly onLock: (locked: boolean) => void = () => {}) {
    const G = UI.gauge;
    const s = PIXEL.scale;
    const a = ART.get(G.id);
    this.useArt = !!a && scene.textures.exists(G.id) && !!a.bars && a.bars.length >= G.gears;
    const h = this.useArt ? scene.textures.get(G.id).getSourceImage().height : G.fallback.h;
    this.x0 = G.margin * s;
    this.y0 = scene.scale.height - (G.margin + h) * s;
    this.bars = this.useArt ? a!.bars! : G.fallback.bars;

    if (this.useArt) {
      const at = (p: [number, number] | undefined): [number, number] => [this.x0 + (p?.[0] ?? 0) * s, this.y0 + (p?.[1] ?? 0) * s];
      const img = (id: string, x: number, y: number): Phaser.GameObjects.Image => scene.add.image(x, y, id).setOrigin(0, 0).setScale(s);
      const has = (id: string): boolean => scene.textures.exists(id);
      img(G.id, this.x0, this.y0);
      if (has(`${G.id}_arc`)) this.arcImg = img(`${G.id}_arc`, ...at(a!.arc));
      if (has(`${G.id}_digit`)) this.digitImg = img(`${G.id}_digit`, ...at(a!.digit));
      if (has(`${G.id}_gears`)) this.gearsImg = img(`${G.id}_gears`, ...at(a!.gears));
      if (has(`${G.id}_plugs`)) {
        for (let i = 0; i < G.gears; i++) this.sealImgs.push(img(`${G.id}_plugs`, ...at(a!.gears)).setFrame(i).setVisible(false));
      }
      // 蓄力的填充画在格子上面、卡扣下面
      this.g = scene.add.graphics();
      if (has(`${G.id}_lock`)) this.lockSpr = scene.add.sprite(...at(a!.lock), `${G.id}_lock`).setOrigin(0, 0).setScale(s).setVisible(false);
      if (has(`${G.id}_steam`)) this.steamSpr = scene.add.sprite(...at(a!.steam), `${G.id}_steam`).setOrigin(0, 0).setScale(s).setVisible(false);
    } else {
      this.g = scene.add.graphics();
      const F = G.fallback;
      this.digitText = new PxText(scene, this.x0 + F.dial.cx * s, this.y0 + F.dial.cy * s, '1', { size: 3, color: F.colors.digit, origin: [0.5, 0.5], font: 'title' });
    }
  }

  /** 每帧调用。dt 用真实时间（升级弹窗、暂停时表不用动，调用方传 0 就行） */
  update(dt: number, st: GaugeState): void {
    const G = UI.gauge;
    this.clock += dt;
    // 换挡：数字先停在「两档之间」一小会儿
    if (st.gear !== this.shownGear) {
      this.rollFrom = this.shownGear;
      this.shownGear = st.gear;
      this.rollT = G.rollSec;
    }
    this.rollT = Math.max(0, this.rollT - dt);
    if (st.locked !== this.wasLocked) {
      this.wasLocked = st.locked;
      this.onLock(st.locked);
      if (this.lockSpr) {
        this.lockSpr.setVisible(st.locked);
        const key = `${G.id}_lock:loop`;
        if (st.locked && this.scene.anims.exists(key)) this.lockSpr.play(key);
      }
      if (this.steamSpr) {
        this.steamSpr.setVisible(st.locked);
        const key = `${G.id}_steam:loop`;
        if (st.locked && this.scene.anims.exists(key)) this.steamSpr.play(key);
        else this.steamSpr.anims.stop();
      }
    }
    const flash = st.warn && Math.floor(this.clock * G.warnBlinkHz * 2) % 2 === 0;
    const lockBlink = st.locked && Math.floor(this.clock * G.lockBlinkHz * 2) % 2 === 0;
    this.g.clear();
    if (this.useArt) this.drawArt(st, flash, lockBlink);
    else this.drawFallback(st, flash, lockBlink);
    this.drawCharge(st);
  }

  /** 按美术像素画一个方块（相对底板左上角） */
  private box(x: number, y: number, w: number, h: number, color: number): void {
    const s = PIXEL.scale;
    this.g.fillStyle(color, 1).fillRect(this.x0 + Math.round(x) * s, this.y0 + Math.round(y) * s, w * s, h * s);
  }

  /** 按住 Shift 蓄力：下一格从下往上涨（用图和占位都由代码画，涨多高是连续变的，没法做成固定几帧） */
  private drawCharge(st: GaugeState): void {
    const G = UI.gauge;
    const bars = gearBars(G.gears, st.gear, st.maxGear, st.hold, st.locked);
    for (let i = 0; i < bars.length; i++) {
      if (bars[i].charge <= 0) continue;
      const [x, y, w, h] = this.bars[i];
      const fill = chargeHeight(bars[i].charge, h);
      this.box(x, y + h - fill, w, fill, G.chargeColor);
      // 涨到的那条线亮一点
      this.box(x, y + h - fill, w, 1, 0xffffff);
    }
  }

  private drawArt(st: GaugeState, flash: boolean, lockBlink: boolean): void {
    const G = UI.gauge;
    if (this.arcImg) {
      const total = this.arcImg.texture.frameTotal - 1; // 最后一个是整张图
      const segments = Math.max(1, Math.floor(total / 2) - 1);
      this.arcImg.setFrame(Math.min(total - 1, arcFrame(st.heatFrac, segments, flash)));
    }
    if (this.digitImg) {
      const total = this.digitImg.texture.frameTotal - 1;
      this.digitImg.setFrame(digitFrame(st.gear, total, { locked: st.locked, blink: lockBlink, rolling: this.rollT > 0, from: this.rollFrom }));
    }
    if (this.gearsImg) this.gearsImg.setFrame(st.locked ? 0 : Math.max(0, Math.min(G.gears, st.gear)));
    for (let i = 0; i < this.sealImgs.length; i++) this.sealImgs[i].setVisible(i + 1 > st.maxGear);
  }

  /** 图还没到时的占位：同样的布局，全用整格的方块拼 */
  private drawFallback(st: GaugeState, flash: boolean, lockBlink: boolean): void {
    const G = UI.gauge;
    const F = G.fallback;
    const C = F.colors;
    // 底板：一圈黄铜边
    this.box(0, 0, F.w, F.h, st.locked && lockBlink ? C.lock : C.rim);
    this.box(1, 1, F.w - 2, F.h - 2, C.plate);
    // 圆表：一圈分段灯
    const lit = litSegments(st.heatFrac, G.segments);
    const D = F.dial;
    for (let i = 0; i < G.segments; i++) {
      const a = ((D.startDeg + ((D.endDeg - D.startDeg) * (i + 0.5)) / G.segments) * Math.PI) / 180;
      const on = i < lit;
      const zone = i < F.zones[0] ? 0 : i < F.zones[1] ? 1 : 2;
      const color = !on ? C.off : flash ? 0xffffff : C.seg[zone];
      this.box(D.cx + Math.cos(a) * D.r - 1, D.cy + Math.sin(a) * D.r - 1, 3, 3, color);
    }
    // 档位数字
    this.digitText!.set(st.locked ? (lockBlink ? 'X' : ' ') : String(st.gear)).color(st.locked ? C.lock : this.rollT > 0 ? 0xffffff : C.digit);
    // 一排档位格子：一格比一格高，底边对齐
    const bars = gearBars(G.gears, st.gear, st.maxGear, st.hold, st.locked);
    for (let i = 0; i < bars.length; i++) {
      const [x, y, w, h] = this.bars[i];
      const b = bars[i];
      this.box(x - 1, y - 1, w + 2, h + 2, C.groove);
      if (b.state === 'sealed') {
        // 没解锁：封死的盖板，中间一颗铆钉
        this.box(x, y, w, h, C.sealed);
        this.box(x + Math.floor(w / 2) - 1, y + Math.floor(h / 2) - 1, 2, 2, C.groove);
      } else if (b.state === 'lit') {
        this.box(x, y, w, h, C.gear[Math.min(C.gear.length - 1, i)]);
        // 当前档位那一格顶上一条亮边
        if (b.current) this.box(x, y, w, 2, 0xffffff);
      } else {
        this.box(x, y, w, h, C.off);
      }
    }
    // 过热：一条横杠扣在格子上
    if (st.locked) {
      const first = this.bars[0];
      const last = this.bars[this.bars.length - 1];
      this.box(first[0] - 2, F.lockY, last[0] + last[2] - first[0] + 4, 3, C.lock);
    }
  }
}

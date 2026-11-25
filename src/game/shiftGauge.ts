import Phaser from 'phaser';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { arcFrame, digitFrame, knobTarget, litSegments, stepGate, type Pt } from '../rules/gauge';
import { ART, originOf } from './assets';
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

/**
 * 左下角的「档位 + 热量」表（UI.gauge；规则在 rules/gauge.ts）。
 * 左边一只圆表：一圈分段灯是热量，表心的大数字是档位；右边一块 H 型换挡槽板，球头停在当前档位的槽里，
 * 按住 Shift 时球头往下一档顶过去，换挡时沿槽滑过去；过热时卡扣扣住、数字锁死。
 * 有美术的整套图（hud_px_gauge 开头）就用图，各零件摆在哪从 manifest 读；图还没到时用代码按同样的布局画一个占位的。
 * 所有东西都落在美术像素格上（1 美术像素 = PIXEL.scale 个屏幕像素），不缩放、不旋转。
 */
export class ShiftGauge {
  private readonly useArt: boolean;
  private readonly x0: number;
  private readonly y0: number;
  private readonly slots: Pt[];
  private readonly neutralY: number;
  private knob: Pt;
  private shownGear = 1;
  private rollFrom = 1;
  private rollT = 0;
  private clock = 0;
  private wasLocked = false;

  // 用图时
  private arcImg: Phaser.GameObjects.Image | null = null;
  private digitImg: Phaser.GameObjects.Image | null = null;
  private knobImg: Phaser.GameObjects.Image | null = null;
  private plugImgs: Phaser.GameObjects.Image[] = [];
  private lockSpr: Phaser.GameObjects.Sprite | null = null;
  private steamSpr: Phaser.GameObjects.Sprite | null = null;
  // 占位时
  private g: Phaser.GameObjects.Graphics | null = null;
  private digitText: PxText | null = null;

  /** onLock：卡扣扣上 / 弹开的那一下（给声音用） */
  constructor(private readonly scene: Phaser.Scene, private readonly onLock: (locked: boolean) => void = () => {}) {
    const G = UI.gauge;
    const s = PIXEL.scale;
    const a = ART.get(G.id);
    this.useArt = !!a && scene.textures.exists(G.id) && !!a.slots && a.slots.length >= 5 && a.neutralY !== undefined;
    const src = this.useArt ? scene.textures.get(G.id).getSourceImage() : null;
    const h = src ? src.height : G.fallback.h;
    this.x0 = G.margin * s;
    this.y0 = scene.scale.height - (G.margin + h) * s;
    this.slots = (this.useArt ? a!.slots! : G.fallback.slots).map(([x, y]) => ({ x, y }));
    this.neutralY = this.useArt ? a!.neutralY! : G.fallback.neutralY;
    this.knob = { ...this.slots[0] };

    if (this.useArt) {
      const at = (p: [number, number] | undefined): [number, number] => [this.x0 + (p?.[0] ?? 0) * s, this.y0 + (p?.[1] ?? 0) * s];
      const img = (id: string, x: number, y: number, origin: [number, number]): Phaser.GameObjects.Image => scene.add.image(x, y, id).setOrigin(...origin).setScale(s);
      img(G.id, this.x0, this.y0, [0, 0]);
      const has = (id: string): boolean => scene.textures.exists(id);
      if (has(`${G.id}_arc`)) this.arcImg = img(`${G.id}_arc`, ...at(a!.arc), [0, 0]);
      if (has(`${G.id}_digit`)) this.digitImg = img(`${G.id}_digit`, ...at(a!.digit), [0, 0]);
      if (has(`${G.id}_plug`)) {
        for (let i = 0; i < this.slots.length; i++) {
          this.plugImgs.push(img(`${G.id}_plug`, this.x0 + this.slots[i].x * s, this.y0 + this.slots[i].y * s, originOf(`${G.id}_plug`)).setVisible(false));
        }
      }
      if (has(`${G.id}_knob`)) this.knobImg = img(`${G.id}_knob`, 0, 0, originOf(`${G.id}_knob`));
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
    // 换挡：滚筒先停在「两档之间」一小会儿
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
    // 球头：沿槽往目标走
    const target = knobTarget(this.slots, this.neutralY, st.gear, st.locked ? 0 : st.hold, G.holdReach);
    this.knob = stepGate(this.knob, target, this.neutralY, G.knobSpeed * dt);

    const flash = st.warn && Math.floor(this.clock * G.warnBlinkHz * 2) % 2 === 0;
    const lockBlink = st.locked && Math.floor(this.clock * G.lockBlinkHz * 2) % 2 === 0;
    if (this.useArt) this.drawArt(st, flash, lockBlink);
    else this.drawFallback(st, flash, lockBlink);
  }

  private drawArt(st: GaugeState, flash: boolean, lockBlink: boolean): void {
    const s = PIXEL.scale;
    if (this.arcImg) {
      const total = this.arcImg.texture.frameTotal - 1; // 最后一个是整张图
      const segments = Math.max(1, Math.floor(total / 2) - 1);
      this.arcImg.setFrame(Math.min(total - 1, arcFrame(st.heatFrac, segments, flash)));
    }
    if (this.digitImg) {
      const total = this.digitImg.texture.frameTotal - 1;
      this.digitImg.setFrame(digitFrame(st.gear, total, { locked: st.locked, blink: lockBlink, rolling: this.rollT > 0, from: this.rollFrom }));
    }
    for (let i = 0; i < this.plugImgs.length; i++) this.plugImgs[i].setVisible(i + 1 > st.maxGear);
    if (this.knobImg) {
      this.knobImg.setPosition(this.x0 + Math.round(this.knob.x) * s, this.y0 + Math.round(this.knob.y) * s);
      if (this.knobImg.texture.frameTotal > 2) this.knobImg.setFrame(st.warn || st.hold > 0 ? 1 : 0);
    }
  }

  /** 图还没到时的占位：同样的布局，全用整格的方块拼 */
  private drawFallback(st: GaugeState, flash: boolean, lockBlink: boolean): void {
    const G = UI.gauge;
    const F = G.fallback;
    const C = F.colors;
    const s = PIXEL.scale;
    const g = this.g!;
    /** 按美术像素画一个方块 */
    const box = (x: number, y: number, w: number, h: number, color: number): void => {
      g.fillStyle(color, 1).fillRect(this.x0 + Math.round(x) * s, this.y0 + Math.round(y) * s, w * s, h * s);
    };
    g.clear();
    // 底板：一圈黄铜边
    box(0, 0, F.w, F.h, st.locked && lockBlink ? C.lock : C.rim);
    box(1, 1, F.w - 2, F.h - 2, C.plate);
    // 圆表：一圈分段灯
    const lit = litSegments(st.heatFrac, G.segments);
    const D = F.dial;
    for (let i = 0; i < G.segments; i++) {
      const a = ((D.startDeg + ((D.endDeg - D.startDeg) * (i + 0.5)) / G.segments) * Math.PI) / 180;
      const on = i < lit;
      const zone = i < F.zones[0] ? 0 : i < F.zones[1] ? 1 : 2;
      const color = !on ? C.off : flash ? 0xffffff : C.seg[zone];
      box(D.cx + Math.cos(a) * D.r - 1, D.cy + Math.sin(a) * D.r - 1, 3, 3, color);
    }
    // 档位数字
    this.digitText!.set(st.locked ? (lockBlink ? 'X' : ' ') : String(st.gear)).color(st.locked ? C.lock : this.rollT > 0 ? 0xffffff : C.digit);
    // H 槽：竖槽 + 中间的横槽
    const xs = [...new Set(this.slots.map((p) => p.x))];
    box(Math.min(...xs) - 1, this.neutralY - 1, Math.max(...xs) - Math.min(...xs) + 2, 2, C.groove);
    for (const p of this.slots) {
      const top = Math.min(p.y, this.neutralY);
      box(p.x - 1, top - 1, 2, Math.abs(p.y - this.neutralY) + 2, C.groove);
    }
    // 槽口：解锁了的是暗的槽口，没解锁的盖着堵头
    for (let i = 0; i < this.slots.length; i++) {
      const p = this.slots[i];
      if (i + 1 > st.maxGear) box(p.x - 2, p.y - 2, 4, 4, C.plug);
      else box(p.x - 2, p.y - 2, 4, 4, C.groove);
    }
    // 过热：卡扣横在槽板上
    if (st.locked) box(Math.min(...xs) - 4, this.neutralY - 2, Math.max(...xs) - Math.min(...xs) + 8, 4, C.lock);
    // 球头
    const hot = st.warn || st.hold > 0;
    box(this.knob.x - 3, this.knob.y - 3, 6, 6, 0x0a0806);
    box(this.knob.x - 2, this.knob.y - 2, 4, 4, hot ? C.knobHot : C.knob);
    box(this.knob.x - 2, this.knob.y - 2, 1, 1, 0xffffff);
  }
}

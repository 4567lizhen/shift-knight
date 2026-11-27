import Phaser from 'phaser';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { digitFrame, gearBars, chargeHeight, heatLevel } from '../rules/gauge';
import { FireSmoke } from './fireSmoke';
import type { GaugeState } from './shiftGauge';

/**
 * 左下角的新换挡表「锅炉核心」（UI.boiler；规则在 rules/gauge.ts）。2026-11-27 Jacky 定稿，从后往前：
 * ① 剑（hud_boiler_blade，每档一帧）：短剑 → 长剑 → 大剑 → 劈开出炮管 → 双管炮，只在锅炉挡不住的右半截变；
 *    露出来那截上 5 个光点座，代码按档位点亮（几档亮几颗；按住 Shift 下一颗往上涨；没解锁的铁盖铆死；锁死全灭）；
 * ② 锅炉（hud_boiler，每档一帧）：冷着关门 → 炉门亮 → 冒阀门 → 长烟囱和活塞 → 开炉门见火 → 外壳裂开；
 * ③ 热量：同一帧锅炉压暗红 + 叠加发光，从下往上烧，红到哪里热量就到哪里，最上沿一条铁水亮线；快过热整台闪红、喷蒸汽；
 * ④ 数字窗里的大数字 = 档位（借圆表那套数字图）；过热锁死时数字换成红锁，铁链缠住露出来的剑身。
 * 挥剑：剑身扫过一道亮光；开炮：炮口冒火、剑往后一坐。所有东西都落在美术像素格上，不缩放、不旋转。
 */
export class BoilerGauge {
  private readonly x0: number;
  private readonly y0: number;
  private readonly blade: Phaser.GameObjects.Image;
  private readonly glint: Phaser.GameObjects.Image;
  private readonly boiler: Phaser.GameObjects.Image;
  /** 烧红那段：压暗红的本体、叠加发光、最上沿的亮线、快过热时整台闪的那层 */
  private readonly hotBody: Phaser.GameObjects.Image;
  private readonly hotGlow: Phaser.GameObjects.Image;
  private readonly hotEdge: Phaser.GameObjects.Image;
  private readonly warnImg: Phaser.GameObjects.Image;
  private readonly digit: Phaser.GameObjects.Image | null;
  private readonly lights: Phaser.GameObjects.Graphics;
  private readonly gSmoke: Phaser.GameObjects.Graphics;
  private readonly smoke = UI.boiler.chimneys.map(() => new FireSmoke());
  private readonly muzzles: Phaser.GameObjects.Sprite[] = [];
  private readonly lockSpr: Phaser.GameObjects.Sprite | null;
  private readonly steamSpr: Phaser.GameObjects.Sprite | null;
  private readonly frames: number;
  private shownGear = -1;
  private rollFrom = 1;
  private rollT = 0;
  private clock = 0;
  private wasLocked = false;
  private steamOn = false;
  private glintT = 0;
  private recoilT = 0;
  private heatRows = -1;
  private glowLv = -1;
  /** 正在播的换挡过渡（相邻两档之间）：从几档到几档、播了多久 */
  private trans: { from: number; to: number; t: number } | null = null;
  /** 锅炉、剑身现在显示的是哪张图的哪一帧（变了才换） */
  private boilerKey = '';
  private bladeKey = '';

  constructor(
    private readonly scene: Phaser.Scene,
    private readonly on: { lock?: (locked: boolean) => void; ignite?: () => void } = {},
  ) {
    const B = UI.boiler;
    const G = UI.gauge;
    const s = PIXEL.scale;
    const src = scene.textures.get(B.id).getSourceImage();
    this.frames = Math.max(1, scene.textures.get(B.id).frameTotal - 1);
    const h = (src.height as number) || 80;
    this.x0 = B.margin * s;
    this.y0 = scene.scale.height - (B.margin + h) * s;
    const at = (x: number, y: number): [number, number] => [this.x0 + x * s, this.y0 + y * s];
    const img = (id: string, p: [number, number]): Phaser.GameObjects.Image => scene.add.image(p[0], p[1], id).setOrigin(0, 0).setScale(s);
    const spr = (id: string, p: [number, number]): Phaser.GameObjects.Sprite => scene.add.sprite(p[0], p[1], id).setOrigin(0, 0).setScale(s);
    const has = (id: string): boolean => scene.textures.exists(id);

    // 烟囱冒的烟：在锅炉后面，从烟囱口冒出来
    this.gSmoke = scene.add.graphics();
    // ① 剑、挥剑亮光（同一帧剑身整块染成亮色，只露一条窄带扫过去）、光点
    this.blade = img(B.bladeId, at(...B.blade));
    this.glint = img(B.bladeId, at(...B.blade)).setTintFill(B.glint.color).setAlpha(B.glint.alpha).setVisible(false);
    this.lights = scene.add.graphics();
    const muzzleId = `${G.id}_muzzle`;
    if (has(muzzleId)) {
      const most = Math.max(0, ...Object.values(B.muzzle).map((m) => m.length));
      for (let i = 0; i < most; i++) this.muzzles.push(spr(muzzleId, at(0, 0)).setVisible(false));
    }
    // 铁链：只露出锅炉右边那截（缠在锅炉后面那段被锅炉挡住）
    this.lockSpr = has(`${G.id}_lock`) ? spr(`${G.id}_lock`, at(...B.lock.at)).setVisible(false) : null;
    if (this.lockSpr) {
      const fr = this.lockSpr.frame;
      this.lockSpr.setCrop(B.lock.cropX, 0, fr.width - B.lock.cropX, fr.height);
    }
    // ② 锅炉；③ 烧红的几层（同一帧，按热量裁掉上面那截）
    this.boiler = img(B.id, at(0, 0));
    this.hotBody = img(B.id, at(0, 0)).setTint(B.heat.bodyTint).setVisible(false);
    this.hotGlow = img(B.id, at(0, 0)).setTint(B.heat.glow).setBlendMode(Phaser.BlendModes.ADD).setVisible(false);
    this.hotEdge = img(B.id, at(0, 0)).setTintFill(B.heat.edge).setVisible(false);
    this.warnImg = img(B.id, at(0, 0)).setTint(B.heat.warn).setBlendMode(Phaser.BlendModes.ADD).setAlpha(B.heat.warnAlpha).setVisible(false);
    this.warnImg.setCrop(B.heat.left, 0, this.warnImg.frame.width - B.heat.left, this.warnImg.frame.height);
    // ④ 数字
    this.digit = has(`${G.id}_digit`) ? img(`${G.id}_digit`, at(...B.digit)) : null;
    this.steamSpr = has(`${G.id}_steam`) ? spr(`${G.id}_steam`, at(...B.steam)).setVisible(false) : null;
  }

  /** 每帧调用。dt 用真实时间（升级弹窗、暂停时传 0） */
  update(dt: number, st: GaugeState): void {
    const B = UI.boiler;
    const G = UI.gauge;
    this.clock += dt;
    const gear = Math.max(0, Math.min(this.frames - 1, st.gear));
    if (gear !== this.shownGear) {
      const prev = this.shownGear;
      this.shownGear = gear;
      // 相邻两档之间播过渡（升档正着放、降档倒着放）；跳好几档（过热锁死掉回 1 档）直接换
      const T = B.transition;
      this.trans = prev >= 0 && Math.abs(gear - prev) === 1 ? { from: prev, to: gear, t: 0 } : null;
      if (prev >= 0) {
        this.rollFrom = prev;
        this.rollT = this.trans ? Math.max(G.rollSec, T.perStep / T.fps) : G.rollSec;
        // 炉门打开、见火的那一下
        if (prev < B.igniteAt && gear >= B.igniteAt && !st.locked) this.on.ignite?.();
      }
    }
    this.applyFrames(dt);
    this.rollT = Math.max(0, this.rollT - dt);
    this.updateLock(st);

    // 蒸汽：快过热和锁死时都喷
    const steam = st.locked || st.warn;
    if (this.steamSpr && steam !== this.steamOn) {
      this.steamOn = steam;
      this.steamSpr.setVisible(steam);
      const key = `${G.id}_steam:loop`;
      if (steam && this.scene.anims.exists(key)) this.steamSpr.play(key);
      else this.steamSpr.anims.stop();
    }

    // 开炮往后坐
    this.recoilT = Math.max(0, this.recoilT - dt);
    const kick = this.recoilT > 0 ? G.weapon.recoilPx * PIXEL.scale : 0;
    this.blade.setX(this.x0 + B.blade[0] * PIXEL.scale - kick);
    this.updateGlint(dt);

    const flash = st.warn && Math.floor(this.clock * G.warnBlinkHz * 2) % 2 === 0;
    const lockBlink = st.locked && Math.floor(this.clock * G.lockBlinkHz * 2) % 2 === 0;
    this.updateHeat(st.heatFrac);
    this.warnImg.setVisible(flash);
    this.updateDigit(st, lockBlink);
    this.drawLights(st);
    this.updateSmoke(dt, st);
  }

  /**
   * 锅炉、剑身这一帧显示哪张图：平时是这一档那一帧；换挡过渡中是过渡图里的中间帧
   * （第 k 段 = k → k+1 档，在过渡图里从第 k·perStep 帧起；没有过渡图的那一层直接显示新档）
   */
  private applyFrames(dt: number): void {
    const B = UI.boiler;
    const T = B.transition;
    let bTex: string = B.id;
    let bFrame = this.shownGear;
    let sTex: string = B.bladeId;
    let sFrame = this.shownGear;
    if (this.trans) {
      this.trans.t += dt;
      const k = Math.floor(this.trans.t * T.fps);
      if (k >= T.perStep) this.trans = null;
      else {
        const lo = Math.min(this.trans.from, this.trans.to);
        const idx = lo * T.perStep + (this.trans.to > this.trans.from ? k : T.perStep - 1 - k);
        const has = (id: string): boolean => this.scene.textures.exists(id) && this.scene.textures.get(id).frameTotal - 1 > idx;
        if (has(T.boilerId)) {
          bTex = T.boilerId;
          bFrame = idx;
        }
        if (has(T.bladeId)) {
          sTex = T.bladeId;
          sFrame = idx;
        }
      }
    }
    const bk = `${bTex}:${bFrame}`;
    if (bk !== this.boilerKey) {
      this.boilerKey = bk;
      for (const o of [this.boiler, this.hotBody, this.hotGlow, this.hotEdge, this.warnImg]) o.setTexture(bTex, bFrame);
      this.heatRows = -1;
    }
    const sk = `${sTex}:${sFrame}`;
    if (sk !== this.bladeKey) {
      this.bladeKey = sk;
      this.blade.setTexture(sTex, sFrame);
      this.glint.setTexture(sTex, sFrame);
    }
  }

  /** 骑士挥了一刀（剑：剑身扫过一道亮光）或开了一炮（炮：炮口冒火、往后一坐） */
  strike(): void {
    const G = UI.gauge;
    const muzzles = UI.boiler.muzzle[this.shownGear];
    if (this.wasLocked) return;
    if (muzzles) {
      this.recoilT = G.weapon.recoilSec;
      const key = `${G.id}_muzzle:loop`;
      if (!this.scene.anims.exists(key)) return;
      muzzles.forEach((p, i) => {
        const m = this.muzzles[i];
        if (!m) return;
        m.setPosition(this.x0 + p[0] * PIXEL.scale, this.y0 + p[1] * PIXEL.scale).setVisible(true).play({ key, repeat: 0 });
        m.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => m.setVisible(false));
      });
    } else {
      this.glintT = UI.boiler.glint.sec;
    }
  }

  /** 锁死：铁链甩进来缠住剑身、红锁扣上，停在最后一帧；解锁倒着快放 */
  private updateLock(st: GaugeState): void {
    if (st.locked === this.wasLocked) return;
    this.wasLocked = st.locked;
    this.on.lock?.(st.locked);
    const spr = this.lockSpr;
    if (!spr) return;
    const key = `${UI.gauge.id}_lock:loop`;
    spr.off(Phaser.Animations.Events.ANIMATION_COMPLETE);
    if (st.locked) {
      spr.setVisible(true);
      spr.anims.timeScale = 1;
      if (this.scene.anims.exists(key)) spr.play(key);
    } else if (this.scene.anims.exists(key) && spr.visible) {
      spr.anims.timeScale = 2;
      spr.playReverse(key);
      spr.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => {
        spr.anims.timeScale = 1;
        if (!this.wasLocked) spr.setVisible(false);
      });
    } else spr.setVisible(false);
  }

  /** ③ 烧红：裁出锅炉下面那截（整行整行地涨），越热发光越亮，最上沿一条亮线一闪一闪 */
  private updateHeat(heatFrac: number): void {
    const H = UI.boiler.heat;
    const span = H.bottom - H.top;
    const rows = heatFrac <= 0 ? 0 : Math.max(1, Math.min(span, Math.round(heatFrac * span)));
    const fw = this.boiler.frame.width;
    if (rows !== this.heatRows) {
      this.heatRows = rows;
      const y = H.bottom - rows;
      for (const o of [this.hotBody, this.hotGlow]) {
        o.setVisible(rows > 0);
        if (rows > 0) o.setCrop(H.left, y, fw - H.left, rows);
      }
      this.hotEdge.setVisible(rows > 0 && rows < span);
      if (rows > 0) this.hotEdge.setCrop(H.left, y, fw - H.left, 1);
    }
    const lv = heatLevel(heatFrac, H.thresholds);
    if (lv !== this.glowLv) {
      this.glowLv = lv;
      this.hotGlow.setAlpha(H.glowAlpha[lv]);
    }
    if (this.hotEdge.visible) this.hotEdge.setAlpha(Math.floor(this.clock * H.edgeHz * 2) % 2 === 0 ? H.edgeAlpha[1] : H.edgeAlpha[0]);
  }

  /** 数字窗：0–5 档、换挡那一下先停在「两档之间」、锁死换红锁 */
  private updateDigit(st: GaugeState, lockBlink: boolean): void {
    const d = this.digit;
    if (!d) return;
    const total = d.texture.frameTotal - 1;
    const zeroFrame = total >= 12 ? 11 : -1;
    const base = zeroFrame >= 0 ? 11 : total;
    const zero = this.shownGear === 0 && !st.locked;
    d.setVisible(!zero || zeroFrame >= 0);
    d.setFrame(zero ? zeroFrame : digitFrame(this.shownGear, base, { locked: st.locked, blink: lockBlink, rolling: this.rollT > 0 && this.rollFrom > 0, from: this.rollFrom }));
  }

  /** 剑身上的 5 颗光点：几档亮几颗（当前档那颗顶上一条白）、没亮的画回深色座、蓄力往上涨、没解锁的铁盖铆死 */
  private drawLights(st: GaugeState): void {
    const B = UI.boiler;
    const g = this.lights;
    g.clear();
    const bars = gearBars(B.sockets.length, st.gear, st.maxGear, st.hold, st.locked);
    const kick = this.recoilT > 0 ? UI.gauge.weapon.recoilPx : 0;
    for (let i = 0; i < bars.length; i++) {
      const b = bars[i];
      const x = B.blade[0] + B.sockets[i][0] - kick;
      const y = B.blade[1] + B.sockets[i][1];
      if (b.state === 'sealed') {
        this.plus(g, x, y, 0, 4, B.sealed.cap);
        this.box(g, x + 1, y, 2, 1, B.sealed.hi);
        this.box(g, x + 1, y + 2, 1, 1, B.sealed.rivet);
        continue;
      }
      if (b.state === 'lit') {
        this.plus(g, x, y, 0, 4, B.lit[Math.min(B.lit.length - 1, i)]);
        if (b.current) this.box(g, x + 1, y, 2, 1, B.current);
      } else this.plus(g, x, y, 0, 4, B.socket);
      if (b.charge > 0) {
        const fill = chargeHeight(b.charge, 4);
        this.plus(g, x, y, 4 - fill, 4, UI.gauge.chargeColor);
      }
    }
  }

  /** 光点座的形状：4×4 去掉四角；只画第 from 到 to 行（蓄力从下往上涨用） */
  private plus(g: Phaser.GameObjects.Graphics, x: number, y: number, from: number, to: number, color: number): void {
    for (let r = from; r < to; r++) {
      const edge = r === 0 || r === 3;
      this.box(g, edge ? x + 1 : x, y + r, edge ? 2 : 4, 1, color);
    }
  }

  /** 挥剑亮光：一条几格宽的亮带从剑身里面扫到剑尖 */
  private updateGlint(dt: number): void {
    const L = UI.boiler.glint;
    this.glintT = Math.max(0, this.glintT - dt);
    if (this.glintT <= 0) {
      this.glint.setVisible(false);
      return;
    }
    const fw = this.glint.frame.width;
    const p = 1 - this.glintT / L.sec;
    const head = L.from + Math.round((fw - L.from) * p);
    const x = Math.max(0, head - L.width);
    this.glint.setVisible(true).setCrop(x, 0, Math.max(1, Math.min(fw, head) - x), this.glint.frame.height);
  }

  /** 烟囱冒烟：3 档起有烟囱，档位越高冒得越勤；锁死不冒 */
  private updateSmoke(dt: number, st: GaugeState): void {
    const B = UI.boiler;
    const rate = st.locked ? 0 : B.smokePerSec[Math.max(0, Math.min(B.smokePerSec.length - 1, this.shownGear))];
    B.chimneys.forEach(([cx, cy], i) => this.smoke[i].update(dt, rate, cx, cy));
    const g = this.gSmoke;
    g.clear();
    for (const sm of this.smoke) sm.draw((x, y, w, h, c) => this.box(g, x, y, w, h, c));
  }

  /** 按美术像素画一个方块（相对锅炉帧左上角） */
  private box(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, color: number): void {
    const s = PIXEL.scale;
    g.fillStyle(color, 1).fillRect(this.x0 + Math.round(x) * s, this.y0 + Math.round(y) * s, w * s, h * s);
  }
}

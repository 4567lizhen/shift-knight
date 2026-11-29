import Phaser from 'phaser';
import { FEEL, type BloodKind } from '../data/feel';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';
import { CogTicker, Morph, arcFrame, chargeHeight, digitFrame, gearBars, heatLevel, litSegments } from '../rules/gauge';
import { fireTone } from '../rules/pixelFire';
import { NoiseFire } from '../rules/noiseFire';
import { FireSmoke } from './fireSmoke';
import { GaugeBlood } from './gaugeBlood';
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
  /** 这一档的攻击是突刺（4、5 档）：表上的剑变成枪 */
  gun: boolean;
  /** 现在连杀多少、最近杀的那只流什么血：剑上的血跟着涨（不给 = 剑上不沾血：教学板、说明页上的表） */
  combo?: number;
  blood?: BloodKind;
}

type Rect = [number, number, number, number];

/**
 * 左下角的「档位 + 热量」表（UI.gauge；规则在 rules/gauge.ts、rules/pixelFire.ts）。
 * 一只圆表，分好几层（2026-11-25 Jacky：「做很多层，把整个系统这个视觉效果做的复杂一点」）：
 * ① 表后面露出来的齿轮：按档位一格一格地跳，低档慢、每跳一格「嘎哒」一声，高档转成一片；过热时卡死；
 * ② 表顶上的火：3 档起从表后面往上窜，档位越高越旺（按像素逐帧算，不是一张图在缩放），还往上飘火星；
 * ③ 表盘和外圈；④ 外圈上一圈分段灯 = 热量；⑤ 表心的大数字 = 档位；⑥ 数字下面一排小灯 = 档位（几档亮几颗，
 *    按住 Shift 时下一颗往上涨，没解锁的封死）；⑦ 过热：小灯全灭、数字锁死。
 * 2026-11-25 Jacky 看了剑格版又加了几样：齿轮高档转得更快、随热量烧红；4、5 档（攻击变成突刺）时剑变成枪——
 * 两片刃上下张开、中间伸出枪管；每挥一刀剑身「噌」地亮一下，每开一枪枪口冒火、整把往后一坐。
 * 有美术的整套图（hud_px_gauge 开头，manifest 里带 bars）就用图；图还没到时用代码画圆的占位版，
 * 齿轮先借墙上的那张（UI.gauge.fallback.cog）。所有东西都落在美术像素格上，不缩放、不旋转。
 */
export class ShiftGauge {
  private readonly useArt: boolean;
  private readonly x0: number;
  private readonly y0: number;
  /** 5 颗档位小灯能亮的那块（美术像素，相对左上角） */
  private readonly bars: Rect[];
  /** 火的格子左上角、底边中点（美术像素，相对左上角） */
  private readonly fireX: number;
  private readonly fireY: number;
  private readonly fire: NoiseFire;
  private readonly smoke = new FireSmoke();
  private readonly cog: CogTicker;
  private fireAcc = 0;
  private sparks: { x: number; y: number; vx: number; life: number; t: number }[] = [];
  private sparkAcc = 0;
  private cogFrame = 0;
  private shownGear = 1;
  private rollFrom = 1;
  private rollT = 0;
  private clock = 0;
  private wasLocked = false;
  private seed = 12345;

  private cogImg: Phaser.GameObjects.Image | null = null;
  private arcImg: Phaser.GameObjects.Image | null = null;
  private digitImg: Phaser.GameObjects.Image | null = null;
  /** 零档（零档射击改造）：美术的数字图只有 1–5，0 档时藏起图、用像素字写一个 0 */
  private zeroText: PxText | null = null;
  private gearsImg: Phaser.GameObjects.Image | null = null;
  private sealImgs: Phaser.GameObjects.Image[] = [];
  private lockSpr: Phaser.GameObjects.Sprite | null = null;
  private steamSpr: Phaser.GameObjects.Sprite | null = null;
  /** 外框烧红的叠加图：快过热时一闪一闪，过热锁死时常亮 */
  private glowImg: Phaser.GameObjects.Image | null = null;
  private steamOn = false;
  /** 烧红的齿轮：有美术的烧红版就叠它，没有就把同一张图用叠加发光染红 */
  private cogHot: Phaser.GameObjects.Image | null = null;
  private cogHotArt = false;
  private cogLevel = -1;
  /** 剑变枪：有美术的 blade 精灵表就播它；没有就用代码画一根从剑尖伸出来的枪管 */
  private bladeImg: Phaser.GameObjects.Image | null = null;
  private bladeAt: [number, number] = [0, 0];
  private readonly morph = new Morph();
  /** 剑上的血：盖在剑身那一层上面的一层格子（剑的图不动，game/gaugeBlood.ts） */
  private blood: GaugeBlood | null = null;
  private gBlade: Phaser.GameObjects.Graphics | null = null;
  private glintSpr: Phaser.GameObjects.Sprite | null = null;
  private muzzleSpr: Phaser.GameObjects.Sprite | null = null;
  /** 没有亮光 / 枪口火的图时代码画：还剩几秒 */
  private glintT = 0;
  private muzzleT = 0;
  private recoilT = 0;
  private gun = false;
  /** 火：画在齿轮上面、表盘下面 */
  private readonly gFire: Phaser.GameObjects.Graphics;
  /** 占位时的表盘；用图时只用来画蓄力的填充 */
  private readonly g: Phaser.GameObjects.Graphics;
  private digitText: PxText | null = null;

  /**
   * onLock：卡扣扣上 / 弹开的那一下；onTick：齿轮跳了一格（参数是档位）；onIgnite：表顶的火刚点着。都是给声音用的
   */
  constructor(
    private readonly scene: Phaser.Scene,
    private readonly on: { lock?: (locked: boolean) => void; tick?: (gear: number) => void; ignite?: () => void } = {},
  ) {
    const G = UI.gauge;
    const F = G.fallback;
    const s = PIXEL.scale;
    const a = ART.get(G.id);
    this.useArt = !!a && scene.textures.exists(G.id) && !!a.bars && a.bars.length >= G.gears;
    const h = this.useArt ? scene.textures.get(G.id).getSourceImage().height : F.h;
    this.x0 = G.margin * s;
    this.y0 = scene.scale.height - (G.margin + h) * s;
    this.bars = this.useArt ? a!.bars! : F.bars;
    const vent = this.useArt && a!.vent ? a!.vent : F.vent;
    this.fireX = vent[0] - Math.floor(G.fire.w / 2);
    this.fireY = vent[1] - G.fire.h;
    this.fire = new NoiseFire(G.fire.w, G.fire.h, 7);
    this.cog = new CogTicker(G.cogStepsPerSec);

    const at = (p: [number, number] | undefined): [number, number] => [this.x0 + (p?.[0] ?? 0) * s, this.y0 + (p?.[1] ?? 0) * s];
    const img = (id: string, x: number, y: number): Phaser.GameObjects.Image => scene.add.image(x, y, id).setOrigin(0, 0).setScale(s);
    const has = (id: string): boolean => scene.textures.exists(id);

    // ① 齿轮（最底下），上面叠一层烧红的
    const cogId = this.useArt ? `${G.id}_cog` : F.cog.id;
    if (has(cogId)) {
      const cogAt = at(this.useArt ? a!.cog : F.cog.at);
      this.cogImg = img(cogId, ...cogAt);
      this.cogHotArt = this.useArt && has(`${G.id}_cog_hot`);
      this.cogHot = img(this.cogHotArt ? `${G.id}_cog_hot` : cogId, ...cogAt).setAlpha(0);
      if (!this.cogHotArt) this.cogHot.setBlendMode(Phaser.BlendModes.ADD).setTint(G.cogHot.glow);
    }
    // ② 火
    this.gFire = scene.add.graphics();
    if (this.useArt) {
      // ③–⑦ 用图
      img(G.id, this.x0, this.y0);
      // 剑身（会变成枪的那一层）：在底图上面、宝石下面
      if (has(`${G.id}_blade`) && a!.blade) {
        this.bladeAt = at(a!.blade);
        this.bladeImg = img(`${G.id}_blade`, ...this.bladeAt);
        // 剑上的血：紧贴在剑身上面、数字和小灯下面
        this.blood = new GaugeBlood(scene, this.bladeImg, [`${G.id}_blade`]);
      } else {
        this.gBlade = scene.add.graphics();
      }
      if (has(`${G.id}_arc`)) this.arcImg = img(`${G.id}_arc`, ...at(a!.arc));
      if (has(`${G.id}_digit`)) {
        this.digitImg = img(`${G.id}_digit`, ...at(a!.digit));
        const d = this.digitImg;
        this.zeroText = new PxText(scene, d.x + (d.displayWidth / 2), d.y + d.displayHeight / 2, '0', { size: 2, color: 0xf0e2b8, origin: [0.5, 0.5], font: 'title', shadow: true });
        this.zeroText.obj.setVisible(false);
      }
      if (has(`${G.id}_gears`)) this.gearsImg = img(`${G.id}_gears`, ...at(a!.gears));
      if (has(`${G.id}_plugs`)) {
        for (let i = 0; i < G.gears; i++) this.sealImgs.push(img(`${G.id}_plugs`, ...at(a!.gears)).setFrame(i).setVisible(false));
      }
      this.g = scene.add.graphics();
      if (has(`${G.id}_glow`)) this.glowImg = img(`${G.id}_glow`, ...at(a!.glow)).setVisible(false);
      // 挥剑的亮光、开枪的火光：有图用图，没图代码画（画在 this.g 上）
      const W = G.weapon.fallback;
      if (has(`${G.id}_glint`)) this.glintSpr = scene.add.sprite(...at(a!.glint ?? [W.from, W.edges[0] - 2]), `${G.id}_glint`).setOrigin(0, 0).setScale(s).setVisible(false);
      if (has(`${G.id}_muzzle`)) this.muzzleSpr = scene.add.sprite(...at(a!.muzzle ?? [W.tip[0] + W.barrelLen, W.tip[1] - 4]), `${G.id}_muzzle`).setOrigin(0, 0).setScale(s).setVisible(false);
      if (has(`${G.id}_lock`)) this.lockSpr = scene.add.sprite(...at(a!.lock), `${G.id}_lock`).setOrigin(0, 0).setScale(s).setVisible(false);
      if (has(`${G.id}_steam`)) this.steamSpr = scene.add.sprite(...at(a!.steam), `${G.id}_steam`).setOrigin(0, 0).setScale(s).setVisible(false);
    } else {
      this.g = scene.add.graphics();
      this.digitText = new PxText(scene, this.x0 + F.digit[0] * s, this.y0 + F.digit[1] * s, '1', { size: 3, color: F.colors.digit, origin: [0.5, 0.5], font: 'title' });
    }
  }

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  /** 每帧调用。dt 用真实时间（升级弹窗、暂停时表不用动，调用方传 0 就行） */
  update(dt: number, st: GaugeState): void {
    const G = UI.gauge;
    this.clock += dt;
    // 换挡：数字先停在「两档之间」一小会儿
    if (st.gear !== this.shownGear) {
      const lit = (g: number): boolean => G.fire.source[Math.max(0, Math.min(G.fire.source.length - 1, g - 1))] > 0;
      if (!lit(this.shownGear) && lit(st.gear) && !st.locked) this.on.ignite?.();
      this.rollFrom = this.shownGear;
      this.shownGear = st.gear;
      this.rollT = G.rollSec;
    }
    this.rollT = Math.max(0, this.rollT - dt);
    if (st.locked !== this.wasLocked) {
      this.wasLocked = st.locked;
      this.on.lock?.(st.locked);
      if (this.lockSpr) {
        const key = `${G.id}_lock:loop`;
        const spr = this.lockSpr;
        spr.off('animationcomplete');
        if (st.locked) {
          // 锁上：铁链甩进来、一圈圈缠住剑身、红锁扣上，停在最后一帧
          spr.setVisible(true);
          spr.anims.timeScale = 1;
          if (this.scene.anims.exists(key)) spr.play(key);
        } else if (this.scene.anims.exists(key) && spr.visible) {
          // 解锁：同一段倒着快放（锁弹开、链子一圈圈松开甩走），放完收起来
          spr.anims.timeScale = 2;
          spr.playReverse(key);
          spr.once('animationcomplete', () => {
            spr.anims.timeScale = 1;
            if (!this.wasLocked) spr.setVisible(false);
          });
        } else spr.setVisible(false);
      }
    }
    // 蒸汽：快过热和锁死时都喷
    const steam = st.locked || st.warn;
    if (this.steamSpr && steam !== this.steamOn) {
      this.steamOn = steam;
      this.steamSpr.setVisible(steam);
      const key = `${G.id}_steam:loop`;
      if (steam && this.scene.anims.exists(key)) this.steamSpr.play(key);
      else this.steamSpr.anims.stop();
    }
    // ① 齿轮：跳几格换几帧，每格响一声
    const steps = this.cog.update(dt, st.gear, st.locked);
    if (steps > 0 && this.cogImg) {
      const total = Math.max(1, this.cogImg.texture.frameTotal - 1);
      this.cogFrame = (this.cogFrame + steps) % total;
      this.cogImg.setFrame(this.cogFrame);
      this.on.tick?.(st.gear);
    }
    this.updateCogHeat(st);
    this.updateWeapon(dt, st);
    // ② 火
    this.stepFire(dt, st);

    const flash = st.warn && Math.floor(this.clock * G.warnBlinkHz * 2) % 2 === 0;
    const lockBlink = st.locked && Math.floor(this.clock * G.lockBlinkHz * 2) % 2 === 0;
    this.g.clear();
    if (this.useArt) this.drawArt(st, flash, lockBlink);
    else this.drawFallback(st, flash, lockBlink);
    this.drawCharge(st);
    if (this.useArt) this.drawWeaponFallback();
  }

  /**
   * 骑士挥了一刀（剑的时候：剑身亮一下）或者捅了一下（枪的时候：枪口冒火、往后一坐）。
   * 正在变形的半路上不放，免得亮光画在半开的刃上。
   */
  strike(): void {
    if (!this.useArt) return;
    const G = UI.gauge;
    const frames = this.bladeFrames();
    if (this.gun && this.morph.isOpen(frames)) {
      this.recoilT = G.weapon.recoilSec;
      if (this.muzzleSpr) this.playOnce(this.muzzleSpr, `${G.id}_muzzle`);
      else this.muzzleT = G.weapon.fallback.muzzleSec;
    } else if (!this.gun && this.morph.isClosed()) {
      if (this.glintSpr) this.playOnce(this.glintSpr, `${G.id}_glint`);
      else this.glintT = G.weapon.fallback.glintSec;
    }
  }

  private playOnce(spr: Phaser.GameObjects.Sprite, id: string): void {
    const key = `${id}:loop`;
    if (!this.scene.anims.exists(key)) return;
    spr.setVisible(true).play({ key, repeat: 0 });
    spr.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => spr.setVisible(false));
  }

  private bladeFrames(): number {
    return this.bladeImg ? Math.max(1, this.bladeImg.texture.frameTotal - 1) : UI.gauge.weapon.fallback.frames;
  }

  /** 齿轮烧红：按热量分级，换级的那一帧才改 */
  private updateCogHeat(st: GaugeState): void {
    if (!this.cogImg || !this.cogHot) return;
    const H = UI.gauge.cogHot;
    const lv = heatLevel(st.heatFrac, H.thresholds);
    // 烧红那层跟着齿轮换帧
    if (this.cogHot.frame.name !== this.cogImg.frame.name) this.cogHot.setFrame(this.cogImg.frame.name);
    if (lv === this.cogLevel) return;
    this.cogLevel = lv;
    this.cogHot.setAlpha(H.alpha[lv]);
    // 没有美术的烧红版：本体也往暗红里压一点（叠加发光只能变亮，压不出「红」）
    if (!this.cogHotArt) this.cogImg.setTint(H.bodyTint[lv]);
  }

  /** 剑变枪：4、5 档张开，其余合上；开枪后坐 */
  private updateWeapon(dt: number, st: GaugeState): void {
    const G = UI.gauge;
    this.gun = st.gun && !st.locked;
    const frames = this.bladeFrames();
    const f = this.morph.update(dt, this.gun, frames, G.weapon.fps);
    this.recoilT = Math.max(0, this.recoilT - dt);
    this.glintT = Math.max(0, this.glintT - dt);
    this.muzzleT = Math.max(0, this.muzzleT - dt);
    if (this.bladeImg) {
      this.bladeImg.setFrame(f);
      const kick = this.recoilT > 0 ? G.weapon.recoilPx * PIXEL.scale : 0;
      this.bladeImg.setPosition(this.bladeAt[0] - kick, this.bladeAt[1]);
    }
    this.blood?.update(dt, st.combo, st.blood, () => this.rand());
  }

  /** 没有剑变枪 / 亮光 / 枪口火的图时，代码画的占位：从剑尖伸出一根枪管、沿刃扫一道白光、枪口一朵火 */
  private drawWeaponFallback(): void {
    const W = UI.gauge.weapon.fallback;
    const kick = this.recoilT > 0 ? UI.gauge.weapon.recoilPx : 0;
    if (this.gBlade) {
      const g = this.gBlade;
      g.clear();
      const frames = W.frames;
      const k = this.morph.pos / Math.max(1, frames - 1);
      const len = Math.round(W.barrelLen * k);
      if (len > 0) {
        const [tx, ty] = W.tip;
        const x = tx - 3 - kick;
        this.box(g, x, ty - 2, len + 3, 5, 0x0c0a0a);
        this.box(g, x, ty - 1, len + 3, 3, 0x4a4650);
        this.box(g, x, ty - 1, len + 3, 1, 0x9a96a4);
        // 枪口：一圈亮边 + 黑洞
        if (k >= 1) {
          this.box(g, x + len + 2, ty - 2, 2, 5, 0x6a6672);
          this.box(g, x + len + 3, ty, 1, 1, 0x000000);
        }
      }
    }
    if (this.glintT > 0 && !this.glintSpr) {
      const p = 1 - this.glintT / W.glintSec;
      const span = W.tip[0] - W.from;
      const head = W.from + Math.round(span * p);
      // 一道亮光沿着上下两条刃扫过去，光头最白、后面拖一段淡黄
      for (const y of W.edges) {
        const tail = Math.max(W.from, head - 12);
        this.box(this.g, tail, y, Math.max(1, head - tail - 3), 1, 0xffd878);
        this.box(this.g, Math.max(W.from, head - 3), y - 1, Math.min(4, head - W.from + 1), 2, 0xffffff);
      }
      if (p > 0.7) this.box(this.g, W.tip[0] - 1, W.tip[1] - 1, 2, 2, 0xffffff);
    }
    if (this.muzzleT > 0 && !this.muzzleSpr) {
      const p = 1 - this.muzzleT / W.muzzleSec;
      const mx = W.tip[0] + W.barrelLen + 1 - kick;
      const my = W.tip[1];
      if (p < 0.34) {
        this.box(this.g, mx, my - 3, 5, 7, 0xffd878);
        this.box(this.g, mx + 1, my - 2, 6, 5, 0xffffff);
        this.box(this.g, mx + 6, my - 1, 3, 3, 0xffd878);
      } else if (p < 0.67) {
        this.box(this.g, mx + 2, my - 2, 4, 5, 0xf8882c);
        this.box(this.g, mx + 3, my - 1, 2, 3, 0xffd878);
      } else {
        this.box(this.g, mx + 5, my - 3, 1, 1, 0xf8882c);
        this.box(this.g, mx + 7, my + 1, 1, 1, 0xbe481a);
        this.box(this.g, mx + 3, my + 3, 1, 1, 0xbe481a);
      }
    }
  }

  /** 按美术像素画一个方块（相对左上角） */
  private box(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, color: number): void {
    const s = PIXEL.scale;
    g.fillStyle(color, 1).fillRect(this.x0 + Math.round(x) * s, this.y0 + Math.round(y) * s, w * s, h * s);
  }

  /** 实心圆，一行一行铺（落在美术像素格上） */
  private disc(g: Phaser.GameObjects.Graphics, cx: number, cy: number, r: number, color: number): void {
    for (let dy = -r; dy < r; dy++) {
      const hw = Math.floor(Math.sqrt(r * r - (dy + 0.5) * (dy + 0.5)) + 0.5);
      if (hw > 0) this.box(g, cx - hw, cy + dy, hw * 2, 1, color);
    }
  }

  /** ② 表顶的火：按固定节拍一步步算（一步一张新的像素画），再飘几颗火星 */
  private stepFire(dt: number, st: GaugeState): void {
    const G = UI.gauge;
    const FI = G.fire;
    const gi = Math.max(0, Math.min(FI.source.length - 1, st.gear - 1));
    const burning = !st.locked && FI.source[gi] > 0;
    const boost = st.warn ? FI.warnBoost : 0;
    this.fireAcc += dt * FI.stepsPerSec;
    let stepped = false;
    while (this.fireAcc >= 1) {
      this.fireAcc -= 1;
      this.fire.step(burning ? Math.min(1, FI.source[gi] + boost) : 0, burning ? FI.sourceWidth[gi] : 0, burning ? FI.decay[gi] : FI.dieDecay, FI.taper);
      stepped = true;
    }
    // 火星：从火里往上飘，一格一格地走
    if (burning) {
      this.sparkAcc += dt * FI.sparksPerSec[gi];
      while (this.sparkAcc >= 1) {
        this.sparkAcc -= 1;
        const top = this.fire.height();
        if (top <= 2) break;
        this.sparks.push({ x: this.fireX + FI.w / 2 + (this.rand() - 0.5) * FI.sourceWidth[gi], y: this.fireY + FI.h - top * (0.4 + 0.5 * this.rand()), vx: (this.rand() - 0.5) * 10, life: 0.5 + 0.5 * this.rand(), t: 0 });
      }
    }
    for (let i = this.sparks.length - 1; i >= 0; i--) {
      const p = this.sparks[i];
      p.t += dt;
      p.y -= FI.sparkRise * dt;
      p.x += p.vx * dt;
      if (p.t >= p.life) this.sparks.splice(i, 1);
    }
    // 烟：火舌最高处一团团冒出来（火越高冒得越勤）
    const top = this.fire.height();
    this.smoke.update(dt, burning && top > 4 ? FI.smokePerSec[gi] : 0, this.fireX + FI.w / 2, this.fireY + FI.h - top);
    if (!stepped && this.sparks.length === 0 && !this.smoke.active && dt <= 0) return;
    // 重画
    const g = this.gFire;
    g.clear();
    const tones = FEEL.slash.tones[Math.max(0, Math.min(FEEL.slash.tones.length - 1, st.gear - 1))];
    this.smoke.draw((x, y, w, h, c) => this.box(g, x, y, w, h, c));
    for (let y = 0; y < FI.h; y++) {
      let run = -1;
      let start = 0;
      for (let x = 0; x <= FI.w; x++) {
        const tone = x < FI.w ? fireTone(this.fire.at(x, y), FI.levels) : -1;
        if (tone !== run) {
          if (run >= 0) this.box(g, this.fireX + start, this.fireY + y, x - start, 1, tones[Math.min(tones.length - 1, run)]);
          run = tone;
          start = x;
        }
      }
    }
    for (const p of this.sparks) {
      const k = p.t / p.life;
      this.box(g, p.x, p.y, 1, 1, k < 0.3 ? tones[0] : k < 0.65 ? tones[1] : tones[2]);
    }
  }

  /** 按住 Shift 蓄力：下一颗小灯从下往上涨 */
  private drawCharge(st: GaugeState): void {
    const G = UI.gauge;
    const bars = gearBars(G.gears, st.gear, st.maxGear, st.hold, st.locked);
    for (let i = 0; i < bars.length; i++) {
      if (bars[i].charge <= 0) continue;
      const [x, y, w, h] = this.bars[i];
      const fill = chargeHeight(bars[i].charge, h);
      this.box(this.g, x, y + h - fill, w, fill, G.chargeColor);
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
      const zero = st.gear === 0 && !st.locked;
      const total = this.digitImg.texture.frameTotal - 1;
      // 美术在第 11 帧加了「0」（共 12 帧）；没有这一帧的老图用像素字顶
      const zeroFrame = total >= 12 ? 11 : -1;
      this.digitImg.setVisible(!zero || zeroFrame >= 0);
      this.zeroText?.obj.setVisible(zero && zeroFrame < 0);
      // 原来那 11 帧（1–5 档、过渡、锁死）照旧按 11 帧算，第 12 帧是加出来的 0
      const base = zeroFrame >= 0 ? 11 : total;
      this.digitImg.setFrame(zero && zeroFrame >= 0 ? zeroFrame : digitFrame(st.gear, base, { locked: st.locked, blink: lockBlink, rolling: this.rollT > 0, from: this.rollFrom }));
    }
    if (this.gearsImg) this.gearsImg.setFrame(st.locked ? 0 : Math.max(0, Math.min(G.gears, st.gear)));
    for (let i = 0; i < this.sealImgs.length; i++) this.sealImgs[i].setVisible(i + 1 > st.maxGear);
    // 外框烧红：快过热时跟着灯一起闪，锁死时常亮
    this.glowImg?.setVisible(st.locked || flash);
  }

  /** 图还没到时的占位：一只圆表，全用整格的方块拼 */
  private drawFallback(st: GaugeState, flash: boolean, lockBlink: boolean): void {
    const G = UI.gauge;
    const F = G.fallback;
    const C = F.colors;
    const D = F.dial;
    const g = this.g;
    // ③ 表盘：深色描边 → 黄铜外圈（过热时闪红）→ 放热量灯的暗槽 → 一道细的内圈 → 表面
    this.disc(g, D.cx, D.cy, D.r + 1, C.outline);
    this.disc(g, D.cx, D.cy, D.r, st.locked && lockBlink ? C.lock : C.rim);
    this.disc(g, D.cx, D.cy, D.channel, C.channel);
    this.disc(g, D.cx, D.cy, D.face + 1, C.rimDark);
    this.disc(g, D.cx, D.cy, D.face, C.plate);
    // ④ 外圈上的一圈分段灯
    const lit = litSegments(st.heatFrac, G.segments);
    for (let i = 0; i < G.segments; i++) {
      const a = ((D.startDeg + ((D.endDeg - D.startDeg) * (i + 0.5)) / G.segments) * Math.PI) / 180;
      const on = i < lit;
      const zone = i < F.zones[0] ? 0 : i < F.zones[1] ? 1 : 2;
      const color = !on ? C.off : flash ? 0xffffff : C.seg[zone];
      this.box(g, D.cx + Math.cos(a) * D.lamps - D.lamp / 2, D.cy + Math.sin(a) * D.lamps - D.lamp / 2, D.lamp, D.lamp, color);
    }
    // ⑤ 档位数字
    this.digitText!.set(st.locked ? (lockBlink ? 'X' : ' ') : String(st.gear)).color(st.locked ? C.lock : this.rollT > 0 ? 0xffffff : C.digit);
    // ⑥ 数字下面一排档位小灯
    const bars = gearBars(G.gears, st.gear, st.maxGear, st.hold, st.locked);
    for (let i = 0; i < bars.length; i++) {
      const [x, y, w, h] = this.bars[i];
      const b = bars[i];
      this.box(g, x - 1, y - 1, w + 2, h + 2, C.groove);
      if (b.state === 'sealed') this.box(g, x, y + Math.floor(h / 2), w, 1, C.sealed);
      else if (b.state === 'lit') {
        this.box(g, x, y, w, h, C.gear[Math.min(C.gear.length - 1, i)]);
        if (b.current) this.box(g, x, y, w, 1, 0xffffff);
      } else this.box(g, x, y, w, h, C.off);
    }
  }
}

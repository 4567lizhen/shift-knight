import Phaser from 'phaser';
import { UI } from '../data/hud';
import { FEEL } from '../data/feel';
import { PIXEL } from '../data/pixel';
import { ART } from './assets';
import { PxText } from './pixelFont';
import { SpriteOutline } from './spriteOutline';
import { artBox } from './hudLayout';
import { fireTone } from '../rules/pixelFire';
import { NoiseFire } from '../rules/noiseFire';
import { FireSmoke } from './fireSmoke';
import { CogTicker } from '../rules/gauge';
import { comboHeat, comboTier } from '../rules/progression';

/**
 * 右上角的连击数（UI.combo；2026-11-25 Jacky：「参考过热挡位条的美术风格。在屏幕右上角添加当前人物的连击数，
 * 并且在不同等级的连击数下给出逐级递增的视觉效果。玩家受到伤害之后连击数清零」）。
 * 分层，从下往上：框后面的齿轮（第 2 档起转）→ 顶上的火（第 3 档起烧，按像素逐帧算，和档位表顶上的火同一套）→ 铭牌 → 数字 + COMBO。
 * 美术的框（hud_px_combo，manifest 里给 digits 空位）到了就用图，档位叠加图 hud_px_combo_tier 第 n 帧 = 第 n 档；没到前代码画铭牌。
 */
/** 一行位图字真正有墨的那块（相对文字对象左上角，屏幕像素）：按字体里每个字的偏移和大小算，不含行高留白 */
function inkBox(o: Phaser.GameObjects.BitmapText): { x0: number; x1: number; y0: number; y1: number } {
  const fd = o.fontData;
  const k = o.scaleX * (o.fontSize / fd.size);
  let cur = 0;
  let x0 = Infinity;
  let x1 = -Infinity;
  let y0 = Infinity;
  let y1 = -Infinity;
  for (const ch of o.text) {
    const c = fd.chars[ch.charCodeAt(0)];
    if (!c) continue;
    if (c.width > 0 && c.height > 0) {
      x0 = Math.min(x0, cur + c.xOffset);
      x1 = Math.max(x1, cur + c.xOffset + c.width);
      y0 = Math.min(y0, c.yOffset);
      y1 = Math.max(y1, c.yOffset + c.height);
    }
    cur += (c as unknown as { xAdvance: number }).xAdvance + o.letterSpacing;
  }
  if (!Number.isFinite(x0)) return { x0: 0, x1: o.width, y0: 0, y1: o.height };
  return { x0: x0 * k, x1: x1 * k, y0: y0 * k, y1: y1 * k };
}

export class ComboMeter {
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly gFire: Phaser.GameObjects.Graphics;
  /** 舷窗里的炉火、炉顶口的烟（画在框和档位叠加图上面、数字下面） */
  private readonly gInner: Phaser.GameObjects.Graphics;
  private readonly inner: NoiseFire;
  private innerAcc = 0;
  private flare = 0;
  private smoke: { x: number; y: number; vx: number; t: number; life: number; r: number }[] = [];
  /** 每种字号一个数字（PxText 的字号在建的时候定），用到哪个显示哪个 */
  private readonly nums = new Map<number, PxText>();
  private num: PxText;
  private readonly label: PxText;
  private readonly ghosts = new Map<number, PxText>();
  private ghost: PxText | null = null;
  private cogImg: Phaser.GameObjects.Image | null = null;
  private frameImg: Phaser.GameObjects.Image | null = null;
  private tierImg: Phaser.GameObjects.Image | null = null;
  /** 整个表外面一圈黑边（UI.combo.frameOutline）：框、齿轮、高档叠加图各一圈，每帧跟着原图走 */
  private readonly outlines: SpriteOutline[] = [];
  private readonly cog = new CogTicker(UI.combo.cogStepsPerSec.slice(1));
  private cogFrame = 0;
  private readonly fire: NoiseFire;
  private readonly topSmoke = new FireSmoke();
  private fireAcc = 0;
  private sparkAcc = 0;
  private sparks: { x: number; y: number; vx: number; t: number; life: number }[] = [];
  private seed = 91;
  private shown = 0;
  private tier = 0;
  private bumpT = 0;
  private flashT = 0;
  private breakT = -1;
  private breakFrom = 0;
  /** 数字中心（美术像素，屏幕坐标 / PIXEL.scale） */
  private cx = 0;
  private cy = 0;

  constructor(private readonly scene: Phaser.Scene, private readonly on: { tier?: (tier: number) => void; broke?: () => void } = {}) {
    const C = UI.combo;
    const s = PIXEL.scale;
    const W = scene.scale.width / s;
    this.fire = new NoiseFire(C.fire.w, C.fire.h, 23);
    const cogId = `${UI.gauge.id}_cog`;
    if (scene.textures.exists(cogId)) this.cogImg = scene.add.image(0, 0, cogId).setOrigin(0.5, 0.5).setScale(s).setVisible(false);
    this.gFire = scene.add.graphics();
    this.g = scene.add.graphics();
    const art = ART.get(C.id);
    if (scene.textures.exists(C.id) && art) {
      this.frameImg = scene.add.image(0, 0, C.id).setOrigin(1, 0).setScale(s).setVisible(false);
      if (scene.textures.exists(`${C.id}_tier`)) this.tierImg = scene.add.image(0, 0, `${C.id}_tier`).setOrigin(1, 0).setScale(s).setVisible(false);
    }
    // 叠放顺序：炉顶的火 → 框 → 档位叠加 → 舷窗里的炉火 → 数字
    this.gInner = scene.add.graphics();
    this.inner = new NoiseFire(C.furnace.r * 2, C.furnace.r * 2, 57);
    this.gFire.setDepth(0);
    this.frameImg?.setDepth(1);
    this.tierImg?.setDepth(2);
    // 黑边：都垫在框下面（叠加图的黑边也在框下面，只露出伸到框外的那部分，不在框里面描一道道黑线）；齿轮的在火下面
    const OC = C.frameOutline;
    const OW = C.frameOutlineWidth;
    if (this.cogImg) this.outlines.push(new SpriteOutline(scene, this.cogImg, OC, OW, -0.01));
    if (this.tierImg) this.outlines.push(new SpriteOutline(scene, this.tierImg, OC, OW, 0.985));
    if (this.frameImg) this.outlines.push(new SpriteOutline(scene, this.frameImg, OC, OW, 0.99));
    this.gInner.setDepth(3);
    this.g.setDepth(3);
    this.cx = W - C.margin - 26;
    this.cy = C.margin + 14;
    this.num = this.numAt(C.size[0]);
    this.label = new PxText(scene, 0, 0, C.label, { size: 1, color: C.labelColor, origin: [0.5, 0], font: 'body', outline: C.frameOutline });
    this.setVisible(false);
  }

  private rand(): number {
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) | 0;
    return (this.seed >>> 0) / 4294967296;
  }

  private numAt(size: number): PxText {
    let t = this.nums.get(size);
    if (!t) {
      // 2026-11-26 Jacky：先说「数字以外的东西不挡后面的火」（去掉了投影和压暗），再说「数字外面包一圈……不然被后面的火一冲就看不清」
      // → 字外面一圈深色描边（1 个美术像素），画在火上面，火只被数字和这圈边挡住
      t = new PxText(this.scene, 0, 0, '', { size, origin: [0.5, 0.5], font: 'title', outline: UI.combo.digitOutline, outlineWidth: UI.combo.digitOutlineWidth });
      t.setDepth(4);
      this.nums.set(size, t);
    }
    return t;
  }

  private ghostAt(size: number): PxText {
    let t = this.ghosts.get(size);
    if (!t) {
      // 断了往下掉的旧数字也包同样的黑边（透明度、显示都走 PxText，描边跟着）
      t = new PxText(this.scene, 0, 0, '', { size, color: UI.combo.breakColor, origin: [0.5, 0.5], font: 'title', outline: UI.combo.digitOutline, outlineWidth: UI.combo.digitOutlineWidth });
      t.setDepth(4);
      this.ghosts.set(size, t);
    }
    return t;
  }

  private setVisible(v: boolean): void {
    for (const t of this.nums.values()) t.setVisible(v && t === this.num);
    this.label.setVisible(v);
  }

  /** dt：真实时间（暂停、升级卡时传 0）。count：现在的连击数 */
  /** 四件一起闪（HudPulse）用的主图（舷窗框；没有美术图时空） */
  get pulseTargets(): Phaser.GameObjects.Image[] {
    return this.frameImg && this.frameImg.visible ? [this.frameImg] : [];
  }

  update(dt: number, count: number): void {
    const C = UI.combo;
    const s = PIXEL.scale;
    // 断了：count 从大掉到 0
    if (count < this.shown && this.shown >= C.showFrom) {
      this.breakT = 0;
      this.breakFrom = this.shown;
      this.ghost?.setVisible(false);
      this.ghost = this.ghostAt(C.size[this.tier]);
      this.on.broke?.();
      this.snuff();
    }
    if (count > this.shown) {
      this.bumpT = C.bumpSec;
      this.kick(Math.min(count - this.shown, 5), comboTier(count, C.thresholds));
    }
    const tier = count >= C.showFrom ? comboTier(count, C.thresholds) : 0;
    if (tier > this.tier) {
      this.flashT = C.flashSec;
      this.on.tier?.(tier);
    }
    this.tier = tier;
    this.shown = count;
    this.bumpT = Math.max(0, this.bumpT - dt);
    this.flashT = Math.max(0, this.flashT - dt);

    const visible = count >= C.showFrom;
    const size = C.size[tier];
    this.num = this.numAt(size);
    this.setVisible(visible);
    const color = this.flashT > 0 ? 0xffffff : C.colors[tier];
    const bump = this.bumpT > 0 ? C.bumpPx : 0;
    const text = `${count}`;
    const W = this.scene.scale.width / s;
    const g = this.g;
    g.clear();
    if (this.frameImg) {
      this.layoutArt(dt, visible, text, color, bump, tier, W);
    } else {
      this.layoutPlate(dt, visible, text, color, bump, tier, W);
    }

    // 断了：旧数字变红、往下掉、几步消失
    if (this.breakT >= 0) {
      this.breakT += dt;
      const step = Math.floor(this.breakT / C.breakStepSec);
      if (step >= C.breakSteps || !this.ghost) {
        this.breakT = -1;
        this.ghost?.setVisible(false);
      } else {
        this.ghost.setVisible(true).setAlpha(1 - step / C.breakSteps);
        this.ghost.set(`${this.breakFrom}`).at(this.cx * s, (this.cy + step * 2) * s);
        // 断了以后铭牌已经收起来了：鬼影贴着屏幕右边往下掉
        if (count < C.showFrom) this.ghost.at((this.scene.scale.width / s - C.margin - Math.ceil(this.ghost.width / s) / 2 - C.plate.padX) * s, (C.margin + C.fireRoom + 8 + step * 2) * s);
      }
    }
    for (const o of this.outlines) o.sync();
  }

  private box(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, color: number): void {
    const s = PIXEL.scale;
    g.fillStyle(color, 1).fillRect(Math.round(x) * s, Math.round(y) * s, w * s, h * s);
  }

  /** 没有美术框时：代码画的铭牌（原来的样子） */
  private layoutPlate(dt: number, visible: boolean, text: string, color: number, bump: number, tier: number, W: number): void {
    const C = UI.combo;
    const s = PIXEL.scale;
    // 排版：铭牌顶边固定（上面留出火的位置），右边贴屏幕右边；按字形实际占的格子算大小（字体自带的行高不算）
    const P = C.plate;
    let numW = 0;
    let numH = 0;
    let offY = 0;
    if (visible) {
      this.num.set(text).color(color).at(0, 0);
      const b = this.num.obj.getTextBounds(true).global;
      numW = Math.ceil(b.width / s);
      numH = Math.ceil(b.height / s);
      offY = Math.round((b.y - this.num.obj.y) / s);
    }
    const labelH = Math.ceil(this.label.obj.height / s);
    const pw = Math.max(40, numW + P.padX * 2);
    const ph = P.padY + numH + 2 + labelH + P.padY;
    const px = W - C.margin - pw;
    const py = C.margin + C.fireRoom;
    this.cx = px + pw / 2;
    this.cy = py + P.padY + numH / 2;
    if (visible) {
      // PxText 的锚点是 0.5：先算出字形顶边要落在哪，再反推
      const top = py + P.padY - bump;
      this.num.at(this.cx * s, (top - offY + Math.ceil(this.num.obj.height / s) / 2) * s);
      this.label.at(this.cx * s, (py + P.padY + numH + 1) * s);
    }

    // 铭牌 / 美术框
    const g = this.g;
    if (visible) {
      if (this.frameImg) {
        this.frameImg.setVisible(true).setPosition((px + pw) * s, py * s);
        if (this.tierImg) this.tierImg.setVisible(tier > 0).setPosition((px + pw) * s, py * s).setFrame(Math.max(0, tier - 1));
      } else {
        this.plate(g, px, py, pw, ph, tier);
      }
    } else {
      this.frameImg?.setVisible(false);
      this.tierImg?.setVisible(false);
    }

    // 齿轮：第 2 档起在铭牌左上角后面转
    if (this.cogImg) {
      const on = visible && tier >= 2;
      this.cogImg.setVisible(on);
      if (on) {
        this.cogFrame = (this.cogFrame + this.cog.update(dt, tier, false)) % Math.max(1, this.cogImg.texture.frameTotal - 1);
        this.cogImg.setFrame(this.cogFrame).setPosition((px + 2) * s, (py + 4) * s);
        this.cogImg.setTint(tier >= 4 ? 0xff9a6a : 0xffffff);
      }
    }

    // 顶上的火
    this.stepFire(dt, visible ? tier : 0, px + pw / 2, py);

  }

  /**
   * 美术的「炉门舷窗」框（hud_px_combo，Jacky 2026-11-25 选样图 ③）：右上角贴边，数字放进 manifest 给的 digits 空位（放不下就换小一号字），
   * 档位叠加图 hud_px_combo_tier 第 n−1 帧 = 第 n 档，火从 vent（炉顶冠形口）往上窜。框自己有装饰，不再画齿轮和 COMBO 字
   */
  private layoutArt(dt: number, visible: boolean, text: string, color: number, bump: number, tier: number, W: number): void {
    const C = UI.combo;
    const s = PIXEL.scale;
    const art = ART.get(C.id)!;
    const fw = this.frameImg!.width;
    // 看得见的轮廓（连代码画的 1 格黑边）贴右上角，留 UI.inset
    const box = artBox(this.scene, C.id, 1);
    const artRight = C.useInset ? UI.inset + box[2] - fw : C.artRight;
    const top = C.useInset ? UI.inset - box[1] : C.artTop;
    const left = W - artRight - fw;
    this.frameImg!.setVisible(visible).setPosition((W - artRight) * s, top * s);
    this.tierImg?.setVisible(visible && tier > 0).setPosition((W - artRight) * s, top * s).setFrame(Math.max(0, tier - 1));
    this.label.setVisible(false);
    this.cogImg?.setVisible(false);
    const [dx, dy, dw, dh] = (art as unknown as { digits?: [number, number, number, number] }).digits ?? [fw / 2 - 16, 40, 32, 16];
    // 数字放在舷窗正中（manifest window 的圆心；没有就用数字空位的中心）
    const win = (art as unknown as { window?: [number, number, number] }).window;
    this.cx = left + (win ? win[0] : dx + dw / 2);
    this.cy = top + (win ? win[1] : dy + dh / 2);
    if (visible) {
      // 放得进空位的最大字号
      for (const size of [2, 1]) {
        this.num = this.numAt(size);
        this.setVisible(true);
        this.label.setVisible(false);
        this.num.set(text).color(color).at(0, 0);
        if (this.num.obj.getTextBounds(true).global.width / s <= dw + 2) break;
      }
      // 按字形真正有墨的那块居中（字体的行高下面还留着一截空，按整个框居中数字会偏上）
      const ink = inkBox(this.num.obj);
      const o = this.num.obj;
      this.num.at(this.cx * s - (ink.x0 + ink.x1) / 2 + o.width / 2, (this.cy - bump) * s - (ink.y0 + ink.y1) / 2 + o.height / 2);
      // 原来数字那块的火压暗两档（烟熏玻璃），2026-11-26 Jacky：「不要让数字本身以外的任何东西挡住火焰特效」→ 不压暗
      this.digitBox = null;
    }
    const vent = (art as unknown as { vent?: [number, number] }).vent ?? [fw / 2, 0];
    this.ventX = left + vent[0];
    this.ventY = top + vent[1];
    this.stepFire(dt, visible ? tier : 0, this.ventX, this.ventY);
    const wr = win ? win : [dx + dw / 2, dy + dh / 2, 20];
    this.stepInner(dt, visible ? this.shown : 0, tier, left + wr[0], top + wr[1]);
  }

  private ventX = 0;
  private digitBox: [number, number, number, number] | null = null;
  private ventY = 0;

  /** 每杀一只：炉火猛地一窜、炉顶口崩几颗火星 */
  private kick(kills: number, tier: number): void {
    const F = UI.combo.furnace;
    this.flare = Math.min(1, this.flare + F.flare * Math.min(2, kills));
    const n = F.ventSparks[Math.min(F.ventSparks.length - 1, tier)];
    for (let i = 0; i < n; i++) {
      this.sparks.push({ x: this.ventX + (this.rand() - 0.5) * 6, y: this.ventY - 1, vx: (this.rand() - 0.5) * 24, life: 0.35 + 0.4 * this.rand(), t: 0 });
    }
  }

  /** 断了：炉火一下子闷灭（只剩几格余烬自己凉掉），炉顶口冒一串烟 */
  private snuff(): void {
    const F = UI.combo.furnace;
    this.flare = 0;
    this.inner.clear();
    for (let i = 0; i < F.smoke.puffs; i++) {
      this.smoke.push({ x: this.ventX + (this.rand() - 0.5) * 6, y: this.ventY - this.rand() * 4, vx: (this.rand() - 0.3) * 10, t: -i * 0.06, life: F.smoke.life[0] + this.rand() * (F.smoke.life[1] - F.smoke.life[0]), r: 3 + Math.floor(this.rand() * 2) });
    }
  }

  /**
   * 舷窗里的炉火：按像素一步步算的火（和炉顶、档位表的火同一套），底边是火源，只画在舷窗里面那个圆里（炉膛）；
   * 旺度 = comboHeat(连击数) + 每杀一只的猛窜。颜色按现在的档取刀光那套色阶。炉顶口的烟也画在这层
   */
  private stepInner(dt: number, count: number, tier: number, wx: number, wy: number): void {
    const C = UI.combo;
    const F = C.furnace;
    this.flare = Math.max(0, this.flare - F.flareDecayPerSec * dt);
    const base = comboHeat(count, C.thresholds, F.levels);
    const h = base > 0 ? Math.min(1, base + this.flare) : 0;
    const lerp = (r: readonly [number, number]): number => r[0] + (r[1] - r[0]) * h;
    const R = F.r;
    this.innerAcc += dt * F.stepsPerSec;
    let stepped = false;
    while (this.innerAcc >= 1) {
      this.innerAcc -= 1;
      this.inner.step(h > 0 ? lerp(F.source) : 0, h > 0 ? lerp(F.width) * R * 2 : 0, h > 0 ? lerp(F.decay) : 0.3, F.taper);
      stepped = true;
    }
    for (let i = this.smoke.length - 1; i >= 0; i--) {
      const p = this.smoke[i];
      p.t += dt;
      if (p.t < 0) continue;
      p.y -= F.smoke.rise * dt;
      p.x += p.vx * dt;
      if (p.t >= p.life) this.smoke.splice(i, 1);
    }
    if (!stepped && this.smoke.length === 0) return;
    const g = this.gInner;
    g.clear();
    const tones = FEEL.slash.tones[Math.min(FEEL.slash.tones.length - 1, Math.max(0, tier))];
    const levels = UI.gauge.fire.levels;
    const ox = Math.round(wx - R);
    const oy = Math.round(wy - R);
    for (let y = 0; y < R * 2; y++) {
      // 这一行在圆里的那一段
      const dyc = y + 0.5 - R;
      const half = Math.sqrt(Math.max(0, R * R - dyc * dyc));
      const x0 = Math.ceil(R - half);
      const x1 = Math.floor(R + half);
      let run = -1;
      let start = x0;
      const db = this.digitBox;
      const rowIn = !!db && oy + y >= db[1] && oy + y < db[3];
      for (let x = x0; x <= x1; x++) {
        let tone = x < x1 ? fireTone(this.inner.at(x, y), levels) : -1;
        if (tone >= 0 && rowIn && ox + x >= db![0] && ox + x < db![2]) tone = tone + 2 < levels.length ? tone + 2 : -1;
        if (tone !== run) {
          if (run >= 0) this.box(g, ox + start, oy + y, x - start, 1, tones[Math.min(tones.length - 1, run)]);
          run = tone;
          start = x;
        }
      }
    }
    const SM = F.smoke;
    for (const p of this.smoke) {
      if (p.t < 0) continue;
      const k = p.t / p.life;
      const c = SM.colors[Math.min(SM.colors.length - 1, Math.floor(k * SM.colors.length))];
      // 烟团越往上越大、越暗（几步跳，不平滑）
      const r = p.r + Math.floor(k * 3);
      this.box(g, p.x - r / 2, p.y - r / 2, r, r, c);
    }
  }

  /** 代码画的铭牌：深色底 + 黄铜边，两头削角；第 1 档起四角铆钉，第 4 档起边烧红 */
  private plate(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, tier: number): void {
    const P = UI.combo.plate;
    const rim = tier >= 4 ? 0xc0461c : P.rim;
    this.box(g, x + 2, y - 1, w - 4, h + 2, P.outline);
    this.box(g, x, y + 1, w, h - 2, P.outline);
    this.box(g, x + 2, y, w - 4, h, rim);
    this.box(g, x + 1, y + 1, w - 2, h - 2, rim);
    this.box(g, x + 2, y, w - 4, 1, P.rimHi);
    this.box(g, x + 3, y + 2, w - 6, h - 4, P.fill);
    if (tier >= 1) {
      for (const [rx, ry] of [[x + 2, y + 2], [x + w - 3, y + 2], [x + 2, y + h - 3], [x + w - 3, y + h - 3]]) this.box(g, rx, ry, 1, 1, P.rivet);
    }
  }

  private stepFire(dt: number, tier: number, midX: number, topY: number): void {
    const FI = UI.combo.fire;
    const burning = FI.source[tier] > 0;
    this.fireAcc += dt * FI.stepsPerSec;
    let stepped = false;
    while (this.fireAcc >= 1) {
      this.fireAcc -= 1;
      this.fire.step(burning ? FI.source[tier] : 0, burning ? FI.sourceWidth[tier] : 0, burning ? FI.decay[tier] : 0.25, FI.taper);
      stepped = true;
    }
    const fx = Math.round(midX - FI.w / 2);
    const fy = topY - FI.h + 2;
    if (burning) {
      this.sparkAcc += dt * FI.sparksPerSec[tier];
      while (this.sparkAcc >= 1) {
        this.sparkAcc -= 1;
        const top = this.fire.height();
        if (top <= 2) break;
        this.sparks.push({ x: fx + FI.w / 2 + (this.rand() - 0.5) * FI.sourceWidth[tier], y: fy + FI.h - top * (0.4 + 0.5 * this.rand()), vx: (this.rand() - 0.5) * 10, life: 0.5 + 0.5 * this.rand(), t: 0 });
      }
    }
    for (let i = this.sparks.length - 1; i >= 0; i--) {
      const p = this.sparks[i];
      p.t += dt;
      p.y -= 30 * dt;
      p.x += p.vx * dt;
      if (p.t >= p.life) this.sparks.splice(i, 1);
    }
    const top = this.fire.height();
    this.topSmoke.update(dt, burning && top > 4 ? FI.smokePerSec[tier] : 0, fx + FI.w / 2, fy + FI.h - top);
    if (!stepped && dt > 0 && this.sparks.length === 0 && !this.topSmoke.active) return;
    const g = this.gFire;
    g.clear();
    const tones = FEEL.slash.tones[Math.min(FEEL.slash.tones.length - 1, Math.max(0, tier))];
    const levels = UI.gauge.fire.levels;
    this.topSmoke.draw((x: number, y: number, w: number, h: number, c: number) => this.box(g, x, y, w, h, c));
    for (let y = 0; y < FI.h; y++) {
      let run = -1;
      let start = 0;
      for (let x = 0; x <= FI.w; x++) {
        const tone = x < FI.w ? fireTone(this.fire.at(x, y), levels) : -1;
        if (tone !== run) {
          if (run >= 0) this.box(g, fx + start, fy + y, x - start, 1, tones[Math.min(tones.length - 1, run)]);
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
}

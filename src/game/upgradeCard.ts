import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { PxText } from './pixelFont';
import type { UpgradeChoice } from '../rules/upgrades';
import type { UpgradeLook } from './backpacks/look';

/** [左, 上, 宽, 高]，美术像素，相对卡框左上 */
type Box = [number, number, number, number];

/**
 * manifest 里 ui_card_frame 记的各个空位（美术像素，相对卡框左上）。圆心按像素的角算：第 x 格占 [x, x+1)，
 * 所以偶数宽的灯座圆心落在两格中间（x.0），奇数宽的落在格子正中（x.5）
 */
interface FrameSlots {
  /** 中间放背包 / 改造图标的窗口 */
  window: Box;
  /** 下面放说明的面板 */
  text: Box;
  /** 铭牌左边的宝石座 [圆心 x, 圆心 y, 半径] */
  gem: [number, number, number];
  /** 铭牌右边的灯座圆心 */
  lamps: [number, number][];
  /** 灯座半径 */
  lampR: number;
  /** 压力表 [表针轴心 x, 轴心 y, 表针长] */
  gauge: [number, number, number];
}

const DEFAULT_SLOTS: FrameSlots = {
  window: [14, 66, 110, 105],
  text: [12, 184, 114, 52],
  gem: [43, 49.5, 6],
  lamps: [[74.5, 49.5], [86.5, 49.5], [97.5, 49.5]],
  lampR: 2.5,
  gauge: [69, 21, 9],
};

/** 三张卡面美术（卡框、背包剖面、徽章）都到了才用新卡；缺一张就退回 HudScene 里代码画的旧卡 */
export function cardArtReady(scene: Phaser.Scene): boolean {
  const C = UI.card;
  return scene.textures.exists(C.frameId) && scene.textures.exists(C.backpackId) && scene.textures.exists(C.glyphId);
}

/** 卡框的美术尺寸（美术像素） */
export function cardArtSize(scene: Phaser.Scene): { w: number; h: number } {
  const f = scene.textures.get(UI.card.frameId).get();
  return { w: f.width, h: f.height };
}

const mix = (a: number, b: number, k: number): number => {
  const ca = Phaser.Display.Color.IntegerToRGB(a);
  const cb = Phaser.Display.Color.IntegerToRGB(b);
  return Phaser.Display.Color.GetColor(
    Math.round(ca.r + (cb.r - ca.r) * k),
    Math.round(ca.g + (cb.g - ca.g) * k),
    Math.round(ca.b + (cb.b - ca.b) * k),
  );
};

/**
 * 一张升级卡（2026-11-27 Jacky 选 B：铁板铆钉框 + 顶上一只压力表；卡中间是骑士背包的剖面图，按升级类别点亮对应部件；
 * 核心属性再叠一个小徽章；机械改造卡放改造图标）。模块化：同一个框，换中间的图。
 * 美术：卡框 ui_card_frame、背包 ui_card_backpack（5 帧：全暗 / 变速箱 / 冷却 / 爆破 / 核心）、徽章 ui_card_glyphs（5 帧：伤害 / 范围 / 血量 / 拾取 / 回血）。
 * 代码画：铭牌上的类别宝石、等级灯（已有的常亮、这次拿到的那颗闪）、压力表的表针（选中时冲进红区抖着）、类别名、选中时的金边和抬起。
 * 外面一圈纯黑（UI 统一黑边）：卡框下面垫几份整块染黑、错开 1 个美术像素的副本；选中时贴着框换成金边，金边外面再一圈黑。
 */
export class UpgradeCard {
  readonly root: Phaser.GameObjects.Container;
  /** 鼠标碰的那块（卡框图） */
  readonly hit: Phaser.GameObjects.Image;
  private readonly edge: Phaser.GameObjects.Image[] = [];
  private readonly ring: Phaser.GameObjects.Image[] = [];
  private readonly edge2: Phaser.GameObjects.Image[] = [];
  private readonly needle: Phaser.GameObjects.Graphics;
  private readonly lamps: Phaser.GameObjects.Graphics;
  private readonly gem: Phaser.GameObjects.Graphics;
  private readonly slots: FrameSlots;
  private readonly color: number;
  private readonly baseY: number;
  private selected = false;
  private t = 0;
  private angle: number;
  private vel = 0;
  private drawnAngle = NaN;
  private drawnLamp = -1;
  private drawnGlint = -2;
  /** 底色（铭牌上灯座之间的铁板色），换灯数时盖掉原来的灯座 */
  private readonly plate: number;

  constructor(
    scene: Phaser.Scene,
    x: number,
    y: number,
    private readonly choice: UpgradeChoice,
    /** 类别色、类别名、徽章（按背包查，src/game/backpacks/look.ts） */
    look: UpgradeLook,
  ) {
    const C = UI.card;
    const s = PIXEL.scale;
    const art = ART.get(C.frameId) as unknown as Partial<FrameSlots> | undefined;
    this.slots = { ...DEFAULT_SLOTS, ...(art ?? {}) };
    this.color = look.color;
    this.baseY = y;
    this.angle = C.needle.rest;
    const parts: Phaser.GameObjects.GameObject[] = [];

    // 黑边 / 金边：卡框整块染色的副本，错开 1、2 个美术像素
    const copy = (dx: number, dy: number, tint: number) =>
      scene.add.image(dx * s, dy * s, C.frameId).setOrigin(0).setScale(s).setTintFill(tint);
    for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) if ((dx || dy) && dx * dx + dy * dy <= 5) this.edge2.push(copy(dx, dy, 0x000000));
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) this.ring.push(copy(dx, dy, C.select.ring));
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) this.edge.push(copy(dx, dy, 0x000000));
    parts.push(...this.edge2, ...this.ring, ...this.edge);
    this.hit = scene.add.image(0, 0, C.frameId).setOrigin(0).setScale(s);
    parts.push(this.hit);

    const [wx, wy, ww, wh] = this.slots.window;
    const wcx = wx + ww / 2;
    // 窗口中间：机械改造放改造图标（32×32 放大 2 倍），其余放背包剖面（按类别点亮）
    const modIcon = `ui_mod_${choice.id}_${choice.nextLevel}`;
    const iconCy = wy + wh / 2 + C.iconDy;
    if (choice.route === 'mod' && scene.textures.exists(modIcon)) {
      const k = s * C.modIconScale;
      // 黑边只错开 1 个美术像素（2026-11-27 Jacky「icon 的描边太厚」：原来错开 1 个图标像素 = 2 格，加上图标自带、放大后也是 2 格的深色边，快 4 格粗）
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        if (dx || dy) parts.push(scene.add.image((wcx + dx) * s, (iconCy + dy) * s, modIcon).setScale(k).setTintFill(0x000000));
      }
      parts.push(scene.add.image(wcx * s, iconCy * s, modIcon).setScale(k));
    } else {
      const g = look.glyph;
      if (g !== undefined && scene.textures.get(C.glyphId).has(String(g))) {
        // 核心属性（伤害 / 范围 / 血量 / 拾取 / 回血 / 攻速）和变速箱 / 冷却 / 爆破三条路线：只放这一条的徽章，放大到和改造卡图标一样大
        // （2026-11-30 Jacky：「升级选择界面这些东西的升级并不直观，不如直接把背包去掉，然后只展示他们这些升级对应的这个标识」，三条路线「也换成徽章」；
        // 原来是背包剖面 + 右下角小徽章）。
        // 徽章自带 1 格纯黑描边，代码不再垫（2026-11-27 Jacky「icon 的描边太厚」）
        parts.push(scene.add.image(wcx * s, iconCy * s, C.glyphId, g).setScale(s * C.modIconScale));
      } else {
        // 徽章图里还没有这一帧（三条路线的图没到之前）：背包剖面，按类别点亮那一块
        const frame = look.cutaway ?? 0;
        parts.push(scene.add.image(wcx * s, iconCy * s, C.backpackId, frame).setScale(s));
      }
    }
    // 窗口顶上：升级名；窗口底下：类别名（类别色）
    parts.push(new PxText(scene, wcx * s, (wy + C.titleDy) * s, choice.title, { font: 'body', color: C.titleColor, origin: [0.5, 0], maxWidth: (ww - 6) * s, align: 1, edge: true }).obj);
    parts.push(new PxText(scene, wcx * s, (wy + wh - C.labelDy) * s, look.label, { font: 'body', color: this.color, origin: [0.5, 1], edge: true }).obj);
    // 下面的面板：说明
    const [tx, ty, tw, th] = this.slots.text;
    parts.push(new PxText(scene, (tx + tw / 2) * s, (ty + th / 2) * s, choice.desc, { font: 'body', color: C.descColor, origin: [0.5, 0.5], maxWidth: (tw - C.descPad * 2) * s, align: 1, edge: true, lineSpacing: C.descLineSpacing }).obj);

    this.plate = this.samplePlate(scene);
    this.gem = scene.add.graphics();
    this.lamps = scene.add.graphics();
    this.needle = scene.add.graphics();
    parts.push(this.gem, this.lamps, this.needle);

    this.root = scene.add.container(x, y, parts);
    this.root.setSize(this.hit.width * s, this.hit.height * s);
    this.setSelected(false);
    this.update(0);
  }

  setSelected(on: boolean): void {
    this.selected = on;
    const s = PIXEL.scale;
    for (const c of this.edge) c.setVisible(!on);
    for (const c of this.ring) c.setVisible(on);
    for (const c of this.edge2) c.setVisible(on);
    this.root.y = this.baseY - (on ? UI.card.select.lift * s : 0);
  }

  update(dt: number): void {
    const C = UI.card;
    this.t += dt;
    // 表针：弹簧往目标摆（会冲过头再回来）；选中时目标在红区，带一点抖
    const N = C.needle;
    const target = this.selected ? N.hot + Math.sin(this.t * N.trembleHz * Math.PI * 2) * N.tremble : N.rest;
    if (dt > 0) {
      const steps = Math.max(1, Math.ceil(dt / (1 / 120)));
      const h = dt / steps;
      for (let i = 0; i < steps; i++) {
        this.vel += (N.stiffness * (target - this.angle) - N.damping * this.vel) * h;
        this.angle += this.vel * h;
      }
    }
    const a = Math.round(this.angle);
    if (a !== this.drawnAngle) {
      this.drawnAngle = a;
      this.drawNeedle(a);
    }
    // 等级灯：这次拿到的那颗闪（选中时快一点）
    const hz = this.selected ? C.lamp.blinkHzSelected : C.lamp.blinkHz;
    const phase = Math.floor(this.t * hz * 2) % 2;
    if (phase !== this.drawnLamp) {
      this.drawnLamp = phase;
      this.drawLamps(phase === 0);
    }
    // 宝石：选中时一颗白光在上面转
    const glint = this.selected ? Math.floor(this.t * C.gemGlintHz) % 4 : -1;
    if (glint !== this.drawnGlint) {
      this.drawnGlint = glint;
      this.drawGem(glint);
    }
  }

  destroy(): void {
    this.root.destroy();
  }

  // ———————————————————— 代码画的小件（都按美术像素一格格画） ————————————————————

  /** 第 (x, y) 格（整数格号）涂一个美术像素 */
  private dot(g: Phaser.GameObjects.Graphics, x: number, y: number, color: number): void {
    const s = PIXEL.scale;
    g.fillStyle(color, 1).fillRect(x * s, y * s, s, s);
  }

  /** 圆心 (cx, cy)、半径 r 的实心圆，按格子中心是否落在圆里一格格涂；color 拿到格子中心离圆心的 (dx, dy) */
  private disc(g: Phaser.GameObjects.Graphics, cx: number, cy: number, r: number, color: (dx: number, dy: number) => number | null): void {
    for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++) {
      for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) {
        const dx = x + 0.5 - cx;
        const dy = y + 0.5 - cy;
        if (dx * dx + dy * dy > r * r + 0.01) continue;
        const c = color(dx, dy);
        if (c !== null) this.dot(g, x, y, c);
      }
    }
  }

  private drawNeedle(deg: number): void {
    const g = this.needle.clear();
    const [px, py, len] = this.slots.gauge;
    const r = (deg * Math.PI) / 180;
    const seen = new Set<string>();
    for (let k = 0; k <= len; k += 0.4) {
      const x = Math.floor(px + Math.cos(r) * k);
      const y = Math.floor(py + Math.sin(r) * k);
      const key = `${x},${y}`;
      if (seen.has(key)) continue;
      seen.add(key);
      this.dot(g, x, y, k > len - 2 ? UI.card.needle.tip : UI.card.needle.color);
    }
    // 轴心：一颗 2×2 的黄铜钉，外面一圈黑
    this.disc(g, px, py, 1.6, (dx, dy) => (Math.abs(dx) < 1 && Math.abs(dy) < 1 ? UI.card.needle.cap : UI.card.needle.color));
  }

  private drawLamps(on: boolean): void {
    const C = UI.card.lamp;
    const s = PIXEL.scale;
    const g = this.lamps.clear();
    const n = this.choice.maxLevel;
    const owned = this.choice.nextLevel - 1;
    const art = this.slots.lamps;
    let pos = art;
    let r = this.slots.lampR;
    const redo = n !== art.length;
    if (redo) {
      // 灯数和铭牌上画好的灯座数不一样（5 级的核心属性）：用铁板色盖掉原来的灯座（外圈 r+1），在同一段里重新排 n 颗小一号的
      const R = r + 1;
      const x0 = Math.floor(art[0][0] - R);
      const x1 = Math.ceil(art[art.length - 1][0] + R);
      const y0 = Math.floor(art[0][1] - R);
      const y1 = Math.ceil(art[0][1] + R);
      g.fillStyle(this.plate, 1).fillRect(x0 * s, y0 * s, (x1 - x0) * s, (y1 - y0) * s);
      r = C.smallR;
      const step = (x1 - x0 - (r + 1) * 2) / Math.max(1, n - 1);
      pos = Array.from({ length: n }, (_, i) => [Math.floor(x0 + r + 1 + i * step) + 0.5, art[0][1]] as [number, number]);
    }
    pos.forEach(([cx, cy], i) => {
      const lit = i < owned || (i === owned && on);
      const fresh = i === owned;
      const body = lit ? (fresh ? mix(this.color, 0xffffff, 0.35) : this.color) : C.off;
      // 重排的小灯自己画一圈灯座
      if (redo) this.disc(g, cx, cy, r + 1, () => C.socket);
      this.disc(g, cx, cy, r, (dx, dy) => {
        if (lit && dx < -0.4 && dy < -0.4 && dx + dy > -2.2) return mix(body, 0xffffff, 0.6);
        if (dx + dy > r * 0.7) return mix(body, 0x000000, 0.35);
        return body;
      });
    });
  }

  private drawGem(glint: number): void {
    const g = this.gem.clear();
    const [cx, cy, r] = this.slots.gem;
    const c = this.color;
    const rr = r - 1;
    this.disc(g, cx, cy, rr, (dx, dy) => {
      // 圆宝石：左上亮、右下暗，中间一道斜刻面
      if (dx + dy > rr * 0.75) return mix(c, 0x000000, 0.45);
      if (dx + dy < -rr * 0.75) return mix(c, 0xffffff, 0.45);
      if (Math.abs(dx - dy) < 0.8) return mix(c, 0xffffff, 0.18);
      return c;
    });
    // 固定的高光一格，选中时再有一颗白光沿边转
    const hx = Math.floor(cx - rr * 0.45);
    const hy = Math.floor(cy - rr * 0.45);
    this.dot(g, hx, hy, 0xffffff);
    if (glint >= 0) {
      const a = (glint / 4) * Math.PI * 2 - Math.PI * 0.75;
      const gx = Math.floor(cx + Math.cos(a) * (rr - 1.2));
      const gy = Math.floor(cy + Math.sin(a) * (rr - 1.2));
      this.dot(g, gx, gy, 0xffffff);
    }
  }

  /** 铭牌上灯座之间那块铁板的颜色（盖灯座用），读卡框贴图 */
  private samplePlate(scene: Phaser.Scene): number {
    const [a, b] = this.slots.lamps;
    const x = Math.floor((a[0] + (b ?? a)[0]) / 2);
    const y = Math.floor(a[1]);
    const p = scene.textures.getPixel(x, y, UI.card.frameId);
    return p ? Phaser.Display.Color.GetColor(p.red, p.green, p.blue) : 0x1e1a1f;
  }
}

import Phaser from 'phaser';
import { ENEMY_DEATH } from '../data/sprites';
import { DEPTH, ENEMY_GLOW, LIGHTING, PIXEL } from '../data/pixel';
import { ART } from './assets';
import { corpseAlpha, greyPixel, greyStep, launchAt, pickVariant, slideAt, variantId, type Launch } from '../rules/deaths';
import { ysort } from './lighting';

interface Body {
  spr: Phaser.GameObjects.Sprite;
  glow: Phaser.GameObjects.Sprite | null;
  tex: string;
  x: number;
  y: number;
  dir: number;
  slide: number;
  /** 还要等多久才开始倒（秒） */
  wait: number;
  /** 开始倒以后过了多久（秒） */
  t: number;
  /** 第几帧算「砸到地上」；砸地那一下报给调用方放声音 */
  land: number;
  landed: boolean;
  big: boolean;
  /** 播完了（停在最后一帧，成了尸体）、成了尸体以后过了多久 */
  done: boolean;
  corpseT: number;
  /** 尸体变灰：现在是第几步（-1 = 原色）、用哪张灰图（这只尸体那一帧的几步灰，第一次用到时算） */
  grey: number;
  greyTex: string | null;
  flashT: number;
  /** 先黑剪影还剩几秒（真实时间），到 0 换白 */
  impactT: number;
  /** 被炸飞：抛物线；null = 原地倒（只滑一小段） */
  launch: Launch | null;
  /**
   * 被炸飞的：等冲击环按真实时间（和环同步），在空中飞、播倒下动画按「真实时间 × 慢动作倍数」（不被卡帧拖住，跟着慢镜头慢）。
   * 落地成了尸体以后照常按世界时间
   */
  realtime: boolean;
  /** 这只多宽（屏幕像素，给空中的影子用） */
  r: number;
  keepColor: boolean;
}

export interface DeathSpawn {
  /** 这只怪的走路图编号（含 _elite）；死亡图 = 它 + ENEMY_DEATH.suffix（有几种死法就随机挑一种） */
  base: string;
  x: number;
  y: number;
  flipX: boolean;
  scale: number;
  /** 被打飞的方向（弧度）、滑多远（屏幕像素） */
  dir: number;
  slide: number;
  /** 晚多少秒才开始倒（冲击波还没推到） */
  delay: number;
  big: boolean;
  /** 倒下前白闪一下（设置里关了闪烁就不闪） */
  flash: boolean;
  /** 被炸飞（爆炸杀死的）；不给就是原地倒。被炸飞的按真实时间播（见 Body.realtime） */
  launch?: Launch | null;
  /** 这只怪的判定半径（屏幕像素），给空中的影子用 */
  r?: number;
  /** 尸体不变灰（村庄木头人的残骸：和活着的木头人一眼分得开，灰了反而脏） */
  keepColor?: boolean;
  /** 倒下前这段等待里保持白闪（砍死的；FEEL.juice.killHold） */
  holdWhite?: boolean;
  /** 先变黑剪影这么多秒（真实时间），再白（精英；FEEL.juice.impact） */
  impactSec?: number;
}

/**
 * 敌人倒下的动画（规则在 rules/deaths.ts，数在 ENEMY_DEATH）：怪死的那一刻把它换成一只「死亡精灵」，
 * 等冲击波推到 / 随机晚一两帧后播死亡图（<走路图编号>_death），前几帧顺着被打的方向滑一小段，播完停在最后一帧当尸体，
 * 留几秒后分几步消失。死亡精灵放在一个池子里，同时最多 maxBodies 只，满了就先收走最老的尸体。
 * 有 <编号>_death_glow 就同步播一层发光（眼睛、灯一闪一闪灭掉），画在光照上面。没有死亡图的怪返回 false，调用方照旧处理。
 * 同一种怪有几种死法（_death、_death2 … ，ENEMY_DEATH.variants）：每死一只随机挑一种，不和这种怪上一只一样。
 */
export class DeathFx {
  private bodies: Body[] = [];
  private pool: Body[] = [];
  /** 每种怪有哪几张死亡图（第一次用到时查一次）、上一只用的第几种 */
  private variants = new Map<string, string[]>();
  private lastPick = new Map<string, number>();

  constructor(private readonly scene: Phaser.Scene) {}

  get count(): number {
    return this.bodies.length;
  }

  has(base: string): boolean {
    return this.texturesFor(base).length > 0;
  }

  /** 这种怪有的死亡图（按 _death、_death2 … 的顺序，缺的跳过） */
  private texturesFor(base: string): string[] {
    let list = this.variants.get(base);
    if (!list) {
      list = [];
      for (let i = 0; i < ENEMY_DEATH.variants; i++) {
        const id = variantId(base, ENEMY_DEATH.suffix, i);
        if (this.scene.textures.exists(id)) list.push(id);
      }
      this.variants.set(base, list);
    }
    return list;
  }

  /** 收走 (x, y) 附近 r 以内的尸体（木头人原地重新立起来前，把那堆残骸收掉） */
  clearNear(x: number, y: number, r: number): void {
    for (let i = this.bodies.length - 1; i >= 0; i--) {
      const b = this.bodies[i];
      if (Math.hypot(b.x - x, b.y - y) <= r) this.release(i);
    }
  }

  spawn(o: DeathSpawn): boolean {
    const list = this.texturesFor(o.base);
    if (list.length === 0) return false;
    // 死法是纯画面，用独立的随机数，不占玩法的固定种子序列
    const pick = pickVariant(list.length, this.lastPick.get(o.base) ?? -1, Math.random());
    this.lastPick.set(o.base, pick);
    const tex = list[pick];
    // 满了：收走最老的尸体（还在倒的不收）
    if (this.bodies.length >= ENEMY_DEATH.maxBodies) {
      const i = this.bodies.findIndex((b) => b.done);
      if (i < 0) return false;
      this.release(i);
    }
    const b = this.pool.pop() ?? this.make(tex);
    const a = ART.get(tex);
    const frames = a?.frames ?? 1;
    const [ox, oy] = a?.origin ?? [0.5, 0.5];
    b.tex = tex;
    b.x = o.x;
    b.y = o.y;
    b.dir = o.dir;
    b.slide = o.slide;
    b.wait = Math.max(0, o.delay);
    b.t = 0;
    b.land = Math.max(0, (a?.land ?? frames - 2));
    b.landed = false;
    b.big = o.big;
    b.done = false;
    b.corpseT = 0;
    b.grey = -1;
    b.greyTex = null;
    b.flashT = ENEMY_DEATH.flashSec;
    b.launch = o.launch ?? null;
    b.realtime = b.launch !== null;
    b.r = o.r ?? 16;
    b.keepColor = o.keepColor ?? false;
    b.spr.anims.stop();
    b.spr.anims.timeScale = 1;
    b.glow?.anims.stop();
    b.spr.setTexture(tex, 0).setOrigin(ox, oy).setScale(o.scale).setFlipX(o.flipX).setAlpha(1).setVisible(true).setActive(true);
    b.spr.setPosition(snapTo(o.x), snapTo(o.y)).setDepth(ysort(o.y));
    b.impactT = o.impactSec ?? 0;
    if (b.impactT > 0) {
      b.spr.setTintFill(0x000000);
      b.flashT = b.impactT + (o.holdWhite ? b.wait : ENEMY_DEATH.flashSec);
    } else if (o.holdWhite) {
      b.spr.setTintFill(0xffffff);
      b.flashT = b.wait;
    } else if (o.flash && ENEMY_DEATH.flash) b.spr.setTintFill(0xffffff);
    else b.spr.clearTint();
    const glowTex = tex + ENEMY_GLOW.suffix;
    if (this.scene.textures.exists(glowTex)) {
      if (!b.glow) b.glow = this.scene.add.sprite(0, 0, glowTex).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
      b.glow.setTexture(glowTex, 0).setOrigin(ox, oy).setScale(o.scale).setFlipX(o.flipX).setAlpha(1).setVisible(true);
    } else {
      b.glow?.setVisible(false);
    }
    this.bodies.push(b);
    return true;
  }

  private make(tex: string): Body {
    const spr = this.scene.add.sprite(0, 0, tex);
    return { spr, glow: null, tex, x: 0, y: 0, dir: 0, slide: 0, wait: 0, t: 0, land: 0, landed: false, big: false, done: false, corpseT: 0, grey: -1, greyTex: null, flashT: 0, impactT: 0, launch: null, realtime: false, r: 16, keepColor: false };
  }

  private release(i: number): void {
    const b = this.bodies[i];
    b.spr.anims.stop();
    b.spr.setVisible(false).setActive(false);
    b.glow?.setVisible(false);
    this.bodies[i] = this.bodies[this.bodies.length - 1];
    this.bodies.pop();
    this.pool.push(b);
  }

  /**
   * dt：世界时间（卡帧、慢动作跟着停 / 慢）；realDt：真实时间（白闪、等冲击环用）；blastDt：真实时间 × 慢动作倍数（被炸飞的在空中用）。
   * 返回这一帧砸到地上的小怪、大怪各几只（给声音用），以及被炸飞的落地点（给扬尘用）
   */
  update(dt: number, realDt: number = dt, blastDt: number = realDt): { small: number; big: number; dust: { x: number; y: number; r: number; dir: number }[] } {
    const landed = { small: 0, big: 0, dust: [] as { x: number; y: number; r: number; dir: number }[] };
    const S = PIXEL.scale;
    // 动画全局跟着卡帧 / 慢动作变慢（anims.globalTimeScale）；被炸飞的换成只跟慢动作
    const blastScale = realDt > 0 ? blastDt / realDt : 1;
    const undo = blastScale / Math.max(0.02, this.scene.anims.globalTimeScale);
    for (let i = this.bodies.length - 1; i >= 0; i--) {
      const b = this.bodies[i];
      const live = b.realtime && !b.done;
      let step = live ? blastDt : dt;
      b.spr.anims.timeScale = live ? undo : 1;
      if (b.glow) b.glow.anims.timeScale = live ? undo : 1;
      if (b.impactT > 0) {
        b.impactT -= realDt;
        if (b.impactT <= 0) b.spr.setTintFill(0xffffff);
      }
      if (b.flashT > 0) {
        b.flashT -= realDt;
        if (b.flashT <= 0) b.spr.clearTint();
      }
      if (b.wait > 0) {
        const w = live ? realDt : dt;
        b.wait -= w;
        if (b.wait > 0) continue;
        step *= w > 0 ? -b.wait / w : 0; // 多出来的那一点时间算进这一帧
        b.wait = 0;
        const key = `${b.tex}:loop`;
        if (this.scene.anims.exists(key)) {
          b.spr.play({ key, repeat: 0 });
          if (b.glow && this.scene.anims.exists(`${b.tex}${ENEMY_GLOW.suffix}:loop`)) b.glow.play({ key: `${b.tex}${ENEMY_GLOW.suffix}:loop`, repeat: 0 });
        }
      }
      if (!b.done) {
        b.t += step;
        if (b.launch) {
          // 被炸飞：沿地面走一条先快后慢的线，同时往上抛一条抛物线
          const p = launchAt(b.t, b.launch);
          const x = b.x + Math.cos(b.dir) * p.d;
          const y = b.y + Math.sin(b.dir) * p.d;
          b.spr.setPosition(Math.round(x / S) * S, Math.round((y - p.h) / S) * S).setDepth(ysort(y));
          if (p.landed && !b.landed) {
            b.landed = true;
            if (b.big) landed.big++;
            else landed.small++;
            landed.dust.push({ x, y, r: b.r, dir: b.dir });
          }
          if (p.landed && !b.spr.anims.isPlaying) {
            b.done = true;
            b.spr.setDepth(DEPTH.actors - 0.003);
          }
          if (b.glow?.visible) b.glow.setPosition(b.spr.x, b.spr.y);
          continue;
        }
        const d = slideAt(b.t, b.slide, ENEMY_DEATH.slideSec);
        const x = b.x + Math.cos(b.dir) * d;
        const y = b.y + Math.sin(b.dir) * d;
        b.spr.setPosition(Math.round(x / S) * S, Math.round(y / S) * S).setDepth(ysort(y));
        const f = b.spr.anims.currentFrame?.index ?? 1;
        if (!b.landed && f - 1 >= b.land) {
          b.landed = true;
          if (b.big) landed.big++;
          else landed.small++;
        }
        if (!b.spr.anims.isPlaying && b.t > ENEMY_DEATH.slideSec) {
          // 播完了：停在最后一帧，落到地面那一层（活着的怪从上面走过）
          b.done = true;
          b.spr.setDepth(DEPTH.actors - 0.003);
          if (!b.landed) {
            b.landed = true;
            if (b.big) landed.big++;
            else landed.small++;
          }
        }
      } else {
        b.corpseT += step;
        // 变灰：换成这一帧的灰图（几步，一步一张）
        const gs = b.keepColor ? -1 : greyStep(b.corpseT, ENEMY_DEATH.grey);
        if (gs !== b.grey) {
          b.grey = gs;
          if (gs >= 0) {
            b.greyTex ??= this.greyTexture(b.spr.texture.key, b.spr.frame.name);
            if (b.greyTex) b.spr.setTexture(b.greyTex, gs);
          }
        }
        const alpha = corpseAlpha(b.corpseT, ENEMY_DEATH.corpse);
        if (alpha <= 0) {
          this.release(i);
          continue;
        }
        b.spr.setAlpha(alpha);
        // 发光层：尸体不发光
        if (b.glow?.visible) b.glow.setVisible(false);
      }
      if (b.glow?.visible) b.glow.setPosition(b.spr.x, b.spr.y);
    }
    return landed;
  }

  /**
   * 尸体那一帧的几步灰：一张横条，第 i 格 = 第 i 步（ENEMY_DEATH.grey.steps）。每种死亡图的每个尸体帧只算一次，之后所有尸体共用。
   * 不给每具尸体挂着色器（一片几百具，每具一个着色器太费），也不用 tint（tint 是相乘，只会变暗、去不掉颜色）
   */
  private greyTexture(tex: string, frameName: string | number): string | null {
    const key = `${tex}#${frameName}${GREY_SUFFIX}`;
    const textures = this.scene.textures;
    if (textures.exists(key)) return key;
    const fr = textures.getFrame(tex, frameName);
    if (!fr) return null;
    const G = ENEMY_DEATH.grey;
    const n = G.steps.length;
    const w = fr.cutWidth;
    const h = fr.cutHeight;
    const canvas = textures.createCanvas(key, w * n, h);
    if (!canvas) return null;
    const ctx = canvas.getContext();
    ctx.imageSmoothingEnabled = false;
    for (let i = 0; i < n; i++) ctx.drawImage(fr.source.image as CanvasImageSource, fr.cutX, fr.cutY, w, h, i * w, 0, w, h);
    const img = ctx.getImageData(0, 0, w * n, h);
    const px = img.data;
    for (let y = 0; y < h; y++) {
      for (let xx = 0; xx < w * n; xx++) {
        const o = (y * w * n + xx) * 4;
        if (px[o + 3] === 0) continue;
        const [r, g, b] = greyPixel(px[o], px[o + 1], px[o + 2], G.steps[Math.floor(xx / w)], G);
        px[o] = r;
        px[o + 1] = g;
        px[o + 2] = b;
      }
    }
    ctx.putImageData(img, 0, 0);
    for (let i = 0; i < n; i++) canvas.add(i, 0, i * w, 0, w, h);
    canvas.refresh();
    return key;
  }

  /** 还在空中的那些：地上影子的位置（地面坐标）、宽、离地多高（给调用方画影子） */
  airborne(each: (x: number, y: number, r: number, h: number) => void): void {
    for (const b of this.bodies) {
      if (!b.launch || b.done || b.wait > 0) continue;
      const p = launchAt(b.t, b.launch);
      if (p.landed) continue;
      each(b.x + Math.cos(b.dir) * p.d, b.y + Math.sin(b.dir) * p.d, b.r, p.h);
    }
  }

  clear(): void {
    for (let i = this.bodies.length - 1; i >= 0; i--) this.release(i);
  }
}

/** 尸体灰图的编号尾巴：<死亡图编号>#<帧名>__grey */
const GREY_SUFFIX = '__grey';

function snapTo(v: number): number {
  return Math.round(v / PIXEL.scale) * PIXEL.scale;
}

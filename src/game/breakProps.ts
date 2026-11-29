import Phaser from 'phaser';
import { BREAK, BREAKABLES } from '../data/balance';
import { DEPTH, PROPS } from '../data/pixel';
import { castFrom, groundingRuns, type FixedLight } from '../rules/groundMarks';
import type { PixelRun } from '../rules/pixelNoise';
import { Breakable, type HitResult } from '../rules/breakables';
import { inSector } from '../rules/geometry';
import { ART, displayScale, originOf } from './assets';
import { ysort } from './lighting';

export interface PropLight {
  x: number;
  y: number;
  r: number;
  color: number;
}

export interface Prop {
  id: string;
  x: number;
  y: number;
  flip: boolean;
  sprite: Phaser.GameObjects.Image;
  /** null = 只是摆设，打不碎 */
  state: Breakable | null;
  light: PropLight | null;
  /** 碎了以后留在地上的那一堆（碎裂动画的最后一帧） */
  rubble: Phaser.GameObjects.Sprite | null;
  flashT: number;
  /** 脚下的接地影子和碎土，按色阶分好（PROPS.grounding） */
  grounding: PixelRun[][] | null;
}

/**
 * 场景里的物件（木箱、油桶、齿轮箱、铁罐、水管）。位置固定；balance.ts 的 BREAKABLES 里有的那几种可以打碎
 * （规则在 rules/breakables.ts）。这里管它们的图：挨打闪白、碎裂动画、残渣、刷新回来。
 * 掉零件、爆炸伤害由 GameScene 做（要用到怪、特效、随机源）。
 * 碎裂动画的编号 = 物件编号 + '_break'，没有这张图就只隐藏物件（GameScene 会补一把碎屑粒子）。
 */
export class BreakProps {
  readonly all: Prop[] = [];
  private flashing: Prop[] = [];
  private broken: Prop[] = [];
  private lightsCache: PropLight[] | null = null;

  /** fixedLights = 这一关固定在场景里的灯（火盆、火把、蜡烛）：物件的落影背着照到它最亮的那一盏倒 */
  constructor(private readonly scene: Phaser.Scene, private readonly fixedLights: readonly FixedLight[] = []) {}

  add(id: string, x: number, y: number, flip: boolean, light: PropLight | null): Prop {
    const sprite = this.scene.add.image(x, y, id).setOrigin(...originOf(id)).setScale(displayScale(this.scene, id)).setFlipX(flip).setDepth(ysort(y));
    // 别的关自己的物件（manifest 的 replaces）照它替的那件：挨几下、掉几个、炸不炸
    const spec = BREAKABLES[id] ?? BREAKABLES[ART.get(id)?.replaces ?? ''];
    // 接地影子：按这件物件的宽度算一次（美术像素），种子按位置，每件都不一样
    const src = this.scene.textures.get(id).getSourceImage();
    const w = src.width;
    // 美术量的着地圈（manifest 的 ground）换成「相对底边中点」；翻转的物件左右也翻
    const gnd = ART.get(id)?.ground;
    const foot = gnd ? { dx: (gnd[0] - w / 2) * (flip ? -1 : 1), dy: gnd[1] - src.height, rx: gnd[2], ry: gnd[3] } : undefined;
    const byTone: PixelRun[][] = PROPS.grounding.colors.map(() => []);
    // 落影往背光的一边倒：摆的时候按固定灯算一次（自己会发光的不倒）
    const cast = light ? null : castFrom(this.fixedLights, x, y, src.height, PROPS.grounding.cast);
    for (const r of groundingRuns(w, Math.round(x * 7 + y * 13), PROPS.grounding.look, foot, cast, PROPS.grounding.cast)) byTone[r.tone]?.push(r);
    const p: Prop = { id, x, y, flip, sprite, state: spec ? new Breakable(spec) : null, light, rubble: null, flashT: 0, grounding: byTone };
    this.all.push(p);
    this.lightsCache = null;
    return p;
  }

  /** 还立着的物件身上的灯（碎了的不亮） */
  lights(): PropLight[] {
    if (!this.lightsCache) {
      this.lightsCache = [];
      for (const p of this.all) if (p.light && (!p.state || p.state.alive)) this.lightsCache.push(p.light);
    }
    return this.lightsCache;
  }

  /** 离 (x, y) 最近、够得着（reach + 物件自己的半径）的能打碎的物件 */
  nearest(x: number, y: number, reach: number): Prop | null {
    let best: Prop | null = null;
    let bd = Infinity;
    for (const p of this.all) {
      if (!p.state?.alive) continue;
      const d = Math.hypot(p.x - x, this.midY(p) - y) - p.state.spec.radius;
      if (d <= reach && d < bd) {
        bd = d;
        best = p;
      }
    }
    return best;
  }

  /** 物件身体中间的高度（锚点在底边，打它要瞄中间） */
  midY(p: Prop): number {
    return p.y - (p.state?.spec.radius ?? 0);
  }

  /** 这一刀扫到的物件 */
  inSector(ox: number, oy: number, dir: number, reach: number, half: number): Prop[] {
    const out: Prop[] = [];
    for (const p of this.all) {
      if (!p.state?.alive) continue;
      if (Math.abs(p.x - ox) > reach + 60 || Math.abs(p.y - oy) > reach + 60) continue;
      if (inSector(p.x, this.midY(p), p.state.spec.radius, ox, oy, dir, reach, half)) out.push(p);
    }
    return out;
  }

  /** 以 (x, y) 为圆心 r 以内、还立着的能打碎的物件（爆炸连锁用） */
  inCircle(x: number, y: number, r: number): Prop[] {
    const out: Prop[] = [];
    for (const p of this.all) {
      if (!p.state?.alive) continue;
      if (Math.hypot(p.x - x, this.midY(p) - y) <= r + p.state.spec.radius) out.push(p);
    }
    return out;
  }

  /** 挨一下：没碎就闪白；碎了就播碎裂动画、留下残渣。返回结果，调用方接着做掉落和爆炸 */
  hit(p: Prop, now: number): HitResult {
    if (!p.state) return 'ignored';
    const res = p.state.hit(now);
    if (res === 'dented') {
      p.sprite.setTintFill(0xffffff);
      if (p.flashT <= 0) this.flashing.push(p);
      p.flashT = BREAK.flashSec;
    } else if (res === 'broken') {
      p.sprite.clearTint().setVisible(false);
      p.flashT = 0;
      this.broken.push(p);
      this.lightsCache = null;
      const key = `${p.id}${PROPS.breakSuffix}`;
      if (this.scene.textures.exists(key)) {
        const s = this.scene.add.sprite(p.x, p.y, key).setOrigin(...originOf(key)).setScale(displayScale(this.scene, key)).setFlipX(p.flip).setDepth(ysort(p.y));
        p.rubble = s;
        const anim = `${key}:loop`;
        if (this.scene.anims.exists(anim)) {
          s.play(anim);
          // 播完停在最后一帧（残渣），落到地面那一层：角色可以踩过去
          s.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => s.setDepth(DEPTH.onGround));
        } else {
          s.setDepth(DEPTH.onGround);
        }
      }
    }
    return res;
  }

  /** 有没有碎裂动画的图（没有的话调用方补粒子） */
  hasBreakArt(p: Prop): boolean {
    return this.scene.textures.exists(`${p.id}${PROPS.breakSuffix}`);
  }

  /** 这件物件从场上拿掉（巨蛇破土的洞开在它脚下）：不留残渣、不再刷新回来 */
  remove(p: Prop): void {
    const i = this.all.indexOf(p);
    if (i < 0) return;
    this.all.splice(i, 1);
    p.sprite.destroy();
    p.rubble?.destroy();
    p.rubble = null;
    this.flashing = this.flashing.filter((q) => q !== p);
    this.broken = this.broken.filter((q) => q !== p);
    this.lightsCache = null;
  }

  /** 每帧：闪白计时；碎了的到时间、骑士又离得够远就回来 */
  update(dt: number, now: number, kx: number, ky: number): void {
    for (let i = this.flashing.length - 1; i >= 0; i--) {
      const p = this.flashing[i];
      p.flashT -= dt;
      if (p.flashT <= 0) {
        p.sprite.clearTint();
        this.flashing.splice(i, 1);
      }
    }
    for (let i = this.broken.length - 1; i >= 0; i--) {
      const p = this.broken[i];
      if (!p.state!.tryRespawn(now, Math.hypot(p.x - kx, p.y - ky), BREAK.respawnSec, BREAK.respawnAwayPx)) continue;
      p.rubble?.destroy();
      p.rubble = null;
      p.sprite.setVisible(true);
      this.broken.splice(i, 1);
      this.lightsCache = null;
    }
  }
}

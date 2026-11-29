import Phaser from 'phaser';
import { WORLD } from '../../data/balance';
import { DUNGEON_DRESS as D } from '../../data/dungeonDress';
import { ENEMY_GLOW, LIGHTING, PIXEL, PROPS } from '../../data/pixel';
import { groundingRuns, type FixedLight } from '../../rules/groundMarks';
import { ART, displayScale, originOf } from '../assets';
import { snap, ysort } from '../lighting';
import type { FogWader } from '../fluidFog';
import type { GameScene } from '../scenes/GameScene';
import type { AddLight } from './level';

interface Fixture {
  id: string;
  x: number;
  y: number;
  sprite: Phaser.GameObjects.Sprite;
  /** 只有火的像素的那一层：画在光照图上面，暗处也亮着 */
  glow: Phaser.GameObjects.Sprite | null;
  light: { x: number; y: number; r: number; color: number; intensity: number } | null;
  fire: boolean;
  /** 播一遍停一会儿的：还要停几秒；null = 一直循环 */
  wait: number | null;
  standing: boolean;
  phase: number;
}

const TAU = Math.PI * 2;

/**
 * 地牢的会动小件和月光斑（2026-11-29 美术会话的场景套件；数在 src/data/dungeonDress.ts，素材在 public/assets/art/dungeon/）。
 * 都不挡路、打不碎（美术的提议，Jacky 还没定）。站着的按脚底排前后、脚下有接地影子、会被地上的雾没过脚；
 * 平贴的贴在地面贴花那一层。带火的有发光层（和怪的发光件一个做法）和一盏会轻轻闪的灯
 */
export class DungeonFixtures {
  private readonly list: Fixture[] = [];

  constructor(private readonly g: GameScene) {}

  build(): void {
    const S = PIXEL.scale;
    const ground = this.g.add.graphics().setDepth(D.groundDepth);
    const C = PROPS.grounding.colors;
    let seed = 0;
    for (const f of D.fixtures) {
      if (!this.g.textures.exists(f.id)) continue;
      const a = ART.get(f.id);
      const x = snap(WORLD.cx + f.dx * S);
      const y = snap(WORLD.cy + f.dy * S);
      const moon = f.id === D.moon.id;
      const flat = !!a?.flat || moon;
      const sprite = this.g.add.sprite(x, y, f.id).setOrigin(...originOf(f.id)).setScale(displayScale(this.g, f.id));
      if (moon) sprite.setBlendMode(Phaser.BlendModes.ADD).setTint(D.moon.tint).setAlpha(D.moon.alpha).setDepth(D.flatDepth + 0.001);
      else sprite.setDepth(flat ? D.flatDepth : ysort(y));
      const pause = D.pause[f.id] ?? null;
      const key = `${f.id}:loop`;
      if (this.g.anims.exists(key)) {
        const frames = this.g.anims.get(key).frames.length;
        if (pause) sprite.play({ key, repeat: 0 });
        else sprite.play({ key, startFrame: Math.floor(Math.random() * frames) });
      }
      const gk = f.id + ENEMY_GLOW.suffix;
      const glow = this.g.textures.exists(gk)
        ? this.g.add.sprite(x, y, gk).setOrigin(sprite.originX, sprite.originY).setScale(sprite.scaleX).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting)
        : null;
      const l = a?.light;
      // 灯：交接写的位置、半径都是美术像素
      const light = l ? { x: x + l.x * S, y: y + l.y * S, r: l.radius * S, color: parseInt(l.color.replace('#', ''), 16), intensity: l.intensity ?? 1 } : null;
      // 站着的东西脚下的接地影子（和箱子、油桶、工作台同一套），画一次
      const standing = !flat;
      if (standing && a?.ground && a.frameWidth && a.frameHeight) {
        const w = a.frameWidth;
        const h = a.frameHeight;
        const gnd = a.ground;
        const foot = { dx: gnd[0] - w / 2, dy: gnd[1] - h, rx: gnd[2], ry: gnd[3] };
        for (const r of groundingRuns(w, 7919 + seed++ * 131, PROPS.grounding.look, foot)) {
          const c = C[r.tone];
          if (!c) continue;
          ground.fillStyle(c[0], c[1]).fillRect(x + r.x * S, y + r.y * S, r.len * S, S);
        }
      }
      this.list.push({
        id: f.id, x, y, sprite, glow, light, standing,
        fire: D.fire.includes(f.id),
        wait: pause ? Phaser.Math.FloatBetween(pause[0], pause[1]) * Math.random() : null,
        phase: Math.random() * TAU,
      });
    }
  }

  update(dt: number): void {
    for (const f of this.list) {
      const p = D.pause[f.id];
      if (p && f.wait !== null && !f.sprite.anims.isPlaying) {
        // 播完一遍：停一会儿（停在最后一帧，交接说的是「播一遍停 N 秒再播」）
        f.wait -= dt;
        if (f.wait <= 0) {
          f.sprite.play({ key: `${f.id}:loop`, repeat: 0 });
          f.wait = Phaser.Math.FloatBetween(p[0], p[1]);
        }
      }
      if (f.glow && f.glow.frame.name !== f.sprite.frame.name) f.glow.setFrame(f.sprite.frame.name);
    }
  }

  lights(add: AddLight, t: number): void {
    const F = D.flicker;
    for (const f of this.list) {
      const l = f.light;
      if (!l) continue;
      let k = 1;
      if (f.fire) k += F.amount * (0.6 * Math.sin(t * TAU * F.hz[0] + f.phase) + 0.4 * Math.sin(t * TAU * F.hz[1] + f.phase * 1.7));
      // 月光是从天上照下来的：不当地上的灯往外投影子，它的影子在 lightShafts（只落在被照到的格子上）
      add(l.x, l.y, l.r, l.color, l.intensity * k, f.id === D.moon.id ? { noShadow: true } : undefined);
    }
  }

  /** 站着的小件：要被地上的雾没过脚（不投影子） */
  waders(out: FogWader[]): void {
    for (const f of this.list) if (f.standing) out.push({ sprite: f.sprite, x: f.x, y: f.y });
  }

  /** 地上破了一个洞：洞口椭圆里的小件收掉（图藏起来、灯灭掉；月光斑是光，不动） */
  clearAt(x: number, y: number, rx: number, ry: number): void {
    for (const f of this.list) {
      if (f.id === D.moon.id || !f.sprite.visible) continue;
      if (((f.x - x) / rx) ** 2 + ((f.y - y) / ry) ** 2 > 1) continue;
      f.sprite.setVisible(false);
      f.glow?.setVisible(false);
      f.light = null;
      f.standing = false;
    }
  }

  /** 固定的灯在地上的位置（火盆、火把、蜡烛……月光不算，它从天上照下来）：物件的落影背着它倒 */
  fixedLights(): FixedLight[] {
    return this.list.filter((f) => f.light && f.id !== D.moon.id).map((f) => ({ x: f.x, y: f.y, r: f.light!.r, a: Math.min(1, f.light!.intensity) }));
  }

  /** 月光斑在哪（世界坐标）：月光柱从这里往天花板拉 */
  moonSpots(): { x: number; y: number }[] {
    return this.list.filter((f) => f.id === D.moon.id).map((f) => ({ x: f.x, y: f.y }));
  }

  /** 这一点离哪个小件太近（不能放能打碎的物件） */
  near(x: number, y: number, pad: number): boolean {
    const r2 = (D.propClear + pad) ** 2;
    return this.list.some((f) => (f.x - x) ** 2 + (f.y - y) ** 2 < r2);
  }
}

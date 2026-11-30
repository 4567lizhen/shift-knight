import Phaser from 'phaser';
import { ENEMY_GLOW, LIGHTING, DEPTH } from '../../data/pixel';
import { displayScale, originOf } from '../assets';
import { snap, ysort } from '../lighting';

interface Tracked {
  body: Phaser.GameObjects.Sprite;
  glow: Phaser.GameObjects.Sprite | null;
}

/**
 * MK II 的弹药和爆炸正式图（2026-11-30 美术会话第一批，交接「美术-2026-11-30-MKII弹药第一批-交接.md」，Jacky 定颜色「用铁水橙」）。
 * 照炮弹（src/game/mortarShells.ts）的规矩：在空中的东西盖在所有角色上面、光照图下面（暗处会被压暗），`<编号>_glow` 画在光照图上面、每帧跟着弹体换到同一帧；
 * 爆炸在落点放一遍（弹体按落点排前后、发光层在光照上面），播完删掉。没有这张图的编号一律返回 false / 什么都不做，调用的地方接着画原来的占位
 */
export class Mk2Fx {
  private readonly live = new Map<object, Tracked>();
  private readonly seen = new Set<object>();

  constructor(private readonly scene: Phaser.Scene) {}

  has(id: string): boolean {
    return this.scene.textures.exists(id);
  }

  /** 每帧摆之前调一次 */
  begin(): void {
    this.seen.clear();
  }

  /**
   * 摆一个跟着东西走的（key = 那个东西本身，比如一颗子弹）：frame = 指定第几帧（火箭按方向挑帧），null = 自己放循环动画。
   * depth 不给 = 在空中（所有角色上面、光照下面）；glowDepth 不给 = 发光层在光照上面
   */
  place(key: object, id: string, x: number, y: number, frame: number | null = null, depth: number = DEPTH.actors + 0.999, glowDepth = LIGHTING.depth + ENEMY_GLOW.depthAboveLighting, alpha = 1): boolean {
    if (!this.has(id)) return false;
    let v = this.live.get(key);
    if (!v) {
      const body = this.sprite(id, frame === null).setDepth(depth);
      const gid = `${id}_glow`;
      const glow = this.has(gid) ? this.sprite(gid, false).setDepth(glowDepth) : null;
      v = { body, glow };
      this.live.set(key, v);
    }
    if (frame !== null) v.body.setFrame(frame);
    const sx = snap(x);
    const sy = snap(y);
    v.body.setPosition(sx, sy).setAlpha(alpha);
    if (v.glow) v.glow.setPosition(sx, sy).setFrame(v.body.frame.name).setAlpha(alpha);
    this.seen.add(key);
    return true;
  }

  /** 每帧摆完调一次：这一帧没摆的删掉 */
  end(): void {
    for (const [k, v] of this.live) {
      if (this.seen.has(k)) continue;
      v.body.destroy();
      v.glow?.destroy();
      this.live.delete(k);
    }
  }

  /** 在 (x, y) 放一遍 id（锚点按 manifest，一般是落点），发光层跟着换帧，播完删掉。depth 不给 = 按落点排前后。没有图返回 false */
  once(id: string, x: number, y: number, depth?: number): boolean {
    if (!this.has(id)) return false;
    const body = this.sprite(id, false).setPosition(snap(x), snap(y)).setDepth(depth ?? ysort(y) + 0.0005);
    const gid = `${id}_glow`;
    const glow = this.has(gid) ? this.sprite(gid, false).setPosition(snap(x), snap(y)).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting) : null;
    const done = () => {
      body.destroy();
      glow?.destroy();
    };
    const key = `${id}:loop`;
    if (this.scene.anims.exists(key)) {
      if (glow) body.on(Phaser.Animations.Events.ANIMATION_UPDATE, () => glow.setFrame(body.frame.name));
      body.once(Phaser.Animations.Events.ANIMATION_COMPLETE, done);
      body.play(key);
    } else {
      this.scene.time.delayedCall(400, done);
    }
    return true;
  }

  private sprite(id: string, play: boolean): Phaser.GameObjects.Sprite {
    const sp = this.scene.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(this.scene, id));
    if (play && this.scene.anims.exists(`${id}:loop`)) sp.play(`${id}:loop`);
    return sp;
  }
}

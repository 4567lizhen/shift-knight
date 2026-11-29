import Phaser from 'phaser';
import { MORTAR_SHELL, type ShellLook } from '../data/balance';
import { DEPTH, ENEMY_GLOW, LIGHTING } from '../data/pixel';
import { shellAt, type ShellPath } from '../rules/mortarShell';
import { displayScale, originOf } from './assets';
import { snap } from './lighting';

/** 一颗在飞的炮弹（GameScene 的 'shell' 危险区带着这些） */
export interface ShellFlight extends ShellPath {
  t: number;
  life: number;
  from?: string;
}

/**
 * 看得见的迫击炮弹（2026-11-29 Jacky：甲虫「没有发射的炮弹」）：飞的时候一颗自己翻滚的炮弹（发光层叠在光照图上面，暗处也看得见），
 * 落地播一遍爆炸图。用法：每帧 begin()，每颗炮弹 place()，最后 end() 把落地了 / 被清掉的收掉。
 * 这种怪没有炮弹图（MORTAR_SHELL 里没有，或者图还没加载）就什么都不画，返回 null / false，GameScene 照旧只画预警圈
 */
export class MortarShells {
  private readonly live = new Map<object, { body: Phaser.GameObjects.Sprite; glow: Phaser.GameObjects.Sprite | null }>();
  private readonly seen = new Set<object>();

  constructor(private readonly scene: Phaser.Scene) {}

  /** 这种怪的炮弹图（图都在才算有） */
  look(from: string | undefined): ShellLook | null {
    const L = from ? MORTAR_SHELL[from] : undefined;
    return L && this.scene.textures.exists(L.shellId) ? L : null;
  }

  begin(): void {
    this.seen.clear();
  }

  /** 摆一颗炮弹，返回它这一帧的地面位置和离地高度（画影子用）；没有图返回 null */
  place(key: object, s: ShellFlight): { gx: number; gy: number; h: number } | null {
    const L = this.look(s.from);
    if (!L) return null;
    const at = shellAt(s, 1 - s.t / s.life);
    let v = this.live.get(key);
    if (!v) {
      // 在空中：盖在所有地上的东西上面（落到骑士脚下那一下不会被他挡住），但还在光照图下面，暗处会被压暗；发光层另算
      const body = this.sprite(L.shellId).setDepth(DEPTH.actors + 0.999);
      // 发光层不自己放动画，每帧跟着弹体换到同一帧
      const glow = this.scene.textures.exists(L.glowId) ? this.sprite(L.glowId, false).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting) : null;
      v = { body, glow };
      this.live.set(key, v);
    }
    const x = snap(at.gx);
    const y = snap(at.gy - at.h);
    v.body.setPosition(x, y);
    if (v.glow) v.glow.setPosition(x, y).setFrame(v.body.frame.name);
    this.seen.add(key);
    return at;
  }

  end(): void {
    for (const [k, v] of this.live) {
      if (this.seen.has(k)) continue;
      v.body.destroy();
      v.glow?.destroy();
      this.live.delete(k);
    }
  }

  /** 落地：在落点播一遍爆炸图（自己发光，画在光照图上面，同 vfx_px_explosion）；没有图返回 false */
  land(x: number, y: number, from: string | undefined): boolean {
    const L = this.look(from);
    if (!L || !this.scene.textures.exists(L.blastId)) return false;
    const boom = this.scene.add.sprite(snap(x), snap(y), L.blastId).setOrigin(...originOf(L.blastId)).setScale(displayScale(this.scene, L.blastId)).setDepth(LIGHTING.depth + 1.2);
    if (this.scene.anims.exists(`${L.blastId}:loop`)) {
      boom.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () => boom.destroy());
      boom.play(`${L.blastId}:loop`);
    } else {
      this.scene.time.delayedCall(400, () => boom.destroy());
    }
    return true;
  }

  private sprite(id: string, play = true): Phaser.GameObjects.Sprite {
    const sp = this.scene.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(this.scene, id));
    if (play && this.scene.anims.exists(`${id}:loop`)) sp.play(`${id}:loop`);
    return sp;
  }
}

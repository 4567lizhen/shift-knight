import type Phaser from 'phaser';
import { BOSS, PLAYER, type EnemyId } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import { DEG, inSector } from '../../rules/geometry';
import { ENEMY_ACTIONS } from '../../data/sprites';
import type { Enemy, GameScene } from '../scenes/GameScene';
import type { BossModule } from './boss';

/** 机械狂人的脑子：现在在干什么（追 / 瞄喷火 / 瞄冲撞 / 冲撞）、各招还要等几秒、进没进二阶段 */
interface BossBrain {
  e: Enemy;
  phase2: boolean;
  mode: 'chase' | 'aimCone' | 'aimCharge' | 'charge';
  modeT: number;
  aimDir: number;
  coneT: number;
  summonT: number;
  chargeT: number;
}

/**
 * 机械狂人 MALVEX（BOSS，数值在 BOSS）：追着骑士走，轮流喷火（扇形）、召小怪、冲撞，半血进二阶段。
 * 现在只在走旧地图（?map）、调试开局没有层的时候出场。下半截是原来写在 GameScene 里的代码，原样搬过来。
 * 它本身是一只 kind 'boss' 的敌人，从场地边缘刷出来（GameScene.spawnAtEdge），刷出来时交给这里管（adopt）。
 */
export class MalvexBoss implements BossModule {
  private boss: BossBrain | null = null;

  constructor(private readonly g: GameScene) {}

  start(): void {
    this.g.spawnAtEdge('boss', false);
  }

  /** 刷出来的那只 BOSS 交给这里（GameScene.spawnAtEdge 刷 'boss' 时调） */
  adopt(e: Enemy): void {
    this.boss = { e, phase2: false, mode: 'chase', modeT: 0, aimDir: 0, coneT: BOSS.coneEverySec, summonT: BOSS.summonEverySec, chargeT: BOSS.chargeEverySec };
  }

  active(): boolean {
    return this.boss !== null;
  }

  update(dt: number): void {
    this.updateBoss(dt);
  }

  render(): void {}

  drawShadow(): void {}

  drawTelegraph(gg: Phaser.GameObjects.Graphics, TG: number): void {
    const b = this.boss;
    if (b && b.e.active) {
      if (b.mode === 'aimCone') {
        this.g.sector(gg, b.e.x, b.e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG, COLORS.danger, (0.15 + 0.3 * (1 - b.modeT / BOSS.coneTelegraphSec)) * TG);
      } else if (b.mode === 'aimCharge') {
        this.g.dashedArrow(gg, b.e.x, b.e.y, b.aimDir, BOSS.chargeSpeed * BOSS.chargeSec, COLORS.danger, 0.9 * TG, 2);
      }
    }
  }

  pos(): { x: number; y: number } | null {
    return this.boss && this.boss.e.active ? { x: this.boss.e.x, y: this.boss.e.y } : null;
  }

  focus(): { x: number; y: number } | null {
    return null;
  }

  shown(): boolean | null {
    return null;
  }

  bar(): { frac: number; name: string; cells: null } | null {
    return this.boss && this.boss.e.active ? { frac: Math.max(0, this.boss.e.hp / this.boss.e.maxHp), name: 'MALVEX', cells: null } : null;
  }

  armored(): boolean {
    return false;
  }

  partKilled(): boolean {
    return false;
  }

  // ———————————————————————————— 机械狂人（原来在 GameScene 里） ————————————————————————————

  private updateBoss(dt: number): void {
    const b = this.boss!;
    const e = b.e;
    if (!e.active) return;
    if (e.entering) {
      this.g.moveEntering(e, dt);
      return;
    }
    if (!b.phase2 && e.hp <= e.maxHp * 0.5) {
      b.phase2 = true;
      e.speed = BOSS.phase2Speed;
      this.g.announce('MALVEX IS ENRAGED!', COLORS.danger, 40);
    }
    const toK = Math.atan2(this.g.ky - e.y, this.g.kx - e.x);
    b.modeT -= dt;
    switch (b.mode) {
      case 'chase': {
        e.x += Math.cos(toK) * e.speed * dt;
        e.y += Math.sin(toK) * e.speed * dt;
        b.coneT -= dt;
        b.summonT -= dt;
        b.chargeT -= dt;
        if (b.summonT <= 0) {
          b.summonT = BOSS.summonEverySec;
          const kind: EnemyId = b.phase2 ? 'iron_boar' : 'cog_rat';
          const n = b.phase2 ? 2 : BOSS.summonCount;
          for (let i = 0; i < n; i++) {
            const a = (i / n) * Math.PI * 2;
            this.g.spawnEnemy(kind, false, e.x + Math.cos(a) * (e.r + 40), e.y + Math.sin(a) * (e.r + 40));
          }
          this.g.audio.sfx('sfx_boss_summon');
          this.g.enemyAction(e, ENEMY_ACTIONS.summon);
        } else if (b.phase2 && b.chargeT <= 0) {
          b.chargeT = BOSS.chargeEverySec;
          b.mode = 'aimCharge';
          b.modeT = BOSS.chargeTelegraphSec;
          b.aimDir = toK;
        } else if (b.coneT <= 0) {
          b.coneT = BOSS.coneEverySec;
          b.mode = 'aimCone';
          b.modeT = BOSS.coneTelegraphSec;
          this.g.enemyAction(e, ENEMY_ACTIONS.breath, BOSS.coneTelegraphSec + ENEMY_ACTIONS.breathAfterSec);
          b.aimDir = toK;
        }
        break;
      }
      case 'aimCone':
        if (b.modeT <= 0) {
          if (inSector(this.g.kx, this.g.ky, PLAYER.radius, e.x, e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG)) this.g.damageKnight(BOSS.coneDamage);
          this.g.addFx({ kind: 'arc', x: e.x, y: e.y, dir: b.aimDir, r: BOSS.coneRadius, half: (BOSS.coneArcDeg / 2) * DEG, life: 0.3, color: COLORS.heat1 });
          this.g.audio.sfx('sfx_boss_flame');
          b.mode = 'chase';
        }
        break;
      case 'aimCharge':
        if (b.modeT <= 0) {
          b.mode = 'charge';
          b.modeT = BOSS.chargeSec;
        }
        break;
      case 'charge':
        e.x += Math.cos(b.aimDir) * BOSS.chargeSpeed * dt;
        e.y += Math.sin(b.aimDir) * BOSS.chargeSpeed * dt;
        if (b.modeT <= 0) b.mode = 'chase';
        break;
    }
    const c = this.g.arena.clamp(e.x, e.y, e.r);
    e.x = c.x;
    e.y = c.y;
  }
}

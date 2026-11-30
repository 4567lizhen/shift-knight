import Phaser from 'phaser';
import { FEEL } from '../data/feel';

/**
 * 滑轮崩出来的火星：两只脚各一股，朝运动方向的反方向崩。大块的火由火带（skateTrailFx.ts）负责，这里只是点缀。
 * 档位越高崩得越多、越快、飞得越远；颜色白 → 黄 → 橙 → 暗红；锁档时只冒一点灰烟。
 * 画在光照图上面（depth 由调用方给），看起来是自己在发光。
 * 朝屏幕下方跑时火往屏幕上方喷，本该被身体挡住：这时新喷的火改进 behind（由调用方放到骑士下面那一层），已经喷出去的留在原来那层烧完。
 * 方向、速度、寿命每颗单独算：Phaser 的粒子 setter 只收单个数字，给范围会算出 NaN。
 */
export class Flames {
  /** 画在骑士上面的那一股 */
  readonly emitter: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 画在骑士下面的那一股（朝屏幕下方跑时用） */
  readonly behind: Phaser.GameObjects.Particles.ParticleEmitter;
  private carry = 0;

  constructor(scene: Phaser.Scene, depth: number) {
    const F = FEEL.flame;
    const make = (): Phaser.GameObjects.Particles.ParticleEmitter => scene.add.particles(0, 0, 'px', {
      emitting: false,
      speed: 0,
      lifespan: 200,
      scale: { start: F.scaleStart, end: F.scaleEnd },
      color: F.colors,
      colorEase: 'quad.out',
      blendMode: Phaser.BlendModes.ADD,
    }).setDepth(depth);
    this.emitter = make();
    this.behind = make();
  }

  /**
   * 每帧调用。x、y 是骑士脚底（世界坐标）。返回脚下火光的半径（0 = 不发光）。
   * boots：两只靴底的世界坐标（有靴底数据时），火从这两点冒；不给就照原来，从脚底往后挪 back、左右分开 side
   */
  update(dt: number, x: number, y: number, heading: number, gear: number, locked: boolean, hold = 0,
    boots: { lx: number; ly: number; rx: number; ry: number } | null = null): number {
    const F = FEEL.flame;
    const g = Math.max(1, Math.min(F.ratePerGear.length, gear));
    for (const em of [this.emitter, this.behind]) {
      // 平时走「白 → 黄 → 橙 → 暗红」那条颜色；锁档时关掉它，整股变成灰烟
      em.ops.color.active = !locked;
      if (locked) em.setParticleTint(F.lockedTint);
      em.setBlendMode(locked ? Phaser.BlendModes.NORMAL : Phaser.BlendModes.ADD);
    }
    const out = Math.sin(heading) > F.behindFromSin ? this.behind : this.emitter;

    // 按住 Shift 蓄力：火焰变旺（喷得更多、更快）
    const boost = locked ? 1 : 1 + hold * FEEL.body.holdFlameBoost;
    this.carry += (locked ? F.lockedRate : F.ratePerGear[g - 1] * boost) * dt;
    const n = Math.floor(this.carry);
    this.carry -= n;
    if (n > 0) {
      const back = heading + Math.PI;
      const bx = Math.cos(back) * F.back;
      const by = Math.sin(back) * F.back + F.lift;
      const sx = Math.cos(heading + Math.PI / 2) * F.side;
      const sy = Math.sin(heading + Math.PI / 2) * F.side;
      // 喷口：有靴底就在两只鞋跟上，没有就照原来的固定位置（side 1 = 右手边）
      const nozzle = (side: number): [number, number] => boots
        ? [(side > 0 ? boots.rx : boots.lx) + Math.cos(back) * F.bootBack, (side > 0 ? boots.ry : boots.ly) + Math.sin(back) * F.bootBack + F.bootLift]
        : [x + bx + sx * side, y + by + sy * side];
      const speed = locked ? F.speedBase * 0.5 : (F.speedBase + F.speedPerGear * g) * boost;
      const life = F.lifeBaseMs + F.lifePerGearMs * g;
      const spread = F.spreadDeg * (Math.PI / 180);
      for (let i = 0; i < n; i++) {
        for (const side of [1, -1]) {
          const [nx, ny] = nozzle(side);
          const p = out.emitParticleAt(nx, ny, 1);
          if (!p) continue;
          const a = back + (Math.random() * 2 - 1) * spread;
          const v = speed * (0.6 + 0.4 * Math.random());
          p.velocityX = Math.cos(a) * v;
          p.velocityY = Math.sin(a) * v;
          p.life = p.lifeCurrent = life * (0.6 + 0.4 * Math.random());
        }
      }
    }
    return locked ? 0 : F.lightRadiusBase + F.lightRadiusPerGear * g;
  }
}

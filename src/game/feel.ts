import Phaser from 'phaser';
import { FEEL } from '../data/feel';
import { ARENA, WORLD } from '../data/balance';
import { COLORS } from '../data/placeholders';
import { Hitstop, PunchCam, SlowMo, TraumaShake, massKillTier, type Punch } from '../rules/feel';
import { settings } from './settings';
import { LIGHTING, PIXEL } from '../data/pixel';
import { PixelLayer, even } from './pixelLayer';
import { DEBRIS } from '../data/sprites';

type HitstopKind = keyof typeof FEEL.hitstop;

interface HitMark {
  x: number;
  y: number;
  t: number;
  rot: number;
  size: number;
}

/**
 * 打击感总控：全局时间（卡帧 / 慢动作）、镜头（跟随 + 前置 + 缩放 + trauma 震屏）、
 * 粒子（带每帧预算）、命中星、残影、地面残骸（盖章到 RenderTexture，几乎零开销）。
 */
export class FeelDirector {
  private readonly shake = new TraumaShake(FEEL.shake);
  private readonly punchCam = new PunchCam();
  private readonly stop = new Hitstop();
  private readonly slow = new SlowMo(FEEL.slowmo.returnFrac);
  private frameTrauma = 0;
  private hitstopCooldown = 0;
  private slowCooldown = 0;
  /** 冷却期间正在算的那次慢动作有多慢（更慢的一档才能顶掉） */
  private lastSlow = 1;
  private multiCooldown = 0;
  /**
   * 这一帧的慢动作倍数（只算慢动作，不算卡帧）。被爆炸掀飞 / 推开的怪按「真实时间 × 这个」走：
   * 不被卡帧拖住（2026-11-25「响应慢半拍」），但跟着慢镜头一起慢（同日「一次爆炸击杀大量敌人……给一个慢镜头」）
   */
  slowFactor = 1;
  /** 子弹时间（零档射击 3 级）：骑士以外的世界乘这个（1 = 没开）。被炸飞的怪也跟着它慢 */
  bulletScale = 1;
  private budget: number = FEEL.particles.perFrameBudget;
  /** 镜头相对骑士的偏移（前瞻 + 贴北墙时上抬），平滑过去；骑士本身不平滑 */
  private offX = 0;
  private offY = 0;
  private recentKills: number[] = [];
  private realClock = 0;

  private readonly sparks: Phaser.GameObjects.Particles.ParticleEmitter;
  private readonly debris: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 像素零件碎片（有 vfx_px_debris 才有） */
  private readonly debrisPx: Phaser.GameObjects.Particles.ParticleEmitter | null;
  private readonly debrisFrames: number[];
  private readonly dust: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 血滴：往打击方向喷、往下掉，画在光照图下面（暗处看不清，靠灯照亮） */
  private readonly bloodDrops: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 墙上齿轮咬合处的火花：往外崩、往下掉，自己发光 */
  private readonly gearSparker: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 背包蒸汽、降档灰烟：画在光照图下面，靠骑士自己的光照亮 */
  private readonly steamer: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 野猪冲锋扬起的烟尘：往身后散开、慢慢胀大变淡 */
  private readonly dustCloud: Phaser.GameObjects.Particles.ParticleEmitter;
  /** 腐蚀液冒的绿烟：画在光照图上面，自己发光 */
  private readonly fizzer: Phaser.GameObjects.Particles.ParticleEmitter;
  private readonly markG: Phaser.GameObjects.Graphics;
  private readonly markLayer: PixelLayer;
  /**
   * 完美像素（2026-11-24）：所有粒子画进半分辨率图层，颗粒落在美术像素格上。
   * 按原来的深度和混合方式分层：光照下面的（扬尘、血、蒸汽）、光照上面叠加发光的（火焰、绿烟、齿轮火花）、碎片、打击火花。
   */
  private readonly particleLayers: PixelLayer[] = [];
  /** 光照上面、叠加发光的一层（骑士脚跟火焰也放进来） */
  readonly glowLayer: PixelLayer;
  private readonly marks: HitMark[] = [];
  private readonly ghosts: Phaser.GameObjects.Image[] = [];
  private ghostT = 0;
  private dustT = 0;
  private readonly decals: Phaser.GameObjects.RenderTexture;
  private readonly decalOrigin: { x: number; y: number };
  /** 当前时间缩放（给敌人抖动等用） */
  timeScale = 1;

  constructor(private readonly scene: Phaser.Scene, startX: number, startY: number, arenaHalf = ARENA.radius) {
    void startX;
    void startY;

    // 地面残骸层：只覆盖竞技场，半分辨率（arenaHalf：场地中心到最远那条边，第二关锻造室比圆大）
    const size = (arenaHalf + 40) * 2;
    const s = FEEL.decals.scale;
    this.decalOrigin = { x: WORLD.cx - size / 2, y: WORLD.cy - size / 2 };
    this.decals = scene.add.renderTexture(this.decalOrigin.x, this.decalOrigin.y, even(size * s), even(size * s))
      .setOrigin(0)
      .setScale(1 / s)
      .setDepth(-6);

    this.sparks = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 160, max: 520 },
      lifespan: { min: 100, max: 250 },
      scale: { start: 0.7, end: 0 },
      color: [0xffffff, 0xffe27a, 0xff9a3c],
      colorEase: 'quad.out',
      blendMode: Phaser.BlendModes.ADD,
    }).setDepth(26);

    this.debris = scene.add.particles(0, 0, 'px', {
      emitting: false,
      speed: { min: 60, max: 260 },
      lifespan: { min: 250, max: 520 },
      scale: { min: 1.2, max: 2.6 },
      rotate: { min: 0, max: 360 },
      alpha: { start: 1, end: 0.4 },
    }).setDepth(24);

    this.debrisFrames = scene.textures.exists(DEBRIS.id) ? Array.from({ length: scene.textures.get(DEBRIS.id).frameTotal - 1 }, (_, i) => i) : [];
    this.debrisPx = this.debrisFrames.length > 0 ? scene.add.particles(0, 0, DEBRIS.id, { emitting: false }).setDepth(24) : null;

    this.dust = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 10, max: 40 },
      lifespan: { min: 220, max: 380 },
      scale: { start: 0.9, end: 1.8 },
      alpha: { start: 0.35, end: 0 },
      tint: 0x8a8370,
    }).setDepth(4);

    this.bloodDrops = scene.add.particles(0, 0, 'px', {
      emitting: false,
      speed: { min: 80, max: 300 },
      gravityY: 700,
      lifespan: { min: 220, max: 420 },
      scale: { min: 1, max: 2 },
      alpha: { start: 1, end: 0.6 },
    }).setDepth(LIGHTING.depth - 1);

    this.gearSparker = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 60, max: 260 },
      angle: { min: 180, max: 360 },
      gravityY: 520,
      lifespan: { min: 300, max: 700 },
      scale: { start: 0.55, end: 0 },
      color: [0xffffff, 0xffe27a, 0xff9a3c],
      colorEase: 'quad.out',
      blendMode: Phaser.BlendModes.ADD,
    }).setDepth(LIGHTING.depth + 1);

    this.steamer = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 20, max: 60 },
      angle: { min: 250, max: 290 },
      lifespan: { min: 500, max: 900 },
      scale: { start: 0.8, end: 2.6 },
      alpha: { start: 0.4, end: 0 },
      tint: 0xd8d4cc,
    }).setDepth(LIGHTING.depth - 0.5);

    this.dustCloud = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 20, max: 70 },
      lifespan: { min: 450, max: 850 },
      scale: { start: 1.2, end: 3.2 },
      alpha: { start: FEEL.chargeDust.alpha, end: 0 },
      tint: FEEL.chargeDust.tint,
    }).setDepth(LIGHTING.depth - 1);

    this.fizzer = scene.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 20, max: 70 },
      angle: { min: 240, max: 300 },
      lifespan: { min: 260, max: 520 },
      scale: { start: 0.6, end: 1.4 },
      alpha: { start: 0.55, end: 0 },
      tint: COLORS.toxic,
      blendMode: Phaser.BlendModes.ADD,
    }).setDepth(LIGHTING.depth + 1);

    this.markG = scene.add.graphics().setDepth(27);
    this.markLayer = new PixelLayer(scene, this.markG, 27);

    const ADD = Phaser.BlendModes.ADD;
    this.glowLayer = new PixelLayer(scene, [this.fizzer, this.gearSparker], LIGHTING.depth + 1).setBlendMode(ADD);
    this.particleLayers.push(
      new PixelLayer(scene, this.dust, 4),
      new PixelLayer(scene, [this.bloodDrops, this.steamer], LIGHTING.depth - 1),
      // 冲锋烟尘画在光照图上面：A3 里烟尘在暗处也看得清（不发光，只是不被压暗）
      new PixelLayer(scene, this.dustCloud, LIGHTING.depth + 0.3),
      this.glowLayer,
      new PixelLayer(scene, this.debrisPx ? [this.debris, this.debrisPx] : [this.debris], 24),
      new PixelLayer(scene, this.sparks, 26).setBlendMode(ADD),
    );
  }

  /** 再加一层粒子图层，每帧跟着别的层一起画 */
  addLayer(layer: PixelLayer): PixelLayer {
    this.particleLayers.push(layer);
    return layer;
  }

  // ———————————————————————— 时间 ————————————————————————

  /** 每帧最先调用：传真实 dt，返回世界 dt（已含卡帧和慢动作），并同步 Phaser 各系统的时间缩放 */
  frame(realDt: number): number {
    this.realClock += realDt;
    this.frameTrauma = 0;
    this.budget = FEEL.particles.perFrameBudget;
    this.hitstopCooldown = Math.max(0, this.hitstopCooldown - realDt);
    this.slowCooldown = Math.max(0, this.slowCooldown - realDt);
    this.multiCooldown = Math.max(0, this.multiCooldown - realDt);
    let dt = this.stop.scale(realDt, 0.02);
    this.slowFactor = this.slow.current() * this.bulletScale;
    dt = this.slow.scale(dt) * this.bulletScale;
    this.timeScale = realDt > 0 ? dt / realDt : 1;
    const ts = Math.max(0.02, this.timeScale);
    this.scene.tweens.timeScale = ts;
    this.scene.time.timeScale = ts;
    this.scene.anims.globalTimeScale = ts;
    this.sparks.timeScale = ts;
    this.debris.timeScale = ts;
    this.dust.timeScale = ts;
    this.fizzer.timeScale = ts;
    this.steamer.timeScale = ts;
    this.dustCloud.timeScale = ts;
    this.gearSparker.timeScale = ts;
    this.bloodDrops.timeScale = ts;
    return dt;
  }

  get frozen(): boolean {
    return this.stop.active;
  }

  hitstop(kind: HitstopKind, force = false): void {
    if (kind === 'cooldown') return;
    const sec = FEEL.hitstop[kind];
    const minor = kind === 'hit' || kind === 'kill' || kind === 'bossHit';
    if (minor && !force) {
      if (this.hitstopCooldown > 0) return;
      this.hitstopCooldown = FEEL.hitstop.cooldown;
    }
    this.stop.request(sec);
  }

  slowmo(kind: 'eliteKill' | 'bossDeath' | 'playerDeath' | 'spinSlash'): void {
    const s = FEEL.slowmo[kind];
    this.slowBy(s.factor, s.duration, kind !== 'eliteKill');
  }

  /** 这一刀 / 这一炸杀了几只：够数就给一档慢镜头（FEEL.slowmo.massKill）。返回给没给 */
  massKill(source: 'slash' | 'blast', kills: number): boolean {
    const tier = massKillTier(kills, FEEL.slowmo.massKill[source]);
    return tier ? this.slowBy(tier.factor, tier.duration) : false;
  }

  /** 慢下来：冷却期间只有更慢的一档能顶掉；force（BOSS 死）不看冷却 */
  private slowBy(factor: number, duration: number, force = false): boolean {
    if (!force && this.slowCooldown > 0 && factor >= this.lastSlow) return false;
    this.slow.trigger(factor, duration);
    this.lastSlow = factor;
    this.slowCooldown = FEEL.slowmo.cooldown;
    return true;
  }

  /** 记一次击杀，短时间杀够多只返回 true（喊 MULTI KILL!）。慢动作不在这里给了，见 massKill */
  noteKill(): boolean {
    const now = this.realClock;
    this.recentKills.push(now);
    while (this.recentKills.length && now - this.recentKills[0] > FEEL.slowmo.multiKillWindow) this.recentKills.shift();
    if (this.recentKills.length >= FEEL.slowmo.multiKillCount && this.multiCooldown <= 0) {
      this.multiCooldown = FEEL.slowmo.multiKillCooldown;
      this.recentKills.length = 0;
      return true;
    }
    return false;
  }

  // ———————————————————————— 镜头 ————————————————————————

  trauma(amount: number): void {
    const room = Math.max(0, FEEL.shake.perFrameCap - this.frameTrauma);
    const add = Math.min(room, amount);
    this.frameTrauma += add;
    this.shake.add(add);
  }

  /** 大事件（过热、BOSS 死亡）：不受每帧上限 */
  bigTrauma(amount: number): void {
    this.shake.add(amount);
  }

  /** 推镜：朝 dir 推几格 × 几帧（FEEL.punch 里的一档）。同时来的只取最大的 */
  punch(dir: number, p: Punch): void {
    this.punchCam.punch(dir, p);
  }

  /**
   * 每帧在世界更新之后调用：跟随 + 前置 + 震屏（震屏用真实时间，卡帧时镜头仍在晃）。
   * kx、ky 是骑士的世界坐标，lift 是贴北墙时镜头往上抬多少（屏幕像素）。
   * 2026-11-25 修抖：原来镜头对「骑士 + 前瞻」整体做缓动再单独对齐格子，骑士自己也单独对齐格子，
   * 两边按各自的节奏进位，骑士在屏幕上来回跳 1 格（实测 10 秒 85 次来回）。现在镜头中心 = 对齐后的骑士 + 对齐后的偏移，
   * 只有偏移（前瞻、上抬）做缓动，骑士在屏幕上只在偏移变的时候朝一个方向挪，不再来回跳。
   */
  camera(realDt: number, kx: number, ky: number, heading: number, gear: number, lift = 0): void {
    const cam = this.scene.cameras.main;
    const s = PIXEL.scale;
    const ahead = FEEL.speed.lookAheadPerGear * gear;
    const k = 1 - Math.exp(-realDt * 7);
    this.offX += (Math.cos(heading) * ahead - this.offX) * k;
    this.offY += (Math.sin(heading) * ahead - lift - this.offY) * k;
    const o = this.shake.update(realDt);
    const pc = this.punchCam.step();
    const m = settings().shake;
    const g = (v: number) => Math.round(v / s) * s;
    // 骑士按 snap 对齐（和 GameScene 里画骑士用的同一个），偏移、震屏、推镜各自整格
    cam.setScroll(
      g(kx) + g(this.offX) + g(o.x * m) + Math.round(pc.x * m) * s - cam.width / 2,
      g(ky) + g(this.offY) + g(o.y * m) + Math.round(pc.y * m) * s - cam.height / 2,
    );
    cam.setRotation(o.angle * m);
    const wantZoom = 1 - FEEL.speed.zoomPerGear * (gear - 1);
    cam.setZoom(Phaser.Math.Linear(cam.zoom, wantZoom, 1 - Math.exp(-realDt * 3)));
  }

  // ———————————————————————— 粒子 ————————————————————————

  private take(n: number): number {
    const k = Math.max(0, Math.min(n, this.budget));
    this.budget -= k;
    return k;
  }

  /** 命中火花：沿刀的方向喷出 */
  hitSparks(x: number, y: number, dir: number, priority = false): void {
    const [lo, hi] = FEEL.particles.hitSparks;
    const want = Phaser.Math.Between(lo, hi);
    const n = priority ? want : this.take(want);
    if (n <= 0) return;
    const deg = Phaser.Math.RadToDeg(dir);
    this.sparks.setConfig({
      ...this.sparksBase(),
      angle: { min: deg - 35, max: deg + 35 },
    });
    this.sparks.explode(n, x, y);
  }

  /** 刀光碎掉时崩出来的火星：比命中火花慢、少，顺着 dir 飞一小段就灭 */
  embers(x: number, y: number, dir: number, n: number): void {
    const k = this.take(n);
    if (k <= 0) return;
    const E = FEEL.slash.embers;
    const deg = Phaser.Math.RadToDeg(dir);
    this.sparks.setConfig({
      ...this.sparksBase(),
      speed: { min: E.speed[0], max: E.speed[1] },
      lifespan: { min: E.lifeMs[0], max: E.lifeMs[1] },
      scale: { start: E.scale, end: 0 },
      angle: { min: deg - E.spreadDeg, max: deg + E.spreadDeg },
    });
    this.sparks.explode(k, x, y);
  }

  private sparksBase(): Phaser.Types.GameObjects.Particles.ParticleEmitterConfig {
    return {
      emitting: false,
      speed: { min: 160, max: 520 },
      lifespan: { min: 100, max: 250 },
      scale: { start: 0.7, end: 0 },
      color: [0xffffff, 0xffe27a, 0xff9a3c],
      colorEase: 'quad.out',
      blendMode: Phaser.BlendModes.ADD,
    };
  }

  /** 全方向的大爆发（过热、BOSS） */
  burst(x: number, y: number, n: number, colors: number[]): void {
    this.sparks.setConfig({ ...this.sparksBase(), speed: { min: 200, max: 900 }, lifespan: { min: 180, max: 520 }, scale: { start: 1.3, end: 0 }, color: colors, angle: { min: 0, max: 360 } });
    this.sparks.explode(n, x, y);
  }

  /** 溅血：n 滴，朝 dir 方向 ±spread 度喷（占粒子预算） */
  bleed(x: number, y: number, dir: number, n: number, color: number, spread = 55): void {
    const k = this.take(n);
    if (k <= 0) return;
    const deg = Phaser.Math.RadToDeg(dir);
    this.bloodDrops.setConfig({
      emitting: false,
      speed: { min: 80, max: 300 },
      gravityY: 700,
      lifespan: { min: 220, max: 420 },
      scale: { min: 1, max: 2 },
      alpha: { start: 1, end: 0.6 },
      tint: color,
      angle: { min: deg - spread, max: deg + spread },
    });
    this.bloodDrops.explode(k, x, y);
  }

  /** 齿轮咬合处崩火花（n 颗，占粒子预算） */
  gearSparks(x: number, y: number, n: number): void {
    const k = this.take(n);
    if (k > 0) this.gearSparker.explode(k, x, y);
  }

  /** 背包冒蒸汽 / 降档喷灰烟（n 团，占粒子预算） */
  steam(x: number, y: number, n: number, spread = 5): void {
    const k = this.take(n);
    for (let i = 0; i < k; i++) this.steamer.emitParticleAt(x + (Math.random() * 2 - 1) * spread, y + (Math.random() * 2 - 1) * spread, 1);
  }

  /** 冲锋烟尘：在 (x, y) 往 dir 的反方向散开 n 团（占粒子预算） */
  chargeDust(x: number, y: number, dir: number, n: number): void {
    const k = this.take(n);
    if (k <= 0) return;
    const back = Phaser.Math.RadToDeg(dir) + 180;
    this.dustCloud.setConfig({
      emitting: false,
      speed: { min: 20, max: 70 },
      lifespan: { min: 450, max: 850 },
      scale: { start: 1.2, end: 3.2 },
      alpha: { start: FEEL.chargeDust.alpha, end: 0 },
      tint: FEEL.chargeDust.tint,
      angle: { min: back - 50, max: back + 50 },
    });
    this.dustCloud.explode(k, x, y);
  }

  /** 小火花：往上半圈崩（过热预警、锁档解除） */
  sparkle(x: number, y: number, n: number, colors: number[]): void {
    const k = this.take(n);
    if (k <= 0) return;
    this.sparks.setConfig({ ...this.sparksBase(), speed: { min: 80, max: 280 }, lifespan: { min: 120, max: 320 }, scale: { start: 0.6, end: 0 }, color: colors, angle: { min: 200, max: 340 } });
    this.sparks.explode(k, x, y);
  }

  /**
   * 发光粒子的灯（LIGHTING.particles）：火星、齿轮火花、腐蚀液绿烟每颗一盏小灯，越到寿命末尾越暗，最亮的 max 颗优先。
   * add 和 Lighting.add 一样（世界坐标、半径屏幕像素）
   */
  particleLights(add: (x: number, y: number, r: number, color: number, a: number) => void): void {
    const P = LIGHTING.particles;
    const list: { x: number; y: number; r: number; c: number; a: number }[] = [];
    const take = (em: Phaser.GameObjects.Particles.ParticleEmitter, spec: { radius: number; intensity: number }, color?: number): void => {
      em.forEachAlive((p) => {
        const a = spec.intensity * (1 - p.lifeT);
        if (a > 0.02) list.push({ x: p.x, y: p.y, r: spec.radius, c: color ?? p.tint, a });
      }, this);
    };
    take(this.sparks, P.spark);
    take(this.gearSparker, P.gear);
    take(this.fizzer, P.fizz, COLORS.toxic);
    if (list.length > P.max) list.sort((a, b) => b.a - a.a).length = P.max;
    for (const l of list) add(l.x, l.y, l.r, l.c, l.a);
  }

  /** 粒子图层：每帧在镜头定下来之后调用 */
  renderParticles(): void {
    for (const l of this.particleLayers) l.render();
  }

  /** 腐蚀液：脚下冒绿烟（n 缕，占粒子预算） */
  fizz(x: number, y: number, n: number, spread = 16): void {
    const k = this.take(n);
    for (let i = 0; i < k; i++) this.fizzer.emitParticleAt(x + (Math.random() * 2 - 1) * spread, y + (Math.random() * 2 - 1) * spread * 0.5, 1);
  }

  /** 死亡碎屑 + 地面残骸（残留物：Vlambeer 的 permanence） */
  death(x: number, y: number, r: number, dir: number, big: boolean): void {
    const [lo, hi] = FEEL.particles.deathDebris;
    const n = big ? this.take(FEEL.particles.eliteDebris) : this.take(Phaser.Math.Between(lo, hi));
    if (n > 0) {
      const deg = Phaser.Math.RadToDeg(dir);
      // 像素零件：螺栓、齿轮、铁片，按整数倍放大、不旋转（旋转会把像素格拉斜）
      const parts = this.debrisPx ? Math.round(n * DEBRIS.partsFrac) : 0;
      if (this.debrisPx && parts > 0) {
        this.debrisPx.setConfig({
          emitting: false,
          frame: { frames: this.debrisFrames, cycle: false },
          speed: { min: 60, max: big ? 420 : 280 },
          lifespan: { min: 300, max: 600 },
          scale: PIXEL.scale,
          alpha: { start: 1, end: 0.3 },
          angle: { min: deg - 70, max: deg + 70 },
        });
        this.debrisPx.explode(parts, x, y);
      }
      if (n - parts <= 0) {
        this.stampDecal(x, y, r, dir);
        return;
      }
      this.debris.setConfig({
        emitting: false,
        speed: { min: 60, max: big ? 420 : 280 },
        lifespan: { min: 250, max: 520 },
        scale: { min: 1.2, max: big ? 3.6 : 2.6 },
        rotate: { min: 0, max: 360 },
        alpha: { start: 1, end: 0.4 },
        angle: { min: deg - 70, max: deg + 70 },
        color: parts > 0 ? [COLORS.toxic] : [0x9aa3ae, 0x6b7280, COLORS.toxic],
      });
      this.debris.explode(n - parts, x, y);
    }
    this.stampDecal(x, y, r, dir);
  }

  /** 在地面残骸层上盖一个油渍 + 几块零件（只画一次，之后每帧零开销） */
  private stampDecal(x: number, y: number, r: number, dir: number): void {
    const s = FEEL.decals.scale;
    const lx = (x - this.decalOrigin.x) * s;
    const ly = (y - this.decalOrigin.y) * s;
    const g = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const rr = r * s;
    g.fillStyle(0x15130f, 0.45).fillEllipse(lx + Math.cos(dir) * rr * 0.6, ly + Math.sin(dir) * rr * 0.6, rr * 2.4, rr * 1.4);
    g.fillStyle(0x0e0d0b, 0.35).fillCircle(lx, ly, rr * 0.7);
    for (let i = 0; i < FEEL.decals.scraps; i++) {
      const a = dir + Phaser.Math.FloatBetween(-1.2, 1.2);
      const d = Phaser.Math.FloatBetween(rr * 0.5, rr * 2);
      g.fillStyle(i === 0 ? 0x6b7280 : 0x4d5562, 0.9).fillRect(lx + Math.cos(a) * d, ly + Math.sin(a) * d, Math.max(1, 3 * s * 2), Math.max(1, 2 * s * 2));
    }
    this.decals.draw(g);
    g.destroy();
  }

  /** 命中星：命中点画一个四角星，持续几帧 */
  hitmark(x: number, y: number, size = 18): void {
    if (!FEEL.hitmark.enabled) return;
    this.marks.push({ x, y, t: FEEL.hitmark.life, rot: Phaser.Math.FloatBetween(0, Math.PI / 2), size });
  }

  // ———————————————————————— 速度反馈 ————————————————————————

  /** 高档残影 + 脚下扬尘 */
  motion(dt: number, knight: Phaser.GameObjects.Sprite, gear: number, heading: number, tint: number): void {
    this.dustT -= dt;
    if (this.dustT <= 0) {
      this.dustT = FEEL.speed.dustEvery / Math.max(1, gear * 0.6);
      this.dust.setConfig({ emitting: false, speed: { min: 10, max: 40 }, lifespan: { min: 220, max: 380 }, scale: { start: 0.9, end: 1.8 }, alpha: { start: 0.35, end: 0 }, tint: 0x8a8370, angle: { min: Phaser.Math.RadToDeg(heading) + 150, max: Phaser.Math.RadToDeg(heading) + 210 } });
      this.dust.explode(1, knight.x - Math.cos(heading) * 14, knight.y + 16);
    }
    if (!FEEL.speed.afterimages || gear < FEEL.speed.afterimageFromGear) return;
    const life = FEEL.speed.afterimageLifePerGear * (gear - FEEL.speed.afterimageFromGear + 1);
    this.ghostT -= dt;
    if (this.ghostT > 0) return;
    this.ghostT = FEEL.speed.afterimageEvery;
    let ghost = this.ghosts.find((g) => !g.visible);
    if (!ghost) {
      ghost = this.scene.add.image(0, 0, knight.texture.key);
      this.ghosts.push(ghost);
    }
    ghost.setTexture(knight.texture.key, knight.frame.name)
      .setPosition(knight.x, knight.y)
      .setOrigin(knight.originX, knight.originY)
      .setScale(knight.scaleX, knight.scaleY)
      .setFlipX(knight.flipX)
      .setDepth(knight.depth - 1e-4)
      .setTintFill(tint)
      .setAlpha(FEEL.speed.afterimageAlpha)
      .setVisible(true);
    this.scene.tweens.add({ targets: ghost, alpha: 0, duration: life * 1000, onComplete: () => ghost!.setVisible(false) });
  }

  // ———————————————————————— 绘制 ————————————————————————

  /** 每帧画命中星（用真实时间，卡帧时也能看见） */
  drawMarks(realDt: number): void {
    const g = this.markG;
    g.clear();
    for (let i = this.marks.length - 1; i >= 0; i--) {
      const m = this.marks[i];
      m.t -= realDt;
      if (m.t <= 0) {
        this.marks[i] = this.marks[this.marks.length - 1];
        this.marks.pop();
        continue;
      }
      const p = m.t / FEEL.hitmark.life;
      const s = m.size * (0.6 + 0.6 * (1 - p));
      const pts: Phaser.Math.Vector2[] = [];
      for (let k = 0; k < 8; k++) {
        const a = m.rot + (k / 8) * Math.PI * 2;
        const rr = k % 2 === 0 ? s : s * 0.22;
        pts.push(new Phaser.Math.Vector2(m.x + Math.cos(a) * rr, m.y + Math.sin(a) * rr));
      }
      g.fillStyle(0xffffff, Math.min(1, p * 1.5)).fillPoints(pts, true);
    }
    this.markLayer.render();
  }
}

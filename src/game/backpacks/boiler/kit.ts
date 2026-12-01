import Phaser from 'phaser';
import { BREAK, MISSILE, MODS, gearSpec, HEAT, OVERHEAT, PLAYER, SHIFT } from '../../../data/balance';
import { COLORS } from '../../../data/placeholders';
import { spinRuns } from '../../../rules/spinRaster';
import { attackIntervalMul, capToView, chainNext, inChainZone, recallAt, zeroRange, zeroShotsDue } from '../../../rules/mods';
import { DEG, TAU } from '../../../rules/geometry';
import { slashRuns } from '../../../rules/slashRaster';
import { FEEL } from '../../../data/feel';
import { ENEMY_DEATH } from '../../../data/sprites';
import { ATMOSPHERE, LIGHTING, PIXEL } from '../../../data/pixel';
import { snap } from '../../lighting';
import { blastRuns, emberPoints, emberRuns, ringRuns, type BlastLook } from '../../../rules/burstRaster';
import { craterGlowRuns, craterRuns } from '../../../rules/groundMarks';
import { displayScale } from '../../assets';
import { settings } from '../../settings';
import { VO, VO_PRIORITY, VO_RULES } from '../../../data/audio';
import { SpinFx } from '../../spinFx';
import { DEBUG, MAX_ENEMY_R, type Enemy, type GameScene } from '../../scenes/GameScene';
import type { PackKit } from '../kit';

/**
 * 背包一号「锅炉」在场景里的部分（规则在 src/rules/backpack/boiler.ts，换挡和热量在 src/rules/drivetrain.ts）：
 * 热量和过热爆炸、零档射击（MODS.zero）、连锁斩击和旋风斩（MODS.slash）、导弹冲刺 / 磁力炸弹 / 冲击波回收（MODS.rocket）、
 * 背包冒蒸汽崩火花、改造的画面。下半截是原来写在 GameScene 里的代码，原样搬过来（场景的东西都改成走 this.g）。
 */
export class BoilerKit implements PackKit {
  /** 零档（零档射击改造）：现在的速度（降到 0 档后慢慢停）；降到 0 档那一刻的速度、降档后滑了多久（MODS.zero.slideSec） */
  private zeroV = 0;
  private zeroV0 = 0;
  private zeroSlideT = 0;
  /** 按住多久了（蓄力）、扫射了多久（-1 = 没在扫，真实秒） */
  private zeroHoldT = 0;
  private zeroFireT = -1;
  /** 这一轮零档扫射已经打了几发（MODS.zero.shots） */
  private zeroShotsFired = 0;
  /** 零档冷却圈：冷却中想进 0 档的红闪、冷却好了的白闪还剩几秒（真实时间）；圈中间的换弹图标 */
  private zeroDenyT = 0;
  private zeroReadyT = 0;
  private zeroIcon: Phaser.GameObjects.Image | null = null;
  /** 上一声零档枪声的时刻（秒，真实时间） */
  private zeroSfxAt = -1;
  /** 子弹时间开着没（零档 3 级） */
  private bulletTime = false;
  private zeroCharging = false;
  /** 零档扫射的曳光（世界坐标，剩几秒，真实时间） */
  private tracers: { x0: number; y0: number; x1: number; y1: number; t: number }[] = [];
  /** 连锁斩击进行中（过热斩击 3 级） */
  private chain: { phase: 'hop' | 'pause'; t: number; fromX: number; fromY: number; target: Enemy; dir: number; hops: number; hit: Set<Enemy> } | null = null;
  /** 身前的连锁指示区里现在有没有能砍的（画指示区用）；连锁冷却还剩几秒、充满后闪的计时（真实秒） */
  private chainReady = false;
  private chainCd = 0;
  private chainBlinkT = 0;
  /** 连斩还在砍的时候手没松、按到了升档时长：等连斩砍完再升这一档 */
  private upAfterChain = false;
  /** 旋风斩这一次往哪边转（每次换一边）；旋风斩第二版的刀光和火星 */
  private spinSide: 1 | -1 = 1;
  private readonly spinFx = new SpinFx();
  /** 磁力炸弹（火箭冲刺 2 级）：这一刻掉的零件炸完要飞回来、能回血 */
  private magnetDrops = false;
  /** 冲击波回收（火箭冲刺 3 级）的环 */
  private recalls: { x: number; y: number; r0: number; t: number; dmg: number; hit: Set<Enemy>; seed: number; back?: boolean }[] = [];
  /** 导弹冲刺还冲几秒；下一股尾焰还剩几秒 */
  private missileT = 0;
  private missileJetT = 0;
  /** 背包冒蒸汽、快过热时崩火花的累计（每帧攒小数，够 1 个就出一个） */
  private steamT = 0;
  private warnSparkT = 0;

  constructor(private readonly g: GameScene) {}

  // ———————————————————————————— 钩子（PackKit） ————————————————————————————

  preMove(dt: number): void {
    const g = this.g;
    this.tryChainHold();
    this.updateZero(g.realDt);
    for (const ev of g.drive.update(dt, g.controls.pendingTap())) {
      if (ev.type === 'overheat') this.overheat(ev.gear);
      else if (ev.type === 'unlocked') {
        // 又能换挡了：背包崩一圈火花（原来是屏幕大字 SHIFT READY）
        const c = g.corePos();
        g.feel.sparkle(c.x, c.y, FEEL.body.readySparks, [0xffffff, COLORS.heat0]);
        g.announce('SHIFT READY', COLORS.heat0, 26);
      }
      else if (ev.type === 'warn' && ev.on) g.audio.sfx('sfx_heat_warning');
    }
  }

  overrideMove(rdt: number): boolean {
    if (!this.chain) return false;
    this.updateChain(rdt);
    return true;
  }

  turnRate(base: number): number {
    return this.missileT > 0 ? MISSILE.turnDegPerSec : base;
  }

  moveSpeed(speed: number, dt: number): { speed: number; dt: number } {
    if (this.missileT > 0) speed = MISSILE.speed;
    // 零档：从降档那一刻的速度往前滑 slideSec 秒、越滑越慢。滑行按真实时间走（3 级子弹时间只慢别人，不然会滑 5 倍那么久）
    let moveDt = dt;
    if (this.g.drive.gear === 0) {
      const Z = MODS.zero;
      if (this.bulletTime) moveDt = this.g.realDt;
      this.zeroSlideT += moveDt;
      const k = Math.min(1, this.zeroSlideT / Z.slideSec);
      this.zeroV = this.zeroV0 * Math.pow(1 - k, Z.slideEase);
      speed = this.zeroV;
    } else {
      this.zeroV = speed;
      this.zeroV0 = speed;
      this.zeroSlideT = 0;
    }
    return { speed, dt: moveDt };
  }

  afterMove(dt: number, hitWall: boolean): void {
    if (this.missileT > 0) this.flyMissile(dt, hitWall);
  }

  postMove(rdt: number): void {
    // 连锁斩击的冷却（真实时间）：转满那一下点线闪几下
    if (this.chainCd > 0) {
      this.chainCd = Math.max(0, this.chainCd - rdt);
      if (this.chainCd === 0) this.chainBlinkT = MODS.slash.readyBlinks * 2 * MODS.slash.blinkSec;
    }
    this.chainBlinkT = Math.max(0, this.chainBlinkT - rdt);
  }

  afterPlace(): void {
    // 连锁中：骑士画到压暗层和光照上面，在怪堆里一眼看得见
    if (this.chain) {
      this.g.knight.setDepth(21).setAlpha(1);
      this.g.flamesBehind.setDepth(20.9);
    }
  }

  body(dt: number): void {
    this.updateBody(dt);
  }

  interceptUpshift(): boolean {
    // 连锁斩击还在砍：这次升档等它砍完再升
    if (this.chain) {
      this.upAfterChain = true;
      return true;
    }
    // 快过热时升档 = 导弹冲刺（火箭冲刺改造 1 级才有）：先冲出去，再就地引爆
    if (this.g.stats.rocketLv >= 1 && this.g.drive.canLaunch()) {
      this.launchMissile();
      return true;
    }
    // 连锁斩击不在这里放了（2026-11-30 改成按住 Shift chainHoldSec 秒就放，见 tryChainHold）
    return false;
  }

  onUpshifted(afterChain: boolean): void {
    // 旋风斩（过热斩击 1 级，2026-11-27 重做）：每次升档都在身边一圈 360° 大斩；连锁斩击触发时不放（它收尾自己有一圈）
    if (this.g.stats.slashLv >= 1 && !this.chain && !afterChain) this.spinSlash();
  }

  interceptDownshift(): boolean {
    if (!this.g.drive.zeroDenied()) return false;
    // 零档射击还在冷却：进不去，档位表抖一下、冷却圈闪红、提示音（2026-11-27 Jacky）
    this.zeroDenyT = MODS.zero.cdRing.denySec;
    this.g.events.emit('gaugedeny');
    this.g.sfxOr('sfx_zero_denied', 'sfx_heat_warning', { volume: 0.8 });
    return true;
  }

  onDownshifted(): void {
    const g = this.g;
    if (g.drive.gear !== 0) return;
    g.sfxOr('sfx_gear_zero', 'sfx_downshift');
    // 进 0 档急冷（热量在 drivetrain 里降）：冷却音 + 背包喷一大团蒸汽
    if (g.stats.zeroLv >= 1) {
      g.sfxOr('sfx_zero_cool', 'sfx_downshift', { volume: 0.9 });
      const c = g.corePos();
      g.feel.steam(c.x, c.y, MODS.zero.quenchPuff, 14);
    }
  }

  canSpecialUpshift(): boolean {
    return this.g.stats.rocketLv >= 1 && this.g.drive.canLaunch();
  }

  takesOver(): boolean {
    return this.chain !== null;
  }

  dashing(): boolean {
    return this.missileT > 0;
  }

  stopped(): boolean {
    return this.zeroStopped();
  }

  ringRadius(): number | null {
    const Z = MODS.zero;
    const on = this.g.drive.gear === 0 && (this.zeroCharging || (this.zeroFireT >= 0 && this.zeroFireT < Z.fireSec));
    return on ? this.zeroReach() : null;
  }

  dropFlags(): { homing: number; speed: number; healPerEnergy: number } {
    const M = MODS.rocket.magnet;
    return this.magnetDrops ? { homing: M.delaySec, speed: M.speed, healPerEnergy: M.healPerEnergy } : { homing: -1, speed: 0, healPerEnergy: 0 };
  }

  attackIntervalMul(): number {
    const g = this.g;
    return attackIntervalMul(g.stats.slashLv, g.drive.heatFrac, g.drive.locked, MODS.slash.hotMul, MODS.slash.lockedMul);
  }

  intensity(): number {
    return this.g.drive.heatFrac;
  }

  glowColor(): number {
    return this.heatColor();
  }

  onKnightDown(): void {
    this.missileT = 0;
    this.setBulletTime(false);
  }

  onFloorCleared(): void {
    this.setBulletTime(false);
    this.chain = null;
    this.upAfterChain = false;
  }

  onRunEnd(): void {
    this.setBulletTime(false);
  }

  drawUnder(dt: number, rdt: number, g: Phaser.GameObjects.Graphics): void {
    this.drawMods(dt, rdt, g);
  }

  drawOver(g: Phaser.GameObjects.Graphics): void {
    this.drawZeroCooldown(g);
  }

  drawFx(rdt: number, g: Phaser.GameObjects.Graphics): void {
    this.spinFx.update(rdt);
    this.spinFx.draw(g);
  }

  // ———————————————————————————— 锅炉的机制（原来在 GameScene 里） ————————————————————————————

  private heatColor(): number {
    const heat = this.g.drive.heatFrac;
    const C = Phaser.Display.Color;
    const c = heat < 0.5
      ? C.Interpolate.ColorWithColor(C.ValueToColor(COLORS.heat0), C.ValueToColor(COLORS.heat1), 100, heat * 200)
      : C.Interpolate.ColorWithColor(C.ValueToColor(COLORS.heat1), C.ValueToColor(COLORS.heat2), 100, (heat - 0.5) * 200);
    return C.GetColor(c.r, c.g, c.b);
  }

  /** 热量画在骑士身上：热了背包冒蒸汽，快过热时崩火花，锁档时大团蒸汽（核心颜色在 draw 里画） */
  private updateBody(dt: number): void {
    const B = FEEL.body;
    const heat = this.g.drive.heatFrac;
    const c = this.g.corePos();
    let rate = 0;
    if (this.g.drive.locked) rate = B.steam.lockedPerSec;
    else if (heat >= B.steam.fromHeat) rate = B.steam.perSecMin + ((B.steam.perSecMax - B.steam.perSecMin) * (heat - B.steam.fromHeat)) / (1 - B.steam.fromHeat);
    this.steamT += rate * dt;
    const n = Math.floor(this.steamT);
    this.steamT -= n;
    if (n > 0) this.g.feel.steam(c.x, c.y, n);
    if (!this.g.drive.locked && heat >= HEAT.warnAt / HEAT.max) {
      this.warnSparkT += B.warn.sparksPerSec * dt;
      const k = Math.floor(this.warnSparkT);
      this.warnSparkT -= k;
      if (k > 0) this.g.feel.sparkle(c.x, c.y, k, [0xffffff, COLORS.heat0, COLORS.heat1]);
    } else {
      this.warnSparkT = 0;
    }
  }

  /** 发射导弹冲刺（MISSILE）：升档的特效全上、最高档那一圈也出，然后冲 MISSILE.sec 秒 */
  private launchMissile(): void {
    if (!this.g.drive.launch()) return;
    this.g.ringKick('up');
    this.g.level.onSkill?.('rocket');
    this.missileT = MISSILE.sec;
    this.missileJetT = 0;
    this.g.attackT = Math.max(this.g.attackT, MISSILE.sec);
    this.g.pendingHits.length = 0;
    this.g.audio.sfx('sfx_upshift', { detune: 600 });
    this.g.feel.hitstop('upshift', true);
    this.g.feel.punch(this.g.heading + Math.PI, FEEL.punch.upshiftTop);
    this.g.shiftPulseT = FEEL.shiftBeat.pulse.sec;
    this.g.upshiftFx(true);
  }

  /** 冲刺中：每隔几帧往身后喷一股火；时间到或撞到场地边缘就引爆 */
  private flyMissile(dt: number, hitWall: boolean): void {
    this.missileT -= dt;
    this.missileJetT -= dt;
    if (this.missileJetT <= 0) {
      this.missileJetT = FEEL.missileFx.jetEverySec;
      const U = FEEL.upshiftFx;
      const S = PIXEL.scale;
      const tones = FEEL.slash.tones[FEEL.slash.tones.length - 1];
      const seed = ++this.g.fxSeed;
      const dir = this.g.heading + Math.PI;
      const M = FEEL.missileFx;
      this.g.rasterFx.add({
        x: this.g.kx, y: this.g.ky - U.jet.lift * S, layer: 'under', holds: U.jet.look.frames, tones,
        build: (f) => slashRuns({ kind: 'thrust', dir, r: U.jet.start + M.jetLen, half: 0, side: 1, width: M.jetWidth, start: U.jet.start, seed }, f, U.jet.look),
      });
      for (let i = 0; i < M.sparks; i++) this.g.feel.embers(this.g.kx - Math.cos(this.g.heading) * 12, this.g.ky - 8 - Math.sin(this.g.heading) * 12, dir + (Math.random() - 0.5) * 0.9, 1);
    }
    if (this.missileT <= 0 || hitWall) {
      this.missileT = 0;
      const ev = this.g.drive.detonate();
      if (ev.type === 'overheat') this.overheat(ev.gear, MISSILE.radiusMul, MISSILE.damageMul);
    }
  }

  /**
   * 过热爆炸的像素特效（FEEL.overheatFx）：火球（第 1 帧浅色实心、第 2 帧深色实心，然后火球长出来、往上飘、变冷、碎掉）、
   * 晚 2 帧的冲击环（扩到伤害半径）、地上的焦痕和余烬。设置里关了闪烁就不画那两帧实心圆
   */
  private overheatFx(radius: number): void {
    const O = FEEL.overheatFx;
    const S = PIXEL.scale;
    const R = radius / S;
    const x = this.g.kx;
    const y = this.g.ky;
    const seed = ++this.g.fxSeed;
    const blastSpec = { r: R * O.blast.rMul, seed };
    const skip = settings().flashes ? 0 : 2;
    const frames = O.blast.look.frames.slice(skip);
    // 火球和冲击环按真实时间播：过热的卡帧会让第一帧的白色实心圆停太久
    this.g.rasterFx.add({ x, y: y - O.blast.lift * S, layer: 'fx', holds: frames, tones: O.blast.tones, realtime: true, build: (f) => blastRuns(blastSpec, f + skip, O.blast.look) });
    this.g.rasterFx.add({ x, y, layer: 'fx', holds: O.ring.look.frames, tones: O.ring.tones, delay: O.ring.delay, realtime: true, build: (f) => ringRuns({ r: R, seed: seed + 1 }, f, O.ring.look) });
    // 爆炸坑（每次的形状、裂缝、碎石都不一样）：先整块留着，最后 fadeSec 秒分几步一块块消失
    const SC = O.scorch;
    const steps = 4;
    const stay = Math.round((SC.sec - SC.fadeSec) * 60);
    const fadeHold = Math.round((SC.fadeSec * 60) / steps);
    const scorchHolds = [{ hold: stay }, ...Array.from({ length: steps }, () => ({ hold: fadeHold }))];
    const craterR = R * SC.rMul;
    const craterSeed = seed + 2 + Math.floor(Math.random() * 100000);
    // 坑、裂缝的红光、余烬都只留在场地里：在场地边上炸，墙上和地图外面不留痕迹（onFloor）
    this.g.rasterFx.add({ x, y, layer: 'ground', holds: scorchHolds, tones: SC.tones, clip: this.g.onFloor, build: (f) => craterRuns(craterR, craterSeed, f / (steps + 1), SC.look) });
    // 坑里的裂缝先发红，从外往里一截截灭（画在光照上面）
    const glowN = Math.max(1, Math.round((SC.glow.sec * 60) / 6));
    this.g.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: glowN }, () => ({ hold: 6 })), tones: SC.glow.tones, delay: 6, clip: this.g.onFloor, build: (f) => craterGlowRuns(craterR, craterSeed, f / glowN, SC.look) });
    // 余烬：每 6 个游戏帧看一次哪些灭了
    const EM = O.embers;
    const points = emberPoints({ r: R * EM.rMul, seed: seed + 3 }, EM.count, 1);
    const n = Math.max(1, Math.round((EM.sec * 60) / 6));
    this.g.rasterFx.add({ x, y, layer: 'fx', holds: Array.from({ length: n }, () => ({ hold: 6 })), tones: EM.tones, delay: 8, clip: this.g.onFloor, build: (f) => emberRuns(points, f / n) });
  }

  /** 过热爆炸。导弹冲刺引爆时 radiusMul / damageMul 更大（MISSILE） */
  private overheat(gear: number, radiusMul = 1, damageMul = 1): void {
    this.g.overheats++;
    this.g.rumble.play('overheat');
    this.g.musicDuck();
    this.g.events.emit('hudpulse', 'heat', gear);
    this.g.level.onOverheat?.();
    this.g.overheatFlashT = LIGHTING.overheat.sec;
    const radius = OVERHEAT.radius * this.g.stats.blastRadiusMul * radiusMul;
    const dmg = OVERHEAT.damagePerGear * gear * this.g.stats.damageMul * damageMul;
    this.g.ringBurstAt(radius);
    this.g.deathWave = { x: this.g.kx, y: this.g.ky, r: radius, power: radiusMul > 1 ? ENEMY_DEATH.missilePower : 1, ringDelay: FEEL.overheatFx.ring.delay };
    let kills = 0;
    const missile = radiusMul > 1;
    this.magnetDrops = missile && this.g.stats.rocketLv >= 2;
    this.g.grid.forEachNear(this.g.kx, this.g.ky, radius + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      const d = Math.hypot(e.x - this.g.kx, e.y - this.g.ky);
      if (d > radius + e.r) return;
      const dir = Math.atan2(e.y - this.g.ky, e.x - this.g.kx);
      if (this.g.hitEnemy(e, dmg, dir, 0)) kills++;
      else this.g.shoveEnemy(e);
    });
    this.g.deathWave = null;
    if (this.magnetDrops && kills > 0) this.g.time.delayedCall(MODS.rocket.magnet.delaySec * 1000, () => this.g.sfxOr('sfx_magnet_pull', 'sfx_orb'));
    this.magnetDrops = false;
    if (missile && this.g.stats.rocketLv >= 3) {
      this.recalls.push({ x: this.g.kx, y: this.g.ky, r0: radius, t: 0, dmg: dmg * MODS.rocket.recall.damageMul, hit: new Set(), seed: ++this.g.fxSeed });
    }
    if (!DEBUG.god && !this.g.winning) {
      this.g.hp -= this.g.stats.maxHp * OVERHEAT.selfDamageFrac * this.g.stats.selfDamageMul;
      if (this.g.hp <= 0) this.g.die();
    }
    if (this.g.stats.burnZone) this.g.addBurn(this.g.kx, this.g.ky, radius * OVERHEAT.burnRadiusFrac, OVERHEAT.burnSec, OVERHEAT.burnDps);
    this.overheatFx(radius);
    // 爆炸把周围的雾吹散一大片
    const FO = ATMOSPHERE.fog.overheat;
    this.g.atmosphere.blow(this.g.kx, this.g.ky, radius * FO.radiusMul, FO.strength, FO.life);
    // 火星往四面八方崩（和刀光碎掉时的火星同一种；原来是一大把圆圆的光点，慢动作里像一锅泡泡）
    for (let i = 0; i < FEEL.overheatFx.sparks; i++) this.g.feel.embers(this.g.kx, this.g.ky - 20, (i / FEEL.overheatFx.sparks) * TAU + this.g.rng.next() * 0.5, 1);
    this.g.feel.bigTrauma(FEEL.trauma.overheat);
    this.g.feel.hitstop('overheat');
    // 这一炸杀得多就慢一下（FEEL.slowmo.massKill；原来每次过热都慢 0.4 秒，不管炸死几只）
    this.g.feel.massKill('blast', kills);
    // 原来这里整屏闪白 90 毫秒；2026-11-25 换成火球第一帧的白色实心圆，整屏闪白去掉（实测两个叠在一起，前 10 帧整屏发白）
    this.g.audio.sfx('sfx_overheat_boom');
    this.g.audio.voice(VO.overheat, VO_PRIORITY.high);
    this.g.time.delayedCall(VO_RULES.coolingDelaySec * 1000, () => {
      if (this.g.drive.locked && !this.g.ended) this.g.audio.voice(VO.cooling, VO_PRIORITY.low);
    });
    this.g.announce('OVERHEAT!', COLORS.heat1, 48);
  }

  /** 在零档、改造也有：一切到零档就开始蓄力（滑行时也算，2026-11-27 Jacky），到时间开火 */
  private zeroArmed(): boolean {
    return this.g.drive.gear === 0 && this.g.stats.zeroLv >= 1 && !this.g.drive.locked;
  }

  /** 零档停稳了（有没有改造都算）：骑士换成刹停的静止姿势，不再原地踏步 */
  private zeroStopped(): boolean {
    return this.g.parked || (this.g.drive.gear === 0 && this.zeroV <= MODS.zero.stopSpeed);
  }

  /**
   * 零档射击（MODS.zero）：一切到零档就自动蓄力（一边往前滑 slideSec 秒一边蓄），chargeSec 秒开火，每秒 shotsPerSec 发打身边的怪，扫 fireSec 秒后自动挂 afterGear 档冲出去。
   * 2026-11-27 Jacky：原来要停稳才开始蓄力、蓄 2.5 秒 → 切到零档就开始、蓄 2 秒，滑行加长到 1.5 秒。
   * 2026-11-26 Jacky：原来是「停稳后按住 Shift 蓄力」，和长按 Shift 升档冲突（不想射击的人没法正常升档）→ 改成停稳就自动打，
   * Shift 在零档里照常是升降档：长按 / 短按都挂回 1 档，蓄力、扫射跟着取消。
   * 2 级射程越扫越远；3 级蓄力和扫射期间一直是子弹时间（骑士以外慢到 1/5）。全部按真实时间算。
   */
  private updateZero(rdt: number): void {
    const Z = MODS.zero;
    // 冷却倒数、进 0 档的急冷（真实时间）；冷却刚好结束：上膛声 + 冷却圈白闪
    if (this.g.drive.tickZero(rdt)) {
      this.zeroReadyT = Z.cdRing.readyBlinks * 2 * Z.cdRing.blinkSec;
      this.g.sfxOr('sfx_zero_ready', 'sfx_orb', { volume: 0.8 });
    }
    this.zeroDenyT = Math.max(0, this.zeroDenyT - rdt);
    this.zeroReadyT = Math.max(0, this.zeroReadyT - rdt);
    const armed = this.zeroArmed();
    // 子弹时间：一进零档就开（3 级），扫完或离开零档就关
    const fireDone = this.zeroFireT >= Z.fireSec;
    this.setBulletTime(this.g.stats.zeroLv >= 3 && armed && !fireDone);
    if (!armed) {
      if (this.zeroCharging) this.g.audio.stop('sfx_zero_charge');
      this.g.drive.zeroFiring = false;
      this.zeroHoldT = 0;
      this.zeroFireT = -1;
      this.zeroCharging = false;
      return;
    }
    this.zeroHoldT += rdt;
    if (this.zeroFireT < 0) {
      // 蓄力：一圈光往骑士身上收，越收越亮
      if (!this.zeroCharging) {
        this.zeroCharging = true;
        this.g.sfxOr('sfx_zero_charge', 'sfx_heat_warning', { volume: 0.8 });
      }
      if (this.zeroHoldT >= this.zeroChargeSec()) {
        this.zeroCharging = false;
        this.zeroFireT = 0;
        this.g.level.onSkill?.('zero');
        this.zeroShotsFired = 0;
        this.g.drive.zeroFiring = true;
        const c = this.g.corePos();
        this.g.feel.sparkle(c.x, c.y, 18, [0xffffff, COLORS.heat0, COLORS.heat1]);
        this.g.feel.punch(this.g.heading + Math.PI, FEEL.punch.upshift);
        this.g.announce('OPEN FIRE!', COLORS.heat0, 30);
      }
      return;
    }
    if (fireDone) return;
    // 一轮打几发看等级（40 / 60 / 100），射速线性往上涨（rules/mods.ts zeroShotsDue）
    this.zeroFireT += rdt;
    const total = Z.shots[Math.max(0, Math.min(Z.shots.length, this.g.stats.zeroLv) - 1)];
    const due = zeroShotsDue(this.zeroFireT, total, Z.fireSec, Z.rampMul);
    while (this.zeroShotsFired < due) {
      this.zeroShotsFired++;
      this.zeroShoot();
    }
    // 扫完：进冷却，直接挂到 afterGear 档冲出去
    if (this.zeroFireT >= Z.fireSec) {
      this.g.drive.startZeroCooldown();
      this.setBulletTime(false);
      while (this.g.drive.gear < Z.afterGear && this.g.drive.shiftUp()) {
        // 一档一档挂上去
      }
      // 这也是升档：有旋风斩就放一圈
      if (this.g.stats.slashLv >= 1) this.spinSlash();
      this.zeroCharging = false;
      this.g.boostT = SHIFT.upshiftBoostSec * 2;
      this.g.upshiftFx(false);
      this.g.feel.punch(this.g.heading + Math.PI, FEEL.punch.upshift);
      this.g.audio.sfx('sfx_upshift', { detune: 120 });
    }
  }

  private setBulletTime(on: boolean): void {
    if (on === this.bulletTime) return;
    this.bulletTime = on;
    this.g.feel.bulletScale = on ? MODS.zero.bulletTime : 1;
    this.g.sfxOr(on ? 'sfx_bullet_time_in' : 'sfx_bullet_time_out', 'sfx_downshift', { volume: 0.9 });
  }

  /**
   * 一发：在射程里最近的几只里随机挑一只，直接打中（曳光 + 枪口火 + 火花），加一点热。
   * 只打射程圈里的（2026-11-28 Jacky：「现在零档射击好像会向自己范围外的敌人射击，不要这样，只射击在这个自己射程内的」）：
   * 怪的中心要在圈里；圈里没怪这一发就不打（原来往前方空打一道光，前面圈外有怪时看着像在打圈外的），也不加热
   */
  private zeroShoot(): void {
    const Z = MODS.zero;
    const range = this.zeroReach();
    const near: Enemy[] = [];
    this.g.grid.forEachNear(this.g.kx, this.g.ky, range + MAX_ENEMY_R, (e) => {
      if (e.active && !e.entering && Math.hypot(e.x - this.g.kx, e.y - this.g.ky) <= range) near.push(e);
    });
    if (near.length === 0) return;
    const mx = this.g.kx;
    const my = this.g.ky - FEEL.slash.liftPx;
    near.sort((a, b) => Math.hypot(a.x - this.g.kx, a.y - this.g.ky) - Math.hypot(b.x - this.g.kx, b.y - this.g.ky));
    const e = near[Math.floor(Math.random() * Math.min(4, near.length))];
    const dir = Math.atan2(e.y - e.r * 0.5 - my, e.x - mx);
    const hx = e.x - Math.cos(dir) * e.r * 0.4;
    const hy = e.y - e.r * 0.5 - Math.sin(dir) * e.r * 0.4;
    // 4 档那种粗的突刺光，从枪口打到怪身上
    this.g.slashAt(mx, my, dir, Math.hypot(hx - mx, hy - my) + 10, 0, Z.beamWidth, true, 3);
    this.g.feel.hitSparks(hx, hy, dir, true);
    this.g.feel.embers(mx + Math.cos(dir) * 14, my + Math.sin(dir) * 14, dir, 2);
    this.shotFx(mx, my, hx, hy, dir, this.g.hitMaterial(e) === 'metal');
    // 子弹从脚边的雾里穿过去，带起一道风
    this.g.atmosphere.fluid?.shot(this.g.kx, this.g.ky, e.x, e.y);
    // 打 BOSS（巨蛇、MK II 的部位、机械狂人都是 kind 'boss'）伤害减半（Z.bossDamageMul）
    const dmg = gearSpec(Z.damageGear).attack.damage * this.g.stats.damageMul * (e.kind === 'boss' ? Z.bossDamageMul : 1);
    if (this.g.hitEnemy(e, dmg, dir, Z.knockback)) this.g.feel.punch(dir, FEEL.punch.kill1);
    this.g.drive.heat = Math.min(HEAT.max, this.g.drive.heat + Z.heatPerShot);
    this.zeroShotSfx(0.55);
    this.g.events.emit('strike', 'thrust');
  }

  /** 零档一发的像素特效（FEEL.shotFx）：枪口一团火光；命中点一团小火球、晚 1 帧一圈小冲击环；命中点往回崩几颗火星（金属怪多几颗） */
  private shotFx(mx: number, my: number, hx: number, hy: number, dir: number, metal: boolean): void {
    const F = FEEL.shotFx;
    // 设置里关了闪烁：不画第 1 帧的白色实心
    const skip = settings().flashes ? 0 : 1;
    const blast = (x: number, y: number, r: number, look: BlastLook): void => {
      const spec = { r, seed: ++this.g.fxSeed };
      this.g.rasterFx.add({ x, y, layer: 'fx', holds: look.frames.slice(skip), tones: F.tones, build: (f) => blastRuns(spec, f + skip, look) });
    };
    blast(mx + Math.cos(dir) * F.muzzle.fwd, my + Math.sin(dir) * F.muzzle.fwd, F.muzzle.r, F.muzzle.look);
    blast(hx, hy, F.impact.r, F.impact.look);
    const seed = ++this.g.fxSeed;
    this.g.rasterFx.add({ x: hx, y: hy, layer: 'fx', holds: F.ring.look.frames, tones: F.tones, delay: F.ring.delay, build: (f) => ringRuns({ r: F.ring.r, seed }, f, F.ring.look) });
    const back = dir + Math.PI;
    const n = F.spall + (metal ? F.metalExtra : 0);
    for (let i = 0; i < n; i++) this.g.feel.embers(hx, hy, back + (Math.random() * 2 - 1) * F.spallDeg * DEG, 1);
  }

  /**
   * 零档一发的枪声：射速涨到每秒 50 发时每发只隔 20 毫秒，每声 120 毫秒会叠成一团（音频会话 2026-11-27 提醒），
   * 所以两声之间至少隔 MODS.zero.shotSfxGap 秒（真实时间），中间那几发不出声
   */
  private zeroShotSfx(volume: number): void {
    const now = this.g.time.now / 1000;
    if (now - this.zeroSfxAt < MODS.zero.shotSfxGap) return;
    this.zeroSfxAt = now;
    this.g.sfxOr('sfx_zero_shot', 'sfx_hit', { volume, detune: (Math.random() - 0.5) * 200 });
  }

  /** 连锁斩击的第一只：身前指示区里最近的 */
  private chainFirst(): Enemy | null {
    const S = MODS.slash;
    let best: Enemy | null = null;
    let bd = Infinity;
    this.g.grid.forEachNear(this.g.kx, this.g.ky, S.zoneRange + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering) return;
      if (!inChainZone({ x: this.g.kx, y: this.g.ky }, this.g.heading, e, S.zoneRange + e.r, S.zoneHalfDeg * DEG)) return;
      const d = Math.hypot(e.x - this.g.kx, e.y - this.g.ky);
      if (d < bd) {
        bd = d;
        best = e;
      }
    });
    return best;
  }

  /** 按住 Shift 多久放连锁斩击：MODS.slash.chainHoldSec，跟着升档时长一起缩（快速离合），永远比升档早 */
  private chainHoldSec(): number {
    return MODS.slash.chainHoldSec * (this.g.stats.holdThresholdSec / SHIFT.holdThresholdSec);
  }

  /**
   * 连锁斩击（过热斩击 3 级，2026-11-30 Jacky 改）：身前指示区里有怪、自己不在无敌帧、冷却好了，按住 Shift 到 chainHoldSec 就放。
   * 原来是升档那一下放，可升档先放的旋风斩会把指示区里的怪砍死，连斩用不出来。放了以后这次按住算用掉（松手不降档）
   */
  private tryChainHold(): void {
    if (this.g.stats.slashLv < 3 || this.chain || this.g.ended || this.g.winning || this.g.dying || this.missileT > 0) return;
    if (this.chainCd > 0 || this.g.iframes > 0 || this.g.drive.locked || this.g.drive.gear < 1) return;
    if (!this.g.controls.pendingTap() || this.g.controls.heldSec() < this.chainHoldSec()) return;
    const first = this.chainFirst();
    if (!first) return;
    this.g.controls.spendTap();
    this.startChain(first);
  }

  private startChain(first: Enemy): void {
    this.chain = { phase: 'hop', t: 0, fromX: this.g.kx, fromY: this.g.ky, target: first, dir: Math.atan2(first.y - this.g.ky, first.x - this.g.kx), hops: 0, hit: new Set() };
    this.missileT = 0;
    this.g.pendingHits.length = 0;
    this.g.announce('CHAIN SLASH!', COLORS.heat0, 34);
    this.g.level.onSkill?.('chain');
    // 时停：骑士以外几乎停住
    this.g.feel.bulletScale = MODS.slash.worldScale;
  }

  /** 连锁斩击：一跳一跳冲到下一只身上砍一刀（真实时间，卡帧不拖慢），砍完停一下放 360° 大斩。全程无敌 */
  private updateChain(rdt: number): void {
    const C = this.chain!;
    const S = MODS.slash;
    this.g.iframes = Math.max(this.g.iframes, 0.2);
    C.t += rdt;
    if (C.phase === 'hop') {
      const e = C.target;
      // 目标会动：终点跟着它，停在它身前一点
      const tx = e.x - Math.cos(C.dir) * e.r * 0.5;
      const ty = e.y - Math.sin(C.dir) * e.r * 0.5;
      const k = Math.min(1, C.t / S.hopSec);
      const c = this.g.arena.clamp(C.fromX + (tx - C.fromX) * k, C.fromY + (ty - C.fromY) * k, PLAYER.radius);
      this.g.kx = c.x;
      this.g.ky = c.y;
      this.g.heading = C.dir;
      if (k < 1) return;
      // 到了：砍。冲过来的那一路留一道突刺形的残光，身上一道横斩
      const dist = Math.hypot(this.g.kx - C.fromX, this.g.ky - C.fromY);
      if (dist > 20) this.g.slashAt(C.fromX, C.fromY - FEEL.slash.liftPx, C.dir, dist + 20, 0, 26, true, 3);
      this.g.slashAt(this.g.kx, this.g.ky - FEEL.slash.liftPx, C.dir + (C.hops % 2 ? 0.6 : -0.6), 80, 70 * DEG, 30, false, 4, C.hops % 2 ? 1 : -1);
      C.hit.add(e);
      if (e.active) {
        this.g.feel.hitmark(e.x, e.y - e.r * 0.5, 26);
        this.g.feel.hitSparks(e.x, e.y - e.r * 0.5, C.dir, true);
        this.g.hitEnemy(e, S.hopDamage * this.g.stats.damageMul, C.dir, FEEL.target.knockback);
      }
      this.g.feel.punch(C.dir, FEEL.punch.kill2);
      this.g.feel.hitstop('kill', true);
      this.g.sfxOr('sfx_chain_slash', 'sfx_slash_3', { detune: C.hops * 60 });
      C.hops++;
      const next = C.hops < S.maxHops ? this.chainNextEnemy(e.x, e.y, C.dir, C.hit) : null;
      if (next) {
        C.fromX = this.g.kx;
        C.fromY = this.g.ky;
        C.target = next;
        C.dir = Math.atan2(next.y - this.g.ky, next.x - this.g.kx);
        C.t = 0;
      } else {
        C.phase = 'pause';
        C.t = 0;
      }
    } else if (C.t >= S.pauseSec) {
      this.chain = null;
      this.g.feel.bulletScale = this.bulletTime ? MODS.zero.bulletTime : 1;
      this.chainCd = S.cooldownSec;
      this.chainFinisher();
      this.g.iframes = Math.max(this.g.iframes, 0.4);
      // 连斩中手没松、按到了升档时长：现在补上这一档
      if (this.upAfterChain) {
        this.upAfterChain = false;
        this.g.onUpshift(true);
      }
    }
  }

  private chainNextEnemy(x: number, y: number, dir: number, hit: Set<Enemy>): Enemy | null {
    const S = MODS.slash;
    const cands: Enemy[] = [];
    this.g.grid.forEachNear(x, y, S.hopRange + MAX_ENEMY_R, (e) => {
      if (e.active && !e.entering && !hit.has(e)) cands.push(e);
    });
    const i = chainNext({ x, y }, dir, cands, new Set<number>(), S.hopRange, S.hopConeDeg * DEG);
    return i >= 0 ? cands[i] : null;
  }

  /** 收尾：一圈 360° 大斩，砍到的推开（和爆炸的冲击波同一套），镜头狠狠震一下 */
  private chainFinisher(): void {
    const S = MODS.slash;
    const R = S.finisherR * this.g.stats.rangeMul;
    this.g.deathWave = { x: this.g.kx, y: this.g.ky, r: R, power: 0.8, ringDelay: 0 };
    let kills = 0;
    this.g.grid.forEachNear(this.g.kx, this.g.ky, R + MAX_ENEMY_R, (e) => {
      if (!e.active || Math.hypot(e.x - this.g.kx, e.y - this.g.ky) > R + e.r) return;
      if (this.g.hitEnemy(e, S.finisherDamage * this.g.stats.damageMul, Math.atan2(e.y - this.g.ky, e.x - this.g.kx), 0)) kills++;
      else this.g.shoveEnemy(e);
    });
    this.g.deathWave = null;
    // 一圈：四道横斩首尾相接 + 一道冲击环
    for (let i = 0; i < 4; i++) this.g.slashAt(this.g.kx, this.g.ky - FEEL.slash.liftPx, this.g.heading + (i * Math.PI) / 2, R * 0.85, 50 * DEG, 40, false, 4, 1);
    const RL = FEEL.overheatFx.ring;
    const seed = ++this.g.fxSeed;
    this.g.rasterFx.add({ x: this.g.kx, y: this.g.ky, layer: 'fx', holds: RL.look.frames, tones: RL.tones, realtime: true, build: (f) => ringRuns({ r: R / PIXEL.scale, seed }, f, RL.look) });
    this.g.feel.bigTrauma(FEEL.trauma.eliteKill);
    this.g.feel.hitstop('eliteKill', true);
    this.g.feel.massKill('slash', kills);
    this.g.atmosphere.blow(this.g.kx, this.g.ky, R * 1.4, 1, 1.2);
    this.g.sfxOr('sfx_chain_finisher', 'sfx_overheat_boom', { volume: 0.8 });
  }

  /**
   * 旋风斩（过热斩击 1 级；2026-11-27 Jacky：「每次升档……都会触发三百六十度范围的劈砍……刀光的特效要重做，要比普通攻击的频率更快，
   * 范围更大，并且形状也要不一样，并且伴有大量的特效，而且最好是在斩击的时候加一点慢动作」）。
   * 一圈 360° 判定（半径、伤害随档位涨，见 MODS.slash），砍不死的推开；刀光是一整圈从刀头甩满（外圈一道、里圈反着一道，FEEL.spin），
   * 再加冲击环、往外崩的火星、圈上一圈火花、震屏、吹开雾、一亮，最后慢一下（FEEL.slowmo.spinSlash）
   */
  private spinSlash(): void {
    this.g.level.onSkill?.('spin');
    const S = MODS.slash;
    const SP = FEEL.spin;
    const g = Math.max(1, this.g.drive.gear);
    const R = (S.spinR + S.spinRPerGear * g) * this.g.stats.rangeMul;
    const dmg = (S.spinDamage + S.spinDamagePerGear * g) * this.g.stats.damageMul;
    const { kx, ky } = this.g;
    // 判定：圈里的怪（还在场地边缘显形的不算）
    this.g.deathWave = { x: kx, y: ky, r: R, power: 0.6, ringDelay: 0 };
    let kills = 0;
    this.g.grid.forEachNear(kx, ky, R + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering || Math.hypot(e.x - kx, e.y - ky) > R + e.r) return;
      const dir = Math.atan2(e.y - ky, e.x - kx);
      this.g.feel.hitSparks(e.x, e.y - e.r * 0.5, dir, true);
      if (this.g.hitEnemy(e, dmg, dir, 0)) kills++;
      else this.g.shoveEnemy(e);
    });
    this.g.deathWave = null;
    const px = PIXEL.scale;
    this.spinSide = this.spinSide === 1 ? -1 : 1;
    const cy = ky - FEEL.slash.liftPx;
    const V = SP.variants[g];
    let tones: readonly number[];
    if (V) {
      // 第二版（FEEL.spin.variants）：几道细月牙错开半径围着转、色阶打散到更细的色板、刀后面带风线，刀头喷细碎火星
      const look = { ...FEEL.slash.look, ...V.look } as typeof FEEL.slash.look;
      const spec = {
        blades: V.blades, half: V.halfDeg * DEG, width: (R * V.widthMul) / px, rMin: (R * V.rMin) / px, rMax: R / px,
        dir: this.g.heading, side: this.spinSide, rot: V.rotDeg.map((d) => d * DEG), seed: ++this.g.fxSeed,
      };
      // 跟着骑士转（刀光放慢以后，骑士跑出去一截，旋风还留在原地）
      const follow = (): { x: number; y: number } => ({ x: this.g.kx, y: this.g.ky - FEEL.slash.liftPx });
      this.g.rasterFx.add({ x: kx, y: cy, layer: 'fx', holds: look.frames, tones: V.palette, realtime: true, follow, build: (f) => spinRuns(spec, f, look, V.scatter, V.streaks) });
      this.spinFx.add(kx, cy, spec, look.frames, V.palette, V.particles, follow);
      tones = [0, 2, 4, 6, 8].map((i) => V.palette[Math.min(V.palette.length - 1, i)]);
    } else {
      // 老画法：外圈一道、里圈反着转一道，每次换一边转；颜色按升到的档位（FEEL.spin.tones：1 档白 → 5 档红到发黑）
      const look = { ...FEEL.slash.look, ...SP.look };
      tones = SP.tones[Phaser.Math.Clamp(g - 1, 0, SP.tones.length - 1)];
      const rings: [number, number, 1 | -1][] = [[1, 1, this.spinSide], [SP.innerR, SP.innerW, this.spinSide === 1 ? -1 : 1]];
      for (const [rMul, wMul, side] of rings) {
        const seed = ++this.g.fxSeed;
        const spec = { kind: 'arc' as const, dir: this.g.heading, r: (R * rMul) / px, half: Math.PI, side, width: (R * SP.widthMul * wMul) / px, start: 0, seed };
        this.g.rasterFx.add({ x: kx, y: cy, layer: 'fx', holds: look.frames, tones, realtime: true, build: (f) => slashRuns(spec, f, look) });
      }
    }
    // 冲击环（和过热爆炸同一种按像素算的环）
    const RL = FEEL.overheatFx.ring;
    const ringSeed = ++this.g.fxSeed;
    this.g.rasterFx.add({ x: kx, y: ky, layer: 'fx', holds: RL.look.frames, tones, realtime: true, build: (f) => ringRuns({ r: R / px, seed: ringSeed }, f, RL.look) });
    // 火星：圈上一圈往外飞，再从身上往四面崩一把。第二版的刀自己一路喷细碎火星（spinFx），
    // 这圈白火星就不要了（截图里一圈白点像下雪），身上那把也减到三成
    if (!V) {
      for (let i = 0; i < SP.ringSparks; i++) {
        const a = (i / SP.ringSparks) * Math.PI * 2 + this.g.rng.range(-0.1, 0.1);
        this.g.feel.embers(kx + Math.cos(a) * R * 0.92, cy + Math.sin(a) * R * 0.92, a, 1);
      }
    }
    const n = Math.round((SP.burst + SP.burstPerGear * g) * (V ? 0.3 : 1));
    for (let i = 0; i < n; i++) this.g.feel.embers(kx, cy, this.g.rng.range(0, Math.PI * 2), 1);
    // 震屏、吹开雾、一亮、声音、慢一下（整屏白闪试过：前两帧整个画面发白，刀光的形状反而看不见，去掉了）
    this.g.feel.bigTrauma(FEEL.trauma.eliteKill);
    this.g.atmosphere.blow(kx, ky, R * 1.3, 1, 1);
    this.g.blastLights.push({ x: kx, y: ky, t: BREAK.explosion.lightSec });
    this.g.sfxOr('sfx_spin_slash', 'sfx_chain_finisher', { volume: 0.75, detune: (g - 3) * 100 });
    this.g.feel.slowmo('spinSlash');
    this.g.feel.massKill('slash', kills);
  }

  /** 冲击波回收（火箭冲刺 3 级）：环往外扩、停一下、缩回骑士身上，缩回来的路上扫到的怪挨一下并被拽过来 */
  private updateRecalls(dt: number, g: Phaser.GameObjects.Graphics): void {
    const L = MODS.rocket.recall;
    const RL = FEEL.overheatFx.ring;
    for (let i = this.recalls.length - 1; i >= 0; i--) {
      const w = this.recalls[i];
      w.t += dt;
      const at = recallAt(w.t, w.r0, L);
      if (!at) {
        this.recalls.splice(i, 1);
        continue;
      }
      // 缩回来时圆心跟着骑士
      if (at.phase === 'back') {
        if (!w.back) {
          w.back = true;
          this.g.sfxOr('sfx_shockwave_return', 'sfx_downshift');
        }
        const k = Math.min(1, (w.t - L.expandSec - L.holdSec) / L.returnSec);
        w.x += (this.g.kx - w.x) * k;
        w.y += (this.g.ky - w.y) * k;
        this.g.grid.forEachNear(w.x, w.y, at.r + MAX_ENEMY_R, (e) => {
          if (!e.active || w.hit.has(e)) return;
          const d = Math.hypot(e.x - w.x, e.y - w.y);
          if (Math.abs(d - at.r) > e.r + 14) return;
          w.hit.add(e);
          const dir = Math.atan2(w.y - e.y, w.x - e.x);
          if (!this.g.hitEnemy(e, w.dmg, dir + Math.PI, 0)) {
            e.x += Math.cos(dir) * L.pullPx;
            e.y += Math.sin(dir) * L.pullPx;
          }
        });
      }
      // 一道细环：往外扩时热（白黄），停住时变橙、开始碎，缩回来时又热起来
      const look = { ...RL.look, frames: [{ hold: 1, r: 1, w: at.phase === 'back' ? 0.06 : 0.045, cool: at.phase === 'hold' ? 0.25 : 0.05, erode: at.phase === 'hold' ? 0.3 : 0.1 }] };
      const runs = ringRuns({ r: at.r / PIXEL.scale, seed: w.seed + Math.floor(w.t * 20), squash: 0.92 }, 0, look);
      this.g.drawRuns(g, w.x, w.y, runs, RL.tones);
    }
  }

  /** 改造的画面：零档蓄力的收拢光圈、扫射曳光、连锁指示区、冲击波回收、子弹时间压暗 */
  private drawMods(dt: number, rdt: number, g: Phaser.GameObjects.Graphics): void {
    const S = PIXEL.scale;
    this.updateRecalls(dt, g);
    // 曳光：一格一格的直线，白芯黄边
    for (let i = this.tracers.length - 1; i >= 0; i--) {
      const t = this.tracers[i];
      t.t -= rdt;
      if (t.t <= 0) {
        this.tracers.splice(i, 1);
        continue;
      }
      const n = Math.max(1, Math.round(Math.hypot(t.x1 - t.x0, t.y1 - t.y0) / S));
      for (let k = 0; k <= n; k++) {
        const u = k / n;
        g.fillStyle(u > 0.75 ? 0xffffff : u > 0.3 ? 0xffe6a0 : 0xffb040, 1);
        g.fillRect(snap(t.x0 + (t.x1 - t.x0) * u), snap(t.y0 + (t.y1 - t.y0) * u), S, S);
      }
    }
    // 零档蓄力：一圈环从外往里收，收到身上就开火
    if (this.zeroCharging) {
      const k = Math.min(1, this.zeroHoldT / this.zeroChargeSec());
      const RL = FEEL.overheatFx.ring;
      const r = (1 - k) * 46 + 8;
      const runs = ringRuns({ r, seed: 7 + Math.floor(this.zeroHoldT * 12), squash: 0.8 }, k > 0.8 ? 0 : 1, RL.look);
      this.g.drawRuns(g, this.g.kx, this.g.ky - 14, runs, RL.tones);
    }
    // 连锁斩击时停：整个画面压暗（骑士画在这层上面）
    if (this.chain) {
      const v = this.g.cameras.main.worldView;
      g.fillStyle(0x07050a, MODS.slash.dim).fillRect(v.x, v.y, v.width, v.height);
    }
    // 零档蓄力、扫射时的射程：方向圈撑到射程来显示（drawSteerRing；原来这里画一圈点，2026-11-26 去掉，免得两圈叠着）
    // 子弹时间：画面压一层冷色
    if (this.bulletTime) {
      const v = this.g.cameras.main.worldView;
      g.fillStyle(0x10183a, 0.28).fillRect(v.x, v.y, v.width, v.height);
    }
    // 连锁指示区：身前一个扇形，边上一圈点线；里面有能砍的就亮、一闪一闪
    this.chainReady = false;
    if (this.g.stats.slashLv >= 3 && !this.chain && !this.g.dying && !this.g.drive.locked && this.g.drive.gear >= 1) {
      const M = MODS.slash;
      const charged = this.chainCd <= 0;
      this.chainReady = charged && this.g.iframes <= 0 && this.chainFirst() !== null;
      const R = M.zoneRange;
      const half = M.zoneHalfDeg * DEG;
      // 点线 = 冷却充能条：沿「左边 → 弧 → 右边」按冷却进度一格格亮起来；满了闪几下；里面有能砍的时候亮黄
      const pts: [number, number][] = [];
      for (let d = 40; d < R; d += S * 4) pts.push([this.g.heading - half, d]);
      const steps = Math.ceil((R * half * 2) / (S * 4));
      for (let i = 0; i <= steps; i++) pts.push([this.g.heading - half + (2 * half * i) / steps, R]);
      for (let d = R - S * 4; d >= 40; d -= S * 4) pts.push([this.g.heading + half, d]);
      const fill = charged ? pts.length : Math.floor(pts.length * (1 - this.chainCd / M.cooldownSec));
      const blinking = this.chainBlinkT > 0 && Math.floor(this.chainBlinkT / M.blinkSec) % 2 === 0;
      for (let i = 0; i < pts.length; i++) {
        const [a, d] = pts[i];
        const lit = i < fill;
        const color = blinking ? 0xffffff : this.chainReady ? 0xffe6a0 : lit ? 0xe8a93a : 0x3a2a20;
        g.fillStyle(color, lit || blinking ? 0.95 : 0.5);
        g.fillRect(snap(this.g.kx + Math.cos(a) * d), snap(this.g.ky + Math.sin(a) * d * 0.8), S, S);
      }
    }
  }

  /** 零档蓄力几秒：按改造等级（MODS.zero.chargeSec，1 级 1.2、2 / 3 级 1.5） */
  private zeroChargeSec(): number {
    const C = MODS.zero.chargeSec;
    return C[Math.max(0, Math.min(C.length, this.g.stats.zeroLv) - 1)];
  }

  /**
   * 零档射程：火力倾斜撑大的射程，再封顶到画面里（MODS.zero.screenMargin；2026-11-30 Jacky：「射击的最大范围现在不会超过玩家的屏幕视野」）。
   * 方向圈和能打到的怪都按这个
   */
  private zeroReach(): number {
    const Z = MODS.zero;
    const r = zeroRange(Z.range * this.g.stats.rangeMul, Math.max(0, this.zeroFireT), Z.fireSec, this.g.stats.zeroLv, Z.maxRangeMul);
    return capToView(r, this.g.kx, this.g.ky, this.g.cameras.main.worldView, Z.screenMargin);
  }

  /**
   * 零档冷却圈（MODS.zero.cdRing；2026-11-27 Jacky：「在玩家脚下出现一圈虚线，中间画有换弹的表示，提醒玩家目前零档射击的冷却进度」）：
   * 骑士脚下往下一点的地上一圈虚线，冷却过去多少就点亮多少段（正上方起顺时针）；中间是换弹图标。
   * 冷却好了整圈白闪几下再消失；冷却中想进 0 档整圈闪红。一格一格落在美术像素格上
   */
  private drawZeroCooldown(g: Phaser.GameObjects.Graphics): void {
    const Z = MODS.zero;
    const C = Z.cdRing;
    const cd = this.g.drive.zeroCd;
    const show = (cd > 0 || this.zeroReadyT > 0) && !this.g.intro && !this.g.dying && !this.g.away;
    if (this.g.textures.exists(C.iconId)) {
      if (!this.zeroIcon) this.zeroIcon = this.g.add.image(0, 0, C.iconId).setScale(displayScale(this.g, C.iconId));
      this.zeroIcon.setVisible(false);
    }
    if (!show) return;
    const s = PIXEL.scale;
    const cx = snap(this.g.kx);
    const cy = snap(this.g.ky + C.dy);
    const p = cd > 0 ? 1 - cd / Z.cooldownSec : 1;
    const litN = Math.floor(p * C.dashes + 1e-6);
    const deny = this.zeroDenyT > 0 && Math.floor(this.zeroDenyT / 0.06) % 2 === 0;
    const blinkOn = this.zeroReadyT > 0 && Math.floor(this.zeroReadyT / C.blinkSec) % 2 === 0;
    if (this.zeroReadyT > 0 && !blinkOn) return;
    const rad = C.r * s;
    const seg = (Math.PI * 2) / C.dashes;
    const steps = Math.max(3, Math.ceil((seg * C.fill * rad) / s));
    for (let i = 0; i < C.dashes; i++) {
      const lit = i < litN;
      const color = deny ? C.denyColor : this.zeroReadyT > 0 ? C.ready : lit ? C.lit : C.dim;
      const alpha = deny || this.zeroReadyT > 0 || lit ? C.litAlpha : C.dimAlpha;
      g.fillStyle(color, alpha);
      const a0 = -Math.PI / 2 + i * seg + (seg * (1 - C.fill)) / 2;
      for (let k = 0; k <= steps; k++) {
        const a = a0 + (seg * C.fill * k) / steps;
        g.fillRect(snap(cx + Math.cos(a) * rad), snap(cy + Math.sin(a) * rad), s, s);
      }
    }
    if (this.zeroIcon) {
      this.zeroIcon.setPosition(cx, cy).setDepth(g.depth + 0.001).setVisible(true)
        .setTint(deny ? C.denyColor : 0xffffff).setAlpha(C.iconAlpha);
    }
  }
}

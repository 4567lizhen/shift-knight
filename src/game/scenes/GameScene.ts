import Phaser from 'phaser';
import {
  BOSS, CHARGER, ELITE, ENEMIES, GEARS, OVERHEAT, PLAYER, RANGED, SHIFT, SPAWN, WORLD,
  type AttackSpec, type EnemyId, type EnemySpec,
} from '../../data/balance';
import { COLORS, ENEMY_TEXTURE } from '../../data/placeholders';
import { Drivetrain } from '../../rules/drivetrain';
import { DEG, clampToRect, inSector, steer } from '../../rules/geometry';
import { Combo, Progression } from '../../rules/progression';
import { Rng } from '../../rules/rng';
import { SpatialGrid } from '../../rules/spatialGrid';
import { SpawnDirector } from '../../rules/spawn';
import { baseStats, type PlayerStats } from '../../rules/stats';
import { UpgradeBook, type UpgradeChoice } from '../../rules/upgrades';
import { displayScale, originOf } from '../assets';
import { AudioBus } from '../audioBus';
import { Controls } from '../controls';

type MoveState = 'walk' | 'aim' | 'charge' | 'recover';

interface Enemy {
  x: number;
  y: number;
  r: number;
  kind: EnemyId | 'boss';
  spec: EnemySpec | null;
  sprite: Phaser.GameObjects.Sprite;
  hp: number;
  maxHp: number;
  active: boolean;
  elite: boolean;
  speed: number;
  contact: number;
  energy: number;
  kvx: number;
  kvy: number;
  state: MoveState;
  stateT: number;
  dir: number;
  phase: number;
  fireT: number;
  flashT: number;
  dashHit: number;
  baseScale: number;
}

interface Fx {
  kind: 'arc' | 'ring' | 'line' | 'disc';
  x: number;
  y: number;
  dir: number;
  r: number;
  half: number;
  t: number;
  life: number;
  color: number;
  len: number;
}

interface Hazard {
  kind: 'shell' | 'burn';
  x: number;
  y: number;
  r: number;
  t: number;
  life: number;
  damage: number;
}

interface Orb {
  sprite: Phaser.GameObjects.Image;
  x: number;
  y: number;
  value: number;
  active: boolean;
  magnet: boolean;
  speed: number;
}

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

export interface RunSummary {
  victory: boolean;
  time: number;
  kills: number;
  level: number;
  maxCombo: number;
  overheats: number;
}

const params = new URLSearchParams(window.location.search);
const DEBUG = {
  seed: Number(params.get('seed') ?? Date.now() % 100000),
  startAt: Number(params.get('t') ?? 0),
  stress: Number(params.get('stress') ?? 0),
  god: params.has('god'),
  gear5: params.has('gear5'),
};

const MAX_ENEMY_R = BOSS.radius;

export class GameScene extends Phaser.Scene {
  // —— 规则层 ——
  stats!: PlayerStats;
  drive!: Drivetrain;
  progression!: Progression;
  combo!: Combo;
  book!: UpgradeBook;
  private rng!: Rng;
  private director!: SpawnDirector;
  private grid!: SpatialGrid<Enemy>;

  // —— 骑士 ——
  kx = 0;
  ky = 0;
  heading = 0;
  hp = PLAYER.maxHp;
  private iframes = 0;
  private boostT = 0;
  private dashT = 0;
  private dashId = 0;
  private knight!: Phaser.GameObjects.Sprite;
  private knightBaseScale = 1;

  // —— 世界 ——
  private enemies: Enemy[] = [];
  private active: Enemy[] = [];
  private orbs: Orb[] = [];
  private fx: Fx[] = [];
  private hazards: Hazard[] = [];
  private boss: BossBrain | null = null;
  private groundG!: Phaser.GameObjects.Graphics;
  private fxG!: Phaser.GameObjects.Graphics;
  private sparks!: Phaser.GameObjects.Particles.ParticleEmitter;
  controls!: Controls;
  audio!: AudioBus;

  // —— 计时与统计 ——
  elapsed = 0;
  kills = 0;
  maxCombo = 0;
  overheats = 0;
  private attackT = 0;
  private pendingHits: { t: number; dir: number; atk: AttackSpec; reach: number }[] = [];
  private hitstop = 0;
  private orbStreak = 0;
  private orbStreakT = 0;
  private pendingLevels = 0;
  ended = false;
  bossSpawned = false;

  constructor() {
    super('game');
  }

  create(): void {
    this.stats = baseStats();
    if (DEBUG.gear5) this.stats.maxGear = 5;
    this.drive = new Drivetrain(() => this.stats);
    this.progression = new Progression();
    this.combo = new Combo(PLAYER.comboWindowSec);
    this.book = new UpgradeBook();
    this.rng = new Rng(DEBUG.seed);
    this.director = new SpawnDirector();
    this.grid = new SpatialGrid<Enemy>(WORLD.width, WORLD.height, WORLD.gridCell, MAX_ENEMY_R);
    this.enemies = [];
    this.active = [];
    this.orbs = [];
    this.fx = [];
    this.hazards = [];
    this.pendingHits = [];
    this.boss = null;
    this.elapsed = DEBUG.startAt;
    this.kills = 0;
    this.maxCombo = 0;
    this.overheats = 0;
    this.attackT = 0;
    this.ended = false;
    this.bossSpawned = false;
    this.pendingLevels = 0;
    this.iframes = 0;
    this.boostT = 0;
    this.dashT = 0;
    this.hp = this.stats.maxHp;
    this.kx = WORLD.width / 2;
    this.ky = WORLD.height / 2;
    this.heading = 0;

    this.add.tileSprite(0, 0, WORLD.width, WORLD.height, 'tile_ground_stone')
      .setOrigin(0, 0)
      .setTileScale(displayScale(this, 'tile_ground_stone'))
      .setDepth(-10);
    this.groundG = this.add.graphics().setDepth(-5);
    const border = this.add.graphics().setDepth(-4);
    border.lineStyle(10, COLORS.outline, 1).strokeRect(0, 0, WORLD.width, WORLD.height);

    const kTex = this.textures.exists('knight_run') ? 'knight_run' : 'knight';
    this.knight = this.add.sprite(this.kx, this.ky, kTex).setDepth(10);
    this.knightBaseScale = displayScale(this, kTex);
    this.knight.setScale(this.knightBaseScale).setOrigin(...originOf(kTex));
    if (this.anims.exists(`${kTex}:loop`)) this.knight.play(`${kTex}:loop`);

    this.fxG = this.add.graphics().setDepth(20);
    this.sparks = this.add.particles(0, 0, 'spark', {
      emitting: false,
      speed: { min: 90, max: 300 },
      lifespan: { min: 200, max: 420 },
      scale: { start: 0.9, end: 0 },
      alpha: { start: 1, end: 0.2 },
    }).setDepth(25);

    const cam = this.cameras.main;
    cam.setBounds(0, 0, WORLD.width, WORLD.height);
    cam.startFollow(this.knight, true, 0.14, 0.14);

    this.controls = new Controls(this, () => this.stats.holdThresholdSec);
    this.audio = new AudioBus(this);
    this.audio.playMusic('music_main');

    if (DEBUG.stress > 0) {
      for (let i = 0; i < DEBUG.stress; i++) {
        const a = this.rng.range(0, Math.PI * 2);
        const d = this.rng.range(250, 900);
        this.spawnEnemy(i % 4 === 0 ? 'rivet_goblin' : 'cog_rat', false, this.kx + Math.cos(a) * d, this.ky + Math.sin(a) * d);
      }
    }

    this.scene.stop('hud');
    this.scene.launch('hud');
    this.events.once('shutdown', () => this.audio.stopMusic());
  }

  // ———————————————————————————— 主循环 ————————————————————————————

  override update(_time: number, deltaMs: number): void {
    if (this.ended) return;
    let dt = Math.min(deltaMs / 1000, 1 / 20);
    if (this.hitstop > 0) {
      this.hitstop -= dt;
      dt *= 0.08;
    }
    this.elapsed += dt;

    this.updateKnight(dt);
    this.rebuildGrid();
    this.updateEnemies(dt);
    if (this.boss) this.updateBoss(dt);
    this.updateAttack(dt);
    this.updateHazards(dt);
    this.updateOrbs(dt);
    this.updateSpawning(dt);
    this.combo.update(dt);
    this.maxCombo = Math.max(this.maxCombo, this.combo.count);
    this.draw(dt);
  }

  // ———————————————————————————— 骑士 ————————————————————————————

  private updateKnight(dt: number): void {
    for (const cmd of this.controls.pollShift()) {
      if (cmd === 'up') this.onUpshift();
      else if (this.drive.shiftDown()) {
        this.audio.sfx('sfx_downshift');
      }
    }

    for (const ev of this.drive.update(dt)) {
      if (ev.type === 'overheat') this.overheat(ev.gear);
      else if (ev.type === 'unlocked') this.announce('SHIFT READY', COLORS.heat0, 26);
      else if (ev.type === 'warn' && ev.on) this.audio.sfx('sfx_heat_warning');
    }

    const gear = GEARS[this.drive.gear - 1];
    const target = this.controls.targetAngle(this.kx, this.ky);
    if (target !== null) this.heading = steer(this.heading, target, gear.turnDegPerSec * DEG, dt);

    let speed = gear.speed;
    if (this.boostT > 0) {
      this.boostT -= dt;
      speed *= 1 + SHIFT.upshiftBoost;
    }
    if (this.dashT > 0) {
      this.dashT -= dt;
      speed *= 1 + SHIFT.dashBoost;
    }
    const nx = this.kx + Math.cos(this.heading) * speed * dt;
    const ny = this.ky + Math.sin(this.heading) * speed * dt;
    const c = clampToRect(nx, ny, PLAYER.radius, WORLD.width, WORLD.height);
    this.kx = c.x;
    this.ky = c.y;

    if (this.iframes > 0) this.iframes -= dt;
    if (this.stats.regenPerSec > 0) this.hp = Math.min(this.stats.maxHp, this.hp + this.stats.regenPerSec * dt);

    this.knight.setPosition(this.kx, this.ky);
    this.knight.setFlipX(Math.cos(this.heading) < 0);
    this.knight.setAlpha(this.iframes > 0 && Math.floor(this.iframes * 20) % 2 === 0 ? 0.45 : 1);

    // 档位越高镜头拉得越远，速度感更强
    const cam = this.cameras.main;
    const wantZoom = 1 - 0.035 * (this.drive.gear - 1);
    cam.setZoom(Phaser.Math.Linear(cam.zoom, wantZoom, Math.min(1, dt * 3)));
  }

  private onUpshift(): void {
    if (!this.drive.shiftUp()) return;
    this.boostT = SHIFT.upshiftBoostSec;
    this.audio.sfx('sfx_upshift', { detune: (this.drive.gear - 2) * 120 });
    this.cameras.main.shake(90, 0.0025);
    if (this.stats.upshiftDash) {
      this.dashT = SHIFT.dashSec;
      this.dashId++;
    }
    if (this.drive.gear === this.stats.maxGear) this.announce('TOP GEAR!', COLORS.comicYellow, 40);
  }

  private overheat(gear: number): void {
    this.overheats++;
    const radius = OVERHEAT.radius * this.stats.blastRadiusMul;
    const dmg = OVERHEAT.damagePerGear * gear * this.stats.damageMul;
    this.grid.forEachNear(this.kx, this.ky, radius + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      const d = Math.hypot(e.x - this.kx, e.y - this.ky);
      if (d > radius + e.r) return;
      const dir = Math.atan2(e.y - this.ky, e.x - this.kx);
      this.hitEnemy(e, dmg, dir, OVERHEAT.knockback);
    });
    if (!DEBUG.god) {
      this.hp -= this.stats.maxHp * OVERHEAT.selfDamageFrac * this.stats.selfDamageMul;
      if (this.hp <= 0) this.endRun(false);
    }
    if (this.stats.burnZone) {
      this.hazards.push({ kind: 'burn', x: this.kx, y: this.ky, r: radius * OVERHEAT.burnRadiusFrac, t: OVERHEAT.burnSec, life: OVERHEAT.burnSec, damage: OVERHEAT.burnDps });
    }
    this.addFx({ kind: 'ring', x: this.kx, y: this.ky, r: radius, life: 0.45, color: COLORS.heat1 });
    this.addFx({ kind: 'disc', x: this.kx, y: this.ky, r: radius * 0.7, life: 0.25, color: COLORS.heat2 });
    this.sparks.setParticleTint(COLORS.heat0);
    this.sparks.explode(60, this.kx, this.ky);
    this.cameras.main.shake(320, 0.014);
    this.cameras.main.flash(90, 255, 230, 200);
    this.hitstop = 0.08;
    this.audio.sfx('sfx_overheat_boom');
    this.announce('OVERHEAT!', COLORS.heat1, 48);
  }

  private damageKnight(amount: number): void {
    if (this.iframes > 0 || this.ended || DEBUG.god) return;
    this.hp -= amount;
    this.iframes = PLAYER.iframesSec;
    this.cameras.main.shake(120, 0.006);
    this.audio.sfx('sfx_player_hurt');
    if (this.hp <= 0) this.endRun(false);
  }

  // ———————————————————————————— 敌人 ————————————————————————————

  private rebuildGrid(): void {
    this.grid.clear();
    const act = this.active;
    let w = 0;
    for (let i = 0; i < act.length; i++) {
      const e = act[i];
      if (!e.active) continue;
      act[w++] = e;
      this.grid.insert(e);
    }
    act.length = w;
  }

  private spawnEnemy(id: EnemyId | 'boss', elite: boolean, x: number, y: number): Enemy {
    let e = this.enemies.find((x) => !x.active);
    const tex = id === 'boss' ? 'boss_malvex' : ENEMY_TEXTURE[id];
    if (!e) {
      const sprite = this.add.sprite(x, y, tex).setDepth(5);
      e = {
        x, y, r: 10, kind: id, spec: null, sprite, hp: 1, maxHp: 1, active: true, elite, speed: 0, contact: 0, energy: 0,
        kvx: 0, kvy: 0, state: 'walk', stateT: 0, dir: 0, phase: 0, fireT: 0, flashT: 0, dashHit: -1, baseScale: 1,
      };
      this.enemies.push(e);
    }
    const spec = id === 'boss' ? null : ENEMIES[id];
    const scaleMul = elite ? ELITE.scale : 1;
    e.x = x;
    e.y = y;
    e.kind = id;
    e.spec = spec;
    e.elite = elite;
    e.active = true;
    e.r = (spec ? spec.radius : BOSS.radius) * scaleMul;
    e.maxHp = e.hp = (spec ? spec.hp : BOSS.hp) * (elite ? ELITE.hpMul : 1);
    e.speed = spec ? spec.speed : BOSS.speed;
    e.contact = spec ? spec.contactDamage : BOSS.contactDamage;
    e.energy = (spec ? spec.energy : 0) * (elite ? ELITE.energyMul : 1);
    e.kvx = e.kvy = 0;
    e.state = 'walk';
    e.stateT = 0;
    e.phase = this.rng.range(0, Math.PI * 2);
    e.fireT = RANGED.fireEverySec * this.rng.range(0.4, 1);
    e.flashT = 0;
    e.dashHit = -1;
    e.sprite.setTexture(tex).setVisible(true).setActive(true).clearTint();
    e.baseScale = displayScale(this, tex) * scaleMul;
    e.sprite.setScale(e.baseScale).setOrigin(...originOf(tex)).setPosition(x, y).setDepth(id === 'boss' ? 8 : 5);
    if (this.anims.exists(`${tex}:loop`)) e.sprite.play(`${tex}:loop`);
    this.active.push(e);
    return e;
  }

  private updateEnemies(dt: number): void {
    const kx = this.kx;
    const ky = this.ky;
    const t = this.elapsed;
    for (const e of this.active) {
      if (!e.active || e.kind === 'boss') continue;
      const spec = e.spec!;
      const dx = kx - e.x;
      const dy = ky - e.y;
      const d = Math.hypot(dx, dy) || 1;
      const toK = Math.atan2(dy, dx);
      let vx = 0;
      let vy = 0;
      switch (spec.move) {
        case 'chase':
          vx = Math.cos(toK) * e.speed;
          vy = Math.sin(toK) * e.speed;
          break;
        case 'wobble': {
          const a = toK + Math.sin(t * 3 + e.phase) * 0.6;
          vx = Math.cos(a) * e.speed;
          vy = Math.sin(a) * e.speed;
          break;
        }
        case 'orbit': {
          const off = Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1);
          const a = toK + off;
          const s = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
          vx = Math.cos(a) * s;
          vy = Math.sin(a) * s;
          break;
        }
        case 'charger':
          e.stateT -= dt;
          if (e.state === 'walk') {
            vx = Math.cos(toK) * e.speed;
            vy = Math.sin(toK) * e.speed;
            if (d < CHARGER.triggerRange) {
              e.state = 'aim';
              e.stateT = CHARGER.aimSec;
              e.dir = toK;
            }
          } else if (e.state === 'aim') {
            e.dir = toK; // 瞄准期间一直跟着转，冲锋那一刻锁定
            if (e.stateT <= 0) {
              e.state = 'charge';
              e.stateT = CHARGER.chargeSec;
              this.audio.sfx('sfx_boar_charge');
            }
          } else if (e.state === 'charge') {
            vx = Math.cos(e.dir) * CHARGER.chargeSpeed;
            vy = Math.sin(e.dir) * CHARGER.chargeSpeed;
            if (e.stateT <= 0) {
              e.state = 'recover';
              e.stateT = CHARGER.recoverSec;
            }
          } else if (e.stateT <= 0) {
            e.state = 'walk';
          }
          break;
        case 'ranged': {
          const want = d > RANGED.keepDistance + 40 ? 1 : d < RANGED.keepDistance - 40 ? -1 : 0;
          const side = toK + Math.PI / 2;
          vx = Math.cos(toK) * e.speed * want + Math.cos(side) * e.speed * 0.4;
          vy = Math.sin(toK) * e.speed * want + Math.sin(side) * e.speed * 0.4;
          e.fireT -= dt;
          if (e.fireT <= 0 && d < 700) {
            e.fireT = RANGED.fireEverySec;
            this.hazards.push({ kind: 'shell', x: kx, y: ky, r: RANGED.blastRadius, t: RANGED.telegraphSec, life: RANGED.telegraphSec, damage: RANGED.blastDamage });
            this.audio.sfx('sfx_mortar_fire');
          }
          break;
        }
      }
      // 击退衰减
      e.kvx *= Math.exp(-dt * 8);
      e.kvy *= Math.exp(-dt * 8);
      e.x += (vx + e.kvx) * dt;
      e.y += (vy + e.kvy) * dt;
    }

    // 推挤：同类之间不重叠（BOSS 不被推）
    for (const e of this.active) {
      if (!e.active || e.kind === 'boss') continue;
      this.grid.forEachNear(e.x, e.y, e.r * 2, (o) => {
        if (o === e || !o.active) return;
        const dx = e.x - o.x;
        const dy = e.y - o.y;
        const min = e.r + o.r;
        const d2 = dx * dx + dy * dy;
        if (d2 >= min * min || d2 === 0) return;
        const d = Math.sqrt(d2);
        const push = (min - d) * (o.kind === 'boss' ? 1 : 0.5);
        e.x += (dx / d) * push;
        e.y += (dy / d) * push;
      });
      const c = clampToRect(e.x, e.y, e.r, WORLD.width, WORLD.height);
      e.x = c.x;
      e.y = c.y;
    }

    // 接触伤害 + 冲刺伤害 + 精灵同步
    for (const e of this.active) {
      if (!e.active) continue;
      const dx = e.x - this.kx;
      const dy = e.y - this.ky;
      const reach = e.r + PLAYER.radius;
      if (dx * dx + dy * dy < reach * reach) {
        if (this.dashT > 0 && e.dashHit !== this.dashId) {
          e.dashHit = this.dashId;
          this.hitEnemy(e, SHIFT.dashDamage * this.stats.damageMul, this.heading, 260);
        } else {
          this.damageKnight(e.contact);
        }
      }
      if (!e.active) continue;
      e.sprite.setPosition(e.x, e.y);
      e.sprite.setFlipX(this.kx < e.x);
      if (e.flashT > 0) {
        e.flashT -= dt;
        if (e.flashT <= 0) e.sprite.clearTint();
      }
      // 走动弹跳（素材到位前的「动感」占位）
      const bob = e.kind === 'boss' ? 0 : Math.abs(Math.sin(this.elapsed * 10 + e.phase)) * 0.08;
      e.sprite.setScale(e.baseScale * (1 + bob * 0.5), e.baseScale * (1 - bob * 0.3));
    }
  }

  private hitEnemy(e: Enemy, dmg: number, dir: number, knock: number): void {
    if (!e.active) return;
    e.hp -= dmg;
    e.flashT = 0.06;
    e.sprite.setTintFill(0xffffff);
    if (e.kind !== 'boss') {
      const k = e.elite ? knock * 0.3 : knock;
      e.kvx += Math.cos(dir) * k;
      e.kvy += Math.sin(dir) * k;
    }
    if (e.hp <= 0) this.killEnemy(e);
  }

  private killEnemy(e: Enemy): void {
    e.active = false;
    e.sprite.setVisible(false).setActive(false).stop();
    this.kills++;
    const milestone = this.combo.kill();
    if (milestone) {
      this.announce(`${milestone} COMBO!`, COLORS.comicYellow, 44);
      this.audio.sfx(`vo_combo_${milestone}`);
    }
    this.sparks.setParticleTint(e.kind === 'boss' ? COLORS.heat0 : COLORS.toxic);
    this.sparks.explode(e.kind === 'boss' ? 80 : e.elite ? 24 : 8, e.x, e.y);
    this.audio.sfx(e.r > 28 ? 'sfx_kill_big' : 'sfx_kill_small');
    if (e.kind === 'boss') {
      this.cameras.main.shake(600, 0.02);
      this.time.delayedCall(900, () => this.endRun(true));
      return;
    }
    // 掉能量：小于 5 拆成多颗小球，大于等于 5 掉一颗大球
    const big = e.energy >= 5;
    const count = big ? 1 : e.energy;
    for (let i = 0; i < count; i++) {
      this.dropOrb(e.x + this.rng.range(-10, 10), e.y + this.rng.range(-10, 10), big ? e.energy : 1);
    }
  }

  // ———————————————————————————— 攻击 ————————————————————————————

  private updateAttack(dt: number): void {
    // 连斩的第二下
    for (let i = this.pendingHits.length - 1; i >= 0; i--) {
      const h = this.pendingHits[i];
      h.t -= dt;
      if (h.t <= 0) {
        this.pendingHits.splice(i, 1);
        this.strike(h.dir, h.atk, h.reach);
      }
    }
    this.attackT -= dt;
    if (this.attackT > 0) return;
    const atk = GEARS[this.drive.gear - 1].attack;
    const reach = atk.radius * this.stats.rangeMul;
    const target = this.grid.nearest(this.kx, this.ky, reach, (e) => e.active);
    if (!target) return;
    const dir = Math.atan2(target.y - this.ky, target.x - this.kx);
    this.strike(dir, atk, reach);
    for (let h = 1; h < atk.hits; h++) this.pendingHits.push({ t: 0.12 * h, dir, atk, reach });
    this.attackT = atk.interval;
  }

  private strike(dir: number, atk: AttackSpec, reach: number): void {
    const half = (atk.arcDeg / 2) * DEG;
    const dmg = atk.damage * this.stats.damageMul;
    let hits = 0;
    const victims: Enemy[] = [];
    const waveReach = reach * 1.6;
    this.grid.forEachNear(this.kx, this.ky, (atk.wave ? waveReach : reach) + MAX_ENEMY_R, (e) => {
      if (!e.active) return;
      if (inSector(e.x, e.y, e.r, this.kx, this.ky, dir, reach, half)) victims.push(e);
      else if (atk.wave && inSector(e.x, e.y, e.r, this.kx, this.ky, dir, waveReach, 12 * DEG)) victims.push(e);
    });
    for (const e of victims) {
      this.hitEnemy(e, dmg, dir, 170);
      hits++;
    }
    this.addFx({ kind: 'arc', x: this.kx, y: this.ky, dir, r: reach, half, life: 0.16, color: 0xffffff });
    if (atk.wave) this.addFx({ kind: 'arc', x: this.kx, y: this.ky, dir, r: waveReach, half: 12 * DEG, life: 0.2, color: COLORS.heat0 });
    this.audio.sfx(`sfx_slash_${atk.kind}`);
    if (hits > 0) {
      this.audio.sfx('sfx_hit');
      this.hitstop = Math.max(this.hitstop, 0.035);
    }
  }

  // ———————————————————————————— 地面危险 ————————————————————————————

  private updateHazards(dt: number): void {
    for (let i = this.hazards.length - 1; i >= 0; i--) {
      const h = this.hazards[i];
      h.t -= dt;
      if (h.kind === 'shell' && h.t <= 0) {
        if (Math.hypot(this.kx - h.x, this.ky - h.y) < h.r + PLAYER.radius) this.damageKnight(h.damage);
        this.addFx({ kind: 'ring', x: h.x, y: h.y, r: h.r, life: 0.25, color: COLORS.danger });
        this.audio.sfx('sfx_mortar_land');
      } else if (h.kind === 'burn') {
        this.grid.forEachNear(h.x, h.y, h.r + MAX_ENEMY_R, (e) => {
          if (e.active && Math.hypot(e.x - h.x, e.y - h.y) < h.r + e.r) {
            e.hp -= h.damage * this.stats.damageMul * dt;
            if (e.hp <= 0) this.killEnemy(e);
          }
        });
      }
      if (h.t <= 0) this.hazards.splice(i, 1);
    }
  }

  // ———————————————————————————— 能量球 ————————————————————————————

  private dropOrb(x: number, y: number, value: number): void {
    let o = this.orbs.find((o) => !o.active);
    if (!o) {
      o = { sprite: this.add.image(x, y, 'orb').setDepth(3), x, y, value, active: true, magnet: false, speed: 0 };
      this.orbs.push(o);
    }
    o.x = x;
    o.y = y;
    o.value = value;
    o.active = true;
    o.magnet = false;
    o.speed = 0;
    o.sprite.setPosition(x, y).setVisible(true).setScale(displayScale(this, 'orb') * (value >= 5 ? 1.7 : 1));
  }

  private updateOrbs(dt: number): void {
    if (this.orbStreakT > 0) {
      this.orbStreakT -= dt;
      if (this.orbStreakT <= 0) this.orbStreak = 0;
    }
    const pr = this.stats.pickupRadius;
    for (const o of this.orbs) {
      if (!o.active) continue;
      const dx = this.kx - o.x;
      const dy = this.ky - o.y;
      const d = Math.hypot(dx, dy);
      if (!o.magnet && d < pr) o.magnet = true;
      if (o.magnet) {
        o.speed = Math.min(PLAYER.orbMagnetSpeed + 400, o.speed + 2400 * dt);
        const step = Math.min(d, (o.speed + GEARS[this.drive.gear - 1].speed) * dt);
        o.x += (dx / (d || 1)) * step;
        o.y += (dy / (d || 1)) * step;
        o.sprite.setPosition(o.x, o.y);
      }
      if (d < PLAYER.radius + 8) {
        o.active = false;
        o.sprite.setVisible(false);
        this.orbStreak = Math.min(this.orbStreak + 1, 24);
        this.orbStreakT = 0.6;
        this.audio.sfx('sfx_orb', { detune: this.orbStreak * 60, volume: 0.6 });
        const gained = this.progression.add(o.value);
        if (gained > 0) {
          this.pendingLevels += gained;
          this.openLevelUp();
        }
      }
    }
  }

  // ———————————————————————————— 升级 ————————————————————————————

  private openLevelUp(): void {
    if (this.pendingLevels <= 0 || this.ended) return;
    const choices = this.book.roll(this.rng);
    if (choices.length === 0) {
      this.pendingLevels = 0;
      this.hp = Math.min(this.stats.maxHp, this.hp + 20);
      return;
    }
    this.controls.cancelHold();
    this.controls.enabled = false;
    this.audio.sfx('sfx_levelup');
    this.scene.pause();
    this.events.emit('levelup', choices satisfies UpgradeChoice[]);
  }

  /** HUD 选中升级后调用 */
  chooseUpgrade(id: string): void {
    const before = this.stats.maxHp;
    this.book.take(id, this.stats);
    if (this.stats.maxHp > before) this.hp += this.stats.maxHp - before;
    this.pendingLevels -= 1;
    if (this.pendingLevels > 0) {
      const choices = this.book.roll(this.rng);
      if (choices.length > 0) {
        this.events.emit('levelup', choices);
        return;
      }
      this.pendingLevels = 0;
    }
    this.controls.enabled = true;
    this.scene.resume();
  }

  // ———————————————————————————— 刷怪与 BOSS ————————————————————————————

  private updateSpawning(dt: number): void {
    if (!this.bossSpawned && this.elapsed >= BOSS.appearAt) {
      this.spawnBoss();
      return;
    }
    if (this.bossSpawned) return;
    const orders = this.director.update(this.elapsed, dt, this.active.length, this.rng);
    for (const o of orders) {
      const p = this.ringPoint();
      this.spawnEnemy(o.id, o.elite, p.x, p.y);
    }
  }

  private ringPoint(): { x: number; y: number } {
    const cam = this.cameras.main;
    const halfW = cam.width / cam.zoom / 2;
    const halfH = cam.height / cam.zoom / 2;
    const r = Math.hypot(halfW, halfH) + SPAWN.ringPadding;
    for (let i = 0; i < 6; i++) {
      const a = this.rng.range(0, Math.PI * 2);
      const x = this.kx + Math.cos(a) * r;
      const y = this.ky + Math.sin(a) * r;
      if (x > 40 && y > 40 && x < WORLD.width - 40 && y < WORLD.height - 40) return { x, y };
    }
    const a = this.rng.range(0, Math.PI * 2);
    return {
      x: Phaser.Math.Clamp(this.kx + Math.cos(a) * r, 40, WORLD.width - 40),
      y: Phaser.Math.Clamp(this.ky + Math.sin(a) * r, 40, WORLD.height - 40),
    };
  }

  private spawnBoss(): void {
    this.bossSpawned = true;
    const p = this.ringPoint();
    const e = this.spawnEnemy('boss', false, p.x, p.y);
    this.boss = { e, phase2: false, mode: 'chase', modeT: 0, aimDir: 0, coneT: BOSS.coneEverySec, summonT: BOSS.summonEverySec, chargeT: BOSS.chargeEverySec };
    this.announce('BOSS INCOMING!', COLORS.danger, 52);
    this.audio.sfx('sfx_boss_intro');
    this.audio.playMusic('music_boss');
    this.events.emit('boss', e);
  }

  private updateBoss(dt: number): void {
    const b = this.boss!;
    const e = b.e;
    if (!e.active) return;
    if (!b.phase2 && e.hp <= e.maxHp * 0.5) {
      b.phase2 = true;
      e.speed = BOSS.phase2Speed;
      this.announce('MALVEX IS ENRAGED!', COLORS.danger, 40);
    }
    const toK = Math.atan2(this.ky - e.y, this.kx - e.x);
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
            this.spawnEnemy(kind, false, e.x + Math.cos(a) * (e.r + 40), e.y + Math.sin(a) * (e.r + 40));
          }
          this.audio.sfx('sfx_boss_summon');
        } else if (b.phase2 && b.chargeT <= 0) {
          b.chargeT = BOSS.chargeEverySec;
          b.mode = 'aimCharge';
          b.modeT = BOSS.chargeTelegraphSec;
          b.aimDir = toK;
        } else if (b.coneT <= 0) {
          b.coneT = BOSS.coneEverySec;
          b.mode = 'aimCone';
          b.modeT = BOSS.coneTelegraphSec;
          b.aimDir = toK;
        }
        break;
      }
      case 'aimCone':
        if (b.modeT <= 0) {
          if (inSector(this.kx, this.ky, PLAYER.radius, e.x, e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG)) this.damageKnight(BOSS.coneDamage);
          this.addFx({ kind: 'arc', x: e.x, y: e.y, dir: b.aimDir, r: BOSS.coneRadius, half: (BOSS.coneArcDeg / 2) * DEG, life: 0.3, color: COLORS.heat1 });
          this.audio.sfx('sfx_boss_flame');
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
    const c = clampToRect(e.x, e.y, e.r, WORLD.width, WORLD.height);
    e.x = c.x;
    e.y = c.y;
  }

  // ———————————————————————————— 结束 ————————————————————————————

  private endRun(victory: boolean): void {
    if (this.ended) return;
    this.ended = true;
    this.controls.enabled = false;
    this.audio.stopMusic();
    if (!victory) {
      this.knight.setTint(0x555555);
      this.audio.sfx('vo_knight_down');
    } else {
      this.audio.sfx('vo_victory');
    }
    const summary: RunSummary = { victory, time: this.elapsed, kills: this.kills, level: this.progression.level, maxCombo: this.maxCombo, overheats: this.overheats };
    this.events.emit('end', summary);
  }

  // ———————————————————————————— 画面 ————————————————————————————

  private addFx(f: Partial<Fx> & Pick<Fx, 'kind' | 'x' | 'y' | 'r' | 'life' | 'color'>): void {
    this.fx.push({ dir: 0, half: 0, t: f.life, len: 0, ...f });
  }

  announce(text: string, color: number, size: number): void {
    this.events.emit('announce', text, color, size);
  }

  private draw(dt: number): void {
    const g = this.fxG;
    const gg = this.groundG;
    g.clear();
    gg.clear();

    // 地面预警（洋红 = 危险）
    for (const h of this.hazards) {
      if (h.kind === 'shell') {
        const p = 1 - h.t / h.life;
        gg.fillStyle(COLORS.danger, 0.12 + 0.25 * p).fillCircle(h.x, h.y, h.r);
        gg.lineStyle(3, COLORS.danger, 0.9).strokeCircle(h.x, h.y, h.r * p);
      } else {
        gg.fillStyle(COLORS.heat1, 0.25 + 0.1 * Math.sin(this.elapsed * 20)).fillCircle(h.x, h.y, h.r);
      }
    }
    for (const e of this.active) {
      if (!e.active) continue;
      if (e.kind === 'iron_boar' && e.state === 'aim') {
        gg.lineStyle(e.r * 1.4, COLORS.danger, 0.3);
        gg.lineBetween(e.x, e.y, e.x + Math.cos(e.dir) * CHARGER.chargeSpeed * CHARGER.chargeSec, e.y + Math.sin(e.dir) * CHARGER.chargeSpeed * CHARGER.chargeSec);
      }
      if (e.elite) gg.lineStyle(3, COLORS.comicYellow, 0.9).strokeCircle(e.x, e.y, e.r + 6);
    }
    const b = this.boss;
    if (b && b.e.active) {
      if (b.mode === 'aimCone') {
        this.sector(gg, b.e.x, b.e.y, b.aimDir, BOSS.coneRadius, (BOSS.coneArcDeg / 2) * DEG, COLORS.danger, 0.15 + 0.3 * (1 - b.modeT / BOSS.coneTelegraphSec));
      } else if (b.mode === 'aimCharge') {
        gg.lineStyle(b.e.r * 1.6, COLORS.danger, 0.3);
        gg.lineBetween(b.e.x, b.e.y, b.e.x + Math.cos(b.aimDir) * BOSS.chargeSpeed * BOSS.chargeSec, b.e.y + Math.sin(b.aimDir) * BOSS.chargeSpeed * BOSS.chargeSec);
      }
    }

    // 脚下阴影 + 动力核心（颜色跟热量）
    gg.fillStyle(0x000000, 0.28).fillEllipse(this.kx, this.ky + 18, 46, 16);
    const heat = this.drive.heatFrac;
    const core = heat < 0.5
      ? Phaser.Display.Color.Interpolate.ColorWithColor(Phaser.Display.Color.ValueToColor(COLORS.heat0), Phaser.Display.Color.ValueToColor(COLORS.heat1), 100, heat * 200)
      : Phaser.Display.Color.Interpolate.ColorWithColor(Phaser.Display.Color.ValueToColor(COLORS.heat1), Phaser.Display.Color.ValueToColor(COLORS.heat2), 100, (heat - 0.5) * 200);
    const coreColor = Phaser.Display.Color.GetColor(core.r, core.g, core.b);
    g.fillStyle(coreColor, 1).fillCircle(this.kx, this.ky, 7 + (this.drive.locked ? Math.sin(this.elapsed * 30) * 2 : 0));

    // 朝向箭头（灰盒用，素材到位后去掉）
    const hx = this.kx + Math.cos(this.heading) * 34;
    const hy = this.ky + Math.sin(this.heading) * 34;
    g.fillStyle(COLORS.comicYellow, 1).fillTriangle(
      hx + Math.cos(this.heading) * 10, hy + Math.sin(this.heading) * 10,
      hx + Math.cos(this.heading + 2.4) * 8, hy + Math.sin(this.heading + 2.4) * 8,
      hx + Math.cos(this.heading - 2.4) * 8, hy + Math.sin(this.heading - 2.4) * 8,
    );

    // 速度线：档位越高越密（屏幕边缘）
    if (this.drive.gear >= 3) {
      const cam = this.cameras.main;
      const n = (this.drive.gear - 2) * 6;
      g.lineStyle(2, 0xffffff, 0.18);
      for (let i = 0; i < n; i++) {
        const side = this.rng.next() * Math.PI * 2;
        const rr = Math.hypot(cam.width, cam.height) / cam.zoom / 2 - this.rng.range(0, 140);
        const sx = this.kx + Math.cos(side) * rr;
        const sy = this.ky + Math.sin(side) * rr;
        g.lineBetween(sx, sy, sx - Math.cos(this.heading) * 70, sy - Math.sin(this.heading) * 70);
      }
    }

    // 一次性特效
    for (let i = this.fx.length - 1; i >= 0; i--) {
      const f = this.fx[i];
      f.t -= dt;
      if (f.t <= 0) {
        this.fx[i] = this.fx[this.fx.length - 1];
        this.fx.pop();
        continue;
      }
      const p = f.t / f.life;
      if (f.kind === 'arc') this.sector(g, f.x, f.y, f.dir, f.r, f.half, f.color, 0.55 * p);
      else if (f.kind === 'ring') g.lineStyle(10 * p + 2, f.color, p).strokeCircle(f.x, f.y, f.r * (1.15 - 0.3 * p));
      else if (f.kind === 'disc') g.fillStyle(f.color, 0.6 * p).fillCircle(f.x, f.y, f.r);
    }
  }

  private sector(g: Phaser.GameObjects.Graphics, x: number, y: number, dir: number, r: number, half: number, color: number, alpha: number): void {
    g.fillStyle(color, alpha);
    g.slice(x, y, r, dir - half, dir + half, false);
    g.fillPath();
    g.lineStyle(3, color, Math.min(1, alpha * 1.6));
    g.strokePath();
  }

  /** HUD 用：BOSS 当前血量比例 */
  get bossFrac(): number | null {
    return this.boss && this.boss.e.active ? Math.max(0, this.boss.e.hp / this.boss.e.maxHp) : null;
  }

  get enemyCount(): number {
    return this.active.length;
  }
}

/** 调试用 URL 参数：?seed=123 固定随机 · ?t=530 从第 530 秒开始 · ?stress=500 一开始刷 500 个怪 · ?god 无敌 · ?gear5 解锁 5 档 */
export const DEBUG_HELP = DEBUG;

import Phaser from 'phaser';
import { PLAYER } from '../../data/balance';
import { FEEL } from '../../data/feel';
import { FORGE_ENEMY_MOVES as M } from '../../data/forgeEnemies';
import { PIXEL } from '../../data/pixel';
import { COLORS } from '../../data/placeholders';
import { ENEMY_DEATH } from '../../data/sprites';
import { ringRuns } from '../../rules/burstRaster';
import { bombStep, canGrab, dropBack, inTorch, inertia, ironStep, welderStep, type BombState, type IronState, type WelderState } from '../../rules/forgeEnemies';
import { ART } from '../assets';
import { snap } from '../lighting';
import { type Enemy, type GameScene, MAX_ENEMY_R } from '../scenes/GameScene';
import type { AddLight } from './level';
import { SlamCracks } from './slamCrack';

const DEG = Math.PI / 180;
const TAU = Math.PI * 2;

/** 一只机器自己记的状态（怪的对象会被重复用，刷出来时清掉） */
interface Mech {
  /** 滚轮仔带惯性的速度 */
  vx: number;
  vy: number;
  welder: WelderState;
  bomb: BombState;
  /** 焊工 / 锅炉这一阶段还剩多久 */
  t: number;
  /** 钩爪无人机手里抓了几颗零件 */
  carried: number;
  /** 铁人：在干什么、离下一次能砸地还有多久 */
  iron: IronState;
  slamCd: number;
}

/** 炉渣炮的弹落地留的一小摊铁水 */
interface Puddle {
  x: number;
  y: number;
  r: number;
  t: number;
  life: number;
  tick: number;
  /** 铁人砸裂的地上那一滩：铁水画在裂缝的发光层里（SlamCracks），这里不再画椭圆，只管烧人 */
  hidden?: boolean;
}

/**
 * 第二关锻造室的六种机器怎么动、怎么打（方案 docs/调研/锻造室-机械敌人.md，2026-11-28 Jacky：「可以」）。
 * 数在 src/data/forgeEnemies.ts，纯规则在 src/rules/forgeEnemies.ts；ForgeMap 通过 Level 的钩子把这里接进游戏。
 * 冲车走 GameScene 的冲锋、炉渣炮走远程，这里只补它们锻造室特有的：冲车撞墙愣一下、炉渣弹落地留铁水。
 */
export class ForgeEnemies {
  private readonly st = new Map<Enemy, Mech>();
  private readonly puddles: Puddle[] = [];
  private readonly flashes: { x: number; y: number; t: number }[] = [];

  /** 铁人砸地的裂纹、缝里的铁水、崩出去的碎片（slamCrack.ts） */
  private readonly cracks: SlamCracks;

  constructor(private readonly g: GameScene) {
    this.cracks = new SlamCracks(g);
  }

  /** 会飞的：不掉进沉下去的地板 */
  flying(e: Enemy): boolean {
    return e.kind === 'hook_drone';
  }

  spawned(e: Enemy): void {
    const m = this.st.get(e);
    if (m) Object.assign(m, FRESH);
    else this.st.set(e, { ...FRESH });
    if (e.kind === 'iron_man') this.mech(e).slamCd = M.iron.slamFirst;
  }

  /** 正在憋着要砸地的铁人：哪只、预警走了几成（危险提示用，src/game/forgeWarn.ts） */
  ironSlams(): { e: Enemy; k: number }[] {
    const out: { e: Enemy; k: number }[] = [];
    for (const e of this.g.active) {
      if (!e.active || e.kind !== 'iron_man') continue;
      const m = this.st.get(e);
      if (m && m.iron === 'slam') out.push({ e, k: 1 - m.t / M.iron.slamSec });
    }
    return out;
  }

  /** 地上留一摊烧一会儿的铁水（炉渣弹、铁人砸地、制造仓炸开都用这个） */
  addPuddle(x: number, y: number, r: number, sec: number, hidden = false): void {
    this.puddles.push({ x, y, r, t: sec, life: sec, tick: 0, hidden });
  }

  private mech(e: Enemy): Mech {
    let m = this.st.get(e);
    if (!m) {
      m = { ...FRESH };
      this.st.set(e, m);
    }
    return m;
  }

  /** move = 'level' 的四种：滚轮、焊工、无人机、锅炉 */
  move(e: Enemy, dt: number, toK: number, d: number, direct: boolean): { vx: number; vy: number } {
    const m = this.mech(e);
    const t = this.g.elapsed;
    switch (e.kind) {
      case 'cog_roller': {
        // 带惯性直冲：转得慢、冲过头要兜回来
        const r = inertia(m.vx, m.vy, Math.cos(toK), Math.sin(toK), e.speed, M.roller.accel, dt);
        m.vx = r.vx;
        m.vy = r.vy;
        return r;
      }
      case 'welder': {
        // 晃着追；贴近（看得到骑士）先停下、焊枪变亮（洋红扇形预警），再往前喷一小股火
        const W = M.welder;
        const prev = m.welder;
        const ws = welderStep(m.welder, m.t, direct ? d : Infinity, dt, W);
        m.welder = ws.state;
        m.t = ws.t;
        if (ws.flare) this.welderFlare(e);
        if (ws.state === 'walk') {
          const a = toK + Math.sin(t * 3 + e.phase) * 0.5;
          return { vx: Math.cos(a) * e.speed, vy: Math.sin(a) * e.speed };
        }
        if (ws.state === 'aim') {
          e.dir = toK;
          if (prev === 'walk') this.g.enemyAction(e, 'torch', W.aimSec + W.fireSec);
        }
        return { vx: 0, vy: 0 };
      }
      case 'hook_drone': {
        // 和钢翼蝙蝠一样绕圈接近、忽快忽慢；飞过地上的零件会抓走
        const off = direct ? Phaser.Math.Clamp((d - 60) / 300, 0, 1) * 1.2 * (e.phase > Math.PI ? 1 : -1) : 0;
        const a = toK + off;
        const sp = e.speed * (0.7 + 0.5 * Math.sin(t * 4 + e.phase));
        e.sprite.anims.timeScale = sp / e.speed;
        this.droneGrab(e, m);
        return { vx: Math.cos(a) * sp, vy: Math.sin(a) * sp };
      }
      case 'boiler_bomb': {
        // 晃着冲骑士，靠近开始升压（停下、洋红圈），fuseSec 后炸；升压一开始就停不下来
        const B = M.bomb;
        const prev = m.bomb;
        const bs = bombStep(m.bomb, m.t, direct ? d : Infinity, dt, B);
        m.bomb = bs.state;
        m.t = bs.t;
        if (bs.state !== 'walk' && prev === 'walk') {
          this.g.enemyAction(e, 'fuse', B.fuseSec + 0.2);
          if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_bomb_fuse', 'sfx_cooldown', { volume: 0.7 });
        }
        if (bs.boom) {
          this.bombBlast(e, m);
          return { vx: 0, vy: 0 };
        }
        if (bs.state === 'walk') {
          const a = toK + Math.sin(t * 5 + e.phase) * 0.35;
          return { vx: Math.cos(a) * e.speed, vy: Math.sin(a) * e.speed };
        }
        return { vx: 0, vy: 0 };
      }
      case 'iron_man': {
        // 慢慢走过来；贴近了抡拳；冷却好了、骑士在范围里先双拳砸地（洋红预警圈）
        const I = M.iron;
        const prev = m.iron;
        const r = ironStep(m.iron, m.t, m.slamCd, direct ? d : Infinity, dt, I);
        m.iron = r.state;
        m.t = r.t;
        m.slamCd = r.cd;
        if (r.state !== prev && r.state === 'slam' && this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_iron_raise', 'sfx_forge_hammer_warn', { volume: 0.6 });
        // 砸地的动作在预警的最后一段才开始：动作第 land 帧砸到地正好是伤害那一下（预警圈先出来，骑士有时间躲）
        const land = this.slamLand(e);
        if (r.state === 'slam' && m.t <= land && m.t + dt > land) this.g.enemyAction(e, 'slam', land + 0.5);
        if (r.state !== prev && r.state === 'punch') this.g.enemyAction(e, 'punch', I.punchSec + 0.2);
        if (r.punch) this.ironPunch(e);
        if (r.slam) this.ironSlam(e);
        if (r.state === 'walk') return { vx: Math.cos(toK) * e.speed, vy: Math.sin(toK) * e.speed };
        return { vx: 0, vy: 0 };
      }
      case 'forge_fab':
      case 'steam_trap':
        // 制造仓、蒸汽陷阱不动（钉在井口上，src/game/forgeFabs.ts / forgeTraps.ts）
        return { vx: 0, vy: 0 };
      default:
        return { vx: Math.cos(toK) * e.speed, vy: Math.sin(toK) * e.speed };
    }
  }

  /** 铁人砸地那段动作从开始到砸到地要多久（manifest 的 land 帧 / fps；没有图就 0） */
  private slamLand(e: Enemy): number {
    const a = ART.get(`${e.baseTex}_slam`) as { land?: number; fps?: number } | undefined;
    return a?.land !== undefined ? a.land / (a.fps ?? 10) : 0;
  }

  /** 铁人出拳：骑士还在拳头够得着的地方就挨一下 */
  private ironPunch(e: Enemy): void {
    const I = M.iron;
    if (Math.hypot(this.g.kx - e.x, this.g.ky - e.y) < I.punchRange + PLAYER.radius) this.g.damageKnight(I.punchDamage);
    const a = Math.atan2(this.g.ky - e.y, this.g.kx - e.x);
    this.g.feel.burst(e.x + Math.cos(a) * e.r, e.y + Math.sin(a) * e.r, 6, [0xffffff, 0xd8d8e0, 0x8a909a]);
    if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_iron_punch', 'sfx_gear_clank', { volume: 0.6 });
  }

  /** 铁人双拳砸地：半径 slamR 内骑士挨一下，一圈冲击、火星，地上留一摊铁水 */
  private ironSlam(e: Enemy): void {
    const I = M.iron;
    const g = this.g;
    if (Math.hypot(g.kx - e.x, g.ky - e.y) < I.slamR + PLAYER.radius) g.damageKnight(I.slamDamage);
    // 有裂纹图：地板砸裂、缝里透出铁水、崩碎片（铁水那一滩由裂缝的发光层画）；没有图照旧冲击环 + 一摊铁水椭圆
    const cracked = this.cracks.add(e.x, e.y);
    this.addPuddle(e.x, e.y, I.puddleR, I.puddleSec, cracked);
    if (!cracked) {
      const ringSeed = ++g.fxSeed;
      const RL = FEEL.overheatFx.ring;
      g.rasterFx.add({ x: e.x, y: e.y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: I.slamR / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    }
    g.feel.burst(e.x, e.y, 16, [0xffd27a, 0xf08a2a, 0xc8481a]);
    this.flashes.push({ x: e.x, y: e.y, t: 0.25 });
    if (g.nearCamera(e.x, e.y)) {
      const near = Math.max(0, 1 - Math.hypot(g.kx - e.x, g.ky - e.y) / 700);
      g.feel.bigTrauma(FEEL.trauma.eliteKill * (0.25 + 0.4 * near));
      g.sfxOr('sfx_forge_iron_slam', 'sfx_mortar_land', { volume: 0.5 + 0.4 * near });
    }
  }

  /** 冲车冲锋撞到墙：愣 wallStunSec 秒，崩火星 */
  wall(e: Enemy): void {
    if (e.kind !== 'ram_cart' || e.state !== 'charge') return;
    e.state = 'recover';
    e.stateT = M.ram.wallStunSec;
    this.g.feel.burst(e.x + Math.cos(e.dir) * e.r, e.y + Math.sin(e.dir) * e.r, 12, [0xffffff, 0xfff0b0, 0x8a909a]);
    if (this.g.nearCamera(e.x, e.y)) {
      this.g.feel.trauma(0.2);
      this.g.sfxOr('sfx_forge_ram_crash', 'sfx_mortar_land', { volume: 0.6 });
    }
  }

  /** 炉渣炮的弹落地：留一小摊烧 puddleSec 秒的铁水 */
  shellLanded(x: number, y: number, from: string | undefined): void {
    if (from !== 'slag_mortar') return;
    const S = M.slag;
    this.puddles.push({ x, y, r: S.puddleR, t: S.puddleSec, life: S.puddleSec, tick: 0 });
    this.g.feel.burst(x, y, 10, [0xffe0a0, 0xffb060, 0x8a3a10]);
  }

  /** 一只机器倒了：无人机掉回抓走的零件（多掉一半）；锅炉被打死（不是自己炸的）隔一小会儿原地泄压爆一下，只伤怪 */
  killed(e: Enemy): void {
    const m = this.st.get(e);
    if (!m) return;
    if (e.kind === 'hook_drone' && m.carried > 0 && !this.g.clearing) {
      const n = dropBack(m.carried, M.drone.dropMul);
      for (let i = 0; i < n; i++) this.g.dropOrb(e.x + this.g.rng.range(-16, 16), e.y + this.g.rng.range(-16, 16), 1);
      m.carried = 0;
    }
    if (e.kind === 'iron_man') {
      // 碎成几块冷掉的铁疙瘩（正式的碎裂逐帧等美术）
      this.g.feel.burst(e.x, e.y - 20, 14, [0x2b2d34, 0x3c4150, 0x5a6170, 0x14151b]);
    }
    if (e.kind === 'boiler_bomb' && m.bomb !== 'boom') {
      const x = e.x;
      const y = e.y;
      // 连着几个锅炉会一个接一个炸，不会一帧里全炸完
      this.g.time.delayedCall(90, () => {
        if (!this.g.ended) this.burst(x, y, M.bomb.popRadius, M.bomb.popDamage, 0, 0.6);
      });
    }
  }

  /** 每帧：铁水滩烧骑士、爆炸的光变暗 */
  update(dt: number, realDt: number): void {
    this.cracks.update(dt);
    for (let i = this.puddles.length - 1; i >= 0; i--) {
      const p = this.puddles[i];
      p.t -= dt;
      p.tick -= dt;
      // 站在里面每 0.5 秒掉一次血（puddleDps 是每秒）
      if (p.tick <= 0 && Math.hypot(this.g.kx - p.x, this.g.ky - p.y) < p.r + PLAYER.radius * 0.4) {
        p.tick = 0.5;
        this.g.damageKnight(M.slag.puddleDps * 0.5);
      }
      if (p.t <= 0) this.puddles.splice(i, 1);
    }
    for (let i = this.flashes.length - 1; i >= 0; i--) {
      this.flashes[i].t -= realDt;
      if (this.flashes[i].t <= 0) this.flashes.splice(i, 1);
    }
  }

  /** 地面层：铁水滩、焊工的扇形预警、锅炉升压的圈（洋红 = 危险，淡一点，FEEL.telegraph） */
  drawGround(gg: Phaser.GameObjects.Graphics): void {
    this.cracks.drawGround(gg);
    for (const p of this.puddles) {
      if (p.hidden) continue;
      // 暗红底 + 中间一块亮的，快凉的时候变暗
      const a = Math.min(1, p.t / 0.8);
      gg.fillStyle(0x000000, 0.5 * a).fillEllipse(snap(p.x), snap(p.y), snap(p.r * 2 + 4), snap(p.r * 1.2 + 4));
      gg.fillStyle(0x7a1e08, 0.85 * a).fillEllipse(snap(p.x), snap(p.y), snap(p.r * 2), snap(p.r * 1.2));
      gg.fillStyle(0xc8481a, 0.7 * a).fillEllipse(snap(p.x - p.r * 0.15), snap(p.y - p.r * 0.1), snap(p.r * 1.1), snap(p.r * 0.55));
    }
    const TG = FEEL.telegraph.alphaMul;
    const W = M.welder;
    const B = M.bomb;
    for (const e of this.g.active) {
      if (!e.active || e.entering) continue;
      const m = this.st.get(e);
      if (!m) continue;
      if (e.kind === 'welder' && m.welder === 'aim') {
        const half = W.halfDeg * DEG;
        const p = 1 - m.t / W.aimSec;
        gg.lineStyle(FEEL.telegraph.width, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.beginPath();
        gg.moveTo(e.x, e.y);
        gg.lineTo(e.x + Math.cos(e.dir - half) * W.len, e.y + Math.sin(e.dir - half) * W.len);
        gg.arc(e.x, e.y, W.len, e.dir - half, e.dir + half, false);
        gg.lineTo(e.x, e.y);
        gg.strokePath();
      } else if (e.kind === 'iron_man' && m.iron === 'slam') {
        // 砸地的范围一圈圈收紧（外面那圈实线和感叹号在 src/game/forgeWarn.ts，画在光照上面）
        const p = 1 - m.t / M.iron.slamSec;
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(e.x, e.y, Math.max(2, M.iron.slamR * p));
      } else if (e.kind === 'boiler_bomb' && m.bomb === 'fuse') {
        const p = 1 - m.t / B.fuseSec;
        dashedCircle(gg, e.x, e.y, B.radius, COLORS.danger, (0.55 + 0.45 * p) * TG);
        gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(e.x, e.y, Math.max(2, B.radius * p));
      }
    }
  }

  /** 特效层：无人机抓着零件时，爪子下面一点青（零件的颜色） */
  drawFx(g: Phaser.GameObjects.Graphics): void {
    for (const e of this.g.active) {
      if (!e.active || e.entering || e.kind !== 'hook_drone' || (this.st.get(e)?.carried ?? 0) <= 0) continue;
      g.fillStyle(0x000000, 1).fillRect(snap(e.x) - 4, snap(e.y + e.r * 0.6) - 2, 8, 8);
      g.fillStyle(COLORS.energy, 1).fillRect(snap(e.x) - 2, snap(e.y + e.r * 0.6), 4, 4);
    }
  }

  /** 锅炉爆炸那一下的光（和油桶一样亮一下就暗） */
  lights(add: AddLight): void {
    this.cracks.lights(add);
    const sec = 0.25;
    for (const f of this.flashes) {
      const k = f.t / sec;
      add(f.x, f.y, M.bomb.radius * (1.2 + 0.6 * k), COLORS.heat1, k);
    }
  }

  /** 焊工喷火：骑士在前面那一小股火里就挨一下；火星往前崩 */
  private welderFlare(e: Enemy): void {
    const W = M.welder;
    if (inTorch(e.x, e.y, e.dir, this.g.kx, this.g.ky, W.len, W.halfDeg * DEG, PLAYER.radius)) this.g.damageKnight(W.damage);
    this.g.feel.burst(e.x + Math.cos(e.dir) * W.len * 0.5, e.y + Math.sin(e.dir) * W.len * 0.5, 8, [0xffffff, 0xfff0b0, 0xffd27a]);
    if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_welder', 'sfx_gear_clank', { volume: 0.5 });
  }

  /** 钩爪无人机：飞过地上的零件（不在往骑士身上飞的）就抓走，最多 maxCarry 颗 */
  private droneGrab(e: Enemy, m: Mech): void {
    const D = M.drone;
    if (!canGrab(m.carried, D.maxCarry)) return;
    for (const o of this.g.orbs) {
      if (!o.active || o.magnet || o.homing >= 0) continue;
      if (Math.abs(o.x - e.x) > D.pickR || Math.abs(o.y - e.y) > D.pickR || Math.hypot(o.x - e.x, o.y - e.y) > D.pickR) continue;
      o.active = false;
      o.sprite.setVisible(false);
      m.carried += o.value;
      if (this.g.nearCamera(e.x, e.y)) this.g.sfxOr('sfx_forge_drone_grab', 'sfx_ui_move', { volume: 0.4 });
      return;
    }
  }

  /** 锅炉升压到头自己炸：伤骑士、伤周围的怪（像油桶一样掀飞），锅炉自己也没了 */
  private bombBlast(e: Enemy, m: Mech): void {
    const B = M.bomb;
    m.bomb = 'boom';
    e.energy = 0;
    this.burst(e.x, e.y, B.radius, B.enemyDamage, B.damage, 1, e);
    if (e.active) this.g.killEnemy(e);
  }

  /** 锅炉爆炸：半径 r 内的怪吃 enemyDmg（掀飞 / 推开），骑士吃 knightDmg（0 = 不伤骑士）；冲击环、火星、闪光、震屏 */
  private burst(x: number, y: number, r: number, enemyDmg: number, knightDmg: number, power: number, self?: Enemy): void {
    const g = this.g;
    if (knightDmg > 0 && Math.hypot(g.kx - x, g.ky - y) < r + PLAYER.radius) g.damageKnight(knightDmg);
    g.deathWave = { x, y, r, power: ENEMY_DEATH.barrelPower * power, ringDelay: 0 };
    let kills = 0;
    g.grid.forEachNear(x, y, r + MAX_ENEMY_R, (o) => {
      if (!o.active || o === self || o.entering || o.kind === 'boss') return;
      if (Math.hypot(o.x - x, o.y - y) > r + o.r) return;
      if (g.hitEnemy(o, enemyDmg * g.stats.damageMul, Math.atan2(o.y - y, o.x - x), 0)) kills++;
      else g.shoveEnemy(o);
    });
    g.deathWave = null;
    if (kills > 0) g.feel.massKill('blast', kills);
    const ringSeed = ++g.fxSeed;
    const RL = FEEL.overheatFx.ring;
    g.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: r / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    g.feel.burst(x, y, FEEL.particles.propBlastSparks, [0xffffff, 0xd8d8e0, 0xffd27a]);
    this.flashes.push({ x, y, t: 0.25 });
    if (g.nearCamera(x, y)) {
      g.feel.bigTrauma(FEEL.trauma.eliteKill * (knightDmg > 0 ? 0.6 : 0.35));
      g.sfxOr(knightDmg > 0 ? 'sfx_forge_bomb_boom' : 'sfx_forge_bomb_pop', 'sfx_barrel_explode', { volume: knightDmg > 0 ? 0.9 : 0.6 });
    }
  }
}

const FRESH: Mech = { vx: 0, vy: 0, welder: 'walk', bomb: 'walk', t: 0, carried: 0, iron: 'walk', slamCd: 0 };

/** 洋红虚线圈（和 GameScene 的预警圈一个样子：FEEL.telegraph 的虚线长、间隔、线宽） */
function dashedCircle(g: Phaser.GameObjects.Graphics, x: number, y: number, r: number, color: number, alpha: number): void {
  const T = FEEL.telegraph;
  const n = Math.max(6, Math.round((TAU * r) / (T.dash + T.gap)));
  const seg = TAU / n;
  const on = seg * (T.dash / (T.dash + T.gap));
  g.lineStyle(T.width, color, alpha);
  for (let i = 0; i < n; i++) {
    g.beginPath();
    g.arc(x, y, r, i * seg, i * seg + on, false);
    g.strokePath();
  }
}

import Phaser from 'phaser';
import { PLAYER } from '../../data/balance';
import { FEEL } from '../../data/feel';
import { MAP } from '../../data/map';
import { MK2 } from '../../data/mk2';
import { DEPTH, ENEMY_GLOW, LIGHTING, PIXEL } from '../../data/pixel';
import { COLORS } from '../../data/placeholders';
import { MUSIC_FADE } from '../../data/audio';
import { RectShape } from '../../rules/arenaShape';
import { ringRuns } from '../../rules/burstRaster';
import {
  RamTracker, beamAngles, beamHits, beamShape, detourAroundCircle, fanAngles, inSector, missileDropsNear, pickCore, pickCrawler, pickWalker, platesLeft,
  pushOutOfCircle, turnToward, type CoreMove, type Mk2Phase,
} from '../../rules/mk2';
import { ART, AUDIO, displayScale, originOf } from '../assets';
import type { ForgeLevel } from '../forgeLevel';
import { snap, ysort } from '../lighting';
import type { Enemy, GameScene } from '../scenes/GameScene';
import type { AddLight } from './level';
import { Mk2Bar, type Mk2BarState } from './mk2Bar';
import { Mk2Fx } from './mk2Fx';
import { SlamCracks } from './slamCrack';

const DEG = Math.PI / 180;
const TAU = Math.PI * 2;
const SIDE_BAYS = ['n', 'e', 's', 'w'];
const HURT = COLORS.danger;

interface Bullet { x: number; y: number; vx: number; vy: number; r: number; damage: number; life: number }
interface Rocket { sx: number; sy: number; tx: number; ty: number; t: number; dur: number; smoke: number }
/** 在空中的东西画在这（所有角色上面、光照下面；和炮弹一样） */
const DEPTH_AIR = DEPTH.actors + 0.999;
/** 特效层（GameScene.fxG：子弹占位、激光光束画在这一层）的深度 */
const FX_LAYER = 20;
/** 整舱导弹升空的一发（画面）：at 秒后从 (x, y) 往上飞，横着偏 vx */
interface Launch { x: number; y: number; vx: number; at: number; t: number }
interface Drop { x: number; y: number; t: number }
interface Volley { warn: number; drops: Drop[]; t: number; hit: boolean; rained?: boolean }

/** 正在出的招：哪一招、这一段还剩几秒、招里的小阶段，和招自己要记的东西 */
interface Act {
  kind: string;
  t: number;
  step: number;
  x?: number;
  y?: number;
  dir?: number;
  foot?: number;
  zone?: string;
  hitDone?: boolean;
  shotT?: number;
  burstT?: number;
  angles?: number[];
  spin?: number;
  round?: number;
}

/**
 * 第二关 BOSS：步行机器人-战斗型 MK II（方案 docs/调研/锻造室-MKII.md 第二版，2026-11-28 Jacky：「可以，就这么做」）。
 * 由 ForgeMap 通过 Level 的钩子接进游戏：到点 startBoss 接管刷 BOSS、bossPartKilled 截住部位被打死、bossBar 给血条。
 * 挨打的部位都是普通的敌人对象（kind = 'boss'，骑士的刀照常砍得到）：阶段一 身子（打不动）+ 左右脚；阶段二 驾驶舱；阶段三 内核。
 * 内核被打死走游戏原来的「BOSS 倒下 → 过关」。正式像素图还没出：身子、脚、球、内核、弹、激光先用代码画的占位。数全是假设。
 */
export class Mk2Boss {
  phase: Mk2Phase = 'intro';
  x = 0;
  y = 0;
  facing = Math.PI / 2;
  private t = 0;
  private act: Act | null = null;
  private readonly cd: Record<string, number> = {};
  private body: Enemy | null = null;
  private feet: (Enemy | null)[] = [null, null];
  private readonly footDead = [false, false];
  /** 每只脚现在踩在哪（踩踏时一只脚抬起来往骑士那边迈） */
  private readonly footPos = [{ x: 0, y: 0 }, { x: 0, y: 0 }];
  private lift = [0, 0];
  private cockpit: Enemy | null = null;
  private plates: number = MK2.p2.plates;
  private core: Enemy | null = null;
  private coreIdx = 0;
  private readonly rams = new RamTracker(MK2.p2.ramsToCollapse);
  private finalCollapseT = 0;
  private bullets: Bullet[] = [];
  private rockets: Rocket[] = [];
  private volleys: Volley[] = [];
  private launches: Launch[] = [];
  /** 激光每道光束的枪口、末端那一摊的图要一个固定的 key（Mk2Fx.place 按 key 认） */
  private readonly muzzleKeys = Array.from({ length: 16 }, () => ({}));
  private readonly beamEndKeys = Array.from({ length: 16 }, () => ({}));
  /** 弹药和爆炸的正式图（MK2.fx；没有图就画原来的占位） */
  private readonly fx: Mk2Fx;
  /** 踩踏落地的裂纹（和铁人砸地同一套，换成 MK II 自己的图） */
  private readonly stompCracks: SlamCracks;
  /** 代码画的冲击圈（跪下炸腿、内核脉冲）：圆心、过了多久、多久播完、长到多大、每帧配色 */
  private shockRings: { x: number; y: number; t: number; sec: number; r: number; rows: readonly (readonly number[])[] }[] = [];
  private flashes: { x: number; y: number; r: number; t: number; color: number }[] = [];
  private readonly walls: RectShape;
  private readonly gfx: Phaser.GameObjects.Graphics;
  /** 正式像素图（tools/art/px_mk2.py 出的，编号 mk2_<形态>[_<动作>]）；没图就用 gfx 画的占位 */
  private spr: Phaser.GameObjects.Sprite | null = null;
  private glowImg: Phaser.GameObjects.Image | null = null;
  private faceLeft = false;
  /** 阶段二 4 片护甲还在不在（叠图）、各自的图 */
  private plateOn: boolean[] = MK2.art.plateCenters.map(() => true);
  private plateImgs: (Phaser.GameObjects.Image | null)[] = MK2.art.plateCenters.map(() => null);
  /** 碎了的护甲底下那个洞的发光（<图>_hole{k}_glow，画在光照上面）：不放进整张的 _glow，免得透过还在的护甲亮出来 */
  private holeImgs: (Phaser.GameObjects.Image | null)[] = MK2.art.plateCenters.map(() => null);
  private curTex = '';
  /** 内核倒下的图还要播多久（播完淡掉） */
  private deathT = 0;
  private readonly hpMul: number;
  private readonly total: number;

  constructor(private readonly g: GameScene, private readonly F: ForgeLevel) {
    // 子弹被墙挡：用「所有区域都开着」的场地判断，塌掉的工段上空照样能飞过
    this.walls = new RectShape(F.shape.zones.map((z) => ({ x0: z.x0, y0: z.y0, x1: z.x1, y1: z.y1, id: z.id })));
    this.gfx = g.add.graphics();
    this.fx = new Mk2Fx(g);
    const ST = MK2.fx.stomp;
    this.stompCracks = new SlamCracks(g, {
      crackId: MK2.fx.stompCrack, glowId: `${MK2.fx.stompCrack}_glow`, hotR: ST.hotR, hold: ST.hold,
      debrisR: MK2.p1.stomp.radius * 0.35, blowR: MK2.p1.stomp.radius, fog: ST.fog, light: ST.light,
    });
    this.hpMul = MAP.difficulty[1]?.bossHpMul ?? 1;
    this.total = (2 * MK2.p1.foot.hp + MK2.p2.plates * MK2.p2.plateHp + MK2.p3.hp) * this.hpMul;
  }

  // ———————————————————————————— 进场 ————————————————————————————

  /** 到点：从北厅顶头出场（2026-11-29 第二关不要墙了，原来走出来的北墙熔炉口没有了）；场上的小怪震死；地板不再自己沉、拉杆不管用 */
  start(): void {
    const F = this.F;
    const cx = F.shape.zone('c');
    const midX = cx ? (cx.x0 + cx.x1) / 2 : this.g.kx;
    const n = F.shape.zone('n');
    this.x = midX;
    this.y = n ? n.y0 + 200 : this.g.ky - 600;
    this.facing = Math.PI / 2;
    this.t = MK2.intro.sec;
    F.floors.auto = false;
    F.floors.leversOn = false;
    F.calm = true;
    // 身子打不动：invuln 挡住刀；地上的火这类直接扣血的也扣不完（血给到极大），万一扣完了 partKilled 也截住
    this.body = this.part(MK2.p1.bodyR, 1e9, MK2.p1.contact, 'mk2_body');
    this.body.invuln = true;
    this.feet = [0, 1].map(() => this.part(MK2.p1.foot.r, MK2.p1.foot.hp * this.hpMul, 0, 'mk2_foot'));
    this.placeFeet();
    for (const e of this.parts()) e.entering = true;
    let k = 0;
    for (const e of [...this.g.active]) {
      if (!e.active || e.kind === 'boss') continue;
      if (this.g.hitEnemy(e, 1e9, Math.atan2(e.y - this.y, e.x - this.x), 0)) k++;
    }
    this.g.feel.massKill('blast', k);
    this.g.feel.bigTrauma(FEEL.trauma.overheat);
    this.g.feel.burst(this.x, this.y, 40, [0xffd27a, 0xf08a2a, 0x5a4a3a]);
    this.g.flash(120, 255, 180, 90);
    this.g.rumble.play('bossEmerge');
    this.g.musicDuck();
    this.g.announce(MK2.name, COLORS.heat0, 48);
    // 出场音效 GameScene 到点时已经放了（sfx_boss_intro），这里不再放一遍
    this.playMusic(AUDIO.has('music_boss_mk2') ? 'music_boss_mk2' : 'music_boss');
  }

  /** 换曲子（三个阶段各一段，都走分层引擎）：爆腿、最后一片护甲碎那一刻换下一段 */
  private playMusic(id: string): void {
    if (!AUDIO.has(id)) return;
    this.g.music.stop(MUSIC_FADE.toBoss);
    if (!this.g.music.start(id)) this.g.audio.playMusic(id);
  }

  /** 循环音每帧重新开关一次（升级弹窗暂停时游戏会把循环全停掉，回来要接上）：爬 / 冲刺、转圈激光 */
  private updateLoops(): void {
    const g = this.g;
    const live = !g.dying && !g.clearing && !g.winning && this.phase !== 'dead';
    const a = this.act;
    const dashing = a?.kind === 'dash' && a.step === 1;
    const crawling = live && this.phase === 'crawler' && (!a || a.kind !== 'dash' || dashing);
    g.audio.setLoop('sfx_mk2_crawl', crawling, { rate: dashing ? 1.3 : 1 });
    g.audio.setLoop('sfx_mk2_laser', live && this.phase === 'core' && a?.kind === 'spin' && a.step === 1);
  }

  /** 建一个挨打的部位（普通的敌人对象，图先藏起来，占位由 draw 画） */
  private part(r: number, hp: number, contact: number, scoreKind: string): Enemy {
    const e = this.g.spawnEnemy('boss', false, this.x, this.y);
    e.sprite.anims.stop();
    // 部位的图藏起来不画；脚下的接地影子按「这一帧画出来的脚底」放（frameFeet，2026-11-28 主线），
    // 借来的机械狂人图 188 高、锚点在中间，影子会掉到部位下面 90 多像素：换成透明的空图、锚点在顶上，影子就在部位自己的位置
    e.sprite.setTexture('__DEFAULT').setOrigin(0.5, 0);
    e.sprite.setVisible(false);
    e.r = r;
    e.maxHp = e.hp = hp;
    e.contact = contact;
    e.energy = 0;
    e.entering = false;
    e.invuln = false;
    e.scoreKind = scoreKind;
    return e;
  }

  private parts(): Enemy[] {
    return [this.body, ...this.feet, this.cockpit, this.core].filter((e): e is Enemy => !!e && e.active);
  }

  /** 不打死、悄悄拿掉一个部位（换阶段） */
  private drop(e: Enemy | null): void {
    if (!e) return;
    e.active = false;
    e.sprite.setVisible(false).setActive(false);
  }

  // ———————————————————————————— 每帧 ————————————————————————————

  update(dt: number, realDt: number): void {
    const g = this.g;
    for (const k of Object.keys(this.cd)) this.cd[k] -= dt;
    this.updateLoops();
    this.updateShots(dt);
    this.stompCracks.update(dt);
    for (let i = this.shockRings.length - 1; i >= 0; i--) {
      const r = this.shockRings[i];
      r.t += dt;
      if (r.t >= r.sec) this.shockRings.splice(i, 1);
    }
    for (let i = this.flashes.length - 1; i >= 0; i--) {
      this.flashes[i].t -= realDt;
      if (this.flashes[i].t <= 0) this.flashes.splice(i, 1);
    }
    if (this.phase === 'dead') {
      this.deathT = Math.max(0, this.deathT - realDt);
      return;
    }
    if (g.dying || g.clearing || g.winning) {
      this.syncParts();
      return;
    }
    if (this.phase === 'intro') this.updateIntro(dt);
    else if (this.phase === 'walker') this.updateWalker(dt);
    else if (this.phase === 'kneel') this.updateKneel(dt);
    else if (this.phase === 'crawler') this.updateCrawler(dt);
    else if (this.phase === 'core') this.updateCore(dt);
    // 不管刚才怎么走的，碰到圆池就沿池边推开（步行机两只脚跟着身子走）
    if (this.offPool() && (this.phase === 'walker' || this.phase === 'kneel')) this.placeFeet();
    this.syncParts();
  }

  /** 这一形态的脚底中心在身子中心往下多少、离池心至少多远（池半径 + MK2.pool 的 clear）；没有圆池 null */
  private poolKeep(): { foot: number; min: number; cx: number; cy: number; r: number } | null {
    const P = this.F.pool;
    if (!P) return null;
    const K = MK2.pool;
    const k = this.phase === 'crawler' ? K.crawler : this.phase === 'core' || this.phase === 'dead' ? K.core : K.walker;
    return { foot: k.foot, min: P.r + k.clear, cx: P.x, cy: P.y, r: P.r };
  }

  /** 脚底中心碰到圆池就沿池边推开；推了返回池边上被撞的那一点（冲刺撞池边冒火星用），没推 null */
  private offPool(): { x: number; y: number } | null {
    const k = this.poolKeep();
    if (!k) return null;
    const o = pushOutOfCircle(this.x, this.y + k.foot, k.cx, k.cy, k.min);
    if (!o.pushed) return null;
    this.x = o.x;
    this.y = o.y - k.foot;
    const d = Math.hypot(o.x - k.cx, o.y - k.cy) || 1;
    return { x: k.cx + ((o.x - k.cx) / d) * k.r, y: k.cy + ((o.y - k.cy) / d) * k.r };
  }

  /** 往 (tx, ty)（身子中心）走：中间隔着圆池就先朝池边外一点走（每帧重算，贴着池边绕过去） */
  private aroundPool(tx: number, ty: number): { x: number; y: number } {
    const k = this.poolKeep();
    if (!k) return { x: tx, y: ty };
    const w = detourAroundCircle(this.x, this.y + k.foot, tx, ty + k.foot, k.cx, k.cy, k.min);
    return { x: w.x, y: w.y - k.foot };
  }

  private updateIntro(dt: number): void {
    const M = MK2.intro;
    this.y += (M.walk / M.sec) * dt;
    this.t -= dt;
    this.placeFeet();
    if (Math.floor(this.t * 2.2) !== Math.floor((this.t + dt) * 2.2)) this.footfall(0.5);
    if (this.t <= 0) {
      this.phase = 'walker';
      for (const e of this.parts()) e.entering = false;
      Object.assign(this.cd, { stomp: 1, sweep: 2, missiles: 4, gun: 6 });
    }
  }

  /** 有步行机的像素图：脚的判定跟着身子走（图是一整张，脚不能单独挪） */
  private get walkerArt(): boolean {
    return this.g.textures.exists('mk2_walker');
  }

  /** 脚放回身子两边（没图时，正在踩的那只不动） */
  private placeFeet(): void {
    const P = MK2.p1.foot;
    const art = this.walkerArt;
    for (const i of [0, 1]) {
      if (!art && this.act?.kind === 'stomp' && this.act.foot === i) continue;
      if (!art && this.act?.kind === 'stomp' && this.act.step === 2) continue;
      this.footPos[i].x = this.x + (i === 0 ? -P.dx : P.dx);
      this.footPos[i].y = this.y + P.dy;
      this.lift[i] = 0;
    }
  }

  private syncParts(): void {
    if (this.body) {
      this.body.x = this.x;
      this.body.y = this.y - 40;
    }
    for (const i of [0, 1]) {
      const f = this.feet[i];
      if (f && f.active) {
        f.x = this.footPos[i].x;
        f.y = this.footPos[i].y;
      }
    }
    for (const e of [this.cockpit, this.core]) {
      if (e && e.active) {
        e.x = this.x;
        e.y = this.y;
      }
    }
  }

  private dist(): number {
    return Math.hypot(this.g.kx - this.x, this.g.ky - this.y);
  }

  private toKnight(): number {
    return Math.atan2(this.g.ky - this.y, this.g.kx - this.x);
  }

  /** 往 (tx, ty) 走一步（转身慢，绕墙走流场），夹在场地里 */
  private walkToward(tx: number, ty: number, speed: number, turn: number, dt: number, r: number): void {
    const st = Math.hypot(tx - this.g.kx, ty - this.g.ky) < 1 ? this.F.steer(this.x, this.y) : null;
    // 流场的下一步是按小怪的个子绕池子的，BOSS 大，再按它自己的个子绕一次
    const w = st && !st.direct ? this.aroundPool(st.x, st.y) : this.aroundPool(tx, ty);
    const want = Math.atan2(w.y - this.y, w.x - this.x);
    this.facing = turnToward(this.facing, want, turn * dt);
    this.x += Math.cos(this.facing) * speed * dt;
    this.y += Math.sin(this.facing) * speed * dt;
    const c = this.F.shape.clamp(this.x, this.y, r);
    this.x = c.x;
    this.y = c.y;
  }

  // ———————————————————————————— 阶段一：双足 ————————————————————————————

  private updateWalker(dt: number): void {
    const P = MK2.p1;
    const g = this.g;
    if (!this.act) {
      const kz = this.F.shape.zoneAt(g.kx, g.ky);
      const inBay = !!kz && kz.id !== 'c' && !this.F.floors.collapsing(kz.id);
      const move = pickWalker(this.dist(), inBay, {
        missiles: this.cd.missiles ?? 0, stomp: this.cd.stomp ?? 0, sweep: this.cd.sweep ?? 0, gun: this.cd.gun ?? 0,
      }, { stompRange: P.stomp.range, sweepRange: P.sweep.range, gunMin: 520 });
      if (move === 'stomp') this.beginStomp();
      else if (move === 'sweep') this.act = { kind: 'sweep', t: P.sweep.warn, step: 0, dir: this.toKnight() };
      else if (move === 'missiles') this.beginMissiles(kz!);
      else if (move === 'gun') this.beginGun();
    }
    const a = this.act;
    if (!a) {
      this.walkToward(g.kx, g.ky, P.speed, P.turnRate, dt, P.bodyR);
      this.placeFeet();
      this.walkCycle(dt);
      return;
    }
    a.t -= dt;
    if (a.kind === 'stomp') this.stepStomp(a, dt);
    else if (a.kind === 'sweep') this.stepSweep(a);
    else if (a.kind === 'missiles') {
      if (a.t <= 0) this.act = null;
    } else if (a.kind === 'gun') this.stepGun(a, dt);
  }

  private walkT = 0;
  /** 走路的脚步声和一点点震（大机器） */
  private walkCycle(dt: number): void {
    this.walkT += dt;
    if (this.walkT > 0.7) {
      this.walkT = 0;
      this.footfall(0.35);
    }
  }

  private footfall(k: number): void {
    if (!this.g.nearCamera(this.x, this.y)) return;
    this.g.feel.trauma(0.08 * k);
    this.g.sfxOr('sfx_mk2_step', 'sfx_mortar_land', { volume: 0.35 * k + 0.2 });
  }

  /** 踩踏：离骑士近的那只（还活着的）脚抬起来，落点往骑士那边迈一步 */
  private beginStomp(): void {
    const P = MK2.p1.stomp;
    const alive = [0, 1].filter((i) => !this.footDead[i]);
    const pickFrom = alive.length > 0 ? alive : [0, 1];
    // 有图：图里抬的是朝骑士那条腿（图朝骑士翻转），就用骑士那一侧的脚
    const i = this.walkerArt ? (this.g.kx < this.x ? 0 : 1) : pickFrom.sort((a, b) => Math.hypot(this.footPos[a].x - this.g.kx, this.footPos[a].y - this.g.ky)
      - Math.hypot(this.footPos[b].x - this.g.kx, this.footPos[b].y - this.g.ky))[0];
    const f = this.footPos[i];
    const a = Math.atan2(this.g.ky - f.y, this.g.kx - f.x);
    const step = Math.min(P.step, Math.hypot(this.g.kx - f.x, this.g.ky - f.y));
    const c = this.F.shape.clamp(f.x + Math.cos(a) * step, f.y + Math.sin(a) * step, MK2.p1.foot.r);
    this.act = { kind: 'stomp', t: P.warn, step: 0, foot: i, x: c.x, y: c.y };
    this.g.sfxOr('sfx_mk2_stomp_lift', 'sfx_gear_clank');
  }

  private stepStomp(a: Act, dt: number): void {
    const P = MK2.p1.stomp;
    const i = a.foot!;
    const o = MK2.p1.foot;
    const art = this.walkerArt;
    if (a.step === 0) {
      if (art) {
        // 有图：整个身子往落点那边挪，抬起的那条腿正好落在预警圈上
        const k = Math.min(1, dt * 4);
        this.x += (a.x! - (i === 0 ? -o.dx : o.dx) - this.x) * k;
        this.y += (a.y! - o.dy - this.y) * k;
        const c = this.F.shape.clamp(this.x, this.y, MK2.p1.bodyR);
        this.x = c.x;
        this.y = c.y;
        this.placeFeet();
      } else {
        // 占位：脚往落点那边挪、越抬越高
        const k = 1 - Math.max(0, a.t) / P.warn;
        this.lift[i] = Math.sin(Math.min(1, k) * Math.PI * 0.5) * 90;
        this.footPos[i].x += (a.x! - this.footPos[i].x) * Math.min(1, dt * 6);
        this.footPos[i].y += (a.y! - this.footPos[i].y) * Math.min(1, dt * 6);
      }
      if (a.t <= 0) {
        a.step = 1;
        a.t = P.plant;
        this.lift[i] = 0;
        this.slam(a.x!, a.y!, P.radius, P.damage, P.push, 'sfx_mk2_stomp');
        if (art) this.placeFeet();
        else {
          this.footPos[i].x = a.x!;
          this.footPos[i].y = a.y!;
          // 身子跟着往那边挪半步
          this.x += (a.x! - (i === 0 ? -o.dx : o.dx) - this.x) * 0.5;
          this.y += (a.y! - o.dy - this.y) * 0.5;
          const c = this.F.shape.clamp(this.x, this.y, MK2.p1.bodyR);
          this.x = c.x;
          this.y = c.y;
        }
      }
    } else if (a.t <= 0) {
      this.act = null;
      this.cd.stomp = P.cd;
      this.placeFeet();
    }
  }

  /** 砸地：半径内骑士掉血、被推开；冲击环、土、震屏 */
  private slam(x: number, y: number, r: number, damage: number, push: number, sfx: string): void {
    const g = this.g;
    const dk = Math.hypot(g.kx - x, g.ky - y);
    if (dk < r + PLAYER.radius) {
      g.damageKnight(damage);
      const a = dk > 1 ? Math.atan2(g.ky - y, g.kx - x) : g.heading + Math.PI;
      this.F.knock(Math.cos(a) * push, Math.sin(a) * push);
    }
    // 有裂纹图：地上裂开、缝里透铁水、崩碎片，再叠一圈灰尘（贴地）；没有图照旧冲击环 + 扬土
    if (this.stompCracks.add(x, y)) this.fx.once(MK2.fx.stompDust, x, y, -4.94);
    else {
      this.ring(x, y, r);
      g.landDust(x, y, r * 0.7, 0);
    }
    if (g.nearCamera(x, y)) {
      g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.7);
      g.sfxOr(sfx, 'sfx_mortar_land', { volume: 0.9 });
    }
  }

  private ring(x: number, y: number, r: number): void {
    const g = this.g;
    const seed = ++g.fxSeed;
    const RL = FEEL.overheatFx.ring;
    g.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: r / PIXEL.scale, seed }, f, RL.look) });
  }

  private stepSweep(a: Act): void {
    const P = MK2.p1.sweep;
    if (a.step === 0) {
      this.facing = turnToward(this.facing, this.toKnight(), 0.02);
      if (a.t <= 0) {
        a.step = 1;
        a.t = 0.35;
        if (inSector(this.x, this.y, a.dir!, P.halfDeg * DEG, P.radius, this.g.kx, this.g.ky, PLAYER.radius)) this.g.damageKnight(P.damage);
        this.g.feel.burst(this.x + Math.cos(a.dir!) * P.radius * 0.6, this.y + Math.sin(a.dir!) * P.radius * 0.6, 14, [0xffffff, 0xffd27a, 0x8a909a]);
        if (this.g.nearCamera(this.x, this.y)) this.g.sfxOr('sfx_mk2_hammer', 'sfx_forge_hammer_slam');
      }
    } else if (a.t <= 0) {
      this.act = null;
      this.cd.sweep = P.cd;
    }
  }

  /** 整舱导弹：骑士在的那个工段里、他周围落一大片，每发的落点圈预警（逼他挪开、找空当） */
  private beginMissiles(zone: { id: string; x0: number; y0: number; x1: number; y1: number }): void {
    const P = MK2.p1.missiles;
    this.volleys.push({ warn: P.warn, t: 0, hit: false, drops: missileDropsNear(zone, this.g.kx, this.g.ky, P.count, P.spread, this.g.rng, P.area) });
    // 画面：一发发从左肩发射筒口升空（MK2.fx.launch 这段时间里发完）
    const X = MK2.fx;
    const [fx0, fy0] = MK2.art.missileFrom;
    const ox = this.x + fx0 * (this.faceLeft ? -1 : 1);
    const oy = this.y + MK2.art.walkerFootY + fy0;
    for (let i = 0; i < P.count; i++) {
      const at = X.launch[0] + ((X.launch[1] - X.launch[0]) * (i + this.g.rng.next() * 0.6)) / P.count;
      this.launches.push({ x: ox + this.g.rng.range(-6, 6), y: oy, vx: this.g.rng.range(-X.upJitter, X.upJitter), at, t: 0 });
    }
    this.act = { kind: 'missiles', t: 0.8, step: 0 };
    this.cd.missiles = P.cd;
    this.g.sfxOr('sfx_mk2_missile_launch', 'sfx_boss_summon');
    this.g.feel.burst(this.x, this.y - 220, 16, [0xffffff, 0xffd27a, 0x8a909a]);
  }

  /** 架枪扫射：挑一个骑士不在、还没塌的工段走进去站定，对着骑士连射（墙挡子弹） */
  private beginGun(): void {
    const g = this.g;
    const kz = this.F.shape.zoneAt(g.kx, g.ky)?.id;
    const bays = SIDE_BAYS.filter((id) => id !== kz && !this.F.floors.collapsing(id) && this.F.shape.zone(id)?.on);
    if (bays.length === 0) {
      this.cd.gun = 3;
      return;
    }
    // 挑离 BOSS 最近的那个（走得到）
    const zid = bays.sort((a, b) => this.zoneDist(a) - this.zoneDist(b))[0];
    this.act = { kind: 'gun', t: MK2.p1.gun.walkSec, step: 0, zone: zid };
  }

  private zoneDist(id: string): number {
    const z = this.F.shape.zone(id)!;
    return Math.hypot((z.x0 + z.x1) / 2 - this.x, (z.y0 + z.y1) / 2 - this.y);
  }

  private stepGun(a: Act, dt: number): void {
    const P = MK2.p1.gun;
    const z = this.F.shape.zone(a.zone!);
    if (!z) {
      this.act = null;
      return;
    }
    const zx = (z.x0 + z.x1) / 2;
    const zy = (z.y0 + z.y1) / 2;
    if (a.step === 0) {
      // 走过去：先到目标工段的口子（中厅边上），再进工段；中厅正中是圆池，绕着池边走
      const here = this.F.shape.zoneAt(this.x, this.y)?.id;
      const c = this.F.shape.zone('c')!;
      const ccx = (c.x0 + c.x1) / 2;
      const ccy = (c.y0 + c.y1) / 2;
      let tx = zx;
      let ty = zy;
      if (here !== a.zone && here !== 'c') {
        tx = ccx + (zx - ccx) * 0.75;
        ty = ccy + (zy - ccy) * 0.75;
      } else if (here === 'c') {
        // 工段口：中厅中心往工段中心方向，走到中厅边上
        tx = ccx + (zx - ccx) * 0.75;
        ty = ccy + (zy - ccy) * 0.75;
        if (Math.hypot(tx - this.x, ty - this.y) < 80) {
          tx = zx;
          ty = zy;
        }
      }
      const wp = this.aroundPool(tx, ty);
      this.facing = turnToward(this.facing, Math.atan2(wp.y - this.y, wp.x - this.x), MK2.p1.turnRate * 3 * dt);
      this.x += Math.cos(this.facing) * P.walk * dt;
      this.y += Math.sin(this.facing) * P.walk * dt;
      const cl = this.F.shape.clamp(this.x, this.y, MK2.p1.bodyR);
      this.x = cl.x;
      this.y = cl.y;
      this.placeFeet();
      this.walkCycle(dt);
      if ((here === a.zone && Math.hypot(zx - this.x, zy - this.y) < 200) || a.t <= 0) {
        a.step = 1;
        a.t = P.windup;
        this.g.sfxOr('sfx_mk2_gun_windup', 'sfx_gear_clank');
      }
    } else if (a.step === 1) {
      this.facing = turnToward(this.facing, this.toKnight(), 2 * dt);
      if (a.t <= 0) {
        a.step = 2;
        a.t = P.hold;
        a.shotT = 0;
        a.burstT = P.burstSec;
      }
    } else if (a.step === 2) {
      this.facing = turnToward(this.facing, this.toKnight(), 1.2 * dt);
      const was = a.burstT!;
      a.burstT! -= dt;
      if (was > 0 && a.burstT! <= 0 && this.g.nearCamera(this.x, this.y)) this.g.sfxOr('sfx_mk2_reload', 'sfx_gear_clank');
      if (a.burstT! <= 0) {
        // 换弹：停一下（骑士冲过去砍脚的时候）
        if (a.burstT! <= -P.reloadSec) a.burstT = P.burstSec;
      } else {
        a.shotT! -= dt;
        while (a.shotT! <= 0) {
          a.shotT! += 1 / P.rate;
          const ang = this.facing + (this.g.rng.next() - 0.5) * 2 * P.spreadDeg * DEG;
          // 子弹从胸口机枪出来（地面高度按脚底算：打的是骑士脚下这一层）
          const mx = this.x + Math.cos(this.facing) * 70;
          const my = this.y - 30 + Math.sin(this.facing) * 40;
          this.bullets.push({ x: mx, y: my, vx: Math.cos(ang) * P.speed, vy: Math.sin(ang) * P.speed, r: P.bulletR, damage: P.damage, life: 3 });
          if (this.g.nearCamera(this.x, this.y)) this.g.sfxOr('sfx_mk2_gun', 'sfx_gear_clank');
        }
      }
      if (a.t <= 0) {
        this.act = null;
        this.cd.gun = P.cd;
      }
    }
  }

  // ———————————————————————————— 阶段一 → 二 ————————————————————————————

  private beginKneel(): void {
    this.phase = 'kneel';
    this.t = MK2.p1.kneelSec;
    this.act = null;
    if (this.body) this.body.entering = true;
    this.g.announce('MK II IS DOWN!', COLORS.heat0, 40);
    this.g.sfxOr('sfx_mk2_kneel', 'sfx_boss_summon');
  }

  private updateKneel(dt: number): void {
    this.t -= dt;
    if (this.t > 0) return;
    // 双腿炸开：半径内骑士掉血；驾驶舱掉下来、伸出六只短足
    const L = MK2.p1.legBlast;
    const g = this.g;
    if (Math.hypot(g.kx - this.x, g.ky - this.y) < L.radius + PLAYER.radius) g.damageKnight(L.damage);
    const X = MK2.fx;
    if (this.fx.has(X.legBlast)) {
      // 两条腿各炸一团（第二团晚一点），外面一圈铁水色冲击圈长到伤害半径
      const fp = this.footPos.map((p) => ({ x: p.x, y: p.y }));
      this.fx.once(X.legBlast, fp[0].x, fp[0].y);
      this.g.time.delayedCall(X.legDelay * 1000, () => this.fx.once(X.legBlast, fp[1].x, fp[1].y));
      this.shockRings.push({ x: this.x, y: this.y, t: 0, sec: X.legRing.sec, r: L.radius, rows: X.legRing.rows });
    } else {
      this.ring(this.x, this.y, L.radius);
      g.feel.burst(this.x, this.y, 80, [0xffffff, 0xffd27a, 0xf08a2a, 0x5a4a3a]);
    }
    g.feel.bigTrauma(FEEL.trauma.bossDeath * 0.6);
    g.flash(140, 255, 220, 160);
    g.rumble.play('bossEmerge');
    g.sfxOr('sfx_mk2_legs_explode', 'sfx_barrel_explode');
    this.playMusic('music_boss_mk2_p2');
    this.flashes.push({ x: this.x, y: this.y, r: L.radius * 1.6, t: 0.4, color: COLORS.heat1 });
    this.drop(this.body);
    this.body = null;
    for (const f of this.feet) this.drop(f);
    this.feet = [null, null];
    const P = MK2.p2;
    this.cockpit = this.part(P.r, P.plates * P.plateHp * this.hpMul, P.contact, 'mk2_cockpit');
    this.plates = P.plates;
    this.phase = 'crawler';
    this.act = null;
    Object.assign(this.cd, { dash: 1.2, rocket: 2.5, fan: 4 });
    g.announce('THE COCKPIT BREAKS LOOSE!', COLORS.danger, 36);
  }

  // ———————————————————————————— 阶段二：六足驾驶舱 ————————————————————————————

  private updateCrawler(dt: number): void {
    const P = MK2.p2;
    const g = this.g;
    const e = this.cockpit;
    if (e && e.active) {
      const left = platesLeft(e.hp, P.plateHp * this.hpMul, P.plates);
      while (left < this.plates) {
        this.plates -= 1;
        // 碎的是还在的那几片里离骑士最近的一片（叠图就不画它了），碎片从那片的位置崩出来
        const at = this.breakPlate();
        g.feel.burst(at.x, at.y, 30, [0xffffff, 0xffd27a, 0x8a5a30, COLORS.toxic]);
        g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.6);
        g.sfxOr('sfx_mk2_armor_break', 'sfx_serpent_seg_break');
      }
    }
    if (!this.act) {
      const move = pickCrawler({ dash: this.cd.dash ?? 0, rocket: this.cd.rocket ?? 0, fan: this.cd.fan ?? 0 });
      if (move === 'dash') {
        this.act = { kind: 'dash', t: P.dash.aim, step: 0, dir: this.toKnight() };
        g.sfxOr('sfx_mk2_dash_rev', 'sfx_boar_charge');
      }
      else if (move === 'rocket') this.act = { kind: 'rocket', t: P.rocket.windup, step: 0 };
      else if (move === 'fan') this.act = { kind: 'fan', t: P.fan.warn, step: 0, dir: this.toKnight() };
    }
    const a = this.act;
    if (!a || a.kind === 'rocket' || a.kind === 'fan') this.walkToward(g.kx, g.ky, P.crawl, 6, dt, P.r);
    if (!a) return;
    a.t -= dt;
    if (a.kind === 'dash') this.stepDash(a, dt);
    else if (a.kind === 'rocket' && a.t <= 0) {
      const n = this.plates <= P.plates / 2 ? P.rocket.countLate : P.rocket.count;
      // 从背上烟囱顶飞出来（开火那段图在那里喷火）
      const [rfx, rfy] = MK2.art.rocketFrom;
      const sx = this.x + rfx * (this.faceLeft ? -1 : 1);
      const sy = this.y + MK2.art.cockpitFootY + rfy;
      for (let i = 0; i < n; i++) {
        const r = i === 0 ? 0 : g.rng.range(80, 220);
        const ang = g.rng.range(0, TAU);
        const c = this.walls.clamp(g.kx + Math.cos(ang) * r, g.ky + Math.sin(ang) * r, 20);
        const d = Math.hypot(c.x - this.x, c.y - this.y);
        this.rockets.push({ sx, sy, tx: c.x, ty: c.y, t: 0, dur: Math.max(0.6, d / P.rocket.speed), smoke: 0 });
      }
      g.sfxOr('sfx_mk2_rocket', 'sfx_mortar_fire');
      this.cd.rocket = P.rocket.cd;
      this.act = null;
    } else if (a.kind === 'fan' && a.t <= 0) {
      for (const ang of fanAngles(P.fan.count, a.dir!, P.fan.spreadDeg * DEG)) {
        this.bullets.push({ x: this.x, y: this.y - 20, vx: Math.cos(ang) * P.fan.speed, vy: Math.sin(ang) * P.fan.speed, r: P.fan.bulletR, damage: P.fan.damage, life: 3 });
      }
      g.sfxOr('sfx_mk2_fan', 'sfx_gear_clank');
      this.cd.fan = P.fan.cd;
      this.act = null;
    }
  }

  private stepDash(a: Act, dt: number): void {
    const P = MK2.p2.dash;
    const g = this.g;
    if (a.step === 0) {
      // 瞄准：一直跟着骑士转，冲出去那一刻锁定
      a.dir = this.toKnight();
      if (a.t <= 0) {
        a.step = 1;
        a.t = P.maxSec;
        a.hitDone = false;
      }
    } else if (a.step === 1) {
      const nx = this.x + Math.cos(a.dir!) * P.speed * dt;
      const ny = this.y + Math.sin(a.dir!) * P.speed * dt;
      const c = this.F.shape.clamp(nx, ny, MK2.p2.r);
      this.x = c.x;
      this.y = c.y;
      if (!a.hitDone && Math.hypot(g.kx - this.x, g.ky - this.y) < MK2.p2.r + PLAYER.radius) {
        a.hitDone = true;
        g.damageKnight(P.damage);
      }
      // 撞到圆池边：停住、愣一下（和撞护栏一样，但不算撞工段）
      const rim = this.offPool();
      if (rim) this.crash(rim.x, rim.y, a);
      else if (c.hit) this.ramWall(nx, ny, a);
      else if (a.t <= 0) {
        a.step = 2;
        a.t = 0.4;
      }
    } else if (a.t <= 0) {
      this.act = null;
      this.cd.dash = P.cd;
    }
  }

  /** 冲刺撞上东西：停住、愣 stun 秒，撞的地方冒火星、震屏、一圈冲击 */
  private crash(x: number, y: number, a: Act): void {
    const g = this.g;
    a.step = 2;
    a.t = MK2.p2.dash.stun;
    g.feel.burst(x, y, 30, [0xffffff, 0xffd27a, 0x8a909a]);
    g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.8);
    g.sfxOr('sfx_mk2_wall_crash', 'sfx_forge_ram_crash');
    this.ring(x, y, 120);
  }

  /** 撞墙（平台边）：愣一下；撞的是工段的边就记一下，同一个工段撞够次数就塌 */
  private ramWall(nx: number, ny: number, a: Act): void {
    const g = this.g;
    const z = this.F.shape.zoneAt(nx, ny) ?? this.F.shape.zoneAt(this.x, this.y);
    this.crash(nx, ny, a);
    if (z && SIDE_BAYS.includes(z.id) && !this.F.floors.collapsing(z.id)) {
      if (this.rams.hit(z.id)) this.collapse(z.id);
      else g.sfxOr('sfx_mk2_crack', 'sfx_forge_floor_warn', { volume: 0.8 });
    }
  }

  private collapse(id: string): void {
    if (this.F.floors.collapse(id)) this.g.sfxOr('sfx_mk2_bay_collapse', 'sfx_forge_floor_warn');
  }

  // ———————————————————————————— 阶段二 → 三 ————————————————————————————

  private beginCore(): void {
    const g = this.g;
    this.drop(this.cockpit);
    this.cockpit = null;
    g.feel.burst(this.x, this.y, 60, [0xffffff, COLORS.toxic, 0xffd27a, 0x5a4a3a]);
    g.feel.bigTrauma(FEEL.trauma.bossDeath * 0.5);
    g.flash(120, 124, 255, 79);
    g.sfxOr('sfx_mk2_core_exposed', 'sfx_boss_summon', { volume: 1 });
    this.playMusic('music_boss_mk2_p3');
    g.announce('THE CORE IS EXPOSED!', COLORS.toxic, 40);
    this.core = this.part(MK2.p3.r, MK2.p3.hp * this.hpMul, MK2.p3.contact, '');
    this.core.scoreKind = undefined;
    // 发疯撞墙：还没塌的工段一个个塌（第三阶段只剩中厅）；塌完之前内核打不到
    this.core.entering = true;
    this.finalCollapseT = 0.3;
    this.phase = 'core';
    this.act = null;
    this.coreIdx = 0;
    this.t = 1.5;
  }

  private updateCore(dt: number): void {
    const P = MK2.p3;
    const g = this.g;
    const left = SIDE_BAYS.filter((id) => !this.F.floors.collapsing(id));
    if (left.length > 0) {
      this.finalCollapseT -= dt;
      if (this.finalCollapseT <= 0) {
        this.finalCollapseT = MK2.finalCollapseEvery;
        this.collapse(left[0]);
        g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.5);
      }
    }
    // 往中厅里挪（工段要塌了），之后慢慢跟着骑士
    const c = this.F.shape.zone('c')!;
    const inHall = this.x > c.x0 + 200 && this.x < c.x1 - 200 && this.y > c.y0 + 200 && this.y < c.y1 - 200;
    if (!inHall) this.walkToward((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2, 260, 8, dt, P.r);
    else if (!this.act || this.act.kind === 'gap') this.walkToward(g.kx, g.ky, P.speed, 4, dt, P.r);
    if (this.core && this.core.entering) {
      this.t -= dt;
      if (this.t <= 0 && left.length === 0 && inHall) this.core.entering = false;
      return;
    }
    if (!this.act) this.beginCoreMove(pickCore(this.coreIdx++));
    const a = this.act;
    if (!a) return;
    a.t -= dt;
    if (a.kind === 'gap') {
      if (a.t <= 0) this.act = null;
    } else if (a.kind === 'spin') this.stepSpin(a, dt);
    else if (a.kind === 'burst') this.stepBurst(a);
    else if (a.kind === 'pulse') this.stepPulse(a);
  }

  private beginCoreMove(m: CoreMove): void {
    const P = MK2.p3;
    const late = this.core ? this.core.hp < this.core.maxHp / 2 : false;
    if (m === 'spin') {
      const n = late ? P.spin.beamsLate : P.spin.beams;
      this.act = { kind: 'spin', t: P.spin.warn, step: 0, angles: beamAngles(n, this.toKnight() + Math.PI / n), spin: this.g.rng.next() < 0.5 ? 1 : -1, shotT: 0 };
      this.g.sfxOr('sfx_mk2_laser_charge', 'sfx_zero_charge');
    } else if (m === 'burst') {
      this.act = { kind: 'burst', t: P.burst.warn, step: 0, round: 0, angles: beamAngles(P.burst.beams, this.g.rng.range(0, TAU)) };
      this.g.sfxOr('sfx_mk2_laser_charge', 'sfx_zero_charge');
    } else {
      this.act = { kind: 'pulse', t: P.pulse.warn, step: 0, hitDone: false };
      // 脉冲音 1.85 秒，第 1.0 秒（= 预警结束）是冲击波
      this.g.sfxOr('sfx_mk2_core_pulse', 'sfx_heat_warning');
    }
  }

  private coreGap(): void {
    this.act = { kind: 'gap', t: MK2.p3.gap, step: 0 };
  }

  private stepSpin(a: Act, dt: number): void {
    const P = MK2.p3.spin;
    if (a.step === 0) {
      if (a.t <= 0) {
        a.step = 1;
        a.t = P.sec;
      }
      return;
    }
    a.angles = a.angles!.map((x) => x + a.spin! * P.speed * dt);
    a.shotT! -= dt;
    // 伤害跟着光束伸到哪算（从罐子边上的出口起）
    const sh = this.beamNow(a);
    if (a.shotT! <= 0 && sh.cells > 0 && a.angles.some((ang) => this.beamHit(ang, sh.ext, P.width))) {
      a.shotT = P.tick;
      this.g.damageKnight(P.damage);
    }
    if (a.t <= 0) this.coreGap();
  }

  private stepBurst(a: Act): void {
    const P = MK2.p3.burst;
    if (a.step === 0 && a.t <= 0) {
      a.step = 1;
      a.t = P.flash;
      a.hitDone = false;
      this.g.sfxOr('sfx_mk2_laser_burst', 'sfx_zero_shot');
    }
    if (a.step === 1) {
      const sh = this.beamNow(a);
      if (!a.hitDone && sh.cells > 0 && a.angles!.some((ang) => this.beamHit(ang, sh.ext, MK2.p3.spin.width))) {
        a.hitDone = true;
        this.g.damageKnight(P.damage);
      }
      if (a.t <= 0) {
        if (a.round! + 1 < P.rounds) {
          a.round! += 1;
          a.step = 0;
          a.t = P.warn;
          a.angles = a.angles!.map((x) => x + P.offsetDeg * DEG);
          this.g.sfxOr('sfx_mk2_laser_charge', 'sfx_zero_charge');
        } else this.coreGap();
      }
    }
  }

  private stepPulse(a: Act): void {
    const P = MK2.p3.pulse;
    if (a.step === 0 && a.t <= 0) {
      a.step = 1;
      a.t = P.sec;
      const X = MK2.fx;
      // 反应罐中间一下绿色爆闪，地上一圈绿圈跟着伤害的那一圈一起长；没有图照旧冲击环
      if (this.fx.once(X.pulseFlash, this.x, this.y - 30, DEPTH_AIR)) this.shockRings.push({ x: this.x, y: this.y, t: 0, sec: P.sec, r: P.radius, rows: X.pulseRing.rows });
      else this.ring(this.x, this.y, P.radius);
      this.flashes.push({ x: this.x, y: this.y, r: P.radius * 1.4, t: 0.3, color: COLORS.toxic });
    }
    if (a.step === 1) {
      const front = P.radius * (1 - Math.max(0, a.t) / P.sec);
      const d = this.dist();
      if (!a.hitDone && d < front + PLAYER.radius) {
        a.hitDone = true;
        this.g.damageKnight(P.damage);
        const ang = this.toKnight();
        this.F.knock(Math.cos(ang) * P.push, Math.sin(ang) * P.push);
      }
      if (a.t <= 0) this.coreGap();
    }
  }

  // ———————————————————————————— 弹 ————————————————————————————

  private updateShots(dt: number): void {
    const g = this.g;
    for (let i = this.bullets.length - 1; i >= 0; i--) {
      const b = this.bullets[i];
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      b.life -= dt;
      let gone = b.life <= 0 || !this.walls.inside(b.x, b.y);
      if (!gone && Math.hypot(g.kx - b.x, g.ky - b.y) < b.r + PLAYER.radius) {
        g.damageKnight(b.damage);
        gone = true;
      }
      if (gone) {
        if ((this.walls.inside(b.x, b.y) || b.life > 0) && !this.fx.once(MK2.fx.hitSpark, b.x, b.y, DEPTH_AIR)) g.feel.burst(b.x, b.y, 3, [0xffffff, 0xffd27a]);
        this.bullets.splice(i, 1);
      }
    }
    const R = MK2.p2.rocket;
    const X = MK2.fx;
    for (let i = this.rockets.length - 1; i >= 0; i--) {
      const r = this.rockets[i];
      r.t += dt;
      // 尾巴后面一朵朵煤烟（有图才放；逐帧散掉）
      r.smoke += dt;
      while (r.smoke >= X.smokeEvery && r.t < r.dur) {
        r.smoke -= X.smokeEvery;
        const p = this.rocketAt(r);
        this.fx.once(X.rocketSmoke, p.x - Math.cos(p.ang) * X.smokeBack, p.y - Math.sin(p.ang) * X.smokeBack, DEPTH_AIR - 0.001);
      }
      if (r.t < r.dur) continue;
      this.blast(r.tx, r.ty, R.blastR, R.damage, 'sfx_mk2_rocket_hit', X.rocketBlast);
      this.rockets.splice(i, 1);
    }
    // 整舱导弹升空（画面）：越飞越快，飞出镜头上沿拿掉
    const top = g.cameras.main.worldView.y - X.upOff;
    for (let i = this.launches.length - 1; i >= 0; i--) {
      const l = this.launches[i];
      l.t += dt;
      if (l.t > l.at + 3 || this.launchAt(l).y < top) this.launches.splice(i, 1);
    }
    const M = MK2.p1.missiles;
    for (let i = this.volleys.length - 1; i >= 0; i--) {
      const v = this.volleys[i];
      v.t += dt;
      if (v.t < v.warn) continue;
      const since = v.t - v.warn;
      while (v.drops.length > 0 && v.drops[0].t <= since) {
        const d = v.drops.shift()!;
        // 被落点圈砸到才挨一下（一轮最多一下）
        if (!v.hit && Math.hypot(g.kx - d.x, g.ky - d.y) < M.blastR + PLAYER.radius) {
          v.hit = true;
          g.damageKnight(M.damage);
        }
        this.blast(d.x, d.y, M.blastR, 0, '', MK2.fx.missileBlast);
        if (!v.rained) {
          // 落满整舱的声音只在第一发落地时放一次（一发一声会糊成一片）
          v.rained = true;
          g.sfxOr('sfx_mk2_missile_rain', 'sfx_mortar_land');
        }
      }
      if (v.drops.length === 0) this.volleys.splice(i, 1);
    }
  }

  /** 火箭这一刻在哪（沿弧线，拱高 220）、朝哪飞（弧线的切线方向，弧度） */
  private rocketAt(r: Rocket): { x: number; y: number; ang: number } {
    const k = Math.min(1, r.t / r.dur);
    const H = 220;
    const x = r.sx + (r.tx - r.sx) * k;
    const y = r.sy + (r.ty - r.sy) * k - Math.sin(k * Math.PI) * H;
    return { x, y, ang: Math.atan2(r.ty - r.sy - Math.cos(k * Math.PI) * Math.PI * H, r.tx - r.sx) };
  }

  /** 升空的那发导弹这一刻在哪（还没到发的时候就在筒口） */
  private launchAt(l: Launch): { x: number; y: number } {
    const X = MK2.fx;
    const t = Math.max(0, l.t - l.at);
    return { x: l.x + l.vx * t, y: l.y - (X.upSpeed * t + 0.5 * X.upAccel * t * t) };
  }

  /** 炸一下：art = 爆炸的正式图编号（有图就放图，不画代码那一圈和火星） */
  private blast(x: number, y: number, r: number, damage: number, sfx: string, art = ''): void {
    const g = this.g;
    if (damage > 0 && Math.hypot(g.kx - x, g.ky - y) < r + PLAYER.radius) g.damageKnight(damage);
    if (!art || !this.fx.once(art, x, y)) {
      this.ring(x, y, r);
      g.feel.burst(x, y, 12, [0xffffff, 0xffd27a, 0xf08a2a, 0x5a4a3a]);
    }
    this.flashes.push({ x, y, r: r * 1.5, t: 0.25, color: COLORS.heat1 });
    if (g.nearCamera(x, y)) {
      g.feel.trauma(0.12);
      if (sfx) g.sfxOr(sfx, 'sfx_mortar_land');
    }
  }

  // ———————————————————————————— 部位被打死 ————————————————————————————

  /** 返回 true = 这一下由 BOSS 自己处理（不是整只 BOSS 倒下） */
  partKilled(e: Enemy, dir: number): boolean {
    const g = this.g;
    if (e === this.body) {
      // 身子不该被打死（血极大）；真扣完了也不算 BOSS 倒下
      e.active = true;
      e.hp = 1e9;
      e.sprite.setActive(true);
      return true;
    }
    const i = this.feet.indexOf(e);
    if (i >= 0) {
      this.footDead[i] = true;
      this.feet[i] = null;
      g.feel.burst(e.x, e.y, 40, [0xffffff, 0xffd27a, 0xf08a2a, 0x5a4a3a]);
      g.feel.death(e.x, e.y, dir, true);
      g.feel.bigTrauma(FEEL.trauma.eliteKill);
      g.sfxOr('sfx_mk2_foot_break', 'sfx_serpent_seg_break', { volume: 1 });
      this.ring(e.x, e.y, 150);
      for (let k = 0; k < 4; k++) g.dropOrb(e.x + g.rng.range(-30, 30), e.y + g.rng.range(-30, 30), 1);
      if (this.footDead[0] && this.footDead[1]) this.beginKneel();
      return true;
    }
    if (e === this.cockpit) {
      for (let k = 0; k < 6; k++) g.dropOrb(e.x + g.rng.range(-40, 40), e.y + g.rng.range(-40, 40), 1);
      this.beginCore();
      return true;
    }
    if (e === this.core) {
      // 整只 BOSS 倒下：走游戏原来的 BOSS 死法（大爆炸、过关）
      this.phase = 'dead';
      this.deathT = 2.5;
      this.core = null;
      this.act = null;
      this.bullets = [];
      this.rockets = [];
      this.volleys = [];
      this.launches = [];
      g.sfxOr('sfx_mk2_core_explode', 'sfx_boss_down');
      return false;
    }
    return false;
  }

  /** 血条：三段加起来还剩几成 */
  bar(): { name: string; frac: number } | null {
    if (this.phase === 'dead') return null;
    let hp = 0;
    if (this.phase === 'intro' || this.phase === 'walker' || this.phase === 'kneel') {
      for (const i of [0, 1]) hp += this.footDead[i] ? 0 : Math.max(0, this.feet[i]?.hp ?? 0);
      hp += (MK2.p2.plates * MK2.p2.plateHp + MK2.p3.hp) * this.hpMul;
      if (this.phase === 'intro') hp = this.total;
    } else if (this.phase === 'crawler') {
      hp = Math.max(0, this.cockpit?.hp ?? 0) + MK2.p3.hp * this.hpMul;
    } else if (this.phase === 'core') {
      hp = Math.max(0, this.core?.hp ?? 0);
    }
    return { name: MK2.name, frac: this.total > 0 ? hp / this.total : 0 };
  }

  private barUi: Mk2Bar | null = null;

  /** 专属血条（HUD 场景里画）：有图就画、返回 true；没图照旧用通用血条 */
  hud(scene: Phaser.Scene, dt: number): boolean {
    const st = this.barState();
    if (!st || !scene.textures.exists('mk2_bar_walker')) {
      this.barUi?.update(dt, null);
      return false;
    }
    if (!this.barUi || this.barUi.scene !== scene || !this.barUi.alive) {
      this.barUi?.destroy();
      this.barUi = new Mk2Bar(scene);
      // 这一局结束（换关、重开）就把 HUD 里的血条拆掉
      this.g.events.once('shutdown', () => {
        this.barUi?.destroy();
        this.barUi = null;
      });
    }
    this.barUi.update(dt, st);
    return true;
  }

  private barState(): Mk2BarState | null {
    const frac = (e: Enemy | null): number => (e && e.active ? Math.max(0, e.hp) / e.maxHp : 0);
    if (this.phase === 'intro' || this.phase === 'walker' || this.phase === 'kneel') {
      const feet: [number, number] = this.phase === 'intro' ? [1, 1] : [this.footDead[0] ? 0 : frac(this.feet[0]), this.footDead[1] ? 0 : frac(this.feet[1])];
      return { form: 'walker', feet, plates: MK2.p2.plates, plateFrac: 1, core: 1 };
    }
    if (this.phase === 'crawler') {
      const per = MK2.p2.plateHp * this.hpMul;
      const hp = Math.max(0, this.cockpit?.hp ?? 0);
      const cur = this.plates > 0 ? (hp - (this.plates - 1) * per) / per : 0;
      return { form: 'cockpit', feet: [0, 0], plates: this.plates, plateFrac: Phaser.Math.Clamp(cur, 0, 1), core: 1 };
    }
    if (this.phase === 'core') return { form: 'core', feet: [0, 0], plates: 0, plateFrac: 0, core: frac(this.core) };
    return null;
  }

  // ———————————————————————————— 画 ————————————————————————————

  /** 地面层：所有预警（洋红）——踩踏圈、锤扫扇形、整舱导弹的工段、火箭落点、冲刺箭头、激光预警线、跪下炸腿的圈 */
  drawGround(gg: Phaser.GameObjects.Graphics): void {
    this.stompCracks.drawGround(gg);
    const TG = FEEL.telegraph.alphaMul;
    const W = FEEL.telegraph.width;
    const a = this.act;
    const pulse = 0.55 + 0.45 * Math.abs(Math.sin(this.g.elapsed * 10));
    if (a?.kind === 'stomp' && a.step === 0) {
      dashedCircle(gg, a.x!, a.y!, MK2.p1.stomp.radius, HURT, pulse * TG);
    }
    if (a?.kind === 'sweep' && a.step === 0) {
      const P = MK2.p1.sweep;
      gg.lineStyle(W, HURT, pulse * TG);
      gg.beginPath();
      gg.moveTo(this.x, this.y);
      gg.arc(this.x, this.y, P.radius, a.dir! - P.halfDeg * DEG, a.dir! + P.halfDeg * DEG, false);
      gg.closePath();
      gg.strokePath();
    }
    for (const v of this.volleys) {
      // 只画每发的落点圈（真实爆炸半径）+ 中间一个准星，越到落地越亮、闪得越快（2026-11-30：原来整个工段铺一层洋红，看着像工段要沉）
      const p = Math.min(1, v.t / v.warn);
      const k = 0.55 + 0.45 * Math.abs(Math.sin(v.t * (6 + 10 * p)));
      const R = MK2.p1.missiles.blastR;
      for (const d of v.drops) {
        gg.fillStyle(HURT, (0.04 + 0.12 * p) * k).fillCircle(snap(d.x), snap(d.y), R);
        dashedCircle(gg, d.x, d.y, R, HURT, (0.35 + 0.65 * p) * k * TG + 0.15);
        gg.fillStyle(HURT, k).fillRect(snap(d.x) - 4, snap(d.y) - 14, 8, 28).fillRect(snap(d.x) - 14, snap(d.y) - 4, 28, 8);
      }
    }
    for (const r of this.rockets) dashedCircle(gg, r.tx, r.ty, MK2.p2.rocket.blastR, HURT, (0.5 + 0.5 * r.t / r.dur) * TG);
    if (a?.kind === 'dash' && a.step === 0) {
      const len = 700;
      gg.lineStyle(W, HURT, pulse * TG);
      for (let s = 40; s < len; s += 36) {
        gg.lineBetween(this.x + Math.cos(a.dir!) * s, this.y + Math.sin(a.dir!) * s, this.x + Math.cos(a.dir!) * (s + 20), this.y + Math.sin(a.dir!) * (s + 20));
      }
    }
    if (a?.kind === 'fan' && a.step === 0) {
      gg.lineStyle(2, HURT, 0.7 * TG);
      for (const ang of fanAngles(MK2.p2.fan.count, a.dir!, MK2.p2.fan.spreadDeg * DEG)) gg.lineBetween(this.x, this.y, this.x + Math.cos(ang) * 160, this.y + Math.sin(ang) * 160);
    }
    if ((a?.kind === 'spin' || a?.kind === 'burst') && a.step === 0) {
      gg.lineStyle(2, HURT, pulse * TG);
      // 预警细线：从光束真正出来的地方画到场地边上（和开火时的光束一样长）
      for (const ang of a.angles!) {
        const b = this.beamGeo(ang);
        gg.lineBetween(b.vx, b.vy, b.ex, b.ey);
      }
      if (a.kind === 'spin') {
        // 转向箭头：内核旁边一小段弧 + 箭头
        const r = 90;
        const a0 = -Math.PI / 2;
        const a1 = a0 + a.spin! * 1.2;
        gg.lineStyle(W, HURT, TG);
        gg.beginPath();
        gg.arc(this.x, this.y - 30, r, Math.min(a0, a1), Math.max(a0, a1), false);
        gg.strokePath();
        const hx = this.x + Math.cos(a1) * r;
        const hy = this.y - 30 + Math.sin(a1) * r;
        const tan = a1 + (a.spin! * Math.PI) / 2;
        gg.fillStyle(HURT, TG).fillTriangle(hx + Math.cos(tan) * 16, hy + Math.sin(tan) * 16, hx + Math.cos(tan + 2.4) * 12, hy + Math.sin(tan + 2.4) * 12, hx + Math.cos(tan - 2.4) * 12, hy + Math.sin(tan - 2.4) * 12);
      }
    }
    if (a?.kind === 'pulse' && a.step === 0) dashedCircle(gg, this.x, this.y, MK2.p3.pulse.radius, HURT, pulse * TG);
    if (this.phase === 'kneel') dashedCircle(gg, this.x, this.y, MK2.p1.legBlast.radius, HURT, pulse * TG);
  }

  /** 特效层：子弹、火箭、激光（亮的在最上面） */
  drawFx(g: Phaser.GameObjects.Graphics): void {
    const X = MK2.fx;
    const fx = this.fx;
    fx.begin();
    for (const b of this.bullets) {
      if (fx.place(b, X.bullet, b.x, b.y)) continue;
      g.fillStyle(0x000000, 1).fillRect(snap(b.x) - 6, snap(b.y) - 6, 12, 12);
      g.fillStyle(0xffd27a, 1).fillRect(snap(b.x) - 4, snap(b.y) - 4, 8, 8);
      g.fillStyle(0xffffff, 1).fillRect(snap(b.x) - 2, snap(b.y) - 2, 4, 4);
    }
    // 火箭：8 个方向 × 4 帧一行（东起顺时针，manifest 的 directions / framesPerDirection），按飞的方向挑
    const RA = ART.get(X.rocket) as { fps?: number; directions?: number; framesPerDirection?: number } | undefined;
    const dirs = RA?.directions ?? 8;
    const per = RA?.framesPerDirection ?? 4;
    const anim = Math.floor(this.g.elapsed * (RA?.fps ?? 12)) % per;
    for (const r of this.rockets) {
      const p = this.rocketAt(r);
      const di = ((Math.round(p.ang / ((Math.PI * 2) / dirs)) % dirs) + dirs) % dirs;
      if (fx.place(r, X.rocket, p.x, p.y, di * per + anim)) continue;
      g.fillStyle(0x000000, 1).fillRect(snap(p.x) - 8, snap(p.y) - 8, 16, 16);
      g.fillStyle(0xc0481a, 1).fillRect(snap(p.x) - 6, snap(p.y) - 6, 12, 12);
      g.fillStyle(0xffd27a, 1).fillRect(snap(p.x) - 2, snap(p.y) - 2, 4, 4);
    }
    for (const l of this.launches) {
      if (l.t < l.at) continue;
      const p = this.launchAt(l);
      fx.place(l, X.missileUp, p.x, p.y);
    }
    for (const v of this.volleys) {
      if (v.t < v.warn - X.fallSec) continue;
      // 快落的那几发：从落点正上方掉下来（图的锚点在弹头尖，落到落点正好扎地上）
      const since = v.t - v.warn;
      const art = fx.has(X.missileDown);
      for (const d of art ? v.drops : v.drops.slice(0, 6)) {
        const k = Math.max(0, Math.min(1, 1 - (d.t - since) / X.fallSec));
        if (k <= 0) continue;
        const y = d.y - (1 - k) * X.fallH;
        if (fx.place(d, X.missileDown, d.x, y)) continue;
        g.fillStyle(0x000000, 1).fillRect(snap(d.x) - 6, snap(y) - 14, 12, 28);
        g.fillStyle(0x8a909a, 1).fillRect(snap(d.x) - 4, snap(y) - 12, 8, 20);
        g.fillStyle(0xffd27a, 1).fillRect(snap(d.x) - 2, snap(y) - 16, 4, 6);
      }
    }
    const a = this.act;
    if ((a?.kind === 'spin' || a?.kind === 'burst') && a.step === 0) {
      // 蓄力：前面那几道的出口，枪口光慢慢亮起来
      const k = 1 - Math.max(0, a.t) / (a.kind === 'spin' ? MK2.p3.spin.warn : MK2.p3.burst.warn);
      a.angles!.forEach((ang, i) => {
        const b = this.beamGeo(ang);
        if (b.front && this.muzzleKeys[i]) fx.place(this.muzzleKeys[i], X.laserMuzzle, b.sx, b.sy, null, FX_LAYER + 0.5, FX_LAYER + 0.501, Math.min(1, 0.15 + k));
      });
    }
    if ((a?.kind === 'spin' || a?.kind === 'burst') && a.step === 1) {
      const P = MK2.p3.spin;
      const sh = this.beamNow(a);
      const B = X.beam;
      const row = B.rows[B.order[Math.floor(this.g.elapsed * B.fps) % B.order.length]];
      const art = fx.has(X.laserMuzzle);
      a.angles!.forEach((ang, i) => {
        if (sh.cells <= 0) return;
        const b = this.beamGeo(ang);
        // 伸到哪：从出口 (sx, sy) 起 ext × 全长；罐子背面出来的那几道，在罐身轮廓里那一截被挡住（从 vx, vy 画起）
        const reach = b.len * sh.ext;
        const tx = b.sx + Math.cos(ang) * reach;
        const ty = b.sy + Math.sin(ang) * reach;
        const hidden = Math.hypot(b.vx - b.sx, b.vy - b.sy);
        if (reach > hidden) {
          if (art) drawBeam(g, b.vx, b.vy, tx, ty, row, sh.cells);
          else {
            g.lineStyle(P.width + 8, COLORS.toxic, 0.35).lineBetween(b.vx, b.vy, tx, ty);
            g.lineStyle(P.width, 0x9cff7a, 1).lineBetween(b.vx, b.vy, tx, ty);
            g.lineStyle(4, 0xffffff, 1).lineBetween(b.vx, b.vy, tx, ty);
          }
        }
        // 出口的枪口光（前面那几道）、伸到头以后末端那一摊
        if (b.front && this.muzzleKeys[i]) fx.place(this.muzzleKeys[i], X.laserMuzzle, b.sx, b.sy, null, FX_LAYER + 0.5, FX_LAYER + 0.501);
        if (sh.ext >= 1 && this.beamEndKeys[i]) fx.place(this.beamEndKeys[i], X.laserEnd, b.ex, b.ey, null, DEPTH.actors - 0.004);
      });
    }
    // 冲击圈：一帧一档，半径从小长到满、从粗到细（每格 = 2 世界像素，从外往里一层层画，后画的盖住前面多出来的半格）
    for (const r of this.shockRings) {
      const n = r.rows.length;
      const i = Math.min(n - 1, Math.floor((r.t / r.sec) * n));
      const row = r.rows[i];
      const R = (r.r * (i + 1)) / n;
      const w = row.length;
      for (let k = w - 1; k >= 0; k--) {
        const rad = R - w + 1 + 2 * k;
        if (rad > 1) g.lineStyle(3, row[k], 1).strokeCircle(snap(r.x), snap(r.y), rad);
      }
    }
    fx.end();
  }

  /**
   * 一道激光的位置（MK2.art.jar）：出口 (sx, sy) 在反应罐那一圈截面上对着它方向的那一点；front = 出口在罐子前面（看得到，放枪口光）；
   * 往画面上方射的从罐子背面出来，被罐身挡住，(vx, vy) = 出了罐身轮廓、开始看得到的地方；(ex, ey) = 到场地边上（或 len）为止，len = 出口到那里多长
   */
  private beamGeo(ang: number): { sx: number; sy: number; vx: number; vy: number; ex: number; ey: number; len: number; front: boolean } {
    const J = MK2.art.jar;
    const ox = this.x;
    const oy = this.y - 30;
    const c = Math.cos(ang);
    const s = Math.sin(ang);
    const sx = ox + c * J.rx;
    const sy = oy + s * J.ry;
    const front = s >= J.sinBack;
    let vx = sx;
    let vy = sy;
    if (!front) {
      // 从罐子背面出来：沿着光束走，走出罐身在屏幕上的那一块（左右 ±rx、上沿 top）才看得到
      let d = 0;
      while (d < 400 && Math.abs(sx + c * d - ox) < J.rx && sy + s * d - oy > J.top) d += 4;
      vx = sx + c * d;
      vy = sy + s * d;
    }
    const e = this.beamEnd(sx, sy, ang, MK2.p3.spin.len);
    return { sx, sy, vx, vy, ex: e.x, ey: e.y, len: Math.hypot(e.x - sx, e.y - sy), front };
  }

  /** 这一刻光束伸出去多少（0~1）、多粗（格；0 = 没有）——转圈激光、八向爆射各按各的节奏（MK2.fx.beam.spin / burst） */
  private beamNow(a: Act): { ext: number; cells: number } {
    if (a.step !== 1) return { ext: 0, cells: 0 };
    const spin = a.kind === 'spin';
    const total = spin ? MK2.p3.spin.sec : MK2.p3.burst.flash;
    return beamShape(total - a.t, a.t, spin ? MK2.fx.beam.spin : MK2.fx.beam.burst);
  }

  /** 这道光束（伸出去 ext 那么长）打不打得到骑士 */
  private beamHit(ang: number, ext: number, width: number): boolean {
    const b = this.beamGeo(ang);
    return beamHits(b.sx, b.sy, ang, b.len * ext, width, this.g.kx, this.g.ky, PLAYER.radius);
  }

  /** 光束从 (x, y) 朝 ang 射出去，到场地边上（或 len）为止的那一点 */
  private beamEnd(x: number, y: number, ang: number, len: number): { x: number; y: number } {
    const st = MK2.fx.beam.step;
    const cx = Math.cos(ang);
    const cy = Math.sin(ang);
    let d = 0;
    while (d + st <= len && this.walls.inside(x + cx * (d + st), y + cy * (d + st))) d += st;
    return { x: x + cx * d, y: y + cy * d };
  }

  /** BOSS 本体（占位）：画在它自己的一层，深度跟着脚底的 y 走 */
  render(): void {
    const g = this.gfx;
    g.clear();
    if (this.renderArt()) return;
    if (this.phase === 'dead') return;
    g.setDepth(ysort(this.y + 40));
    const flash = (e: Enemy | null) => !!e && e.flashT > 0;
    if (this.phase === 'intro' || this.phase === 'walker' || this.phase === 'kneel') this.drawWalker(g, flash);
    else if (this.phase === 'crawler') this.drawCrawler(g, flash(this.cockpit));
    else if (this.phase === 'core') this.drawCore(g, flash(this.core));
  }

  /** 这一刻该放哪段正式图：形态的循环那段（走 / 爬 / 待机），出招时换成那一招；没有这个形态的图返回 null */
  private artTex(): string | null {
    const form = this.phase === 'crawler' ? 'cockpit' : this.phase === 'core' || this.phase === 'dead' ? 'core' : 'walker';
    const base = `mk2_${form}`;
    if (!this.g.textures.exists(base)) return null;
    const a = this.act;
    let act: string | null = null;
    if (this.phase === 'dead') act = 'death';
    else if (form === 'walker') {
      if (this.phase === 'kneel') act = 'kneel';
      else if (a?.kind === 'stomp') act = 'stomp';
      else if (a?.kind === 'sweep') act = 'sweep';
      else if (a?.kind === 'missiles') act = 'missile';
      else if (a?.kind === 'gun' && a.step >= 1) act = 'gun';
    } else if (form === 'cockpit') {
      if (a?.kind === 'dash' && a.step === 1) act = 'dash';
      else if (a?.kind === 'rocket' || a?.kind === 'fan') act = 'fire';
    } else if (a && a.step === 0 && (a.kind === 'spin' || a.kind === 'burst' || a.kind === 'pulse')) act = 'fire';
    return act && this.g.textures.exists(`${base}_${act}`) ? `${base}_${act}` : base;
  }

  /** 有正式图就用图（同一张图的发光层叠在光照上面，同敌人）；返回 false = 没图，照旧画占位 */
  private renderArt(): boolean {
    const tex = this.artTex();
    if (!tex || (this.phase === 'dead' && this.deathT <= 0)) {
      this.spr?.setVisible(false);
      this.glowImg?.setVisible(false);
      return !!tex;
    }
    const g = this.g;
    if (!this.spr) this.spr = g.add.sprite(this.x, this.y, tex);
    const s = this.spr;
    if (this.curTex !== tex) {
      this.curTex = tex;
      const key = `${tex}:loop`;
      if (g.anims.exists(key)) s.play(key);
      else s.setTexture(tex, 0);
      s.setOrigin(...originOf(tex)).setScale(displayScale(g, tex));
    }
    // 还没有倒下的动画：停在死的那一帧，跟着下面的透明度淡掉
    if (this.phase === 'dead' && !tex.endsWith('_death') && s.anims.isPlaying) s.anims.pause();
    // 锚点在脚底：步行机两只靴子盖住脚的判定圈；驾驶舱、内核的判定圈盖住躯干 / 罐身的下半截，腿伸到圈外下面（MK2.art）
    const A = MK2.art;
    const footY = this.phase === 'crawler' ? A.cockpitFootY : this.phase === 'core' || this.phase === 'dead' ? A.coreFootY : A.walkerFootY;
    const flash = this.parts().some((e) => e.flashT > 0 && !e.invuln);
    // 朝骑士翻转；踩、扫的时候锁住朝向（抬起的腿 / 扫的方向不能半路换边）
    if (this.act?.kind !== 'stomp' && this.act?.kind !== 'sweep') this.faceLeft = g.kx < this.x;
    s.setPosition(snap(this.x), snap(this.y + footY)).setDepth(ysort(this.y + 40)).setFlipX(this.faceLeft).setVisible(true);
    if (flash) s.setTintFill(0xffffff);
    else s.clearTint();
    // 骑士在它身后、被图挡住：半透明，免得看不见骑士（格子四周有透明边，按画出来的那块算：中间 60% 宽、去掉顶上 10%）
    const b = s.getBounds();
    const behind = g.ky < this.y + 40 && Math.abs(g.kx - s.x) < b.width * 0.3 && g.ky > b.top + b.height * 0.1;
    s.setAlpha((this.phase === 'dead' ? Math.min(1, this.deathT / 0.8) : 1) * (behind ? MK2.behindAlpha : 1));
    const gk = `${tex}${ENEMY_GLOW.suffix}`;
    if (g.textures.exists(gk)) {
      if (!this.glowImg) this.glowImg = g.add.image(0, 0, gk).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
      const gl = this.glowImg;
      if (gl.texture.key !== gk || gl.frame.name !== s.frame.name) gl.setTexture(gk, s.frame.name);
      gl.setPosition(s.x, s.y).setOrigin(s.originX, s.originY).setScale(s.scaleX, s.scaleY).setFlipX(s.flipX).setAlpha(s.alpha).setVisible(!flash);
    } else this.glowImg?.setVisible(false);
    // 阶段二的护甲叠图：每片一条，和球体同格子同帧，碎了就不画
    for (let k = 0; k < this.plateOn.length; k++) {
      const pk = `${tex}_plate${k + 1}`;
      const show = this.phase === 'crawler' && this.plateOn[k] && g.textures.exists(pk);
      let im = this.plateImgs[k];
      if (!show) {
        im?.setVisible(false);
        continue;
      }
      if (!im) im = this.plateImgs[k] = g.add.image(0, 0, pk);
      if (im.texture.key !== pk || im.frame.name !== s.frame.name) im.setTexture(pk, s.frame.name);
      im.setPosition(s.x, s.y).setOrigin(s.originX, s.originY).setScale(s.scaleX, s.scaleY).setFlipX(s.flipX).setAlpha(s.alpha)
        .setDepth(s.depth + 0.001 * (k + 1)).setVisible(true);
      if (flash) im.setTintFill(0xffffff);
      else im.clearTint();
    }
    // 碎了的那几片：底下的洞发绿光（和整张的发光层同一层、同一帧）
    for (let k = 0; k < this.plateOn.length; k++) {
      const hk = `${tex}_hole${k + 1}${ENEMY_GLOW.suffix}`;
      const show = this.phase === 'crawler' && !this.plateOn[k] && g.textures.exists(hk);
      let im = this.holeImgs[k];
      if (!show) {
        im?.setVisible(false);
        continue;
      }
      if (!im) im = this.holeImgs[k] = g.add.image(0, 0, hk).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting);
      if (im.texture.key !== hk || im.frame.name !== s.frame.name) im.setTexture(hk, s.frame.name);
      im.setPosition(s.x, s.y).setOrigin(s.originX, s.originY).setScale(s.scaleX, s.scaleY).setFlipX(s.flipX).setAlpha(s.alpha).setVisible(!flash);
    }
    return true;
  }

  /** 碎一片护甲：还在的几片里离骑士最近的那片；返回它的位置（世界坐标） */
  private breakPlate(): { x: number; y: number } {
    const C = MK2.art.plateCenters;
    const flip = this.faceLeft ? -1 : 1;
    const ay = this.y + MK2.art.cockpitFootY;
    let best = -1;
    let bd = Infinity;
    for (let k = 0; k < C.length; k++) {
      if (!this.plateOn[k]) continue;
      const d = Math.hypot(this.x + C[k][0] * flip - this.g.kx, ay + C[k][1] - this.g.ky);
      if (d < bd) {
        bd = d;
        best = k;
      }
    }
    if (best < 0) return { x: this.x, y: this.y - 40 };
    this.plateOn[best] = false;
    return { x: this.x + C[best][0] * flip, y: ay + C[best][1] };
  }

  private drawWalker(g: Phaser.GameObjects.Graphics, flash: (e: Enemy | null) => boolean): void {
    const kneel = this.phase === 'kneel' ? 1 - Math.max(0, this.t) / MK2.p1.kneelSec : 0;
    const x = this.x;
    const y = this.y + kneel * 60;
    const bodyY = y - 200 + kneel * 80;
    const metal = 0x6b4430;
    const brass = 0xab7548;
    const dark = 0x33231f;
    g.fillStyle(0x000000, 0.35).fillEllipse(x, this.y + 50, 300, 70);
    // 腿
    for (const i of [0, 1]) {
      const f = this.footPos[i];
      const hipX = x + (i === 0 ? -50 : 50);
      g.lineStyle(26, 0x000000, 1).lineBetween(hipX, bodyY + 60, f.x, f.y - this.lift[i] - 20);
      g.lineStyle(18, this.footDead[i] ? 0x3d3a3a : metal, 1).lineBetween(hipX, bodyY + 60, f.x, f.y - this.lift[i] - 20);
      g.fillStyle(0x000000, 1).fillCircle((hipX + f.x) / 2, (bodyY + 60 + f.y - this.lift[i]) / 2, 20);
      g.fillStyle(brass, 1).fillCircle((hipX + f.x) / 2, (bodyY + 60 + f.y - this.lift[i]) / 2, 15);
    }
    // 脚（能打的地方：亮一点、带一圈黄铜边；掉血越多越红）
    for (const i of [0, 1]) {
      const f = this.footPos[i];
      const e = this.feet[i];
      const fy = f.y - this.lift[i];
      if (this.lift[i] > 0) g.fillStyle(0x000000, 0.3).fillEllipse(f.x, f.y + 10, 110, 30);
      if (this.footDead[i]) {
        g.fillStyle(0x1e1517, 1).fillRoundedRect(f.x - 48, fy - 26, 96, 44, 8);
        g.fillStyle(0x3d3a3a, 1).fillRoundedRect(f.x - 44, fy - 22, 88, 36, 6);
        continue;
      }
      const hurt = e ? 1 - e.hp / e.maxHp : 0;
      g.fillStyle(0x000000, 1).fillRoundedRect(f.x - 52, fy - 30, 104, 52, 10);
      g.fillStyle(flash(e) ? 0xffffff : mix(brass, 0xf08a2a, hurt), 1).fillRoundedRect(f.x - 48, fy - 26, 96, 44, 8);
      g.fillStyle(flash(e) ? 0xffffff : mix(0xc99560, 0xffd27a, hurt), 1).fillRect(f.x - 40, fy - 22, 80, 8);
      for (const cx of [-30, 0, 30]) g.fillStyle(0x000000, 1).fillRect(f.x + cx - 6, fy + 14, 12, 12);
    }
    // 身子（打不动）：锅炉圆桶 + 胸口毒绿炉心窗 + 锤臂、炮臂 + 两根烟囱
    const dir = Math.cos(this.facing) >= 0 ? 1 : -1;
    g.fillStyle(0x000000, 1).fillCircle(x, bodyY, 104);
    g.fillStyle(metal, 1).fillCircle(x, bodyY, 98);
    g.fillStyle(0x8a5a3b, 1).fillCircle(x - 20, bodyY - 24, 70);
    g.fillStyle(0x000000, 1).fillCircle(x, bodyY, 36);
    g.fillStyle(0x3d8f2a, 1).fillCircle(x, bodyY, 30);
    g.fillStyle(0x7cff4f, 1).fillCircle(x - 6, bodyY - 6, 16);
    for (const cx of [-34, 22]) {
      g.fillStyle(0x000000, 1).fillRect(x + cx - 2, bodyY - 150, 28, 70);
      g.fillStyle(dark, 1).fillRect(x + cx + 2, bodyY - 146, 20, 64);
    }
    // 锤臂（朝骑士那边）和炮臂
    const hx = x + dir * 140;
    g.lineStyle(26, 0x000000, 1).lineBetween(x + dir * 70, bodyY + 10, hx, bodyY + 70);
    g.lineStyle(18, metal, 1).lineBetween(x + dir * 70, bodyY + 10, hx, bodyY + 70);
    g.fillStyle(0x000000, 1).fillRect(hx - 44, bodyY + 50, 88, 70);
    g.fillStyle(0x75706b, 1).fillRect(hx - 40, bodyY + 54, 80, 62);
    const cx2 = x - dir * 130;
    g.fillStyle(0x000000, 1).fillCircle(cx2, bodyY + 20, 42);
    g.fillStyle(0x575250, 1).fillCircle(cx2, bodyY + 20, 36);
    g.fillStyle(0xf08a2a, 1).fillCircle(cx2, bodyY + 20, 18);
    // 腰上一圈铆钉铁箍（2026-11-28 Jacky：中世纪的机械改造师不会有黄黑警示条的意识，原来的警示条去掉）
    g.fillStyle(0x1e1517, 1).fillRect(x - 58, bodyY + 76, 116, 18);
    g.fillStyle(0x575250, 1).fillRect(x - 56, bodyY + 78, 112, 14);
    for (let k = -3; k <= 3; k++) g.fillStyle(0x96908a, 1).fillRect(x + k * 16 - 2, bodyY + 83, 4, 4);
    if (this.act?.kind === 'gun' && this.act.step >= 1) {
      const glow = this.act.step === 1 ? 0.5 + 0.5 * Math.sin(this.g.elapsed * 30) : 1;
      g.fillStyle(0xffd27a, glow).fillCircle(x + Math.cos(this.facing) * 60, bodyY + 30, 14);
    }
  }

  private drawCrawler(g: Phaser.GameObjects.Graphics, flash: boolean): void {
    const x = this.x;
    const y = this.y - 40;
    const r = MK2.p2.r + 14;
    const t = this.g.elapsed * (this.act?.kind === 'dash' && this.act.step === 1 ? 30 : 10);
    g.fillStyle(0x000000, 0.35).fillEllipse(x, this.y + 30, 200, 50);
    for (let i = 0; i < 6; i++) {
      const side = i < 3 ? -1 : 1;
      const k = (i % 3) - 1;
      const sx = x + side * r * 0.7;
      const sy = y + 20 + k * 22;
      const fx = x + side * (r + 46);
      const fy = this.y + 10 + k * 26 + Math.sin(t + i * 1.7) * 10;
      g.lineStyle(14, 0x000000, 1).lineBetween(sx, sy, fx, fy);
      g.lineStyle(9, 0x6b4430, 1).lineBetween(sx, sy, fx, fy);
    }
    g.fillStyle(0x000000, 1).fillCircle(x, y, r + 6);
    g.fillStyle(flash ? 0xffffff : 0x6b4430, 1).fillCircle(x, y, r);
    // 护甲片：还剩几片就画几片（铆钉板）
    for (let i = 0; i < this.plates; i++) {
      const a0 = -Math.PI / 2 + (i * TAU) / MK2.p2.plates;
      g.lineStyle(14, flash ? 0xffffff : 0xab7548, 1);
      g.beginPath();
      g.arc(x, y, r - 8, a0 + 0.15, a0 + TAU / MK2.p2.plates - 0.15, false);
      g.strokePath();
    }
    g.fillStyle(0x000000, 1).fillCircle(x, y, 26);
    g.fillStyle(0x3d8f2a, 1).fillCircle(x, y, 22);
    g.fillStyle(0x7cff4f, 1).fillCircle(x - 4, y - 4, 12);
  }

  private drawCore(g: Phaser.GameObjects.Graphics, flash: boolean): void {
    const x = this.x;
    const y = this.y - 30;
    const r = MK2.p3.r + 10;
    const throb = 1 + 0.06 * Math.sin(this.g.elapsed * 6);
    g.fillStyle(0x000000, 0.35).fillEllipse(x, this.y + 20, 160, 40);
    g.fillStyle(0x000000, 1).fillCircle(x, y, r * throb + 6);
    g.fillStyle(flash ? 0xffffff : 0x3d8f2a, 1).fillCircle(x, y, r * throb);
    g.fillStyle(flash ? 0xffffff : 0x7cff4f, 1).fillCircle(x - 8, y - 8, r * 0.6);
    g.fillStyle(0xffffff, 0.9).fillCircle(x - 14, y - 14, 8);
    // 烧红的残骨架
    g.lineStyle(6, 0x000000, 1);
    for (let i = 0; i < 6; i++) {
      const a = (i * TAU) / 6 + 0.3;
      g.lineBetween(x + Math.cos(a) * (r - 6), y + Math.sin(a) * (r - 6), x + Math.cos(a) * (r + 18), y + Math.sin(a) * (r + 18));
    }
    g.lineStyle(3, 0xc0481a, 1);
    for (let i = 0; i < 6; i++) {
      const a = (i * TAU) / 6 + 0.3;
      g.lineBetween(x + Math.cos(a) * (r - 6), y + Math.sin(a) * (r - 6), x + Math.cos(a) * (r + 16), y + Math.sin(a) * (r + 16));
    }
  }

  /** 炉心窗、激光、爆炸的光 */
  lights(add: AddLight): void {
    if (this.phase === 'dead') return;
    const BL = MK2.fx.beam.light;
    const ca = this.act;
    // 激光蓄力：反应罐越来越亮
    const charge = (ca?.kind === 'spin' || ca?.kind === 'burst') && ca.step === 0 ? 1 - Math.max(0, ca.t) / (ca.kind === 'spin' ? MK2.p3.spin.warn : MK2.p3.burst.warn) : 0;
    if (this.phase === 'core') add(this.x, this.y - 30, 520, COLORS.toxic, 1.1 + BL.chargeK * charge);
    else if (this.phase === 'crawler') add(this.x, this.y - 40, 300, COLORS.toxic, 0.8);
    else add(this.x, this.y - 200, 320, COLORS.toxic, 0.8);
    const a = this.act;
    if ((a?.kind === 'spin' || a?.kind === 'burst') && a.step === 1) {
      // 沿光束一串绿光（照亮地面和边上的东西）、出口一盏、伸到头以后末端一盏最亮；都跟着光束粗细变
      const sh = this.beamNow(a);
      const kw = sh.cells / MK2.fx.beam.spin.full;
      if (kw > 0) {
        for (const ang of a.angles!) {
          const b = this.beamGeo(ang);
          const reach = b.len * sh.ext;
          const c = Math.cos(ang);
          const s = Math.sin(ang);
          if (b.front) add(b.sx, b.sy, BL.muzzleR, COLORS.toxic, BL.muzzleK * kw);
          for (let d = BL.every * 0.5; d < reach; d += BL.every) add(b.sx + c * d, b.sy + s * d, BL.r, COLORS.toxic, BL.k * kw);
          if (sh.ext >= 1) add(b.ex, b.ey, BL.endR, COLORS.toxic, BL.endK * kw);
        }
      }
    }
    for (const f of this.flashes) add(f.x, f.y, f.r, f.color, Math.min(1, f.t * 4));
    this.stompCracks.lights(add);
  }
}

/**
 * 一道像素激光：横截面 row（左右对称，两边一格黑边）按 cells 格宽画（满宽 = row 的格数；细的时候只留中间几格、外面照样一格黑边），
 * 1 格 = 2 世界像素，画在特效层（按美术像素出图，落在格子上）
 */
function drawBeam(g: Phaser.GameObjects.Graphics, x0: number, y0: number, x1: number, y1: number, row: readonly number[], cells: number): void {
  const n = row.length;
  const w = Math.max(2, Math.min(n, cells));
  // 最外一层黑边，里面从外到里按 row 靠中间的那几格
  const inner = row.slice(n / 2 - (w / 2 - 1), n / 2);
  g.lineStyle(w * 2, row[0], 1).lineBetween(x0, y0, x1, y1);
  inner.forEach((col, k) => {
    const ww = (w - 2 - 2 * k) * 2;
    if (ww > 0) g.lineStyle(ww, col, 1).lineBetween(x0, y0, x1, y1);
  });
}

function mix(a: number, b: number, k: number): number {
  const t = Math.max(0, Math.min(1, k));
  const ch = (s: number) => Math.round(((a >> s) & 255) * (1 - t) + ((b >> s) & 255) * t);
  return (ch(16) << 16) | (ch(8) << 8) | ch(0);
}

/** 洋红虚线圈（同 GameScene 的预警圈：FEEL.telegraph 的虚线长、间隔、线宽） */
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

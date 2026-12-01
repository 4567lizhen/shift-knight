import Phaser from 'phaser';
import { ARENA, PLAYER, SERPENT, WORLD } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import { Serpent } from '../../rules/serpent';
import { BOSS_CAM, FEEL } from '../../data/feel';
import { ORB_SPRITE } from '../../data/sprites';
import { VENOM_POOL } from '../../data/pixel';
import { snap, ysort } from '../lighting';
import { feetY } from '../frameFeet';
import { AUDIO, displayScale, originOf } from '../assets';
import { BURROW } from '../../data/burrow';
import { holeDist, lockHole, shakeFloor, sinkAt } from '../../rules/burrow';
import { MUSIC_FADE } from '../../data/audio';
import { PixelLayer } from '../pixelLayer';
import type { Enemy, GameScene } from '../scenes/GameScene';
import type { BossModule } from './boss';

/**
 * 第一关 BOSS 污泥巨蛇（规则在 src/rules/serpent.ts，破土画面在 src/game/burrowFx.ts）：到点先震地、洞口预警，再破土钻出来，
 * 一节节打掉体节（半血以上是硬壳），最后打蛇头。下半截是原来写在 GameScene 里的代码，原样搬过来（场景的东西都改成走 this.g）。
 */
export class SerpentBoss implements BossModule {
  /** 规则、蛇头和每一节的敌人对象 */
  private serpent: Serpent | null = null;
  private serpentHead: Enemy | null = null;
  private serpentSegs: Enemy[] = [];
  /** 破土前的地面震：还剩几秒、洞口在哪；locked = 洞口定下来了（地面在裂）；kx, ky, speed = 骑士上一帧在哪、现在跑多快 */
  private serpentRumble: { t: number; x: number; y: number; dustT: number; locked: boolean; kx: number; ky: number; speed: number } | null = null;
  /** 破土后过了几秒（整屏晃动按它收）；每一节出过洞没有（出洞那一下喷一把土） */
  private serpentEmergeT = 0;
  private serpentOut: boolean[] = [];
  private serpentHeadOut = false;
  /** 蛇身的路比洞心高多少（= 体节贴地的那一点在球心下面多远）：洞画在蛇身贴地的地方，不是球心的地方 */
  private serpentLift = 0;
  /** 出场时每个部件还沉多深：只减不增（升上来以后再游过洞口不会又沉下去） */
  private serpentSink: { head: number; segs: number[]; tail: number } = { head: 0, segs: [], tail: 0 };
  /** 尾巴尖（只做样子，跟在最后一节后面，打不到）；张嘴还要张几秒 */
  private serpentTail: Phaser.GameObjects.Sprite | null = null;
  private serpentMouthT = 0;
  /** 打废的那几节：留在身上的空壳（按节号；还活着的是 null） */
  private serpentWrecks: (Phaser.GameObjects.Image | null)[] = [];
  /** 蛇身在地上的影子（单独一层，按 SERPENT.bodyShadow 的深度和透明度） */
  private readonly serpentShadowG: Phaser.GameObjects.Graphics;
  private readonly serpentShadow: PixelLayer;

  constructor(private readonly g: GameScene) {
    this.serpentShadowG = g.add.graphics();
    this.serpentShadow = new PixelLayer(g, this.serpentShadowG, SERPENT.bodyShadow.depth).setAlpha(SERPENT.bodyShadow.alpha);
  }

  // ———————————————————————————— 钩子（BossModule） ————————————————————————————

  start(): void {
    this.startSerpent();
  }

  active(): boolean {
    return this.serpent !== null || this.serpentRumble !== null;
  }

  update(dt: number): void {
    this.updateSerpent(dt);
  }

  render(): void {
    this.serpentShadow.render();
  }

  drawShadow(): void {
    this.drawSerpentShadow();
  }

  drawTelegraph(gg: Phaser.GameObjects.Graphics, TG: number): void {
    // 巨蛇：扑咬预警（往后缩时沿冲的方向一道虚线箭头）、钻出来之前洞口的预警圈
    const sp = this.serpent;
    if (sp && sp.mode === 'aimLunge') this.g.dashedArrow(gg, sp.x, sp.y, sp.heading, SERPENT.lunge.dashSpeed * SERPENT.lunge.dashSec, COLORS.danger, 0.9 * TG, 2);
    const rb = this.serpentRumble;
    if (rb) {
      const p = 1 - rb.t / SERPENT.rumbleSec;
      this.g.dashedCircle(gg, rb.x, rb.y, 120, COLORS.danger, (0.5 + 0.5 * p) * TG);
      gg.lineStyle(2, COLORS.danger, 0.7 * TG).strokeCircle(rb.x, rb.y, Math.max(2, 120 * p));
    }
  }

  pos(): { x: number; y: number } | null {
    if (this.serpent) return { x: this.serpent.x, y: this.serpent.y };
    if (this.serpentRumble) return { x: this.serpentRumble.x, y: this.serpentRumble.y };
    return null;
  }

  focus(): { x: number; y: number } | null {
    const rb = this.serpentRumble;
    if (rb) return { x: rb.x, y: rb.y };
    const hole = this.g.burrow.hole;
    const head = this.serpentHead;
    if (this.serpent && hole && head) {
      const dx = head.x - hole.x;
      const dy = head.y - hole.y;
      const d = Math.hypot(dx, dy);
      const k = d > BOSS_CAM.lead ? BOSS_CAM.lead / d : 1;
      return { x: hole.x + dx * k, y: hole.y + dy * k };
    }
    return null;
  }

  shown(): boolean | null {
    if (this.serpentRumble) return false;
    if (this.serpent) return this.serpentOut.length > 0 && this.serpentOut.every(Boolean);
    return null;
  }

  bar(): { frac: number; name: string; cells: { alive: boolean; head: boolean; open: boolean }[] | null } | null {
    if (!this.serpent || !this.serpentHead) return null;
    const parts = [this.serpentHead, ...this.serpentSegs];
    const max = parts.reduce((n, e) => n + e.maxHp, 0);
    const hp = parts.reduce((n, e) => n + (e.active ? Math.max(0, e.hp) : 0), 0);
    const cells = this.serpentSegs.map((e) => ({ alive: e.active, head: false, open: true }));
    cells.push({ alive: this.serpentHead.active, head: true, open: !this.serpentHead.invuln });
    return { frac: max > 0 ? hp / max : 0, name: 'SLUDGE SERPENT', cells };
  }

  armored(e: Enemy): boolean {
    return this.serpentArmored(e);
  }

  partKilled(e: Enemy, dir: number): boolean {
    return this.serpent !== null && this.serpentPartKilled(e, dir);
  }

  // ———————————————————————————— 巨蛇（原来在 GameScene 里） ————————————————————————————

  /**
   * 巨蛇的体节血量还在一半以上（SERPENT.segStates.half）：外壳还硬，挨打不喷血，冒火星、当一声（2026-11-30 Jacky：
   * 「体节的前 50% 生命值不应该喷血，而是打铁的声音和特效」）；打到一半以下换半血图，才开始喷绿血
   */
  private serpentArmored(e: Enemy): boolean {
    return e.scoreKind === 'serpent_seg' && e.hp > e.maxHp * SERPENT.segStates.half;
  }

  /** 时间到：地面先震 SERPENT.rumbleSec 秒（洞口预警圈），再钻出来。洞在骑士前面 holeDy 处（不在脚下），夹在场地里 */
  private startSerpent(): void {
    const S = SERPENT;
    let hx = this.g.kx + Math.cos(this.g.heading) * S.holeDy;
    let hy = this.g.ky + Math.sin(this.g.heading) * S.holeDy;
    const c = this.g.arena.clamp(hx, hy, 400);
    hx = c.x;
    hy = c.y;
    this.serpentRumble = { t: S.rumbleSec, x: hx, y: hy, dustT: 0, locked: false, kx: this.g.kx, ky: this.g.ky, speed: 0 };
    this.g.burrow.begin(S.rumbleSec);
    this.g.sfxOr('sfx_serpent_rumble', 'sfx_boss_intro', { volume: 0.9 });
  }

  /** 钻出来：建规则和一个个敌人对象（蛇头 + 每一节），吼一声把场上的小怪全震死，换 BOSS 曲 */
  private emergeSerpent(hx: number, hy: number): void {
    const S = SERPENT;
    const toK = Math.atan2(this.g.ky - hy, this.g.kx - hx);
    // 巨蛇是第一关的 BOSS：血量按这一层的 bossHpMul（2026-11-29 原来按小怪的 hpMul）
    const hpMul = this.g.floorDiff?.bossHpMul ?? 1;
    const make = (tex: string, r: number, hp: number, contact: number, kind: string): Enemy => {
      const e = this.g.spawnEnemy('boss', false, hx, hy);
      const t = this.g.textures.exists(tex) ? tex : 'boss_malvex';
      e.sprite.anims.stop();
      e.sprite.setTexture(t).setOrigin(...originOf(t)).setVisible(false);
      e.baseTex = t;
      e.baseScale = this.serpentScale(t, tex === 'serpent_head' ? S.drawPx.head : S.drawPx.seg);
      e.sprite.setScale(e.baseScale);
      e.r = r;
      e.maxHp = e.hp = hp;
      e.contact = contact;
      e.energy = 0;
      e.entering = true;
      e.scoreKind = kind;
      e.invuln = false;
      e.bodyShadow = true;
      // 蛇头的帧是「朝向 × 2 + 张嘴」，由 updateSerpent 按朝向选，不当循环动画播
      e.sprite.setFrame(0);
      return e;
    };
    this.serpentHead = make('serpent_head', S.headR, S.headHp * hpMul, S.contactHead, 'serpent');
    this.serpentHead.invuln = true;
    this.serpentSegs = Array.from({ length: S.segs }, () => make('serpent_seg', S.segR, S.segHp * hpMul, S.contactSeg, 'serpent_seg'));
    this.serpentWrecks = this.serpentSegs.map(() => null);
    if (this.g.textures.exists('serpent_tail')) {
      this.serpentTail = this.g.add.sprite(hx, hy, 'serpent_tail', 0).setOrigin(...originOf('serpent_tail')).setScale(this.serpentScale('serpent_tail', S.drawPx.tail)).setVisible(false);
    }
    // 洞画在蛇身「贴地」的地方：蛇的图锚点在球心，球底在球心下面一个半径，所以蛇身的路从洞心往上抬这么多开始。
    // （原来路从洞心开始 = 球心在洞心，球底已经越过前洞沿 22 像素：横着出洞的体节一直有小半个球压在洞沿外面，
    //   怎么裁都不对——2026-11-29 Jacky：「球出土的时候……一个球体的下半部分看不见」）
    this.serpentLift = this.g.burrow.contact(this.serpentSegs[0].sprite);
    // 出场不直接冲向骑士：先绕整个场地一圈，再回来找他（rules/serpent.ts 的 lap）
    this.serpent = new Serpent(S, { x: hx, y: hy - this.serpentLift }, toK, { cx: WORLD.cx, cy: WORLD.cy, r: ARENA.radius - 60 }, true);
    this.serpentSink = { head: BURROW.rise.head.depth, segs: this.serpentSegs.map(() => BURROW.rise.seg.depth), tail: BURROW.rise.seg.depth };
    // 吼一声：场上的小怪全震死（Jacky：「其他的小怪就不再生成了，或者直接被 boss 打死就可以了」）
    this.g.feel.massKill('blast', this.g.bossClear(hx, hy));
    // 这一帧震死的小怪不放击杀声：破土那一声已经是最响的（音频会话 2026-11-27 提醒）
    this.g.frameKills.n = 0;
    this.g.frameKills.big = false;
    // 破土（2026-11-29 Jacky：「应该整个屏幕出现巨大的晃动」）：地面炸成一个洞、往外抛土块碎石，震到比平时的上限还高一档，整个世界顿几帧
    this.g.burrow.open(hx, hy);
    // 洞口上的箱子、油桶、残渣直接没了（被顶飞，混在抛出去的碎块里；不然悬在洞上，过一会儿还会在洞上刷新回来）。
    // 不走「打碎」那一套：油桶会炸、会在洞里留一片火（2026-11-29 实拍）。这一关立着的小件（蜡烛、火盆）也收掉
    const hole = this.g.burrow.hole!;
    // 范围按洞沿的石头算（比洞口大一圈）：站在洞沿上的也拿掉
    const clearX = hole.rx + BURROW.clear[0];
    const clearY = hole.ry + BURROW.clear[1];
    for (const p of [...this.g.breakProps.all]) {
      if (((p.x - hx) / clearX) ** 2 + ((p.y - hy) / clearY) ** 2 < 1) this.g.breakProps.remove(p);
    }
    this.g.level.holeOpened?.(hx, hy, clearX, clearY);
    this.serpentEmergeT = 0;
    this.serpentOut = this.serpentSegs.map(() => false);
    this.serpentHeadOut = false;
    this.g.feel.rumble(BURROW.shake.peak);
    this.g.feel.hitstop('burrow', true);
    this.g.feel.burst(hx, hy, 40, [0x5a4a3a, 0x8a7a5a, COLORS.toxic]);
    this.g.atmosphere.blow(hx, hy, 700, 1, 1.5);
    this.g.flash(120, 124, 255, 79);
    this.g.sfxOr('sfx_serpent_emerge', 'sfx_boss_intro');
    this.g.rumble.play('bossEmerge');
    this.g.musicDuck();
    this.g.announce('SLUDGE SERPENT', COLORS.toxic, 48);
    const music = AUDIO.has('music_boss_serpent') ? 'music_boss_serpent' : AUDIO.has('music_boss') ? 'music_boss' : null;
    if (music) {
      this.g.music.stop(MUSIC_FADE.toBoss);
      if (!this.g.music.start(music)) this.g.audio.playMusic(music);
    }
    this.g.events.emit('boss', this.serpentHead);
  }

  private updateSerpent(dt: number): void {
    const R = this.serpentRumble;
    if (R) {
      // 骑士现在跑多快（定洞口的时候要往前多放这一段）
      if (dt > 0) {
        const v = Math.hypot(this.g.kx - R.kx, this.g.ky - R.ky) / dt;
        if (v < 2000) R.speed += (v - R.speed) * Math.min(1, dt * 8);
      }
      R.kx = this.g.kx;
      R.ky = this.g.ky;
      if (!R.locked) {
        // 地面震：洞口先跟着骑士走（在骑士前方 holeDy），钻出来时在画面里……
        const hc = this.g.arena.clamp(this.g.kx + Math.cos(this.g.heading) * SERPENT.holeDy, this.g.ky + Math.sin(this.g.heading) * SERPENT.holeDy, 400);
        R.x = hc.x;
        R.y = hc.y;
        // ……最后 BURROW.lockSec 秒定下来：地面在那里裂开（裂纹不能在地上滑），往前多放骑士这段时间会跑的路
        if (R.t <= BURROW.lockSec) {
          const lp = lockHole(this.g.kx, this.g.ky, this.g.heading, R.speed, SERPENT.holeDy, Math.max(0, R.t));
          const lc = this.g.arena.clamp(lp.x, lp.y, 400);
          R.x = lc.x;
          R.y = lc.y;
          R.locked = true;
          this.g.burrow.lock(R.x, R.y, Math.max(0, R.t));
        }
      }
      R.t -= dt;
      // 整屏晃动：越来越强（原来是每 0.25 秒一下很小的，位移不到 2 像素，看不出来）
      this.g.feel.rumble(shakeFloor(-R.t, SERPENT.rumbleSec, BURROW.shake));
      R.dustT -= dt;
      if (R.dustT <= 0) {
        R.dustT = 0.25;
        const a = this.g.rng.range(0, Math.PI * 2);
        this.g.feel.burst(R.x + Math.cos(a) * 60, R.y + Math.sin(a) * 40, 5, [0x5a4a3a, 0x8a7a5a, 0x3a3028]);
      }
      if (R.t <= 0) {
        this.serpentRumble = null;
        this.emergeSerpent(R.x, R.y);
      }
      return;
    }
    const sp = this.serpent!;
    const head = this.serpentHead!;
    const P = SERPENT;
    // 破土后的整屏晃动：保持一阵再慢慢收
    this.serpentEmergeT += dt;
    this.g.feel.rumble(shakeFloor(this.serpentEmergeT, P.rumbleSec, BURROW.shake));
    for (const ev of sp.update(dt, this.g.kx, this.g.ky, () => this.g.rng.next())) {
      switch (ev.type) {
        case 'phase2':
          this.g.announce('THE SERPENT IS ENRAGED!', COLORS.danger, 40);
          this.g.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon');
          break;
        case 'final':
          head.invuln = false;
          this.g.announce('STRIKE THE HEAD!', COLORS.heat0, 40);
          this.g.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon');
          break;
        case 'aimLunge':
        case 'coil':
          this.g.sfxOr('sfx_serpent_hiss', 'sfx_boss_summon', { volume: 0.8 });
          break;
        case 'lunge':
          this.g.sfxOr('sfx_serpent_lunge', 'sfx_upshift');
          break;
        case 'spit':
          this.serpentMouthT = P.mouthHoldSec;
          this.g.sfxOr('sfx_serpent_spit', 'sfx_mortar_fire');
          for (const t of ev.targets) {
            this.g.hazards.push({ kind: 'spit', x: t.x, y: t.y, r: P.spit.radius, t: P.spit.flightSec, life: P.spit.flightSec, damage: P.spit.damage, ox: ev.from.x, oy: ev.from.y });
          }
          break;
        case 'pustuleWarn':
          this.g.sfxOr('sfx_serpent_pustule', 'sfx_heat_warning', { volume: 0.6 });
          break;
        case 'pustuleBurst': {
          const seg = this.serpentSegs[ev.seg];
          if (!seg?.active) break;
          if (Math.hypot(this.g.kx - ev.x, this.g.ky - ev.y) < P.pustule.radius + PLAYER.radius) this.g.damageKnight(P.pustule.damage);
          // 有喷酸的图就播图（VENOM_POOL.sprayId），没有照旧一圈绿环；都冒一团毒气（往外推开）
          // 喷酸的图锚点是落地那一圈的中心：鼓包那一节的球心往下一个 serpentLift 才是地面
          const sprayed = this.g.playOnce(VENOM_POOL.sprayId, ev.x, ev.y + this.serpentLift);
          if (!sprayed) this.g.addFx({ kind: 'ring', x: ev.x, y: ev.y, r: P.pustule.radius, life: 0.3, color: COLORS.toxic });
          this.g.feel.burst(ev.x, ev.y, sprayed ? 6 : 14, [COLORS.toxic, 0xc8ff9a, 0x3a8a1a]);
          const VG = VENOM_POOL.gas;
          this.g.atmosphere.fluid?.gas(ev.x, ev.y + this.serpentLift, P.pustule.radius * VG.pustuleRMul, VG.pustule, VG.pustuleSpeed);
          break;
        }
        default:
          break;
      }
    }
    // 蛇头：八个朝向（serpent_head 帧 = 朝向 × 2 + 张嘴；东起顺时针），扑咬、吐酸时张嘴；画在身体前面。冲出去时撞到伤害更高
    this.serpentMouthT = Math.max(0, this.serpentMouthT - dt);
    const open = sp.mode === 'aimLunge' || sp.mode === 'lunge' || sp.mode === 'aimSpit' || this.serpentMouthT > 0;
    const dir8 = (a: number): number => ((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8;
    head.x = sp.x;
    head.y = sp.y;
    head.entering = false;
    head.contact = sp.mode === 'lunge' ? P.lunge.damage : P.contactHead;
    head.sprite.setVisible(head.active).setFlipX(false);
    if (head.sprite.texture.key === 'serpent_head') head.sprite.setFrame(dir8(sp.heading) * 2 + (open ? 1 : 0));
    // 破土出场（2026-11-29 Jacky：蛇「完完全全从地里面硬生生一个一个闪现出来的，非常的假」）：蛇头、每一节都从洞沿后面升出来——
    // 刚出洞时沉在洞里，贴地的那一点走到洞沿外一点点就升到地面（rules/burrow.ts 的 sinkAt / cutLine）；往哪个方向出洞都一样
    const B = this.g.burrow;
    const rising = B.rising;
    const RS = BURROW.rise;
    const hole = B.hole;
    const lift = this.serpentLift;
    const SK = this.serpentSink;
    /** 这个部件现在还沉多深：按它贴地的那一点离洞心多远算，只减不增 */
    const sinkOf = (x: number, y: number, prev: number, R: { depth: number; reach: number }): number =>
      rising && hole ? Math.min(prev, sinkAt(holeDist(x, y + lift, hole), R)) : 0;
    /** 贴地的那一点还在洞口里面（排在前洞沿下面）；翻过洞沿就站到洞沿的石头前面 */
    const inPit = (x: number, y: number): boolean => !!hole && holeDist(x, y + lift, hole) < 1;
    let stillSunk = false;
    const headSink = (SK.head = sinkOf(head.x, head.y, SK.head, RS.head));
    head.sunk = headSink;
    if (headSink > 0) stillSunk = true;
    const headRows = B.rise(head.sprite, head.x, head.y, headSink, ysort(head.y) + 0.004, inPit(head.x, head.y));
    if (rising && !this.serpentHeadOut && headSink < RS.head.depth * 0.5) {
      this.serpentHeadOut = true;
      B.spray();
    }
    this.g.syncGlow(head);
    B.cropGlow(head.glow, headRows);
    // 身体、尾巴、空壳画在骑士下面（放大三倍后整条蛇老压在骑士身上，看不见自己在哪）；蛇头照常按前后排
    const underKnight = ysort(this.g.ky) - 0.002;
    // 出场（整条蛇从洞里游出来之前）全程无敌（2026-11-28 Jacky：「巨蛇Boss出现的动画应该是全程无敌的，玩家现在可以在巨蛇出现的地点攻击到它的全部体节」）
    const emerging = sp.mode === 'emerge';
    const ST = P.segStates;
    sp.segs.forEach((s, i) => {
      const wreck = this.serpentWrecks[i];
      if (wreck) {
        wreck.setVisible(!s.submerged).setPosition(snap(s.x), snap(s.y)).setDepth(Math.min(ysort(s.y), underKnight) - 0.0005);
        return;
      }
      const e = this.serpentSegs[i];
      if (!e || !e.active) return;
      e.x = s.x;
      e.y = s.y;
      e.entering = s.submerged;
      e.invuln = emerging;
      e.sprite.setVisible(!s.submerged).setFlipX(false);
      // 鼓包（快炸）> 半血 > 满血。有图换图；鼓包没图就一闪一闪发绿光、半血没图就压暗一点；挨打的白闪优先
      const pustule = s.warnT > 0;
      const half = e.hp <= e.maxHp * ST.half;
      const want = pustule ? 'serpent_seg_pustule' : half ? 'serpent_seg_half' : 'serpent_seg';
      const tex = this.g.textures.exists(want) ? want : 'serpent_seg';
      if (e.sprite.texture.key !== tex && this.g.textures.exists(tex)) e.sprite.setTexture(tex);
      if (e.flashT <= 0) {
        if (pustule && tex !== 'serpent_seg_pustule') {
          if (Math.floor(s.warnT * 12) % 2 === 0) e.sprite.setTintFill(0xc8ff9a);
          else e.sprite.clearTint();
        } else if (half && tex !== 'serpent_seg_half') e.sprite.setTint(ST.halfTint);
        else e.sprite.clearTint();
      }
      // 升出洞口：还在洞里的（没显示）不用管；刚露头的那一下洞口喷一把土
      const sink = rising && !s.submerged ? (SK.segs[i] = sinkOf(e.x, e.y, SK.segs[i] ?? RS.seg.depth, RS.seg)) : 0;
      e.sunk = sink;
      if (rising && (s.submerged || sink > 0)) stillSunk = true;
      const rows = B.rise(e.sprite, e.x, e.y, sink, Math.min(ysort(e.y), underKnight), inPit(e.x, e.y));
      if (rising && !s.submerged && !this.serpentOut[i]) {
        this.serpentOut[i] = true;
        B.spray();
      }
      this.g.syncGlow(e);
      B.cropGlow(e.glow, rows);
    });
    // 尾巴尖：跟在最后一节后面，朝着蛇游的方向（从尾巴指向最后一节）
    const tail = this.serpentTail;
    if (tail) {
      const d = sp.tailD();
      const p = sp.pointAt((d > 0 ? d : P.headGap * 0.5) + P.tailGap);
      const q = d > 0 ? sp.pointAt(d) : { x: sp.x, y: sp.y };
      tail.setVisible(!p.over && head.active);
      tail.setFrame(dir8(Math.atan2(q.y - p.y, q.x - p.x)));
      const tailSink = rising && !p.over ? (SK.tail = sinkOf(p.x, p.y, SK.tail, RS.seg)) : 0;
      if (rising && (p.over || tailSink > 0)) stillSunk = true;
      B.rise(tail, p.x, p.y, tailSink, Math.min(ysort(p.y), underKnight) - 0.0005, inPit(p.x, p.y));
    }
    // 整条蛇（连尾巴尖）都升到地面了：前洞沿落回地面，洞留在场上
    if (rising && !stillSunk) B.settle();
  }

  /**
   * 整条蛇脚下的影子（SERPENT.bodyShadow）：蛇头、每一节、打废的空壳、尾巴各一个扁圆，压在球底下，全画进一层、整层压暗一次。
   * 还沉在洞里的不画
   */
  private drawSerpentShadow(): void {
    const sg = this.serpentShadowG;
    sg.clear();
    const head = this.serpentHead;
    if (!this.serpent || !head) return;
    const K = SERPENT.bodyShadow;
    sg.fillStyle(0x000000, 1);
    const one = (sp: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image, x: number, y: number, r: number): void => {
      const w = r * 2 * K.widthMul;
      const h = w * K.hMul;
      sg.fillEllipse(snap(x), snap(feetY(sp, y) - h / 2 + K.peek), snap(w), snap(h));
    };
    if (head.active && head.sprite.visible && !((head.sunk ?? 0) > 0)) one(head.sprite, head.x, head.y, head.r);
    this.serpentSegs.forEach((e, i) => {
      const wreck = this.serpentWrecks[i];
      if (wreck) {
        if (wreck.visible) one(wreck, wreck.x, wreck.y, SERPENT.segR);
      } else if (e.active && e.sprite.visible && !((e.sunk ?? 0) > 0)) one(e.sprite, e.x, e.y, e.r);
    });
    const tail = this.serpentTail;
    if (tail && tail.visible && !(this.g.burrow.rising && this.serpentSink.tail > 0)) one(tail, tail.x, tail.y, K.tailR);
  }

  /** 巨蛇的一个部件死了：一节身体 → 断开补位、掉零件，返回 true（不走普通 BOSS 的死法）；蛇头 → 收拾干净，返回 false（照 BOSS 死法通关） */
  private serpentPartKilled(e: Enemy, dir: number): boolean {
    const i = this.serpentSegs.indexOf(e);
    if (i >= 0) {
      this.serpent!.killSeg(i);
      // 打废的空壳留在身上（有图用 serpent_seg_dead，没图把满血图压暗、半透明）
      const dead = this.g.textures.exists('serpent_seg_dead');
      const ST = SERPENT.segStates;
      const w = this.g.add.image(snap(e.x), snap(e.y), dead ? 'serpent_seg_dead' : 'serpent_seg');
      w.setOrigin(...originOf(w.texture.key)).setScale(dead ? this.serpentScale('serpent_seg_dead', SERPENT.drawPx.seg) : e.baseScale).setDepth(ysort(e.y));
      if (!dead) w.setTint(ST.deadTint).setAlpha(ST.deadAlpha);
      this.serpentWrecks[i] = w;
      this.g.feel.burst(e.x, e.y, 24, [0xffffff, COLORS.toxic, 0x5a4a3a, 0x8a5a30]);
      this.g.feel.death(e.x, e.y, dir, false);
      this.g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.6);
      this.g.addFx({ kind: 'ring', x: e.x, y: e.y, r: e.r * 2.2, life: 0.25, color: COLORS.toxic });
      this.g.sfxOr('sfx_serpent_seg_break', 'sfx_boss_down', { volume: 0.8 });
      for (let k = 0; k < 3; k++) this.g.dropOrb(e.x + this.g.rng.range(-20, 20), e.y + this.g.rng.range(-20, 20), k === 0 ? ORB_SPRITE.bigValue : 1);
      return true;
    }
    if (e === this.serpentHead) {
      this.g.sfxOr('sfx_serpent_death', 'sfx_boss_down');
      if (this.serpentTail) {
        this.g.feel.burst(this.serpentTail.x, this.serpentTail.y, 10, [0x5a4a3a, COLORS.toxic]);
        this.serpentTail.destroy();
      }
      // 空壳一个个崩掉
      for (const w of this.serpentWrecks) {
        if (!w) continue;
        this.g.feel.burst(w.x, w.y, 8, [0x5a4a3a, 0x3a3028, COLORS.toxic]);
        w.destroy();
      }
      this.serpentWrecks = [];
      this.serpent = null;
      this.serpentHead = null;
      this.serpentSegs = [];
      this.serpentTail = null;
    }
    return false;
  }

  /** 巨蛇部件的显示倍数：按 SERPENT.drawPx 画多大（美术像素）÷ 这张图一帧多宽，再乘像素倍数（3 倍重画的图到了 = 原尺寸） */
  private serpentScale(tex: string, drawPx: number): number {
    const tx = this.g.textures.get(tex);
    const names = tx.getFrameNames();
    const w = (names.length > 0 ? tx.get(names[0]) : tx.get()).width;
    return displayScale(this.g, tex) * (w > 0 ? drawPx / w : 1);
  }
}

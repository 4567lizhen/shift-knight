import Phaser from 'phaser';
import { WORLD } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import { TUTORIAL, WORKBENCH } from '../../data/tutorial';
import { TutorialPrompt, promptKind, type PromptKind } from './tutorialPrompt';
import { Village } from '../village';
import { hash } from '../../rules/pixelNoise';
import { VillageFx } from '../villageFx';
import { PIXEL, PROPS } from '../../data/pixel';
import { groundingRuns } from '../../rules/groundMarks';
import { snap, ysort } from '../lighting';
import { ART, displayScale, originOf } from '../assets';
import { type Enemy, type GameScene } from '../scenes/GameScene';
import { ARENA } from '../../data/balance';
import { CircleShape } from '../../rules/arenaShape';
import type { Level } from './level';

/**
 * 第零关：村庄新手教学关（2026-11-28 从 GameScene 拆出来。原来进村是把已经建好的地牢一样样藏起来再铺村庄，
 * 有没藏干净的就会串过来——Jacky：「训练馆和这个地下水道有很多就是互通的这个 bug」。现在村庄只建村庄自己的东西）。
 * 白天、没有暗处光照和雾、不刷怪，木头人和教学步骤都在这里。
 */
export class VillageMap implements Level {
  readonly arena = new CircleShape(WORLD.cx, WORLD.cy, ARENA.radius);
  readonly startX = WORLD.cx;
  /** 正中是改装台：骑士开局站在它北边、朝北（背对台子跑出去） */
  readonly startY = WORLD.cy + WORKBENCH.startDy;
  readonly propCount = 0;
  /** 不走正常的刷怪和 BOSS：木头人由教学步骤自己摆 */
  readonly ownSpawns = true;
  /**
   * 新手教学关（村庄，TUTORIAL）：现在第几步、这一步过了多久、完成后还要停多久；转向穿过了几个圈；打倒了几个木头人；
   * 要重新立起来的木头人；降档那一步要先升过档才算；过热那一步临时加的发热倍数（结束时还原）；
   * 木牌下面的宝石上次告诉 HUD 亮到第几颗（lastDone）；上一帧在几档（prevGear）；升档那一步做完以后降过档没有（downDone）
   */
  private tut: {
    step: number;
    pause: number;
    wp: number;
    kills: number;
    respawn: { x: number; y: number; t: number }[];
    savedHeatMul: number | null;
    practiceT: number;
    lastDone: number;
    prevGear: number;
    downDone: boolean;
  } | null = null;
  /** 骑士头顶的按键提示（TUTORIAL.head，2026-12-01） */
  private prompt: TutorialPrompt | null = null;
  /** 村庄场景（教学关）；进村时藏起来的地牢的东西（出村时再显示） */
  private village: Village | null = null;
  private villageFx: VillageFx | null = null;
  private tutGround: Phaser.GameObjects.Graphics | null = null;
  private tutFlags: Phaser.GameObjects.Graphics | null = null;
  /** 美术的地上标记（白粉圈 + 小旗杆）：每个目标一套，穿过的旗杆倒在地上、圈变淡 */
  private tutMarks = new Map<string, { ring: Phaser.GameObjects.Image; flag: Phaser.GameObjects.Sprite | null; fallen: boolean }>();
  /** 改装台（WORKBENCH）：地上的圈；开进圈弹过一次以后要先离开（armed = false），再开进来才会再弹 */
  private benchRing: Phaser.GameObjects.Graphics | null = null;
  private benchArmed = true;
  /** 开进过改装台没有（开过就不再画指向它的地上箭头，TUTORIAL.benchGuide） */
  private benchVisited = false;
  /** 目标头顶上下跳的箭头（TUTORIAL.targetArrow）：图到了用图，每个目标一张，按需加 */
  private targetArrows: Phaser.GameObjects.Image[] = [];
  /** 地上箭头箭杆中间的白粉工作台图案（TUTORIAL.benchGuide.chalk）；图到了、第一次画箭头时建 */
  private benchChalk: Phaser.GameObjects.Image | null = null;
  constructor(readonly g: GameScene) {}

  build(): void {
    this.village = new Village(this.g, WORLD.cx, WORLD.cy);
    this.villageFx = new VillageFx(this.g, WORLD.cx, WORLD.cy, this.village.innerR);
    this.ensureDummyTexture();
    this.placeWorkbench();
  }

  /** 改装台立在场地正中（美术图到了用美术图，没到前画一张占位的木台子） */
  private placeWorkbench(): void {
    const id = this.g.textures.exists(WORKBENCH.id) ? WORKBENCH.id : this.workbenchPlaceholder();
    const real = id === WORKBENCH.id;
    this.g.add.image(snap(WORLD.cx), snap(WORLD.cy), id)
      .setOrigin(...(real ? originOf(id) : [0.5, 1]))
      .setScale(real ? displayScale(this.g, id) : 1)
      .setDepth(ysort(WORLD.cy));
    this.benchRing = this.g.add.graphics().setDepth(-9.34);
    this.workbenchShadow(id, real);
  }

  /**
   * 台子的接地影子（2026-11-28 Jacky：「桌子的阴影也做一下」）：和地牢里箱子、油桶一样的落影 + 碎土（PROPS.grounding），
   * 按美术量的着地圈（manifest 的 ground）算；村里是白天、没有会动的灯，画一次就不动了。在台子下面、地上的圈上面
   */
  private workbenchShadow(id: string, real: boolean): void {
    const S = PIXEL.scale;
    const src = this.g.textures.get(id).getSourceImage();
    const w = real ? src.width : WORKBENCH.placeholder.w;
    const h = real ? src.height : WORKBENCH.placeholder.board;
    const gnd = real ? ART.get(id)?.ground : undefined;
    const foot = gnd ? { dx: gnd[0] - w / 2, dy: gnd[1] - h, rx: gnd[2], ry: gnd[3] } : undefined;
    const C = PROPS.grounding.colors;
    const g = this.g.add.graphics().setDepth(-9.33);
    const ox = snap(WORLD.cx);
    const oy = snap(WORLD.cy);
    for (const r of groundingRuns(w, 4100 * 7 + 4100 * 13, PROPS.grounding.look, foot)) {
      const c = C[r.tone];
      if (!c) continue;
      g.fillStyle(c[0], c[1]).fillRect(ox + r.x * S, oy + r.y * S, r.len * S, S);
    }
    this.benchArmed = true;
  }

  /** 没有美术图时的占位：木台面 + 四条腿 + 后面一块工具板（2 倍像素） */
  private workbenchPlaceholder(): string {
    const id = `${WORKBENCH.id}__placeholder`;
    if (this.g.textures.exists(id)) return id;
    const S = PIXEL.scale;
    const P = WORKBENCH.placeholder;
    const g = this.g.make.graphics({ x: 0, y: 0 }, false);
    const r = (x: number, y: number, w: number, h: number, c: number): void => {
      g.fillStyle(c, 1).fillRect(x * S, y * S, w * S, h * S);
    };
    const top = P.board - P.table;
    r(6, 0, P.w - 12, top + 4, 0x000000);
    r(7, 1, P.w - 14, top + 2, 0x6a4424);
    r(0, top, P.w, 10, 0x000000);
    r(1, top + 1, P.w - 2, 8, 0x8a5a30);
    r(1, top + 1, P.w - 2, 2, 0xb07a44);
    r(0, top + 9, P.w, P.board - top - 9, 0x000000);
    r(1, top + 10, P.w - 2, 4, 0x5a3a1e);
    r(2, top + 14, 5, P.board - top - 15, 0x4a2e18);
    r(P.w - 7, top + 14, 5, P.board - top - 15, 0x4a2e18);
    r(P.w - 12, top - 3, 8, 6, 0xc8913a);
    g.generateTexture(id, P.w * S, P.board * S);
    g.destroy();
    return id;
  }

  /**
   * 骑士头顶的按键提示：这一步该按什么、怎么按（转向、升档、降档；自动攻击和出口不画）。两步之间停顿时、开场、走进出口圈以后收起来
   */
  private updatePrompt(dt: number): void {
    const P = this.prompt;
    if (!P) return;
    const T = this.tut;
    const g = this.g;
    let kind: PromptKind | null = null;
    if (T && !g.intro && !g.parked && T.pause <= 0 && this.tutStep) kind = promptKind(this.tutStep.id, this.tutStep.key);
    const k = g.knight;
    P.update(dt, k.x, k.y - k.displayHeight * k.originY, kind, g.controls?.shift.holding ?? false, g.shiftHold);
  }

  /**
   * 改装台能不能用：教到最后一步（Start your adventure）才开（2026-12-01：玩家还没换过一次挡就撞进台子、弹出整个改装面板，
   * 一下子太多；Jacky 答应玩家把改装台放到教学最后）。之前台子立着、挡路，地上不画圈、开进去不弹
   */
  private benchOpen(): boolean {
    return !this.tut || this.tutStep?.id === 'exit';
  }

  /** 改装台上一帧开没开（刚开的那一刻骑士要是站在圈里，先离开再开进来才弹） */
  private benchWasOpen = false;

  /** 开进改装台的圈：游戏停住、弹改装面板；关掉时骑士转向背对台子，离开圈再开进来才会再弹 */
  private updateWorkbench(): void {
    const g = this.g;
    const W = WORKBENCH;
    const dx = g.kx - WORLD.cx;
    const dy = (g.ky - WORLD.cy) / W.squash;
    const d = Math.hypot(dx, dy);
    const open = this.benchOpen();
    if (open && !this.benchWasOpen) this.benchArmed = d > W.rearmR;
    this.benchWasOpen = open;
    if (!open) return;
    if (g.intro || g.parked || g.dying || !g.controls.enabled) return;
    if (!this.benchArmed) {
      if (d > W.rearmR) this.benchArmed = true;
      return;
    }
    if (d > W.ringR) return;
    this.benchArmed = false;
    this.benchVisited = true;
    g.openWorkbench(() => {
      g.heading = Math.atan2(g.ky - WORLD.cy, g.kx - WORLD.cx);
    });
  }

  /** 改装台的圈：深褐色的断续点（和教学目标的白粉圈区分开），一呼一吸 */
  private drawWorkbenchRing(): void {
    const gr = this.benchRing;
    if (!gr) return;
    gr.clear();
    if (this.g.intro || !this.benchOpen()) return;
    const W = WORKBENCH;
    const S = PIXEL.scale;
    const k = 0.5 + 0.5 * Math.sin(this.g.elapsed * Math.PI * 2 * W.ring.breatheHz);
    gr.fillStyle(W.ring.color, W.ring.alpha[0] + (W.ring.alpha[1] - W.ring.alpha[0]) * k);
    const r = W.ringR;
    // 一段段短划（每段 3 格长、空 1 段），沿着椭圆走
    const n = Math.round((r * Math.PI * 2) / (S * 2));
    for (let i = 0; i < n; i++) {
      if (i % 5 >= 3) continue;
      const a = (i / n) * Math.PI * 2;
      gr.fillRect(snap(WORLD.cx + Math.cos(a) * r), snap(WORLD.cy + Math.sin(a) * r * W.squash), S * 2, S * 2);
    }
  }

  /** 开场（骑士站起来）时开始教学 */
  begin(): void {
    this.startTutorial();
  }

  update(dt: number, realDt: number): void {
    if (this.tut && !this.g.intro) this.updateTutorial(dt);
    this.updatePrompt(dt);
    this.updateWorkbench();
    this.villageFx?.update(realDt);
  }

  render(): void {}

  /** 地上的目标圈、旗子、指路箭头 */
  drawFx(g: Phaser.GameObjects.Graphics): void {
    this.drawTutorial(g);
    this.drawTargetArrows(g);
    this.drawWorkbenchRing();
  }

  lights(): void {}

  cameraLift(): number {
    return 0;
  }

  propSpot(): null {
    return null;
  }

  blocked(): boolean {
    return false;
  }

  /** 练武场的栅栏（北门那条路能出去） */
  confine(x: number, y: number, r: number): { x: number; y: number } {
    // 北门：教学走到最后一步（Start your adventure）才打开，之前当栅栏（和改装台同一个时机，见 benchOpen）
    const p = this.village ? this.village.confine(x, y, r, this.benchOpen()) : { x, y };
    // 改装台本身挡路：脚底一个椭圆，推到椭圆边上
    const S = WORKBENCH.solid;
    const cy = WORLD.cy + S.dy;
    const ex = p.x - WORLD.cx;
    const ey = p.y - cy;
    const ax = S.rx + r;
    const ay = S.ry + r * 0.5;
    const q = (ex / ax) ** 2 + (ey / ay) ** 2;
    if (q >= 1) return p;
    if (q < 1e-6) return { x: WORLD.cx + ax, y: cy };
    const k = 1 / Math.sqrt(q);
    return { x: WORLD.cx + ex * k, y: cy + ey * k };
  }

  /**
   * 木头人倒了：教学计数。木头人一律不掉零件（经验）：2026-12-01 Jacky「新手教学的怪物不应该会掉落任何经验值」
   * （原来只有教完以后自由练习刷的不掉）。返回 true = 不掉零件
   */
  onEnemyKilled(e: Enemy): boolean {
    if (e.kind !== 'dummy') return false;
    this.tutorialDummyDown(e);
    return true;
  }

  /** 过热：教学关以前有「过热一次」那一步（2026-11-28 去掉了），步骤表里没有就什么都不做 */
  onOverheat(): void {
    if (this.tut) this.tutorialOverheat();
  }

  /** 木头人的图：美术的到了用美术的；没到前画一个（木桩 + 横木 + 草袋头），2 倍像素 */
  private ensureDummyTexture(): void {
    const id = 'enemy_px_dummy';
    if (this.g.textures.exists(id)) return;
    const S = PIXEL.scale;
    const g = this.g.make.graphics({ x: 0, y: 0 }, false);
    const r = (x: number, y: number, w: number, h: number, c: number): void => {
      g.fillStyle(c, 1).fillRect(x * S, y * S, w * S, h * S);
    };
    // 底下的木桩（插在地上）、身子是捆起来的草袋、两只横木胳膊、头是倒扣的铁桶（照村庄样图）
    r(9, 26, 4, 8, 0x3a2414);
    r(10, 26, 1, 8, 0x6a4424);
    r(6, 33, 10, 1, 0x2a1a10);
    // 胳膊
    r(0, 16, 22, 3, 0x3a2414);
    r(0, 16, 22, 1, 0x8a5a30);
    r(0, 15, 2, 5, 0x3a2414);
    r(20, 15, 2, 5, 0x3a2414);
    // 草袋：暗边、亮面、两道麻绳、底下漏出来的草
    r(5, 12, 12, 15, 0x5a4428);
    r(6, 12, 10, 14, 0xb08a52);
    r(6, 12, 4, 14, 0xc8a468);
    r(5, 17, 12, 1, 0x6a4a24);
    r(5, 23, 12, 1, 0x6a4a24);
    r(6, 27, 1, 2, 0xd8b45a);
    r(9, 27, 1, 3, 0xe8c870);
    r(14, 27, 1, 2, 0xd8b45a);
    // 铁桶头：暗边、灰面、亮的一道、桶箍、提手
    r(5, 2, 12, 11, 0x2a2a30);
    r(6, 3, 10, 9, 0x8a909a);
    r(6, 3, 3, 9, 0xb8bec8);
    r(6, 6, 10, 1, 0x5a6068);
    r(6, 10, 10, 1, 0x5a6068);
    r(4, 1, 14, 2, 0x3a3a42);
    r(10, 0, 2, 1, 0x5a6068);
    g.generateTexture(id, 22 * S, 34 * S);
    g.destroy();
  }
  private startTutorial(): void {
    this.ensureDummyTexture();
    this.tut = { step: 0, pause: 0, wp: 0, kills: 0, respawn: [], savedHeatMul: null, practiceT: 0, lastDone: 0, prevGear: this.g.drive.gear, downDone: false };
    this.prompt ??= new TutorialPrompt(this.g);
    this.enterTutorialStep();
  }
  private get tutStep(): (typeof TUTORIAL.steps)[number] | null {
    return this.tut ? TUTORIAL.steps[this.tut.step] ?? null : null;
  }
  /** 进入一步：摆这一步要用的木头人、告诉 HUD 画哪个键帽 */
  private enterTutorialStep(): void {
    const T = this.tut!;
    const st = this.tutStep;
    if (!st) return;
    const cx = WORLD.cx;
    const cy = WORLD.cy;
    if (st.id === 'attack') {
      for (const [dx, dy] of TUTORIAL.dummies) this.g.spawnEnemy('dummy', false, cx + dx, cy + dy);
    } else if (st.id === 'overheat') {
      const C = TUTORIAL.cluster;
      for (let i = 0; i < C.ring; i++) {
        const a = (i / C.ring) * Math.PI * 2;
        this.g.spawnEnemy('dummy', false, cx + C.center[0] + Math.cos(a) * C.ringR, cy + C.center[1] + Math.sin(a) * C.ringR);
      }
      T.savedHeatMul = this.g.stats.heatMul;
      this.g.stats.heatMul *= C.heatMul;
    }
    T.lastDone = this.tutProgress().count;
    // 晚一点发：第一步时 HUD 刚建，发早了收不到（宝石按发的那一刻的进度）
    this.g.time.delayedCall(300, () => {
      if (this.tutStep === st) this.g.events.emit('tutorial', { ...st, ...this.tutProgress() });
    });
  }

  /**
   * 这一步的进度（木牌下面那排宝石，2026-12-01）：要做几件事、做了几件。转向 = 穿过几面旗；攻击 = 打倒几个木头人。
   * 别的步骤只有一件事（升档、降档各一次），total = 0 不画
   */
  private tutProgress(): { count: number; total: number } {
    const T = this.tut;
    const st = this.tutStep;
    if (!T || !st) return { count: 0, total: 0 };
    switch (st.id) {
      case 'steer':
        return { count: T.wp, total: TUTORIAL.waypoints.length };
      case 'attack':
        return { count: Math.min(T.kills, TUTORIAL.attackNeed), total: TUTORIAL.attackNeed };
      default:
        return { count: 0, total: 0 };
    }
  }
  /** 这一步的目标点（地上画圈、屏幕边上画箭头）；没有返回 null */
  private tutorialTarget(): { x: number; y: number; r: number } | null {
    const st = this.tutStep;
    if (!st || !this.tut) return null;
    const cx = WORLD.cx;
    const cy = WORLD.cy;
    if (st.id === 'steer') {
      const w = TUTORIAL.waypoints[Math.min(this.tut.wp, TUTORIAL.waypoints.length - 1)];
      return { x: cx + w[0], y: cy + w[1], r: TUTORIAL.waypointR };
    }
    if (st.id === 'attack') {
      const d = TUTORIAL.dummies;
      return { x: cx + d.reduce((n, p) => n + p[0], 0) / d.length, y: cy + d.reduce((n, p) => n + p[1], 0) / d.length, r: 200 };
    }
    if (st.id === 'overheat') return { x: cx + TUTORIAL.cluster.center[0], y: cy + TUTORIAL.cluster.center[1], r: TUTORIAL.cluster.ringR + 40 };
    if (st.id === 'exit') return { x: cx, y: cy + TUTORIAL.exitY, r: TUTORIAL.exitR };
    return null;
  }
  private updateTutorial(dt: number): void {
    const T = this.tut!;
    // 降过一次档：升档那一步做完以后（两步之间的停顿里按的也算）或降档那一步里
    const gear = this.g.drive.gear;
    const sid = this.tutStep?.id;
    if (gear < T.prevGear && (sid === 'downshift' || (sid === 'upshift' && T.pause > 0))) T.downDone = true;
    T.prevGear = gear;
    // 打倒的木头人过一会儿在原地重新立起来（只在「自动攻击」那一步）
    for (let i = T.respawn.length - 1; i >= 0; i--) {
      const r = T.respawn[i];
      r.t -= dt;
      if (r.t <= 0) {
        T.respawn.splice(i, 1);
        if (this.tutStep?.id === 'attack') {
          this.g.deaths.clearNear(r.x, r.y, 40);
          this.g.spawnEnemy('dummy', false, r.x, r.y);
        }
      }
    }
    if (T.pause > 0) {
      T.pause -= dt;
      if (T.pause <= 0) {
        T.step++;
        if (!this.tutStep) {
          this.finishTutorial();
          return;
        }
        this.enterTutorialStep();
      }
      return;
    }
    const st = this.tutStep;
    if (!st) return;
    if (st.id === 'exit') this.updatePractice(dt);
    let done = false;
    const tgt = this.tutorialTarget();
    const at = tgt ? Math.hypot(this.g.kx - tgt.x, this.g.ky - tgt.y) <= tgt.r : false;
    if (st.id === 'steer' && at) {
      T.wp++;
      this.g.feel.sparkle(this.g.kx, this.g.ky - 20, 10, [0xffffff, 0xffe6a0]);
      this.g.sfxOr('sfx_tut_flag', 'sfx_ui_move', { volume: 0.8 });
      done = T.wp >= TUTORIAL.waypoints.length;
    } else if (st.id === 'attack') done = T.kills >= TUTORIAL.attackNeed;
    else if (st.id === 'upshift') done = this.g.drive.gear >= TUTORIAL.upGear;
    else if (st.id === 'downshift') done = T.downDone;
    else if (st.id === 'exit' && at) {
      // 走进出口圈：人当场定住（不再往北门外跑），等这一步收尾后回关卡选择
      done = true;
      this.g.parked = true;
      this.g.controls.enabled = false;
    }
    const p = this.tutProgress();
    if (p.count !== T.lastDone) {
      T.lastDone = p.count;
      this.g.events.emit('tutorial-progress', p.count);
    }
    if (done) this.completeTutorialStep();
  }
  /** 教完以后的自由练习：练武场里随机位置不停补木头人，场上最多 TUTORIAL.practice.max 个 */
  private updatePractice(dt: number): void {
    const T = this.tut!;
    const P = TUTORIAL.practice;
    T.practiceT -= dt;
    if (T.practiceT > 0) return;
    T.practiceT = P.everySec;
    const dummies = this.g.active.filter((e) => e.active && e.kind === 'dummy');
    if (dummies.length >= P.max) return;
    const R = (this.village?.innerR ?? 1000) * P.yardFrac;
    for (let i = 0; i < P.tries; i++) {
      const a = this.g.rng.next() * Math.PI * 2;
      const d = Math.sqrt(this.g.rng.next()) * R;
      const x = WORLD.cx + Math.cos(a) * d;
      const y = WORLD.cy + Math.sin(a) * d;
      if (Math.hypot(x - this.g.kx, y - this.g.ky) < P.awayFromKnight) continue;
      // 不刷在改装台上、圈里
      if (Math.hypot(x - WORLD.cx, (y - WORLD.cy) / WORKBENCH.squash) < WORKBENCH.rearmR) continue;
      if (dummies.some((e) => Math.hypot(e.x - x, e.y - y) < P.gap)) continue;
      this.g.deaths.clearNear(x, y, 40);
      this.g.spawnEnemy('dummy', false, x, y);
      return;
    }
  }
  private completeTutorialStep(): void {
    const T = this.tut!;
    if (T.pause > 0) return;
    T.pause = TUTORIAL.stepPause;
    if (T.savedHeatMul !== null) {
      this.g.stats.heatMul = T.savedHeatMul;
      T.savedHeatMul = null;
    }
    // 这一步摆的木头人收掉
    for (const e of this.g.active) {
      if (e.active && e.kind === 'dummy') {
        e.active = false;
        e.sprite.setVisible(false).setActive(false);
      }
    }
    T.respawn.length = 0;
    const c = this.g.corePos();
    this.g.feel.sparkle(c.x, c.y, 16, [0xffffff, COLORS.heat0, 0xffe6a0]);
    this.g.sfxOr('sfx_tut_step', 'sfx_ui_confirm');
    this.g.events.emit('tutorial', { done: true });
  }
  private tutorialDummyDown(e: Enemy): void {
    const T = this.tut;
    if (!T) return;
    if (this.tutStep?.id === 'attack') {
      T.kills++;
      T.respawn.push({ x: e.x, y: e.y, t: TUTORIAL.respawnSec });
    }
  }
  /** 过热那一步：在木头人那一圈附近炸了就算会了 */
  private tutorialOverheat(): void {
    if (this.tutStep?.id !== 'overheat') return;
    const C = TUTORIAL.cluster;
    if (Math.hypot(this.g.kx - (WORLD.cx + C.center[0]), this.g.ky - (WORLD.cy + C.center[1])) <= C.near) {
      this.g.time.delayedCall(600, () => this.completeTutorialStep());
    }
  }
  /** 练完：记下来（下次 START 不再进教学关），人定在出口圈里，回关卡选择（2026-11-28 Jacky） */
  private finishTutorial(): void {
    this.tut = null;
    try {
      localStorage.setItem(TUTORIAL.storageKey, '1');
    } catch {
      // 浏览器不让存就算了，下次再练一遍
    }
    this.g.events.emit('tutorial', null);
    this.g.announce('READY!', COLORS.heat0, 48);
    this.g.sfxOr('sfx_tut_done', 'sfx_stage_clear');
    this.g.time.delayedCall(1200, () => this.g.leaveToLevels());
  }
  private clearTutMarks(): void {
    for (const m of this.tutMarks.values()) {
      m.ring.destroy();
      m.flag?.destroy();
    }
    this.tutMarks.clear();
  }
  /**
   * 用美术的标记画一个目标：白粉圈（ringAlpha）+ 圈正中的小旗杆（lit 红 / dim 暗红 / null 不插旗）。
   * fall = 骑士刚穿过：旗杆播倒下的 4 帧（骑士从右往左穿过就翻过来），停在平躺那一帧
   */
  private tutMark(key: string, x: number, y: number, exit: boolean, ringAlpha: number, flag: 'lit' | 'dim' | null, fall = false): void {
    let m = this.tutMarks.get(key);
    const ringId = exit ? 'village_px_tut_chalk_ring_exit' : 'village_px_tut_chalk_ring';
    if (!m) {
      const ring = this.g.add.image(snap(x), snap(y), ringId).setOrigin(...originOf(ringId)).setScale(displayScale(this.g, ringId)).setDepth(-9.35);
      m = { ring, flag: null, fallen: false };
      this.tutMarks.set(key, m);
    }
    m.ring.setVisible(true).setAlpha(ringAlpha);
    if (!flag) {
      m.flag?.setVisible(false);
      return;
    }
    const id = flag === 'lit' ? 'village_px_tut_flag' : 'village_px_tut_flag_dim';
    if (!m.flag) {
      m.flag = this.g.add.sprite(snap(x), snap(y), id).setOrigin(...originOf(id)).setScale(displayScale(this.g, id)).setDepth(ysort(y));
      if (this.g.anims.exists(`${id}:loop`)) m.flag.play({ key: `${id}:loop`, startFrame: Math.floor(hash(x, y, 3) * 6) });
    }
    m.flag.setVisible(true);
    if (fall) {
      if (!m.fallen) {
        m.fallen = true;
        const fid = `${m.flag.texture.key}_fall`;
        if (this.g.anims.exists(`${fid}:loop`)) m.flag.setFlipX(Math.cos(this.g.heading) < 0).play({ key: `${fid}:loop`, repeat: 0 });
      }
      return;
    }
    // 后面的旗变成现在要去的：换红旗（接着飘，不从头）
    // 帧的 index 从 1 数，startFrame 从 0 数：减 1（原来直接传 index，暗旗正好停在最后一帧时越界，Phaser 报错、整个游戏停住）
    if (m.flag.texture.key !== id && this.g.anims.exists(`${id}:loop`)) m.flag.play({ key: `${id}:loop`, startFrame: Math.max(0, (m.flag.anims.currentFrame?.index ?? 1) - 1) });
  }
  /**
   * 目标头顶上下跳的箭头（TUTORIAL.targetArrow）：转向那一步在现在要去的红旗上方，攻击那一步在每个还站着的稻草人头上；
   * 两步之间停顿时、开场时不画。图没到时在 g 上画占位
   */
  private drawTargetArrows(g: Phaser.GameObjects.Graphics): void {
    for (const a of this.targetArrows) a.setVisible(false);
    const T = this.tut;
    const st = this.tutStep;
    if (!T || !st || T.pause > 0 || this.g.intro) return;
    const A = TUTORIAL.targetArrow;
    const spots: { x: number; top: number }[] = [];
    if (st.id === 'steer') {
      const w = TUTORIAL.waypoints[T.wp];
      if (w) {
        const x = WORLD.cx + w[0];
        const y = WORLD.cy + w[1];
        const f = this.tutMarks.get(`wp${T.wp}`)?.flag;
        spots.push({ x, top: f ? this.visibleTop(f) : y - 44 });
      }
    } else if (st.id === 'attack') {
      for (const e of this.g.active) {
        if (!e.active || e.kind !== 'dummy') continue;
        const sp = e.sprite;
        spots.push({ x: e.x, top: this.visibleTop(sp) });
      }
    }
    if (!spots.length) return;
    const S = PIXEL.scale;
    const bob = Math.round(Math.sin(this.g.elapsed * Math.PI * 2 * A.bobHz) * A.bob) * S;
    const art = this.g.textures.exists(A.id);
    spots.forEach((p, i) => {
      const x = snap(p.x);
      const tip = snap(p.top - A.gap) + bob;
      if (!art) {
        this.placeholderArrow(g, x, tip);
        return;
      }
      let im = this.targetArrows[i];
      if (!im) {
        im = this.g.add.image(0, 0, A.id).setOrigin(...originOf(A.id)).setScale(displayScale(this.g, A.id)).setDepth(TUTORIAL.head.depth);
        this.targetArrows[i] = im;
      }
      im.setVisible(true).setPosition(x, tip);
    });
  }

  /** 每张贴图每一帧最上面一行实心像素在第几行（美术像素）：量一次存起来 */
  private readonly topRows = new Map<string, number>();

  /**
   * 贴图看得见的顶边（世界坐标）：贴图框的顶边往下挪掉上面的空行。稻草人一帧 80×80、上面空 24 行，红旗 48×58、上面空 7 行，
   * 按框顶放的话箭头会飘得比头顶高几十像素（2026-12-01 美术会话发现）
   */
  private visibleTop(sp: Phaser.GameObjects.Sprite): number {
    const f = sp.frame;
    const key = `${sp.texture.key}#${f.name}`;
    let row = this.topRows.get(key);
    if (row === undefined) {
      row = 0;
      const tm = this.g.textures;
      scan: for (let y = 0; y < f.height; y++) {
        for (let x = 0; x < f.width; x++) {
          if ((tm.getPixelAlpha(x, y, sp.texture.key, f.name) ?? 0) > 0) {
            row = y;
            break scan;
          }
        }
      }
      this.topRows.set(key, row);
    }
    return sp.y - sp.displayHeight * sp.originY + row * Math.abs(sp.scaleY);
  }

  /** 占位的朝下箭头：箭尖在 (x, tip)，奶白 + 一圈黑边，整格像素（美术的 ui_tut_target_arrow 到了就不画） */
  private placeholderArrow(g: Phaser.GameObjects.Graphics, x: number, tip: number): void {
    const S = PIXEL.scale;
    // 从箭尖往上数第几行、这一行的半宽（美术像素）：箭头 7 行越来越宽（最宽 13），箭杆 5 行宽 5
    const rows: [number, number][] = [];
    for (let k = 0; k < 7; k++) rows.push([k, k]);
    for (let k = 7; k < 12; k++) rows.push([k, 2]);
    g.fillStyle(0x000000, 1);
    for (const [k, h] of rows) g.fillRect(x - (h + 1) * S, tip - (k + 2) * S, (2 * h + 3) * S, 3 * S);
    g.fillStyle(TUTORIAL.marker.color, 1);
    for (const [k, h] of rows) g.fillRect(x - h * S, tip - (k + 1) * S, (2 * h + 1) * S, S);
  }

  /**
   * 教完以后地上一个白粉箭头，从骑士脚边指向场地正中的改装台（TUTORIAL.benchGuide）：杆子 + 三角头，贴地压扁，
   * 一格格的白粉点（随机缺几个，像手画的），和地上的目标圈一样一闪一闪。离台子很近了就不画
   */
  private drawBenchGuide(gr: Phaser.GameObjects.Graphics): void {
    const B = TUTORIAL.benchGuide;
    const S = PIXEL.scale;
    const kx = this.g.kx;
    const ky = this.g.ky;
    // 在「没压扁的地面」上算方向（地上的圈都是竖着压成 squash）
    const dx = WORLD.cx - kx;
    const dy = (WORLD.cy - ky) / B.squash;
    if (Math.hypot(dx, dy) < B.hideR) return;
    const a = Math.atan2(dy, dx);
    const ux = Math.cos(a);
    const uy = Math.sin(a);
    const on = Math.floor(this.g.elapsed * TUTORIAL.marker.blinkHz) % 2 === 0;
    gr.fillStyle(TUTORIAL.marker.chalk, on ? B.alpha[1] : B.alpha[0]);
    const seen = new Set<string>();
    const put = (along: number, across: number, i: number, j: number): void => {
      if (hash(i, j, 11) < 0.12) return;
      const x = snap(kx + ux * along - uy * across);
      const y = snap(ky + (uy * along + ux * across) * B.squash);
      const k = `${x},${y}`;
      if (seen.has(k)) return;
      seen.add(k);
      gr.fillRect(x, y, S, S);
    };
    const neck = B.dist + B.len - B.headLen;
    // 箭杆中间断开一段放工作台图案：断口中心在箭尾到箭颈正中，长度 = 图案在箭头方向上占多长 + 前后各 gapPad
    const C = B.chalk;
    if (!this.benchChalk && this.g.textures.exists(C.id)) {
      this.benchChalk = this.g.add.image(0, 0, C.id).setOrigin(0.5, 0.5).setScale(displayScale(this.g, C.id)).setDepth(-9.35);
    }
    const pic = this.benchChalk;
    const picW = pic ? pic.displayWidth : C.placeholder[0] * S;
    const picH = pic ? pic.displayHeight : C.placeholder[1] * S;
    const mid = (B.dist + neck) / 2;
    // 箭杆在屏幕上的方向（地面压扁过）；图案（正着放的方框）沿这个方向的半长，换回箭杆的长度单位
    const L = Math.hypot(ux, uy * B.squash);
    const half = ((picW / 2) * Math.abs(ux) + (picH / 2) * Math.abs(uy * B.squash) + C.gapPad * L) / (L * L);
    for (let al = B.dist, i = 0; al < neck; al += S, i++) {
      if (Math.abs(al - mid) < half) continue;
      for (let ac = -B.shaft, j = 0; ac <= B.shaft; ac += S, j++) put(al, ac, i, j);
    }
    for (let al = neck, i = 100; al <= B.dist + B.len; al += S, i++) {
      const w = B.headW * (1 - (al - neck) / B.headLen);
      for (let ac = -w, j = 0; ac <= w; ac += S, j++) put(al, ac, i, j);
    }
    // 断口里的图案：正着放（不跟箭头转）、贴地，和箭头同一档一闪一闪
    const cx = snap(kx + ux * mid);
    const cy = snap(ky + uy * mid * B.squash);
    const alpha = on ? B.alpha[1] : B.alpha[0];
    if (pic) {
      pic.setVisible(true).setPosition(cx, cy).setAlpha(alpha);
      return;
    }
    // 图没到：一个同样大小的白粉方框占位
    const x0 = snap(cx - picW / 2);
    const y0 = snap(cy - picH / 2);
    for (let x = 0, i = 0; x < picW; x += S, i++) {
      for (const y of [0, picH - S]) if (hash(i, y, 13) >= 0.12) gr.fillRect(x0 + x, y0 + y, S, S);
    }
    for (let y = S, j = 0; y < picH - S; y += S, j++) {
      for (const x of [0, picW - S]) if (hash(x, j, 17) >= 0.12) gr.fillRect(x0 + x, y0 + y, S, S);
    }
  }

  /**
   * 教学关的地上标记：目标用白灰画在泥地上的一圈（抖点断续，像手画的）；转向那几个圈各插一根小旗杆（三角旗按列一格格飘），
   * 现在要去的那根亮、后面的暗；目标在屏幕外时，骑士身边一个指路的三角
   */
  private drawTutorial(g: Phaser.GameObjects.Graphics): void {
    if (!this.tutGround) this.tutGround = this.g.add.graphics().setDepth(-9.35);
    if (!this.tutFlags) this.tutFlags = this.g.add.graphics().setDepth(5);
    const gr = this.tutGround;
    const fl = this.tutFlags;
    gr.clear();
    fl.clear();
    this.benchChalk?.setVisible(false);
    if (!this.tut || this.g.intro) {
      if (this.tutMarks.size) this.clearTutMarks();
      return;
    }
    const markArt = this.g.textures.exists('village_px_tut_chalk_ring') && this.g.textures.exists('village_px_tut_flag');
    for (const m of this.tutMarks.values()) {
      m.ring.setVisible(false);
      m.flag?.setVisible(false);
    }
    const S = PIXEL.scale;
    const M = TUTORIAL.marker;
    const st = this.tutStep;
    const tgt = this.tutorialTarget();
    const chalk = (x: number, y: number, r: number, alpha: number): void => {
      const n = Math.round((r * Math.PI * 2) / (S * 2));
      gr.fillStyle(M.chalk, alpha);
      for (let i = 0; i < n; i++) {
        if (hash(i, 1, 7) < 0.18) continue;
        const a = (i / n) * Math.PI * 2;
        const w = hash(i, 2, 7) < 0.5 ? 2 : 1;
        gr.fillRect(snap(x + Math.cos(a) * r), snap(y + Math.sin(a) * r * 0.8), S * w, S);
      }
    };
    const flag = (x: number, y: number, lit: boolean): void => {
      const px = snap(x);
      const py = snap(y);
      // 地上一点影子、杆子、三角旗（每一列按风错开一格）
      fl.fillStyle(0x000000, 0.2).fillRect(px - S * 2, py, S * 6, S);
      fl.fillStyle(0x3a2414, 1).fillRect(px, py - S * 22, S, S * 22);
      fl.fillStyle(0x8a5a30, 1).fillRect(px, py - S * 22, S, S);
      const col = lit ? M.flag : M.flagDim;
      for (let c = 0; c < 10; c++) {
        const wave = Math.round(Math.sin(this.g.elapsed * 6 - c * 0.7) * (c / 10) * 1.5);
        const hgt = Math.max(1, 6 - Math.floor(c * 0.6));
        fl.fillStyle(col, 1).fillRect(px + S * (1 + c), py - S * 21 + wave * S, S, hgt * S);
        if (c === 0) fl.fillStyle(0xffffff, 0.6).fillRect(px + S, py - S * 21 + wave * S, S, S);
      }
    };
    if (markArt && st?.id === 'steer') {
      // 美术的标记：现在要去的红旗 + 实的白粉圈，后面的暗红旗 + 淡圈，穿过的倒在地上、圈更淡
      TUTORIAL.waypoints.forEach((w, i) => {
        const x = WORLD.cx + w[0];
        const y = WORLD.cy + w[1];
        const wp = this.tut!.wp;
        if (i < wp) this.tutMark(`wp${i}`, x, y, false, 0.4, 'lit', true);
        else this.tutMark(`wp${i}`, x, y, false, i === wp ? 0.95 : 0.45, i === wp ? 'lit' : 'dim');
      });
    } else if (markArt && st?.id === 'exit' && tgt && this.tut.pause <= 0) {
      this.tutMark('exit', tgt.x, tgt.y, true, Math.floor(this.g.elapsed * M.blinkHz * 2) % 2 === 0 ? 0.95 : 0.6, 'lit');
    } else if (st?.id === 'steer') {
      TUTORIAL.waypoints.forEach((w, i) => {
        if (i < this.tut!.wp) return;
        const x = WORLD.cx + w[0];
        const y = WORLD.cy + w[1];
        chalk(x, y, TUTORIAL.waypointR, i === this.tut!.wp ? 0.95 : 0.4);
        flag(x, y, i === this.tut!.wp);
      });
    } else if (tgt && this.tut.pause <= 0) {
      chalk(tgt.x, tgt.y, tgt.r, Math.floor(this.g.elapsed * M.blinkHz * 2) % 2 === 0 ? 0.95 : 0.6);
      if (st?.id === 'exit') flag(tgt.x - 70, tgt.y, true);
    }
    if (st?.id === 'exit' && this.tut.pause <= 0 && !this.benchVisited && !this.g.parked) this.drawBenchGuide(gr);
    if (!tgt || this.tut.pause > 0) return;
    const v = this.g.cameras.main.worldView;
    if (!v.contains(tgt.x, tgt.y)) {
      // 指路箭头：骑士身边一个实心三角，尖朝目标
      const on = Math.floor(this.g.elapsed * M.blinkHz * 2) % 2 === 0;
      const a = Math.atan2(tgt.y - this.g.ky, tgt.x - this.g.kx);
      const d = 80;
      g.fillStyle(M.color, on ? 1 : 0.6);
      for (let i = 0; i < 10; i++) {
        const k = d + i * S;
        const w = 9 - i;
        for (let j = -w; j <= w; j++) {
          const px = this.g.kx + Math.cos(a) * k - Math.sin(a) * j * S;
          const py = this.g.ky - 30 + Math.sin(a) * k + Math.cos(a) * j * S;
          g.fillRect(snap(px), snap(py), S, S);
        }
      }
    }
  }
}

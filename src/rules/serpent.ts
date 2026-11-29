import { steer, wrapAngle } from './geometry';

/**
 * 第一关 BOSS「污泥巨蛇」SLUDGE SERPENT 的规则（2026-11-27 Jacky：「一直盘踞在这个山洞中的蛇，它通过下水道中的这个辐射变异了之后，成为了第一关的 BOSS……
 * 这个蛇的身体做成一节一节的，然后这个骑士通过打爆这个蛇的每一节身体，然后来减少这个蛇的血量」）。数值在 src/data/balance.ts 的 SERPENT。
 *
 * 身体：蛇头往前游，每走一段在地上记一个点（Trail，面包屑），每一节都放在「沿着蛇头走过的路往回量 headGap + 第几节 × spacing」的地方——
 * 这是 Terraria 蠕虫类 BOSS、挺进地牢 Ammoconda 一类的通用做法，身体会跟着头扭、会绕圈，比整条一块挪像蛇。
 * 打爆一节：那一节变成打废的空壳留在原位（2026-11-28 Jacky 要「被打废之后的零血」那种样子），后面的不补位；
 * 剩一半变狂暴（phase2），一节不剩只剩蛇头拖着一串空壳（final，蛇头这时才能被打）。
 * 还没游出洞的那几节（路还不够长）算「在地底」：不显示、打不到、碰不到。
 *
 * 招式（这里只决定「什么时候、往哪」，伤害、特效、预警画面在 GameScene）：
 *   emerge 出场：从洞里游出来，不朝骑士去，先绕着出场那块地方转一圈（lap），转完、整条都出来了才开始打；
 *   roam 追着骑士游（离得近时偏一点角度绕着走，不一头撞上去）+ 左右扭（wiggle）；
 *   aimLunge 往后缩、对准骑士 → lunge 沿直线猛冲；aimSpit 停一下 → spit 往骑士附近吐几团酸；
 *   phase2 起：coil 绕着骑士转圈越收越紧，身上随机一节鼓包发亮（pustuleWarn）→ 炸开（pustuleBurst）；
 *   final：只剩蛇头，更快，扑咬更勤。
 */
export interface Pt {
  x: number;
  y: number;
}

/** 蛇头走过的路：pts[0] 是最新的点（蛇头）；lens[i] = pts[i] 到 pts[i+1] 的距离 */
export class Trail {
  private readonly pts: Pt[];
  private readonly lens: number[] = [];
  total = 0;

  constructor(start: Pt, private readonly minStep = 3, private readonly maxLen = 3000) {
    this.pts = [{ x: start.x, y: start.y }];
  }

  /** 蛇头到了 p：最新那一段还很短就直接挪最新的点，否则记一个新点；太长的尾巴截掉 */
  push(p: Pt): void {
    const h = this.pts[0];
    const moved = Math.hypot(p.x - h.x, p.y - h.y);
    if (moved < 1e-9) return;
    if (this.pts.length > 1 && this.lens[0] < this.minStep) {
      this.total -= this.lens[0];
      h.x = p.x;
      h.y = p.y;
      this.lens[0] = Math.hypot(h.x - this.pts[1].x, h.y - this.pts[1].y);
      this.total += this.lens[0];
    } else {
      this.pts.unshift({ x: p.x, y: p.y });
      this.lens.unshift(moved);
      this.total += moved;
    }
    while (this.lens.length > 1 && this.total - this.lens[this.lens.length - 1] >= this.maxLen) {
      this.total -= this.lens.pop()!;
      this.pts.pop();
    }
  }

  /** 沿着路从蛇头往回量 dist：那一点在哪；over = 路不够长（还在洞里），返回最老的点 */
  at(dist: number): Pt & { over: boolean } {
    if (dist <= 0) return { x: this.pts[0].x, y: this.pts[0].y, over: false };
    let acc = 0;
    for (let i = 0; i < this.lens.length; i++) {
      const L = this.lens[i];
      if (acc + L >= dist) {
        const k = L > 0 ? (dist - acc) / L : 0;
        const a = this.pts[i];
        const b = this.pts[i + 1];
        return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, over: false };
      }
      acc += L;
    }
    const last = this.pts[this.pts.length - 1];
    return { x: last.x, y: last.y, over: true };
  }
}

export interface SerpentSpec {
  segs: number;
  spacing: number;
  headGap: number;
  closeRate: number;
  speed: number;
  phase2Speed: number;
  finalSpeed: number;
  lostSpeedMul: number;
  turnDeg: number;
  wiggleDeg: number;
  wiggleHz: number;
  /** 离骑士多近（像素）开始偏着绕；偏多少（弧度）；几秒换一次方向 */
  orbitNear: number;
  orbitBias: number;
  biasFlipSec: number;
  /** 离场地边多近开始往回拐 */
  edgeMargin: number;
  emergeSpeed: number;
  /**
   * 出场绕的那一圈（扁椭圆，圆心由调用方给）：两个半径；蛇头追圈上自己前面 lead 弧度处的那一点；转弯比平时快 turnMul 倍（圈的两头弯得急）；
   * 绕几圈；最多绕 maxSec 秒（圈有一大半在场地外面、绕不过去时不会卡在出场里）
   */
  lap: { rx: number; ry: number; lead: number; turnMul: number; laps: number; maxSec: number };
  lunge: { everySec: number; finalEverySec: number; aimSec: number; aimSpeedMul: number; dashSpeed: number; dashSec: number };
  spit: { everySec: number; aimSec: number; count: number; countP2: number; spread: number };
  coil: { everySec: number; sec: number; r0: number; r1: number; angSpeed: number; turnMul: number };
  pustule: { everySec: number; warnSec: number };
}

export type SerpentMode = 'emerge' | 'roam' | 'aimLunge' | 'lunge' | 'aimSpit' | 'coil';

export type SerpentEvent =
  | { type: 'emerged' }
  | { type: 'phase2' }
  | { type: 'final' }
  | { type: 'aimLunge' }
  | { type: 'lunge'; dir: number }
  | { type: 'aimSpit' }
  | { type: 'spit'; from: Pt; targets: Pt[] }
  | { type: 'coil' }
  | { type: 'pustuleWarn'; seg: number }
  | { type: 'pustuleBurst'; seg: number; x: number; y: number };

export interface Seg {
  alive: boolean;
  /** 沿着路离蛇头多远（往目标位置靠） */
  d: number;
  x: number;
  y: number;
  /** 还在洞里（没游出来） */
  submerged: boolean;
  /** 鼓包发亮还剩几秒（0 = 没在鼓） */
  warnT: number;
}

export interface Arena {
  cx: number;
  cy: number;
  r: number;
}

/** 出场绕的那一圈绕着哪：圆心（定在地上，不跟着骑士走）、顺着哪边绕（1 = 屏幕上顺时针，-1 = 逆时针） */
export interface Lap {
  cx: number;
  cy: number;
  sign: 1 | -1;
}

export class Serpent {
  x: number;
  y: number;
  heading: number;
  mode: SerpentMode = 'emerge';
  modeT = 0;
  t = 0;
  phase2 = false;
  final = false;
  readonly segs: Seg[];
  private readonly trail: Trail;
  private lungeT: number;
  private spitT: number;
  private coilT: number;
  private pustuleT: number;
  private lungeDir = 0;
  private coilAng = 0;
  private coilSign = 1;
  private biasSign = 1;
  private biasT = 0;
  private finalSent = false;
  /** 出场那一圈：蛇头现在在圈的哪个角度上、已经绕过去多少弧度 */
  private lapPhi = 0;
  private lapTurned = 0;

  /**
   * lap = 出场先绕哪一圈（2026-11-29 Jacky：「出场的时候不要直接冲向玩家，而是围绕着场地先转一圈」）；
   * 不给就照 heading 游出来、朝骑士去
   */
  constructor(
    private readonly S: SerpentSpec,
    hole: Pt,
    heading: number,
    private readonly arena: Arena,
    private readonly lap: Lap | null = null,
  ) {
    this.x = hole.x;
    this.y = hole.y;
    this.heading = heading;
    if (lap) {
      // 一出洞就顺着圈的方向走（切线），不朝圆心（骑士出场时站的地方）去
      const L = S.lap;
      this.lapPhi = Math.atan2((hole.y - lap.cy) / L.ry, (hole.x - lap.cx) / L.rx);
      this.heading = Math.atan2(lap.sign * L.ry * Math.cos(this.lapPhi), -lap.sign * L.rx * Math.sin(this.lapPhi));
    }
    this.trail = new Trail(hole, 3, (S.headGap + S.segs * S.spacing) * 1.5 + 200);
    this.segs = Array.from({ length: S.segs }, (_, i) => ({ alive: true, d: S.headGap + i * S.spacing, x: hole.x, y: hole.y, submerged: true, warnT: 0 }));
    this.lungeT = S.lunge.everySec * 0.6;
    this.spitT = S.spit.everySec;
    this.coilT = S.coil.everySec;
    this.pustuleT = S.pustule.everySec;
    this.biasT = S.biasFlipSec;
  }

  get aliveCount(): number {
    return this.segs.reduce((n, s) => n + (s.alive ? 1 : 0), 0);
  }

  /** 第 i 节被打爆：变成空壳留在原位；一节不剩就进 final（下一次 update 发 'final'） */
  killSeg(i: number): void {
    const s = this.segs[i];
    if (!s || !s.alive) return;
    s.alive = false;
    s.warnT = 0;
    if (this.aliveCount === 0) this.final = true;
  }

  /** 出场那一圈还没绕完 */
  get lapping(): boolean {
    return !!this.lap && this.mode === 'emerge' && this.lapTurned < this.S.lap.laps * Math.PI * 2 && this.t < this.S.lap.maxSec;
  }

  /** 现在的游动速度：分阶段，少一节快一点 */
  speed(): number {
    const S = this.S;
    const base = this.final ? S.finalSpeed : this.phase2 ? S.phase2Speed : S.speed;
    return base * (1 + S.lostSpeedMul * (S.segs - this.aliveCount));
  }

  /** 推进 dt 秒；kx, ky = 骑士；rand = 0–1 随机数。返回这一帧发生的事 */
  update(dt: number, kx: number, ky: number, rand: () => number): SerpentEvent[] {
    const S = this.S;
    const ev: SerpentEvent[] = [];
    this.t += dt;
    if (!this.phase2 && !this.final && this.aliveCount <= S.segs / 2) {
      this.phase2 = true;
      ev.push({ type: 'phase2' });
    }
    if (this.final && !this.finalSent) {
      this.finalSent = true;
      ev.push({ type: 'final' });
      if (this.mode === 'coil') this.mode = 'roam';
    }
    const toK = Math.atan2(ky - this.y, kx - this.x);
    const dist = Math.hypot(kx - this.x, ky - this.y);
    const wiggle = Math.sin(this.t * Math.PI * 2 * S.wiggleHz) * S.wiggleDeg * (Math.PI / 180);
    let spd = this.speed();
    let turn = S.turnDeg * (Math.PI / 180);
    let desired = this.heading;
    this.modeT -= dt;
    switch (this.mode) {
      case 'emerge': {
        spd = S.emergeSpeed;
        const lap = this.lap;
        if (lap && this.lapping) {
          // 先绕一圈：蛇头追圈上自己前面一点，在圈里圈外都会贴回圈上；圈定在地上，骑士跑到哪都不追
          const L = S.lap;
          const phi = Math.atan2((this.y - lap.cy) / L.ry, (this.x - lap.cx) / L.rx);
          this.lapTurned += lap.sign * wrapAngle(phi - this.lapPhi);
          this.lapPhi = phi;
          const a = phi + lap.sign * L.lead;
          desired = Math.atan2(lap.cy + Math.sin(a) * L.ry - this.y, lap.cx + Math.cos(a) * L.rx - this.x) + wiggle * 0.5;
          turn *= L.turnMul;
          break;
        }
        // 绕完了（或者没有圈）：往骑士那边游，整条都出来了才开始打
        desired = toK + wiggle * 0.5;
        const last = this.segs[this.segs.length - 1];
        if (this.trail.total >= last.d) {
          this.mode = 'roam';
          ev.push({ type: 'emerged' });
        }
        break;
      }
      case 'roam': {
        this.biasT -= dt;
        if (this.biasT <= 0) {
          this.biasT = S.biasFlipSec;
          this.biasSign = rand() < 0.5 ? -1 : 1;
        }
        const near = Math.max(0, Math.min(1, 1 - dist / S.orbitNear));
        desired = toK + this.biasSign * S.orbitBias * near + wiggle;
        this.lungeT -= dt;
        this.spitT -= dt;
        if (this.phase2 && !this.final) this.coilT -= dt;
        if (this.phase2 && !this.final && this.coilT <= 0) {
          this.coilT = S.coil.everySec;
          this.mode = 'coil';
          this.modeT = S.coil.sec;
          this.coilAng = Math.atan2(this.y - ky, this.x - kx);
          this.coilSign = rand() < 0.5 ? -1 : 1;
          ev.push({ type: 'coil' });
        } else if (this.lungeT <= 0) {
          this.lungeT = this.final ? S.lunge.finalEverySec : S.lunge.everySec;
          this.mode = 'aimLunge';
          this.modeT = S.lunge.aimSec;
          ev.push({ type: 'aimLunge' });
        } else if (!this.final && this.spitT <= 0) {
          this.spitT = S.spit.everySec;
          this.mode = 'aimSpit';
          this.modeT = S.spit.aimSec;
          ev.push({ type: 'aimSpit' });
        }
        break;
      }
      case 'aimLunge':
        // 往后缩：放慢、快速对准骑士
        spd *= S.lunge.aimSpeedMul;
        turn *= 3;
        desired = toK;
        if (this.modeT <= 0) {
          this.mode = 'lunge';
          this.modeT = S.lunge.dashSec;
          this.lungeDir = this.heading;
          ev.push({ type: 'lunge', dir: this.lungeDir });
        }
        break;
      case 'lunge':
        spd = S.lunge.dashSpeed;
        turn = 0;
        desired = this.lungeDir;
        if (this.modeT <= 0) this.mode = 'roam';
        break;
      case 'aimSpit':
        spd *= 0.35;
        turn *= 2;
        desired = toK;
        if (this.modeT <= 0) {
          const n = this.phase2 ? S.spit.countP2 : S.spit.count;
          const targets: Pt[] = [];
          for (let i = 0; i < n; i++) {
            // 第一团正对骑士，其余散在周围
            const a = rand() * Math.PI * 2;
            const r = i === 0 ? 0 : S.spit.spread * (0.4 + 0.6 * rand());
            targets.push({ x: kx + Math.cos(a) * r, y: ky + Math.sin(a) * r });
          }
          ev.push({ type: 'spit', from: { x: this.x, y: this.y }, targets });
          this.mode = 'roam';
        }
        break;
      case 'coil': {
        // 绕着骑士转圈，半径从 r0 收到 r1：蛇头追圈上的一点，身体跟着就围成一圈
        const C = S.coil;
        const k = 1 - Math.max(0, this.modeT) / C.sec;
        const r = C.r0 + (C.r1 - C.r0) * k;
        this.coilAng += this.coilSign * C.angSpeed * dt;
        const tx = kx + Math.cos(this.coilAng) * r;
        const ty = ky + Math.sin(this.coilAng) * r;
        desired = Math.atan2(ty - this.y, tx - this.x);
        turn *= C.turnMul;
        spd = Math.max(spd, C.angSpeed * r * 1.1);
        if (this.modeT <= 0) this.mode = 'roam';
        break;
      }
    }
    // 离场地边太近：往中间拐（扑咬照冲，冲到边上停住）
    const dc = Math.hypot(this.x - this.arena.cx, this.y - this.arena.cy);
    if (this.mode !== 'lunge' && dc > this.arena.r - this.S.edgeMargin) {
      const toC = Math.atan2(this.arena.cy - this.y, this.arena.cx - this.x);
      const w = Math.min(1, (dc - (this.arena.r - this.S.edgeMargin)) / this.S.edgeMargin);
      desired = wrapAngle(desired + wrapAngle(toC - desired) * w);
    }
    if (turn > 0) this.heading = steer(this.heading, desired, turn, dt);
    this.x += Math.cos(this.heading) * spd * dt;
    this.y += Math.sin(this.heading) * spd * dt;
    // 夹在场地里
    const dc2 = Math.hypot(this.x - this.arena.cx, this.y - this.arena.cy);
    if (dc2 > this.arena.r) {
      const a = Math.atan2(this.y - this.arena.cy, this.x - this.arena.cx);
      this.x = this.arena.cx + Math.cos(a) * this.arena.r;
      this.y = this.arena.cy + Math.sin(a) * this.arena.r;
      if (this.mode === 'lunge') this.mode = 'roam';
    }
    this.trail.push({ x: this.x, y: this.y });
    this.layout(dt);
    // 鼓包（狂暴后）：随机一节先亮 warnSec 秒再炸
    if (this.phase2 && !this.final && this.mode !== 'emerge') {
      this.pustuleT -= dt;
      if (this.pustuleT <= 0) {
        this.pustuleT = S.pustule.everySec;
        const pick = this.segs.map((s, i) => (s.alive && !s.submerged && s.warnT <= 0 ? i : -1)).filter((i) => i >= 0);
        if (pick.length) {
          const i = pick[Math.floor(rand() * pick.length)];
          this.segs[i].warnT = S.pustule.warnSec;
          ev.push({ type: 'pustuleWarn', seg: i });
        }
      }
    }
    this.segs.forEach((s, i) => {
      if (!s.alive || s.warnT <= 0) return;
      s.warnT -= dt;
      if (s.warnT <= 0) {
        s.warnT = 0;
        ev.push({ type: 'pustuleBurst', seg: i, x: s.x, y: s.y });
      }
    });
    return ev;
  }

  /** 沿着蛇走过的路、离蛇头 d 处的点（尾巴尖之类只做样子的东西用）；over = 还在洞里 */
  pointAt(d: number): Pt & { over: boolean } {
    return this.trail.at(d);
  }

  /** 最后一节身体离蛇头多远（打废的空壳也算，尾巴跟在整条后面） */
  tailD(): number {
    let d = 0;
    for (const s of this.segs) d = Math.max(d, s.d);
    return d;
  }

  /** 每一节放到路上：第 k 节在 headGap + k × spacing（打废的空壳也留在原位，不补位） */
  private layout(dt: number): void {
    const S = this.S;
    let k = 0;
    const a = Math.min(1, S.closeRate * dt);
    for (const s of this.segs) {
      const target = S.headGap + k * S.spacing;
      s.d += (target - s.d) * a;
      const p = this.trail.at(s.d);
      s.x = p.x;
      s.y = p.y;
      s.submerged = p.over;
      k++;
    }
  }
}

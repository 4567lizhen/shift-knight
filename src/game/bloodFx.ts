import Phaser from 'phaser';
import { BLOOD, type BloodKind } from '../data/feel';
import { PIXEL } from '../data/pixel';
import { bloodTones, poolCells, splatCells, spray, stainLook, stepDrops, type Cell, type Drop } from '../rules/blood';
import { Rng } from '../rules/rng';

type Tones = [number, number, number, number];

interface Stain {
  /** 落点（世界像素，落在美术像素格上） */
  x: number;
  y: number;
  cells: Cell[];
  tones: Tones;
  born: number;
  /** 一摊血从中间洇开要多久（0 = 一下子就有） */
  grow: number;
  /** 包住所有格子的半径（世界像素，粗筛用） */
  reach: number;
}

/**
 * 血（数在 BLOOD，规则在 src/rules/blood.ts）：在飞的血滴、血雾画在自己那层（光照下面、角色上面）；
 * 落地的血迹、在空中的大滴的小影子画进地面那层（GameScene 的 groundG，每帧重画）。
 * 用自己的随机数（不动游戏里按种子的那一串）。时间按世界 dt 走：卡帧、慢动作、暂停时血也停
 */
export class BloodFx {
  private readonly drops: (Drop & { tones: Tones })[] = [];
  private readonly stains: Stain[] = [];
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly rng = new Rng(0x5eed);
  private readonly r = (): number => this.rng.next();
  private readonly tonesOf = new Map<BloodKind, Tones>();
  private cells = 0;
  private t = 0;
  /** 这一点是液体吗（关卡给，Level.liquidAt）：落在液体上的那几格血不留 */
  liquidAt: ((x: number, y: number) => boolean) | null = null;

  constructor(scene: Phaser.Scene) {
    this.g = scene.add.graphics();
  }

  /** 血滴那层画的东西（交给一个 PixelLayer，光照下面） */
  get graphics(): Phaser.GameObjects.Graphics {
    return this.g;
  }

  private tones(kind: BloodKind): Tones {
    let t = this.tonesOf.get(kind);
    if (!t) {
      const P = BLOOD.palettes[kind];
      t = P.tones ? [...P.tones] : bloodTones(P.base);
      this.tonesOf.set(kind, t);
    }
    return t;
  }

  /** 在飞的太多时按比例少喷；到上限就不喷了 */
  private room(): number {
    const n = this.drops.length;
    if (n >= BLOOD.maxDrops) return 0;
    if (n <= BLOOD.softDrops) return 1;
    return Math.max(BLOOD.minCount, 1 - (n - BLOOD.softDrops) / (BLOOD.maxDrops - BLOOD.softDrops));
  }

  private emit(x: number, y: number, r: number, dir: number, kind: BloodKind, look: typeof BLOOD.hit | typeof BLOOD.kill, mul: number, count: number): void {
    const k = this.room() * count;
    if (k <= 0) return;
    const z = Phaser.Math.Clamp(r * BLOOD.bodyZ, BLOOD.zRange[0], BLOOD.zRange[1]);
    const tones = this.tones(kind);
    for (const d of spray(this.r, x, y, z, dir, look, mul, k)) this.drops.push(Object.assign(d, { tones }));
  }

  /** 挨了一刀：(x, y) 怪脚底，r 怪的半径，dir 刀砍过去的方向，kind 流什么；heavy = 重击（喷得远） */
  hit(x: number, y: number, r: number, dir: number, kind: BloodKind, heavy: boolean): void {
    this.emit(x, y, r, dir, kind, BLOOD.hit, heavy ? BLOOD.heavyMul : 1, 1);
  }

  /** 死了：再喷一大股，倒下的地方洇开一摊 */
  kill(x: number, y: number, r: number, dir: number, kind: BloodKind, elite: boolean, heavy: boolean): void {
    this.emit(x, y, r, dir, kind, BLOOD.kill, heavy ? BLOOD.heavyMul : 1, elite ? BLOOD.eliteMul : 1);
    const s = PIXEL.scale;
    const pr = Phaser.Math.Clamp(Math.round(r * BLOOD.poolPerR * (elite ? BLOOD.elitePool : 1)), BLOOD.poolRange[0], Math.ceil(BLOOD.poolRange[1] * (elite ? BLOOD.elitePool : 1)));
    const cells = poolCells(this.r, pr, dir);
    this.addStain(x, y, cells, this.tones(kind), BLOOD.poolGrow, pr * 1.8 * s);
  }

  private addStain(x: number, y: number, all: Cell[], tones: Tones, grow: number, reach: number): void {
    const s = PIXEL.scale;
    const sx = Math.round(x / s) * s;
    const sy = Math.round(y / s) * s;
    // 落在液体上的那几格不留（毒液、积水把血化开了）
    const L = this.liquidAt;
    const cells = L ? all.filter((c) => !L(sx + c.dx * s + s / 2, sy + c.dy * s + s / 2)) : all;
    if (cells.length === 0) return;
    this.stains.push({ x: sx, y: sy, cells, tones, born: this.t, grow, reach });
    this.cells += cells.length;
    // 地上太多：最老的先没（老的已经干了、发暗，少一块看不出来）
    let drop = 0;
    while (this.cells > BLOOD.maxCells && drop < this.stains.length - 1) {
      this.cells -= this.stains[drop].cells.length;
      drop++;
    }
    if (drop > 0) this.stains.splice(0, drop);
  }

  /** 每帧（世界 dt）：血滴飞、落地成迹；血迹老到淡没了就删 */
  update(dt: number): void {
    if (dt <= 0) return;
    this.t += dt;
    stepDrops(this.drops, dt, BLOOD.gravity, BLOOD.drag, (d) => {
      const drop = d as Drop & { tones: Tones };
      const cells = splatCells(this.r, d.size, d.vx, d.vy, BLOOD.streakPer);
      this.addStain(d.x, d.y, cells, drop.tones, 0, (d.size + 10) * PIXEL.scale);
    });
    // 按出生先后排着：前面的最老
    const S = BLOOD.stain;
    let dead = 0;
    while (dead < this.stains.length && stainLook(this.t - this.stains[dead].born, S).alpha <= 0) {
      this.cells -= this.stains[dead].cells.length;
      dead++;
    }
    if (dead > 0) this.stains.splice(0, dead);
  }

  /** 在飞的血滴、血雾（每帧在镜头定下来以后画，落在美术像素格上） */
  drawDrops(view: Phaser.Geom.Rectangle): void {
    const g = this.g;
    g.clear();
    const s = PIXEL.scale;
    const snap = (v: number): number => Math.round(v / s) * s;
    for (const d of this.drops) {
      const X = snap(d.x);
      const Y = snap(d.y - d.z);
      if (X < view.x - 40 || X > view.right + 40 || Y < view.y - 40 || Y > view.bottom + 40) continue;
      const [hi, mid] = d.tones;
      if (d.mist) {
        g.fillStyle(this.r() < 0.5 ? hi : mid, BLOOD.mistAlpha).fillRect(X, Y, s, s);
        continue;
      }
      // 拖尾：从上一步的位置连过来（快的血滴是一道，不是一个点）
      const PX = snap(d.px);
      const PY = snap(d.py - d.pz);
      const steps = Math.max(Math.abs(X - PX), Math.abs(Y - PY)) / s;
      if (steps > 1) {
        g.fillStyle(mid, 1);
        for (let i = 1; i < steps; i++) g.fillRect(snap(PX + ((X - PX) * i) / steps), snap(PY + ((Y - PY) * i) / steps), s, s);
      }
      const n = d.size * s;
      const o = snap(((d.size - 1) * s) / 2);
      g.fillStyle(mid, 1).fillRect(X - o, Y - o, n, n);
      if (d.size >= 2) g.fillStyle(hi, 1).fillRect(X - o, Y - o, s, s);
    }
  }

  /** 地上的血迹、空中大滴的小影子（画进地面那层） */
  drawGround(gg: Phaser.GameObjects.Graphics, view: Phaser.Geom.Rectangle): void {
    const s = PIXEL.scale;
    const snap = (v: number): number => Math.round(v / s) * s;
    const S = BLOOD.stain;
    for (const st of this.stains) {
      if (st.x + st.reach < view.x || st.x - st.reach > view.right || st.y + st.reach < view.y || st.y - st.reach > view.bottom) continue;
      const age = this.t - st.born;
      const look = stainLook(age, S);
      if (look.alpha <= 0) continue;
      const [hi, mid, dark, dry] = st.tones;
      const body = look.tone === 0 ? mid : look.tone === 1 ? dark : dry;
      const n = st.grow > 0 ? Math.ceil(st.cells.length * Math.min(1, age / st.grow)) : st.cells.length;
      gg.fillStyle(body, look.alpha);
      for (let i = 0; i < n; i++) {
        const c = st.cells[i];
        if (look.tone === 0 && c.hi) continue;
        gg.fillRect(st.x + c.dx * s, st.y + c.dy * s, s, s);
      }
      if (look.tone === 0) {
        gg.fillStyle(hi, look.alpha);
        for (let i = 0; i < n; i++) {
          const c = st.cells[i];
          if (c.hi) gg.fillRect(st.x + c.dx * s, st.y + c.dy * s, s, s);
        }
      }
    }
    // 空中的大滴：地上一格小影子（看得出它在空中、要落到哪）
    gg.fillStyle(0x000000, BLOOD.shadowAlpha);
    for (const d of this.drops) {
      if (d.mist || d.size < 2 || d.z < BLOOD.shadowZ) continue;
      const X = snap(d.x);
      const Y = snap(d.y);
      if (X < view.x || X > view.right || Y < view.y || Y > view.bottom) continue;
      gg.fillRect(X, Y, s, s);
    }
  }

  /** 换关 / 重开：全清 */
  clear(): void {
    this.drops.length = 0;
    this.stains.length = 0;
    this.cells = 0;
    this.g.clear();
  }

  /** 调试 / 实测用：在飞的血滴数、地上的血迹块数和格数 */
  get stats(): { drops: number; stains: number; cells: number } {
    return { drops: this.drops.length, stains: this.stains.length, cells: this.cells };
  }
}

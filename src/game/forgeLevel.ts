/**
 * 第二关锻造室 THE FORGE：场地、三样机关的灰盒（代码画的占位，美术定了再换图）。
 * GameScene 只在第二关建它，问它：场地形状（shape）、怪往哪儿走（steer）、站在这儿被带着走多少（carry / belt）、
 * 这一帧哪台锤砸下来了（update 的返回值）。画面全在这里：地面、墙、墙后机器、传送带、铁砧、吊着的锤子、预警圈、蒸汽。
 * 规则在 src/rules/forge.ts / arenaShape.ts / flowField.ts，数在 src/data/forge.ts，都是假设。
 */
import Phaser from 'phaser';
import { FORGE, FORGE_LAYOUTS, type ForgeLayout } from '../data/forge';
import { FEEL } from '../data/feel';
import { COLORS } from '../data/placeholders';
import { DEPTH } from '../data/pixel';
import { RectShape, type Edge, type Rect } from '../rules/arenaShape';
import { FlowField, needsFlowField } from '../rules/flowField';
import { BELT_VEC, Hammer, SteamVent, beltPush, type BeltDef, type HammerDef, type SteamDef } from '../rules/forge';
import { Rng } from '../rules/rng';
import { TAU } from '../rules/geometry';
import { PixelLayer, bakePixel } from './pixelLayer';

/** 占位配色（提议的方向：冷钢地、暗红的墙后机器）。美术到了就不用了 */
const C = {
  floor: 0x4b5059,
  floorAlt: 0x464b54,
  seam: 0x2a2d33,
  rivet: 0x6d727c,
  stain: 0x34363a,
  wallFace: 0x5b3c2a,
  wallBand: 0x6e4a33,
  wallTop: 0x24201d,
  cap: 0x3a3b42,
  capEdge: 0x1c1c20,
  machine: 0x2a2624,
  machineHi: 0x3c3532,
  furnace: 0x9a2a14,
  beltFrame: 0x26272b,
  beltBed: 0x3b3c41,
  beltSlat: 0x5a5c63,
  beltStripe: 0x8a6a22,
  anvil: 0x2c2d33,
  anvilTop: 0x6a6b73,
  hammer: 0x8c8e96,
  hammerDark: 0x4a4c52,
  rod: 0x3c3e44,
  shadow: 0x000000,
  steam: 0xdcdcd4,
  steamShade: 0x9c9c96,
} as const;

/** 北墙（看得到墙面）多高，屏幕像素 */
const WALL_FACE = 150;
/** 其余几面墙顶多宽 */
const CAP = 26;

interface Puff {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  /** 0–1：跟着蒸汽炉的浓度走，再乘自己的 */
  a: number;
}

export interface ForgeEvents {
  /** 这一帧砸到底的锤（世界坐标） */
  slams: HammerDef[];
  /** 这一帧开始预警的锤 */
  warns: HammerDef[];
  /** 这一帧开始嘶嘶响 / 喷出来的蒸汽炉 */
  hiss: SteamDef[];
  bursts: SteamDef[];
}

export class ForgeLevel {
  readonly key: 'A' | 'B' | 'C';
  readonly layout: ForgeLayout;
  readonly shape: RectShape;
  readonly flow: FlowField | null;
  readonly startX: number;
  readonly startY: number;
  readonly belts: BeltDef[];
  readonly hammers: Hammer[];
  readonly vents: SteamVent[];
  /** 墙后熔炉口的位置（打暗红的光） */
  readonly furnaces: { x: number; y: number; phase: number }[] = [];
  private readonly puffs: Puff[][] = [];
  private readonly groundG: Phaser.GameObjects.Graphics;
  private readonly airG: Phaser.GameObjects.Graphics;
  private readonly steamG: Phaser.GameObjects.Graphics;
  private readonly layers: PixelLayer[];
  private flowT = 0;
  private t = 0;
  private knockX = 0;
  private knockY = 0;
  /** 刚砸完的锤：打一下光（秒） */
  readonly flashes: { x: number; y: number; t: number }[] = [];

  constructor(private readonly scene: Phaser.Scene, readonly cx: number, readonly cy: number, seed: number) {
    const q = new URLSearchParams(location.search).get('forge');
    this.key = q === 'A' || q === 'B' || q === 'C' ? q : FORGE.layout;
    this.layout = FORGE_LAYOUTS[this.key];
    const L = this.layout;
    const off = (r: Rect): Rect => ({ x0: r.x0 + cx, y0: r.y0 + cy, x1: r.x1 + cx, y1: r.y1 + cy });
    this.shape = new RectShape(L.rects.map(off), L.holes.map(off));
    this.flow = needsFlowField(this.shape) ? new FlowField(this.shape, FORGE.flow.cell, FORGE.flow.clearance) : null;
    this.startX = L.start[0] + cx;
    this.startY = L.start[1] + cy;
    this.belts = L.belts.map((b) => ({ ...b, x0: b.x0 + cx, y0: b.y0 + cy, x1: b.x1 + cx, y1: b.y1 + cy }));
    const rng = new Rng(seed);
    this.hammers = L.hammers.map((h) => new Hammer({ x: h.x + cx, y: h.y + cy }, FORGE.hammer, rng));
    this.vents = L.steam.map((v) => new SteamVent({ x: v.x + cx, y: v.y + cy }, FORGE.steam, rng));
    for (const _ of this.vents) this.puffs.push([]);
    this.groundG = scene.add.graphics();
    this.airG = scene.add.graphics();
    this.steamG = scene.add.graphics();
    this.layers = [
      new PixelLayer(scene, this.groundG, -4.5),
      // 吊着的锤子在头顶：比所有站着的东西都高，比光照图低（一样被压暗）
      new PixelLayer(scene, this.airG, DEPTH.actors + 1.2),
      new PixelLayer(scene, this.steamG, DEPTH.actors + 1.4),
    ];
  }

  /** 地面、墙、墙后机器、传送带底座、铁砧：画一次烤成像素贴图 */
  buildStatic(): void {
    const b = this.shape.bounds();
    const pad = 420;
    const x0 = b.x0 - pad;
    const y0 = b.y0 - pad;
    const w = b.x1 - b.x0 + pad * 2;
    const h = b.y1 - b.y0 + pad * 2;
    const rng = new Rng(7);

    // 地面：铆接钢板（每块 128×96，隔行错开半块），缝、四角铆钉、零星油污
    const floor = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const PW = 128;
    const PH = 96;
    for (const r of this.shape.rects) {
      for (let y = Math.floor(r.y0 / PH) * PH; y < r.y1; y += PH) {
        const shift = (Math.floor(y / PH) % 2) * (PW / 2);
        for (let x = Math.floor((r.x0 - shift) / PW) * PW + shift; x < r.x1; x += PW) {
          const px0 = Math.max(x, r.x0);
          const py0 = Math.max(y, r.y0);
          const px1 = Math.min(x + PW, r.x1);
          const py1 = Math.min(y + PH, r.y1);
          if (px1 <= px0 || py1 <= py0) continue;
          floor.fillStyle(rng.next() < 0.5 ? C.floor : C.floorAlt, 1).fillRect(px0, py0, px1 - px0, py1 - py0);
          floor.fillStyle(C.seam, 1).fillRect(px0, py0, px1 - px0, 2).fillRect(px0, py0, 2, py1 - py0);
          floor.fillStyle(C.rivet, 1);
          for (const [rx, ry] of [[x + 8, y + 8], [x + PW - 10, y + 8], [x + 8, y + PH - 10], [x + PW - 10, y + PH - 10]]) {
            if (rx > r.x0 && rx < r.x1 - 2 && ry > r.y0 && ry < r.y1 - 2) floor.fillRect(rx, ry, 2, 2);
          }
          if (rng.next() < 0.08) floor.fillStyle(C.stain, 1).fillEllipse(px0 + (px1 - px0) * rng.next(), py0 + (py1 - py0) * rng.next(), 40 + rng.next() * 50, 16 + rng.next() * 20);
        }
      }
    }
    for (const hole of this.shape.holes) floor.fillStyle(C.machine, 1).fillRect(hole.x0, hole.y0, hole.x1 - hole.x0, hole.y1 - hole.y0);
    // 传送带底座、铁砧（贴地的，不挡路）
    for (const bt of this.belts) {
      floor.fillStyle(C.beltFrame, 1).fillRect(bt.x0 - 8, bt.y0 - 8, bt.x1 - bt.x0 + 16, bt.y1 - bt.y0 + 16);
      floor.fillStyle(C.beltBed, 1).fillRect(bt.x0, bt.y0, bt.x1 - bt.x0, bt.y1 - bt.y0);
      // 两头的滚筒
      const horiz = bt.dir === 'E' || bt.dir === 'W';
      floor.fillStyle(C.beltStripe, 1);
      if (horiz) floor.fillRect(bt.x0 - 8, bt.y0 - 8, 10, bt.y1 - bt.y0 + 16).fillRect(bt.x1 - 2, bt.y0 - 8, 10, bt.y1 - bt.y0 + 16);
      else floor.fillRect(bt.x0 - 8, bt.y0 - 8, bt.x1 - bt.x0 + 16, 10).fillRect(bt.x0 - 8, bt.y1 - 2, bt.x1 - bt.x0 + 16, 10);
    }
    for (const hm of this.hammers) {
      const { x, y } = hm.def;
      floor.fillStyle(C.anvil, 1).fillRect(x - 70, y - 30, 140, 64);
      floor.fillStyle(C.anvilTop, 1).fillRect(x - 64, y - 30, 128, 10);
      floor.fillStyle(C.seam, 1).fillRect(x - 70, y + 30, 140, 4);
    }
    bakePixel(this.scene, floor, x0, y0, w, h, -10);

    // 墙后机器（场外）+ 北墙墙面 + 其余几面墙顶
    const wall = this.scene.make.graphics({ x: 0, y: 0 }, false);
    // 场外：一圈机器块（占位）
    const step = 96;
    for (let gy = y0; gy < y0 + h; gy += step) {
      for (let gx = x0; gx < x0 + w; gx += step) {
        const mx = gx + step / 2;
        const my = gy + step / 2;
        if (this.shape.inside(mx, my) || this.shape.clearance(mx, my) < -380) continue;
        const sh = rng.next();
        wall.fillStyle(sh < 0.5 ? C.machine : C.machineHi, 1).fillRect(gx + 4, gy + 4, step - 8, step - 8);
        if (sh > 0.85) wall.fillStyle(C.rod, 1).fillCircle(mx, my, 26).fillStyle(C.machine, 1).fillCircle(mx, my, 10);
      }
    }
    for (const e of this.shape.edges) this.drawEdge(wall, e, rng);
    bakePixel(this.scene, wall, x0, y0 - WALL_FACE, w, h + WALL_FACE, -9);
  }

  /** 一段边：朝南的（北墙，ny = 1）画墙面；其余画墙顶 */
  private drawEdge(g: Phaser.GameObjects.Graphics, e: Edge, rng: Rng): void {
    const x0 = Math.min(e.ax, e.bx);
    const x1 = Math.max(e.ax, e.bx);
    const y0 = Math.min(e.ay, e.by);
    const y1 = Math.max(e.ay, e.by);
    if (e.ny === 1) {
      // 北墙：墙面从墙脚往上 WALL_FACE，横着几道铁箍，顶上一条墙顶；墙后每隔一段一个熔炉口（打暗红光）
      g.fillStyle(C.wallFace, 1).fillRect(x0, y0 - WALL_FACE, x1 - x0, WALL_FACE);
      g.fillStyle(C.wallBand, 1);
      for (const k of [0.25, 0.55, 0.8]) g.fillRect(x0, y0 - WALL_FACE * k, x1 - x0, 6);
      g.fillStyle(C.seam, 1);
      for (let x = x0 + 64; x < x1; x += 128) g.fillRect(x, y0 - WALL_FACE, 3, WALL_FACE);
      g.fillStyle(C.wallTop, 1).fillRect(x0 - CAP, y0 - WALL_FACE - CAP, x1 - x0 + CAP * 2, CAP);
      g.fillStyle(0x000000, 0.35).fillRect(x0, y0, x1 - x0, 10);
      for (let x = x0 + 300 + rng.next() * 200; x < x1 - 200; x += 520 + rng.next() * 240) {
        g.fillStyle(C.capEdge, 1).fillRect(x - 46, y0 - WALL_FACE + 26, 92, 64);
        g.fillStyle(C.furnace, 1).fillRect(x - 38, y0 - WALL_FACE + 34, 76, 48);
        this.furnaces.push({ x, y: y0 - WALL_FACE * 0.55, phase: rng.next() * TAU });
      }
    } else if (e.ny === -1) {
      // 南边：墙顶压在场地下沿
      g.fillStyle(C.cap, 1).fillRect(x0 - CAP, y0, x1 - x0 + CAP * 2, CAP);
      g.fillStyle(C.capEdge, 1).fillRect(x0 - CAP, y0 + CAP, x1 - x0 + CAP * 2, 4);
    } else {
      // 东、西：一条墙顶
      const x = e.nx === 1 ? x0 - CAP : x0;
      g.fillStyle(C.cap, 1).fillRect(x, y0 - (e.nx === 1 ? 0 : 0), CAP, y1 - y0);
      g.fillStyle(C.capEdge, 1).fillRect(e.nx === 1 ? x0 - CAP - 4 : x0 + CAP, y0, 4, y1 - y0);
    }
  }

  /** 怪往哪儿走（凸的布局没有流场，返回 null = 照旧直线追） */
  steer(x: number, y: number): { x: number; y: number; direct: boolean } | null {
    return this.flow ? this.flow.steer(x, y) : null;
  }

  /** 站在 (x, y) 被传送带带着的速度 */
  belt(x: number, y: number): { vx: number; vy: number } {
    return beltPush(this.belts, x, y, FORGE.belt.speed);
  }

  /** 骑士被锤子砸飞：给一个往外的速度，慢慢停下 */
  knock(vx: number, vy: number): void {
    this.knockX = vx;
    this.knockY = vy;
  }

  /** 骑士这一帧被传送带 + 砸飞带着走多少（位移） */
  carry(x: number, y: number, dt: number): { x: number; y: number } {
    const b = this.belt(x, y);
    const out = { x: (b.vx + this.knockX) * dt, y: (b.vy + this.knockY) * dt };
    const k = Math.exp(-dt * FORGE.hammer.knockDecay);
    this.knockX *= k;
    this.knockY *= k;
    return out;
  }

  /** 每帧：流场、锤子、蒸汽往前走；kx/ky 骑士位置、speed 骑士这一档的速度（吹开蒸汽用） */
  update(dt: number, kx: number, ky: number, speed: number): ForgeEvents {
    this.t += dt;
    const ev: ForgeEvents = { slams: [], warns: [], hiss: [], bursts: [] };
    if (this.flow) {
      this.flowT -= dt;
      if (this.flowT <= 0) {
        this.flowT = FORGE.flow.updateSec;
        this.flow.update(kx, ky);
      }
    }
    for (const h of this.hammers) {
      const was = h.cycle.phase;
      if (h.update(dt)) {
        ev.slams.push(h.def);
        this.flashes.push({ x: h.def.x, y: h.def.y, t: 0.25 });
      }
      if (was !== 'warn' && h.cycle.phase === 'warn') ev.warns.push(h.def);
    }
    for (let i = this.flashes.length - 1; i >= 0; i--) {
      this.flashes[i].t -= dt;
      if (this.flashes[i].t <= 0) this.flashes.splice(i, 1);
    }
    const blowR = 40 + speed * 0.25;
    this.vents.forEach((v, i) => {
      const entered = v.update(dt);
      if (entered.includes('hiss')) ev.hiss.push(v.def);
      if (entered.includes('burst')) {
        ev.bursts.push(v.def);
        this.spray(i);
      }
      const P = this.puffs[i];
      const cloud = v.cloud;
      for (let j = P.length - 1; j >= 0; j--) {
        const p = P[j];
        // 往外散开、慢慢停；骑士冲过去吹开（越快吹得越开），被吹开的那团变淡
        const dx = p.x - kx;
        const dy = p.y - ky;
        const d = Math.hypot(dx, dy);
        if (d < blowR + p.r && d > 1) {
          const push = (speed * 1.6 * (1 - d / (blowR + p.r))) / d;
          p.vx += dx * push * dt * 6;
          p.vy += dy * push * dt * 6;
          p.a = Math.max(0, p.a - dt * 1.2);
        }
        const drag = Math.exp(-dt * 2.2);
        p.vx *= drag;
        p.vy *= drag;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.r = Math.min(p.r + dt * 10, 90);
        // 喷的第一帧浓度还是 0，不能按浓度删；只在散完（或回到 idle）、或这一团被吹没了时删
        if (v.cycle.phase === 'idle' || (v.cycle.phase === 'fade' && cloud.a <= 0.01) || p.a <= 0.02) P.splice(j, 1);
      }
      // 嘶嘶响时从喷口冒小股汽
      if (v.cycle.phase === 'hiss' && Math.random() < dt * 8) {
        P.push({ x: v.def.x + (Math.random() - 0.5) * 30, y: v.def.y + (Math.random() - 0.5) * 20, vx: (Math.random() - 0.5) * 40, vy: 30, r: 14 + Math.random() * 10, a: 0.7 });
      }
    });
    return ev;
  }

  /** 喷：一圈汽团从喷口往外冲，散开到满半径 */
  private spray(i: number): void {
    const v = this.vents[i];
    const R = FORGE.steam.radius;
    const P = this.puffs[i];
    const n = 26;
    for (let k = 0; k < n; k++) {
      const a = Math.random() * TAU;
      const dist = R * Math.sqrt(Math.random()) * 0.85;
      // 在 burstSec 里差不多冲到 dist：初速 = dist × 阻尼 / (1 − e^(−阻尼 × t))
      const sp = (dist * 2.2) / (1 - Math.exp(-2.2 * FORGE.steam.burstSec * 2));
      P.push({ x: v.def.x, y: v.def.y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, r: 34 + Math.random() * 30, a: 1 });
    }
  }

  /** 每帧在镜头定下来之后：传送带、预警圈、锤子、蒸汽 */
  render(): void {
    const g = this.groundG.clear();
    const air = this.airG.clear();
    const st = this.steamG.clear();
    const cam = this.scene.cameras.main;
    const vx0 = cam.scrollX - 300;
    const vy0 = cam.scrollY - 600;
    const vx1 = cam.scrollX + cam.width + 300;
    const vy1 = cam.scrollY + cam.height + 300;
    const near = (x: number, y: number) => x > vx0 && x < vx1 && y > vy0 && y < vy1;

    // 传送带的板条（占位：板条往箭头方向走；正式图是逐帧画的传送带动画）
    const slat = 32;
    const shift = (this.t * FORGE.belt.speed) % slat;
    for (const b of this.belts) {
      if (b.x1 < vx0 || b.x0 > vx1 || b.y1 < vy0 || b.y0 > vy1) continue;
      const [dx, dy] = BELT_VEC[b.dir];
      g.fillStyle(C.beltSlat, 1);
      if (dx !== 0) {
        for (let x = b.x0 + ((dx > 0 ? shift : slat - shift) % slat); x < b.x1 - 6; x += slat) g.fillRect(x, b.y0 + 4, 6, b.y1 - b.y0 - 8);
      } else {
        for (let y = b.y0 + ((dy > 0 ? shift : slat - shift) % slat); y < b.y1 - 6; y += slat) g.fillRect(b.x0 + 4, y, b.x1 - b.x0 - 8, 6);
      }
    }

    // 锤子：地上的影子（锤子越低越深越小）、预警圈、吊着的锤头和连杆
    const H = FORGE.hammer;
    const TG = FEEL.telegraph;
    for (const hm of this.hammers) {
      const { x, y } = hm.def;
      if (!near(x, y)) continue;
      const h = hm.height;
      g.fillStyle(C.shadow, 0.25 + 0.45 * (1 - h)).fillEllipse(x, y + 4, 150 + 60 * h, 46 + 20 * h);
      const w = hm.warn;
      if (w > 0) {
        this.dashedCircle(g, x, y, H.radius, COLORS.danger, (0.55 + 0.45 * w) * TG.alphaMul);
        g.lineStyle(2, COLORS.danger, 0.7 * TG.alphaMul).strokeCircle(x, y, Math.max(2, H.radius * w));
      }
      // 预警时锤头往上提一点、抖一下（蓄力）
      const lift = w > 0 ? 18 * w + Math.sin(this.t * 60) * 2 * w : 0;
      const hy = y - 34 - h * H.hang - lift;
      air.fillStyle(C.rod, 1).fillRect(x - 12, hy - 1200, 24, 1200 - 30);
      air.fillStyle(0x000000, 1).fillRect(x - 64, hy - 44, 128, 78);
      air.fillStyle(C.hammerDark, 1).fillRect(x - 62, hy - 42, 124, 74);
      air.fillStyle(C.hammer, 1).fillRect(x - 62, hy - 42, 124, 52);
      air.fillStyle(0xb8bac2, 1).fillRect(x - 62, hy - 42, 124, 6);
      air.fillStyle(C.rod, 1).fillRect(x - 30, hy - 56, 60, 16);
    }

    // 蒸汽：一团团浅灰圆，按像素层画（落在美术像素格上）
    this.vents.forEach((v, i) => {
      if (!near(v.def.x, v.def.y)) return;
      // 天花板上的喷口（占位：一个暗色圆罩，挂在头顶）
      air.fillStyle(0x000000, 1).fillCircle(v.def.x, v.def.y - 300, 30);
      air.fillStyle(C.rod, 1).fillCircle(v.def.x, v.def.y - 300, 26);
      air.fillStyle(C.capEdge, 1).fillCircle(v.def.x, v.def.y - 296, 14);
      // 不透明（挡视线就挡实），叠在一起不会一块深一块浅；散的时候一团团缩小，不是变透明。
      // 先画一圈偏暗、往下错一点的底（看得出一团团的体积），再画亮的面
      const ca = v.cycle.phase === 'hiss' ? 0.6 : v.cloud.a;
      const rs: number[] = [];
      for (const p of this.puffs[i]) rs.push(p.r * Math.sqrt(Math.max(0, Math.min(1, p.a * ca))));
      this.puffs[i].forEach((p, k) => {
        if (rs[k] > 3) st.fillStyle(C.steamShade, 1).fillCircle(p.x, p.y + 5, rs[k] + 2);
      });
      this.puffs[i].forEach((p, k) => {
        if (rs[k] > 3) st.fillStyle(C.steam, 1).fillCircle(p.x, p.y, rs[k]);
      });
    });
    for (const l of this.layers) l.render();
  }

  private dashedCircle(g: Phaser.GameObjects.Graphics, x: number, y: number, r: number, color: number, alpha: number): void {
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

  /** 场内随机一块空地（摆物件用）：离墙 clear 以上，不压在传送带、铁砧上 */
  randomFloorPoint(rng: Rng, clear: number): { x: number; y: number } | null {
    const b = this.shape.bounds();
    for (let i = 0; i < 40; i++) {
      const x = b.x0 + rng.next() * (b.x1 - b.x0);
      const y = b.y0 + rng.next() * (b.y1 - b.y0);
      if (this.shape.clearance(x, y) < clear) continue;
      if (this.belts.some((t) => x > t.x0 - 90 && x < t.x1 + 90 && y > t.y0 - 90 && y < t.y1 + 90)) continue;
      if (this.hammers.some((h) => Math.hypot(h.def.x - x, h.def.y - y) < FORGE.hammer.radius + 80)) continue;
      return { x, y };
    }
    return null;
  }

  /** 光：墙后熔炉口的暗红光（一明一暗）、刚砸完的锤子一闪 */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    for (const f of this.furnaces) add(f.x, f.y, 380, C.furnace, 0.55 + 0.12 * Math.sin(this.t * 2.3 + f.phase) + 0.06 * Math.sin(this.t * 7.1 + f.phase * 2));
    for (const f of this.flashes) add(f.x, f.y, 300, 0xfff0d0, f.t / 0.25);
  }
}

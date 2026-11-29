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
import { BELT_VEC, Hammer, SteamFlood, SteamVent, beltPush, troughField, type BeltDef, type HammerDef, type SteamDef } from '../rules/forge';
import type { FixedLight } from '../rules/groundMarks';
import { hash } from '../rules/pixelNoise';
import { SinkingFloors, type FloorEvents, type Lever } from '../rules/forgeFloor';
import { Rng } from '../rules/rng';
import { TAU } from '../rules/geometry';
import { PixelLayer, bakePixel } from './pixelLayer';
import { ART } from './assets';
import { snap, ysort } from './lighting';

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
  pitDark: 0x120604,
  pitGlow: 0x7a1e08,
  pitHot: 0xb8401a,
  pitPlate: 0x22252a,
  lever: 0xb08a3a,
  leverDark: 0x5a4420,
  leverPipe: 0x3a3020,
  troughLip: 0x6a6e78,
  troughLipDark: 0x33353b,
  troughBed: 0x17181c,
  molten0: 0x7a1e08,
  molten1: 0xc8481a,
  molten2: 0xf08a2a,
  molten3: 0xffd27a,
  mist: 0xd6d8d2,
  steam: 0xdcdcd4,
  steamShade: 0x9c9c96,
} as const;

/** 从 a 到 b 每隔 step 一块；最后一块对齐到 b（和前一块叠一点，不伸出去） */
function runs(a: number, b: number, step: number): number[] {
  const out: number[] = [];
  for (let p = a; p < b; p += step) out.push(Math.min(p, b - step));
  return out;
}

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
  /** 满地低雾：这一帧刚进入的阶段（'hiss' 放嘶嘶声） */
  flood: string[];
  /** 地板升降：开始预警 / 沉下去 / 开始升 / 升到顶的区域 */
  floor: FloorEvents;
  /** 这一帧骑士撞了哪根拉杆（-1 = 没撞） */
  lever: number;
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
  readonly floors: SinkingFloors;
  /**
   * BOSS 战（MK II）：满地低雾和天花板喷汽不再新起（正在喷的照常散完）——激光、预警线要看得清；
   * 地形只由 BOSS 拿来压人（撞塌工段、整舱导弹）
   */
  calm = false;
  /** 熔炼槽每一格（相对场地中心的格子坐标）离源头几格 */
  private readonly trough: { ix: number; iy: number; d: number }[];
  /** BOSS 进场后铁水流了多久（秒）；-1 = 还没灌 */
  private moltenT = -1;
  readonly flood: SteamFlood;
  private readonly mistSprite: Phaser.GameObjects.TileSprite | null = null;
  private mistDrift = 0;
  readonly levers: Lever[];
  /** 每条传送带 / 每台锤 / 每个蒸汽炉在哪块区域（那块沉下去时它们停） */
  private readonly beltZone: string[];
  private readonly hammerZone: string[];
  private readonly ventZone: string[];
  /** 墙后熔炉口的位置（打暗红的光） */
  readonly furnaces: { x: number; y: number; wallY: number; phase: number }[] = [];
  private readonly puffs: Puff[][] = [];
  private readonly groundG: Phaser.GameObjects.Graphics;
  private readonly airG: Phaser.GameObjects.Graphics;
  private readonly steamG: Phaser.GameObjects.Graphics;
  private readonly layers: PixelLayer[];
  private flowT = 0;
  private t = 0;
  private knockX = 0;
  private knockY = 0;
  /** 正式素材（forge_px_*，2026-11-28 第一批）：有图就用图，没图画占位 */
  private readonly has = (id: string) => this.scene.textures.exists(id);
  private beltSprites: { s: Phaser.GameObjects.TileSprite; belt: number; n: number; fps: number; rev: boolean }[] = [];
  private beltEnds: { s: Phaser.GameObjects.Image; belt: number }[] = [];
  private hammerArt: { head: Phaser.GameObjects.Image; rod: Phaser.GameObjects.TileSprite }[] = [];
  private ventArt: Phaser.GameObjects.Image[] = [];
  private leverArt: Phaser.GameObjects.Sprite[] = [];
  /** 墙后的重型机器（第二批）：静的用图，会动的用精灵播逐帧动画；发光的记一盏灯 */
  private machines: { s: Phaser.GameObjects.Image | Phaser.GameObjects.Sprite; light?: { x: number; y: number; r: number } }[] = [];
  /** 熔炼槽有图时槽底半宽（世界像素）：图的槽底是 32 格里第 11–20 格 */
  private bedHalf = 22;
  /** 铺了铁格栅的那几格的中心（底下透一点暗红光） */
  private readonly grateSpots: { x: number; y: number; phase: number }[] = [];
  /** 刚砸完的锤：打一下光（秒） */
  readonly flashes: { x: number; y: number; t: number }[] = [];

  constructor(private readonly scene: Phaser.Scene, readonly cx: number, readonly cy: number, seed: number) {
    const q = new URLSearchParams(location.search).get('forge');
    this.key = q === 'A' || q === 'B' || q === 'C' ? q : FORGE.layout;
    this.layout = FORGE_LAYOUTS[this.key];
    const L = this.layout;
    // 平移到世界坐标；区域编号（id）要带上，地板升降按编号找区域
    const off = <T extends Rect>(r: T): T => ({ ...r, x0: r.x0 + cx, y0: r.y0 + cy, x1: r.x1 + cx, y1: r.y1 + cy });
    this.shape = new RectShape(L.rects.map(off), L.holes.map(off));
    this.flow = needsFlowField(this.shape) ? new FlowField(this.shape, FORGE.flow.cell, FORGE.flow.clearance) : null;
    this.startX = L.start[0] + cx;
    this.startY = L.start[1] + cy;
    this.belts = L.belts.map((b) => ({ ...b, x0: b.x0 + cx, y0: b.y0 + cy, x1: b.x1 + cx, y1: b.y1 + cy }));
    const rng = new Rng(seed);
    this.hammers = L.hammers.map((h) => new Hammer({ x: h.x + cx, y: h.y + cy }, FORGE.hammer, rng));
    this.vents = L.steam.map((v) => new SteamVent({ x: v.x + cx, y: v.y + cy }, FORGE.steam, rng));
    for (const _ of this.vents) this.puffs.push([]);
    const zoneOf = (x: number, y: number) => this.shape.zoneAt(x, y)?.id ?? '';
    this.beltZone = this.belts.map((b) => zoneOf((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2));
    this.hammerZone = this.hammers.map((h) => zoneOf(h.def.x, h.def.y));
    this.ventZone = this.vents.map((v) => zoneOf(v.def.x, v.def.y));
    this.levers = L.levers.map((l) => ({ ...l, x: l.x + cx, y: l.y + cy }));
    this.floors = new SinkingFloors(this.shape.zones.map((z) => z.id), { ...FORGE.floor, order: L.sinkOrder }, this.levers);
    const field = troughField(L.troughs, L.troughSources, FORGE.molten.cell);
    this.trough = [...field].map(([k, d]) => {
      const [ix, iy] = k.split(',').map(Number);
      return { ix, iy, d };
    });
    this.flood = new SteamFlood(FORGE.flood, rng);
    this.mistSprite = this.makeMist();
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
    // 整张钢板地面（forge_px_deck）到了就用它，小方砖（forge_px_floor）只是它没到时的退路
    const artFloor = this.has('forge_px_deck') || this.has('forge_px_floor');
    const artTrough = this.has('forge_px_trough');
    const artAnvil = this.has('forge_px_anvil');
    const artWall = this.has('forge_px_wall');
    const artCap = this.has('forge_px_cap');

    // 地面：铆接钢板（每块 128×96，隔行错开半块），缝、四角铆钉、零星油污（没有正式地砖时的占位）
    const floor = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const PW = 128;
    const PH = 96;
    for (const r of artFloor ? [] : this.shape.rects) {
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
    // 传送带底座、铁砧（贴地的，不挡路）；有传送带的图就不画底座（图自己有导轨）
    for (const bt of this.has('forge_px_belt_h') ? [] : this.belts) {
      floor.fillStyle(C.beltFrame, 1).fillRect(bt.x0 - 8, bt.y0 - 8, bt.x1 - bt.x0 + 16, bt.y1 - bt.y0 + 16);
      floor.fillStyle(C.beltBed, 1).fillRect(bt.x0, bt.y0, bt.x1 - bt.x0, bt.y1 - bt.y0);
      // 两头的滚筒
      const horiz = bt.dir === 'E' || bt.dir === 'W';
      floor.fillStyle(C.beltStripe, 1);
      if (horiz) floor.fillRect(bt.x0 - 8, bt.y0 - 8, 10, bt.y1 - bt.y0 + 16).fillRect(bt.x1 - 2, bt.y0 - 8, 10, bt.y1 - bt.y0 + 16);
      else floor.fillRect(bt.x0 - 8, bt.y0 - 8, bt.x1 - bt.x0 + 16, 10).fillRect(bt.x0 - 8, bt.y1 - 2, bt.x1 - bt.x0 + 16, 10);
    }
    // 熔炼槽（空的、冷的）：先画所有槽沿，再画所有槽底，接头处不会留一道沿
    const tc = FORGE.molten.cell;
    const seg = (t: { x0: number; y0: number; x1: number; y1: number }, pad: number) => [
      Math.min(t.x0, t.x1) + cx - tc / 2 - pad, Math.min(t.y0, t.y1) + cy - tc / 2 - pad,
      Math.abs(t.x1 - t.x0) + tc + pad * 2, Math.abs(t.y1 - t.y0) + tc + pad * 2,
    ] as const;
    const { cx, cy } = this;
    const troughs = artTrough ? [] : this.layout.troughs;
    for (const t of troughs) floor.fillStyle(C.troughLipDark, 1).fillRect(...seg(t, 4));
    for (const t of troughs) floor.fillStyle(C.troughLip, 1).fillRect(...seg(t, 0));
    for (const t of troughs) floor.fillStyle(C.troughBed, 1).fillRect(...seg(t, -10));
    for (const hm of artAnvil ? [] : this.hammers) {
      const { x, y } = hm.def;
      floor.fillStyle(C.anvil, 1).fillRect(x - 70, y - 30, 140, 64);
      floor.fillStyle(C.anvilTop, 1).fillRect(x - 64, y - 30, 128, 10);
      floor.fillStyle(C.seam, 1).fillRect(x - 70, y + 30, 140, 4);
    }
    const floorRt = bakePixel(this.scene, floor, x0, y0, w, h, -10);
    this.stampFloor(floorRt, artFloor, artTrough, artAnvil);

    // 墙后机器（场外）+ 北墙墙面 + 其余几面墙顶
    const wall = this.scene.make.graphics({ x: 0, y: 0 }, false);
    // 场外：一圈暗色机器块（占位，单独一层垫在最底下，正式的墙后机器画在它上面、墙面下面）
    const back = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const step = 96;
    for (let gy = y0; gy < y0 + h; gy += step) {
      for (let gx = x0; gx < x0 + w; gx += step) {
        const mx = gx + step / 2;
        const my = gy + step / 2;
        if (this.shape.inside(mx, my) || this.shape.clearance(mx, my) < -380) continue;
        const sh = rng.next();
        back.fillStyle(sh < 0.5 ? C.machine : C.machineHi, 1).fillRect(gx + 4, gy + 4, step - 8, step - 8);
        if (sh > 0.85) back.fillStyle(C.rod, 1).fillCircle(mx, my, 26).fillStyle(C.machine, 1).fillCircle(mx, my, 10);
      }
    }
    for (const e of this.shape.outer) this.drawEdge(wall, e, rng, artWall, artCap);
    bakePixel(this.scene, back, x0, y0, w, h, -9.8);
    const wallRt = bakePixel(this.scene, wall, x0, y0 - WALL_FACE, w, h + WALL_FACE, -9);
    this.stampWalls(wallRt, artWall, artCap, rng);
    this.placeMachines(new Rng(13));
    this.makeSprites();
  }

  /** 往烤好的像素贴图上按美术像素盖一张图（左上角对到世界坐标 wx, wy；angle 只用 0 / ±90 / 180，像素转直角不变形） */
  private stamper(rt: Phaser.GameObjects.RenderTexture) {
    const img = this.scene.make.image({ x: 0, y: 0, key: '__WHITE' }, false).setOrigin(0);
    return (key: string, frame: number, wx: number, wy: number, angle = 0, cropW?: number, cropH?: number) => {
      img.setTexture(key, frame).setAngle(angle);
      if (cropW !== undefined || cropH !== undefined) img.setCrop(0, 0, cropW ?? img.frame.width, cropH ?? img.frame.height);
      else img.setCrop();
      rt.draw(img, Math.round((wx - rt.x) / 2), Math.round((wy - rt.y) / 2));
    };
  }

  /** 地砖（大多数格子用素板）、熔炼槽（按相邻接法挑帧）、铁砧 */
  private stampFloor(rt: Phaser.GameObjects.RenderTexture, artFloor: boolean, artTrough: boolean, artAnvil: boolean): void {
    const stamp = this.stamper(rt);
    const rng = new Rng(11);
    const deck = this.has('forge_px_deck');
    if (deck) this.stampDeck(stamp);
    else if (artFloor) {
      const e = ART.get('forge_px_floor') as { frames?: number; plainFrames?: number } | undefined;
      const n = e?.frames ?? 1;
      const plain = Math.max(1, Math.min(n, e?.plainFrames ?? n));
      const T = 64;
      const b = this.shape.bounds();
      for (let y = b.y0; y < b.y1; y += T) {
        for (let x = b.x0; x < b.x1; x += T) {
          // 这一格只要有一点在场内就铺（出到墙外那一截会被墙顶、墙面盖住）
          const pts = [[x + 2, y + 2], [x + T - 2, y + 2], [x + 2, y + T - 2], [x + T - 2, y + T - 2], [x + T / 2, y + T / 2]];
          if (!this.shape.zones.some((z) => pts.some(([px, py]) => px >= z.x0 && px <= z.x1 && py >= z.y0 && py <= z.y1))) continue;
          const f = rng.next() < 0.8 ? Math.floor(rng.next() * plain) : Math.floor(rng.next() * n);
          stamp('forge_px_floor', f, x, y);
        }
      }
    }
    // 新钢板地面上照样撒地面零碎，只是不用那两帧按旧小方砖画的整块（地格栅、补丁板）：钢板地面自己有格栅和补丁
    this.stampDecals(stamp, rng, deck ? FORGE.decals.deckSkip : []);
    if (deck) this.stampFixtureFrames(rt, stamp);
    if (artTrough) {
      const conn = ((ART.get('forge_px_trough') as { connections?: number[] } | undefined)?.connections) ?? [];
      const set = new Set(this.trough.map((t) => `${t.ix},${t.iy}`));
      const M = FORGE.molten.cell;
      for (const t of this.trough) {
        const mask = (set.has(`${t.ix},${t.iy - 1}`) ? 1 : 0) | (set.has(`${t.ix + 1},${t.iy}`) ? 2 : 0)
          | (set.has(`${t.ix},${t.iy + 1}`) ? 4 : 0) | (set.has(`${t.ix - 1},${t.iy}`) ? 8 : 0);
        const f = conn.indexOf(mask);
        if (f < 0) continue;
        stamp('forge_px_trough', f, this.cx + t.ix * M - M / 2, this.cy + t.iy * M - M / 2);
      }
      this.bedHalf = 10;
    }
    this.stampRims(stamp);
    if (artAnvil) {
      const fr = this.scene.textures.getFrame('forge_px_anvil');
      for (const hm of this.hammers) stamp('forge_px_anvil', 0, hm.def.x - fr.width, hm.def.y - fr.height);
    }
  }

  /**
   * 整张钢板地面（FORGE.deck）：一行行铺嵌板，隔行整体错开半块；每块从 forge_px_deck 里随机挑一帧（左右相邻不重样），
   * 少数换成铁格栅（压着熔炼槽、传送带、拉杆的那几格不放格栅）。出到墙外的那一截被墙顶、墙面盖住
   */
  private stampDeck(stamp: (key: string, frame: number, wx: number, wy: number) => void): void {
    const D = FORGE.deck;
    const e = ART.get('forge_px_deck') as { frames?: number; grates?: number[] } | undefined;
    const n = e?.frames ?? 1;
    const grates = (e?.grates ?? []).filter((i) => i < n);
    const plates = Array.from({ length: n }, (_, i) => i).filter((i) => !grates.includes(i));
    if (plates.length === 0) return;
    const rng = new Rng(D.seed);
    const b = this.shape.bounds();
    const M = FORGE.molten.cell;
    const busy = (x0: number, y0: number, x1: number, y1: number) =>
      this.trough.some((t) => {
        const tx = this.cx + t.ix * M;
        const ty = this.cy + t.iy * M;
        return tx > x0 - M && tx < x1 + M && ty > y0 - M && ty < y1 + M;
      })
      || this.belts.some((t) => t.x1 > x0 && t.x0 < x1 && t.y1 > y0 && t.y0 < y1)
      || this.levers.some((l) => l.x > x0 - 40 && l.x < x1 + 40 && l.y > y0 - 40 && l.y < y1 + 40);
    for (let r = Math.floor((b.y0 - this.cy) / D.bayH); this.cy + r * D.bayH < b.y1; r++) {
      const y = this.cy + r * D.bayH;
      const shift = (((r % 2) + 2) % 2) * D.stagger;
      let last = -1;
      for (let c = Math.floor((b.x0 - this.cx - shift) / D.bayW); this.cx + c * D.bayW + shift < b.x1; c++) {
        const x = this.cx + c * D.bayW + shift;
        if (!this.shape.zones.some((z) => x < z.x1 && x + D.bayW > z.x0 && y < z.y1 && y + D.bayH > z.y0)) continue;
        const grate = grates.length > 0 && rng.next() < D.grateChance && !busy(x, y, x + D.bayW, y + D.bayH);
        const pool = grate ? grates : plates;
        let f = pool[Math.floor(rng.next() * pool.length)];
        for (let k = 0; k < 4 && f === last && pool.length > 1; k++) f = pool[Math.floor(rng.next() * pool.length)];
        stamp('forge_px_deck', f, x, y);
        if (grate) this.grateSpots.push({ x: x + D.bayW / 2, y: y + D.bayH / 2, phase: rng.next() * TAU });
        last = f;
      }
    }
  }

  /**
   * 一圈铁框（forge_px_frame：和机关井口同一种暗铁框 + 铜铆钉，九宫格的件，角、四条边各一帧，最后一帧是框里垫的钢板）。
   * x0..y1 = 框外沿的世界坐标；fill = 'plate' 时框里铺垫板，数字 = 框里填这个颜色（凹下去的槽床），不写就只画框
   */
  private stampFrame(
    rt: Phaser.GameObjects.RenderTexture,
    stamp: (key: string, frame: number, wx: number, wy: number, angle?: number, cropW?: number, cropH?: number) => void,
    x0: number, y0: number, x1: number, y1: number, fill?: 'plate' | number,
  ): void {
    const K = 'forge_px_frame';
    const e = ART.get(K) as { thick?: number[]; period?: number } | undefined;
    // 左、上、右、下四条框各多厚（屏幕像素）
    const [tl, tt, tr, tb] = (e?.thick ?? [8, 8, 8, 8]).map((v) => v * 2);
    const per = (e?.period ?? 12) * 2;
    const ix0 = x0 + tl;
    const iy0 = y0 + tt;
    const ix1 = x1 - tr;
    const iy1 = y1 - tb;
    if (typeof fill === 'number') rt.fill(fill, 1, Math.round((ix0 - rt.x) / 2), Math.round((iy0 - rt.y) / 2), Math.round((ix1 - ix0) / 2), Math.round((iy1 - iy0) / 2));
    if (fill === 'plate') {
      for (let y = iy0; y < iy1; y += per) {
        for (let x = ix0; x < ix1; x += per) stamp(K, 8, x, y, 0, Math.min(per, ix1 - x) / 2, Math.min(per, iy1 - y) / 2);
      }
    }
    for (let x = ix0; x < ix1; x += per) {
      const w = Math.min(per, ix1 - x) / 2;
      stamp(K, 1, x, y0, 0, w, tt / 2);
      stamp(K, 6, x, iy1, 0, w, tb / 2);
    }
    for (let y = iy0; y < iy1; y += per) {
      const h = Math.min(per, iy1 - y) / 2;
      stamp(K, 3, x0, y, 0, tl / 2, h);
      stamp(K, 4, ix1, y, 0, tr / 2, h);
    }
    stamp(K, 0, x0, y0, 0, tl / 2, tt / 2);
    stamp(K, 2, ix1, y0, 0, tr / 2, tt / 2);
    stamp(K, 5, x0, iy1, 0, tl / 2, tb / 2);
    stamp(K, 7, ix1, iy1, 0, tr / 2, tb / 2);
  }

  /**
   * 地上的固定机关收进框里（2026-11-29 Jacky 看了地板样板：「可以，接着做」）：
   * 传送带坐在一个凹下去的槽床里（暗色）、四周一圈铁框，连两头的滚筒一起框住；拉杆底下垫一块带框的钢板。
   * 熔炼槽自己的图就带同一种框（forge_px_trough）。没有框的图就什么都不做
   */
  private stampFixtureFrames(
    rt: Phaser.GameObjects.RenderTexture,
    stamp: (key: string, frame: number, wx: number, wy: number, angle?: number, cropW?: number, cropH?: number) => void,
  ): void {
    if (!this.has('forge_px_frame')) return;
    const F = FORGE.frames;
    for (const bt of this.belts) {
      const horiz = bt.dir === 'E' || bt.dir === 'W';
      const mx = horiz ? F.beltEnd : F.beltSide;
      const my = horiz ? F.beltSide : F.beltEnd;
      this.stampFrame(rt, stamp, bt.x0 - mx, bt.y0 - my, bt.x1 + mx, bt.y1 + my, F.bed);
    }
    for (const l of this.levers) {
      const x0 = Math.round((l.x - F.leverW / 2) / 2) * 2;
      const y0 = Math.round((l.y + F.leverDy - F.leverH / 2) / 2) * 2;
      this.stampFrame(rt, stamp, x0, y0, x0 + F.leverW, y0 + F.leverH, 'plate');
    }
  }

  /** 地面零碎（油污、焦痕、地格栅、补丁板）：撒在地砖上，躲开熔炼槽、传送带、铁砧、拉杆和墙边 */
  private stampDecals(stamp: (key: string, frame: number, wx: number, wy: number, angle?: number, cropW?: number) => void, rng: Rng, skip: readonly number[] = []): void {
    if (!this.has('forge_px_decal')) return;
    const n = ART.get('forge_px_decal')?.frames ?? 1;
    const frames = Array.from({ length: n }, (_, i) => i).filter((i) => !skip.includes(i));
    if (frames.length === 0) return;
    const M = FORGE.molten.cell;
    const tset = new Set(this.trough.map((t) => `${t.ix},${t.iy}`));
    const b = this.shape.bounds();
    let placed = 0;
    for (let tries = 0; placed < FORGE.decals.count && tries < FORGE.decals.count * 30; tries++) {
      const x = Math.round((b.x0 + rng.next() * (b.x1 - b.x0)) / 2) * 2;
      const y = Math.round((b.y0 + rng.next() * (b.y1 - b.y0)) / 2) * 2;
      if (this.shape.clearance(x, y) < 60) continue;
      if (tset.has(`${Math.round((x - this.cx) / M)},${Math.round((y - this.cy) / M)}`)) continue;
      if (this.belts.some((t) => x > t.x0 - 50 && x < t.x1 + 50 && y > t.y0 - 50 && y < t.y1 + 50)) continue;
      if (this.hammers.some((h) => Math.hypot(h.def.x - x, h.def.y - y) < 110)) continue;
      if (this.levers.some((l) => Math.hypot(l.x - x, l.y - y) < 90)) continue;
      stamp('forge_px_decal', frames[Math.floor(rng.next() * frames.length)], x - 32, y - 32);
      placed++;
    }
  }

  /** 警示钢边：沿每个会沉的工段和中厅的交界画一道（画在工段那一侧），一眼看出这块地板是单独能沉的 */
  private stampRims(stamp: (key: string, frame: number, wx: number, wy: number, angle?: number, cropW?: number) => void): void {
    if (!this.has('forge_px_rim')) return;
    const fr = this.scene.textures.getFrame('forge_px_rim', 0);
    const rw = fr.width * 2;
    const rh = fr.height * 2;
    const sinks = new Set(this.layout.sinkOrder);
    for (const z of this.shape.zones) {
      if (!sinks.has(z.id)) continue;
      for (const o of this.shape.zones) {
        if (sinks.has(o.id) || o === z) continue;
        const ox0 = Math.max(z.x0, o.x0);
        const ox1 = Math.min(z.x1, o.x1);
        const oy0 = Math.max(z.y0, o.y0);
        const oy1 = Math.min(z.y1, o.y1);
        if (z.y1 === o.y0 && ox1 > ox0) for (let x = ox0; x < ox1; x += rw) stamp('forge_px_rim', 0, x, z.y1 - rh, 0, x + rw > ox1 ? (ox1 - x) / 2 : undefined);
        if (z.y0 === o.y1 && ox1 > ox0) for (let x = ox0; x < ox1; x += rw) stamp('forge_px_rim', 0, x, z.y0, 0, x + rw > ox1 ? (ox1 - x) / 2 : undefined);
        // 竖的交界：转 90°（顺时针：图在落点的左下方）
        if (z.x1 === o.x0 && oy1 > oy0) for (let y = oy0; y + rw <= oy1 + 1; y += rw) stamp('forge_px_rim', 0, z.x1, y, 90);
        if (z.x0 === o.x1 && oy1 > oy0) for (let y = oy0; y + rw <= oy1 + 1; y += rw) stamp('forge_px_rim', 0, z.x0 + rh, y, 90);
      }
    }
  }

  /**
   * 墙后的重型机器（第二批）：北墙后面一排（底边藏在墙面后面、从墙顶露出来），东西墙外再摆几台。
   * 冲压机、坩埚、蒸汽泵播逐帧动画（PixelLab 逐帧画的），高炉、零件架不动
   */
  private placeMachines(rng: Rng): void {
    for (const m of this.machines) m.s.destroy();
    this.machines = [];
    const kinds = ['press', 'tower', 'crucible', 'rack', 'pump'].map((k) => `forge_px_mach_${k}`).filter((id) => this.has(id));
    if (kinds.length === 0) return;
    const sc = this.scene;
    const add = (id: string, x: number, bottom: number) => {
      const anim = sc.anims.exists(`${id}:loop`);
      const s = anim ? sc.add.sprite(snap(x), snap(bottom), id) : sc.add.image(snap(x), snap(bottom), id);
      s.setOrigin(0.5, 1).setScale(2).setDepth(-9.5);
      if (anim) {
        const sp = s as Phaser.GameObjects.Sprite;
        sp.play({ key: `${id}:loop`, startFrame: Math.floor(rng.next() * 4) });
        sp.anims.timeScale = 0.85 + rng.next() * 0.3;
      }
      const h = s.displayHeight;
      const light = id.endsWith('crucible') ? { x, y: bottom - h * 0.25, r: 220 } : id.endsWith('tower') ? { x, y: bottom - h * 0.12, r: 170 } : undefined;
      this.machines.push({ s, light });
    };
    let k = Math.floor(rng.next() * kinds.length);
    // 墙面 + 墙顶有多高：机器底边往墙后挪这么多（留 24 像素压在墙顶下面，不露底）
    const tex = this.scene.textures;
    const wf = this.has('forge_px_wall') ? tex.getFrame('forge_px_wall', 0).height * 2 : WALL_FACE;
    const capH = this.has('forge_px_cap') ? tex.getFrame('forge_px_cap', 0).height * 2 : CAP;
    const behind = wf + capH - 24;
    for (const e of this.shape.outer) {
      const x0 = Math.min(e.ax, e.bx);
      const x1 = Math.max(e.ax, e.bx);
      const y0 = Math.min(e.ay, e.by);
      const y1 = Math.max(e.ay, e.by);
      if (e.ny === 1 && x1 - x0 >= 400) {
        // 北墙后面：每 300–420 像素一台，底边落在墙顶后沿（站在墙后的平台上，整台从墙顶上露出来）
        for (let x = x0 + 150 + rng.next() * 60; x < x1 - 120; x += 300 + rng.next() * 120) add(kinds[k++ % kinds.length], x, y0 - behind);
      } else if (e.nx !== 0 && y1 - y0 >= 600) {
        // 东西墙外：离墙 140，竖着每 450–600 一台
        const x = e.nx === 1 ? x0 - 150 : x0 + 150;
        for (let y = y0 + 300 + rng.next() * 100; y < y1; y += 450 + rng.next() * 150) add(kinds[k++ % kinds.length], x, y);
      }
    }
  }

  /** 北墙墙面（立柱周期平铺）+ 熔炉口 + 墙顶（北墙顶上、南墙、东西墙转 90°，警示条朝场内） */
  private stampWalls(rt: Phaser.GameObjects.RenderTexture, artWall: boolean, artCap: boolean, rng: Rng): void {
    const stamp = this.stamper(rt);
    const tex = this.scene.textures;
    const wallFr = artWall ? tex.getFrame('forge_px_wall', 0) : null;
    const WF = wallFr ? wallFr.height * 2 : WALL_FACE;
    const nWall = artWall ? ((ART.get('forge_px_wall')?.frames) ?? 1) : 0;
    const capFr = artCap ? tex.getFrame('forge_px_cap', 0) : null;
    const cw = capFr ? capFr.width * 2 : 0;
    const ch = capFr ? capFr.height * 2 : 0;
    for (const e of this.shape.outer) {
      const x0 = Math.min(e.ax, e.bx);
      const x1 = Math.max(e.ax, e.bx);
      const y0 = Math.min(e.ay, e.by);
      const y1 = Math.max(e.ay, e.by);
      if (e.ny === 1) {
        if (wallFr) {
          const tw = wallFr.width * 2;
          for (let x = x0; x < x1; x += tw) stamp('forge_px_wall', Math.floor(rng.next() * nWall), x, y0 - WF, 0, x + tw > x1 ? (x1 - x) / 2 : undefined);
        }
        if (capFr) for (let x = x0; x < x1; x += cw) stamp("forge_px_cap", 0, x, y0 - WF - ch, 0, x + cw > x1 ? (x1 - x) / 2 : undefined);
      } else if (capFr && e.ny === -1) {
        // 南墙：转 180°，警示条朝上（场内）；转过以后图在落点的左上方。最后一块对齐到墙的尽头（不伸出去）
        for (const x of runs(x0, x1, cw)) stamp('forge_px_cap', 0, x + cw, y0 + ch, 180);
      } else if (capFr && e.nx !== 0) {
        // 东西墙：两头是房间的凸角时多铺一截，盖住北墙墙面侧边和墙顶的那个角（上头）、南墙墙顶的那个角（下头）
        const top = this.cornerAt(x0, y0, 1, e.nx) ? WF + ch : 0;
        const bot = this.cornerAt(x0, y1, -1, e.nx) ? ch : 0;
        for (const y of runs(y0 - top, y1 + bot, cw)) {
          // 西墙（场在右边）：逆时针转 90°，警示条朝右，图在落点的右上方；东墙：顺时针转 90°，警示条朝左，图在落点的左下方
          if (e.nx === 1) stamp('forge_px_cap', 0, x0 - ch, y + cw, -90);
          else stamp('forge_px_cap', 0, x0 + ch, y, 90);
        }
      }
    }
    if (this.has('forge_px_furnace')) {
      const fr = tex.getFrame('forge_px_furnace');
      for (const f of this.furnaces) stamp('forge_px_furnace', 0, f.x - fr.width, f.wallY - fr.height * 2);
    }
  }

  /**
   * 竖墙的这一头是不是房间的凸角：(x, y) 上有一段横的外墙（ny = 北墙 1 / 南墙 -1），而且它往场内那一侧（nx）伸出去。
   * 凸角那块（竖墙墙顶和横墙之间）没人盖，要竖墙墙顶多铺一截；凹角（拐进来的角）不用
   */
  private cornerAt(x: number, y: number, ny: number, nx: number): boolean {
    return this.shape.outer.some((h) => h.ny === ny && h.ay === y
      && ((h.ax === x && Math.sign(h.bx - h.ax) === nx) || (h.bx === x && Math.sign(h.ax - h.bx) === nx)));
  }

  /** 会动的：传送带（按帧换图的平铺精灵，每条带按宽度并排几条）、锤头和连杆、天花板喷口、拉杆 */
  private makeSprites(): void {
    const sc = this.scene;
    for (const s of this.beltSprites) s.s.destroy();
    for (const s of this.beltEnds) s.s.destroy();
    this.beltSprites = [];
    this.beltEnds = [];
    this.belts.forEach((bt, i) => {
      const horiz = bt.dir === 'E' || bt.dir === 'W';
      const id = horiz ? 'forge_px_belt_h' : 'forge_px_belt_v';
      if (!this.has(id)) return;
      const e = ART.get(id);
      const fr = sc.textures.getFrame(id, 0);
      const lane = (horiz ? fr.height : fr.width) * 2;
      const across = horiz ? bt.y1 - bt.y0 : bt.x1 - bt.x0;
      const n = Math.max(1, Math.round(across / lane));
      for (let k = 0; k < n; k++) {
        const x = horiz ? bt.x0 : bt.x0 + k * lane;
        const y = horiz ? bt.y0 + k * lane : bt.y0;
        const w = horiz ? bt.x1 - bt.x0 : lane;
        const h = horiz ? lane : bt.y1 - bt.y0;
        const s = sc.add.tileSprite(snap(x), snap(y), w, h, id, 0).setOrigin(0).setTileScale(2).setDepth(-8);
        this.beltSprites.push({ s, belt: i, n: e?.frames ?? 1, fps: e?.fps ?? 30, rev: bt.dir === 'W' || bt.dir === 'N' });
        // 两头收口：一根横跨带子的滚筒压在尽头上（横带用竖的滚筒，竖带用横的）
        const rid = horiz ? 'forge_px_roller_v' : 'forge_px_roller_h';
        if (this.has(rid)) {
          const ends = horiz ? [[x, y + h / 2], [x + w, y + h / 2]] : [[x + w / 2, y], [x + w / 2, y + h]];
          for (const [ex, ey] of ends) this.beltEnds.push({ s: sc.add.image(snap(ex), snap(ey), rid).setScale(2).setDepth(-7.9), belt: i });
        }
      }
    });
    this.hammerArt = [];
    if (this.has('forge_px_hammer') && this.has('forge_px_rod')) {
      for (const _ of this.hammers) {
        const head = sc.add.image(0, 0, 'forge_px_hammer').setOrigin(0.5, 1).setScale(2).setDepth(DEPTH.actors + 1.21);
        const rodFr = sc.textures.getFrame('forge_px_rod');
        const rod = sc.add.tileSprite(0, 0, rodFr.width * 2, 1600, 'forge_px_rod').setOrigin(0.5, 1).setTileScale(2).setDepth(DEPTH.actors + 1.2);
        this.hammerArt.push({ head, rod });
      }
    }
    this.ventArt = this.has('forge_px_vent')
      ? this.vents.map((v) => sc.add.image(snap(v.def.x), snap(v.def.y - 300), 'forge_px_vent').setScale(2).setDepth(DEPTH.actors + 1.25))
      : [];
    this.leverArt = this.has('forge_px_lever')
      ? this.levers.map((l) => sc.add.sprite(snap(l.x), snap(l.y + 6), 'forge_px_lever', 0).setOrigin(0.5, 1).setScale(2).setDepth(ysort(l.y)))
      : [];
  }

  /** 一段边：朝南的（北墙，ny = 1）画墙面；其余画墙顶 */
  private drawEdge(g: Phaser.GameObjects.Graphics, e: Edge, rng: Rng, artWall = false, artCap = false): void {
    const x0 = Math.min(e.ax, e.bx);
    const x1 = Math.max(e.ax, e.bx);
    const y0 = Math.min(e.ay, e.by);
    const y1 = Math.max(e.ay, e.by);
    if (e.ny === 1) {
      // 北墙：墙面从墙脚往上 WALL_FACE，横着几道铁箍，顶上一条墙顶；墙后每隔一段一个熔炉口（打暗红光）
      if (!artWall) {
        g.fillStyle(C.wallFace, 1).fillRect(x0, y0 - WALL_FACE, x1 - x0, WALL_FACE);
        g.fillStyle(C.wallBand, 1);
        for (const k of [0.25, 0.55, 0.8]) g.fillRect(x0, y0 - WALL_FACE * k, x1 - x0, 6);
        g.fillStyle(C.seam, 1);
        for (let x = x0 + 64; x < x1; x += 128) g.fillRect(x, y0 - WALL_FACE, 3, WALL_FACE);
      }
      if (!artCap) g.fillStyle(C.wallTop, 1).fillRect(x0 - CAP, y0 - WALL_FACE - CAP, x1 - x0 + CAP * 2, CAP);
      g.fillStyle(0x000000, 0.35).fillRect(x0, y0, x1 - x0, 10);
      for (let x = x0 + 300 + rng.next() * 200; x < x1 - 200; x += 520 + rng.next() * 240) {
        if (!this.has('forge_px_furnace')) {
          g.fillStyle(C.capEdge, 1).fillRect(x - 46, y0 - WALL_FACE + 26, 92, 64);
          g.fillStyle(C.furnace, 1).fillRect(x - 38, y0 - WALL_FACE + 34, 76, 48);
        }
        this.furnaces.push({ x: Math.round(x / 2) * 2, y: y0 - WALL_FACE * 0.55, wallY: y0, phase: rng.next() * TAU });
      }
    } else if (artCap) {
      // 有墙顶的图：stampWalls 里盖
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

  /** (x, y) 头顶上最近那面北墙（朝南的外墙）离它多远；头顶上没有北墙 = Infinity */
  northWallDist(x: number, y: number): number {
    let best = Infinity;
    for (const e of this.shape.outer) {
      if (e.ny !== 1) continue;
      if (x < Math.min(e.ax, e.bx) || x > Math.max(e.ax, e.bx) || e.ay > y) continue;
      best = Math.min(best, y - e.ay);
    }
    return best;
  }

  /** 怪往哪儿走（凸的布局没有流场，返回 null = 照旧直线追） */
  steer(x: number, y: number): { x: number; y: number; direct: boolean } | null {
    return this.flow ? this.flow.steer(x, y) : null;
  }

  /** 站在 (x, y) 被传送带带着的速度 */
  belt(x: number, y: number): { vx: number; vy: number } {
    return beltPush(this.liveBelts(), x, y, FORGE.belt.speed);
  }

  /** 这块区域上的机关现在转不转（没沉、也不在往上升） */
  zoneOn(id: string): boolean {
    const ph = this.floors.phase(id);
    return id === '' || ph === 'up' || ph === 'warn';
  }

  private liveBelts(): BeltDef[] {
    return this.belts.filter((_, i) => this.zoneOn(this.beltZone[i]));
  }

  /** BOSS 进场：铁水开始往槽里灌（只灌一次） */
  startMolten(): void {
    if (this.moltenT < 0) this.moltenT = 0;
  }

  /** 铁水灌了几成（0–1；画地面变暖的光用） */
  get moltenFill(): number {
    if (this.moltenT < 0 || this.trough.length === 0) return 0;
    const maxD = Math.max(...this.trough.map((t) => t.d)) + 1;
    return Math.min(1, (this.moltenT * FORGE.molten.flowSpeed) / FORGE.molten.cell / maxD);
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
  update(dt: number, kx: number, ky: number, speed: number, now: number, knightR = 22): ForgeEvents {
    this.t += dt;
    const floor = this.floors.update(dt, now);
    const lever = this.floors.touchLever(kx, ky, FORGE.floor.leverRadius + knightR);
    // 刚被拉杆拉的那块，这一帧也算开始预警
    if (lever >= 0 && !floor.warn.includes(this.levers[lever].zone)) floor.warn.push(this.levers[lever].zone);
    for (const id of floor.sink) {
      this.shape.setZone(id, false);
      // 那块上的机关停下、回到等待；蒸汽散掉
      this.hammers.forEach((h, i) => {
        if (this.hammerZone[i] === id) h.cycle.reset();
      });
      this.vents.forEach((v, i) => {
        if (this.ventZone[i] !== id) return;
        v.cycle.reset();
        this.puffs[i].length = 0;
      });
    }
    for (const id of floor.up) this.shape.setZone(id, true);
    const ev: ForgeEvents = { flood: [], floor, lever, slams: [], warns: [], hiss: [], bursts: [] };
    if (this.moltenT >= 0) this.moltenT += dt;
    if (!this.calm || this.flood.cycle.phase !== 'idle') ev.flood = this.flood.update(dt);
    this.mistDrift += dt;
    if (this.flow) {
      this.flowT -= dt;
      if (this.flowT <= 0) {
        this.flowT = FORGE.flow.updateSec;
        this.flow.update(kx, ky);
      }
    }
    for (let hi = 0; hi < this.hammers.length; hi++) {
      const h = this.hammers[hi];
      if (!this.zoneOn(this.hammerZone[hi])) continue;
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
      if (!this.zoneOn(this.ventZone[i])) return;
      const entered = this.calm && v.cycle.phase === 'idle' ? [] : v.update(dt);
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
  render(kx: number, ky: number): void {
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
    for (const bs of this.beltSprites) {
      const on = this.zoneOn(this.beltZone[bs.belt]);
      bs.s.setVisible(on);
      if (!on) continue;
      const f = Math.floor(this.t * bs.fps) % bs.n;
      bs.s.setFrame(bs.rev ? bs.n - 1 - f : f);
    }
    for (const be of this.beltEnds) be.s.setVisible(this.zoneOn(this.beltZone[be.belt]));
    for (const b of this.beltSprites.length > 0 ? [] : this.liveBelts()) {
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
    for (let hi = 0; hi < this.hammers.length; hi++) {
      const hm = this.hammers[hi];
      const { x, y } = hm.def;
      if (!near(x, y) || !this.zoneOn(this.hammerZone[hi])) {
        this.hammerArt[hi]?.head.setVisible(false);
        this.hammerArt[hi]?.rod.setVisible(false);
        continue;
      }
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
      const art = this.hammerArt[hi];
      if (art) {
        // 锤头砸地那一面落在铁砧中间；连杆从锤头顶上一直伸到画面外
        const by = snap(y + 8 - h * H.hang - lift);
        art.head.setPosition(snap(x), by).setVisible(true);
        // 连杆从锤头顶上伸到天花板（铁砧上方 FORGE.hammer.ceiling 像素），不横穿整个屏幕
        const rodBottom = by - art.head.displayHeight + 12;
        const rodH = Math.max(0, Math.round((rodBottom - (y - H.ceiling)) / 2) * 2);
        art.rod.setPosition(snap(x), rodBottom).setSize(art.rod.width, rodH).setVisible(rodH > 0);
        continue;
      }
      air.fillStyle(C.rod, 1).fillRect(x - 12, hy - 1200, 24, 1200 - 30);
      air.fillStyle(0x000000, 1).fillRect(x - 64, hy - 44, 128, 78);
      air.fillStyle(C.hammerDark, 1).fillRect(x - 62, hy - 42, 124, 74);
      air.fillStyle(C.hammer, 1).fillRect(x - 62, hy - 42, 124, 52);
      air.fillStyle(0xb8bac2, 1).fillRect(x - 62, hy - 42, 124, 6);
      air.fillStyle(C.rod, 1).fillRect(x - 30, hy - 56, 60, 16);
    }

    // 蒸汽：一团团浅灰圆，按像素层画（落在美术像素格上）
    this.vents.forEach((v, i) => {
      const on = this.zoneOn(this.ventZone[i]);
      this.ventArt[i]?.setVisible(on);
      if (!near(v.def.x, v.def.y) || !on) return;
      // 天花板上的喷口（没有图时的占位：一个暗色圆罩，挂在头顶）
      if (!this.ventArt[i]) {
        air.fillStyle(0x000000, 1).fillCircle(v.def.x, v.def.y - 300, 30);
        air.fillStyle(C.rod, 1).fillCircle(v.def.x, v.def.y - 300, 26);
        air.fillStyle(C.capEdge, 1).fillCircle(v.def.x, v.def.y - 296, 14);
      }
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
    this.drawMolten(g, near);
    this.drawFloors(g);
    this.drawLevers(g);
    this.drawMist(kx, ky);
    for (const l of this.layers) l.render();
  }

  /**
   * 升降地板的占位：预警时边缘一圈洋红虚线（越到最后闪得越快）+ 地板一暗一亮地抖；沉下去是一个坑（最外一圈黑、里面暗红发光的铁水、
   * 中间一块沉在底下的暗钢板）；升回来时坑一圈圈收小。正式图是逐帧画的下沉动画
   */
  private drawFloors(g: Phaser.GameObjects.Graphics): void {
    const cam = this.scene.cameras.main;
    for (const z of this.shape.zones) {
      const ph = this.floors.phase(z.id);
      if (ph === 'up') continue;
      if (z.x1 < cam.scrollX - 100 || z.x0 > cam.scrollX + cam.width + 100 || z.y1 < cam.scrollY - 100 || z.y0 > cam.scrollY + cam.height + 100) continue;
      const k = this.floors.progress(z.id);
      const w = z.x1 - z.x0;
      const h = z.y1 - z.y0;
      if (ph === 'warn') {
        const hz = 3 + 9 * k;
        const on = Math.sin(this.t * hz * TAU) > 0;
        // 整块一暗一亮（人在工段深处也看得到；GameScene 另外让镜头跟着抖）+ 边缘两圈洋红虚线
        g.fillStyle(0x000000, on ? 0.28 + 0.22 * k : 0.06).fillRect(z.x0, z.y0, w, h);
        const a = (on ? 0.9 : 0.45) * FEEL.telegraph.alphaMul + 0.3 * k;
        this.dashedRect(g, z.x0 + 10, z.y0 + 10, w - 20, h - 20, COLORS.danger, a);
        this.dashedRect(g, z.x0 + 70, z.y0 + 70, w - 140, h - 140, COLORS.danger, a * 0.6);
        continue;
      }
      // 沉着 / 升着：整块地板一起往下沉——四周露出一圈发光的缝，板子越沉越暗、缝越宽；升回来反过来
      const d = ph === 'sunk' ? Math.min(1, k * 4) : 1 - k;
      const gap = 30 + 90 * d;
      g.fillStyle(C.pitDark, 1).fillRect(z.x0, z.y0, w, h);
      g.fillStyle(C.pitGlow, 1).fillRect(z.x0 + 8, z.y0 + 8, w - 16, h - 16);
      g.fillStyle(C.pitHot, 1).fillRect(z.x0 + 8, z.y0 + 8, w - 16, Math.max(4, gap * 0.35));
      const plate = Phaser.Display.Color.Interpolate.ColorWithColor(
        Phaser.Display.Color.ValueToColor(C.floor), Phaser.Display.Color.ValueToColor(C.pitPlate), 100, Math.round(d * 100));
      g.fillStyle(Phaser.Display.Color.GetColor(plate.r, plate.g, plate.b), 1).fillRect(z.x0 + gap, z.y0 + gap, w - gap * 2, h - gap * 2);
      // 板子上沿被铁水照亮的一条
      g.fillStyle(C.pitHot, 0.6 + 0.4 * d).fillRect(z.x0 + gap, z.y0 + gap, w - gap * 2, 4);
    }
  }

  /**
   * 铁水：前沿沿着槽一格格往前流（走到的格子灌满，最前面那格按流进去多少画一截），
   * 灌满的格子里按像素一闪一闪（每 0.1 秒换一次亮点的位置），不是整块平移或淡入
   */
  private drawMolten(g: Phaser.GameObjects.Graphics, near: (x: number, y: number) => boolean): void {
    if (this.moltenT < 0) return;
    const M = FORGE.molten;
    const front = (this.moltenT * M.flowSpeed) / M.cell;
    const step = Math.floor(this.t * 10);
    const half = M.cell / 2;
    const inner = this.bedHalf;
    const full = new Set<string>();
    for (const c of this.trough) if (front - c.d >= 1) full.add(`${c.ix},${c.iy}`);
    for (const c of this.trough) {
      const f = Math.min(1, front - c.d);
      if (f <= 0) continue;
      const x = this.cx + c.ix * M.cell;
      const y = this.cy + c.iy * M.cell;
      if (!near(x, y)) continue;
      if (f < 1) {
        // 前沿那一格：一小团往外长
        const r = Math.max(2, Math.round((inner * f) / 2) * 2);
        g.fillStyle(C.molten0, 1).fillRect(x - r, y - r, r * 2, r * 2);
        continue;
      }
      // 灌满的格子往相邻也灌满的格子那边连过去，整条沟是连着的
      const L = full.has(`${c.ix - 1},${c.iy}`) ? half : inner;
      const R = full.has(`${c.ix + 1},${c.iy}`) ? half : inner;
      const U = full.has(`${c.ix},${c.iy - 1}`) ? half : inner;
      const D = full.has(`${c.ix},${c.iy + 1}`) ? half : inner;
      g.fillStyle(C.molten0, 1).fillRect(x - L, y - U, L + R, U + D);
      // 中间一道细亮线（顺着沟的方向）；暗红为底，骑士的热光仍是场上最亮的
      g.fillStyle(C.molten1, 1);
      if (L === half || R === half) g.fillRect(x - L, y - 2, L + R, 4);
      if (U === half || D === half) g.fillRect(x - 2, y - U, 4, U + D);
      // 零星亮点：每格 3 个，按格子坐标和时间步换位置（逐帧变，不是整块挪）
      for (let i = 0; i < 3; i++) {
        if (hash(c.ix * 7 + i, c.iy * 13 + step, 77) > 0.55) continue;
        const px = x - inner + 4 + Math.floor((hash(c.ix * 3 + i, c.iy + step, 5) * (inner * 2 - 8)) / 2) * 2;
        const py = y - inner + 4 + Math.floor((hash(c.iy * 5 + i, c.ix * 3 + step, 91) * (inner * 2 - 8)) / 2) * 2;
        g.fillStyle(i === 0 ? C.molten3 : C.molten2, 1).fillRect(px, py, 2, 2);
      }
    }
  }

  /** 满地低雾的几档浓度图（按美术像素生成的噪声，阈值越低雾越满），切档 = 一格格多出雾 */
  private makeMist(): Phaser.GameObjects.TileSprite | null {
    // 320 美术像素一张（屏幕上 640），一屏最多重复两次，看不出拼贴
    const size = 320;
    const steps = FORGE.flood.steps;
    for (let k = 1; k <= steps; k++) {
      const key = `forge_mist_${k}`;
      if (this.scene.textures.exists(key)) continue;
      const tex = this.scene.textures.createCanvas(key, size, size);
      if (!tex) return null;
      const ctx = tex.getContext();
      const img = ctx.createImageData(size, size);
      // 门槛：第 1 档只有最浓的几团，最后一档铺一半左右（一团一团的，中间留空，不糊成一片）
      const thr = 0.64 - (0.2 * k) / steps;
      for (let y = 0; y < size; y++) {
        for (let x = 0; x < size; x++) {
          let v = 0;
          for (const [n, w] of [[5, 0.5], [10, 0.3], [20, 0.2]] as const) {
            const fx = (x / size) * n;
            const fy = (y / size) * n;
            const x0 = Math.floor(fx);
            const y0 = Math.floor(fy);
            const sm = (t: number) => t * t * (3 - 2 * t);
            const at = (i: number, j: number) => hash(((i % n) + n) % n, ((j % n) + n) % n, 300 + n);
            const a = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * sm(fx - x0);
            const b = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * sm(fx - x0);
            v += (a + (b - a) * sm(fy - y0)) * w;
          }
          const o = (y * size + x) * 4;
          const on = v > thr;
          // 两层：浓的地方实、边上一圈按棋盘格抖点（像素画的过渡）
          const edge = !on && v > thr - 0.05 && (x + y) % 2 === 0;
          img.data[o] = (C.mist >> 16) & 255;
          img.data[o + 1] = (C.mist >> 8) & 255;
          img.data[o + 2] = C.mist & 255;
          img.data[o + 3] = on || edge ? 255 : 0;
        }
      }
      ctx.putImageData(img, 0, 0);
      tex.refresh();
      tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
    }
    const { width, height } = this.scene.scale;
    return this.scene.add.tileSprite(0, 0, width, height, 'forge_mist_1')
      .setOrigin(0).setScrollFactor(0).setTileScale(2).setDepth(DEPTH.actors + 1.3).setAlpha(0.65).setVisible(false);
  }

  /** 骑士身边那一圈不盖雾（反向遮罩：画了的地方不显示雾），不然看不到自己在哪 */
  private mistMaskG: Phaser.GameObjects.Graphics | null = null;
  private mistClear(kx: number, ky: number): void {
    const m = this.mistSprite;
    if (!m) return;
    if (!this.mistMaskG) {
      this.mistMaskG = this.scene.make.graphics({ x: 0, y: 0 }, false).setScrollFactor(0);
      m.setMask(this.mistMaskG.createGeometryMask().setInvertAlpha(true));
    }
    const cam = this.scene.cameras.main;
    const sx = Math.round((kx - cam.scrollX) / 2) * 2;
    const sy = Math.round((ky - 20 - cam.scrollY) / 2) * 2;
    // 按 2 像素一格的台阶画一个圆（像素画的圆边）
    const r = 120;
    const g = this.mistMaskG.clear().fillStyle(0xffffff, 1);
    for (let dy = -r; dy < r; dy += 8) {
      const w = Math.round(Math.sqrt(Math.max(0, r * r - (dy + 4) * (dy + 4))) / 2) * 2;
      g.fillRect(sx - w, sy + dy, w * 2, 8);
    }
  }

  private drawMist(kx: number, ky: number): void {
    const m = this.mistSprite;
    if (!m) return;
    this.mistClear(kx, ky);
    const lv = this.flood.level;
    const k = Math.ceil(lv * FORGE.flood.steps);
    m.setVisible(k > 0);
    if (k <= 0) return;
    m.setTexture(`forge_mist_${k}`);
    const cam = this.scene.cameras.main;
    // 跟着地面滚（按 2 像素对齐），再慢慢飘
    m.tilePositionX = Math.round(cam.scrollX / 2 + this.mistDrift * 6);
    m.tilePositionY = Math.round(cam.scrollY / 2 - this.mistDrift * 2);
  }

  /** 拉杆：一根铜柄（拉过、冷却中是倒下的暗色），地上一条管线连到它管的那块区域 */
  private drawLevers(g: Phaser.GameObjects.Graphics): void {
    this.levers.forEach((l, i) => {
      const z = this.shape.zone(l.zone);
      if (z) {
        const tx = Math.max(z.x0 + 40, Math.min(z.x1 - 40, l.x));
        const ty = Math.max(z.y0 + 40, Math.min(z.y1 - 40, l.y));
        g.fillStyle(C.leverPipe, 1);
        g.fillRect(Math.min(l.x, tx) - 4, l.y - 4, Math.abs(tx - l.x) + 8, 8);
        g.fillRect(tx - 4, Math.min(l.y, ty) - 4, 8, Math.abs(ty - l.y) + 8);
      }
      const cd = this.floors.leverCd[i];
      const spr = this.leverArt[i];
      if (spr) {
        // 拉了以后按 12 帧/秒播到最后一帧停住（手柄倒下），冷却完回到第 0 帧
        const n = spr.texture.frameTotal - 1;
        const since = FORGE.floor.leverCooldownSec - cd;
        spr.setFrame(cd > 0 ? Math.min(n - 1, Math.floor(since * 12)) : 0);
        return;
      }
      g.fillStyle(0x000000, 1).fillRect(l.x - 14, l.y - 6, 28, 14);
      g.fillStyle(C.leverDark, 1).fillRect(l.x - 12, l.y - 4, 24, 10);
      // 柄：能拉的时候竖着、亮；拉过倒向一边、暗
      if (cd > 0) {
        g.fillStyle(C.leverDark, 1).fillRect(l.x - 2, l.y - 10, 26, 6);
      } else {
        g.fillStyle(0x000000, 1).fillRect(l.x - 5, l.y - 44, 10, 42);
        g.fillStyle(C.lever, 1).fillRect(l.x - 3, l.y - 42, 6, 38).fillCircle(l.x, l.y - 44, 7);
      }
    });
  }

  private dashedRect(g: Phaser.GameObjects.Graphics, x: number, y: number, w: number, h: number, color: number, alpha: number): void {
    const T = FEEL.telegraph;
    const step = T.dash + T.gap;
    const t = T.width;
    g.fillStyle(color, Math.min(1, alpha));
    for (let d = 0; d < w; d += step) {
      const len = Math.min(T.dash, w - d);
      g.fillRect(x + d, y, len, t).fillRect(x + d, y + h - t, len, t);
    }
    for (let d = 0; d < h; d += step) {
      const len = Math.min(T.dash, h - d);
      g.fillRect(x, y + d, t, len).fillRect(x + w - t, y + d, t, len);
    }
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
      // 会沉的区域不摆物件（沉下去时会悬在坑上）
      const z = this.shape.zoneAt(x, y);
      if (z && this.layout.sinkOrder.includes(z.id)) continue;
      // 也别贴着会沉的工段摆（沉下去会悬在坑边）
      const m = 150;
      if (this.shape.zones.some((q) => this.layout.sinkOrder.includes(q.id) && x > q.x0 - m && x < q.x1 + m && y > q.y0 - m && y < q.y1 + m)) continue;
      if (this.levers.some((l) => Math.hypot(l.x - x, l.y - y) < 160)) continue;
      if (this.belts.some((t) => x > t.x0 - 90 && x < t.x1 + 90 && y > t.y0 - 90 && y < t.y1 + 90)) continue;
      if (this.hammers.some((h) => Math.hypot(h.def.x - x, h.def.y - y) < FORGE.hammer.radius + 80)) continue;
      return { x, y };
    }
    return null;
  }

  /** 固定的灯在地上的位置（墙后的熔炉口按墙脚算、会发光的机器）：箱子、油桶的落影背着它倒 */
  fixedLights(): FixedLight[] {
    const out: FixedLight[] = this.furnaces.map((f) => ({ x: f.x, y: f.wallY, r: FORGE.furnaceLight.radius, a: FORGE.furnaceLight.k }));
    for (const m of this.machines) if (m.light) out.push({ x: m.light.x, y: m.light.y, r: m.light.r, a: FORGE.machineLight.k });
    return out;
  }

  /** 光：墙后熔炉口的暗红光（一明一暗）、刚砸完的锤子一闪 */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    const FL = FORGE.furnaceLight;
    for (const f of this.furnaces) add(f.x, f.y, FL.radius, C.furnace, FL.k + 0.12 * Math.sin(this.t * 2.3 + f.phase) + 0.06 * Math.sin(this.t * 7.1 + f.phase * 2));
    for (const f of this.flashes) add(f.x, f.y, 300, 0xfff0d0, f.t / 0.25);
    // 铁格栅底下透上来的暗红（只算镜头附近的）
    const GL = FORGE.deck.grateLight;
    const cam = this.scene.cameras.main;
    for (const s of this.grateSpots) {
      if (s.x < cam.scrollX - 300 || s.x > cam.scrollX + cam.width + 300 || s.y < cam.scrollY - 300 || s.y > cam.scrollY + cam.height + 300) continue;
      add(s.x, s.y, GL.radius, GL.color, GL.k * (0.85 + 0.15 * Math.sin(this.t * 1.7 + s.phase)));
    }
    for (const m of this.machines) if (m.light) add(m.light.x, m.light.y, m.light.r, C.furnace, FORGE.machineLight.k + 0.1 * Math.sin(this.t * 3.1 + m.light.x));
    // 铁水槽：灌满的格子每几格一盏暖光；灌了以后中厅再铺几盏大而淡的暖光（地面整体变暖，压在骑士的光下面）
    if (this.moltenT >= 0) {
      const M = FORGE.molten;
      const front = (this.moltenT * M.flowSpeed) / M.cell;
      for (const c of this.trough) {
        if (front - c.d < 1 || (c.ix + c.iy) % M.lightEvery !== 0) continue;
        add(this.cx + c.ix * M.cell, this.cy + c.iy * M.cell, M.lightRadius, C.molten1, M.lightK * (0.85 + 0.15 * Math.sin(this.t * 3 + c.ix)));
      }
      const fill = this.moltenFill;
      const c0 = this.shape.zone('c');
      if (c0) for (let x = c0.x0 + M.warm.every / 2; x < c0.x1; x += M.warm.every) for (let y = c0.y0 + M.warm.every / 2; y < c0.y1; y += M.warm.every) add(x, y, M.warm.radius, C.molten1, M.warm.k * fill);
    }
    // 沉下去的区域：坑里的铁水往上照（暗红，几盏铺开）
    for (const z of this.shape.zones) {
      const ph = this.floors.phase(z.id);
      if (ph !== 'sunk' && ph !== 'rise') continue;
      const k = ph === 'sunk' ? Math.min(1, this.floors.progress(z.id) * 4) : 1 - this.floors.progress(z.id);
      for (let x = z.x0 + 400; x < z.x1; x += 700) for (let y = z.y0 + 400; y < z.y1; y += 700) add(x, y, 520, C.pitGlow, 0.7 * k);
    }
  }
}

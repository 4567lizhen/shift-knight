/**
 * 第二关锻造室 THE FORGE：场地、三样机关的灰盒（代码画的占位，美术定了再换图）。
 * GameScene 只在第二关建它，问它：场地形状（shape）、怪往哪儿走（steer）、骑士被砸飞带着走多少（carry）、
 * 这一帧哪台锤砸下来了（update 的返回值）。画面全在这里：地面、平台的边（护栏、侧面、墩子）、铁砧、吊着的锤子、预警圈、蒸汽；
 * 地图外的铁水湖在 forgeSea.ts。2026-11-29 Jacky 定第二关不要墙（场地是铁水湖上的钢平台），北墙、墙顶、炉口、墙后的机器都拿掉了。
 * 规则在 src/rules/forge.ts / arenaShape.ts / flowField.ts，数在 src/data/forge.ts，都是假设。
 */
import Phaser from 'phaser';
import { FORGE, FORGE_LAYOUTS, type ForgeLayout } from '../data/forge';
import { FEEL } from '../data/feel';
import { COLORS } from '../data/placeholders';
import { DEPTH, LIGHTING } from '../data/pixel';
import { RectShape, type Rect } from '../rules/arenaShape';
import { FlowField, needsFlowField } from '../rules/flowField';
import { Hammer, troughField, type HammerDef } from '../rules/forge';
import type { FixedLight } from '../rules/groundMarks';
import { hash } from '../rules/pixelNoise';
import { SinkingFloors, type FloorEvents, type Lever } from '../rules/forgeFloor';
import { streamSlices, type StreamCfg } from '../rules/forgeStream';
import { MoltenPour, type PourPhase } from '../rules/forgePour';
import { Rng } from '../rules/rng';
import { TAU } from '../rules/geometry';
import { PixelLayer, bakePixel } from './pixelLayer';
import { ART, displayScale, originOf } from './assets';
import { snap, ysort } from './lighting';
import { ForgeSea, type FlowMap, type MeltKind } from './forgeSea';

/** 占位配色（提议的方向：冷钢地）。美术到了就不用了 */
const C = {
  floor: 0x4b5059,
  floorAlt: 0x464b54,
  seam: 0x2a2d33,
  rivet: 0x6d727c,
  stain: 0x34363a,
  capEdge: 0x1c1c20,
  machine: 0x2a2624,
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
} as const;

export interface ForgeEvents {
  /** 地板升降：开始预警 / 沉下去 / 开始升 / 升到顶的区域 */
  floor: FloorEvents;
  /** 这一帧骑士撞了哪根拉杆（-1 = 没撞） */
  lever: number;
  /** 这一帧砸到底的锤（世界坐标） */
  slams: HammerDef[];
  /** 这一帧开始预警的锤 */
  warns: HammerDef[];
  /** 开局浇铁水：这一帧进入的阶段 */
  pour: PourPhase[];
  /** 骑士这一帧被圆池烫了多少血（0 = 没烫） */
  poolBurn: number;
  /** 圆池喷发：这一帧开始憋 / 开始喷 */
  erupt: 'warn' | 'burst' | null;
}

export class ForgeLevel {
  readonly key: 'A' | 'B' | 'C';
  readonly layout: ForgeLayout;
  readonly shape: RectShape;
  readonly flow: FlowField | null;
  readonly startX: number;
  readonly startY: number;
  readonly hammers: Hammer[];
  readonly floors: SinkingFloors;
  /**
   * BOSS 战（MK II）：蒸汽陷阱不再新升（正在喷的照常喷完，src/game/forgeTraps.ts）——激光、预警线要看得清；
   * 地形只由 BOSS 拿来压人（撞塌工段、整舱导弹）
   */
  calm = false;
  /**
   * 铁水渠每一格（相对场地中心的格子坐标）离源头几格；open = 这一格往哪几边是开口的（接着圆池、或者流出平台边），
   * 按 上 1 右 2 下 4 左 8，和槽的接法编号一样
   */
  private readonly trough: { ix: number; iy: number; d: number; open: number }[];
  /** 中间的圆形铁水池（世界坐标）；没有圆池的布局是 null */
  readonly pool: { x: number; y: number; r: number } | null;
  /** 开局浇铁水（只浇一轮）；没有圆池的布局是 null */
  readonly pour: MoltenPour | null;
  /** 圆池烫骑士的间隔计时 */
  private poolTick = 0;
  /** 圆池的正式图（没有图时圆池画在地板烤图里） */
  private poolArt: Phaser.GameObjects.Image | null = null;
  /** 铁水桶的正式图（美术会话 2026-11-29）：桶身（四段动画换帧）、上面接到画面外的链子、落点的水花；没有图是 null，画占位 */
  private ladle: { body: Phaser.GameObjects.Image; chain: Phaser.GameObjects.TileSprite; splash: Phaser.GameObjects.Image } | null = null;
  /** 这一帧要画的瀑布（世界坐标的长方形，铁水着色器按渠画；刚翻过边沿时是细流的一片片） */
  private readonly fallRects: { x0: number; y0: number; x1: number; y1: number }[] = [];
  /** 瀑布的外框（光照图上算平台的光照，见 paintOutside；不用一片片的细流，省得切成很多条） */
  private readonly fallLit: { x0: number; y0: number; x1: number; y1: number }[] = [];
  /** 这一帧铁水往前流的头（世界坐标）：铁水着色器在那里画得最亮 */
  private readonly heads: { x: number; y: number }[] = [];
  /** 平台边铁水的逐帧图（按渠口位置记着）；这一帧用到了哪些 */
  private readonly pours = new Map<string, { im: Phaser.GameObjects.Sprite; splash: Phaser.GameObjects.Sprite | null; seed: number }>();
  private readonly poursUsed = new Set<string>();
  /** 这一帧平台边的铁水落进湖的地方（世界坐标），画完交给铁水湖 */
  private readonly impactPts: { x: number; y: number; seed: number }[] = [];
  /** 往下淌的铁水（forge_px_spill 竖着接 + 底下一朵水花），按位置记着，这一帧没用到的藏起来 */
  private readonly spills = new Map<string, { s: Phaser.GameObjects.TileSprite; splash: Phaser.GameObjects.Image }>();
  private readonly spillUsed = new Set<string>();
  readonly levers: Lever[];
  /** 每台锤在哪块区域（那块沉下去时它停） */
  private readonly hammerZone: string[];
  private readonly groundG: Phaser.GameObjects.Graphics;
  private readonly airG: Phaser.GameObjects.Graphics;
  private readonly layers: PixelLayer[];
  private flowT = 0;
  private t = 0;
  private knockX = 0;
  private knockY = 0;
  /** 正式素材（forge_px_*，2026-11-28 第一批）：有图就用图，没图画占位 */
  private readonly has = (id: string) => this.scene.textures.exists(id);
  private hammerArt: { head: Phaser.GameObjects.Image; rod: Phaser.GameObjects.TileSprite }[] = [];
  private leverArt: Phaser.GameObjects.Sprite[] = [];
  /** 平台的边：南边侧面、墩子、护栏、转角柱（静的，建一次） */
  private edgeArt: Phaser.GameObjects.GameObject[] = [];
  /**
   * 会沉的工段各自的东西（2026-11-29：原来地板烤在一整张图里、沉的时候只在上面画个坑，护栏还留在原地）：
   * 这块的地板（从整张地板图里拆出来的一块）、它的护栏 / 侧面 / 墩子 / 柱子（记着原来的位置），一起抖、一起沉
   */
  private readonly zoneArt = new Map<string, { img: Phaser.GameObjects.RenderTexture | null; x: number; y: number; parts: { o: Phaser.GameObjects.Image | Phaser.GameObjects.TileSprite; x: number; y: number }[]; jx: number; jy: number; jt: number }>();
  /** 沿朝外的边每隔一段一盏暖光（FORGE.sea.edgeLight） */
  private readonly edgeLights: { x: number; y: number; phase: number }[] = [];
  /** 地图外的铁水湖（没有铁水图时是 null，场地外就是黑的） */
  private sea: ForgeSea | null = null;
  /**
   * 圆池、水渠里的铁水：和铁水湖同一套画法（同一张铁水图、同样原地换色地流动；2026-11-29 美术会话提：三处铁水看着像三种东西，
   * Jacky 的规矩「相似材质要有相同的物理效果」），只是贴着地面、画在地面光照图上面一点（不被地面那张再压暗，和湖一样亮），
   * 按灌满的形状用遮罩裁出来。没有铁水图时是 null，照旧画暗红的平涂
   */
  private surface: ForgeSea | null = null;
  private surfaceMask: Phaser.GameObjects.Graphics | null = null;
  /** 各面往外多少还算场地（护栏、南边侧面照常打光），其余的光照图按铁水湖涂（FORGE.sea.lit） */
  private litRects: Rect[] = [];
  /** 熔炼槽有图时槽底半宽（世界像素）：图的槽底是 32 格里第 11–20 格 */
  private bedHalf = 22;
  /** 渠格子按「ix,iy」查 */
  private readonly troughAt = new Map<string, { ix: number; iy: number; d: number; open: number }>();
  /**
   * 会沉的工段和中厅交界那道铸铁横梁（forge_px_rim，烤在地板图里；世界坐标、属于哪块工段）：铁水从横梁底下穿过去——
   * 水渠的铁水在这几条里不画，露出地板图里的横梁（2026-11-30 Jacky：「横梁的贴图应该在铁水之上，这样的话有个遮挡的感觉」）
   */
  private readonly rimBands: { id: string; x0: number; y0: number; x1: number; y1: number }[] = [];
  /** 铺了铁格栅的那几格的中心（底下透一点暗红光） */
  private readonly grateSpots: { x: number; y: number; phase: number }[] = [];
  /** 刚砸完的锤：打一下光（秒） */
  readonly flashes: { x: number; y: number; t: number }[] = [];
  /**
   * 圆池喷发（2026-11-29 Jacky：「再加一条要定期猛烈喷发」；FORGE.melt.erupt）：eruptT = 从开始憋算起过了几秒（-1 = 没在喷），
   * eruptWait = 离下一次还有多久
   */
  private eruptT = -1;
  private eruptWait: number = FORGE.melt.erupt.first;
  /** 铁水泡破开打的暖光（世界坐标、几时破的） */
  private readonly pops: { x: number; y: number; t0: number; k: number }[] = [];
  /** 铁水泡破开那一下（世界坐标）：关卡在这里崩火星（levels/forge.ts 设） */
  onBubblePop: ((x: number, y: number, kind: MeltKind, r: number) => void) | null = null;

  constructor(private readonly scene: Phaser.Scene, readonly cx: number, readonly cy: number, seed: number) {
    const q = new URLSearchParams(location.search).get('forge');
    this.key = q === 'A' || q === 'B' || q === 'C' ? q : FORGE.layout;
    this.layout = FORGE_LAYOUTS[this.key];
    const L = this.layout;
    // 平移到世界坐标；区域编号（id）要带上，地板升降按编号找区域
    const off = <T extends Rect>(r: T): T => ({ ...r, x0: r.x0 + cx, y0: r.y0 + cy, x1: r.x1 + cx, y1: r.y1 + cy });
    this.shape = new RectShape(L.rects.map(off), L.holes.map(off));
    // 怪绕开圆池走：流场把圆池（铁水面半径 + poolPad）那几格当成走不通；被打进去的另外推出来（levels/forge.ts 的 enemyClamp）
    const inPool = (x: number, y: number) => !!this.pool && Math.hypot(x - this.pool.x, y - this.pool.y) < this.pool.r + FORGE.flow.poolPad;
    this.flow = needsFlowField(this.shape) ? new FlowField(this.shape, FORGE.flow.cell, FORGE.flow.clearance, inPool) : null;
    this.startX = L.start[0] + cx;
    this.startY = L.start[1] + cy;
    const rng = new Rng(seed);
    this.hammers = L.hammers.map((h) => new Hammer({ x: h.x + cx, y: h.y + cy }, FORGE.hammer, rng));
    const zoneOf = (x: number, y: number) => this.shape.zoneAt(x, y)?.id ?? '';
    this.hammerZone = this.hammers.map((h) => zoneOf(h.def.x, h.def.y));
    this.levers = L.levers.map((l) => ({ ...l, x: l.x + cx, y: l.y + cy }));
    this.floors = new SinkingFloors(this.shape.zones.map((z) => z.id), { ...FORGE.floor, order: L.sinkOrder }, this.levers);
    this.pool = L.pool ? { x: L.pool.x + cx, y: L.pool.y + cy, r: L.pool.r } : null;
    // 流场建的时候圆池还没定：定了再按它重算一遍哪些格子能走
    if (this.pool) this.flow?.rebuild();
    this.pour = this.pool ? new MoltenPour(FORGE.pour) : null;
    // 跳时间、BOSS 试打：不看开局，圆池和水渠一开始就满
    const qs = new URLSearchParams(location.search);
    if (this.pour && (qs.has('t') || qs.has('boss') || qs.has('bossonly'))) this.pour.skip();
    const field = troughField(L.troughs, L.troughSources, FORGE.molten.cell);
    const M = FORGE.molten.cell;
    const inZone = (x: number, y: number) => this.shape.zones.some((z) => x >= z.x0 && x <= z.x1 && y >= z.y0 && y <= z.y1);
    const pool = this.pool;
    this.trough = [...field].map(([k, d]) => {
      const [ix, iy] = k.split(',').map(Number);
      // 往四边看：那一格是圆池（接着池子）或者出了平台（铁水从边上流下去）就算开口
      let open = 0;
      ([[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const).forEach(([dx, dy, bit]) => {
        if (field.has(`${ix + dx},${iy + dy}`)) return;
        const nx = cx + (ix + dx) * M;
        const ny = cy + (iy + dy) * M;
        if (pool && Math.hypot(nx - pool.x, ny - pool.y) < pool.r) open |= bit;
        else if (!inZone(nx, ny)) open |= bit;
      });
      return { ix, iy, d, open };
    });
    for (const c of this.trough) this.troughAt.set(`${c.ix},${c.iy}`, c);
    this.groundG = scene.add.graphics();
    this.airG = scene.add.graphics();
    this.layers = [
      new PixelLayer(scene, this.groundG, -4.5),
      // 吊着的锤子在头顶：比所有站着的东西都高，比光照图低（一样被压暗）
      new PixelLayer(scene, this.airG, DEPTH.actors + 1.2),
    ];
  }

  /** 地面、铁砧：画一次烤成像素贴图；平台的边、地图外的铁水湖 */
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

    // 地板烤图只留场地里面（钢板一块块整块铺，压到边上的那一截伸到场地外面，以前被墙盖着）
    this.clipToArena(floorRt);
    this.splitZones(floorRt);
    this.placeEdges();
    this.sea?.destroy();
    const onPop = (x: number, y: number, kind: MeltKind, r: number) => {
      // 大泡的暖光大一些、亮一些
      this.pops.push({ x, y, t0: this.t, k: Math.min(2, r / 7) });
      this.onBubblePop?.(x, y, kind, r);
    };
    this.sea = ForgeSea.make(this.scene, { where: (x, y) => (this.lakeShows(x, y) ? 'lake' : null), onPop });
    this.surface?.destroy();
    this.surfaceMask?.destroy();
    this.surface =
      this.pool || this.trough.length > 0
        ? ForgeSea.make(this.scene, {
            parallax: 1,
            depth: FORGE.molten.surfaceDepth,
            extras: false,
            map: this.flowMap(),
            where: (x, y) => this.moltenKind(x, y),
            onPop,
            channelWidth: this.bedHalf * 2,
            pool: () => {
              const P = this.pool;
              const fill = this.pour?.poolFill ?? 0;
              return P && fill > 0 ? { x: P.x, y: P.y, r: P.r * Math.sqrt(fill) } : null;
            },
          })
        : null;
    this.surfaceMask = null;
    if (this.surface) {
      this.surfaceMask = this.scene.make.graphics({ x: 0, y: 0 }, false);
      this.surface.image.setMask(this.surfaceMask.createGeometryMask());
    }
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
        const mask = t.open | (set.has(`${t.ix},${t.iy - 1}`) ? 1 : 0) | (set.has(`${t.ix + 1},${t.iy}`) ? 2 : 0)
          | (set.has(`${t.ix},${t.iy + 1}`) ? 4 : 0) | (set.has(`${t.ix - 1},${t.iy}`) ? 8 : 0);
        const f = conn.indexOf(mask);
        if (f < 0) continue;
        stamp('forge_px_trough', f, this.cx + t.ix * M - M / 2, this.cy + t.iy * M - M / 2);
      }
      this.bedHalf = 10;
    }
    this.stampPool(rt);
    this.stampRims(stamp);
    if (artAnvil) {
      const fr = this.scene.textures.getFrame('forge_px_anvil');
      for (const hm of this.hammers) stamp('forge_px_anvil', 0, hm.def.x - fr.width, hm.def.y - fr.height);
    }
  }

  /**
   * 整张钢板地面（FORGE.deck）：一行行铺嵌板，隔行整体错开半块；每块从 forge_px_deck 里随机挑一帧（左右相邻不重样），
   * 少数换成铁格栅（压着熔炼槽、拉杆的那几格不放格栅）。出到墙外的那一截被墙顶、墙面盖住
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
      || this.levers.some((l) => l.x > x0 - 40 && l.x < x1 + 40 && l.y > y0 - 40 && l.y < y1 + 40)
      || this.nearPool((x0 + x1) / 2, (y0 + y1) / 2, Math.hypot(x1 - x0, y1 - y0) / 2);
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
   * 拉杆底下垫一块带框的钢板（传送带原来也坐在带框的槽床里，2026-11-29 传送带拿掉了）。
   * 熔炼槽自己的图就带同一种框（forge_px_trough）。没有框的图就什么都不做
   */
  private stampFixtureFrames(
    rt: Phaser.GameObjects.RenderTexture,
    stamp: (key: string, frame: number, wx: number, wy: number, angle?: number, cropW?: number, cropH?: number) => void,
  ): void {
    if (!this.has('forge_px_frame')) return;
    const F = FORGE.frames;
    for (const l of this.levers) {
      const x0 = Math.round((l.x - F.leverW / 2) / 2) * 2;
      const y0 = Math.round((l.y + F.leverDy - F.leverH / 2) / 2) * 2;
      this.stampFrame(rt, stamp, x0, y0, x0 + F.leverW, y0 + F.leverH, 'plate');
    }
  }

  /** (x, y) 离哪一格水渠的中心不到 pad（蒸汽陷阱让开水渠） */
  nearTrough(x: number, y: number, pad: number): boolean {
    const M = FORGE.molten.cell;
    return this.trough.some((t) => Math.hypot(this.cx + t.ix * M - x, this.cy + t.iy * M - y) < pad);
  }

  /** (x, y) 离圆池边不到 pad（物件、零碎、格栅、铁柱都躲开）；没有圆池 = false */
  nearPool(x: number, y: number, pad: number): boolean {
    const P = this.pool;
    return !!P && Math.hypot(x - P.x, y - P.y) < P.r + pad;
  }

  /**
   * 圆池的占位（正式图等美术会话出）：一圈暗铁边 + 铜铆钉、里面一个空着的黑池底，烤进地板。铁水是每帧在上面画的（drawMolten）。
   * 水渠接进来的那几处，铁圈在水渠那一截让开（铁水从那里流出去）
   */
  private stampPool(rt: Phaser.GameObjects.RenderTexture): void {
    const P = this.pool;
    if (!P) return;
    // 正式图（美术会话 2026-11-29，forge_px_pool 256×256：一圈带铆钉的钢框、黑池底、四个出水口伸到图边）：摆一张图在地板上面、铁水下面；
    // 第一格水渠压在图下面，出水口的槽底和渠的槽底对齐（manifest 的 bed.outlet）
    if (this.has('forge_px_pool')) {
      this.poolArt?.destroy();
      this.poolArt = this.scene.add.image(snap(P.x), snap(P.y), 'forge_px_pool').setScale(2).setDepth(-9.6);
      return;
    }
    const g = this.scene.make.graphics({ x: 0, y: 0 }, false);
    const R = P.r;
    g.fillStyle(0x000000, 1).fillCircle(P.x, P.y, R + 18);
    g.fillStyle(0x2b2d34, 1).fillCircle(P.x, P.y, R + 16);
    g.fillStyle(0x3c4150, 1).fillCircle(P.x, P.y, R + 12);
    g.fillStyle(0x000000, 1).fillCircle(P.x, P.y, R + 2);
    g.fillStyle(0x14151b, 1).fillCircle(P.x, P.y, R);
    // 一圈铜铆钉
    const n = Math.round((TAU * (R + 9)) / 44);
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU;
      const x = Math.round((P.x + Math.cos(a) * (R + 9)) / 2) * 2;
      const y = Math.round((P.y + Math.sin(a) * (R + 9)) / 2) * 2;
      g.fillStyle(0x000000, 1).fillRect(x - 3, y - 3, 6, 6);
      g.fillStyle(0x97773a, 1).fillRect(x - 2, y - 2, 4, 4);
    }
    // 水渠接口：铁圈在那一截换成渠底的黑
    const M = FORGE.molten.cell;
    for (const t of this.trough) {
      if (!t.open) continue;
      const tx = this.cx + t.ix * M;
      const ty = this.cy + t.iy * M;
      if (Math.hypot(tx - P.x, ty - P.y) > R + M) continue;
      const half = this.bedHalf;
      const x0 = Math.min(tx, P.x) - half;
      const x1 = Math.max(tx, P.x) + half;
      const y0 = Math.min(ty, P.y) - half;
      const y1 = Math.max(ty, P.y) + half;
      if (Math.abs(tx - P.x) > Math.abs(ty - P.y)) g.fillStyle(0x14151b, 1).fillRect(x0, ty - half, x1 - x0, half * 2);
      else g.fillStyle(0x14151b, 1).fillRect(tx - half, y0, half * 2, y1 - y0);
    }
    g.setScale(1 / 2);
    rt.draw(g, -rt.x / 2, -rt.y / 2);
    g.destroy();
  }

  /** 地面零碎（油污、焦痕、地格栅、补丁板）：撒在地砖上，躲开熔炼槽、铁砧、拉杆和墙边 */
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
      if (this.hammers.some((h) => Math.hypot(h.def.x - x, h.def.y - y) < 110)) continue;
      if (this.levers.some((l) => Math.hypot(l.x - x, l.y - y) < 90)) continue;
      if (this.nearPool(x, y, 60)) continue;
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
    this.rimBands.length = 0;
    for (const z of this.shape.zones) {
      if (!sinks.has(z.id)) continue;
      for (const o of this.shape.zones) {
        if (sinks.has(o.id) || o === z) continue;
        const ox0 = Math.max(z.x0, o.x0);
        const ox1 = Math.min(z.x1, o.x1);
        const oy0 = Math.max(z.y0, o.y0);
        const oy1 = Math.min(z.y1, o.y1);
        if (z.y1 === o.y0 && ox1 > ox0) {
          for (let x = ox0; x < ox1; x += rw) stamp('forge_px_rim', 0, x, z.y1 - rh, 0, x + rw > ox1 ? (ox1 - x) / 2 : undefined);
          this.rimBands.push({ id: z.id, x0: ox0, y0: z.y1 - rh, x1: ox1, y1: z.y1 });
        }
        if (z.y0 === o.y1 && ox1 > ox0) {
          for (let x = ox0; x < ox1; x += rw) stamp('forge_px_rim', 0, x, z.y0, 0, x + rw > ox1 ? (ox1 - x) / 2 : undefined);
          this.rimBands.push({ id: z.id, x0: ox0, y0: z.y0, x1: ox1, y1: z.y0 + rh });
        }
        // 竖的交界：转 90°（顺时针：图在落点的左下方）
        const n = Math.floor((oy1 + 1 - oy0) / rw);
        if (z.x1 === o.x0 && n > 0) {
          for (let y = oy0; y + rw <= oy1 + 1; y += rw) stamp('forge_px_rim', 0, z.x1, y, 90);
          this.rimBands.push({ id: z.id, x0: z.x1 - rh, y0: oy0, x1: z.x1, y1: oy0 + n * rw });
        }
        if (z.x0 === o.x1 && n > 0) {
          for (let y = oy0; y + rw <= oy1 + 1; y += rw) stamp('forge_px_rim', 0, z.x0 + rh, y, 90);
          this.rimBands.push({ id: z.id, x0: z.x0, y0: oy0, x1: z.x0 + rh, y1: oy0 + n * rw });
        }
      }
    }
  }

  /**
   * 竖的边的这一头是不是平台的凸角（外转角）：(x, y) 上有一段横的边（ny = 北边 1 / 南边 -1），而且它往场内那一侧（nx）伸出去。
   * 凹角（拐进来的角）不是
   */
  private cornerAt(x: number, y: number, ny: number, nx: number): boolean {
    return this.shape.outer.some((h) => h.ny === ny && h.ay === y
      && ((h.ax === x && Math.sign(h.bx - h.ax) === nx) || (h.bx === x && Math.sign(h.ax - h.bx) === nx)));
  }

  /** 一组长方形的并集在 [x0, x1] × [y0, y1] 里的补集，切成一条条横带里的长方形（各区域都是横平竖直的长方形，几条带就切完） */
  private static complement(rects: readonly Rect[], x0: number, y0: number, x1: number, y1: number): Rect[] {
    const ys = new Set<number>([y0, y1]);
    for (const r of rects) {
      if (r.y0 > y0 && r.y0 < y1) ys.add(r.y0);
      if (r.y1 > y0 && r.y1 < y1) ys.add(r.y1);
    }
    const band = [...ys].sort((a, b) => a - b);
    const out: Rect[] = [];
    for (let i = 0; i + 1 < band.length; i++) {
      const ya = band[i];
      const yb = band[i + 1];
      const xs = rects.filter((r) => r.y0 <= ya && r.y1 >= yb && r.x1 > x0 && r.x0 < x1).map((r) => [r.x0, r.x1]).sort((a, b) => a[0] - b[0]);
      let x = x0;
      for (const [a, b] of xs) {
        if (a > x) out.push({ x0: x, y0: ya, x1: Math.min(a, x1), y1: yb });
        x = Math.max(x, b);
        if (x >= x1) break;
      }
      if (x < x1) out.push({ x0: x, y0: ya, x1, y1: yb });
    }
    return out;
  }

  /** 地板烤图擦掉场地以外的部分（场地 = 所有区域，沉下去的也算） */
  private clipToArena(rt: Phaser.GameObjects.RenderTexture): void {
    const s = 2;
    const g = this.scene.make.graphics({ x: 0, y: 0 }, false).fillStyle(0xffffff, 1);
    const x0 = rt.x;
    const y0 = rt.y;
    const x1 = rt.x + rt.width * s;
    const y1 = rt.y + rt.height * s;
    for (const r of ForgeLevel.complement(this.shape.zones, x0, y0, x1, y1)) g.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
    g.setScale(1 / s);
    rt.erase(g, -x0 / s, -y0 / s);
    g.destroy();
  }

  /**
   * 平台的边（美术会话 2026-11-29 第二步，Jacky：「可以，接着出」；北边按「不要墙」只放护栏）：
   * 南边：平台往下露出来的侧面（forge_px_edge_s）+ 侧面底下的墩子（forge_px_pier）+ 护栏（forge_px_rail_s，和角色按 y 排前后，骑士走到南沿被挡住下半身）；
   * 北边：只有护栏（镜头从南边看，北沿的侧面朝里看不到）；东、西：一条压条 + 竖着走的护栏（forge_px_rail_e / _w，贴在场地外面）；
   * 外转角上各一根柱子（forge_px_post）。顺带记下沿边的暖光、光照图上「还算场地」的范围
   */
  private placeEdges(): void {
    for (const o of this.edgeArt) o.destroy();
    this.edgeArt = [];
    this.edgeLights.length = 0;
    const sc = this.scene;
    const E = FORGE.sea.edge;
    const LT = FORGE.sea.edgeLight;
    const lit = FORGE.sea.lit;
    this.litRects = this.shape.zones.map((z) => ({ x0: z.x0 - lit.side, y0: z.y0 - lit.north, x1: z.x1 + lit.side, y1: z.y1 + lit.south }));
    const rng = new Rng(19);
    // 每样东西归到它旁边那块区域（ix, iy = 区域里面的一点）：那块会沉的话跟着一起抖、沉
    const own = (o: Phaser.GameObjects.Image | Phaser.GameObjects.TileSprite, ix: number, iy: number) => {
      this.edgeArt.push(o);
      const z = this.shape.zoneAt(ix, iy);
      const za = z ? this.zoneArt.get(z.id) : undefined;
      if (za) za.parts.push({ o, x: o.x, y: o.y });
      return o;
    };
    const tile = (x: number, y: number, w: number, h: number, key: string, depth: number, ix: number, iy: number, tx = 0, ty = 0) => {
      if (!this.has(key) || w <= 0 || h <= 0) return;
      const ts = sc.add.tileSprite(snap(x), snap(y), Math.round(w / 2) * 2, Math.round(h / 2) * 2, key).setOrigin(0).setTileScale(2).setDepth(depth);
      // 贴图偏移按美术像素（tileScale 2）
      ts.tilePositionX = tx;
      ts.tilePositionY = ty;
      own(ts, ix, iy);
    };
    for (const za of this.zoneArt.values()) za.parts.length = 0;
    const posts: { x: number; y: number }[] = [];
    // 水渠流出平台的口子：渠中线和平台边的交点、往哪边流出去（接着圆池的那几个口不算）
    const M = FORGE.molten.cell;
    const P = this.pool;
    const mouths: { x: number; y: number; dx: number; dy: number }[] = [];
    for (const c of this.trough) {
      for (const [dx, dy, bit] of [[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const) {
        if (!(c.open & bit)) continue;
        const x = this.cx + c.ix * M;
        const y = this.cy + c.iy * M;
        if (P && Math.hypot(x + dx * M - P.x, y + dy * M - P.y) < P.r) continue;
        mouths.push({ x: x + (dx * M) / 2, y: y + (dy * M) / 2, dx, dy });
      }
    }
    /** [a, b] 去掉以 cuts 为中心、半宽 h 的几段，剩下的几段 */
    const spans = (a: number, b: number, cuts: number[], h: number): [number, number][] => {
      const out: [number, number][] = [];
      let s = a;
      for (const c of [...cuts].sort((p, q) => p - q)) {
        if (c - h > s) out.push([s, c - h]);
        s = Math.max(s, c + h);
      }
      if (b > s) out.push([s, b]);
      return out;
    };
    // 先画侧面和墩子，再画东西两边的护栏条（压在凹角那一截侧面上），横的护栏按 y 排在角色里
    const horiz = this.shape.outer.filter((e) => e.ny !== 0);
    const vert = this.shape.outer.filter((e) => e.nx !== 0);
    for (const e of horiz) {
      if (e.ny !== -1) continue;
      let x0 = Math.min(e.ax, e.bx);
      let x1 = Math.max(e.ax, e.bx);
      const y = e.ay;
      // 两头是外转角：侧面多伸出一条护栏条的宽度，垫在东西护栏底下
      if (vert.some((v) => v.ax === x0 && Math.max(v.ay, v.by) === y && v.nx === 1)) x0 -= E.railW;
      if (vert.some((v) => v.ax === x1 && Math.max(v.ay, v.by) === y && v.nx === -1)) x1 += E.railW;
      const n = Math.max(1, Math.round((x1 - x0) / E.pierEvery));
      if (this.has('forge_px_pier')) {
        // 水渠从南边流出平台的地方不放墩子（铁水顺着侧面淌下来，别正好浇在墩子上）
        const M = FORGE.molten.cell;
        const spillX = this.trough.filter((t) => t.open & 4).map((t) => this.cx + t.ix * M);
        for (let k = 0; k < n; k++) {
          const px = x0 + ((k + 0.5) * (x1 - x0)) / n;
          if (spillX.some((sx) => Math.abs(sx - px) < E.pierClear)) continue;
          own(sc.add.image(snap(px), snap(y + E.pierDrop), 'forge_px_pier').setOrigin(0.5, 1).setScale(2).setDepth(-8.93), px, y - 4);
        }
      }
      tile(x0, y, x1 - x0, E.faceH, 'forge_px_edge_s', -8.9, (x0 + x1) / 2, y - 4);
    }
    for (const e of vert) {
      const x = e.ax;
      const y0 = Math.min(e.ay, e.by);
      const y1 = Math.max(e.ay, e.by);
      // nx = 1：场在右边（西边）；-1：东边。出水口那里护栏条断开：上面那段的底正好是护栏条自己的一根柱子（柱子每 33 美术像素一根、
      // 占 6 行），下面那段从一根柱子起头
      const cuts = mouths.filter((m) => m.dy === 0 && m.dx === -e.nx && Math.abs(m.x - x) < M && m.y > y0 && m.y < y1).map((m) => m.y);
      for (const [a, b] of spans(y0, y1, cuts, E.mouthHalfV)) {
        const ty = a === y0 && b < y1 ? (((6 - Math.round((b - a) / 2)) % 33) + 33) % 33 : 0;
        if (e.nx === -1) tile(x, a, E.railW, b - a, 'forge_px_rail_e', -8.89, x - 4, (a + b) / 2, 0, ty);
        else tile(x - E.railW, a, E.railW, b - a, 'forge_px_rail_w', -8.89, x + 4, (a + b) / 2, 0, ty);
      }
      const px = e.nx === -1 ? x + E.railW / 2 : x - E.railW / 2;
      if (this.cornerAt(x, y0, 1, e.nx)) posts.push({ x: px, y: y0 + E.postDrop });
      if (this.cornerAt(x, y1, -1, e.nx)) posts.push({ x: px, y: y1 + E.postDrop });
      const lx = x - e.nx * LT.out;
      for (let y = y0 + LT.every / 2; y < y1; y += LT.every) this.edgeLights.push({ x: lx, y, phase: rng.next() * TAU });
    }
    for (const e of horiz) {
      const x0 = Math.min(e.ax, e.bx);
      const x1 = Math.max(e.ax, e.bx);
      const y = e.ay;
      const drop = e.ny === 1 ? E.railDropN : E.railDrop;
      // 出水口那里护栏断开，断口两头各立一根端头柱；断开以后右边那段的花纹接着左边排（看着是同一道护栏剪开的）
      const cuts = mouths.filter((m) => m.dx === 0 && m.dy === -e.ny && Math.abs(m.y - y) < M && m.x > x0 && m.x < x1).map((m) => m.x);
      if (this.has('forge_px_rail_s')) {
        for (const [a, b] of spans(x0, x1, cuts, E.mouthHalf)) {
          const rail = sc.add.tileSprite(snap(a), snap(y + drop - E.railH), Math.round((b - a) / 2) * 2, E.railH, 'forge_px_rail_s')
            .setOrigin(0).setTileScale(2).setDepth(ysort(y + drop - 2));
          rail.tilePositionX = Math.round((snap(a) - snap(x0)) / 2);
          own(rail, (a + b) / 2, y + (e.ny === 1 ? 4 : -4));
        }
      }
      for (const cx of cuts) for (const s of [-1, 1]) posts.push({ x: cx + s * E.mouthHalf, y: y + E.postDrop });
      const ly = e.ny === 1 ? y - LT.outN : y + LT.out;
      for (let x = x0 + LT.every / 2; x < x1; x += LT.every) this.edgeLights.push({ x, y: ly, phase: rng.next() * TAU });
    }
    if (this.has('forge_px_post')) {
      for (const p of posts) {
        // 柱子在外转角上：归到离它最近的那块区域
        const z = this.shape.zones.reduce((a, q) => (Math.hypot(Math.max(q.x0 - p.x, 0, p.x - q.x1), Math.max(q.y0 - p.y, 0, p.y - q.y1)) < Math.hypot(Math.max(a.x0 - p.x, 0, p.x - a.x1), Math.max(a.y0 - p.y, 0, p.y - a.y1)) ? q : a));
        own(sc.add.image(snap(p.x), snap(p.y), 'forge_px_post').setOrigin(0.5, 1).setScale(2).setDepth(ysort(p.y) + 0.0001), (z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2);
      }
    }
  }

  /**
   * 光照图上场地以外（各面往外 FORGE.sea.lit 以外）按铁水湖涂：主图约七成亮、偏暖，地面图白（不再多乘一次）——不然地图外被压到三四成、偏冷。
   * 主图上瀑布那几条（fallLit）不涂：瀑布伸出了平台的光照范围，按湖涂会一截黄一截红，算进平台才和水渠同色（瀑布不透明，底下的湖看不见）。
   * g 按光照图的像素画（屏幕坐标 ÷ 2）
   */
  paintOutside(which: 'main' | 'ground', g: Phaser.GameObjects.Graphics): boolean {
    if (!this.sea) return false;
    const cam = this.scene.cameras.main;
    const s = 2;
    const x0 = cam.scrollX;
    const y0 = cam.scrollY;
    const lit = which === 'main' && this.fallLit.length > 0 ? this.litRects.concat(this.fallLit) : this.litRects;
    const rects = ForgeLevel.complement(lit, x0, y0, x0 + cam.width, y0 + cam.height);
    if (rects.length === 0) return false;
    g.fillStyle(which === 'main' ? FORGE.sea.outsideLight.main : FORGE.sea.outsideLight.ground, 1);
    for (const r of rects) {
      const ax = Math.round((r.x0 - x0) / s);
      const ay = Math.round((r.y0 - y0) / s);
      g.fillRect(ax, ay, Math.round((r.x1 - x0) / s) - ax, Math.round((r.y1 - y0) / s) - ay);
    }
    return true;
  }

  /** 会动的：锤头和连杆、天花板喷口、拉杆、铁水桶 */
  private makeSprites(): void {
    const sc = this.scene;
    this.ladle?.body.destroy();
    this.ladle?.chain.destroy();
    this.ladle?.splash.destroy();
    this.ladle = null;
    if (this.pool && this.has('forge_px_ladle_tilt') && this.has('forge_px_ladle_pour') && this.has('forge_px_ladle_back')) {
      const o = (ART.get('forge_px_ladle_tilt') as { origin?: number[] } | undefined)?.origin ?? [0.5, 0];
      const air = DEPTH.actors + 1.21;
      const body = sc.add.image(0, 0, 'forge_px_ladle_tilt', 0).setOrigin(o[0], o[1]).setScale(2).setDepth(air).setVisible(false);
      const chain = sc.add.tileSprite(0, 0, 24, 14, this.has('forge_px_ladle_chain') ? 'forge_px_ladle_chain' : '__WHITE')
        .setOrigin(0.5, 1).setTileScale(2).setDepth(air - 0.001).setVisible(false);
      const splash = sc.add.image(0, 0, this.has('forge_px_ladle_splash') ? 'forge_px_ladle_splash' : '__WHITE', 0).setOrigin(0.5, 0.75).setScale(2).setDepth(FORGE.molten.surfaceDepth + 0.0001).setVisible(false);
      this.ladle = { body, chain, splash };
    }
    this.hammerArt = [];
    if (this.has('forge_px_hammer') && this.has('forge_px_rod')) {
      for (const _ of this.hammers) {
        const head = sc.add.image(0, 0, 'forge_px_hammer').setOrigin(0.5, 1).setScale(2).setDepth(DEPTH.actors + 1.21);
        const rodFr = sc.textures.getFrame('forge_px_rod');
        const rod = sc.add.tileSprite(0, 0, rodFr.width * 2, 1600, 'forge_px_rod').setOrigin(0.5, 1).setTileScale(2).setDepth(DEPTH.actors + 1.2);
        this.hammerArt.push({ head, rod });
      }
    }
    this.leverArt = this.has('forge_px_lever')
      ? this.levers.map((l) => sc.add.sprite(snap(l.x), snap(l.y + 6), 'forge_px_lever', 0).setOrigin(0.5, 1).setScale(2).setDepth(ysort(l.y)))
      : [];
  }

  /** 怪往哪儿走（凸的布局没有流场，返回 null = 照旧直线追） */
  steer(x: number, y: number): { x: number; y: number; direct: boolean } | null {
    return this.flow ? this.flow.steer(x, y) : null;
  }

  /** 这块区域上的机关现在转不转（没沉、也不在往上升） */
  zoneOn(id: string): boolean {
    const ph = this.floors.phase(id);
    return id === '' || ph === 'up' || ph === 'warn';
  }

  /** 水渠的前沿走到第几格（离源头的格数；还没流 = -1） */
  private get front(): number {
    const P = this.pour;
    if (!P || P.poolFill < 1) return -1;
    return (P.flowT * FORGE.molten.flowSpeed) / FORGE.molten.cell;
  }

  /**
   * 水渠里铁水的形状（世界坐标的长方形，可能互相重叠）。灌满的格子：往相邻、已经开始灌的格子那边连到格边（接着圆池、流出平台的开口也连），
   * 别的边只到槽底半宽。正在灌的那格（前沿）：从进水的那条边往里伸，先伸到格子中心，再往下游的每个出口伸（没出口就到槽底半宽为止），
   * 伸出去的长度 = 前沿走进这格多少 × 格子边长，所以前沿每秒走 flowSpeed 像素、和后面那截一直连着、灌满那一下形状不跳。
   * 2026-11-30 Jacky：原来前沿那格是在格子正中先冒一个方块、慢慢长大、长满了才和后面接上，「很诡异」。
   * frontOnly：只要正在灌的那几格（烫人的范围用）
   */
  private channelRects(front: number, frontOnly = false): Rect[] {
    const out: Rect[] = [];
    if (front < 0) return out;
    const M = FORGE.molten.cell;
    const half = M / 2;
    const inner = this.bedHalf;
    const P = this.pool;
    const dirs = [[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const;
    const started = (ix: number, iy: number) => {
      const n = this.troughAt.get(`${ix},${iy}`);
      return !!n && front - n.d > 0;
    };
    for (const c of this.trough) {
      const f = Math.min(1, front - c.d);
      if (f <= 0) continue;
      const x = this.cx + c.ix * M;
      const y = this.cy + c.iy * M;
      if (f >= 1) {
        if (frontOnly) continue;
        const L = started(c.ix - 1, c.iy) || c.open & 8 ? half : inner;
        const R = started(c.ix + 1, c.iy) || c.open & 2 ? half : inner;
        const U = started(c.ix, c.iy - 1) || c.open & 1 ? half : inner;
        const D = started(c.ix, c.iy + 1) || c.open & 4 ? half : inner;
        out.push({ x0: x - L, y0: y - inner, x1: x + R, y1: y + inner });
        out.push({ x0: x - inner, y0: y - U, x1: x + inner, y1: y + D });
        continue;
      }
      // 进水的边：上游那格（离源头更近、已经灌满）；离源头 0 格的那几格从圆池那边进
      const toPool = (dx: number, dy: number) => !!P && Math.hypot(x + dx * M - P.x, y + dy * M - P.y) < P.r;
      const entries: [number, number][] = [];
      const exits: [number, number][] = [];
      for (const [dx, dy, bit] of dirs) {
        const n = this.troughAt.get(`${c.ix + dx},${c.iy + dy}`);
        if (n && n.d < c.d && front - n.d >= 1) entries.push([dx, dy]);
        else if (!n && c.open & bit && toPool(dx, dy)) entries.push([dx, dy]);
        else if ((n && n.d > c.d) || (!n && c.open & bit)) exits.push([dx, dy]);
      }
      if (entries.length === 0) {
        const r = Math.max(2, Math.round((inner * f) / 2) * 2);
        out.push({ x0: x - r, y0: y - r, x1: x + r, y1: y + r });
        continue;
      }
      const t = f * M;
      const a = Math.min(t, half);
      for (const [ex, ey] of entries) {
        // 从进水的边往格子中心伸 a
        const ax = x + ex * half;
        const ay = y + ey * half;
        const bx = x + ex * (half - a);
        const by = y + ey * (half - a);
        if (ex !== 0) out.push({ x0: Math.min(ax, bx), y0: y - inner, x1: Math.max(ax, bx), y1: y + inner });
        else out.push({ x0: x - inner, y0: Math.min(ay, by), x1: x + inner, y1: Math.max(ay, by) });
      }
      const b = t - half;
      if (b <= 0) continue;
      // 过了中心：往每个出口伸（从中心往回半个槽宽起，拐弯处不缺角）；没出口的死头只到槽底半宽
      const outs: [number, number][] = exits.length > 0 ? exits : [[-entries[0][0], -entries[0][1]]];
      const len = exits.length > 0 ? Math.min(b, half) : Math.min(b, inner);
      for (const [sx, sy] of outs) {
        if (sx !== 0) out.push({ x0: sx > 0 ? x - inner : x - len, y0: y - inner, x1: sx > 0 ? x + len : x + inner, y1: y + inner });
        else out.push({ x0: x - inner, y0: sy > 0 ? y - inner : y - len, x1: x + inner, y1: sy > 0 ? y + len : y + inner });
      }
    }
    return out;
  }

  /** 铁水往前流的形状参数（满宽 = 槽底半宽） */
  private streamCfg(): StreamCfg {
    const S = FORGE.molten.stream;
    return { full: this.bedHalf, thin: S.thin, lead: S.lead, taper: S.taper, nose: S.nose, wobble: S.wobble, meander: S.meander, wobScale: S.wobScale, wobDrift: S.wobDrift };
  }

  /**
   * 画出来的水渠铁水（铁水着色器的遮罩用）：离前沿 taper 以外的格子照 channelRects 的满渠形状；前沿附近按路径一段段切片——
   * 最前面一股细流，往后慢慢变宽，边起伏（src/rules/forgeStream.ts）。每格的路径：进水的边 → 格子中心 → 每个出口（死头到槽底半宽为止），
   * 离源头的距离和前沿 front 用同一把尺子（第 d 格的进水边在 d 格处）。头的位置记进 this.heads（着色器在那里画得最亮）
   */
  private moltenShape(front: number): Rect[] {
    const out: Rect[] = [];
    if (front < 0) return out;
    const M = FORGE.molten.cell;
    const half = M / 2;
    const inner = this.bedHalf;
    const cfg = this.streamCfg();
    const H = front * M;
    const P = this.pool;
    const t = this.t;
    const dirs = [[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const;
    const started = (ix: number, iy: number) => {
      const n = this.troughAt.get(`${ix},${iy}`);
      return !!n && front - n.d > 0;
    };
    for (const c of this.trough) {
      if (front - c.d <= 0) continue;
      const x = this.cx + c.ix * M;
      const y = this.cy + c.iy * M;
      if (H - (c.d + 1) * M >= cfg.taper) {
        // 早就灌满、离前沿很远：满渠
        const L = started(c.ix - 1, c.iy) || c.open & 8 ? half : inner;
        const R = started(c.ix + 1, c.iy) || c.open & 2 ? half : inner;
        const U = started(c.ix, c.iy - 1) || c.open & 1 ? half : inner;
        const D = started(c.ix, c.iy + 1) || c.open & 4 ? half : inner;
        out.push({ x0: x - L, y0: y - inner, x1: x + R, y1: y + inner });
        out.push({ x0: x - inner, y0: y - U, x1: x + inner, y1: y + D });
        continue;
      }
      const toPool = (dx: number, dy: number) => !!P && Math.hypot(x + dx * M - P.x, y + dy * M - P.y) < P.r;
      const entries: [number, number][] = [];
      const exits: [number, number][] = [];
      for (const [dx, dy, bit] of dirs) {
        const n = this.troughAt.get(`${c.ix + dx},${c.iy + dy}`);
        if (n && n.d < c.d) entries.push([dx, dy]);
        else if (!n && c.open & bit && toPool(dx, dy)) entries.push([dx, dy]);
        else if (n || c.open & bit) exits.push([dx, dy]);
      }
      const s0 = c.d * M;
      for (const [ex, ey] of entries) {
        const tip = streamSlices(out, x + ex * half, y + ey * half, -ex, -ey, 0, half, s0, H, t, cfg);
        if (tip) this.heads.push(tip);
      }
      if (entries.length === 0) {
        // 没有进水的边（不该有）：从中心往外
        const tip = streamSlices(out, x, y, 1, 0, -inner, inner, s0 + half, H, t, cfg);
        if (tip) this.heads.push(tip);
        continue;
      }
      // 过了中心往每个出口伸（从中心往回 inner 起，拐弯处不缺角）；死头只到槽底半宽
      const outs: [number, number][] = exits.length > 0 ? exits : [[-entries[0][0], -entries[0][1]]];
      const len = exits.length > 0 ? half : inner;
      for (const [sx, sy] of outs) {
        const tip = streamSlices(out, x, y, sx, sy, -inner, len, s0 + half, H, t, cfg);
        if (tip) this.heads.push(tip);
      }
    }
    return out;
  }

  /** 长方形 r 去掉 b 那一块（剩下的切成最多 4 块） */
  private static minus(r: Rect, b: Rect): Rect[] {
    if (b.x0 >= r.x1 || b.x1 <= r.x0 || b.y0 >= r.y1 || b.y1 <= r.y0) return [r];
    const out: Rect[] = [];
    if (b.y0 > r.y0) out.push({ x0: r.x0, y0: r.y0, x1: r.x1, y1: b.y0 });
    if (b.y1 < r.y1) out.push({ x0: r.x0, y0: b.y1, x1: r.x1, y1: r.y1 });
    const y0 = Math.max(r.y0, b.y0);
    const y1 = Math.min(r.y1, b.y1);
    if (b.x0 > r.x0) out.push({ x0: r.x0, y0, x1: b.x0, y1 });
    if (b.x1 < r.x1) out.push({ x0: b.x1, y0, x1: r.x1, y1 });
    return out;
  }

  /** 这一帧横梁在哪（跟着它那块工段抖、往下沉；沉着看不见的不算） */
  private rimNow(): Rect[] {
    const out: Rect[] = [];
    for (const b of this.rimBands) {
      const m = this.zoneMotion(b.id);
      if (m?.hidden) continue;
      const ox = m ? m.jx : 0;
      const oy = m ? m.drop + m.jy : 0;
      out.push({ x0: b.x0 + ox, y0: b.y0 + oy, x1: b.x1 + ox, y1: b.y1 + oy });
    }
    return out;
  }

  /**
   * 水渠的流向图（铁水着色器用）：每个渠格子往哪流——往下游那一格（离源头更远的邻格）；最后一格往开口（流出平台的那边）、
   * 没开口就接着上游流过来的方向
   */
  private flowMap(): FlowMap {
    const M = FORGE.molten.cell;
    const size = 128;
    const half = size / 2;
    const at = new Map(this.trough.map((c) => [`${c.ix},${c.iy}`, c]));
    const dirs: FlowMap['dirs'] = new Array(size * size).fill(null);
    const steps = [[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const;
    for (const c of this.trough) {
      const gx = c.ix + half;
      const gy = c.iy + half;
      if (gx < 0 || gy < 0 || gx >= size || gy >= size) continue;
      let d: [number, number] | null = null;
      for (const [dx, dy] of steps) if (at.get(`${c.ix + dx},${c.iy + dy}`)?.d === c.d + 1) d = [dx, dy];
      if (!d) for (const [dx, dy, bit] of steps) if (c.open & bit && !(this.pool && Math.hypot(this.cx + (c.ix + dx) * M - this.pool.x, this.cy + (c.iy + dy) * M - this.pool.y) < this.pool.r)) d = [dx, dy];
      if (!d) for (const [dx, dy] of steps) if (at.get(`${c.ix - dx},${c.iy - dy}`)?.d === c.d - 1) d = [dx, dy];
      dirs[gy * size + gx] = d ?? [1, 0];
    }
    // 瀑布（渠口流出平台的南、东、西）：渠口外面那几格往下流、流得快（FORGE.pourArt.fall）
    const mark = (ix: number, iy: number) => {
      const gx = ix + half;
      const gy = iy + half;
      if (gx >= 0 && gy >= 0 && gx < size && gy < size && !dirs[gy * size + gx]) dirs[gy * size + gx] = [0, 1, 1];
    };
    for (const c of this.trough) {
      if (!c.open || this.nearPool(this.cx + c.ix * M, this.cy + c.iy * M, M)) continue;
      if (c.open & 4) {
        mark(c.ix, c.iy + 1);
        mark(c.ix, c.iy + 2);
      }
      for (const [dx, bit] of [[1, 2], [-1, 8]] as const) {
        if (!(c.open & bit)) continue;
        mark(c.ix + dx, c.iy);
        mark(c.ix + dx, c.iy + 1);
        mark(c.ix + dx, c.iy + 2);
      }
    }
    return { ox: this.cx - M / 2 - half * M, oy: this.cy - M / 2 - half * M, cell: M, size, dirs };
  }

  /** 这一点（世界坐标）露出来的是铁水湖吗：不在平台和平台的边（护栏、南边侧面）底下 */
  private lakeShows(x: number, y: number): boolean {
    return !this.litRects.some((r) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1);
  }

  /** 这一点（世界坐标）是圆池里灌了的铁水、还是灌满的水渠中间（冒泡用；渠很窄，只算中线附近） */
  private moltenKind(x: number, y: number): MeltKind | null {
    if (this.flooded(x, y)) return 'lake';
    const P = this.pool;
    const fill = this.pour?.poolFill ?? 0;
    if (P && fill > 0 && Math.hypot(x - P.x, y - P.y) < P.r * Math.sqrt(fill) - 16) return 'pool';
    const front = this.front;
    if (front < 0) return null;
    const M = FORGE.molten.cell;
    const ix = Math.round((x - this.cx) / M);
    const iy = Math.round((y - this.cy) / M);
    const c = this.trough.find((q) => q.ix === ix && q.iy === iy);
    if (!c || front - c.d < 1) return null;
    const ox = x - (this.cx + ix * M);
    const oy = y - (this.cy + iy * M);
    // 这一格的渠是横的还是竖的（往左右 / 上下接着别的渠格或开口）：泡只冒在渠的中线附近
    const w = this.bedHalf - 10;
    const has = (dx: number, dy: number, bit: number) => c.open & bit || this.trough.some((q) => q.ix === ix + dx && q.iy === iy + dy);
    const horiz = has(1, 0, 2) || has(-1, 0, 8);
    const vert = has(0, -1, 1) || has(0, 1, 4);
    if (!((horiz && Math.abs(oy) < w) || (vert && Math.abs(ox) < w))) return null;
    const z = this.shape.zones.find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1);
    return z && !this.zoneOn(z.id) ? null : 'channel';
  }

  /**
   * 圆池喷发：池满了以后隔一阵（FORGE.melt.erupt.every）一次——憋 warnSec 秒（翻滚越来越凶、池心鼓起一个大包）→ 大包破开、
   * 喷 burstSec 秒（铁水柱往上喷、四周溅一圈、闪光、镜头震；levels/forge.ts 管粒子和声音）→ calmSec 秒慢慢平息。只是画面，不伤人
   */
  private updateErupt(dt: number): 'warn' | 'burst' | null {
    const E = FORGE.melt.erupt;
    const P = this.pool;
    if (!P || (this.pour?.poolFill ?? 0) < 1) return null;
    let ev: 'warn' | 'burst' | null = null;
    if (this.eruptT < 0) {
      this.eruptWait -= dt;
      if (this.eruptWait <= 0) {
        this.eruptT = 0;
        ev = 'warn';
      }
    } else {
      const was = this.eruptT;
      this.eruptT += dt;
      if (was < E.warnSec && this.eruptT >= E.warnSec) ev = 'burst';
      if (this.eruptT >= E.warnSec + E.burstSec + E.calmSec) {
        this.eruptT = -1;
        this.eruptWait = E.every[0] + Math.random() * (E.every[1] - E.every[0]);
      }
    }
    this.surface?.setChurn(this.eruptChurn);
    // 池心拱起：憋的时候 0 → 1，爆了以后 0.3 秒塌回去
    const t = this.eruptT;
    const hk = t < 0 ? 0 : t < E.warnSec ? t / E.warnSec : Math.max(0, 1 - (t - E.warnSec) / 0.3);
    this.surface?.setHeave(P.x, P.y, hk);
    return ev;
  }

  /** 喷发：池面从池心荡开几圈涟漪，从 r0 美术像素那么大开始 */
  poolRipple(r0: number): void {
    if (this.pool) this.surface?.startRipple(this.pool.x, this.pool.y, r0);
  }

  /** 喷发溅出来的铁水滴落回池子：池面冒一个小泡（落点、很小、很快破） */
  dropSplash(x: number, y: number): void {
    this.surface?.addBubble(x, y, 1.5 + Math.random() * 1.5, 0.45, 'pool');
  }

  /** 喷发到哪了：0 平时，憋的时候 0 → 1，喷的时候 1，之后慢慢回到 0 */
  get eruptChurn(): number {
    const E = FORGE.melt.erupt;
    const t = this.eruptT;
    if (t < 0) return 0;
    if (t < E.warnSec) return t / E.warnSec;
    if (t < E.warnSec + E.burstSec) return 1;
    return Math.max(0, 1 - (t - E.warnSec - E.burstSec) / E.calmSec);
  }

  /** 正在喷（往上喷铁水柱的那几秒）：0–1 喷到第几成；没在喷 = -1 */
  get eruptBurst(): number {
    const E = FORGE.melt.erupt;
    const t = this.eruptT - E.warnSec;
    return t >= 0 && t < E.burstSec ? t / E.burstSec : -1;
  }

  /**
   * 工段的地板从整张地板烤图里拆出来（会沉的那几块）：各自一张图（一个美术像素一格），整张图上那块擦掉。
   * 之后这块地板能自己抖、往下沉、被铁水漫过
   */
  private splitZones(rt: Phaser.GameObjects.RenderTexture): void {
    const s = 2;
    for (const za of this.zoneArt.values()) za.img?.destroy();
    this.zoneArt.clear();
    const cut = this.scene.make.graphics({ x: 0, y: 0 }, false).fillStyle(0xffffff, 1);
    for (const z of this.shape.zones) {
      if (!this.layout.sinkOrder.includes(z.id)) continue;
      const w = Math.round((z.x1 - z.x0) / s);
      const h = Math.round((z.y1 - z.y0) / s);
      const img = this.scene.add.renderTexture(z.x0, z.y0, w, h).setOrigin(0).setScale(s).setDepth(rt.depth);
      // 整张地板图没有贴图编号，按物件画进去：临时缩回 1 倍（画完位置会自己回去）
      rt.setScale(1);
      img.draw(rt, (rt.x - z.x0) / s, (rt.y - z.y0) / s);
      rt.setScale(s);
      cut.fillRect(z.x0, z.y0, z.x1 - z.x0, z.y1 - z.y0);
      this.zoneArt.set(z.id, { img, x: z.x0, y: z.y0, parts: [], jx: 0, jy: 0, jt: 0 });
    }
    cut.setScale(1 / s);
    rt.erase(cut, -rt.x / s, -rt.y / s);
    cut.destroy();
  }

  /** 这块工段（会沉的）现在往下沉了多少像素、抖到哪、多暗 / 多烫、护栏这些还剩几成；没在动 = null */
  zoneMotion(id: string): { drop: number; jx: number; jy: number; tint: number; parts: number; hidden: boolean } | null {
    const ph = this.floors.phase(id);
    const za = this.zoneArt.get(id);
    if (!za || ph === 'up') return null;
    const L = FORGE.sinkLook;
    const k = this.floors.progress(id);
    const mix = (a: number, b: number, f: number) => {
      const ca = Phaser.Display.Color.ValueToColor(a);
      const cb = Phaser.Display.Color.ValueToColor(b);
      const c = Phaser.Display.Color.Interpolate.ColorWithColor(ca, cb, 100, Math.round(Math.max(0, Math.min(1, f)) * 100));
      return Phaser.Display.Color.GetColor(c.r, c.g, c.b);
    };
    if (ph === 'warn') return { drop: 0, jx: za.jx, jy: za.jy, tint: 0xffffff, parts: 1, hidden: false };
    if (ph === 'sinking') return { drop: snap(L.drop * k), jx: za.jx, jy: za.jy, tint: mix(0xffffff, L.dark, k), parts: 1 - Math.max(0, (k - 0.4) / 0.6), hidden: false };
    if (ph === 'sunk') return { drop: L.drop, jx: 0, jy: 0, tint: L.dark, parts: 0, hidden: true };
    return { drop: snap(L.drop * (1 - k)), jx: 0, jy: 0, tint: mix(L.hot, 0xffffff, k), parts: k, hidden: false };
  }

  /** 铁水从这块工段四边往里漫了多深（世界像素；0 = 没漫）：慢慢沉时 0 → 漫满，沉着时满的，升的时候从中间往外退 */
  private floodFront(id: string): number {
    const ph = this.floors.phase(id);
    const z = this.shape.zone(id);
    if (!z || ph === 'up' || ph === 'warn') return 0;
    const full = Math.min(z.x1 - z.x0, z.y1 - z.y0) / 2 + FORGE.sinkLook.jag * 4;
    const k = this.floors.progress(id);
    return ph === 'sinking' ? full * k : ph === 'sunk' ? full : full * (1 - k);
  }

  /** 每帧：会沉的工段——预警时乱抖，慢慢沉时往下沉、变暗，护栏这些跟着沉、淡掉；沉着时看不见；升的时候反过来 */
  private animateZones(): void {
    const L = FORGE.sinkLook;
    for (const [id, za] of this.zoneArt) {
      const ph = this.floors.phase(id);
      // 抖：预警时越来越凶，慢慢沉的时候越来越小
      za.jt -= this.scene.game.loop.delta / 1000;
      if (za.jt <= 0) {
        za.jt = 1 / L.shakeHz;
        const k = this.floors.progress(id);
        const amp = ph === 'warn' ? L.shake[0] + (L.shake[1] - L.shake[0]) * k : ph === 'sinking' ? L.shake[0] * (1 - k) * 2 : 0;
        za.jx = snap((Math.random() * 2 - 1) * amp);
        za.jy = snap((Math.random() * 2 - 1) * amp * 0.6);
      }
      const m = this.zoneMotion(id) ?? { drop: 0, jx: 0, jy: 0, tint: 0xffffff, parts: 1, hidden: false };
      if (za.img) {
        za.img.setPosition(za.x + m.jx, za.y + m.drop + m.jy).setVisible(!m.hidden);
        if (m.tint === 0xffffff) za.img.clearTint();
        else za.img.setTint(m.tint);
      }
      for (const p of za.parts) {
        p.o.setPosition(p.x + m.jx, p.y + m.drop + m.jy).setAlpha(m.parts).setVisible(m.parts > 0.01);
        if (m.tint === 0xffffff) p.o.clearTint();
        else p.o.setTint(m.tint);
      }
    }
  }

  /** 这一点（世界坐标）是不是被漫进沉下去的工段的铁水盖着 */
  flooded(x: number, y: number): boolean {
    const z = this.shape.zones.find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1);
    if (!z || !this.layout.sinkOrder.includes(z.id)) return false;
    const f = this.floodFront(z.id);
    return f > 0 && Math.min(x - z.x0, z.x1 - x, y - z.y0, z.y1 - y) < f;
  }

  /** 水渠灌了几成（0–1；画地面变暖的光用） */
  get moltenFill(): number {
    if (this.front < 0 || this.trough.length === 0) return 0;
    const maxD = Math.max(...this.trough.map((t) => t.d)) + 1;
    return Math.min(1, this.front / maxD);
  }

  /**
   * 热浪（src/game/forgeHeat.ts）要的：圆池里铁水面现在多大（按满了几成）、灌了铁水的渠格子（整格灌满的按一整格、
   * 前沿那格按长出来多少；沉下去 / 正在升的工段里的不算）。没浇的时候都没有
   */
  heatAreas(): { pool: { x: number; y: number; r: number } | null; cells: { x0: number; y0: number; x1: number; y1: number }[] } {
    const P = this.pool;
    const fill = this.pour?.poolFill ?? 0;
    const pool = P && fill > 0 ? { x: P.x, y: P.y, r: P.r * Math.sqrt(fill) } : null;
    const cells: { x0: number; y0: number; x1: number; y1: number }[] = [];
    const front = this.front;
    if (front >= 0) {
      const M = FORGE.molten.cell;
      for (const c of this.trough) {
        const f = Math.min(1, front - c.d);
        if (f <= 0) continue;
        const x = this.cx + c.ix * M;
        const y = this.cy + c.iy * M;
        const z = this.shape.zones.find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1);
        if (z && !this.zoneOn(z.id)) continue;
        // 正在灌的那格按画出来的铁水算（下面 channelRects），灌满的整格都烫
        if (f >= 1) cells.push({ x0: x - M / 2, y0: y - M / 2, x1: x + M / 2, y1: y + M / 2 });
      }
      for (const r of this.channelRects(front, true)) {
        const z = this.shape.zones.find((q) => (r.x0 + r.x1) / 2 >= q.x0 && (r.x0 + r.x1) / 2 <= q.x1 && (r.y0 + r.y1) / 2 >= q.y0 && (r.y0 + r.y1) / 2 <= q.y1);
        if (!z || this.zoneOn(z.id)) cells.push(r);
      }
    }
    return { pool, cells };
  }

  /** 骑士被锤子砸飞：给一个往外的速度，慢慢停下 */
  knock(vx: number, vy: number): void {
    this.knockX = vx;
    this.knockY = vy;
  }

  /** 骑士这一帧被砸飞带着走多少（位移） */
  carry(dt: number): { x: number; y: number } {
    const out = { x: this.knockX * dt, y: this.knockY * dt };
    const k = Math.exp(-dt * FORGE.hammer.knockDecay);
    this.knockX *= k;
    this.knockY *= k;
    return out;
  }

  /** 每帧：流场、锤子、蒸汽往前走；kx/ky 骑士位置、speed 骑士这一档的速度（吹开蒸汽用） */
  update(dt: number, kx: number, ky: number, now: number, knightR = 22): ForgeEvents {
    this.t += dt;
    const floor = this.floors.update(dt, now);
    const lever = this.floors.touchLever(kx, ky, FORGE.floor.leverRadius + knightR);
    // 刚被拉杆拉的那块，这一帧也算开始预警
    if (lever >= 0 && !floor.warn.includes(this.levers[lever].zone)) floor.warn.push(this.levers[lever].zone);
    for (const id of floor.sink) {
      this.shape.setZone(id, false);
      // 那块上的机关停下、回到等待
      this.hammers.forEach((h, i) => {
        if (this.hammerZone[i] === id) h.cycle.reset();
      });
    }
    for (const id of floor.up) this.shape.setZone(id, true);
    const ev: ForgeEvents = { floor, lever, slams: [], warns: [], pour: [], poolBurn: 0, erupt: null };
    if (this.pour) ev.pour = this.pour.update(dt);
    // 圆池满了以后烫骑士（照炉渣滩：每 tick 秒掉一口，第一口进去马上掉）
    const P = this.pool;
    if (P && this.pour && this.pour.poolFill > 0.5 && Math.hypot(kx - P.x, ky - P.y) < P.r - FORGE.pool.inset) {
      this.poolTick -= dt;
      if (this.poolTick <= 0) {
        this.poolTick = FORGE.pool.tick;
        ev.poolBurn = FORGE.pool.dps * FORGE.pool.tick;
      }
    } else this.poolTick = 0;
    ev.erupt = this.updateErupt(dt);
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
    return ev;
  }

  /** 每帧在镜头定下来之后：预警圈、锤子、铁水、桶 */
  render(): void {
    this.animateZones();
    const g = this.groundG.clear();
    const air = this.airG.clear();
    const cam = this.scene.cameras.main;
    const vx0 = cam.scrollX - 300;
    const vy0 = cam.scrollY - 600;
    const vx1 = cam.scrollX + cam.width + 300;
    const vy1 = cam.scrollY + cam.height + 300;
    const near = (x: number, y: number) => x > vx0 && x < vx1 && y > vy0 && y < vy1;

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

    this.spillUsed.clear();
    this.poursUsed.clear();
    this.impactPts.length = 0;
    // 瀑布要先算出来（着色器的遮罩里要有它）
    this.fallRects.length = 0;
    this.fallLit.length = 0;
    this.heads.length = 0;
    this.drawEdgePours(g, near);
    this.drawMolten(g, near);
    this.drawFloors(g);
    this.drawJoints(g, near);
    for (const [k, v] of this.pours) {
      if (this.poursUsed.has(k)) continue;
      v.im.setVisible(false);
      v.splash?.setVisible(false);
    }
    for (const [k, v] of this.spills) {
      const on = this.spillUsed.has(k);
      v.s.setVisible(on);
      v.splash.setVisible(on && v.splash.getData('on') === true);
    }
    if (this.ladle) this.updateLadle();
    else this.drawBucket(air);
    this.drawLevers(g);
    // 离镜头近的几个落点交给铁水湖
    if (this.sea) {
      const cam = this.scene.cameras.main;
      const cx = cam.scrollX + cam.width / 2;
      const cy = cam.scrollY + cam.height / 2;
      this.impactPts.sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy));
      this.sea.setImpacts(this.impactPts.slice(0, FORGE.pourImpact.max));
    }
    this.sea?.update(this.t);
    this.surface?.update(this.t);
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
        // 整块一暗一亮（人在工段深处也看得到；GameScene 另外让镜头跟着抖）。洋红的框和感叹号在 forgeWarn.ts（画在光照图上面）
        // 拆出来的地板在抖，这层一暗一亮跟着它（同一个偏移）
        const za = this.zoneArt.get(z.id);
        g.fillStyle(0x000000, on ? 0.28 + 0.22 * k : 0.06).fillRect(z.x0 + (za?.jx ?? 0), z.y0 + (za?.jy ?? 0), w, h);
      }
      // 慢慢沉 / 沉着 / 升着：拆出来的地板自己往下沉（animateZones），铁水在着色器里漫上来（drawMoltenSurface）
    }
  }

  /**
   * 铁水：前沿沿着槽一格格往前流（走到的格子灌满，最前面那格按流进去多少画一截），
   * 灌满的格子里按像素一闪一闪（每 0.1 秒换一次亮点的位置），不是整块平移或淡入
   */
  /**
   * 圆池、水渠里的铁水（有铁水图时）：每帧把灌满的形状画进遮罩——圆池按满了几成的半径（按美术像素一格格的台阶圆）、
   * 满了以后出水口那一截、灌满的渠格子（往相邻灌满的格子、圆池、流出平台的开口连过去）、前沿那一格往外长的一小团。
   * 沉下去 / 正在升的工段里的渠不画（那里是坑）。返回 false = 没有铁水图，照旧画平涂
   */
  private drawMoltenSurface(): boolean {
    const surf = this.surface;
    const mask = this.surfaceMask;
    if (!surf || !mask) return false;
    mask.clear().fillStyle(0xffffff, 1);
    let any = false;
    const P = this.pool;
    const fill = this.pour?.poolFill ?? 0;
    const front = this.front;
    const M = FORGE.molten.cell;
    const half = M / 2;
    const inner = this.bedHalf;
    if (P && fill > 0) {
      any = true;
      const r = Math.max(6, Math.round((P.r * Math.sqrt(fill)) / 2) * 2);
      // 台阶圆：每 2 像素一行，宽度取整到 2 像素
      for (let dy = -r; dy < r; dy += 2) {
        const w = Math.round(Math.sqrt(Math.max(0, r * r - (dy + 1) * (dy + 1))) / 2) * 2;
        if (w > 0) mask.fillRect(snap(P.x) - w, snap(P.y) + dy, w * 2, 2);
      }
      if (fill >= 1 && front >= 0) {
        for (const c of this.trough) {
          const x = this.cx + c.ix * M;
          const y = this.cy + c.iy * M;
          if (!c.open || Math.hypot(x - P.x, y - P.y) > P.r + M) continue;
          // 池边到这格靠池子那条边（这格里面的铁水按前沿往里伸，见 channelRects）
          const ex = x === P.x ? x : x + Math.sign(P.x - x) * half;
          const ey = y === P.y ? y : y + Math.sign(P.y - y) * half;
          const x0 = Math.min(ex, P.x) - (x === P.x ? inner : 0);
          const x1 = Math.max(ex, P.x) + (x === P.x ? inner : 0);
          const y0 = Math.min(ey, P.y) - (y === P.y ? inner : 0);
          const y1 = Math.max(ey, P.y) + (y === P.y ? inner : 0);
          mask.fillRect(x0, y0, x1 - x0, y1 - y0);
        }
      }
    }
    if (front >= 0) {
      // 沉下去的工段里的渠照画（铁水漫过来的地方着色器按湖画）；工段和中厅交界的横梁那几条不画（铁水从横梁底下穿过去）
      const rims = this.rimNow();
      for (const r0 of this.moltenShape(front)) {
        let parts = [r0];
        for (const b of rims) parts = parts.flatMap((p) => ForgeLevel.minus(p, b));
        for (const r of parts) mask.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
        any = true;
      }
    }
    // 瀑布（drawEdgePours 先算好的）
    for (const r of this.fallRects) {
      mask.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
      any = true;
    }
    // 沉下去的工段：整块都在遮罩里，着色器按铁水从四边漫进来多深决定哪里是铁水、哪里透明（露出底下的地板）
    let fi = 0;
    for (const z of this.shape.zones) {
      if (!this.layout.sinkOrder.includes(z.id) || fi >= 4) continue;
      const front = this.floodFront(z.id);
      surf.setFlood(fi++, front > 0 ? z : null, front);
      if (front > 0) {
        mask.fillRect(z.x0, z.y0, z.x1 - z.x0, z.y1 - z.y0);
        any = true;
      }
    }
    // 往前流的头（水渠里的、刚翻过边沿的瀑布）最亮
    surf.setHeads(this.heads);
    surf.setShown(any);
    return true;
  }

  private drawMolten(g: Phaser.GameObjects.Graphics, near: (x: number, y: number) => boolean): void {
    if (this.drawMoltenSurface()) return;
    const step = Math.floor(this.t * 10);
    // 圆池：浇的时候从落点往外一圈圈满（半径按面积长），满了以后整池是铁水，零星亮点逐帧换位置
    const P = this.pool;
    const fill = this.pour?.poolFill ?? 0;
    if (P && fill > 0 && near(P.x, P.y)) {
      // 先画出水口（画到圆心为止，再盖上池面）——满了以后：池边到第一格水渠之间的出水口也灌上（水渠开始往外流的那一刻起）
      if (fill >= 1 && this.front >= 0) {
        const M = FORGE.molten.cell;
        const w = this.bedHalf;
        for (const c of this.trough) {
          const x = this.cx + c.ix * M;
          const y = this.cy + c.iy * M;
          if (!c.open || Math.hypot(x - P.x, y - P.y) > P.r + M) continue;
          const ex = x === P.x ? x : x + Math.sign(P.x - x) * (M / 2);
          const ey = y === P.y ? y : y + Math.sign(P.y - y) * (M / 2);
          const x0 = Math.min(ex, P.x) - (x === P.x ? w : 0);
          const x1 = Math.max(ex, P.x) + (x === P.x ? w : 0);
          const y0 = Math.min(ey, P.y) - (y === P.y ? w : 0);
          const y1 = Math.max(ey, P.y) + (y === P.y ? w : 0);
          g.fillStyle(C.molten0, 1).fillRect(x0, y0, x1 - x0, y1 - y0);
          g.fillStyle(C.molten1, 1).fillRect(x === P.x ? x - 2 : x0, y === P.y ? y - 2 : y0, x === P.x ? 4 : x1 - x0, y === P.y ? 4 : y1 - y0);
        }
      }
      const r = Math.max(6, Math.round((P.r * Math.sqrt(fill)) / 2) * 2);
      g.fillStyle(C.molten0, 1).fillCircle(P.x, P.y, r);
      g.fillStyle(C.molten1, 1).fillCircle(P.x, P.y, Math.max(2, r - 14));
      for (let i = 0; i < 26; i++) {
        if (hash(i, step, 31) > 0.6) continue;
        const a = hash(i * 3, step, 7) * TAU;
        const d = Math.sqrt(hash(i * 5, step, 13)) * (r - 18);
        const px = Math.round((P.x + Math.cos(a) * d) / 2) * 2;
        const py = Math.round((P.y + Math.sin(a) * d) / 2) * 2;
        g.fillStyle(i % 3 === 0 ? C.molten3 : C.molten2, 1).fillRect(px, py, i % 4 === 0 ? 4 : 2, 2);
      }
    }
    const front = this.front;
    if (front < 0) return;
    const M = FORGE.molten;
    const half = M.cell / 2;
    const inner = this.bedHalf;
    // 铁水的形状（前沿从后面那截往前伸，见 channelRects）
    g.fillStyle(C.molten0, 1);
    for (const r of this.channelRects(front)) if (near((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)) g.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
    const full = new Set<string>();
    for (const c of this.trough) if (front - c.d >= 1) full.add(`${c.ix},${c.iy}`);
    for (const c of this.trough) {
      const f = Math.min(1, front - c.d);
      if (f < 1) continue;
      const x = this.cx + c.ix * M.cell;
      const y = this.cy + c.iy * M.cell;
      if (!near(x, y)) continue;
      // 灌满的格子：中线和亮点
      const L = full.has(`${c.ix - 1},${c.iy}`) || c.open & 8 ? half : inner;
      const R = full.has(`${c.ix + 1},${c.iy}`) || c.open & 2 ? half : inner;
      const U = full.has(`${c.ix},${c.iy - 1}`) || c.open & 1 ? half : inner;
      const D = full.has(`${c.ix},${c.iy + 1}`) || c.open & 4 ? half : inner;
      // 中间一道细亮线（顺着渠的方向）；暗红为底，骑士的热光仍是场上最亮的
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

  /**
   * 流出平台边：灌满的渠流到平台边的那几格，从渠口往外一截铁水往下淌、落进湖里（正式的逐帧图等美术出）。
   * 2026-11-29 修：原来写在旧的铁水画法里，圆池、水渠换成着色器以后那段一开头就返回了，平台边的铁水流一直没画出来
   */
  private drawEdgePours(g: Phaser.GameObjects.Graphics, near: (x: number, y: number) => boolean): void {
    const front = this.front;
    if (front < 0) return;
    const M = FORGE.molten.cell;
    const half = M / 2;
    for (const c of this.trough) {
      if (!c.open || front - c.d < 1) continue;
      const x = this.cx + c.ix * M;
      const y = this.cy + c.iy * M;
      if (!near(x, y) || this.nearPool(x, y, M)) continue;
      // 这格所在的工段沉下去了：渠口在铁水里，不往外淌
      const z = this.shape.zones.find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1);
      const ph = z ? this.floors.phase(z.id) : 'up';
      if (ph !== 'up' && ph !== 'warn') continue;
      for (const [dx, dy, bit] of [[0, -1, 1], [1, 0, 2], [0, 1, 4], [-1, 0, 8]] as const) {
        if (!(c.open & bit)) continue;
        // 前沿过了渠口多远（世界像素）：瀑布从这时候起一股细的翻过边沿往下走
        this.pourOut(g, x + dx * half, y + dy * half, dx, dy, 'edge', c.ix * 31 + c.iy, (front - c.d - 1) * M);
      }
    }
  }

  /**
   * 铁水从 (x, y)（渠口 / 渠出平台的那条边）往 (dx, dy) 那边流下去。有正式图（forge_px_spill）：一股竖着往下淌的铁水 + 底下一朵水花；
   * 朝南（往镜头这边）的从边上一直淌下去，朝东西的在边外面往下淌，朝北的流到平台 / 中厅后面看不见，只在边外冒一朵水花。没图画占位（drawFall）
   */
  private pourOut(g: Phaser.GameObjects.Graphics, x: number, y: number, dx: number, dy: number, kind: 'edge' | 'joint', seed: number, past = Infinity): void {
    // 流出平台的那几股：有逐帧图就用逐帧图；记下落进湖的地方（湖面在那里翻亮、荡涟漪；FORGE.pourImpact）
    if (kind === 'edge') {
      // 南、东、西：瀑布用水渠同一个着色器画（有着色器时）；北：美术那一卷
      const shaderFall = dy !== -1 && !!this.surface;
      if (shaderFall || (dy === -1 && this.has('forge_px_pour_n'))) {
        const I = FORGE.pourArt.impact;
        const off = dy === 1 ? I.s : dy === -1 ? I.n : I.side;
        // 瀑布落到湖面了，湖面才翻亮、荡涟漪
        const reached = shaderFall ? this.fallAt(`${Math.round(x)},${Math.round(y)}`, snap(x), snap(y), dx, dy, seed, past) : true;
        if (!shaderFall) this.pourArtAt(`${Math.round(x)},${Math.round(y)}`, snap(x), snap(y), dx, dy, seed);
        if (reached) this.impactPts.push({ x: x + off[0] * (dx === 0 ? 1 : dx), y: y + off[1], seed });
        return;
      }
      const F = FORGE.pourFall;
      const ix = dx === 0 ? x : x + dx * F.sideOut;
      const iy = dy === -1 ? y - F.behind : dx === 0 ? y + F.edgeSouth : y - F.sideUp + F.edgeSide;
      this.impactPts.push({ x: ix, y: iy, seed });
    }
    if (!this.has('forge_px_spill')) {
      this.drawFall(g, x, y, dx, dy, kind === 'edge' ? FORGE.pourFall.edge : FORGE.pourFall.joint, seed);
      return;
    }
    const F = FORGE.pourFall;
    const depth = kind === 'edge' ? -8.85 : -4.4;
    const key = `${kind}:${Math.round(x)},${Math.round(y)}`;
    if (dy === -1) {
      this.spillAt(key, x, y - F.behind, 0, depth);
      return;
    }
    const len = kind === 'edge' ? (dy === 1 ? F.edgeSouth : F.edgeSide) : F.joint;
    const sx = dx === 0 ? x : x + dx * F.sideOut;
    const sy = dx === 0 ? y : y - F.sideUp;
    this.spillAt(key, sx, sy, len, depth);
  }

  /**
   * 瀑布（锚点 (x, y) = 渠中线和平台边的交点）：渠宽的铁水往下流（着色器按渠画：宽度、渣块、颜色都和水渠一样，流得快），
   * 南边顺着侧面往下、东西在边外往下落（瀑布那几条在主光照图上算平台的光照，见 paintOutside）；底下接美术的水花（画在光照上面）
   */
  private fallAt(key: string, x: number, y: number, dx: number, dy: number, seed: number, past = Infinity): boolean {
    const A = FORGE.pourArt;
    const Fl = A.fall;
    const w = this.bedHalf;
    // 瀑布的头走到哪了：渠里的前沿过了渠口多远 × 瀑布流得快几倍（先一股细的翻过边沿往下走，后面跟着变宽，见 src/rules/forgeStream.ts）
    const head = past * Fl.speed;
    if (head <= 0) return false;
    // 瀑布流得快几倍，细流、变宽那几段也按这个倍数拉长：瀑布某处有多宽 = 那团铁水翻过边沿时渠口有多宽（渠口还是细流，瀑布就不会先变宽）
    const base = this.streamCfg();
    const k = Fl.speed;
    const cfg = { ...base, lead: base.lead * k, taper: base.taper * k, nose: base.nose * k, wobScale: base.wobScale * k };
    let sx = x;
    let sy = y;
    let reach: number;
    let tip: { x: number; y: number } | null;
    if (dy === 1) {
      reach = Fl.southLen + 2;
      tip = streamSlices(this.fallRects, x, y - 2, 0, 1, 0, reach, 0, head, this.t, cfg);
      this.fallLit.push({ x0: x - w, y0: y - 2, x1: x + w, y1: y - 2 + Math.min(reach, head) });
      sy = y + A.splashDrop;
    } else {
      const fx = x + dx * Fl.sideOut;
      // 渠口到下落那一截（翻过边沿），再往下落
      const lip = Fl.sideOut + 2 + w;
      reach = lip + Fl.sideLen + 2;
      tip = streamSlices(this.fallRects, x - 2 * dx, y, dx, 0, 0, lip, 0, head, this.t, cfg)
        ?? streamSlices(this.fallRects, fx, y, 0, 1, -w, Fl.sideLen + 2, lip, head, this.t, cfg);
      this.fallLit.push(dx > 0 ? { x0: x - 2, y0: y - w, x1: fx + w, y1: y + w } : { x0: fx - w, y0: y - w, x1: x + 2, y1: y + w });
      if (head > lip) this.fallLit.push({ x0: fx - w, y0: y - w, x1: fx + w, y1: y + Math.min(Fl.sideLen + 2, head - lip) });
      sx = fx;
      sy = y + Fl.sideLen;
    }
    if (tip) this.heads.push(tip);
    const reached = head >= reach;
    if (!reached) {
      this.pours.get(key)?.im.setVisible(false);
      return false;
    }
    if (!this.has('forge_px_pour_splash')) return true;
    let v = this.pours.get(key);
    if (!v) {
      const sc = this.scene;
      // 画在光照上面（铁水自己发光；不然跨在平台和铁水湖两种光照的分界线上会一半黄一半红），盖住瀑布的底端
      const im = sc.add.sprite(sx, sy, 'forge_px_pour_splash', 0).setOrigin(...originOf('forge_px_pour_splash')).setScale(displayScale(sc, 'forge_px_pour_splash'))
        .setDepth(LIGHTING.depth + A.splashAboveLight);
      // 东西：水花伸进平台（护栏条以里）的那半截裁掉（湖在平台下面，那部分被平台挡住）
      if (dx !== 0) {
        const fw = im.frame.width;
        const ax = originOf('forge_px_pour_splash')[0] * fw;
        const cut = Math.round(ax + (x + dx * Fl.railOut - sx) / 2);
        if (dx > 0) im.setCrop(cut, 0, fw - cut, im.frame.height);
        else im.setCrop(0, 0, cut, im.frame.height);
      }
      v = { im, splash: null, seed };
      this.pours.set(key, v);
    }
    this.poursUsed.add(key);
    v.im.setFrame(Math.floor(this.t * A.fps + seed) % 8).setVisible(true);
    return true;
  }

  /**
   * 平台边铁水的逐帧图（锚点 (x, y) = 渠中线和平台边的交点）：南边 = 顺着侧面淌下来 + 底下的水花；东西 = 整段带水花（西边左右翻）；
   * 北边 = 翻过边沿那一卷，画在北边护栏后面。按位置记着，这一帧没用到的藏起来
   */
  private pourArtAt(key: string, x: number, y: number, dx: number, dy: number, seed: number): void {
    const A = FORGE.pourArt;
    let v = this.pours.get(key);
    if (!v) {
      const sc = this.scene;
      const art = dy === 1 ? 'forge_px_pour_s' : dy === -1 ? 'forge_px_pour_n' : 'forge_px_pour_side';
      const [ox, oy] = originOf(art);
      const im = sc.add.sprite(x, y, art, 0).setScale(displayScale(sc, art));
      if (dx === -1) im.setFlipX(true).setOrigin(1 - ox, oy);
      else im.setOrigin(ox, oy);
      // 南、东、西：侧面（−8.9）上面、护栏下面；北：北边护栏后面一点
      const E = FORGE.sea.edge;
      im.setDepth(dy === -1 ? ysort(y + E.railDropN - 2) - 0.0002 : -8.85);
      let splash: Phaser.GameObjects.Sprite | null = null;
      if (dy === 1 && this.has('forge_px_pour_splash')) {
        splash = sc.add.sprite(x, y + A.splashDrop, 'forge_px_pour_splash', 0).setOrigin(...originOf('forge_px_pour_splash')).setScale(displayScale(sc, 'forge_px_pour_splash')).setDepth(-8.849);
      }
      v = { im, splash, seed };
      this.pours.set(key, v);
    }
    this.poursUsed.add(key);
    // 一帧一帧地流（同一个时钟、按位置错开一点，各股不一起跳）
    const f = Math.floor(this.t * A.fps + seed) % 8;
    v.im.setFrame(f).setVisible(true);
    v.splash?.setFrame(f).setVisible(true);
  }

  /** 一股往下淌的铁水：顶端 (x, y)、往下 len 长（0 = 只要底下的水花），贴图按整格往下走；底下一朵水花 */
  private spillAt(key: string, x: number, y: number, len: number, depth: number): void {
    let v = this.spills.get(key);
    if (!v) {
      const s = this.scene.add.tileSprite(0, 0, 32, 56, 'forge_px_spill').setOrigin(0.5, 0).setTileScale(2).setDepth(depth);
      const splash = this.scene.add.image(0, 0, this.has('forge_px_ladle_splash') ? 'forge_px_ladle_splash' : '__WHITE', 0).setOrigin(0.5, 0.75).setScale(2).setDepth(depth + 0.001);
      v = { s, splash };
      this.spills.set(key, v);
    }
    this.spillUsed.add(key);
    const h = Math.max(2, Math.round(len / 2) * 2);
    v.s.setPosition(snap(x), snap(y)).setSize(32, h).setVisible(len > 0);
    // 往下淌：贴图每秒往下走 FORGE.pourFall.scroll 个美术像素（按整格走）
    v.s.tilePositionY = -Math.floor(this.t * FORGE.pourFall.scroll);
    const splashOn = this.has('forge_px_ladle_splash');
    v.splash.setData('on', splashOn);
    if (splashOn) v.splash.setPosition(snap(x), snap(y + len)).setFrame(Math.floor(this.t * 12 + key.length) % 8);
  }

  /**
   * 铁水桶（正式图）：降下来的时候满桶立着（tilt 第 0 帧）→ 歪过去开始浇（tilt 播一遍）→ 一直浇（pour 循环）→ 回正冒烟（back 播一遍，最后一帧是空桶）→ 空桶吊走。
   * 锚点是链子顶端；浇的那股铁水在图里一直流到最底下一行（manifest 的 stream），桶挂的位置让它正好落在圆池中心。链子从锚点往上接到画面外
   */
  private updateLadle(): void {
    const L = this.ladle!;
    const P = this.pool;
    const pour = this.pour;
    if (!P || !pour || pour.drop <= 0) {
      L.body.setVisible(false);
      L.chain.setVisible(false);
      L.splash.setVisible(false);
      return;
    }
    const e = ART.get('forge_px_ladle_pour') as { frameWidth?: number; origin?: number[]; stream?: { x: number; w: number; bottom: number } } | undefined;
    const ow = (e?.origin?.[0] ?? 0.5) * (e?.frameWidth ?? 83);
    const st = e?.stream ?? { x: 72, w: 8, bottom: 127 };
    const ax = P.x - (st.x + st.w / 2 - ow) * 2;
    const ay = P.y - st.bottom * 2 - (1 - pour.drop) * FORGE.pour.fromAbove;
    const fr = (id: string) => ART.get(id) as { frames?: number; fps?: number } | undefined;
    const T = fr('forge_px_ladle_tilt');
    const Pf = fr('forge_px_ladle_pour');
    const B = fr('forge_px_ladle_back');
    let key = 'forge_px_ladle_tilt';
    let f = 0;
    let splash = false;
    if (pour.phase === 'tilt') {
      f = Math.min((T?.frames ?? 1) - 1, Math.floor(pour.t * (T?.fps ?? 8)));
      splash = f >= (T?.frames ?? 1) - 1;
    } else if (pour.phase === 'pour') {
      key = 'forge_px_ladle_pour';
      f = Math.floor(pour.t * (Pf?.fps ?? 10)) % (Pf?.frames ?? 1);
      splash = true;
    } else if (pour.phase === 'untilt' || pour.phase === 'raise' || pour.phase === 'done') {
      key = 'forge_px_ladle_back';
      const n = B?.frames ?? 1;
      f = pour.phase === 'untilt' ? Math.min(n - 1, Math.floor(pour.t * (B?.fps ?? 8))) : n - 1;
      splash = pour.phase === 'untilt' && f < 3;
    }
    L.body.setTexture(key, f).setPosition(snap(ax), snap(ay)).setVisible(true);
    // 链子：从锚点往上接到画面外，高度按一节（14）取整，节和桶一起动
    const top = this.scene.cameras.main.scrollY - 40;
    const h = Math.max(14, Math.ceil((ay - top) / 14) * 14);
    L.chain.setPosition(snap(ax), snap(ay)).setSize(24, h).setVisible(this.has('forge_px_ladle_chain'));
    L.splash.setVisible(splash && this.has('forge_px_ladle_splash')).setPosition(snap(P.x), snap(P.y)).setFrame(Math.floor(this.t * 12) % 8);
  }

  /**
   * 一股往下淌的铁水（占位）：从 (x, y) 朝 (dx, dy) 伸出去 len 长、渠那么宽，里面亮点逐帧往外走（一格格挪，不是整块平移），尽头一圈火星
   */
  private drawFall(g: Phaser.GameObjects.Graphics, x: number, y: number, dx: number, dy: number, len: number, seed: number): void {
    const w = this.bedHalf;
    const step = Math.floor(this.t * 14);
    const horiz = dx !== 0;
    const x0 = horiz ? (dx > 0 ? x : x - len) : x - w;
    const y0 = horiz ? y - w : dy > 0 ? y : y - len;
    const ww = horiz ? len : w * 2;
    const hh = horiz ? w * 2 : len;
    g.fillStyle(C.molten0, 1).fillRect(x0, y0, ww, hh);
    g.fillStyle(C.molten1, 1).fillRect(horiz ? x0 : x - 2, horiz ? y - 2 : y0, horiz ? ww : 4, horiz ? 4 : hh);
    for (let i = 0; i < 6; i++) {
      const u = ((i / 6 + (step % 6) / 6) % 1) * len;
      const v = (hash(i, seed, 3) - 0.5) * (w * 2 - 6);
      const px = Math.round((x + dx * u + (horiz ? 0 : v)) / 2) * 2;
      const py = Math.round((y + dy * u + (horiz ? v : 0)) / 2) * 2;
      g.fillStyle(i % 2 ? C.molten3 : C.molten2, 1).fillRect(px, py, 2, 4);
    }
    // 尽头溅起的火星
    const ex = x + dx * len;
    const ey = y + dy * len;
    for (let i = 0; i < 5; i++) {
      if (hash(i, step + seed, 9) > 0.6) continue;
      const px = Math.round((ex + (hash(i, step, 11) - 0.5) * 40) / 2) * 2;
      const py = Math.round((ey + (hash(i, step, 17) - 0.5) * 24) / 2) * 2;
      g.fillStyle(C.molten3, 1).fillRect(px, py, 2, 2);
    }
  }

  /** 工段沉下去（沉着 / 升着）的时候：它和中厅之间的渠口，铁水往坑里淌（占位）；画在坑上面 */
  private drawJoints(g: Phaser.GameObjects.Graphics, near: (x: number, y: number) => boolean): void {
    if (this.front < 0) return;
    const M = FORGE.molten.cell;
    const front = this.front;
    for (const z of this.shape.zones) {
      const ph = this.floors.phase(z.id);
      if (ph !== 'sunk' && ph !== 'rise') continue;
      for (const c of this.trough) {
        if (front - c.d < 1) continue;
        const x = this.cx + c.ix * M;
        const y = this.cy + c.iy * M;
        if (!near(x, y) || this.shape.zones.find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1) === z) continue;
        for (const [dx, dy] of [[0, -1], [1, 0], [0, 1], [-1, 0]] as const) {
          const nx = x + dx * M;
          const ny = y + dy * M;
          if (!(nx >= z.x0 && nx <= z.x1 && ny >= z.y0 && ny <= z.y1)) continue;
          if (!this.trough.some((t) => t.ix === c.ix + dx && t.iy === c.iy + dy)) continue;
          this.pourOut(g, x + (dx * M) / 2, y + (dy * M) / 2, dx, dy, 'joint', c.ix * 17 + c.iy);
        }
      }
    }
  }

  /**
   * 开局吊下来的铁水桶（占位，正式图等美术会话出）：一根铁链从画面上方垂下来，吊着一个浇包；倾斜以后从嘴里浇一股铁水进圆池，落点溅火星。
   * 画在头顶那一层（比站着的东西高）
   */
  private drawBucket(air: Phaser.GameObjects.Graphics): void {
    const P = this.pool;
    const pour = this.pour;
    if (!P || !pour || pour.drop <= 0) return;
    const B = FORGE.pour;
    const cam = this.scene.cameras.main;
    const bx = P.x + B.bucketW * 0.35;
    const bottom = P.y - B.hang - (1 - pour.drop) * B.fromAbove;
    const a = -pour.tilt * 1.0;
    // 桶绕两只耳朵（桶口往下 1/4 处）转
    const px = bx;
    const py = bottom - B.bucketH * 0.75;
    const rot = (x: number, y: number): [number, number] => {
      const dx = x - px;
      const dy = y - py;
      return [px + dx * Math.cos(a) - dy * Math.sin(a), py + dx * Math.sin(a) + dy * Math.cos(a)];
    };
    // 铁链：从画面上方到耳朵
    const top = cam.scrollY - 40;
    for (let y = top; y < py - 8; y += 16) {
      air.fillStyle(0x000000, 1).fillRect(px - 6, y, 12, 14);
      air.fillStyle((Math.floor((y - top) / 16) % 2) === 0 ? 0x5a6170 : 0x3c4150, 1).fillRect(px - 4, y + 2, 8, 10);
    }
    const w = B.bucketW;
    const h = B.bucketH;
    const top0 = bottom - h;
    const poly = (pts: [number, number][], color: number) => {
      air.fillStyle(color, 1).fillPoints(pts.map(([x, y]) => new Phaser.Geom.Point(...rot(x, y))), true);
    };
    // 桶身（上宽下窄）、黑边、口上一圈铁水、嘴
    poly([[bx - w / 2 - 4, top0 - 4], [bx + w / 2 + 4, top0 - 4], [bx + w / 2 - 12, bottom + 4], [bx - w / 2 + 12, bottom + 4]], 0x000000);
    poly([[bx - w / 2, top0], [bx + w / 2, top0], [bx + w / 2 - 14, bottom], [bx - w / 2 + 14, bottom]], 0x2b2d34);
    poly([[bx - w / 2 + 6, top0 + 14], [bx + w / 2 - 6, top0 + 14], [bx + w / 2 - 10, top0 + 24], [bx - w / 2 + 10, top0 + 24]], 0x3c4150);
    poly([[bx - w / 2 - 22, top0 - 2], [bx - w / 2, top0 - 6], [bx - w / 2, top0 + 10]], 0x2b2d34);
    if (pour.poolFill < 1 || pour.phase === 'untilt') poly([[bx - w / 2 + 6, top0 + 2], [bx + w / 2 - 6, top0 + 2], [bx + w / 2 - 8, top0 + 8], [bx - w / 2 + 8, top0 + 8]], C.molten2);
    // 两只耳朵
    for (const sx of [-1, 1]) {
      const [ex, ey] = rot(bx + sx * (w / 2 + 4), py);
      air.fillStyle(0x000000, 1).fillRect(ex - 7, ey - 7, 14, 14);
      air.fillStyle(0x97773a, 1).fillRect(ex - 5, ey - 5, 10, 10);
    }
    // 那股铁水：从嘴到池面，亮点一格格往下走
    if (pour.pouring) {
      const [sx, sy] = rot(bx - w / 2 - 20, top0);
      const len = P.y - sy;
      if (len > 0) {
        const step = Math.floor(this.t * 16);
        air.fillStyle(C.molten0, 1).fillRect(Math.round(sx / 2) * 2 - 10, sy, 20, len);
        air.fillStyle(C.molten1, 1).fillRect(Math.round(sx / 2) * 2 - 6, sy, 12, len);
        for (let y = sy + ((step * 8) % 24); y < P.y; y += 24) air.fillStyle(C.molten3, 1).fillRect(Math.round(sx / 2) * 2 - 2, y, 4, 8);
        for (let i = 0; i < 10; i++) {
          if (hash(i, step, 21) > 0.6) continue;
          const fx = Math.round((sx + (hash(i, step, 5) - 0.5) * 90) / 2) * 2;
          const fy = Math.round((P.y - hash(i, step, 8) * 50) / 2) * 2;
          air.fillStyle(i % 2 ? C.molten3 : C.molten2, 1).fillRect(fx, fy, 4, 4);
        }
      }
    }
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

  /** 场内随机一块空地（摆物件用）：离墙 clear 以上，不压在铁砧上 */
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
      if (this.nearPool(x, y, 140)) continue;
      if (this.hammers.some((h) => Math.hypot(h.def.x - x, h.def.y - y) < FORGE.hammer.radius + 80)) continue;
      return { x, y };
    }
    return null;
  }

  /** 固定的灯在地上的位置（沿平台边的暖光）：箱子、油桶的落影背着它倒 */
  fixedLights(): FixedLight[] {
    const L = FORGE.sea.edgeLight;
    return this.edgeLights.map((l) => ({ x: l.x, y: l.y, r: L.radius, a: L.k }));
  }

  /** 光：平台边外铁水照上来的暖光（一明一暗）、刚砸完的锤子一闪、格栅底下、铁水槽、沉下去的坑 */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    const cam = this.scene.cameras.main;
    const EL = FORGE.sea.edgeLight;
    for (const l of this.edgeLights) {
      if (l.x < cam.scrollX - EL.radius || l.x > cam.scrollX + cam.width + EL.radius || l.y < cam.scrollY - EL.radius || l.y > cam.scrollY + cam.height + EL.radius) continue;
      add(l.x, l.y, EL.radius, EL.color, EL.k + EL.flicker * Math.sin(this.t * 2.3 + l.phase));
    }
    for (const f of this.flashes) add(f.x, f.y, 300, 0xfff0d0, f.t / 0.25);
    // 喷发：憋的时候池子越来越亮，喷的那一下一大片闪光
    const EC = this.eruptChurn;
    const EP = this.pool;
    if (EP && EC > 0) {
      const EL = FORGE.melt.erupt.light;
      // 爆的那一下的大闪光在 forgeErupt.ts（对准图里冠冲到最高那一帧）
      add(EP.x, EP.y, EL.radius * (0.6 + 0.4 * EC), FORGE.melt.bubbles.light.color, EL.k * EC * 0.5);
    }
    // 铁水泡破开：一下暖光，很快灭
    const BL = FORGE.melt.bubbles.light;
    for (let i = this.pops.length - 1; i >= 0; i--) {
      const k = 1 - (this.t - this.pops[i].t0) / BL.sec;
      if (k <= 0) this.pops.splice(i, 1);
      else add(this.pops[i].x, this.pops[i].y, BL.radius * Math.max(1, this.pops[i].k), BL.color, BL.k * k * Math.max(1, this.pops[i].k * 0.7));
    }
    // 铁格栅底下透上来的暗红（只算镜头附近的）
    const GL = FORGE.deck.grateLight;
    for (const s of this.grateSpots) {
      if (s.x < cam.scrollX - 300 || s.x > cam.scrollX + cam.width + 300 || s.y < cam.scrollY - 300 || s.y > cam.scrollY + cam.height + 300) continue;
      add(s.x, s.y, GL.radius, GL.color, GL.k * (0.85 + 0.15 * Math.sin(this.t * 1.7 + s.phase)));
    }
    // 圆池：满了几成就亮几成；浇的时候桶嘴下面那股铁水也亮
    const P = this.pool;
    const fill = this.pour?.poolFill ?? 0;
    if (P && fill > 0) add(P.x, P.y, FORGE.pool.glow.radius, C.molten1, FORGE.pool.glow.k * fill * (0.9 + 0.1 * Math.sin(this.t * 2.6)));
    if (P && this.pour?.pouring) add(P.x, P.y - FORGE.pour.hang * 0.5, 260, C.molten2, 0.5);
    // 铁水渠：灌满的格子每几格一盏暖光；灌了以后中厅再铺几盏大而淡的暖光（地面整体变暖，压在骑士的光下面）
    if (this.front >= 0) {
      const M = FORGE.molten;
      const front = this.front;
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
      if (ph !== 'sinking' && ph !== 'sunk' && ph !== 'rise') continue;
      const k = ph === 'sinking' ? this.floors.progress(z.id) : ph === 'sunk' ? 1 : 1 - this.floors.progress(z.id);
      for (let x = z.x0 + 400; x < z.x1; x += 700) for (let y = z.y0 + 400; y < z.y1; y += 700) add(x, y, 520, C.pitGlow, 0.7 * k);
    }
  }
}

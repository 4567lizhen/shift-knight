import Phaser from 'phaser';
import { ACID, ARENA, HOUND_RUSH, WORLD } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import { Corrosion, acidAt, acidSpans, maskAt, maskInset, maskSpans, poolsFromMask, type AcidPool, type AlphaMask } from '../../rules/acid';
import { DEG, TAU, wrapAngle } from '../../rules/geometry';
import { Rng } from '../../rules/rng';
import { FEEL } from '../../data/feel';
import { ACID_LOOK, VENOM_POOL, BACK_WALL, LIQUID, REFLECT, WALL_FOOT, CEILING, DECALS, DEPTH, GROUND, HIGH_WALL, LIGHTING, MACHINERY, PIXEL, WALL, WALL_GEARS } from '../../data/pixel';
import { snap, ysort } from '../lighting';
import { Reflections } from '../reflections';
import { LiquidIdle } from '../liquidIdle';
import { DungeonFixtures } from './dungeonFixtures';
import { VenomPools } from './venomPools';
import { LightShafts } from '../lightShafts';
import { DUNGEON_DRESS } from '../../data/dungeonDress';
import type { FogWader } from '../fluidFog';
import type { Caster } from '../castShadows';
import type { FixedLight } from '../../rules/groundMarks';
import { FOG_FLUID } from '../../data/fog';
import { bakePixel, even } from '../pixelLayer';
import { ART, displayScale, originOf } from '../assets';
import { DEBUG, type GameScene } from '../scenes/GameScene';
import { CircleShape } from '../../rules/arenaShape';
import { layoutAcid } from '../../rules/acid';
import { HOUND_EXIT, PROPS } from '../../data/pixel';
import type { AddLight, Level } from './level';

/** 整张液体图的不透明度，按贴图编号缓存（读一次要几十毫秒） */
const MASK_CACHE = new Map<string, Uint8Array>();
/** 按图找出来的一摊摊毒液（世界坐标），同一张图只找一次 */
const POOL_CACHE = new Map<string, AcidPool[]>();

/**
 * 第一关：废弃的地牢（2026-11-28 从 GameScene 拆出来：Jacky「每一关都应该有自己独立的地图独立的光照独立的敌人」）。
 * 圆形场地、石板地、北半圈高墙和墙后的机械、东西南几面矮墙、天花板水管滴液、墙上的齿轮、地上的腐蚀液和积水倒影、地面零碎。
 */
export class DungeonLevel implements Level {
  readonly arena = new CircleShape(WORLD.cx, WORLD.cy, ARENA.radius);
  readonly startX = WORLD.cx;
  readonly startY = WORLD.cy;
  readonly propCount = PROPS.count;
  /** 猛犬群袭（2026-12-02 Jacky：第一关加一只逼玩家升档的快怪，「一群猛犬」） */
  readonly rush = HOUND_RUSH;
  /** 狗从地上裂开的缝里窜出来，喷一摊毒泥（2026-12-02 Jacky 要的） */
  readonly rushExit = HOUND_EXIT;
  /** 地上的腐蚀液（固定布局）、冒的泡、每摊下一个泡的倒计时 */
  private acid: AcidPool[] = [];
  private corrosion!: Corrosion;
  private bubbles: { x: number; y: number; r: number; t: number }[] = [];
  private bubbleT: number[] = [];
  /** 巨蛇吐的毒液池（同一种液体，venomPools.ts） */
  private venom!: VenomPools;
  private fizzT = 0;
  private ripples: { x: number; y: number; t: number; color: number }[] = [];
  /** 天花板水管：挂在哪一点的上空、精灵、漏液点（屏幕像素偏移）、下次滴的倒计时 */
  private ceilPipes: { fx: number; fy: number; sprite: Phaser.GameObjects.Image; leaks: { ox: number; oy: number; t: number }[] }[] = [];
  /** 正在下落的液滴（起点是漏液点的屏幕偏移，终点是地面）和落地溅开的小圈 */
  private drops: { pipe: number; leak: number; tx: number; ty: number; t: number }[] = [];
  private splashes: { x: number; y: number; t: number }[] = [];
  /** 按图算的毒液、积水（有美术的整张图才有）；毒液图没有时退回椭圆 */
  private acidMask: AlphaMask | null = null;
  private waterMask: AlphaMask | null = null;
  /** 液面倒影，和要当遮罩的液体层（现在是代码烤的毒液） */
  private reflections!: Reflections;
  private liquidLayers: (Phaser.GameObjects.RenderTexture | Phaser.GameObjects.Image)[] = [];
  /** 没人碰时液面自己的起伏、涟漪、岸边轻拍（有美术的毒液图才有） */
  private liquidIdle: LiquidIdle | null = null;
  /** 场景套件里要代码摆的：火盆、蜡烛、火把、炉栅、蒸汽口、滴水、月光斑（2026-11-29） */
  private fixtures!: DungeonFixtures;
  /** 月光斑上方的光柱（丁达尔效应）：要读雾，雾在关卡搭好以后才建，所以第一次画的时候再建 */
  private shafts: LightShafts | null = null;
  private shaftsTried = false;
  /** 场地边缘的暗光（东西南几面矮墙，LIGHTING.rim） */
  private rimLights: { x: number; y: number }[] = [];
  /** 墙上齿轮的咬合点：下次崩火花的倒计时、灯闪的剩余时间 */
  private gearSpots: { x: number; y: number; t: number; flash: number }[] = [];
  /** 砌进墙里的大齿轮轴心（常亮的暖色弱光） */
  private gearAxles: { x: number; y: number }[] = [];
  /** 趟腐蚀液：下一圈波纹的倒计时 */
  private wadeT = 0;

  constructor(readonly g: GameScene) {}

  build(): void {
    this.venom = new VenomPools(this.g);
    const g = this.g;
    this.acid = layoutAcid(new Rng(ACID.seed), {
      cx: WORLD.cx,
      cy: WORLD.cy,
      arenaRadius: ARENA.radius,
      count: ACID.count,
      ring: ACID.ring,
      centerClear: ACID.centerClear,
      wallClear: ACID.wallClear,
      // 2026-11-27 去掉了出入口，毒液不用再给出入口让位
      gateAngles: [],
      gateClearRad: 0,
      minGap: ACID.minGap,
      size: ACID.size,
      squash: ACID.squash,
      blobs: ACID.blobs,
    });
    this.corrosion = new Corrosion(ACID.dps);
    this.bubbles = [];
    this.fizzT = 0;
    this.wadeT = 0;
    this.ripples = [];
    // 像素地面自己按美术像素裁成圆（完美像素）；退回旧地面时才用屏幕分辨率的遮罩
    if (!this.makePixelFloor()) {
      const maskShape = g.make.graphics({ x: 0, y: 0 }, false);
      maskShape.fillStyle(0xffffff).fillCircle(WORLD.cx, WORLD.cy, ARENA.radius + 4);
      g.add.tileSprite(0, 0, WORLD.width, WORLD.height, 'tile_ground_stone')
        .setOrigin(0, 0)
        .setTileScale(displayScale(g, 'tile_ground_stone'))
        .setDepth(-10)
        .setMask(maskShape.createGeometryMask());
    }
    this.liquidLayers = [];
    this.setupLiquids();
    this.fixtures = new DungeonFixtures(g);
    this.fixtures.build();
    this.shafts = null;
    this.shaftsTried = false;
    this.bubbleT = this.acid.map(() => Math.random());
    this.reflections = new Reflections(g, REFLECT.depth);
    this.scatterDecals();
    // 围墙不会动：画一次，烤成像素格上的贴图
    const wall = g.add.graphics();
    this.drawWalls(wall);
    this.placeWallSprites();
    this.placeHighWall();
    this.placeBackWall();
    this.placeGears();
    this.placeCeiling();
    this.placeRimLights();
    const ext = ARENA.radius + ARENA.wallThickness + ARENA.spawnOutside + 160 + ARENA.gateWidth;
    bakePixel(g, wall, WORLD.cx - ext, WORLD.cy - ext, ext * 2, ext * 2, 12);
  }

  update(dt: number): void {
    this.venom.update(dt);
    this.updateAcid(dt);
    this.updateGears(dt);
    this.fixtures.update(dt);
  }

  waders(out: FogWader[]): void {
    this.fixtures.waders(out);
  }

  fixedLights(): FixedLight[] {
    return this.fixtures.fixedLights();
  }

  holeOpened(x: number, y: number, rx: number, ry: number): void {
    this.fixtures.clearAt(x, y, rx, ry);
  }

  /** 月光影子：骑士、怪走进月光斑，影子只落在被照到的格子上（lightShafts.ts） */
  shadowCasters(casters: readonly Caster[]): void {
    this.shafts?.shadows(casters);
  }

  /** 天花板水管跟着镜头（视差）、液面倒影：镜头定下来之后 */
  render(dt: number): void {
    this.updateCeiling(dt);
    this.liquidIdle?.update(this.g.elapsed);
    if (!this.shaftsTried) {
      this.shaftsTried = true;
      const spots = this.fixtures.moonSpots();
      // 光柱是光：只在有暗处那套光照的时候画（观察器、没打光时不画）
      if (spots.length > 0 && LIGHTING.enabled && this.g.levelDef.lit && !DEBUG.view && this.g.textures.exists(DUNGEON_DRESS.moon.id)) {
        // 地上的月光影子画在月光斑（flatDepth + 0.001）之上一点、站着的东西之下
        this.shafts = new LightShafts(this.g, DUNGEON_DRESS.moon.id, spots, DUNGEON_DRESS.shafts, LIGHTING.depth, DUNGEON_DRESS.flatDepth + 0.002, this.g.atmosphere?.fluid ?? null);
      }
    }
    this.shafts?.update(this.g.elapsed);
    this.reflections.render(this.reflectCandidates(), this.liquidLayers, this.g.elapsed);
  }

  drawGround(gg: Phaser.GameObjects.Graphics): void {
    this.drawAcidSurface(gg);
    this.venom.drawGround(gg);
    // 腐蚀液冒泡：一圈慢慢胀大、变淡
    for (const b of this.bubbles) {
      const p = b.t / ACID_LOOK.bubbleLife;
      const r = b.r * (0.4 + 0.6 * p);
      gg.lineStyle(2, ACID_LOOK.glintColor, 0.8 * (1 - p)).strokeEllipse(b.x, b.y, r * 2, r * 2 * ACID.squash);
    }
  }

  lights(add: AddLight): void {
    const GI = WALL_GEARS.idle;
    for (const a of this.gearAxles) add(a.x, a.y, GI.radius, GI.color, GI.intensity);
    const GL = WALL_GEARS.light;
    for (const p of this.gearSpots) add(p.x, p.y, GL.radius, GL.color, GL.intensity + (GL.flash - GL.intensity) * (p.flash / GL.flashSec));
    const A = ACID_LOOK.light;
    for (let i = 0; i < this.acid.length; i++) {
      const p = this.acid[i];
      if (p.reach < A.minReach) continue;
      add(p.x, p.y, p.reach * A.radiusMul, COLORS.toxic, A.intensity * (1 + A.flicker * Math.sin(this.g.elapsed * TAU * A.flickerHz + i * 1.7)));
    }
    this.venom.lights(add, this.g.elapsed);
    for (const p of this.rimLights) add(p.x, p.y, LIGHTING.rim.radius, LIGHTING.rim.color, LIGHTING.rim.intensity);
    this.fixtures.lights(add, this.g.elapsed);
  }

  /** 骑士靠近北墙时镜头往上抬多少（屏幕像素），让墙和墙后机械进画面 */
  cameraLift(): number {
    if (!this.hasHighWall()) return 0;
    const C = HIGH_WALL.cameraLift;
    const d = this.g.ky - this.wallFootY(this.g.kx);
    // 只在高墙那一段抬；走到两侧（矮墙）逐渐放平
    const xMax = (ARENA.radius + HIGH_WALL.footOut) * Math.sin(HIGH_WALL.spanDeg * DEG);
    const side = Phaser.Math.Clamp((xMax - Math.abs(this.g.kx - WORLD.cx)) / 250, 0, 1);
    return C.max * Phaser.Math.Clamp(1 - d / C.range, 0, 1) * side;
  }

  /** 箱子、油桶：圆环上随机一点（离圆心至少 PROPS.centerClear） */
  propSpot(rng: Rng): { x: number; y: number } | null {
    const [r0, r1] = PROPS.ring;
    const a = rng.range(0, TAU);
    const rr = ARENA.radius * Math.sqrt(rng.range(r0 * r0, r1 * r1));
    if (rr < PROPS.centerClear) return null;
    return { x: snap(WORLD.cx + Math.cos(a) * rr), y: snap(WORLD.cy + Math.sin(a) * rr) };
  }

  /** 这一点是液体吗（毒液、积水）：血溅上去不留迹 */
  liquidAt(x: number, y: number): boolean {
    if (this.acidMask ? maskAt(this.acidMask, x, y) : acidAt(this.acid, x, y) !== null) return true;
    return !!this.waterMask && maskAt(this.waterMask, x, y);
  }

  /** 腐蚀液里（再让开 pad）、场景小件旁边不能放东西 */
  blocked(x: number, y: number, pad: number): boolean {
    return this.acid.some((p) => Math.hypot(p.x - x, p.y - y) < p.reach + pad) || this.fixtures.near(x, y, 0);
  }

  /** 要倒映的角色：看得见、在镜头里、脚底在某摊液面附近（倒影从脚底往下伸），按前后排好 */
  private reflectCandidates(): Phaser.GameObjects.Sprite[] {
    const R = REFLECT;
    const view = this.g.cameras.main.worldView;
    const nearAcid = (x: number, y: number) => this.acid.some((p) => Math.abs(x - p.x) < p.reach + R.near && y > p.y - p.reach - R.above && y < p.y + p.reach);
    // 积水：脚下往下几个点有没有水（倒影从脚底往下伸）
    const w = this.waterMask;
    const nearWater = (x: number, y: number) => !!w && [4, 30, 70, 120].some((d) => maskAt(w, x, y + d) || maskAt(w, x - 20, y + d) || maskAt(w, x + 20, y + d));
    const near = (x: number, y: number) => nearAcid(x, y) || nearWater(x, y);
    const out: Phaser.GameObjects.Sprite[] = [];
    if (this.g.knight.visible && near(this.g.kx, this.g.ky)) out.push(this.g.knight);
    for (const e of this.g.active) {
      if (!e.active || !e.sprite.visible) continue;
      if (e.x < view.x - 100 || e.x > view.right + 100 || e.y < view.y - 50 || e.y > view.bottom + 250) continue;
      if (near(e.x, e.y)) out.push(e.sprite);
    }
    out.sort((a, b) => a.y - b.y);
    return out;
  }
  /**
   * 液体：有美术的整张毒液图就用它（显示、判定、倒影、波纹都按它的不透明度），没有才退回代码烤的椭圆；
   * 有积水图就读成遮罩（不显示，积水已经画在地面里），给倒影和趟水用。
   */
  private setupLiquids(): void {
    const s = PIXEL.scale;
    this.acidMask = null;
    this.waterMask = null;
    if (this.g.textures.exists(LIQUID.acidId)) {
      const img = this.g.add.image(WORLD.cx, WORLD.cy, LIQUID.acidId).setOrigin(0.5).setScale(s).setDepth(ACID_LOOK.depth);
      this.acidMask = this.buildMask(LIQUID.acidId);
      // 绿光、冒泡、摆东西避让、倒影粗筛都改按图里真实的一摊摊毒液（旧椭圆和图对不上，没毒液的地方也亮绿光）
      let pools = POOL_CACHE.get(LIQUID.acidId);
      if (!pools) {
        pools = poolsFromMask(this.acidMask, LIQUID.pools.step, LIQUID.pools.minCells);
        POOL_CACHE.set(LIQUID.acidId, pools);
      }
      this.acid = pools;
      this.liquidLayers.push(img);
    } else {
      this.drawAcid();
    }
    if (this.g.textures.exists(LIQUID.waterId)) {
      const img = this.g.add.image(WORLD.cx, WORLD.cy, LIQUID.waterId).setOrigin(0.5).setScale(s).setVisible(false);
      this.waterMask = this.buildMask(LIQUID.waterId);
      this.liquidLayers.push(img);
    }
    // 液面待机动效：按毒液图 / 积水图（两张和地面同大同对齐），风向跟地上的雾一致
    this.liquidIdle = null;
    const m = this.acidMask ?? this.waterMask;
    if (m) {
      const B = FOG_FLUID.base;
      this.liquidIdle = new LiquidIdle(
        this.g,
        { acid: this.acidMask ? LIQUID.acidId : null, water: this.waterMask ? LIQUID.waterId : null, w: m.w, h: m.h, x0: m.x0, y0: m.y0 },
        { x: -B.driftX, y: -B.driftY },
      );
    }
  }
  /** 读一张和地面对齐的整张图的不透明度（读一次缓存起来，重开一局不用再读） */
  private buildMask(key: string): AlphaMask {
    const s = PIXEL.scale;
    const src = this.g.textures.get(key).getSourceImage() as HTMLImageElement;
    const w = src.width;
    const h = src.height;
    let data = MASK_CACHE.get(key);
    if (!data) {
      const c = document.createElement('canvas');
      c.width = w;
      c.height = h;
      const ctx = c.getContext('2d', { willReadFrequently: true })!;
      ctx.drawImage(src, 0, 0);
      const px = ctx.getImageData(0, 0, w, h).data;
      data = new Uint8Array(w * h);
      for (let i = 0; i < w * h; i++) data[i] = px[i * 4 + 3];
      MASK_CACHE.set(key, data);
    }
    return { w, h, data, x0: WORLD.cx - (w * s) / 2, y0: WORLD.cy - (h * s) / 2, scale: s };
  }
  /** 这一点在毒液里吗（inset：擦边不算） */
  private inAcidAt(x: number, y: number, inset: number): boolean {
    if (this.venom.inside(x, y, inset)) return true;
    if (this.acidMask) return maskInset(this.acidMask, x, y, inset);
    return acidAt(this.acid, x, y, inset) !== null;
  }

  /** 巨蛇吐的毒液落地：和地上的毒池同一种液体，这一关接手（venomPools.ts） */
  venomSplat(x: number, y: number, r: number, sec: number): boolean {
    this.venom.add(x, y, r, sec);
    return true;
  }
  /** 这摊毒液第 y 行横跨哪几段（按图算的用图，椭圆的用椭圆） */
  private liquidSpans(p: AcidPool, y: number): [number, number][] {
    if (this.acidMask) return maskSpans(this.acidMask, y, p.x - p.reach, p.x + p.reach);
    return acidSpans(p, y);
  }
  /** 腐蚀液：一摊摊椭圆叠起来，画一次烤成像素贴图（美术会话出了地牢版的图再换） */
  private drawAcid(): void {
    if (this.acid.length === 0) return;
    const L = ACID_LOOK;
    const g = this.g.add.graphics();
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (const p of this.acid) {
      x0 = Math.min(x0, p.x - p.reach - L.rimWidth);
      y0 = Math.min(y0, p.y - p.reach - L.rimWidth);
      x1 = Math.max(x1, p.x + p.reach + L.rimWidth);
      y1 = Math.max(y1, p.y + p.reach + L.rimWidth);
      g.fillStyle(L.rimColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y + L.rimWidth * 0.3, (b.rx + L.rimWidth) * 2, (b.ry + L.rimWidth * ACID.squash) * 2);
      g.fillStyle(L.bodyColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y, b.rx * 2, b.ry * 2);
      g.fillStyle(L.coreColor);
      for (const b of p.blobs) g.fillEllipse(b.x, b.y, b.rx * 2 * L.coreScale, b.ry * 2 * L.coreScale);
      const m = p.blobs[0];
      g.fillStyle(L.glintColor);
      g.fillEllipse(m.x - m.rx * 0.35, m.y - m.ry * 0.35, m.rx * 0.3, m.ry * 0.16);
    }
    this.liquidLayers.push(bakePixel(this.g, g, x0, y0, x1 - x0, y1 - y0, L.depth));
  }
  /** 骑士站在腐蚀液里持续掉血（不吃无敌时间，也不给无敌时间）；怪不受影响。顺带冒泡 */
  private updateAcid(dt: number): void {
    const L = ACID_LOOK;
    // BOSS 出场镜头那几秒骑士停着不挨打，站在毒液里也不烫
    const inside = !this.g.winning && !this.g.cutscene && this.inAcidAt(this.g.kx, this.g.ky, ACID.edgeInset);
    const r = this.corrosion.update(dt, inside);
    if (r.entered) {
      this.g.feel.fizz(this.g.kx, this.g.ky, L.splash, 30);
      this.g.feel.bleed(this.g.kx, this.g.ky - 4, -Math.PI / 2, L.wade.enterSplash, COLORS.toxic, 75);
      this.ripples.push({ x: this.g.kx, y: this.g.ky, t: 0, color: ACID_LOOK.glintColor });
      this.g.feel.punch(this.g.heading, FEEL.punch.acidEnter);
      this.g.audio.sfx('sfx_player_hurt', { volume: 0.5 });
    }
    this.g.audio.setLoop('sfx_acid_sizzle', inside);
    if (inside) {
      this.fizzT += dt * L.fizzPerSec;
      const n = Math.floor(this.fizzT);
      this.fizzT -= n;
      if (n > 0) this.g.feel.fizz(this.g.kx, this.g.ky, n);
      // 趟水：脚下一圈圈波纹，溅起水花（往上、落回去）
      this.wadeT -= dt;
      if (this.wadeT <= 0) {
        this.wadeT = L.wade.everySec;
        this.ripples.push({ x: this.g.kx, y: this.g.ky, t: 0, color: ACID_LOOK.glintColor });
        this.g.feel.bleed(this.g.kx, this.g.ky - 4, -Math.PI / 2 - Math.cos(this.g.heading) * 0.4, L.wade.splash, COLORS.toxic, 60);
      }
      this.g.knight.setTint(Math.floor(this.g.elapsed * L.tintHz * 2) % 2 === 0 ? L.tint : 0xffffff);
      if (!DEBUG.god && !this.g.dying) {
        // 只掉血，不断连击（2026-11-27 Jacky：「地上的毒液不应该会让玩家的连杀中断……只是玩家在被怪物的攻击直接打中的时候才会去中断」；
        // 断连击只在 damageKnight 里：怪贴身、迫击炮弹、BOSS 喷射）
        this.g.hp -= r.damage;
        if (this.g.hp <= 0) this.g.die();
      }
    } else if (r.damage === 0 && this.g.knight.isTinted) {
      this.g.knight.clearTint();
    }

    // 趟积水：不伤人，脚下荡波纹、溅几滴水
    if (!inside && this.waterMask && maskAt(this.waterMask, this.g.kx, this.g.ky)) {
      this.wadeT -= dt;
      if (this.wadeT <= 0) {
        this.wadeT = L.wade.everySec;
        this.ripples.push({ x: this.g.kx, y: this.g.ky, t: 0, color: LIQUID.waterRipple });
        this.g.feel.bleed(this.g.kx, this.g.ky - 4, -Math.PI / 2 - Math.cos(this.g.heading) * 0.4, LIQUID.waterSplashN, LIQUID.waterSplash, 60);
      }
    }

    // 冒泡：只给镜头附近的几摊
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    for (let i = 0; i < this.acid.length; i++) {
      const p = this.acid[i];
      if ((p.x - this.g.kx) ** 2 + (p.y - this.g.ky) ** 2 > near2) continue;
      this.bubbleT[i] -= dt;
      if (this.bubbleT[i] > 0) continue;
      this.bubbleT[i] = Phaser.Math.FloatBetween(...L.bubbleEverySec);
      // 在液面里随便挑一点（按图算的毒液只占椭圆的一部分，试几次）
      for (let k = 0; k < 6; k++) {
        const b = p.blobs[Math.floor(Math.random() * p.blobs.length)];
        const a = Math.random() * TAU;
        const d = Math.sqrt(Math.random()) * 0.7;
        const x = b.x + Math.cos(a) * b.rx * d;
        const y = b.y + Math.sin(a) * b.ry * d;
        if (this.acidMask && !maskAt(this.acidMask, x, y)) continue;
        this.bubbles.push({ x, y, r: Phaser.Math.FloatBetween(...L.bubbleRadius), t: 0 });
        // 泡破了冒一小团毒气（和巨蛇吐的毒液同一种液体，也冒，少一点：VENOM_POOL.gas.levelBubble）
        this.g.atmosphere?.fluid?.gas(x, y, VENOM_POOL.gas.bubbleR, VENOM_POOL.gas.levelBubble);
        break;
      }
    }
    for (let i = this.bubbles.length - 1; i >= 0; i--) {
      this.bubbles[i].t += dt;
      if (this.bubbles[i].t >= L.bubbleLife) this.bubbles.splice(i, 1);
    }
    for (let i = this.ripples.length - 1; i >= 0; i--) {
      this.ripples[i].t += dt;
      if (this.ripples[i].t >= L.wade.life) this.ripples.splice(i, 1);
    }
  }
  /**
   * 液面效果（画在地面图层，在液体之上、站着的东西之下）：趟水的波纹、骑士的光在液面上的倒影、慢慢游走的反光。
   * 都裁在液面里（acidSpans），按行画，落在美术像素格上。
   */
  private drawAcidSurface(g: Phaser.GameObjects.Graphics): void {
    const L = ACID_LOOK;
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    // 一条横线裁在液面里画
    const hline = (p: AcidPool, x0: number, x1: number, y: number, h: number) => {
      for (const [a, b] of this.liquidSpans(p, y)) {
        const l = Math.max(a, x0);
        const r = Math.min(b, x1);
        if (r - l >= 2) g.fillRect(snap(l), snap(y), snap(r - l), h);
      }
    };
    for (const p of this.acid) {
      if ((p.x - this.g.kx) ** 2 + (p.y - this.g.ky) ** 2 > near2) continue;
      // 没人碰时液面自己的起伏、涟漪、岸边轻拍在 liquidIdle（着色器）；原来这里的游走反光短线由它代替（2026-11-29）
      // 骑士的光的倒影：从脚下往下一道竖光带，越远越窄越淡，一行行轻轻晃
      const R = L.reflect;
      if (R.enabled && Math.abs(this.g.kx - p.x) < p.reach + R.near && this.g.ky < p.y + p.reach && this.g.ky + R.length > p.y - p.reach) {
        for (let d = 0; d < R.length; d += R.rowStep) {
          const y = this.g.ky + 6 + d;
          const f = 1 - d / R.length;
          const w = R.width * (0.5 + 0.5 * f) + R.wobble * Math.sin(this.g.elapsed * 9 + d * 0.31);
          const cx = this.g.kx + R.wobble * 0.6 * Math.sin(this.g.elapsed * 5 + d * 0.17);
          g.fillStyle(LIGHTING.knight.color, R.alpha * f * f);
          hline(p, cx - w, cx + w, y, 2);
        }
      }
    }
    // 趟水的波纹：一圈椭圆慢慢胀大变淡
    for (const rp of this.ripples) {
      const u = rp.t / L.wade.life;
      const r = L.wade.radius * (0.25 + 0.75 * u);
      g.lineStyle(2, rp.color, 0.7 * (1 - u)).strokeEllipse(rp.x, rp.y, r * 2, r * 2 * ACID.squash);
    }
  }
  /**
   * 像素地砖：GROUND.tileId 每帧一种变体，按固定种子随机铺满场地，烤成一张半分辨率贴图（1 格 = 1 个美术像素）。
   * 每一行整体错开 16 的倍数个美术像素（像砌砖），竖缝上下不对齐。没有这张图就返回 null，退回旧地面
   */
  private makePixelFloor(): Phaser.GameObjects.RenderTexture | null {
    if (this.g.textures.exists(GROUND.fullId)) return this.makeFullFloor();
    if (!this.g.textures.exists(GROUND.tileId)) return null;
    const t = ART.get(GROUND.tileId)?.frameWidth ?? GROUND.tileSize;
    const s = PIXEL.scale;
    const size = t * s;
    const half = ARENA.radius + size;
    const x0 = Math.floor((WORLD.cx - half) / size) * size;
    const y0 = Math.floor((WORLD.cy - half) / size) * size;
    const cols = Math.ceil((WORLD.cx + half - x0) / size);
    const rows = Math.ceil((WORLD.cy + half - y0) / size);
    const n = Math.max(1, this.g.textures.get(GROUND.tileId).frameTotal - 1);
    const rt = this.g.add.renderTexture(x0, y0, cols * t, rows * t).setOrigin(0).setScale(s).setDepth(-10);
    const rng = new Rng(GROUND.seed);
    const total = GROUND.baseWeight + (n - 1);
    rt.beginDraw();
    for (let r = 0; r < rows; r++) {
      const shift = GROUND.rowShiftArt > 0 ? GROUND.rowShiftArt * Math.floor(rng.next() * GROUND.rowShiftSteps) : 0;
      // 往右错开后左边会空出一截：多铺一块补上
      for (let c = shift > 0 ? -1 : 0; c < cols; c++) {
        const k = rng.next() * total;
        const i = k < GROUND.baseWeight ? 0 : Math.min(n - 1, 1 + Math.floor(k - GROUND.baseWeight));
        const fx = GROUND.flip && rng.next() < 0.5;
        const fy = GROUND.flip && rng.next() < 0.5;
        rt.stamp(GROUND.tileId, i, c * t + shift + (fx ? t : 0), r * t + (fy ? t : 0), {
          originX: 0,
          originY: 0,
          scaleX: fx ? -1 : 1,
          scaleY: fy ? -1 : 1,
          skipBatch: true,
        });
      }
    }
    rt.endDraw();
    this.darkenFloorEdge(rt, x0, y0);
    // 裁成圆：在贴图里（1 格 = 1 个美术像素）擦掉圆外面，边缘落在美术像素格上
    const ring = this.g.make.graphics({ x: 0, y: 0 }, false);
    const lw = 2000;
    ring.lineStyle(lw, 0xffffff, 1).strokeCircle((WORLD.cx - x0) / s, (WORLD.cy - y0) / s, (ARENA.radius + 4) / s + lw / 2);
    rt.erase(ring);
    ring.destroy();
    return rt;
  }
  /** 墙脚暗影：在地面贴图里（美术分辨率）沿场地边缘画一圈圈叠起来的暗环，越靠墙越暗 */
  private darkenFloorEdge(rt: Phaser.GameObjects.RenderTexture, x0: number, y0: number, edge = ARENA.radius + 4): void {
    const s = PIXEL.scale;
    const W = WALL_FOOT;
    const g = this.g.make.graphics({ x: 0, y: 0 }, false);
    const cx = (WORLD.cx - x0) / s;
    const cy = (WORLD.cy - y0) / s;
    const outer = edge / s;
    const band = W.width / s / W.steps;
    for (let i = 0; i < W.steps; i++) {
      // 第 i 圈覆盖 [outer − (i+1)·band, outer]：越靠外叠得越多、越暗
      const r1 = outer - (i + 1) * band;
      g.lineStyle(outer - r1, W.color, W.alpha).strokeCircle(cx, cy, (outer + r1) / 2);
    }
    rt.draw(g);
    g.destroy();
  }
  /** 整张地面：画进一张美术分辨率的贴图（场地圆心对准图的正中），再按美术像素裁成圆 */
  private makeFullFloor(): Phaser.GameObjects.RenderTexture {
    const s = PIXEL.scale;
    const img = this.g.textures.get(GROUND.fullId).getSourceImage();
    const w = even(img.width);
    const h = even(img.height);
    const x0 = snap(WORLD.cx - (w * s) / 2);
    const y0 = snap(WORLD.cy - (h * s) / 2);
    const rt = this.g.add.renderTexture(x0, y0, w, h).setOrigin(0).setScale(s).setDepth(-10);
    rt.stamp(GROUND.fullId, undefined, 0, 0, { originX: 0, originY: 0 });
    this.darkenFloorEdge(rt, x0, y0, ARENA.radius + HIGH_WALL.footOut);
    // 整张地面裁到压顶石外沿（半径 1432 美术像素）：墙脚那圈画的碎石苔藓、外面一圈压顶石都留着，1432 以外全黑
    const ring = this.g.make.graphics({ x: 0, y: 0 }, false);
    const lw = 2000;
    ring.lineStyle(lw, 0xffffff, 1).strokeCircle((WORLD.cx - x0) / s, (WORLD.cy - y0) / s, GROUND.cutRadiusArt + lw / 2);
    rt.erase(ring);
    ring.destroy();
    return rt;
  }
  /** 地面零碎：decal_px_ 开头的图平贴在地上（不排前后），随机翻转，避开腐蚀液。没有这类图就什么都不做 */
  private scatterDecals(): void {
    const ids = [...ART.keys()].filter((id) => id.startsWith(DECALS.prefix) && this.g.textures.exists(id));
    if (ids.length === 0) return;
    const rng = new Rng(DECALS.seed);
    const placed: { x: number; y: number }[] = [];
    const gap2 = DECALS.minGap * DECALS.minGap;
    const R = ARENA.radius * DECALS.outer;
    // 每种要撒几张，排成一个袋子，按顺序取
    const bag = ids.flatMap((id) => Array<string>(DECALS.counts[id] ?? DECALS.countEach).fill(id));
    for (let i = bag.length - 1; i > 0; i--) {
      const j = Math.floor(rng.next() * (i + 1));
      [bag[i], bag[j]] = [bag[j], bag[i]];
    }
    for (let tries = 0; placed.length < bag.length && tries < bag.length * 30; tries++) {
      const a = rng.range(0, TAU);
      const rr = R * Math.sqrt(rng.next());
      const x = snap(WORLD.cx + Math.cos(a) * rr);
      const y = snap(WORLD.cy + Math.sin(a) * rr);
      if (placed.some((p) => (p.x - x) ** 2 + (p.y - y) ** 2 < gap2)) continue;
      if (this.acid.some((p) => Math.hypot(p.x - x, p.y - y) < p.reach + DECALS.acidClear)) continue;
      const id = bag[placed.length];
      placed.push({ x, y });
      this.g.add.image(x, y, id).setOrigin(...originOf(id)).setScale(displayScale(this.g, id)).setFlip(rng.next() < 0.5, rng.next() < 0.5).setDepth(DECALS.depth);
    }
  }
  /**
   * 像素墙段（沿圆周排），转到切线方向、墙面朝场内（2026-11-27 去掉了出入口和拱门），
   * 画进同一张半分辨率图层（1 格 = 1 个美术像素），所以转过的图也落在像素格上。只画一次。
   * 直的墙段直接平铺会在弧上变成断开的台阶，所以要转。
   */
  private placeWallSprites(): void {
    const { cx, cy } = WORLD;
    const R = ARENA.radius;
    const T = ARENA.wallThickness;
    const blocks = WALL.useBlocks && this.g.textures.exists(WALL.blockId) && !this.hasCopingFloor();
    if (!blocks) return;
    const s = PIXEL.scale;
    const segW = ART.get(WALL.blockId)?.frameWidth ?? 32;
    const ext = R + T + segW * s * 2;
    const left = Math.floor((cx - ext) / s) * s;
    const top = Math.floor((cy - ext) / s) * s;
    const rt = this.g.add.renderTexture(left, top, even((ext * 2) / s + 1), even((ext * 2) / s + 1))
      .setOrigin(0)
      .setScale(s)
      .setDepth(DEPTH.actors - WALL.depthBelowActors);
    const footR = (R + T * WALL.footFrac) / s;
    const ox = (cx - left) / s;
    const oy = (cy - top) / s;
    rt.beginDraw();
    if (blocks) {
      const frames = Math.max(1, this.g.textures.get(WALL.blockId).frameTotal - 1);
      // 步长比段宽少 1 格，弧上相邻两段稍微叠一点，不留缝
      const step = (segW - 1) / footR;
      const rng = new Rng(WALL.seed);
      const high = this.hasHighWall() ? HIGH_WALL.spanDeg * DEG : -1;
      for (let a = 0; a < TAU; a += step) {
        if (Math.abs(wrapAngle(a + Math.PI / 2)) < high) continue;
        rt.stamp(WALL.blockId, Math.floor(rng.next() * frames), ox + Math.cos(a) * footR, oy + Math.sin(a) * footR, {
          rotation: a + Math.PI / 2,
          originX: 0.5,
          originY: 1,
          skipBatch: true,
        });
      }
    }
    rt.endDraw();
  }
  private hasHighWall(): boolean {
    return this.g.textures.exists(HIGH_WALL.fullId) || this.g.textures.exists(HIGH_WALL.faceId);
  }
  /** 地面里画了一整圈压顶石（整张地面那版）：不再摆矮墙、不画几何墙和出入口外的通道 */
  private hasCopingFloor(): boolean {
    return this.g.textures.exists(GROUND.fullId);
  }
  private hasFullWall(): boolean {
    return this.g.textures.exists(HIGH_WALL.fullId);
  }
  /**
   * 整条北墙：第 x 列放在墙脚圆弧上弧长 x − fullCenterCol 的地方，竖直不转、底边贴着圆（按美术像素取整，往两边一列列往下错开），
   * 画进一张美术分辨率的贴图；画在所有站着的东西下面。
   */
  private bakeFullWall(): void {
    const id = HIGH_WALL.fullId;
    const s = PIXEL.scale;
    const tex = this.g.textures.get(id);
    const img = tex.getSourceImage();
    const W = img.width;
    const H = img.height;
    const R = HIGH_WALL.fullArcRadiusArt;
    const c0 = HIGH_WALL.fullCenterCol;
    if (!tex.has('col0')) for (let x = 0; x < W; x++) tex.add(`col${x}`, 0, x, 0, 1, H);
    const ax = WORLD.cx / s;
    const ay = WORLD.cy / s;
    const thMax = Math.max(c0, W - 1 - c0) / R;
    const left = Math.floor(ax - R * Math.sin(thMax)) - 2;
    const right = Math.ceil(ax + R * Math.sin(thMax)) + 2;
    const top = Math.floor(ay - R - H) - 2;
    const bottom = Math.ceil(ay - R * Math.cos(thMax)) + 2;
    const rt = this.g.add.renderTexture(left * s, top * s, even(right - left), even(bottom - top))
      .setOrigin(0)
      .setScale(s)
      .setDepth(DEPTH.actors - WALL.depthBelowActors);
    rt.beginDraw();
    // 世界里每一列（美术像素，相对场地圆心）取墙图的第 round(R·asin(x/R)) + c0 列（墙图按弧长展开）：两侧的砖自然变窄，像正面看一面弯墙
    const xMax = Math.floor(R * Math.sin(thMax));
    for (let wx = -xMax; wx <= xMax; wx++) {
      const col = Math.round(R * Math.asin(Phaser.Math.Clamp(wx / R, -1, 1))) + c0;
      if (col < 0 || col >= W) continue;
      const px = Math.round(ax + wx) - left;
      const foot = Math.round(ay - Math.sqrt(R * R - wx * wx)) - top;
      rt.stamp(id, `col${col}`, px, foot, { originX: 0, originY: 1, skipBatch: true });
    }
    rt.endDraw();
  }
  /** 按权重挑一帧（权重表比帧少时，多出来的帧权重 1） */
  private pickWeighted(rng: Rng, n: number, weights: readonly number[]): number {
    const w = (i: number) => weights[i] ?? 1;
    let total = 0;
    for (let i = 0; i < n; i++) total += w(i);
    let r = rng.next() * total;
    for (let i = 0; i < n; i++) {
      r -= w(i);
      if (r < 0) return i;
    }
    return n - 1;
  }
  /** 北边墙后的后墙砖：平铺成一张美术分辨率的贴图，再把墙脚往上 hideAbove 以下擦掉（底边藏在高墙后面） */
  private placeBackWall(): void {
    const B = BACK_WALL;
    // 整条墙一直通到镜头顶上，不需要后墙砖
    if (!this.hasHighWall() || this.hasFullWall() || !this.g.textures.exists(B.id)) return;
    const s = PIXEL.scale;
    const { cx, cy } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const xMax = rf * Math.sin(HIGH_WALL.spanDeg * DEG);
    const tw = ART.get(B.id)?.frameWidth ?? 44;
    const th = ART.get(B.id)?.frameHeight ?? 36;
    const left = Math.floor((cx - xMax) / s) * s;
    const top = Math.floor((cy - rf - B.height) / s) * s;
    const bottom = this.wallFootY(cx - xMax);
    const w = even((cx + xMax - left) / s);
    const h = even((bottom - top) / s);
    const rt = this.g.add.renderTexture(left, top, w, h).setOrigin(0).setScale(s).setDepth(ysort(cy - rf) - 0.02);
    rt.beginDraw();
    for (let y = 0; y < h; y += th) for (let x = 0; x < w; x += tw) rt.stamp(B.id, 0, x, y, { originX: 0, originY: 0, skipBatch: true });
    rt.endDraw();
    // 墙脚往上 hideAbove 以下擦掉：后墙砖的底边始终藏在高墙后面
    const g = this.g.make.graphics({ x: 0, y: 0 }, false);
    const pts: Phaser.Math.Vector2[] = [];
    for (let x = 0; x <= w; x += 4) pts.push(new Phaser.Math.Vector2(x, (this.wallFootY(left + x * s) - B.hideAbove - top) / s));
    pts.push(new Phaser.Math.Vector2(w, h + 2), new Phaser.Math.Vector2(0, h + 2));
    g.fillStyle(0xffffff, 1).fillPoints(pts, true);
    rt.erase(g);
    g.destroy();
  }
  /**
   * 天花板上的东西（水管等，manifest 里 ceil_px_ 开头的图）：北边几根固定的，加整个场地上空按固定种子撒的；
   * 都按视差跟镜头走（位置每帧在 updateCeiling 里算），漏液点记成屏幕偏移。
   */
  private placeCeiling(): void {
    this.ceilPipes = [];
    this.drops = [];
    this.splashes = [];
    const C = CEILING;
    if (!C.enabled) return;
    const ids = [...ART.keys()].filter((id) => id.startsWith('ceil_px_') && this.g.textures.exists(id));
    if (ids.length === 0) return;
    const s = PIXEL.scale;
    const add = (fx: number, fy: number, id: string, flip: boolean) => {
      const sprite = this.g.add.image(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(this.g, id)).setFlipX(flip).setTint(C.tint).setScrollFactor(0).setDepth(C.depth);
      const leaks = (ART.get(id)?.drips ?? []).map((d) => ({ ox: (flip ? -d.x : d.x) * s, oy: d.y * s, t: Phaser.Math.FloatBetween(...C.drip.everySec) }));
      this.ceilPipes.push({ fx, fy, sprite, leaks });
    };
    const main = this.g.textures.exists(C.id) ? C.id : ids[0];
    for (const p of C.pipes) {
      const a = p.deg * DEG;
      const r = ARENA.radius - p.inset;
      add(WORLD.cx + Math.cos(a) * r, WORLD.cy + Math.sin(a) * r, main, p.flip);
    }
    // 整个场地上空摆几排：同一种直件首尾相接（像从屏幕外伸进来），排尾压个弯管或三通，横梁下挂铁链或电缆
    const RU = C.runs;
    const has = (id: string) => this.g.textures.exists(id);
    const straight = RU.straight.filter(has);
    if (straight.length === 0) return;
    const accents = RU.accents.filter(has);
    const hangs = RU.beamHang.filter(has);
    const wOf = (id: string) => (ART.get(id)?.frameWidth ?? this.g.textures.get(id).getSourceImage().width) * s;
    const hOf = (id: string) => (ART.get(id)?.frameHeight ?? this.g.textures.get(id).getSourceImage().height) * s;
    const rng = new Rng(RU.seed);
    const placed = this.ceilPipes.map((p) => ({ x: p.fx, y: p.fy }));
    for (let tries = 0, n = 0; n < RU.count && tries < RU.count * 40; tries++) {
      const a = rng.range(0, TAU);
      const rr = ARENA.radius * Math.sqrt(rng.range(RU.ring[0] ** 2, RU.ring[1] ** 2));
      const x0 = WORLD.cx + Math.cos(a) * rr;
      const y0 = WORLD.cy + Math.sin(a) * rr;
      if (placed.some((q) => Math.abs(q.y - y0) < RU.minGap * 0.4 && Math.abs(q.x - x0) < RU.minGap)) continue;
      placed.push({ x: x0, y: y0 });
      n++;
      const id = straight[Math.floor(rng.next() * straight.length)];
      const segs = Math.floor(rng.range(RU.lengths[0], RU.lengths[1] + 1));
      const w = wOf(id);
      // 整排以 (x0, y0) 为中心，一节接一节，左右翻转错开，接缝不那么整齐
      const start = x0 - ((segs - 1) * w) / 2;
      for (let i = 0; i < segs; i++) add(start + i * w, y0, id, rng.next() < 0.5);
      const end = start + (segs - 1) * w + w / 2;
      if (accents.length > 0 && rng.next() < RU.accentChance) {
        const ac = accents[Math.floor(rng.next() * accents.length)];
        add(end + wOf(ac) * 0.2, y0, ac, false);
      }
      if (id === 'ceil_px_beam' && hangs.length > 0 && rng.next() < RU.beamHangChance) {
        const hg = hangs[Math.floor(rng.next() * hangs.length)];
        const hx = start + Math.floor(rng.next() * segs) * w + rng.range(-w * 0.3, w * 0.3);
        // 挂在横梁下面：在天花板那一层往下挪（横梁半高 + 挂件半高）
        add(hx, y0 + (hOf(id) + hOf(hg)) / 2, hg, rng.next() < 0.5);
      }
    }
  }
  /** 这根水管现在在屏幕上的位置（按美术像素取整）：挂在 F 上空 heightPx，离镜头中心的距离放大 parallax 倍 */
  private ceilScreen(fx: number, fy: number): { x: number; y: number } {
    const cam = this.g.cameras.main;
    const k = CEILING.parallax;
    const ccx = cam.scrollX + cam.width / 2;
    const ccy = cam.scrollY + cam.height / 2;
    return { x: snap(k * (fx - ccx) + cam.width / 2), y: snap(k * (fy - CEILING.heightPx - ccy) + cam.height / 2) };
  }
  /** 每帧镜头定下来之后：挪水管、滴液、落地溅开（液滴和小圈画在特效层，落在美术像素格上） */
  private updateCeiling(dt: number): void {
    if (this.ceilPipes.length === 0) return;
    const C = CEILING;
    const cam = this.g.cameras.main;
    const near2 = LIGHTING.cullDistance * LIGHTING.cullDistance;
    const F = C.fade;
    const kxs = this.g.kx - cam.scrollX;
    const kys = this.g.ky - 40 - cam.scrollY;
    this.ceilPipes.forEach((p, i) => {
      const sp = this.ceilScreen(p.fx, p.fy);
      p.sprite.setPosition(sp.x, sp.y);
      // 挡在骑士头上时变淡（骑士到水管矩形的距离）
      const b = p.sprite.getBounds();
      const dx = Math.max(b.x - kxs, 0, kxs - b.right);
      const dy = Math.max(b.y - kys, 0, kys - b.bottom);
      p.sprite.setAlpha(F.minAlpha + (1 - F.minAlpha) * Phaser.Math.Clamp(Math.hypot(dx, dy) / F.fadeDist, 0, 1));
      if ((p.fx - this.g.kx) ** 2 + (p.fy - this.g.ky) ** 2 > near2) return;
      p.leaks.forEach((l, j) => {
        l.t -= dt;
        if (l.t > 0) return;
        l.t = Phaser.Math.FloatBetween(...C.drip.everySec);
        // 落点：漏液点正下方的那块地（F 加上漏液点的水平偏移），不是屏幕上水管正下方
        this.drops.push({ pipe: i, leak: j, tx: p.fx + l.ox, ty: p.fy + l.oy * 0.2, t: 0 });
      });
    });
    const g = this.g.fxG;
    for (let i = this.drops.length - 1; i >= 0; i--) {
      const d = this.drops[i];
      d.t += dt;
      const u = Math.min(1, d.t / C.drip.fallSec);
      const p = this.ceilPipes[d.pipe];
      const l = p.leaks[d.leak];
      const sp = this.ceilScreen(p.fx, p.fy);
      // 起点：漏液点此刻在屏幕上的位置换成世界坐标；越往下越快地收向落点
      const sx = sp.x + l.ox + cam.scrollX;
      const sy = sp.y + l.oy + cam.scrollY;
      const e = u * u;
      const x = sx + (d.tx - sx) * e;
      const y = sy + (d.ty - sy) * e;
      g.fillStyle(C.drip.color, 1).fillRect(snap(x), snap(y), C.drip.w, C.drip.h);
      if (u >= 1) {
        this.splashes.push({ x: d.tx, y: d.ty, t: 0 });
        this.drops.splice(i, 1);
      }
    }
    for (let i = this.splashes.length - 1; i >= 0; i--) {
      const sp = this.splashes[i];
      sp.t += dt;
      const u = sp.t / C.drip.splashLife;
      if (u >= 1) {
        this.splashes.splice(i, 1);
        continue;
      }
      const r = C.drip.splashR * (0.3 + 0.7 * u);
      g.lineStyle(2, C.drip.color, 0.9 * (1 - u)).strokeEllipse(sp.x, sp.y, r * 2, r);
    }
  }
  /** 沿场地边缘摆暗光（北边高墙范围内不摆） */
  private placeRimLights(): void {
    this.rimLights = [];
    const R = LIGHTING.rim;
    if (!R.enabled) return;
    const span = this.hasHighWall() ? HIGH_WALL.spanDeg * DEG : -1;
    for (let deg = 0; deg < 360; deg += R.everyDeg) {
      const a = deg * DEG;
      if (Math.abs(wrapAngle(a + Math.PI / 2)) < span) continue;
      const r = ARENA.radius - R.inset;
      this.rimLights.push({ x: WORLD.cx + Math.cos(a) * r, y: WORLD.cy + Math.sin(a) * r });
    }
  }
  /** 北半圈墙脚（墙段底边）在 x 处的 y */
  private wallFootY(x: number): number {
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const dx = Math.min(Math.abs(x - WORLD.cx), rf);
    return WORLD.cy - Math.sqrt(rf * rf - dx * dx);
  }
  /**
   * 北半圈高墙：墙段竖直摆、底边贴着圆（台阶式错开），按脚底排前后。
   * 2026-11-27 去掉了墙上的下水道出口和地上的下水道口（Jacky：「下水道在游戏中融合的极其的差劲」）。
   */
  private placeHighWall(): void {
    if (!this.hasHighWall()) return;
    if (this.hasFullWall()) {
      this.bakeFullWall();
      return;
    }
    const s = PIXEL.scale;
    const { cx } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const segW = (ART.get(HIGH_WALL.faceId)?.frameWidth ?? 34) * s;
    const variants = Math.max(1, this.g.textures.get(HIGH_WALL.faceId).frameTotal - 1);
    const rng = new Rng(WALL.seed + 1);
    const xMax = rf * Math.sin(HIGH_WALL.spanDeg * DEG);
    const xs: number[] = [0];
    // 从中间往两边：段距 = 段宽，太陡时缩小，让相邻两段的高度差不超过 maxStep
    for (const dir of [-1, 1]) {
      let x = 0;
      while (Math.abs(x) < xMax) {
        const slope = Math.abs(x) / Math.sqrt(Math.max(1, rf * rf - x * x));
        const dx = Math.max(s * 4, Math.min(segW, HIGH_WALL.maxStep / Math.max(slope, 1e-3)));
        x += dir * dx;
        if (Math.abs(x) <= xMax) xs.push(x);
      }
    }
    for (const ox of xs) {
      const x = snap(cx + ox);
      const y = snap(this.wallFootY(x));
      const frame = variants > 1 ? this.pickWeighted(rng, variants, HIGH_WALL.frameWeights) : undefined;
      this.g.add.image(x, y, HIGH_WALL.faceId, frame).setOrigin(...originOf(HIGH_WALL.faceId)).setScale(displayScale(this.g, HIGH_WALL.faceId)).setDepth(ysort(y));
    }
  }
  /**
   * 墙后的大机械（北半圈，左右两组镜像）：大齿轮和中齿轮咬在一起（中齿轮倒着转、按半径比转得快），旁边摆竖管、铁链、机箱、活塞、弯管。
   * 都画在墙后面（被墙挡住下半截）。记下咬合点，给火花、响声、灯用。没有高墙或没有齿轮图就不摆。
   */
  private placeGears(): void {
    this.gearSpots = [];
    this.gearAxles = [];
    const M = MACHINERY;
    // 整条墙那版：墙后机械不要了，齿轮砌进墙里
    if (this.hasFullWall()) {
      this.placeWallGears();
      return;
    }
    if (!this.hasHighWall()) return;
    const s = PIXEL.scale;
    const { cx } = WORLD;
    const rf = ARENA.radius + HIGH_WALL.footOut;
    const wallH = (ART.get(HIGH_WALL.faceId)?.frameHeight ?? 62) * s;
    const top = (x: number) => this.wallFootY(x) - wallH;
    // 比任何一段墙都靠后
    const depth = ysort(WORLD.cy - rf) - 0.01;
    const revPerSec = (id: string) => {
      const a = ART.get(id);
      return (a?.fps ?? 10) / Math.max(1, a?.frames ?? 1);
    };
    for (const side of [-1, 1]) {
      for (const it of M.statics) {
        if (!this.g.textures.exists(it.id)) continue;
        const x = snap(cx + side * it.x);
        this.g.add.image(x, snap(top(x) + it.dy), it.id).setOrigin(...originOf(it.id)).setScale(displayScale(this.g, it.id)).setFlipX(side > 0).setDepth(depth);
      }
      if (!this.g.textures.exists(M.hugeId)) continue;
      const hx = snap(cx + side * M.huge.x);
      const hy = snap(top(hx) + M.huge.dy);
      const huge = this.g.add.sprite(hx, hy, M.hugeId).setOrigin(...originOf(M.hugeId)).setScale(displayScale(this.g, M.hugeId)).setDepth(depth);
      if (this.g.anims.exists(`${M.hugeId}:loop`)) huge.play(`${M.hugeId}:loop`);
      let mx = hx;
      let my = hy;
      if (this.g.textures.exists(M.midId)) {
        // 中齿轮在靠里那侧（朝顶上出入口），轴心同高，齿咬进去 meshArt
        const inward = -side;
        const d = (M.hugeR + M.midR - M.meshArt) * s;
        // 中齿轮靠里，那里墙更高：底边不能露到墙脚下面，必要时沿咬合圆往上挪（轴心距离不变，齿照样咬着）
        const maxY = this.wallFootY(hx + inward * d) - M.midR * s - 6;
        const dy = Phaser.Math.Clamp(maxY - hy, -d * 0.8, 0);
        const dx = Math.sqrt(d * d - dy * dy);
        const midX = snap(hx + inward * dx);
        const midY = snap(hy + dy);
        const mid = this.g.add.sprite(midX, midY, M.midId).setOrigin(...originOf(M.midId)).setScale(displayScale(this.g, M.midId)).setDepth(depth + 1e-4);
        if (this.g.anims.exists(`${M.midId}:loop`)) {
          mid.playReverse(`${M.midId}:loop`);
          // 齿咬在一起：线速度一样，角速度按半径反比
          mid.anims.timeScale = (revPerSec(M.hugeId) * (M.hugeR / M.midR)) / revPerSec(M.midId);
        }
        const len = Math.hypot(midX - hx, midY - hy) || 1;
        mx = hx + ((midX - hx) / len) * M.hugeR * s;
        my = hy + ((midY - hy) / len) * M.hugeR * s;
      }
      this.gearSpots.push({ x: mx, y: my, t: Phaser.Math.FloatBetween(...WALL_GEARS.sparkEverySec), flash: 0 });
    }
  }
  /**
   * 砌进墙里的齿轮：每组 床（拱石 + 齿槽）→ 大齿轮 → 中齿轮（倒着播，齿咬合），都竖直贴在墙上，画在墙上面、站着的东西下面。
   * 记下咬合点（两轴连线上、离大齿轮轴心 gearSparkArt），给火花、响声、灯用。
   */
  private placeWallGears(): void {
    const H = HIGH_WALL;
    this.gearAxles = [];
    if (!this.g.textures.exists(H.gearBigId)) return;
    const s = PIXEL.scale;
    const R = H.fullArcRadiusArt;
    const wallDepth = DEPTH.actors - WALL.depthBelowActors;
    for (const g of H.gearGroups) {
      const ax = WORLD.cx + R * Math.sin(g.s / R) * s;
      const ay = WORLD.cy + (-R * Math.cos(g.s / R) - H.gearLiftArt) * s;
      const x = snap(ax);
      const y = snap(ay);
      const bed = ART.get(g.bed);
      if (this.g.textures.exists(g.bed)) this.g.add.image(x, y, g.bed).setOrigin(...originOf(g.bed)).setScale(displayScale(this.g, g.bed)).setDepth(wallDepth + 0.01);
      this.gearAxles.push({ x, y });
      const big = this.g.add.sprite(x, y, H.gearBigId).setOrigin(...originOf(H.gearBigId)).setScale(displayScale(this.g, H.gearBigId)).setDepth(wallDepth + 0.02);
      if (this.g.anims.exists(`${H.gearBigId}:loop`)) big.play(`${H.gearBigId}:loop`);
      const mg = bed?.midGear ?? { x: g.s < 0 ? -96 : 96, y: -70 };
      const mx = snap(x + mg.x * s);
      const my = snap(y + mg.y * s);
      if (this.g.textures.exists(H.gearMidId)) {
        const mid = this.g.add.sprite(mx, my, H.gearMidId).setOrigin(...originOf(H.gearMidId)).setScale(displayScale(this.g, H.gearMidId)).setDepth(wallDepth + 0.02);
        if (this.g.anims.exists(`${H.gearMidId}:loop`)) mid.playReverse(`${H.gearMidId}:loop`);
      }
      const len = Math.hypot(mx - x, my - y) || 1;
      this.gearSpots.push({
        x: x + ((mx - x) / len) * H.gearSparkArt * s,
        y: y + ((my - y) / len) * H.gearSparkArt * s,
        t: Phaser.Math.FloatBetween(...WALL_GEARS.sparkEverySec),
        flash: 0,
      });
    }
  }
  /** 齿轮咬合处时不时崩火花、响一声（离骑士近才有声音和轻微震屏） */
  private updateGears(dt: number): void {
    const G = WALL_GEARS;
    for (const g of this.gearSpots) {
      g.flash = Math.max(0, g.flash - dt);
      g.t -= dt;
      if (g.t > 0) continue;
      g.t = Phaser.Math.FloatBetween(...G.sparkEverySec);
      g.flash = G.light.flashSec;
      this.g.feel.gearSparks(g.x, g.y, Phaser.Math.Between(...G.sparkCount));
      const d = Math.hypot(g.x - this.g.kx, g.y - this.g.ky);
      if (d < G.hearDistance) {
        this.g.audio.sfx('sfx_gear_clank', { volume: Phaser.Math.Clamp(1 - d / G.hearDistance, 0.2, 1) });
        this.g.feel.trauma(G.clankTrauma * (1 - d / G.hearDistance));
      }
    }
  }
  /** 圆形围墙（灰盒：几何图形；有地面压顶石或像素墙段时不画）。2026-11-27 去掉了出入口 */
  private drawWalls(wall: Phaser.GameObjects.Graphics): void {
    // 压顶石已经画在地面里，外面全黑
    if (this.hasCopingFloor()) return;
    if (WALL.useBlocks && this.g.textures.exists(WALL.blockId)) return;
    const { cx, cy } = WORLD;
    const R = ARENA.radius;
    const T = ARENA.wallThickness;
    wall.lineStyle(T + 8, COLORS.outline, 1).strokeCircle(cx, cy, R + T / 2);
    wall.lineStyle(T, 0x6a6452, 1).strokeCircle(cx, cy, R + T / 2);
    wall.lineStyle(6, 0x8a8370, 1).strokeCircle(cx, cy, R + 6);
  }
}

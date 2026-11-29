import { PLAYER } from '../../data/balance';
import { COLORS } from '../../data/placeholders';
import { ForgeLevel } from '../forgeLevel';
import { FORGE } from '../../data/forge';
import { FEEL } from '../../data/feel';
import { ENEMY_DEATH } from '../../data/sprites';
import { ATMOSPHERE, PIXEL } from '../../data/pixel';
import { ringRuns } from '../../rules/burstRaster';
import { type GameScene, MAX_ENEMY_R } from '../scenes/GameScene';
import Phaser from 'phaser';
import { WORLD } from '../../data/balance';
import { PROPS } from '../../data/pixel';
import type { ArenaShape } from '../../rules/arenaShape';
import type { Rng } from '../../rules/rng';
import { snap, type Lighting } from '../lighting';
import type { AddLight, Level } from './level';
import type { BloodKind } from '../../data/feel';
import { FORGE_ENEMIES, FORGE_ENEMY_MOVES } from '../../data/forgeEnemies';
import { ForgeEnemies } from './forgeEnemies';
import { Mk2Boss } from './mk2';
import type { Enemy } from '../scenes/GameScene';
import { PillarDropper, type Pillar } from '../../rules/forgePillars';
import { PillarView } from '../forgePillars';
import { ForgeSockets } from '../forgeSockets';
import { ForgeWarnings, type WarnArea } from '../forgeWarn';
import { ForgeFabs } from '../forgeFabs';
import { ForgeTraps } from '../forgeTraps';
import { ForgeHeat } from '../forgeHeat';
import { PixelLayer } from '../pixelLayer';
import type { FloorSocket } from '../../rules/forgeSocket';
import type { FixedLight } from '../../rules/groundMarks';
import type { Clamped } from '../../rules/arenaShape';

/**
 * 第二关：锻造室（2026-11-28 从 GameScene 拆出来；场地、机关本体在 src/game/forgeLevel.ts，这里是它和游戏的接口：
 * 锤子砸人砸怪、地板沉下去烧死上面的怪、BOSS 进场灌铁水、各种机关的声音）。
 */
export class ForgeMap implements Level {
  readonly f: ForgeLevel;
  readonly arena: ArenaShape;
  readonly startX: number;
  readonly startY: number;
  /** 开局站在圆池正下方、侧身朝西（浇完一放开往西跑，不会一头冲进圆池）；没有圆池的布局照旧朝北 */
  readonly startHeading: number | undefined;
  readonly propCount = Math.round(PROPS.count * FORGE.propsMul);
  /** 第二关撒自己的推车、坩埚、砂箱、压力罐（替第一关的木箱、油桶、齿轮箱、锅炉罐，效果一样） */
  readonly propIds = FORGE.props;
  /** 这一关只刷自己的六种机器（src/data/forgeEnemies.ts），第一关的怪不出 */
  readonly enemies = FORGE_ENEMIES;
  /** 六种机器怎么动、怎么打（src/game/levels/forgeEnemies.ts） */
  readonly mechs: ForgeEnemies;
  /** 这一关的 BOSS：步行机器人-战斗型 MK II（src/game/levels/mk2.ts），到点才建 */
  mk2: Mk2Boss | null = null;
  /** 随机落的方形铁柱（2026-11-28 换掉固定的液压锤；规则 src/rules/forgePillars.ts，画面 src/game/forgePillars.ts） */
  readonly pillars = new PillarDropper(FORGE.pillar);
  private readonly pillarView: PillarView;
  /** 机关井口（2026-11-29）：机关从地板下面升起来的那套（规则 src/rules/forgeSocket.ts，画面 src/game/forgeSockets.ts） */
  readonly sockets: ForgeSockets;
  /** 落铁柱、地板要沉时的感叹号和整块区域的框（2026-11-29 Jacky） */
  private readonly warn: ForgeWarnings;
  /** 制造仓：从地下井口升起来、造铁人、能打坏（2026-11-29 Jacky 定的新设计） */
  readonly fabs: ForgeFabs;
  /** 蒸汽陷阱：从地下井口升起来、喷浓雾、能打坏（换掉天花板蒸汽炉和满地低雾） */
  readonly traps: ForgeTraps;
  /** 圆池喷发时往上喷的铁水柱（粒子、按每秒多少颗攒着发） */
  private fountain: { em: Phaser.GameObjects.Particles.ParticleEmitter; acc: number; g: Phaser.GameObjects.Graphics; layer: PixelLayer } | null = null;
  /** 热浪：圆池、水渠、平台外一圈铁水湖上的空气扭曲（镜头后期，src/game/forgeHeat.ts；建场景时才挂） */
  private heat: ForgeHeat | null = null;
  private heatT = 0;
  /** 网址带 ?socket：开局位置旁边摆一个井口，自己一遍遍升起、收回（给 Jacky 看样子用，正常游戏里没有） */
  private socketDemo: { s: FloorSocket; t: number } | null = null;

  constructor(readonly g: GameScene, seed: number) {
    this.f = new ForgeLevel(g, WORLD.cx, WORLD.cy, seed);
    // 场地形状外面包一层：压在地上的铁柱是实心的，骑士和怪都被推出来（推到了算碰墙，冲车撞上去照样愣住）
    const shape = this.f.shape;
    const pillars = this.pillars;
    this.arena = {
      kind: shape.kind,
      get version() {
        return shape.version;
      },
      inside: (x, y) => shape.inside(x, y),
      clamp: (x, y, r): Clamped => {
        const c = shape.clamp(x, y, r);
        const o = pillars.pushOut(c.x, c.y, r);
        return o ? { x: o.x, y: o.y, hit: true } : c;
      },
      clearance: (x, y) => shape.clearance(x, y),
      edgeSpawn: (px, py, rng, inset, avoid, tries) => shape.edgeSpawn(px, py, rng, inset, avoid, tries),
      bounds: () => shape.bounds(),
    };
    this.pillarView = new PillarView(g);
    this.sockets = new ForgeSockets(g);
    this.warn = new ForgeWarnings(g);
    this.startX = this.f.startX;
    this.startY = this.f.startY;
    this.startHeading = this.f.pool ? Math.PI : undefined;
    this.mechs = new ForgeEnemies(g);
    this.fabs = new ForgeFabs(g, this.f, this.sockets, this.mechs);
    this.traps = new ForgeTraps(g, this.f, this.sockets, this.fabs);
  }

  build(): void {
    this.f.buildStatic();
    this.heat = ForgeHeat.create(this.g);
    // 铁水泡破开：崩几颗火星（一个美术像素的小方块，往上蹦、落回去），暖光在 ForgeLevel.lights 里
    const sparks = this.g.add
      .particles(0, 0, 'px', {
        emitting: false,
        speed: { min: 40, max: 140 },
        angle: { min: 235, max: 305 },
        gravityY: 340,
        lifespan: { min: 260, max: 560 },
        scale: 0.5,
        alpha: { start: 1, end: 0.2 },
        color: [0xfff3c8, 0xffd27a, 0xf08a2a],
        blendMode: Phaser.BlendModes.ADD,
      })
      .setDepth(26);
    // 大泡破开还溅铁水滴：几颗亮橙的小块往上甩、落回去（不加亮，是实在的铁水）
    const drops = this.g.add
      .particles(0, 0, 'px', {
        emitting: false,
        speed: { min: 70, max: 230 },
        angle: { min: 215, max: 325 },
        gravityY: 640,
        lifespan: { min: 380, max: 760 },
        // 两个美术像素的方块（一个像素的在亮黄的池面上看不出来）
        scale: 1,
        color: [0xf08a2a, 0xc8481a, 0x8a240f, 0x4e170d],
      })
      .setDepth(26);
    // 喷发时铁水柱顶上往四周甩的铁水滴（两三个美术像素，橙到暗红，亮黄的池面上也看得见），落回池子附近就没了
    const fount = this.g.add
      .particles(0, 0, 'px', {
        emitting: false,
        speed: { min: 150, max: 420 },
        angle: { min: 200, max: 340 },
        gravityY: 760,
        lifespan: { min: 700, max: 1100 },
        scale: { min: 1, max: 1.5 },
        color: [0xffd27a, 0xf08a2a, 0xc8481a, 0x8a240f],
      })
      .setDepth(26);
    // 铁水柱本身：代码画的（暗描边、橙色柱身、黄芯、白高光；柱底溅开一圈，柱顶一团），一个美术像素一格，画在光照上面（自己发光）
    const gg = this.g.add.graphics();
    this.fountain = { em: fount, acc: 0, g: gg, layer: new PixelLayer(this.g, gg, 25) };
    const BB = FORGE.melt.bubbles;
    const ER = FORGE.melt.erupt;
    this.f.onBubblePop = (x, y, _kind, r) => {
      // 喷发那个大包破开：四周溅一圈、一大把火星、镜头震、炸响
      if (r >= ER.dome * 0.9) {
        if (!this.g.nearCamera(x, y)) return;
        drops.explode(ER.crown, x, y);
        sparks.explode(ER.sparks, x, y);
        this.g.feel.trauma(ER.trauma);
        this.g.sfxOr('sfx_forge_erupt', 'sfx_forge_bomb_boom', { volume: 0.9 });
        return;
      }
      if (!this.g.nearCamera(x, y)) return;
      // 泡越大崩得越多（小泡 5 颗火星，大泡十几颗 + 一把铁水滴）
      const k = r / BB.r.pool[1];
      sparks.explode(Math.round(BB.sparks * Math.max(1, k * 1.6)), x, y);
      if (r >= FORGE.melt.boil.big.r[0]) drops.explode(Math.round(BB.drops * k), x, y);
    };
    if (new URLSearchParams(window.location.search).has('socket')) {
      // 演示：一个会动的（开局位置右上）、一个一直盖着的（左下），都对齐到 64 的玩法格
      const C = FORGE.molten.cell;
      const s = this.sockets.add(WORLD.cx + C * 4.5, WORLD.cy + C * 1, 'forge_px_pillar');
      this.sockets.add(WORLD.cx - C * 4.5, WORLD.cy + C * 4, 'forge_px_pillar');
      if (s) this.socketDemo = { s, t: 0 };
    }
  }

  /** 锻造室比地牢亮一档、偏冷；光照不裁圆（场地是长方形拼的）；场地外的铁水湖不压黑 */
  tuneLighting(L: Lighting): void {
    L.noClip = true;
    L.ambient = FORGE.ambient.main;
    L.groundAmbient = FORGE.ambient.ground;
    L.overlay = (which, g) => this.f.paintOutside(which, g);
  }

  update(dt: number, realDt: number): void {
    this.updateForge(dt);
    this.updateSockets(dt);
    this.fabs.update(dt);
    this.traps.update(dt);
    this.mechs.update(dt, realDt);
    this.mk2?.update(dt, realDt);
  }

  /**
   * 怪不踩圆池里的铁水（2026-11-29 Jacky：「不要让敌人踩这个铁水上，就敌人会自动的绕过这个铁水来锁追锁敌」）：
   * 寻路的流场已经把圆池当成走不通（ForgeLevel 建流场时），这里兜底——被打飞、被挤进去的推回池边（身子最多压到铁水边上 enemyOverlap 成）。
   * MK II 不管（它有自己的走法）
   */
  enemyClamp(e: Enemy): void {
    const P = this.f.pool;
    if (!P || e.kind === 'boss') return;
    const dx = e.x - P.x;
    const dy = e.y - P.y;
    const d = Math.hypot(dx, dy);
    const min = P.r + e.r * (1 - FORGE.pool.enemyOverlap);
    if (d >= min) return;
    // 正好在池心：往骑士那边推
    const a = d > 0.001 ? Math.atan2(dy, dx) : Math.atan2(this.g.ky - P.y, this.g.kx - P.x);
    e.x = P.x + Math.cos(a) * min;
    e.y = P.y + Math.sin(a) * min;
  }

  /** 到点：这一关的 BOSS 是 MK II（不走 GameScene 的巨蛇 / 机械狂人） */
  startBoss(): boolean {
    this.mk2 = new Mk2Boss(this.g, this.f);
    this.mk2.start();
    return true;
  }

  bossPartKilled(e: Enemy, dir: number): boolean {
    return this.mk2?.partKilled(e, dir) ?? false;
  }

  bossBar(): { name: string; frac: number } | null {
    return this.mk2?.bar() ?? null;
  }

  bossPos(): { x: number; y: number } | null {
    const b = this.mk2;
    return b && b.bar() ? { x: b.x, y: b.y } : null;
  }

  bossHud(hud: Phaser.Scene, dt: number): boolean {
    return this.mk2?.hud(hud, dt) ?? false;
  }

  render(dt: number): void {
    this.f.render();
    this.pillarView.render(this.pillars.pillars, this.g.kx, this.g.ky);
    this.sockets.render();
    this.fabs.render();
    this.traps.render();
    this.warn.update(dt, this.warnAreas());
    this.mk2?.render();
    this.renderHeat(dt);
    this.renderErupt(dt);
  }

  /**
   * 圆池喷发：憋的时候地面轻震；喷的那几秒池心冲起一根铁水柱（很快冲到顶、再慢慢塌回去，边上一直在抖），
   * 柱顶一团往四周甩铁水滴，柱底一圈溅开往外扩
   */
  private renderErupt(dt: number): void {
    const P = this.f.pool;
    const fo = this.fountain;
    if (!P || !fo) return;
    fo.g.clear();
    const E = FORGE.melt.erupt;
    const near = this.g.nearCamera(P.x, P.y);
    const ch = this.f.eruptChurn;
    const k = this.f.eruptBurst;
    if (dt > 0 && near && ch > 0 && k < 0 && ch < 1) this.g.feel.trauma(dt * E.warnTrauma * ch);
    if (k < 0) {
      fo.acc = 0;
      fo.layer.render();
      return;
    }
    const G = E.geyser;
    const t = this.g.elapsed;
    const x = snap(P.x);
    const y = snap(P.y);
    // 柱底溅开的一圈（画在柱子后面）
    this.drawSplash(fo.g, x, y, k);
    // 三根柱：两边两根小的晚一点冲、矮一些，中间那根最粗最高（画在最前面）
    const tops: { x: number; y: number; r: number; up: number }[] = [];
    for (const j of G.jets) {
      const kk = (k - j.delay) / (1 - j.delay);
      if (kk <= 0) continue;
      const up = kk < G.rise ? kk / G.rise : 1 - ((kk - G.rise) / (1 - G.rise)) ** 2;
      const top = this.drawJet(fo.g, x + j.dx, y + j.dy, snap(G.height * j.h * up), G.width * j.w, G.crown * j.w, up, t + j.dx);
      tops.push({ ...top, up: up * j.h });
    }
    fo.layer.render();
    if (!near || dt <= 0) return;
    // 每根柱顶往四周甩铁水滴（按柱子高低分）
    for (const top of tops) {
      fo.acc += E.fountain * (0.3 + 0.7 * top.up) * dt / G.jets.length;
      const n = Math.floor(fo.acc);
      fo.acc -= n;
      for (let i = 0; i < n; i++) fo.em.emitParticleAt(top.x + (Math.random() - 0.5) * top.r * 1.6, top.y + (Math.random() - 0.5) * top.r, 1);
    }
  }

  /** 实心的阶梯椭圆（世界坐标、按 2 像素一行） */
  private disc(g: Phaser.GameObjects.Graphics, cx: number, cy: number, rx: number, ry: number, color: number): void {
    g.fillStyle(color, 1);
    for (let dy = -ry; dy < ry; dy += 2) {
      const w = snap(rx * Math.sqrt(Math.max(0, 1 - ((dy + 1) / ry) ** 2)));
      if (w > 0) g.fillRect(cx - w, cy + dy, w * 2, 2);
    }
  }

  /** 阶梯椭圆环：外圈 (rx, ry)、往里 th 宽（每一行左右两段） */
  private ring(g: Phaser.GameObjects.Graphics, cx: number, cy: number, rx: number, ry: number, th: number, color: number): void {
    g.fillStyle(color, 1);
    const ix = Math.max(0, rx - th);
    const iy = Math.max(0, ry - th);
    for (let dy = -ry; dy < ry; dy += 2) {
      const f = (dy + 1) / ry;
      const w = snap(rx * Math.sqrt(Math.max(0, 1 - f * f)));
      if (w <= 0) continue;
      const fi = iy > 0 ? (dy + 1) / iy : 2;
      const wi = Math.abs(fi) < 1 ? snap(ix * Math.sqrt(1 - fi * fi)) : 0;
      if (wi <= 0) g.fillRect(cx - w, cy + dy, w * 2, 2);
      else {
        g.fillRect(cx - w, cy + dy, w - wi, 2);
        g.fillRect(cx + wi, cy + dy, w - wi, 2);
      }
    }
  }

  /** 柱底溅开的一圈：铁水往外推的一道环（暗描边 + 亮的一带），越扩越薄 */
  private drawSplash(g: Phaser.GameObjects.Graphics, x: number, y: number, k: number): void {
    const G = FORGE.melt.erupt.geyser;
    const [OUT, BODY, CORE] = G.colors;
    const rx = snap(G.splash * (0.35 + 0.85 * k));
    const ry = snap(rx * 0.42);
    const th = snap(Math.max(4, 14 * (1 - k)));
    if (rx < 12) return;
    this.ring(g, x, y, rx + 2, ry + 2, th + 4, OUT);
    this.ring(g, x, y, rx, ry, th, k < 0.5 ? CORE : BODY);
    // 柱脚一圈被冲起来的铁水（刚喷的时候最大）
    if (k < 0.7) {
      const r0 = snap(G.width * 1.8 * (1 - k));
      this.disc(g, x, y, r0 + 2, snap(r0 * 0.5) + 2, OUT);
      this.disc(g, x, y, r0, snap(r0 * 0.5), BODY);
    }
  }

  /** 画一根铁水柱（世界坐标、一个美术像素 = 2）：返回柱顶那一团的中心和半径（铁水滴从那里甩出去） */
  private drawJet(g: Phaser.GameObjects.Graphics, x: number, y: number, H: number, width: number, crown: number, up: number, t: number): { x: number; y: number; r: number } {
    const [OUT, BODY, CORE, HOT] = FORGE.melt.erupt.geyser.colors;
    // 柱身：一行行往上画，宽度往上收、边上抖，整根左右轻轻摆
    const rows: { y: number; x: number; w: number }[] = [];
    for (let h = 0; h <= H; h += 2) {
      const f = h / Math.max(2, H);
      const wob = Math.sin(h * 0.09 + t * 23) * 3 + Math.sin(h * 0.23 - t * 31) * 2;
      const w = Math.max(4, snap(width * (1 - 0.45 * f) * (0.55 + 0.45 * up) + wob));
      rows.push({ y: y - h, x: x + snap(Math.sin(h * 0.05 + t * 9) * 3), w });
    }
    for (const r of rows) g.fillStyle(OUT, 1).fillRect(r.x - r.w - 2, r.y, (r.w + 2) * 2, 2);
    for (const r of rows) g.fillStyle(BODY, 1).fillRect(r.x - r.w, r.y, r.w * 2, 2);
    for (const r of rows) {
      const cw = Math.max(2, snap(r.w * 0.55));
      g.fillStyle(CORE, 1).fillRect(r.x - cw, r.y, cw * 2, 2);
      g.fillStyle(HOT, 1).fillRect(r.x - cw + 2, r.y, Math.max(2, snap(r.w * 0.2)), 2);
    }
    // 柱顶一团（翻着的铁水）
    const tx = rows.length ? rows[rows.length - 1].x : x;
    const ty = y - H;
    const rc = Math.max(4, snap(crown * (0.55 + 0.45 * up) + Math.sin(t * 17) * 2));
    this.disc(g, tx, ty, rc + 2, rc + 2, OUT);
    this.disc(g, tx, ty, rc, rc, BODY);
    this.disc(g, tx - 2, ty - 2, Math.max(2, snap(rc * 0.6)), Math.max(2, snap(rc * 0.6)), CORE);
    this.disc(g, tx - 4, ty - 4, Math.max(2, snap(rc * 0.25)), Math.max(2, snap(rc * 0.25)), HOT);
    return { x: tx, y: ty, r: rc };
  }

  /** 热浪：这一帧哪里热（圆池按满了几成、灌了铁水的渠、平台外面），镜头定下来以后画进热度图 */
  private renderHeat(dt: number): void {
    const h = this.heat;
    if (!h) return;
    this.heatT += dt;
    const H = FORGE.heat;
    const a = this.f.heatAreas();
    const g = this.g;
    // 骑士、怪不扭
    function* actors(): Generator<Phaser.GameObjects.Sprite> {
      yield g.knight;
      for (const e of g.active) if (e.active) yield e.sprite;
    }
    h.update(
      this.heatT,
      {
        outside: H.edge,
        holes: this.f.shape.zones,
        circles: a.pool ? [{ ...a.pool, heat: H.pool }] : [],
        rects: a.cells.map((c) => ({ ...c, heat: H.channel })),
      },
      actors(),
    );
  }

  /** 这一帧在预警的：落铁柱的脚印（感叹号插在中间）、要沉的工段（感叹号每隔 FORGE.warn.zoneEvery 插一个） */
  private warnAreas(): WarnArea[] {
    const out: WarnArea[] = [];
    const half = FORGE.pillar.half;
    for (const p of this.pillars.pillars) {
      if (p.phase !== 'warn') continue;
      out.push({ id: p, k: p.k, area: { x0: p.x - half, y0: p.y - half, x1: p.x + half, y1: p.y + half }, icons: [[p.x, p.y]] });
    }
    // 铁人憋着要双拳砸地：砸地的那一圈 + 头上一个感叹号
    const R = FORGE_ENEMY_MOVES.iron.slamR;
    for (const { e, k } of this.mechs.ironSlams()) {
      out.push({ id: e, k, area: { x0: e.x - R, y0: e.y - R, x1: e.x + R, y1: e.y + R }, circle: { x: e.x, y: e.y, r: R }, icons: [[e.x, e.y - 40]] });
    }
    const F = this.f;
    const E = FORGE.warn.zoneEvery;
    for (const z of F.shape.zones) {
      if (F.floors.phase(z.id) !== 'warn') continue;
      const icons: [number, number, number?][] = [];
      const nx = Math.max(1, Math.round((z.x1 - z.x0) / E));
      const ny = Math.max(1, Math.round((z.y1 - z.y0) / E));
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) icons.push([z.x0 + ((i + 0.5) * (z.x1 - z.x0)) / nx, z.y0 + ((j + 0.5) * (z.y1 - z.y0)) / ny]);
      // 只露出一条边在画面里（比如人在中厅、往要沉的工段看）、画面里一个图标都没有：在露出来的那部分上再放一个，离画面中间最近。
      // 露出来的可能只有窄窄一条，这一个不往上飘（第三个数 0 = 图标中心就在这一点），整个图标留在画面里
      const cam = this.g.cameras.main;
      const Wn = FORGE.warn;
      const lift = Wn.icon.lift;
      const seen = icons.some(([x, y]) => x > cam.scrollX && x < cam.scrollX + cam.width && y - lift > cam.scrollY && y - lift < cam.scrollY + cam.height);
      const vx0 = Math.max(z.x0 + Wn.viewInset, cam.scrollX + Wn.iconW / 2 + 4);
      const vx1 = Math.min(z.x1 - Wn.viewInset, cam.scrollX + cam.width - Wn.iconW / 2 - 4);
      const vy0 = Math.max(z.y0 + Wn.viewInset, cam.scrollY + Wn.iconH / 2 + 4);
      const vy1 = Math.min(z.y1 - Wn.viewInset, cam.scrollY + cam.height - Wn.iconH / 2 - 4);
      if (!seen && vx0 <= vx1 && vy0 <= vy1) {
        const cx = cam.scrollX + cam.width / 2;
        const cy = cam.scrollY + cam.height / 2;
        icons.push([Math.min(vx1, Math.max(vx0, cx)), Math.min(vy1, Math.max(vy0, cy)), 0]);
      }
      out.push({ id: z, k: F.floors.progress(z.id), area: z, icons });
    }
    return out;
  }

  fixedLights(): FixedLight[] {
    return this.f.fixedLights();
  }

  lights(add: AddLight): void {
    this.f.lights((x, y, r, c, k) => add(x, y, r, c, k));
    this.sockets.lights((x, y, r, c, k) => add(x, y, r, c, k));
    this.fabs.lights(add);
    this.mechs.lights(add);
    this.mk2?.lights(add);
  }

  drawGround(gg: Phaser.GameObjects.Graphics): void {
    this.pillarView.drawShadows(gg, this.pillars.pillars);
    this.sockets.drawGround(gg);
    this.mechs.drawGround(gg);
    this.mk2?.drawGround(gg);
  }

  drawFx(g: Phaser.GameObjects.Graphics): void {
    this.warn.drawAreas(g);
    this.mechs.drawFx(g);
    this.mk2?.drawFx(g);
  }

  onEnemySpawned(e: Enemy): void {
    this.mechs.spawned(e);
  }

  moveEnemy(e: Enemy, dt: number, toK: number, d: number, direct: boolean): { vx: number; vy: number } {
    return this.mechs.move(e, dt, toK, d, direct);
  }

  onEnemyWall(e: Enemy): void {
    this.mechs.wall(e);
  }

  onShellLanded(x: number, y: number, from: string | undefined): void {
    this.mechs.shellLanded(x, y, from);
  }

  /** 无人机掉回抓走的零件、锅炉被打死原地泄压；照常掉零件 */
  onEnemyKilled(e: Enemy): boolean {
    this.fabs.killed(e);
    this.traps.killed(e);
    this.mechs.killed(e);
    return false;
  }

  /** 开局浇铁水时镜头往上抬，圆池和吊下来的桶都在画面里；浇完放回来（2026-11-29 第二关不要墙了，原来靠近北墙时抬镜头是为了看墙后的机器） */
  cameraLift(): number {
    return this.f.pour?.holdKnight ? FORGE.pour.cameraLift : 0;
  }

  /** 开局骑士站起来以后先看着铁水桶浇完再冲出去 */
  holdIntro(): boolean {
    return this.f.pour?.holdKnight ?? false;
  }

  /** 场内随机一块空地（离墙、铁砧远一点），避开开局位置 */
  propSpot(rng: Rng): { x: number; y: number } | null {
    const fp = this.f.randomFloorPoint(rng, 160);
    if (!fp || Math.hypot(fp.x - this.startX, fp.y - this.startY) < PROPS.centerClear) return null;
    return { x: snap(fp.x), y: snap(fp.y) };
  }

  blocked(): boolean {
    return false;
  }

  /** 平台外面是铁水湖（2026-11-29 第二关不要墙了，场地是铁水湖上的钢平台）：油溅到平台外面不留迹 */
  liquidAt(x: number, y: number): boolean {
    return !this.f.shape.zones.some((z) => x >= z.x0 && x <= z.x1 && y >= z.y0 && y <= z.y1);
  }

  /** 锻造室的怪（滚轮、焊工、钩子无人机、冲撞车、锅炉炸弹、熔渣迫击炮）和 MK II 都是机器：喷黑油（2026-11-28 Jacky） */
  bloodOf(): BloodKind {
    return 'oil';
  }

  /** 被锤子 / 铁柱砸飞（只推着走，不改朝向） */
  carry(_x: number, _y: number, dt: number): { x: number; y: number } {
    return this.f.carry(dt);
  }

  steer(x: number, y: number): { x: number; y: number; direct: boolean } | null {
    return this.f.steer(x, y);
  }

  /** 锻造室每帧：流场、锤子、蒸汽往前走；锤子砸到底结算，预警和蒸汽放声 */
  /** 井口：走阶段、配声音和震屏；演示用的那个自己循环（盖着 → 升起 → 立一会儿 → 收回） */
  private updateSockets(dt: number): void {
    const S = FORGE.socket;
    const d = this.socketDemo;
    if (d) {
      if (d.s.phase === 'closed' || d.s.phase === 'up') d.t += dt;
      if (d.s.phase === 'closed' && d.t >= S.demoIdleSec && d.s.raise()) d.t = 0;
      if (d.s.phase === 'up' && d.t >= S.demoHoldSec && d.s.lower()) d.t = 0;
    }
    for (const ev of this.sockets.update(dt)) {
      if (!this.g.nearCamera(ev.socket.x, ev.socket.y)) continue;
      for (const p of ev.entered) {
        if (p === 'opening' || p === 'closing') this.g.sfxOr('sfx_forge_socket_door', 'sfx_forge_lever', { volume: 0.7 });
        if (p === 'rising' || p === 'lowering') this.g.sfxOr('sfx_forge_socket_lift', 'sfx_gear_clank', { volume: 0.6 });
        if (p === 'up' || p === 'closed') {
          this.g.sfxOr('sfx_forge_socket_lock', 'sfx_gear_clank', { volume: 0.8 });
          if (p === 'up') this.g.feel.trauma(0.18);
        }
      }
    }
  }

  private updateForge(dt: number): void {
    const F = this.f;
    const ev = F.update(dt, this.g.kx, this.g.ky, this.g.elapsed, PLAYER.radius);
    if (ev.lever >= 0) this.g.sfxOr('sfx_forge_lever', 'sfx_gear_clank', { volume: 0.8 });
    // 开局浇铁水：桶开始降、开始浇的声音（借现有的顶着，正式的等音频会话）；圆池烫骑士
    for (const p of ev.pour) {
      if (p === 'lower') this.g.sfxOr('sfx_forge_pour_chain', 'sfx_gear_clank', { volume: 0.7 });
      if (p === 'pour') this.g.sfxOr('sfx_forge_pour', 'sfx_forge_floor_sink', { volume: 0.8 });
    }
    if (ev.poolBurn > 0) this.g.damageKnight(ev.poolBurn);
    // 圆池开始憋着要喷：一阵闷响（专门的声音没有就借地板要沉的那声）
    if (ev.erupt === 'warn' && F.pool && this.g.nearCamera(F.pool.x, F.pool.y)) this.g.sfxOr('sfx_forge_erupt_warn', 'sfx_forge_floor_warn', { volume: 0.7 });
    for (const id of ev.floor.warn) {
      const z = F.shape.zone(id);
      if (z && this.g.nearCamera((z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2)) this.g.sfxOr('sfx_forge_floor_warn', 'sfx_gear_clank', { volume: 0.9 });
    }
    for (const id of ev.floor.sink) this.forgeSink(id);
    // 站在要沉的地板上：镜头一直轻轻抖，越到最后抖得越厉害（地板在抖）
    const kz = F.shape.zoneAt(this.g.kx, this.g.ky);
    if (kz && F.floors.phase(kz.id) === 'warn') this.g.feel.trauma(dt * (0.25 + 0.6 * F.floors.progress(kz.id)));
    for (const h of ev.warns) if (this.g.nearCamera(h.x, h.y)) this.g.sfxOr('sfx_forge_hammer_warn', 'sfx_gear_clank', { volume: 0.6 });
    for (const h of ev.slams) this.forgeSlam(h.x, h.y);
    // 随机落的铁柱：BOSS 战、开场、倒地时不落新的（已经在落的照常走完）
    const active = !this.g.bossSpawned && !F.calm && !this.g.intro && !this.g.dying;
    const pe = this.pillars.update(dt, active, this.g.kx, this.g.ky, this.g.heading, this.g.rng, (x, y) => this.pillarCanLand(x, y));
    for (const p of pe.warns) if (this.g.nearCamera(p.x, p.y)) this.g.sfxOr('sfx_forge_hammer_warn', 'sfx_gear_clank', { volume: 0.6 });
    for (const p of pe.slams) this.pillarSlam(p);
  }
  /**
   * 一块地板沉进熔炉（2026-11-28 Jacky 点头的升降地板）：那块上的怪烧死（BOSS 另算）；骑士没跑掉掉血、被弹回最近的地板。
   * 场地已经在 ForgeLevel 里关掉了，这里只结算人和怪
   */
  private forgeSink(id: string): void {
    const F = this.f;
    const z = F.shape.zone(id);
    if (!z) return;
    const inZone = (x: number, y: number) => x >= z.x0 && x <= z.x1 && y >= z.y0 && y <= z.y1;
    let kills = 0;
    for (const e of this.g.active) {
      if (!e.active || e.kind === 'boss' || this.mechs.flying(e) || !inZone(e.x, e.y)) continue;
      if (this.g.hitEnemy(e, 1e9, -Math.PI / 2, 0, false)) kills++;
    }
    if (kills > 0) this.g.feel.massKill('blast', kills);
    // 地上的零件一起掉进去
    for (const o of this.g.orbs) {
      if (!o.active || !inZone(o.x, o.y)) continue;
      o.active = false;
      o.sprite.setVisible(false);
    }
    if (inZone(this.g.kx, this.g.ky) && !this.g.dying) {
      this.g.damageKnight(FORGE.floor.knightDamage);
      // 弹回最近的地板：朝「夹回场内」的那一点弹出去
      const c = F.shape.clamp(this.g.kx, this.g.ky, PLAYER.radius);
      const d = Math.hypot(c.x - this.g.kx, c.y - this.g.ky) || 1;
      F.knock(((c.x - this.g.kx) / d) * FORGE.floor.bounce, ((c.y - this.g.ky) / d) * FORGE.floor.bounce);
    }
    if (this.g.nearCamera((z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2) || inZone(this.g.kx, this.g.ky)) {
      this.g.feel.bigTrauma(FEEL.trauma.eliteKill * 0.8);
      this.g.sfxOr('sfx_forge_floor_sink', 'sfx_mortar_land', { volume: 1 });
    }
  }
  /** 铁柱能不能落在这：脚印四个角（再往外让 wallPad）都在场内，压着的地板都没在沉 */
  private pillarCanLand(x: number, y: number): boolean {
    const P = FORGE.pillar;
    const F = this.f;
    const e = P.half + P.wallPad;
    for (const [dx, dy] of [[0, 0], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      const px = x + dx * e;
      const py = y + dy * e;
      if (!F.shape.inside(px, py)) return false;
      if (F.nearPool(px, py, 0)) return false;
      if (this.fabs.near(px, py, 120) || this.traps.near(px, py, 120)) return false;
      const z = F.shape.zoneAt(px, py);
      if (z && F.floors.phase(z.id) !== 'up') return false;
    }
    return true;
  }

  /**
   * 铁柱砸到地上（2026-11-28 Jacky：「直接压死在里面的这个敌人……如果玩家在里面的话产生大量的伤害」「对周围产生一些冲击波的伤害影响」）：
   * 脚印里的怪压死（BOSS 不算）、骑士在脚印里吃一大口并被推出去；脚印外 shockR 以内是冲击波：骑士小伤 + 推开，怪吃伤害 / 被推开。
   * 冲击环、火星、尘土、震屏、雾被吹开
   */
  private pillarSlam(p: Pillar): void {
    const P = FORGE.pillar;
    const F = this.f;
    const { x, y } = p;
    if (!this.g.intro && !this.g.dying) {
      const kx = this.g.kx;
      const ky = this.g.ky;
      const dk = Math.hypot(kx - x, ky - y);
      const a = dk > 1 ? Math.atan2(ky - y, kx - x) : this.g.heading + Math.PI;
      if (p.inside(kx, ky)) {
        this.g.damageKnight(P.crushKnight);
        F.knock(Math.cos(a) * P.knightKnock, Math.sin(a) * P.knightKnock);
      } else if (dk < P.shockR + PLAYER.radius) {
        this.g.damageKnight(P.shockKnight);
        F.knock(Math.cos(a) * P.knightKnock * 0.6, Math.sin(a) * P.knightKnock * 0.6);
      }
    }
    let kills = 0;
    this.g.deathWave = { x, y, r: P.shockR, power: ENEMY_DEATH.barrelPower * 0.8, ringDelay: 0 };
    this.g.grid.forEachNear(x, y, P.shockR + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering || e.kind === 'boss') return;
      const dir = Math.atan2(e.y - y, e.x - x);
      if (p.inside(e.x, e.y)) {
        if (this.g.hitEnemy(e, 1e9, dir, 0, false)) kills++;
        return;
      }
      if (Math.hypot(e.x - x, e.y - y) > P.shockR + e.r) return;
      if (this.g.hitEnemy(e, P.shockEnemy, dir, 0)) kills++;
      else this.g.shoveEnemy(e);
    });
    this.g.deathWave = null;
    if (kills > 0) this.g.feel.massKill('blast', kills);
    const ringSeed = ++this.g.fxSeed;
    const RL = FEEL.overheatFx.ring;
    this.g.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: P.shockR / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    this.g.feel.burst(x, y + P.half, FEEL.particles.propBlastSparks, [0xffffff, 0xd8d8e0, COLORS.heat0]);
    this.g.landDust(x - P.half * 0.6, y + P.half, P.half * 0.5, Math.PI);
    this.g.landDust(x + P.half * 0.6, y + P.half, P.half * 0.5, 0);
    if (this.g.nearCamera(x, y)) {
      const near = Math.max(0, 1 - Math.hypot(this.g.kx - x, this.g.ky - y) / 900);
      this.g.feel.bigTrauma(FEEL.trauma.eliteKill * (0.4 + 0.6 * near));
      this.g.sfxOr('sfx_forge_hammer_slam', 'sfx_mortar_land', { volume: 0.6 + 0.4 * near });
    }
    const FO = ATMOSPHERE.fog.overheat;
    this.g.atmosphere.blow(x, y, P.shockR * FO.radiusMul, FO.strength * 0.6, FO.life);
  }

  /**
   * 锻造锤砸到底（Jacky：「时不时从天而降砸飞骑士和敌人的重型锻造锤」）：半径内骑士掉血、被砸飞（背离锤心），
   * 怪吃伤害、按油桶爆炸的方式掀飞 / 推开（BOSS 不推）。冲击环、火星、震屏、一闪光
   */
  private forgeSlam(x: number, y: number): void {
    const H = FORGE.hammer;
    const F = this.f;
    const dk = Math.hypot(this.g.kx - x, this.g.ky - y);
    if (dk < H.radius + PLAYER.radius && !this.g.intro && !this.g.dying) {
      const a = dk > 1 ? Math.atan2(this.g.ky - y, this.g.kx - x) : this.g.heading + Math.PI;
      this.g.damageKnight(H.knightDamage);
      F.knock(Math.cos(a) * H.knightKnock, Math.sin(a) * H.knightKnock);
    }
    this.g.deathWave = { x, y, r: H.radius, power: ENEMY_DEATH.barrelPower * H.launchMul, ringDelay: 0 };
    let kills = 0;
    this.g.grid.forEachNear(x, y, H.radius + MAX_ENEMY_R, (e) => {
      if (!e.active || e.entering) return;
      if (Math.hypot(e.x - x, e.y - y) > H.radius + e.r) return;
      if (this.g.hitEnemy(e, H.enemyDamage, Math.atan2(e.y - y, e.x - x), 0)) kills++;
      else this.g.shoveEnemy(e);
    });
    this.g.deathWave = null;
    if (kills > 0) this.g.feel.massKill('blast', kills);
    const ringSeed = ++this.g.fxSeed;
    const RL = FEEL.overheatFx.ring;
    this.g.rasterFx.add({ x, y, layer: 'fx', holds: RL.look.frames, tones: RL.tones, delay: 0, realtime: true, build: (f) => ringRuns({ r: H.radius / PIXEL.scale, seed: ringSeed }, f, RL.look) });
    this.g.feel.burst(x, y, FEEL.particles.propBlastSparks, [0xffffff, 0xd8d8e0, COLORS.heat0]);
    this.g.landDust(x, y, H.radius * 0.6, 0);
    if (this.g.nearCamera(x, y)) {
      const near = Math.max(0, 1 - Math.hypot(this.g.kx - x, this.g.ky - y) / 900);
      this.g.feel.bigTrauma(FEEL.trauma.eliteKill * (0.35 + 0.65 * near));
      this.g.sfxOr('sfx_forge_hammer_slam', 'sfx_mortar_land', { volume: 0.5 + 0.5 * near });
    }
    const FO = ATMOSPHERE.fog.overheat;
    this.g.atmosphere.blow(x, y, H.radius * FO.radiusMul, FO.strength * 0.6, FO.life);
  }
}

import { describe, expect, it } from 'vitest';
import { CircleShape, RectShape, lastInside } from '../src/rules/arenaShape';
import { FlowField, needsFlowField } from '../src/rules/flowField';
import { Hammer, PhaseCycle, troughField } from '../src/rules/forge';
import { SinkingFloors } from '../src/rules/forgeFloor';
import { bombStep, canGrab, dropBack, inTorch, inertia, welderStep, type BombState, type WelderState } from '../src/rules/forgeEnemies';
import { SpawnDirector } from '../src/rules/spawn';
import { levelEnemies } from '../src/rules/levels';
import { Rng } from '../src/rules/rng';
import { FORGE, FORGE_LAYOUTS } from '../src/data/forge';
import { ARENA, ENEMIES } from '../src/data/balance';
import { FORGE_ENEMIES, FORGE_ENEMY_MOVES } from '../src/data/forgeEnemies';
import { MAP } from '../src/data/map';

const L = { x0: 0, y0: 0, x1: 1000, y1: 400 };
// L 形：下面一条 1000×400，左上再接一块 400×600
const lShape = () => new RectShape([L, { x0: 0, y0: -600, x1: 400, y1: 0 }]);

describe('arenaShape：长方形拼接的场地', () => {
  it('接缝不算墙：两块贴着的长方形，边界只有外面一圈（L 形 6 段）', () => {
    const s = lShape();
    expect(s.edges).toHaveLength(6);
    const total = s.edges.reduce((a, e) => a + e.len, 0);
    expect(total).toBe(1000 + 400 + 600 + 600 + 400 + 1000);
  });

  it('法线都指向场内', () => {
    const s = lShape();
    for (const e of s.edges) {
      const mx = (e.ax + e.bx) / 2 + e.nx * 5;
      const my = (e.ay + e.by) / 2 + e.ny * 5;
      expect(s.inside(mx, my)).toBe(true);
    }
  });

  it('场内不动；碰到墙推回到离墙正好 r', () => {
    const s = lShape();
    expect(s.clamp(500, 200, 20)).toEqual({ x: 500, y: 200, hit: false });
    const c = s.clamp(990, 200, 20);
    expect(c.hit).toBe(true);
    expect(c.x).toBeCloseTo(980);
    expect(c.y).toBeCloseTo(200);
  });

  it('房间的角：两面墙都推开', () => {
    const c = lShape().clamp(995, 395, 20);
    expect(c.x).toBeCloseTo(980);
    expect(c.y).toBeCloseTo(380);
  });

  it('凹角（L 形拐进来的角）：按离角点的方向推开，不会卡进墙里', () => {
    const s = lShape();
    const c = s.clamp(405, -5, 20);
    expect(Math.hypot(c.x - 400, c.y - 0)).toBeGreaterThanOrEqual(20 - 1e-6);
    expect(s.inside(c.x, c.y)).toBe(true);
    expect(s.clearance(c.x, c.y)).toBeGreaterThanOrEqual(20 - 1e-3);
  });

  it('跑到场外：拉回到最近那面墙里面', () => {
    const s = lShape();
    const c = s.clamp(1100, 200, 20);
    expect(c.hit).toBe(true);
    expect(c.x).toBeCloseTo(980);
    // 从上面那块的右边冲出去，回到上面那块，不会被拉到下面那条
    const d = s.clamp(450, -300, 20);
    expect(d.x).toBeCloseTo(380);
    expect(d.y).toBeCloseTo(-300);
  });

  it('回字形：中间挖掉的块也是墙，对面那段边不会把人推过去', () => {
    const s = new RectShape([{ x0: -1000, y0: -1000, x1: 1000, y1: 1000 }], [{ x0: -300, y0: -300, x1: 300, y1: 300 }]);
    expect(s.inside(0, 0)).toBe(false);
    expect(s.inside(0, -500)).toBe(true);
    expect(s.clamp(0, -500, 20)).toEqual({ x: 0, y: -500, hit: false });
    const c = s.clamp(0, -290, 20);
    expect(c.y).toBeCloseTo(-320);
    // 外墙外面：拉回外墙，不是中间那块
    const d = s.clamp(0, -1050, 20);
    expect(d.y).toBeCloseTo(-980);
  });

  it('clearance：场内为正、场外为负', () => {
    const s = lShape();
    expect(s.clearance(500, 200)).toBeCloseTo(200);
    expect(s.clearance(1100, 200)).toBeLessThan(0);
  });

  it('刷怪点：都在场内、离墙 inset、不贴着玩家，各段边都刷得到', () => {
    const s = lShape();
    const rng = new Rng(3);
    const seen = new Set<number>();
    for (let i = 0; i < 600; i++) {
      const p = s.edgeSpawn(100, 300, rng, 60, 300);
      expect(s.inside(p.x, p.y)).toBe(true);
      expect(s.clearance(p.x, p.y)).toBeGreaterThanOrEqual(60 - 1e-6);
      expect(Math.hypot(p.x - 100, p.y - 300)).toBeGreaterThanOrEqual(300);
      // 朝外的方向 + π 走进场 = 往场内走
      const ix = p.x - Math.cos(p.angle) * 30;
      const iy = p.y - Math.sin(p.angle) * 30;
      expect(s.inside(ix, iy)).toBe(true);
      seen.add(Math.round(p.angle * 100));
    }
    expect(seen.size).toBe(4);
  });

  it('lastInside：大跳穿墙时停在墙里面', () => {
    const s = lShape();
    const p = lastInside(s, 200, 200, 2000, 200, 20);
    expect(p.cut).toBe(true);
    expect(p.x).toBeLessThanOrEqual(980 + 1e-6);
    expect(lastInside(s, 200, 200, 600, 200, 20)).toEqual({ x: 600, y: 200, cut: false });
  });

  it('圆形场地和原来 clampToCircle 一样', () => {
    const c = new CircleShape(0, 0, 100);
    expect(c.clamp(10, 0, 5)).toEqual({ x: 10, y: 0, hit: false });
    const h = c.clamp(200, 0, 5);
    expect(h.hit).toBe(true);
    expect(h.x).toBeCloseTo(95);
  });

  it('三个布局：外框装得下、开局点在场内、机关都在场内，面积和第一关的圆差不多', () => {
    const circle = Math.PI * ARENA.radius * ARENA.radius;
    for (const [key, lay] of Object.entries(FORGE_LAYOUTS)) {
      const s = new RectShape(lay.rects, lay.holes);
      expect(s.inside(lay.start[0], lay.start[1]), key).toBe(true);
      for (const h of lay.hammers) expect(s.clearance(h.x, h.y), `${key} 锤`).toBeGreaterThan(FORGE.hammer.radius * 0.5);
      // 面积：格子数一遍
      let n = 0;
      const b = s.bounds();
      for (let x = b.x0 + 25; x < b.x1; x += 50) for (let y = b.y0 + 25; y < b.y1; y += 50) if (s.inside(x, y)) n++;
      const area = n * 2500;
      expect(area / circle, key).toBeGreaterThan(0.85);
      expect(area / circle, key).toBeLessThan(1.15);
    }
  });
});

describe('flowField：怪绕路', () => {
  it('凸的场地不用绕路', () => {
    expect(needsFlowField(new CircleShape(0, 0, 100))).toBe(false);
    expect(needsFlowField(new RectShape([L]))).toBe(false);
    expect(needsFlowField(lShape())).toBe(true);
  });

  it('看得到骑士：直线追（跟原来一样）', () => {
    const f = new FlowField(lShape(), 50, 20);
    f.update(800, 200);
    const s = f.steer(100, 200);
    expect(s.direct).toBe(true);
    expect(s).toMatchObject({ x: 800, y: 200 });
  });

  it('隔着拐角：先往拐角走，不会往墙里撞', () => {
    const shape = lShape();
    const f = new FlowField(shape, 50, 20);
    f.update(900, 300); // 骑士在下面那条的右头
    const s = f.steer(200, -500); // 怪在左上那块的顶上，直线过去要穿墙
    expect(s.direct).toBe(false);
    // 往下走（出左上那块），不是往右撞墙
    expect(s.y).toBeGreaterThan(-500);
    expect(s.x).toBeLessThan(400);
    // 一路照着 steer 走，能走到骑士身边
    let x = 200;
    let y = -500;
    for (let i = 0; i < 400; i++) {
      const t = f.steer(x, y);
      const d = Math.hypot(t.x - x, t.y - y);
      if (d < 1) break;
      const c = shape.clamp(x + ((t.x - x) / d) * 10, y + ((t.y - y) / d) * 10, 15);
      x = c.x;
      y = c.y;
    }
    expect(Math.hypot(x - 900, y - 300)).toBeLessThan(40);
  });

  it('场地里怪不走的地方（圆池）：隔着它就绕过去，一路不进去', () => {
    const shape = new RectShape([{ x0: 0, y0: 0, x1: 1000, y1: 1000 }]);
    const inPool = (x: number, y: number) => Math.hypot(x - 500, y - 500) < 224;
    const f = new FlowField(shape, 50, 20, inPool);
    f.update(500, 900); // 骑士在圆池正下方
    const s = f.steer(500, 100); // 怪在正上方，直线过去要穿过圆池
    expect(s.direct).toBe(false);
    expect(Math.hypot(s.x - 500, s.y - 500)).toBeGreaterThan(200);
    let x = 500;
    let y = 100;
    let closest = Infinity;
    for (let i = 0; i < 400; i++) {
      const t = f.steer(x, y);
      const d = Math.hypot(t.x - x, t.y - y);
      if (d < 1) break;
      x += ((t.x - x) / d) * 10;
      y += ((t.y - y) / d) * 10;
      closest = Math.min(closest, Math.hypot(x - 500, y - 500));
    }
    expect(Math.hypot(x - 500, y - 900)).toBeLessThan(40);
    expect(closest).toBeGreaterThan(190);
  });

  it('三个布局都连通：每个能走的格子都走得到骑士', () => {
    for (const lay of Object.values(FORGE_LAYOUTS)) {
      const f = new FlowField(new RectShape(lay.rects, lay.holes), FORGE.flow.cell, FORGE.flow.clearance);
      f.update(lay.start[0], lay.start[1]);
      for (let i = 0; i < f.walk.length; i++) if (f.walk[i]) expect(Number.isFinite(f.dist[i])).toBe(true);
    }
  });
});

describe('forgeFloor：慢慢沉（sinkingSec）', () => {
  it('预警 → 慢慢沉（还没关）→ 沉到底才算沉下去 → 升 → 回来', () => {
    const fl = new SinkingFloors(['n'], { warnSec: 3, sinkingSec: 3, sunkSec: 8, riseSec: 2, firstAt: 1e9, everySec: 30, order: [], leverCooldownSec: 20 });
    expect(fl.trigger('n')).toBe(true);
    let ev = fl.update(0.01, 0);
    expect(ev.warn).toEqual(['n']);
    ev = fl.update(3, 0);
    expect(ev.sinking).toEqual(['n']);
    expect(ev.sink).toEqual([]);
    expect(fl.phase('n')).toBe('sinking');
    ev = fl.update(1.5, 0);
    expect(fl.progress('n')).toBeCloseTo(0.5, 1);
    ev = fl.update(1.6, 0);
    expect(ev.sink).toEqual(['n']);
    expect(fl.phase('n')).toBe('sunk');
    ev = fl.update(8, 0);
    expect(ev.rise).toEqual(['n']);
    ev = fl.update(2, 0);
    expect(ev.up).toEqual(['n']);
  });

  it('不写 sinkingSec：和原来一样预警完直接沉', () => {
    const fl = new SinkingFloors(['n'], { warnSec: 3, sunkSec: 8, riseSec: 2, firstAt: 1e9, everySec: 30, order: [], leverCooldownSec: 20 });
    fl.trigger('n');
    fl.update(0.01, 0);
    const ev = fl.update(3, 0);
    expect(ev.sink).toEqual(['n']);
    expect(ev.sinking).toEqual([]);
  });
});

describe('forge：三样机关', () => {
  it('阶段循环：按顺序走完回到 idle，一帧跨几个阶段也不漏', () => {
    const c = new PhaseCycle([{ name: 'a', sec: 1 }, { name: 'b', sec: 1 }], { idle: [2, 2], first: [0.5, 0.5] }, new Rng(1));
    expect(c.update(0.4)).toEqual([]);
    expect(c.update(0.2)).toEqual(['a']);
    expect(c.update(2.5)).toEqual(['b', 'idle']);
    expect(c.phase).toBe('idle');
  });

  it('锤子：预警 → 砸下 → 停 → 升回，砸到底那一帧报一次', () => {
    const cfg = { ...FORGE.hammer, first: [1, 1] as const, idle: [5, 5] as const };
    const h = new Hammer({ x: 0, y: 0 }, cfg, new Rng(2));
    let hits = 0;
    const seen = new Set<string>();
    let lowest = 1;
    for (let t = 0; t < 1 + cfg.warnSec + cfg.dropSec + cfg.holdSec + cfg.riseSec + 0.5; t += 1 / 60) {
      if (h.update(1 / 60)) hits++;
      seen.add(h.cycle.phase);
      lowest = Math.min(lowest, h.height);
    }
    expect(hits).toBe(1);
    expect([...seen]).toEqual(['idle', 'warn', 'drop', 'down', 'rise']);
    expect(lowest).toBe(0);
    expect(h.height).toBe(1);
  });

  it('锤子：固定位置的液压锤去掉了（2026-11-28 改成随机落的铁柱，tests/forgePillars.test.ts），三种布局都没有', () => {
    for (const k of ['A', 'B', 'C'] as const) expect(FORGE_LAYOUTS[k].hammers.length).toBe(0);
    // 老的锤子规则还在（没删），单独一台照常能走
    const h = new Hammer({ x: 0, y: 0 }, FORGE.hammer, new Rng(4));
    let hit = false;
    for (let i = 0; i < 60 * 12 && !hit; i++) hit = h.update(1 / 60);
    expect(hit).toBe(true);
  });

});

describe('锻造室：五块区域和升降地板', () => {
  const crossShape = () => new RectShape(FORGE_LAYOUTS.B.rects, FORGE_LAYOUTS.B.holes);

  it('十字形是五块区域：中厅 + 北东南西', () => {
    expect(crossShape().zones.map((z) => z.id)).toEqual(['c', 'n', 'e', 's', 'w']);
  });

  it('关掉一块：那块不能走、边界多出一段、version 变；再打开复原', () => {
    const s = crossShape();
    const v0 = s.version;
    const e0 = s.edges.length;
    expect(s.inside(0, -2500)).toBe(true);
    expect(s.setZone('n', false)).toBe(true);
    expect(s.setZone('n', false)).toBe(false);
    expect(s.inside(0, -2500)).toBe(false);
    expect(s.inside(0, -1200)).toBe(true);
    expect(s.version).toBeGreaterThan(v0);
    // 站在沉下去那块里：被夹回中厅
    const c = s.clamp(0, -2500, 20);
    expect(c.y).toBeCloseTo(-1280);
    s.setZone('n', true);
    expect(s.inside(0, -2500)).toBe(true);
    expect(s.edges.length).toBe(e0);
  });

  it('刷怪只在外墙边上；沉下去那块的外墙不刷', () => {
    const s = crossShape();
    s.setZone('n', false);
    const rng = new Rng(11);
    for (let i = 0; i < 400; i++) {
      const p = s.edgeSpawn(0, 0, rng, 60, 300);
      expect(s.inside(p.x, p.y)).toBe(true);
      // 不刷在中厅和北工段之间新出来的那条边上
      expect(Math.abs(p.y - -1240) < 5 && Math.abs(p.x) < 1100).toBe(false);
    }
  });

  it('流场跟着地形变：北工段沉下去，从西工段去东工段的路不穿过它，北工段的格子都不能走', () => {
    const s = crossShape();
    const f = new FlowField(s, 64, 24);
    f.update(2500, 0);
    const before = f.dist[f.cellOf(0, -2500)];
    expect(Number.isFinite(before)).toBe(true);
    s.setZone('n', false);
    f.update(2500, 0);
    expect(f.walk[f.cellOf(0, -2500)]).toBe(0);
    expect(Number.isFinite(f.dist[f.cellOf(0, -2500)])).toBe(false);
    expect(Number.isFinite(f.dist[f.cellOf(-2500, 0)])).toBe(true);
    s.setZone('n', true);
    f.update(2500, 0);
    expect(Number.isFinite(f.dist[f.cellOf(0, -2500)])).toBe(true);
  });

  const cfg = { ...FORGE.floor, order: ['n', 'e', 's', 'w'] };

  it('按时间轮流沉：到点开始预警 → 沉 → 升 → 回来，顺序是 order', () => {
    const fl = new SinkingFloors(['c', 'n', 'e', 's', 'w'], cfg);
    const seen: string[] = [];
    const sunk: string[] = [];
    const up: string[] = [];
    let t = 0;
    for (; t < cfg.firstAt + cfg.everySec * 3 + 20; t += 1 / 30) {
      const ev = fl.update(1 / 30, t);
      seen.push(...ev.warn);
      sunk.push(...ev.sink);
      up.push(...ev.up);
    }
    expect(seen.slice(0, 4)).toEqual(['n', 'e', 's', 'w']);
    expect(sunk.slice(0, 4)).toEqual(['n', 'e', 's', 'w']);
    expect(up.slice(0, 4)).toEqual(['n', 'e', 's', 'w']);
    expect(seen).not.toContain('c');
  });

  it('预警、沉、升的时长对得上', () => {
    const fl = new SinkingFloors(['n'], { ...cfg, order: [], firstAt: 1e9 });
    expect(fl.trigger('n')).toBe(true);
    expect(fl.trigger('n')).toBe(false);
    let t = 0;
    let sinkAt = -1;
    let upAt = -1;
    for (let i = 0; i < 30 * 20; i++) {
      t += 1 / 30;
      const ev = fl.update(1 / 30, t);
      if (ev.sink.length && sinkAt < 0) sinkAt = t;
      if (ev.up.length && upAt < 0) upAt = t;
    }
    // 预警完先慢慢沉 sinkingSec 秒，沉到底才算沉下去
    const sinking = cfg.sinkingSec ?? 0;
    expect(sinkAt).toBeCloseTo(cfg.warnSec + sinking, 1);
    expect(upAt).toBeCloseTo(cfg.warnSec + sinking + cfg.sunkSec + cfg.riseSec, 1);
  });

  it('拉杆：撞到就让它管的那块开始沉；冷却中、或那块已经在沉就不理', () => {
    const levers = [{ x: 0, y: 0, zone: 'n' }];
    const fl = new SinkingFloors(['n'], { ...cfg, order: [], firstAt: 1e9 }, levers);
    expect(fl.touchLever(200, 0, 40)).toBe(-1);
    expect(fl.touchLever(10, 0, 40)).toBe(0);
    expect(fl.phase('n')).toBe('warn');
    expect(fl.touchLever(10, 0, 40)).toBe(-1);
    // 等它沉完升回来，冷却也过了，又能拉
    for (let i = 0; i < 30 * 40; i++) fl.update(1 / 30, i / 30);
    expect(fl.phase('n')).toBe('up');
    expect(fl.touchLever(10, 0, 40)).toBe(0);
  });

  it('轮到的那块正在沉（被拉杆拉了）就顺延给下一块', () => {
    const fl = new SinkingFloors(['n', 'e'], { ...cfg, order: ['n', 'e'], firstAt: 5 });
    fl.trigger('n');
    const ev = fl.update(0.01, 5);
    expect(fl.phase('e')).toBe('warn');
    expect(ev.warn).toContain('e');
  });

  it('十字形：拉杆都在中厅、各管一个工段；会沉的工段里没有不该有的东西', () => {
    const B = FORGE_LAYOUTS.B;
    const s = crossShape();
    expect(new Set(B.levers.map((l) => l.zone))).toEqual(new Set(['n', 'e', 's', 'w']));
    for (const l of B.levers) expect(s.zoneAt(l.x, l.y)?.id).toBe('c');
    expect(B.sinkOrder).not.toContain('c');
    expect(s.zoneAt(B.start[0], B.start[1])?.id).toBe('c');
  });
});

describe('锻造室：熔炼槽和满地低雾', () => {
  it('铁水渠：从圆池旁边的四个源头往外数格子，四条主渠都通到平台边，八段支渠都接得上', () => {
    const B = FORGE_LAYOUTS.B;
    const f = troughField(B.troughs, B.troughSources, FORGE.molten.cell);
    expect(f.size).toBeGreaterThan(200);
    for (const [sx, sy] of B.troughSources) expect(f.get(`${sx / 64},${sy / 64}`)).toBe(0);
    // 从圆池往外一格格走
    expect(f.get('0,-5')).toBe(1);
    expect(f.get('0,-6')).toBe(2);
    // 四条主渠的尽头（平台边上那一格）、八段支渠的尽头都有距离
    for (const k of ['0,-51', '54,0', '-54,0', '0,51', '-9,-35', '9,-44', '35,-6', '47,-6', '-35,-6', '-47,-6', '9,38', '-9,47']) expect(f.has(k), k).toBe(true);
    // 所有渠都在场地里、不压在圆池里
    const s = new RectShape(B.rects, B.holes);
    for (const k of f.keys()) {
      const [ix, iy] = k.split(',').map(Number);
      expect(s.inside(ix * 64, iy * 64), `渠 ${k} 出了场地`).toBe(true);
      expect(Math.hypot(ix * 64, iy * 64), `渠 ${k} 压在圆池里`).toBeGreaterThan(B.pool!.r);
    }
  });

  it('熔炼槽不压在铁砧、拉杆上', () => {
    const B = FORGE_LAYOUTS.B;
    const f = troughField(B.troughs, B.troughSources, 64);
    for (const k of f.keys()) {
      const [ix, iy] = k.split(',').map(Number);
      const x = ix * 64;
      const y = iy * 64;
      for (const h of B.hammers) expect(Math.hypot(h.x - x, h.y - y), `槽 ${k} 压在锤下`).toBeGreaterThan(FORGE.hammer.radius);
      for (const l of B.levers) expect(Math.hypot(l.x - x, l.y - y)).toBeGreaterThan(100);
    }
  });

});

describe('锻造室：机械敌人的动法', () => {
  it('滚轮的惯性：慢慢追上目标速度，转向不是瞬间的', () => {
    let v = { vx: 150, vy: 0 };
    v = inertia(v.vx, v.vy, -1, 0, 150, FORGE_ENEMY_MOVES.roller.accel, 0.1);
    expect(v.vx).toBeGreaterThan(0); // 掉头 0.1 秒后还在往原方向滑
    for (let i = 0; i < 30; i++) v = inertia(v.vx, v.vy, -1, 0, 150, FORGE_ENEMY_MOVES.roller.accel, 0.1);
    expect(v.vx).toBeLessThan(-140);
  });

  it('焊工：贴近 → 焊枪亮 → 喷火（只报一次）→ 缓一下 → 再走', () => {
    const c = FORGE_ENEMY_MOVES.welder;
    let s: { state: WelderState; t: number; flare: boolean } = { state: 'walk', t: 0, flare: false };
    s = welderStep(s.state, s.t, 300, 1 / 60, c);
    expect(s.state).toBe('walk');
    s = welderStep(s.state, s.t, 50, 1 / 60, c);
    expect(s.state).toBe('aim');
    let flares = 0;
    const seen = new Set<string>();
    // 一轮 = 焊枪亮 + 喷 + 缓；只跑一轮那么久（再久就开始第二轮了）
    const n = Math.floor((c.aimSec + c.fireSec + c.recoverSec) * 60);
    for (let i = 0; i < n; i++) {
      s = welderStep(s.state, s.t, 50, 1 / 60, c);
      if (s.flare) flares++;
      seen.add(s.state);
    }
    expect(flares).toBe(1);
    expect([...seen]).toEqual(expect.arrayContaining(['fire', 'recover']));
  });

  it('焊枪的火：前面一小股扇形', () => {
    expect(inTorch(0, 0, 0, 60, 0, 78, 22 * Math.PI / 180)).toBe(true);
    expect(inTorch(0, 0, 0, 60, 40, 78, 22 * Math.PI / 180)).toBe(false);
    expect(inTorch(0, 0, 0, -30, 0, 78, 22 * Math.PI / 180)).toBe(false);
    expect(inTorch(0, 0, 0, 100, 0, 78, 22 * Math.PI / 180)).toBe(false);
  });

  it('锅炉：靠近开始升压，fuseSec 后炸一次；骑士跑开也照样炸', () => {
    const c = FORGE_ENEMY_MOVES.bomb;
    let s: { state: BombState; t: number; boom: boolean } = { state: 'walk', t: 0, boom: false };
    s = bombStep(s.state, s.t, 100, 1 / 60, c);
    expect(s.state).toBe('fuse');
    let booms = 0;
    for (let i = 0; i < 120; i++) {
      s = bombStep(s.state, s.t, 900, 1 / 60, c);
      if (s.boom) booms++;
    }
    expect(booms).toBe(1);
  });

  it('无人机：最多抓 maxCarry 颗，打下来掉 1.5 倍', () => {
    const c = FORGE_ENEMY_MOVES.drone;
    expect(canGrab(c.maxCarry - 1, c.maxCarry)).toBe(true);
    expect(canGrab(c.maxCarry, c.maxCarry)).toBe(false);
    expect(dropBack(4, c.dropMul)).toBe(6);
    expect(dropBack(0, c.dropMul)).toBe(0);
  });

  it('第二关的刷怪表只刷这六种机器；第一关的表里没有它们', () => {
    const t0 = MAP.difficulty[1].timeOffset;
    const d = new SpawnDirector(t0, FORGE_ENEMIES);
    const rng = new Rng(3);
    const seen = new Set<string>();
    for (let i = 0; i < 600 * 10; i++) for (const o of d.update(t0 + i / 10, 0.1, 0, rng)) seen.add(o.id);
    expect(seen).toEqual(new Set(['cog_roller', 'welder', 'hook_drone', 'ram_cart', 'boiler_bomb', 'slag_mortar']));
    for (const id of Object.keys(FORGE_ENEMIES)) expect(Object.keys(ENEMIES)).not.toContain(id);
    // 不给表 = 第一关那批（第一关不受影响）
    const d1 = new SpawnDirector(0);
    expect(d1.available(600)).toContain('cog_rat');
    expect(d1.available(600)).not.toContain('welder');
  });

  it('出场时间：这一关开打就有滚轮，焊工晚 30 秒', () => {
    const t0 = MAP.difficulty[1].timeOffset;
    const d = new SpawnDirector(t0, FORGE_ENEMIES);
    expect(d.available(t0 + 1)).toEqual(['cog_roller']);
    expect(d.available(t0 + 31)).toEqual(['cog_roller', 'welder']);
  });

  it('关卡选择：第二关列的是这六种，按出场先后', () => {
    // 普通模式出怪顺序压进两分钟（MAP.timelineSec），六种都在 BOSS 前出场
    const list = levelEnemies(MAP.difficulty[1].timeOffset, MAP.timelineSec, FORGE_ENEMIES);
    expect(list).toEqual(['cog_roller', 'welder', 'hook_drone', 'ram_cart', 'boiler_bomb', 'slag_mortar']);
    expect(levelEnemies(0, MAP.timelineSec, ENEMIES)).not.toContain('welder');
  });
});

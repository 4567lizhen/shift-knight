import { describe, expect, it } from 'vitest';
import { CircleShape, RectShape, lastInside } from '../src/rules/arenaShape';
import { FlowField, needsFlowField } from '../src/rules/flowField';
import { Hammer, PhaseCycle, SteamVent, beltPush, steamCover } from '../src/rules/forge';
import { Rng } from '../src/rules/rng';
import { FORGE, FORGE_LAYOUTS } from '../src/data/forge';
import { ARENA } from '../src/data/balance';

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
      for (const v of lay.steam) expect(s.inside(v.x, v.y), `${key} 蒸汽`).toBe(true);
      for (const b of lay.belts) {
        expect(s.inside(b.x0, b.y0) && s.inside(b.x1, b.y1), `${key} 传送带`).toBe(true);
      }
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

  it('三个布局都连通：每个能走的格子都走得到骑士', () => {
    for (const lay of Object.values(FORGE_LAYOUTS)) {
      const f = new FlowField(new RectShape(lay.rects, lay.holes), FORGE.flow.cell, FORGE.flow.clearance);
      f.update(lay.start[0], lay.start[1]);
      for (let i = 0; i < f.walk.length; i++) if (f.walk[i]) expect(Number.isFinite(f.dist[i])).toBe(true);
    }
  });
});

describe('forge：三样机关', () => {
  it('传送带：只带站在上面的，方向对', () => {
    const belts = [{ x0: 0, y0: 0, x1: 100, y1: 20, dir: 'E' as const }];
    expect(beltPush(belts, 50, 10, 120)).toEqual({ vx: 120, vy: 0 });
    expect(beltPush(belts, 50, 40, 120)).toEqual({ vx: 0, vy: 0 });
    expect(beltPush([{ ...belts[0], dir: 'N' }], 50, 10, 120)).toEqual({ vx: 0, vy: -120 });
  });

  it('传送带速度在 1 档和 2 档之间：1 档逆着走几乎走不动、但不会倒退', () => {
    expect(FORGE.belt.speed).toBeGreaterThan(100);
    expect(FORGE.belt.speed).toBeLessThan(150);
  });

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

  it('锤子：开局各台错开，不会全场一起砸', () => {
    const rng = new Rng(4);
    const hs = FORGE_LAYOUTS.A.hammers.map((d) => new Hammer(d, FORGE.hammer, rng));
    const firstHit: number[] = [];
    for (let i = 0; i < 60 * 12; i++) hs.forEach((h, k) => { if (h.update(1 / 60) && firstHit[k] === undefined) firstHit[k] = i; });
    expect(new Set(firstHit).size).toBeGreaterThan(3);
  });

  it('蒸汽：嘶嘶 → 喷 → 满 → 散，满的时候中间全挡、圈外不挡', () => {
    const cfg = { ...FORGE.steam, first: [0, 0] as const };
    const v = new SteamVent({ x: 0, y: 0 }, cfg, new Rng(5));
    v.update(cfg.hissSec + cfg.burstSec + 0.5);
    expect(v.cycle.phase).toBe('linger');
    expect(steamCover(v, 0, 0)).toBe(1);
    expect(steamCover(v, cfg.radius + 5, 0)).toBe(0);
    expect(steamCover(v, cfg.radius * 0.9, 0)).toBeGreaterThan(0);
    expect(steamCover(v, cfg.radius * 0.9, 0)).toBeLessThan(1);
    v.update(cfg.lingerSec + cfg.fadeSec);
    expect(v.cloud.a).toBe(0);
  });
});

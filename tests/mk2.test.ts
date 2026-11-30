import { describe, expect, it } from 'vitest';
import {
  RamTracker, beamAngles, beamHits, beamShape, detourAroundCircle, fanAngles, inSector, missileDrops, missileDropsNear, pickCore, pickCrawler, pickWalker, platesLeft,
  pushOutOfCircle, segDist, turnToward,
} from '../src/rules/mk2';
import { SinkingFloors } from '../src/rules/forgeFloor';
import { Rng } from '../src/rules/rng';
import { MK2 } from '../src/data/mk2';

describe('MK II：命中判定', () => {
  it('点到线段的距离', () => {
    expect(segDist(0, 0, 10, 0, 5, 3)).toBeCloseTo(3);
    expect(segDist(0, 0, 10, 0, -4, 3)).toBeCloseTo(5);
  });

  it('激光：只打到射出去那一边、宽度以内的', () => {
    expect(beamHits(0, 0, 0, 500, 16, 300, 10, 10)).toBe(true);
    expect(beamHits(0, 0, 0, 500, 16, 300, 40, 10)).toBe(false);
    expect(beamHits(0, 0, 0, 500, 16, -100, 0, 10)).toBe(false);
    expect(beamHits(0, 0, 0, 500, 16, 700, 0, 10)).toBe(false);
  });

  it('激光角度均匀分开；扇形子弹以中线对称', () => {
    const a = beamAngles(4, 0);
    expect(a[1] - a[0]).toBeCloseTo(Math.PI / 2);
    const f = fanAngles(7, 1, 0.6);
    expect(f[0]).toBeCloseTo(0.7);
    expect(f[6]).toBeCloseTo(1.3);
    expect(f[3]).toBeCloseTo(1);
  });

  it('锤扫的扇形', () => {
    expect(inSector(0, 0, 0, Math.PI / 3, 220, 150, 0)).toBe(true);
    expect(inSector(0, 0, 0, Math.PI / 3, 220, -150, 0)).toBe(false);
    expect(inSector(0, 0, 0, Math.PI / 3, 220, 300, 0)).toBe(false);
  });

  it('转身慢：一次最多转 step', () => {
    expect(turnToward(0, Math.PI, 0.1)).toBeCloseTo(0.1);
    expect(turnToward(3, -3, 0.1)).toBeCloseTo(3.1);
  });
});

describe('MK II：护甲、撞墙、导弹', () => {
  it('护甲片按剩的血算', () => {
    const P = MK2.p2;
    const total = P.plates * P.plateHp;
    expect(platesLeft(total, P.plateHp, P.plates)).toBe(4);
    expect(platesLeft(total - 1, P.plateHp, P.plates)).toBe(4);
    expect(platesLeft(total - P.plateHp, P.plateHp, P.plates)).toBe(3);
    expect(platesLeft(1, P.plateHp, P.plates)).toBe(1);
    expect(platesLeft(0, P.plateHp, P.plates)).toBe(0);
  });

  it('同一个工段撞两次才塌，只报一次', () => {
    const r = new RamTracker(2);
    expect(r.hit('e')).toBe(false);
    expect(r.hit('n')).toBe(false);
    expect(r.hit('e')).toBe(true);
    expect(r.hit('e')).toBe(false);
  });

  it('导弹落点都在工段里、按时间排好', () => {
    const rect = { x0: 1300, y0: -1000, x1: 3500, y1: 1000 };
    const d = missileDrops(rect, 16, 1, new Rng(1));
    expect(d).toHaveLength(16);
    for (const p of d) {
      expect(p.x).toBeGreaterThan(rect.x0);
      expect(p.x).toBeLessThan(rect.x1);
      expect(p.y).toBeGreaterThan(rect.y0);
      expect(p.y).toBeLessThan(rect.y1);
    }
    for (let i = 1; i < d.length; i++) expect(d[i].t).toBeGreaterThanOrEqual(d[i - 1].t);
    // 铺得开：左右两半都有
    expect(d.some((p) => p.x < 2400)).toBe(true);
    expect(d.some((p) => p.x > 2400)).toBe(true);
  });
});

describe('MK II：整舱导弹落在骑士附近', () => {
  const rect = { x0: 600, y0: 3100, x1: 2800, y1: 5100 };
  const area = { halfW: 1000, halfH: 650, aimed: 2, jitter: 40 };

  it('一发不少，都在骑士周围那块里、也都在工段里，按时间排好；前几发对准骑士', () => {
    const kx = 2000;
    const ky = 4300;
    const d = missileDropsNear(rect, kx, ky, 24, 1, new Rng(3), area);
    expect(d).toHaveLength(24);
    for (const p of d) {
      expect(p.x).toBeGreaterThanOrEqual(rect.x0 + 60);
      expect(p.x).toBeLessThanOrEqual(rect.x1 - 60);
      expect(p.y).toBeGreaterThanOrEqual(rect.y0 + 60);
      expect(p.y).toBeLessThanOrEqual(rect.y1 - 60);
      expect(Math.abs(p.x - kx)).toBeLessThanOrEqual(area.halfW * 2);
      expect(Math.abs(p.y - ky)).toBeLessThanOrEqual(area.halfH * 2);
      expect(p.t).toBeGreaterThanOrEqual(0);
      expect(p.t).toBeLessThanOrEqual(1);
    }
    for (let i = 1; i < d.length; i++) expect(d[i].t).toBeGreaterThanOrEqual(d[i - 1].t);
    expect(d.filter((p) => Math.hypot(p.x - kx, p.y - ky) <= area.jitter * Math.SQRT2).length).toBeGreaterThanOrEqual(area.aimed);
  });

  it('骑士贴着工段边：那块整个挪进工段，不压扁、不落到工段外', () => {
    const d = missileDropsNear(rect, rect.x0 + 20, rect.y1 - 20, 24, 1, new Rng(5), area);
    const xs = d.map((p) => p.x);
    const ys = d.map((p) => p.y);
    expect(Math.min(...xs)).toBeGreaterThanOrEqual(rect.x0 + 60);
    expect(Math.max(...ys)).toBeLessThanOrEqual(rect.y1 - 60);
    // 照样铺开一大片（不是全挤在角上）
    expect(Math.max(...xs) - Math.min(...xs)).toBeGreaterThan(area.halfW);
    expect(Math.max(...ys) - Math.min(...ys)).toBeGreaterThan(area.halfH);
  });

  it('一屏（1280×720，骑士在正中）里有空当能躲：落点圈盖不满', () => {
    const r = 120 + 22;
    let covered = 0;
    let n = 0;
    for (let seed = 1; seed <= 10; seed++) {
      const d = missileDropsNear(rect, 1700, 4100, 24, 1, new Rng(seed), area);
      for (let x = 1700 - 640; x < 1700 + 640; x += 16) {
        for (let y = 4100 - 360; y < 4100 + 360; y += 16) {
          n++;
          if (d.some((p) => Math.hypot(p.x - x, p.y - y) < r)) covered++;
        }
      }
    }
    expect(covered / n).toBeGreaterThan(0.4);
    expect(covered / n).toBeLessThan(0.75);
  });
});

describe('MK II：激光伸出去、变粗、收细', () => {
  const C = { extendSec: 0.12, widenSec: 0.1, endSec: 0.15, thin: 4, full: 8 };
  it('开火那一刻从出口开始伸，extendSec 伸到头；先细后满宽', () => {
    expect(beamShape(0, 5, C)).toEqual({ ext: 0, cells: 4 });
    expect(beamShape(0.06, 5, C).ext).toBeCloseTo(0.5);
    expect(beamShape(0.05, 5, C).cells).toBe(4);
    expect(beamShape(0.2, 5, C)).toEqual({ ext: 1, cells: 8 });
  });
  it('最后 endSec 一档档变细（偶数格、最细 2 格），时间到了就没了', () => {
    let last = 8;
    for (let left = 0.15; left > 0.001; left -= 0.01) {
      const c = beamShape(3, left, C).cells;
      expect(c % 2).toBe(0);
      expect(c).toBeGreaterThanOrEqual(2);
      expect(c).toBeLessThanOrEqual(last);
      last = c;
    }
    expect(last).toBe(2);
    expect(beamShape(3, 0, C).cells).toBe(0);
  });
});

describe('MK II：挑招', () => {
  const cfg = { stompRange: 300, sweepRange: 240, gunMin: 500 };
  const ready = { missiles: 0, stomp: 0, sweep: 0, gun: 0 };

  it('骑士进了工段就整舱导弹；在中厅不用', () => {
    expect(pickWalker(800, true, ready, cfg)).toBe('missiles');
    expect(pickWalker(800, false, ready, cfg)).toBe('gun');
  });

  it('近了踩、再近一点也可以扫；都在冷却就走', () => {
    expect(pickWalker(200, false, ready, cfg)).toBe('stomp');
    expect(pickWalker(200, false, { ...ready, stomp: 1 }, cfg)).toBe('sweep');
    expect(pickWalker(200, false, { missiles: 1, stomp: 1, sweep: 1, gun: 1 }, cfg)).toBe('walk');
  });

  it('第二阶段冲刺优先；第三阶段三招轮着来', () => {
    expect(pickCrawler({ dash: 0, rocket: 0, fan: 0 })).toBe('dash');
    expect(pickCrawler({ dash: 1, rocket: 0, fan: 0 })).toBe('rocket');
    expect(pickCrawler({ dash: 1, rocket: 1, fan: 1 })).toBe('crawl');
    expect([0, 1, 2, 3].map(pickCore)).toEqual(['spin', 'burst', 'pulse', 'spin']);
  });
});

describe('BOSS 战的地板', () => {
  const cfg = { warnSec: 3, sunkSec: 8, riseSec: 2, firstAt: 1, everySec: 5, order: ['n', 'e'], leverCooldownSec: 20 };

  it('关掉定时和拉杆以后，地板不会自己沉、拉杆不管用', () => {
    const f = new SinkingFloors(['c', 'n', 'e'], cfg, [{ x: 0, y: 0, zone: 'n' }]);
    f.auto = false;
    f.leversOn = false;
    for (let t = 0; t < 30; t += 0.5) f.update(0.5, t);
    expect(f.phase('n')).toBe('up');
    expect(f.touchLever(0, 0, 10)).toBe(-1);
  });

  it('永久塌：预警 → 沉下去 → 不再升', () => {
    const f = new SinkingFloors(['c', 'n', 'e'], cfg);
    f.auto = false;
    expect(f.collapse('e')).toBe(true);
    expect(f.collapse('e')).toBe(false);
    let sunk = 0;
    for (let i = 0; i < 100; i++) sunk += f.update(0.5, i).sink.length;
    expect(sunk).toBe(1);
    expect(f.phase('e')).toBe('sunk');
    expect(f.collapsing('e')).toBe(true);
  });

  it('正在升的工段被撞塌：直接退回沉着', () => {
    const f = new SinkingFloors(['n'], cfg);
    f.trigger('n');
    f.update(3.1, 0);
    f.update(8, 0);
    expect(f.phase('n')).toBe('rise');
    f.collapse('n');
    f.update(10, 0);
    expect(f.phase('n')).toBe('sunk');
  });
});

describe('MK II：绕开中厅的圆池', () => {
  it('进了圆就沿着圆心到它的连线推回圆边，圆外不动', () => {
    expect(pushOutOfCircle(150, 0, 0, 0, 100)).toEqual({ x: 150, y: 0, pushed: false });
    const o = pushOutOfCircle(30, 40, 0, 0, 100);
    expect(o.pushed).toBe(true);
    expect(o.x).toBeCloseTo(60);
    expect(o.y).toBeCloseTo(80);
    expect(pushOutOfCircle(0, 0, 0, 0, 100)).toEqual({ x: 0, y: 100, pushed: true });
  });

  it('直线碰不到圆就直接去目标；碰到了先去圆边外一点，正对圆心往左手边绕', () => {
    expect(detourAroundCircle(-300, 200, 300, 200, 0, 0, 100)).toEqual({ x: 300, y: 200 });
    const w = detourAroundCircle(-300, 0, 300, 0, 0, 0, 100);
    expect(w.x).toBeCloseTo(0);
    expect(w.y).toBeCloseTo(-115);
    const v = detourAroundCircle(-300, 50, 300, 50, 0, 0, 100);
    expect(v.x).toBeCloseTo(0);
    expect(v.y).toBeCloseTo(115);
  });

  it('一步步照着绕：从圆的一边走到正对面，一路都不进圆、最后走到', () => {
    let x = -400;
    let y = 0;
    const tx = 400;
    const ty = 0;
    let minD = Infinity;
    for (let i = 0; i < 2000 && Math.hypot(tx - x, ty - y) > 5; i++) {
      const w = detourAroundCircle(x, y, tx, ty, 0, 0, 100);
      const a = Math.atan2(w.y - y, w.x - x);
      x += Math.cos(a) * 4;
      y += Math.sin(a) * 4;
      const o = pushOutOfCircle(x, y, 0, 0, 100);
      x = o.x;
      y = o.y;
      minD = Math.min(minD, Math.hypot(x, y));
    }
    expect(Math.hypot(tx - x, ty - y)).toBeLessThan(6);
    expect(minD).toBeGreaterThanOrEqual(100 - 1e-6);
  });
});

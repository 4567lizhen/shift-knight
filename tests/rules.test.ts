import { describe, expect, it } from 'vitest';
import { ACID, ARENA, ENEMIES, GEARS, HEAT, SPAWN } from '../src/data/balance';
import { clampToCircle, edgeSpawnPoint, gateSpawnPoint, makeGates, pickGate } from '../src/rules/arena';
import { Hitstop, PunchCam, SlowMo, TraumaShake, massKillTier, smoothNoise } from '../src/rules/feel';
import { FEEL } from '../src/data/feel';
import { scatterRuns, spinPaletteSize, spinRuns } from '../src/rules/spinRaster';
import { Drivetrain } from '../src/rules/drivetrain';
import { ShiftInput } from '../src/rules/shiftInput';
import { baseStats, type PlayerStats } from '../src/rules/stats';
import { facingSector, inSector, steer, wrapAngle, DEG } from '../src/rules/geometry';
import { Progression, Combo, comboTier, comboHeat } from '../src/rules/progression';
import { NoiseFire } from '../src/rules/noiseFire';
import { attackIntervalMul, capToView, chainNext, inChainZone, recallAt, zeroRange, zeroShotsDue } from '../src/rules/mods';
import { buildRunMap } from '../src/rules/runMap';
import { picksForLevel } from '../src/rules/upgrades';
import { UpgradeBook, upgradePool } from '../src/rules/upgrades';
import { BOILER } from '../src/rules/backpack/boiler';

/** 锅炉背包（背包一号）一局能拿的升级 */
const UPGRADES = upgradePool(BOILER);
import { Rng } from '../src/rules/rng';
import { TurnTracker } from '../src/rules/turning';
import { slashFrameAt, slashRuns, slashTotalFrames, type SlashLook, type SlashSpec } from '../src/rules/slashRaster';
import { Breakable, type BreakableSpec } from '../src/rules/breakables';
import { corpseAlpha, greyPixel, greyStep, launchAt, launchFor, pickVariant, ringArrival, shoveAt, shoveFor, slideAt, staggerDelay, variantId } from '../src/rules/deaths';
import { CAST_TONE, castFrom, craterGlowRuns, craterRuns, dustRuns, groundingRuns } from '../src/rules/groundMarks';
import { clipRuns } from '../src/rules/pixelNoise';
import { DARK_TONE, blastRuns, emberPoints, emberRuns, frameAt, groundFireRuns, ringRuns, scorchRuns, totalHold, type BlastLook, type RingLook } from '../src/rules/burstRaster';
import { CogTicker, Morph, arcFrame, chargeHeight, digitFrame, gearBars, heatLevel, litSegments } from '../src/rules/gauge';
import { PixelFire, fireTone } from '../src/rules/pixelFire';
import { SkateTrail, type TrailLook } from '../src/rules/skateTrail';
import { SpatialGrid } from '../src/rules/spatialGrid';
import { SpawnDirector } from '../src/rules/spawn';
import { Corrosion, acidAt, acidSpans, inAcid, layoutAcid, maskAt, maskInset, maskSpans, type AcidLayout, type AlphaMask } from '../src/rules/acid';

function run(dt: Drivetrain, seconds: number, step = 1 / 60) {
  const events = [];
  for (let t = 0; t < seconds; t += step) events.push(...dt.update(step));
  return events;
}

describe('ShiftInput：还没到升档时长的按下算「待定的降档」', () => {
  it('按下 → 待定；到了升档时长 → 不再待定；松手 → 不再待定', () => {
    const s = new ShiftInput(() => 0.25);
    expect(s.pendingTap).toBe(false);
    s.press(0);
    expect(s.pendingTap).toBe(true);
    s.update(0.1);
    expect(s.pendingTap).toBe(true);
    s.update(0.3); // 到时长，升档
    expect(s.pendingTap).toBe(false);
    s.release(0.4);
    s.press(1);
    expect(s.release(1.1)).toBe('down');
    expect(s.pendingTap).toBe(false);
  });
});

describe('ShiftInput：长按升档、短按降档', () => {
  const si = () => new ShiftInput(() => 0.25);

  it('短按松手 = 降档', () => {
    const s = si();
    s.press(0);
    expect(s.update(0.1)).toBeNull();
    expect(s.release(0.15)).toBe('down');
  });

  it('按住到阈值立刻升档，不等松手；松手不再触发降档', () => {
    const s = si();
    s.press(0);
    expect(s.update(0.24)).toBeNull();
    expect(s.update(0.25)).toBe('up');
    expect(s.update(1.0)).toBeNull(); // 一次按住只升一档
    expect(s.release(1.2)).toBeNull();
  });

  it('系统连发的重复按下不会重置计时', () => {
    const s = si();
    s.press(0);
    s.press(0.2);
    expect(s.update(0.26)).toBe('up');
  });

  it('cancel 后松手什么都不做', () => {
    const s = si();
    s.press(0);
    s.cancel();
    expect(s.release(0.05)).toBeNull();
  });
});

describe('Drivetrain：热量只看档位', () => {
  const make = (patch: Partial<PlayerStats> = {}) => {
    const stats = { ...baseStats(), ...patch };
    return new Drivetrain(() => stats);
  };

  it('1 档散热，热量不低于 0', () => {
    const d = make();
    run(d, 2);
    expect(d.heat).toBe(0);
  });

  it('按档位每秒升温；2 档不升不降', () => {
    const d = make();
    d.shiftUp(); // 2 档
    d.heat = 40;
    run(d, 2);
    expect(GEARS[1].heatPerSec).toBe(0);
    expect(d.heat).toBeCloseTo(40, 5);
    d.shiftUp(); // 3 档
    run(d, 2);
    expect(d.heat).toBeCloseTo(40 + GEARS[2].heatPerSec * 2, 0);
  });

  it('基础最高 4 档，升到顶后再升失败', () => {
    const d = make();
    expect(d.shiftUp() && d.shiftUp() && d.shiftUp()).toBe(true);
    expect(d.gear).toBe(4);
    expect(d.shiftUp()).toBe(false);
  });

  it('解锁 5 档后可以升到 5', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 4; i++) d.shiftUp();
    expect(d.gear).toBe(5);
  });

  it('过热：报出过热时的档位，强制 1 档并锁档，降到 0 才解锁', () => {
    const d = make();
    d.shiftUp(); d.shiftUp(); d.shiftUp(); // 4 档，+20/s
    const events = run(d, HEAT.max / GEARS[3].heatPerSec + 0.1);
    const over = events.find((e) => e.type === 'overheat');
    expect(over).toEqual({ type: 'overheat', gear: 4 });
    expect(d.gear).toBe(1);
    expect(d.locked).toBe(true);
    expect(d.shiftUp()).toBe(false);
    expect(d.shiftDown()).toBe(false);
    const after = run(d, HEAT.max / HEAT.lockedCoolPerSec + 0.2);
    expect(after.some((e) => e.type === 'unlocked')).toBe(true);
    expect(d.locked).toBe(false);
    expect(d.shiftUp()).toBe(true);
  });

  it('散热器升级让升温变慢、锁档变短', () => {
    const slow = make({ heatMul: 0.8 });
    slow.shiftUp();
    slow.shiftUp(); // 3 档（2 档不升温，看不出倍率）
    run(slow, 2);
    expect(slow.heat).toBeCloseTo(GEARS[2].heatPerSec * 0.8 * 2, 0);
  });

  it('降档保护：手动降档后 1 秒内不会过热，过了 1 秒照常过热', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 4; i++) d.shiftUp();
    d.heat = 99;
    expect(d.shiftDown()).toBe(true); // 4 档，还在升温
    expect(d.protected).toBe(true);
    const during = run(d, HEAT.downshiftGraceSec - 0.1);
    expect(during.some((e) => e.type === 'overheat')).toBe(false);
    expect(d.locked).toBe(false);
    expect(d.heat).toBeLessThan(HEAT.max);
    const after = run(d, 0.3);
    expect(after.find((e) => e.type === 'overheat')).toEqual({ type: 'overheat', gear: 4 });
  });

  it('降档保护：从 5 档一路点到 1 档，路上不炸，到了 1 档开始散热', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 4; i++) d.shiftUp();
    d.heat = 99.5;
    const events: { type: string }[] = [];
    for (let i = 0; i < 4; i++) {
      expect(d.shiftDown()).toBe(true);
      events.push(...run(d, 0.3)); // 两次点击之间 0.3 秒
    }
    expect(d.gear).toBe(1);
    expect(events.some((e) => e.type === 'overheat')).toBe(false);
    const before = d.heat;
    run(d, 1);
    expect(d.heat).toBeLessThan(before);
  });

  it('降档保护：Shift 按下、还没松手的那一下也不会炸；按住到升档时长就不算了', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 4; i++) d.shiftUp();
    d.heat = 99.9;
    // 正在按（还没松手）：不炸
    expect(d.update(0.1, true).some((e) => e.type === 'overheat')).toBe(false);
    expect(d.locked).toBe(false);
    // 没在按：照常炸
    expect(d.update(0.1, false).some((e) => e.type === 'overheat')).toBe(true);
  });

  it('降档保护：降了又升，保护立刻取消', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 4; i++) d.shiftUp();
    d.heat = 99;
    d.shiftDown();
    run(d, 0.2);
    expect(d.shiftUp()).toBe(true);
    expect(d.protected).toBe(false);
    const events = run(d, 0.2);
    expect(events.find((e) => e.type === 'overheat')).toEqual({ type: 'overheat', gear: 5 });
  });

  it('导弹冲刺：没到过热提醒不能发射；发射时顺手升一档；冲的时候不会自己过热，引爆等于一次过热', () => {
    const d = make({ maxGear: 5 });
    for (let i = 0; i < 3; i++) d.shiftUp(); // 4 档
    d.heat = HEAT.warnAt - 1;
    expect(d.launch()).toBe(false);
    d.heat = HEAT.warnAt + 5;
    expect(d.launch()).toBe(true);
    expect(d.gear).toBe(5);
    expect(d.missile).toBe(true);
    // 冲刺中：换不了档，也不会自己炸
    expect(d.shiftUp()).toBe(false);
    expect(d.shiftDown()).toBe(false);
    expect(run(d, 2).some((e) => e.type === 'overheat')).toBe(false);
    expect(d.locked).toBe(false);
    expect(d.detonate()).toEqual({ type: 'overheat', gear: 5 });
    expect(d.gear).toBe(1);
    expect(d.locked).toBe(true);
    expect(d.missile).toBe(false);
    expect(d.launch()).toBe(false);
  });

  it('导弹冲刺：最高档升不上去也能发射', () => {
    const d = make();
    for (let i = 0; i < 3; i++) d.shiftUp(); // 4 档是基础最高档
    d.heat = HEAT.warnAt;
    expect(d.launch()).toBe(true);
    expect(d.gear).toBe(4);
  });

  it('85% 热量时发出警报，过热后关掉警报', () => {
    const d = make();
    d.shiftUp(); d.shiftUp(); d.shiftUp();
    // 挂 4 档跑到过热再多一点（时长按数据算，升温速度改了也不用改测试）
    const events = run(d, HEAT.max / GEARS[3].heatPerSec + 1);
    const warns = events.filter((e) => e.type === 'warn');
    expect(warns[0]).toEqual({ type: 'warn', on: true });
    expect(warns[warns.length - 1]).toEqual({ type: 'warn', on: false });
  });
});

describe('geometry', () => {
  it('wrapAngle 折到 [-π, π)', () => {
    expect(Math.abs(wrapAngle(3 * Math.PI))).toBeCloseTo(Math.PI);
    expect(wrapAngle(2.5 * Math.PI)).toBeCloseTo(Math.PI / 2);
    expect(wrapAngle(-Math.PI / 2)).toBeCloseTo(-Math.PI / 2);
  });

  it('steer 不超过最大转向速度，走近路', () => {
    const h = steer(0, Math.PI / 2, 90 * DEG, 0.5);
    expect(h).toBeCloseTo(45 * DEG);
    const back = steer(170 * DEG, -170 * DEG, 90 * DEG, 0.1); // 跨越 ±180 走 20° 的近路
    expect(back).toBeCloseTo(179 * DEG, 3);
  });

  it('inSector：扇形内外', () => {
    expect(inSector(50, 0, 0, 0, 0, 0, 100, 45 * DEG)).toBe(true);
    expect(inSector(0, 50, 0, 0, 0, 0, 100, 45 * DEG)).toBe(false);
    expect(inSector(150, 0, 0, 0, 0, 0, 100, 45 * DEG)).toBe(false);
    expect(inSector(105, 0, 10, 0, 0, 0, 100, 45 * DEG)).toBe(true); // 目标半径算进去
  });
});

describe('Progression / Combo', () => {
  it('能量满了升级，溢出的保留，一次可以连升', () => {
    const p = new Progression();
    expect(p.add(p.needed() - 1)).toBe(0);
    expect(p.add(1)).toBe(1);
    expect(p.level).toBe(2);
    expect(p.add(p.needed(2) + p.needed(3))).toBe(2);
    expect(p.level).toBe(4);
  });

  it('每一级要的能量都比上一级多，而且多出来的越来越多', () => {
    const p = new Progression();
    let prevGap = 0;
    for (let l = 2; l < 30; l++) {
      const gap = p.needed(l) - p.needed(l - 1);
      expect(gap).toBeGreaterThan(0);
      expect(gap).toBeGreaterThanOrEqual(prevGap);
      prevGap = gap;
    }
  });

  it('连击窗口内累加，到里程碑报数，断了归零', () => {
    const c = new Combo(2.5);
    let hit: number | null = null;
    for (let i = 0; i < 10; i++) hit = c.kill();
    expect(hit).toBe(10);
    c.update(3);
    expect(c.count).toBe(0);
  });
});

describe('UpgradeBook', () => {
  it('三选一不重复，满级的不再出现', () => {
    const book = new UpgradeBook(UPGRADES);
    const stats = baseStats();
    const rng = new Rng(1);
    book.take('gearbox', stats);
    // 变速箱第 1 级就解锁五档（2026-11-27）
    expect(stats.maxGear).toBe(5);
    for (let i = 0; i < 2; i++) book.take('gearbox', stats);
    expect(stats.graceMul).toBe(2);
    for (let i = 0; i < 50; i++) {
      const picks = book.roll(rng);
      expect(new Set(picks.map((p) => p.id)).size).toBe(picks.length);
      expect(picks.some((p) => p.id === 'gearbox')).toBe(false);
    }
  });

  it('每 3 级先选普通的、再额外选一次机械改造；哪一类满了就不出那一类', () => {
    expect(picksForLevel(1, 3, true, true)).toEqual(['base']);
    expect(picksForLevel(3, 3, true, true)).toEqual(['base', 'mod']);
    expect(picksForLevel(6, 3, true, true)).toEqual(['base', 'mod']);
    expect(picksForLevel(6, 3, true, false)).toEqual(['base']);
    expect(picksForLevel(6, 3, false, true)).toEqual(['mod']);
    expect(picksForLevel(4, 3, false, true)).toEqual([]);
  });

  it('全部满级后没有选项', () => {
    const book = new UpgradeBook(UPGRADES);
    const stats = baseStats();
    for (const u of UPGRADES) for (let i = 0; i < u.levels.length; i++) book.take(u.id, stats);
    expect(book.roll(new Rng(2))).toEqual([]);
  });
});

describe('SpatialGrid', () => {
  it('nearest 找到真正最近的，和暴力结果一致', () => {
    const rng = new Rng(7);
    const grid = new SpatialGrid<{ x: number; y: number; r: number }>(2000, 2000, 128);
    const items = Array.from({ length: 400 }, () => ({ x: rng.range(0, 2000), y: rng.range(0, 2000), r: rng.range(8, 40) }));
    items.forEach((it) => grid.insert(it));
    for (let k = 0; k < 50; k++) {
      const x = rng.range(0, 2000);
      const y = rng.range(0, 2000);
      const brute = items.reduce((b, it) => (Math.hypot(it.x - x, it.y - y) - it.r < Math.hypot(b.x - x, b.y - y) - b.r ? it : b));
      expect(grid.nearest(x, y, 5000)).toBe(brute);
    }
  });

  it('超出 maxR 返回 null', () => {
    const grid = new SpatialGrid<{ x: number; y: number; r: number }>(1000, 1000, 128);
    grid.insert({ x: 900, y: 900, r: 10 });
    expect(grid.nearest(0, 0, 300)).toBeNull();
  });
});

describe('arena：圆形场地与出入口', () => {
  it('出入口均匀分布，第 0 个在正上方', () => {
    const gates = makeGates(0, 0, 6, 1000);
    expect(gates).toHaveLength(6);
    expect(gates[0].x).toBeCloseTo(0);
    expect(gates[0].y).toBeCloseTo(-1000);
  });

  it('圆外的点被拉回圆内，圆内的不动', () => {
    expect(clampToCircle(10, 0, 5, 0, 0, 100)).toEqual({ x: 10, y: 0, hit: false });
    const c = clampToCircle(200, 0, 5, 0, 0, 100);
    expect(c.hit).toBe(true);
    expect(c.x).toBeCloseTo(95);
  });

  it('选出入口时避开离玩家太近的', () => {
    const gates = makeGates(0, 0, 6, ARENA.radius);
    const rng = new Rng(9);
    for (let i = 0; i < 100; i++) {
      const g = pickGate(gates, gates[0].x, gates[0].y + 50, rng);
      expect(g.index).not.toBe(0);
    }
  });

  it('出生点在墙外', () => {
    const g = makeGates(0, 0)[2];
    const p = gateSpawnPoint(g, 0, 0, 0);
    expect(Math.hypot(p.x, p.y)).toBeGreaterThan(ARENA.radius + ARENA.wallThickness);
  });

  it('边缘出生点：在墙内侧那一圈上，各个方向都有，不贴着玩家', () => {
    const rng = new Rng(5);
    const r = ARENA.radius - ARENA.edgeInset;
    const px = 0;
    const py = -(ARENA.radius - 100);
    const quadrants = new Set<number>();
    for (let i = 0; i < 400; i++) {
      const p = edgeSpawnPoint(0, 0, px, py, rng);
      expect(Math.hypot(p.x, p.y)).toBeCloseTo(r);
      expect(Math.hypot(p.x - px, p.y - py)).toBeGreaterThanOrEqual(ARENA.avoidNearPlayer);
      quadrants.add((p.x >= 0 ? 1 : 0) + (p.y >= 0 ? 2 : 0));
    }
    expect(quadrants.size).toBe(4);
  });

  it('边缘出生点：随机都太近时取玩家正对面', () => {
    const p = edgeSpawnPoint(0, 0, 0, -500, new Rng(1), 1000, 5000, 3);
    expect(p.x).toBeCloseTo(0);
    expect(p.y).toBeCloseTo(1000);
  });
});

describe('feel：震屏 / 顿帧 / 慢动作', () => {
  it('smoothNoise 在 -1..1 且连续', () => {
    let prev = smoothNoise(0, 1);
    for (let t = 0.01; t < 20; t += 0.01) {
      const v = smoothNoise(t, 1);
      expect(Math.abs(v)).toBeLessThanOrEqual(1);
      expect(Math.abs(v - prev)).toBeLessThan(0.1);
      prev = v;
    }
  });

  it('trauma 封顶 1、按秒衰减，强度是平方', () => {
    const s = new TraumaShake({ maxOffset: 20, maxAngle: 0.05, frequency: 25, decayPerSec: 1 });
    s.add(0.7);
    s.add(0.7);
    expect(s.trauma).toBe(1);
    s.update(0.5);
    expect(s.trauma).toBeCloseTo(0.5);
    for (let i = 0; i < 60; i++) s.update(1 / 60);
    expect(s.trauma).toBe(0);
    const o = s.update(1 / 60);
    expect(Math.abs(o.x)).toBeLessThan(0.5);
  });

  it('推镜按整格走、取最大不叠加、到时回零', () => {
    const p = new PunchCam();
    p.punch(0, { cells: 2, frames: 4 });
    p.punch(0, { cells: 1, frames: 9 }); // 比正在推的小：忽略
    const xs = [0, 1, 2, 3, 4].map(() => p.step().x);
    expect(xs).toEqual([2, 2, 2, 1, 0]);
    p.punch(Math.PI / 4, { cells: 1, frames: 2 });
    const a = p.step();
    expect([a.x, a.y]).toEqual([1, 1]);
    expect(p.step()).toEqual({ x: 0, y: 0 });
    p.punch(Math.PI, { cells: 3, frames: 3 });
    p.punch(Math.PI, { cells: 3, frames: 3 });
    expect(p.step().x).toBe(-3);
  });

  it('推镜带形状：先推满、再往回弹过头、最后回零（2026-11-28 震屏加大）', () => {
    const p = new PunchCam([1, 1, 0.55, 0.05, -0.4, -0.35, -0.12, 0]);
    p.punch(0, { cells: 3, frames: 8 });
    const xs = Array.from({ length: 9 }, () => p.step().x);
    expect(xs[0]).toBe(3);
    expect(Math.min(...xs)).toBeLessThan(0);
    expect(xs[7]).toBe(0);
    expect(xs[8]).toBe(0);
    // 正在推的时候，小的进不来
    p.punch(0, { cells: 4, frames: 8 });
    p.step();
    p.punch(0, { cells: 2, frames: 8 });
    expect(p.step().x).toBe(4);
  });

  it('顿帧取最大值不叠加，期间世界几乎不动', () => {
    const h = new Hitstop();
    h.request(0.05);
    h.request(0.03);
    let world = 0;
    for (let i = 0; i < 3; i++) world += h.scale(1 / 60);
    expect(world).toBeCloseTo(0, 3);
    expect(h.active).toBe(false);
    expect(h.scale(1 / 60)).toBeCloseTo(1 / 60);
  });

  it('慢动作结束后回到正常速度', () => {
    const m = new SlowMo();
    m.trigger(0.2, 1);
    expect(m.scale(0.1)).toBeCloseTo(0.02);
    for (let i = 0; i < 20; i++) m.scale(0.1);
    expect(m.scale(0.1)).toBeCloseTo(0.1);
  });

  it('慢镜头：前面一直最慢，后面 returnFrac 那段平滑加速回来', () => {
    const m = new SlowMo(0.5);
    m.trigger(0.3, 1);
    const at: number[] = [];
    for (let i = 0; i < 10; i++) at.push(m.scale(0.1) / 0.1);
    expect(at[0]).toBeCloseTo(0.3);
    expect(at[4]).toBeCloseTo(0.3);
    // 后半段越来越快，不跳
    for (let i = 6; i < 10; i++) expect(at[i]).toBeGreaterThan(at[i - 1]);
    for (let i = 1; i < 10; i++) expect(at[i] - at[i - 1]).toBeLessThan(0.3);
    expect(m.scale(0.1)).toBeCloseTo(0.1);
  });

  it('一刀 / 一炸杀了几只：取够得着的最高一档，不够数不慢', () => {
    const tiers = [{ kills: 8, factor: 0.5, duration: 0.35 }, { kills: 18, factor: 0.38, duration: 0.5 }, { kills: 32, factor: 0.28, duration: 0.7 }];
    expect(massKillTier(7, tiers)).toBeNull();
    expect(massKillTier(8, tiers)?.factor).toBe(0.5);
    expect(massKillTier(25, tiers)?.factor).toBe(0.38);
    expect(massKillTier(80, tiers)?.factor).toBe(0.28);
    expect(massKillTier(5, [])).toBeNull();
  });
});

describe('SpawnDirector', () => {
  it('开局只刷一刀死的小怪（齿轮鼠、蝙蝠），后期解锁更多种类，刷怪速度随时间上升', () => {
    const d = new SpawnDirector();
    expect(d.available(0)).toEqual(['cog_rat', 'steel_bat']);
    // 7:00（时间线）：野哥布林已经退场，甲虫还没来
    expect(d.available(400)).toEqual(['cog_rat', 'rivet_goblin', 'steel_bat', 'iron_boar']);
    expect(d.rate(300)).toBeGreaterThan(d.rate(0));
  });

  it('普通模式曲线：每关从低速起刷、乘这一层的倍数；同屏上限按曲线', () => {
    const N = SPAWN.normal;
    const d = new SpawnDirector(180, ENEMIES, { ...N, from: 180, mul: 1.25 });
    expect(d.rate(180)).toBeCloseTo(N.base * 1.25);
    expect(d.rate(180 + 120)).toBeCloseTo((N.base + N.perMinute * 2) * 1.25);
    const out = d.update(200, 5, N.maxAlive, new Rng(3));
    expect(out.filter((o) => !o.elite).length).toBe(0);
  });

  it('大怪限量：场上野猪满了就不再刷野猪（精英也不挑它）', () => {
    const cap = ENEMIES.iron_boar.maxAlive ?? 0;
    expect(cap).toBeGreaterThan(0);
    const d = new SpawnDirector(0, ENEMIES, { ...SPAWN.normal, from: 0, mul: 1 });
    const rng = new Rng(5);
    let boars = 0;
    for (let i = 0; i < 600; i++) {
      for (const o of d.update(500 + i * 0.1, 0.1, 0, rng, 500, { iron_boar: cap })) if (o.id === 'iron_boar') boars++;
    }
    expect(boars).toBe(0);
  });

  it('到上限不再刷普通怪', () => {
    const d = new SpawnDirector();
    const out = d.update(10, 5, SPAWN.maxAlive, new Rng(3));
    expect(out.filter((o) => !o.elite).length).toBe(0);
  });
});

describe('facingSector：8 朝向选图', () => {
  const H = 6 * DEG;
  it('按 45° 扇区取最近的朝向，屏幕 y 朝下', () => {
    expect(facingSector(0, 8, null, H)).toBe(0); // 右
    expect(facingSector(90 * DEG, 8, null, H)).toBe(2); // 下
    expect(facingSector(-90 * DEG, 8, null, H)).toBe(6); // 上
    expect(facingSector(Math.PI, 8, null, H)).toBe(4); // 左
    expect(facingSector(-Math.PI, 8, null, H)).toBe(4);
    expect(facingSector(-135 * DEG, 8, null, H)).toBe(5); // 左上
    expect(facingSector(10 * DEG, 8, null, H)).toBe(0);
    expect(facingSector(30 * DEG, 8, null, H)).toBe(1);
  });
  it('边界附近有滞后：没超过 22.5° + 滞后就不换', () => {
    expect(facingSector(26 * DEG, 8, 0, H)).toBe(0);
    expect(facingSector(29 * DEG, 8, 0, H)).toBe(1);
    expect(facingSector(19 * DEG, 8, 1, H)).toBe(1);
    expect(facingSector(15 * DEG, 8, 1, H)).toBe(0);
  });
  it('跨过 ±180° 时滞后照样成立', () => {
    expect(facingSector(-160 * DEG, 8, 4, H)).toBe(4);
    expect(facingSector(152 * DEG, 8, 4, H)).toBe(4);
    expect(facingSector(150 * DEG, 8, 4, H)).toBe(3);
  });
});

describe('SpawnDirector：普通模式出怪顺序压进一关的时长（2026-11-28）', () => {
  it('给压过的出怪时间（这里压进两分钟）：六种都会出；不给（无尽照原样）出不到后面几种', () => {
    const k = 600 / 120;
    const fast = new SpawnDirector(0);
    const slow = new SpawnDirector(0);
    const rng = new Rng(3);
    const seenFast = new Set<string>();
    const seenSlow = new Set<string>();
    for (let i = 0; i < 120 * 10; i++) {
      const t = i / 10;
      for (const o of fast.update(t, 0.1, 0, rng, t * k)) seenFast.add(o.id);
      for (const o of slow.update(t, 0.1, 0, rng)) seenSlow.add(o.id);
    }
    expect([...seenFast].sort()).toEqual(['cog_rat', 'goblin_wild', 'iron_boar', 'mortar_beetle', 'rivet_goblin', 'steel_bat']);
    expect(seenSlow.has('mortar_beetle')).toBe(false);
    // 刷多快照真实时间：两边刷的总数一样
    expect(fast.rate(60)).toBe(slow.rate(60));
  });
});

describe('SpawnDirector：逐渐退场', () => {
  it('有退场时间的怪按时间线性降到 0，之后不再刷', () => {
    const d = new SpawnDirector();
    // 自然哥布林：出场前不刷；退场开始前满权重；退场中途一半；退场结束后不在可刷名单里
    const w = ENEMIES.goblin_wild;
    const from = w.fadeFrom ?? 0;
    const to = w.fadeTo ?? 0;
    expect(d.weightAt('goblin_wild', w.appearAt - 1)).toBe(0);
    expect(d.weightAt('goblin_wild', from)).toBe(w.weight);
    expect(d.weightAt('goblin_wild', (from + to) / 2)).toBeCloseTo(w.weight / 2);
    expect(d.available(from)).toContain('goblin_wild');
    expect(d.weightAt('goblin_wild', to)).toBe(0);
    expect(d.available(to + 1)).not.toContain('goblin_wild');
    // 没有退场时间的怪，权重一直不变
    expect(d.weightAt('cog_rat', 0)).toBe(10);
    expect(d.weightAt('cog_rat', 500)).toBe(10);
    expect(d.weightAt('rivet_goblin', 59)).toBe(0);
  });
});

describe('腐蚀液', () => {
  const gates = makeGates(0, 0);
  const layout: AcidLayout = {
    cx: 0,
    cy: 0,
    arenaRadius: ARENA.radius,
    count: ACID.count,
    ring: ACID.ring,
    centerClear: ACID.centerClear,
    wallClear: ACID.wallClear,
    gateAngles: gates.map((g) => g.angle),
    gateClearRad: ACID.gateClearDeg * DEG,
    minGap: ACID.minGap,
    size: ACID.size,
    squash: ACID.squash,
    blobs: ACID.blobs,
  };

  it('同一个种子摆出同一个布局，摆得下就摆满', () => {
    const a = layoutAcid(new Rng(ACID.seed), layout);
    const b = layoutAcid(new Rng(ACID.seed), layout);
    expect(a).toEqual(b);
    expect(a.length).toBe(ACID.count);
  });

  it('避开开局位置、墙和出入口，两摊之间留空', () => {
    for (const seed of [1, 2, 3, ACID.seed]) {
      const pools = layoutAcid(new Rng(seed), layout);
      for (const p of pools) {
        const d = Math.hypot(p.x, p.y);
        expect(d - p.reach).toBeGreaterThanOrEqual(ACID.centerClear);
        expect(d + p.reach).toBeLessThanOrEqual(ARENA.radius - ACID.wallClear);
        const a = Math.atan2(p.y, p.x);
        for (const g of gates) expect(Math.abs(wrapAngle(a - g.angle))).toBeGreaterThanOrEqual(ACID.gateClearDeg * DEG);
        for (const q of pools) if (q !== p) expect(Math.hypot(p.x - q.x, p.y - q.y)).toBeGreaterThanOrEqual(p.reach + q.reach + ACID.minGap);
      }
      // 开局站的位置不在任何一摊里
      expect(acidAt(pools, 0, 0)).toBeNull();
    }
  });

  it('椭圆判定：中心算、横向边缘外不算；擦边（缩进以内）不算', () => {
    const p = { x: 0, y: 0, reach: 100, blobs: [{ x: 0, y: 0, rx: 100, ry: 50 }] };
    expect(inAcid(p, 0, 0)).toBe(true);
    expect(inAcid(p, 95, 0)).toBe(true);
    expect(inAcid(p, 0, 60)).toBe(false); // 纵向更扁
    expect(inAcid(p, 105, 0)).toBe(false);
    expect(inAcid(p, 95, 0, 10)).toBe(false);
    expect(inAcid(p, 85, 0, 10)).toBe(true);
  });

  it('按行取液面横跨的范围：两个椭圆相交时合成一段，分开时是两段，行外是空的', () => {
    const p = { x: 0, y: 0, reach: 200, blobs: [{ x: 0, y: 0, rx: 100, ry: 50 }, { x: 150, y: 0, rx: 60, ry: 30 }] };
    const mid = acidSpans(p, 0);
    expect(mid).toEqual([[-100, 210]]);
    const high = acidSpans(p, -40);
    expect(high.length).toBe(1);
    expect(high[0][0]).toBeCloseTo(-60);
    expect(high[0][1]).toBeCloseTo(60);
    expect(acidSpans(p, 60)).toEqual([]);
    const apart = { x: 0, y: 0, reach: 400, blobs: [{ x: 0, y: 0, rx: 50, ry: 50 }, { x: 300, y: 0, rx: 50, ry: 50 }] };
    expect(acidSpans(apart, 0)).toEqual([[-50, 50], [250, 350]]);
  });

  it('按图算的液体：取点、擦边、按行取范围', () => {
    // 8×4 的图，左上角在世界 (100, 200)，每格 2 世界像素；第 1、2 行第 2–5 格是液体
    const data = new Uint8Array(32);
    for (const j of [1, 2]) for (let i = 2; i <= 5; i++) data[j * 8 + i] = 255;
    data[1 * 8 + 3] = 100; // 不到 128，不算
    const m: AlphaMask = { w: 8, h: 4, data, x0: 100, y0: 200, scale: 2 };
    expect(maskAt(m, 105, 203)).toBe(true); // 格子 (2,1)
    expect(maskAt(m, 107, 203)).toBe(false); // 格子 (3,1) 透明度 100
    expect(maskAt(m, 99, 203)).toBe(false); // 图外
    expect(maskSpans(m, 203, 100, 116)).toEqual([[104, 106], [108, 112]]);
    expect(maskSpans(m, 205, 100, 116)).toEqual([[104, 112]]);
    expect(maskSpans(m, 201, 100, 116)).toEqual([]);
    expect(maskInset(m, 109, 205, 0)).toBe(true);
    expect(maskInset(m, 109, 205, 4)).toBe(false); // 往上走出液体
  });

  it('站在里面按秒掉血，踩进去只报一次', () => {
    const c = new Corrosion(10);
    expect(c.update(0.5, false)).toEqual({ damage: 0, entered: false });
    const first = c.update(0.5, true);
    expect(first.entered).toBe(true);
    expect(first.damage).toBeCloseTo(5);
    const second = c.update(0.25, true);
    expect(second.entered).toBe(false);
    expect(second.damage).toBeCloseTo(2.5);
    expect(c.update(0.1, false).damage).toBe(0);
    expect(c.update(0.1, true).entered).toBe(true);
  });
});

describe('TurnTracker：转弯分级', () => {
  const cfg = {
    gentleFrom: 15 * DEG, gentleOut: 8 * DEG, sharpFrom: 50 * DEG, uturnFrom: 120 * DEG, done: 15 * DEG,
    minHold: { gentle: 0.12, sharp: 0.25, uturn: 0.25 },
    lead: { gentle: 0, sharp: 28 * DEG, uturn: 45 * DEG },
    leadRate: 12, uturnLeadSec: 0.25, recoverSec: 0.15, releaseSec: 0.07,
  };
  /** 模拟骑士按 turnRate 朝 target 转，返回每帧的分级 */
  const run = (target: number, turnRate: number, seconds: number, t = new TurnTracker(cfg), heading = 0) => {
    const out: { kind: string; side: number; lead: number; left: number; entered: boolean }[] = [];
    const dt = 1 / 60;
    for (let i = 0; i < Math.round(seconds * 60); i++) {
      const s = t.update(dt, heading, target);
      out.push({ kind: s.kind, side: s.side, lead: s.lead, left: Math.abs(wrapAngle(target - heading)), entered: s.entered });
      heading = steer(heading, target, turnRate, dt);
    }
    return out;
  };

  it('小修正不算转弯，没有输入也不算', () => {
    const t = new TurnTracker(cfg);
    expect(t.update(1 / 60, 0, 10 * DEG).kind).toBe('none');
    expect(t.update(1 / 60, 0, null).kind).toBe('none');
  });

  it('按角度分缓转、急转、掉头，方向分左右', () => {
    expect(run(30 * DEG, 200 * DEG, 0.05)[0]).toMatchObject({ kind: 'gentle', side: 1, entered: true });
    expect(run(-90 * DEG, 200 * DEG, 0.05)[0]).toMatchObject({ kind: 'sharp', side: -1 });
    expect(run(170 * DEG, 200 * DEG, 0.05)[0]).toMatchObject({ kind: 'uturn', side: 1 });
  });

  it('急转转到一半不降级，转完并保持够久才结束', () => {
    // 90°、每秒 330°：约 0.27 秒转完
    const r = run(90 * DEG, 330 * DEG, 0.6);
    const kinds = r.map((x) => x.kind);
    expect(kinds[0]).toBe('sharp');
    // 剩余角度落进「缓转」区间时仍然是急转
    const mid = r.find((x) => x.left < 40 * DEG && x.left > 10 * DEG)!;
    expect(mid.kind).toBe('sharp');
    expect(kinds.includes('gentle')).toBe(false);
    expect(kinds[kinds.length - 1]).toBe('none');
    // 只进入一次，不来回闪
    expect(r.filter((x) => x.entered).length).toBe(1);
    // 至少保持 minHold
    expect(kinds.filter((k) => k === 'sharp').length).toBeGreaterThanOrEqual(Math.floor(0.25 * 60));
  });

  it('急转结束后有一小段恢复（往同一边倾），缓转结束只有很短的回正', () => {
    const t = new TurnTracker(cfg);
    let heading = 0;
    let exits = 0;
    let recoverFrames = 0;
    for (let i = 0; i < 60; i++) {
      const s = t.update(1 / 60, heading, 90 * DEG);
      if (s.exited) {
        exits++;
        expect(s.recoverSide).toBe(1);
      }
      if (s.kind === 'none' && s.recover > 0) recoverFrames++;
      heading = steer(heading, 90 * DEG, 330 * DEG, 1 / 60);
    }
    expect(exits).toBe(1);
    expect(recoverFrames).toBeGreaterThanOrEqual(8);
    const g = new TurnTracker(cfg);
    g.update(1 / 60, 0, 30 * DEG);
    let s = g.update(1, 0, 2 * DEG);
    expect(s.kind).toBe('none');
    expect(s.exited).toBe(false);
    expect(s.recover).toBeCloseTo(0.07);
    expect(s.recoverSide).toBe(1);
    s = g.update(0.1, 0, null);
    expect(s.recover).toBe(0);
  });

  it('掉头只在开头用大的超前量', () => {
    const t = new TurnTracker(cfg);
    let heading = 0;
    let early = 0;
    let late = 0;
    // 5 档：每秒 120°，掉头要 1.5 秒
    for (let i = 0; i < 80; i++) {
      const s = t.update(1 / 60, heading, 179 * DEG);
      if (i === 12) early = s.lead;
      if (i === 50) late = s.lead;
      heading = steer(heading, 179 * DEG, 120 * DEG, 1 / 60);
    }
    expect(early).toBeGreaterThan(35 * DEG);
    expect(late).toBeLessThan(30 * DEG);
    expect(late).toBeGreaterThan(20 * DEG);
  });

  it('画面超前量不超过剩余转角，转完归零', () => {
    const r = run(90 * DEG, 200 * DEG, 1);
    for (const x of r) expect(Math.abs(x.lead)).toBeLessThanOrEqual(x.left + 1e-9);
    expect(Math.max(...r.map((x) => x.lead))).toBeGreaterThan(15 * DEG);
    expect(r[r.length - 1].lead).toBe(0);
  });

  it('缓转升级成急转；中途反向算新的转弯', () => {
    const t = new TurnTracker(cfg);
    expect(t.update(1 / 60, 0, 30 * DEG).kind).toBe('gentle');
    const up = t.update(1 / 60, 0, 100 * DEG);
    expect(up).toMatchObject({ kind: 'sharp', entered: true, side: 1 });
    const rev = t.update(1 / 60, 0, -60 * DEG);
    expect(rev).toMatchObject({ kind: 'sharp', entered: true, side: -1 });
  });

  it('目标在门槛附近抖动时，缓转不来回闪', () => {
    const t = new TurnTracker(cfg);
    let enters = 0;
    for (let i = 0; i < 30; i++) {
      const s = t.update(1 / 60, 0, (i % 2 === 0 ? 16 : 14) * DEG);
      if (s.entered) enters++;
    }
    expect(enters).toBeLessThanOrEqual(3);
  });
});

describe('刀光的像素画法', () => {
  const look: SlashLook = {
    frames: [
      { hold: 1, u0: 0, u1: 0.6, w: 0.3, cool: -0.3, erode: 0 },
      { hold: 2, u0: 0, u1: 1, w: 1, cool: 0, erode: 0 },
      { hold: 1, u0: 0.3, u1: 1, w: 0.9, cool: 0.2, erode: 0.5 },
      { hold: 1, u0: 0.6, u1: 1, w: 0.7, cool: 0.35, erode: 0.7 },
    ],
    bands: [0.26, 0.5, 0.76, 0.93],
    tailCool: 0.42, minHot: 1.2, peakAt: 0.7, teeth: 9, teethDepth: 0.22, teethGrow: 0.3, bandJitter: 0.1,
    streaks: 3.5, streakThick: 1.7, shardCell: 3.2, blockMix: 0.3, erodeMaxTone: 3,
  };
  const arc: SlashSpec = { kind: 'arc', dir: 0.4, r: 60, half: 60 * DEG, side: 1, width: 22, start: 13, seed: 5 };
  const count = (runs: { len: number }[]) => runs.reduce((n, r) => n + r.len, 0);

  it('帧表：按每帧停几个游戏帧走，播完返回 -1', () => {
    expect(slashTotalFrames(look)).toBe(5);
    expect([0, 1, 2, 3, 4, 5].map((e) => slashFrameAt(look, e))).toEqual([0, 1, 1, 2, 3, -1]);
  });

  it('挥砍：每个像素都在半径以内、在扇形里，色阶在范围内', () => {
    const runs = slashRuns(arc, 1, look);
    expect(count(runs)).toBeGreaterThan(300);
    for (const r of runs) {
      expect(r.tone).toBeGreaterThanOrEqual(0);
      expect(r.tone).toBeLessThan(look.bands.length + 1);
      for (const x of [r.x, r.x + r.len - 1]) {
        const cx = x + 0.5;
        const cy = r.y + 0.5;
        expect(Math.hypot(cx, cy)).toBeLessThanOrEqual(arc.r);
        expect(Math.abs(wrapAngle(Math.atan2(cy, cx) - arc.dir))).toBeLessThanOrEqual(arc.half + 1e-6);
      }
    }
  });

  it('最亮的那一帧有最热的色阶；越往后剩的像素越少，最后几乎没了', () => {
    const peak = slashRuns(arc, 1, look);
    expect(peak.some((r) => r.tone === 0)).toBe(true);
    const n = [1, 2, 3].map((f) => count(slashRuns(arc, f, look)));
    expect(n[1]).toBeLessThan(n[0] * 0.8);
    expect(n[2]).toBeLessThan(n[1] * 0.6);
    expect(n[2]).toBeLessThan(n[0] * 0.2);
  });

  it('碎的帧里不用最冷的色阶；同一刀同一帧每次算出来一样', () => {
    const late = slashRuns(arc, 3, look);
    expect(late.every((r) => r.tone <= look.erodeMaxTone)).toBe(true);
    expect(slashRuns(arc, 2, look)).toEqual(slashRuns(arc, 2, look));
    expect(slashRuns({ ...arc, seed: 6 }, 2, look)).not.toEqual(slashRuns(arc, 2, look));
  });

  it('旋风斩：一整圈从刀头甩满——第 1 帧只有一截，甩满那一帧四个方向都有，之后越碎越少', () => {
    const spinLook = { ...FEEL.slash.look, ...FEEL.spin.look } as SlashLook;
    const spin: SlashSpec = { kind: 'arc', dir: 0.3, r: 100, half: Math.PI, side: 1, width: 30, start: 0, seed: 11 };
    const quadrants = (f: number) => new Set(slashRuns(spin, f, spinLook).map((r) => (r.x + r.len / 2 >= 0 ? 1 : 0) + (r.y >= 0 ? 2 : 0))).size;
    const full = spinLook.frames.findIndex((f) => f.u0 === 0 && f.u1 >= 1);
    expect(full).toBeGreaterThan(0);
    expect(quadrants(0)).toBeLessThan(4);
    expect(quadrants(full)).toBe(4);
    const n = spinLook.frames.map((_, f) => count(slashRuns(spin, f, spinLook)));
    expect(n[full]).toBeGreaterThan(n[0] * 2);
    expect(n[n.length - 1]).toBeLessThan(n[full] * 0.4);
  });

  it('旋风斩第二版：几道细刀错开半径围着转，色阶打散到更细的色板（比 5 级多），同一帧算出来一样', () => {
    const V = FEEL.spin.variants[3];
    const look = { ...FEEL.slash.look, ...V.look } as SlashLook;
    expect(V.palette.length).toBe(spinPaletteSize(look, V.scatter));
    const spec = { blades: V.blades, half: V.halfDeg * DEG, width: 12, rMin: 60, rMax: 100, dir: 0.2, side: 1 as const, rot: V.rotDeg.map((d) => d * DEG), seed: 21 };
    const runs = spinRuns(spec, 2, look, V.scatter, V.streaks);
    expect(count(runs)).toBeGreaterThan(400);
    const tones = new Set(runs.map((r) => r.tone));
    expect(tones.size).toBeGreaterThan(5);
    for (const r of runs) {
      expect(r.tone).toBeGreaterThanOrEqual(0);
      expect(r.tone).toBeLessThan(V.palette.length);
      expect(Math.hypot(r.x + 0.5, r.y + 0.5)).toBeLessThanOrEqual(spec.rMax * V.streaks.rMax + 2);
    }
    // 几道刀分布在一圈上：四个方向都有
    const quad = new Set(runs.map((r) => (r.x >= 0 ? 1 : 0) + (r.y >= 0 ? 2 : 0)));
    expect(quad.size).toBe(4);
    expect(spinRuns(spec, 2, look, V.scatter, V.streaks)).toEqual(runs);
    // 转起来：后一帧和前一帧不一样
    expect(spinRuns(spec, 3, look, V.scatter, V.streaks)).not.toEqual(runs);
  });

  it('色阶打散：每格只在原来那级附近，像素总数不变', () => {
    const runs = [{ x: -5, y: 2, len: 10, tone: 2 }, { x: 0, y: 3, len: 4, tone: 4 }];
    const out = scatterRuns(runs, { split: 2, jitter: 0.2, sparkle: 0 }, 8, 3);
    expect(count(out)).toBe(14);
    for (const r of out) expect(r.y === 2 ? Math.abs(r.tone - 4.5) <= 1.5 : r.tone >= 7).toBe(true);
  });

  it('突刺：沿朝向从起点到矛尖，宽度不超过给的最宽处', () => {
    const thrust: SlashSpec = { kind: 'thrust', dir: 0, r: 110, half: 0, side: 1, width: 18, start: 13, seed: 9 };
    const runs = slashRuns(thrust, 1, look);
    expect(count(runs)).toBeGreaterThan(200);
    for (const r of runs) {
      expect(r.x + 0.5).toBeGreaterThan(thrust.start);
      expect(r.x + r.len - 0.5).toBeLessThan(thrust.r);
      // 齿最多把半宽撑大 teethDepth
      expect(Math.abs(r.y + 0.5)).toBeLessThanOrEqual((thrust.width / 2) * (1 + look.teethDepth) + 1e-6);
    }
  });
});

describe('滑轮身后的火带', () => {
  const look: TrailLook = {
    gears: [
      { fireSec: 0.1, width: 2, tongues: 0, emberSec: 1, emberDensity: 0.3 },
      { fireSec: 0.4, width: 6, tongues: 1, emberSec: 3, emberDensity: 0.45 },
    ],
    flickerHz: 20, flicker: 0.25,
    coreStart: [0.4, 0.62, 0.84, 1], coreEnd: [-0.5, -0.1, 0.4, 0.9],
    breakFrom: 0.55, breakMax: 0.75, tongueRise: 3,
  };
  /** 以 speed（像素 / 秒）往右直跑 seconds 秒 */
  const runStraight = (t: SkateTrail, gear: number, speed: number, seconds: number, from = 0, emit = true) => {
    let now = from;
    for (let i = 0; i <= Math.round(seconds * 60); i++) {
      now = from + i / 60;
      t.update(now, speed * now, 100, gear, emit);
    }
    return now;
  };

  it('沿路每隔一个美术像素留一个点；不喷的时候不留；烧完加余烬的时间一过就删', () => {
    const t = new SkateTrail(look, 2, 0);
    const now = runStraight(t, 1, 120, 0.5);
    // 0.5 秒跑 60 像素 = 30 个点，全都还没过期（寿命 1.1 秒）
    expect(t.length).toBeGreaterThanOrEqual(29);
    expect(t.length).toBeLessThanOrEqual(31);
    const quiet = new SkateTrail(look, 2, 0);
    runStraight(quiet, 1, 120, 0.5, 0, false);
    expect(quiet.length).toBe(0);
    t.update(now + 2, 60, 100, 1, false);
    expect(t.length).toBe(0);
  });

  it('高档的火带比低档长、粗；最热的白芯只在刚喷出来的那一小段', () => {
    const lo = new SkateTrail(look, 2, 0);
    const hi = new SkateTrail(look, 2, 0);
    const nowLo = runStraight(lo, 1, 150, 1);
    const nowHi = runStraight(hi, 2, 440, 1);
    const fire = (b: { tone: number }) => b.tone < look.coreStart.length;
    const bl = lo.blobs(nowLo).filter(fire);
    const bh = hi.blobs(nowHi).filter(fire);
    const span = (bs: { x: number }[]) => Math.max(...bs.map((b) => b.x)) - Math.min(...bs.map((b) => b.x));
    expect(span(bh)).toBeGreaterThan(span(bl) * 5);
    expect(Math.max(...bh.map((b) => b.d))).toBeGreaterThan(Math.max(...bl.map((b) => b.d)));
    expect(Math.max(...bh.map((b) => b.d))).toBeLessThanOrEqual(Math.round(6 * 1.25));
    // 白芯（色阶 0）只在离滑轮近的那一段：烧 0.4 秒 × 440 像素 / 秒 = 176 像素长的火带，白芯不超过前 45%
    const head = Math.max(...bh.map((b) => b.x));
    const white = bh.filter((b) => b.tone === 0);
    expect(white.length).toBeGreaterThan(0);
    expect(Math.min(...white.map((b) => b.x))).toBeGreaterThan(head - 176 * 0.45);
  });

  it('余烬是单个像素，一颗一颗地灭，最后全没；同一时刻算两次结果一样', () => {
    const t = new SkateTrail(look, 2, 0);
    const now = runStraight(t, 2, 300, 0.6);
    const embers = (at: number) => t.blobs(at).filter((b) => b.tone >= look.coreStart.length);
    const a = embers(now + 0.5).length;
    const b = embers(now + 1.5).length;
    const c = embers(now + 2.5).length;
    expect(a).toBeGreaterThan(10);
    expect(b).toBeLessThan(a);
    expect(c).toBeLessThan(b);
    expect(embers(now + 0.5).every((e) => e.d === 1)).toBe(true);
    expect(t.blobs(now + 0.5)).toEqual(t.blobs(now + 0.5));
    expect(embers(now + 3.4).length).toBe(0);
  });

  it('打光只取还在烧的那一段', () => {
    const t = new SkateTrail(look, 2, 0);
    const now = runStraight(t, 2, 440, 1);
    const pts = t.lightPoints(now, 20);
    expect(pts.length).toBeGreaterThanOrEqual(3);
    expect(pts.every((p) => p.k > 0 && p.k <= 1)).toBe(true);
    // 0.4 秒 × 440 像素 / 秒 = 176 像素以内
    expect(Math.min(...pts.map((p) => p.x))).toBeGreaterThan(440 * now - 180);
    expect(t.lightPoints(now + 1, 20).length).toBe(0);
  });
});

describe('能打碎的场景物件', () => {
  const crate: BreakableSpec = { hits: 1, radius: 20, parts: [3, 5], bigChance: 0, explodes: false };
  const box: BreakableSpec = { hits: 2, radius: 18, parts: [6, 9], bigChance: 1, explodes: false };

  it('木箱一下碎，齿轮箱两下；碎了以后不再响应', () => {
    const a = new Breakable(crate);
    expect(a.hit(1)).toBe('broken');
    expect(a.alive).toBe(false);
    expect(a.hit(2)).toBe('ignored');
    const b = new Breakable(box);
    expect(b.hit(1)).toBe('dented');
    expect(b.alive).toBe(true);
    expect(b.hit(2)).toBe('broken');
  });

  it('过了刷新时间、骑士又离得够远才回来，回来以后又是完整的', () => {
    const b = new Breakable(box);
    b.hit(10);
    b.hit(11);
    expect(b.tryRespawn(30, 2000, 40, 900)).toBe(false); // 时间没到
    expect(b.tryRespawn(60, 300, 40, 900)).toBe(false); // 骑士就在旁边
    expect(b.tryRespawn(60, 2000, 40, 900)).toBe(true);
    expect(b.alive).toBe(true);
    expect(b.tryRespawn(61, 2000, 40, 900)).toBe(false);
    expect(b.hit(62)).toBe('dented');
  });

  it('掉落：颗数在范围里；出大零件时小的少一颗；同一个随机种子结果一样', () => {
    for (let seed = 1; seed <= 20; seed++) {
      const r1 = new Rng(seed);
      const r2 = new Rng(seed);
      const a = new Breakable(box).loot(() => r1.next());
      const b = new Breakable(box).loot(() => r2.next());
      expect(a).toEqual(b);
      expect(a.big).toBe(1);
      expect(a.small + a.big).toBeGreaterThanOrEqual(6);
      expect(a.small + a.big).toBeLessThanOrEqual(9);
      const c = new Breakable(crate).loot(() => r1.next());
      expect(c.big).toBe(0);
      expect(c.small).toBeGreaterThanOrEqual(3);
      expect(c.small).toBeLessThanOrEqual(5);
    }
  });
});

describe('档位 + 热量表', () => {
  it('热量弧：没热量全灭，有一点就亮第一颗，满了才亮最后一颗', () => {
    expect(litSegments(0, 16)).toBe(0);
    expect(litSegments(0.001, 16)).toBe(1);
    expect(litSegments(0.5, 16)).toBe(8);
    expect(litSegments(0.99, 16)).toBe(15);
    expect(litSegments(1, 16)).toBe(16);
    // 热量只涨不跌时，亮的颗数也不会倒退
    let prev = 0;
    for (let h = 0; h <= 1.0001; h += 0.01) {
      const n = litSegments(Math.min(1, h), 16);
      expect(n).toBeGreaterThanOrEqual(prev);
      prev = n;
    }
  });

  it('热量弧的帧：闪的时候用后一半的白色帧；全灭时没什么可闪', () => {
    expect(arcFrame(0.5, 16, false)).toBe(8);
    expect(arcFrame(0.5, 16, true)).toBe(17 + 8);
    expect(arcFrame(0, 16, true)).toBe(0);
    expect(arcFrame(1, 16, true)).toBe(33);
  });

  it('档位滚筒：停住时是数字帧，刚换挡时是两档之间那一帧，锁档时是锁死帧', () => {
    const idle = { locked: false, blink: false, rolling: false, from: 1 };
    expect([1, 2, 3, 4, 5].map((g) => digitFrame(g, 11, idle))).toEqual([0, 2, 4, 6, 8]);
    expect(digitFrame(3, 11, { ...idle, rolling: true, from: 2 })).toBe(3); // 2→3
    expect(digitFrame(2, 11, { ...idle, rolling: true, from: 3 })).toBe(3); // 3→2 用同一帧
    expect(digitFrame(1, 11, { ...idle, rolling: true, from: 5 })).toBe(1); // 过热从 5 档掉回 1 档
    expect(digitFrame(4, 11, { ...idle, locked: true })).toBe(9);
    expect(digitFrame(4, 11, { ...idle, locked: true, blink: true })).toBe(10);
  });

  it('档位格子：几档亮几格，最右边亮着的是当前档；没解锁的封死', () => {
    const b = gearBars(5, 3, 4, 0, false);
    expect(b.map((x) => x.state)).toEqual(['lit', 'lit', 'lit', 'off', 'sealed']);
    expect(b.map((x) => x.current)).toEqual([false, false, true, false, false]);
    expect(b.every((x) => x.charge === 0)).toBe(true);
  });

  it('按住蓄力：只有下一档那一格在涨；最高档、封死的档位、锁档时都不涨', () => {
    expect(gearBars(5, 2, 5, 0.6, false).map((x) => x.charge)).toEqual([0, 0, 0.6, 0, 0]);
    // 已经是解锁范围里的最高档：下一格是封死的，不涨
    expect(gearBars(5, 4, 4, 0.6, false).map((x) => x.charge)).toEqual([0, 0, 0, 0, 0]);
    // 过热锁档：全灭，也不蓄力；封死的还是封死
    const locked = gearBars(5, 1, 4, 0.6, true);
    expect(locked.map((x) => x.state)).toEqual(['off', 'off', 'off', 'off', 'sealed']);
    expect(locked.every((x) => x.charge === 0)).toBe(true);
  });

  it('蓄力的填充：一按就至少 1 像素，蓄满正好填满，中间只涨不跌', () => {
    expect(chargeHeight(0, 18)).toBe(0);
    expect(chargeHeight(0.001, 18)).toBe(1);
    expect(chargeHeight(0.5, 18)).toBe(9);
    expect(chargeHeight(1, 18)).toBe(18);
    let prev = 0;
    for (let c = 0; c <= 1.0001; c += 0.02) {
      const h = chargeHeight(Math.min(1, c), 18);
      expect(h).toBeGreaterThanOrEqual(prev);
      prev = h;
    }
  });
});

describe('档位表：齿轮和火', () => {
  it('齿轮按档位一格一格地跳：1 档一秒 3 格，5 档一秒 24 格；卡死时不动', () => {
    const rates = [3, 5, 9, 15, 24];
    const count = (gear: number, jammed: boolean) => {
      const c = new CogTicker(rates);
      let n = 0;
      for (let i = 0; i < 600; i++) n += c.update(1 / 60, gear, jammed);
      return n;
    };
    // 10 秒
    expect(count(1, false)).toBeGreaterThanOrEqual(29);
    expect(count(1, false)).toBeLessThanOrEqual(30);
    expect(count(5, false)).toBeGreaterThanOrEqual(239);
    expect(count(5, false)).toBeLessThanOrEqual(240);
    expect(count(3, true)).toBe(0);
  });

  it('火：火源越强、凉得越慢，窜得越高；热量都在 0–1 之间', () => {
    const grow = (source: number, width: number, decay: number) => {
      const f = new PixelFire(34, 46, 7);
      for (let i = 0; i < 120; i++) f.step(source, width, decay);
      let ok = true;
      for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) if (f.at(x, y) < 0 || f.at(x, y) > 1) ok = false;
      expect(ok).toBe(true);
      return f.height(0.1);
    };
    const mid = grow(0.6, 10, 0.085);
    const high = grow(1, 18, 0.034);
    expect(mid).toBeGreaterThan(4);
    expect(high).toBeGreaterThan(mid + 8);
    expect(high).toBeLessThanOrEqual(46);
  });

  it('火：没有火源就自己灭掉；同一个种子每次算出来一样', () => {
    const f = new PixelFire(34, 46, 7);
    for (let i = 0; i < 80; i++) f.step(1, 18, 0.034);
    expect(f.height()).toBeGreaterThan(10);
    for (let i = 0; i < 60; i++) f.step(0, 0, 0.2);
    expect(f.height()).toBe(0);
    const a = new PixelFire(20, 20, 3);
    const b = new PixelFire(20, 20, 3);
    for (let i = 0; i < 30; i++) {
      a.step(0.8, 8, 0.06);
      b.step(0.8, 8, 0.06);
    }
    let same = true;
    for (let y = 0; y < 20; y++) for (let x = 0; x < 20; x++) if (a.at(x, y) !== b.at(x, y)) same = false;
    expect(same).toBe(true);
  });

  it('火的色阶：越热越靠前，太凉不画', () => {
    const levels = [0.1, 0.24, 0.42, 0.62, 0.82];
    expect(fireTone(0.05, levels)).toBe(-1);
    expect(fireTone(0.1, levels)).toBe(4);
    expect(fireTone(0.5, levels)).toBe(2);
    expect(fireTone(0.95, levels)).toBe(0);
  });
});

describe('档位表：齿轮烧红、剑变枪', () => {
  it('齿轮烧红按热量分级，热量只涨时级数不倒退', () => {
    const t = [0.3, 0.5, 0.7, 0.88];
    expect(heatLevel(0, t)).toBe(0);
    expect(heatLevel(0.29, t)).toBe(0);
    expect(heatLevel(0.3, t)).toBe(1);
    expect(heatLevel(0.75, t)).toBe(3);
    expect(heatLevel(1, t)).toBe(4);
  });

  it('变形：张开时一帧帧走到最后一帧，合上时走回第 0 帧；半路反悔从半路往回走', () => {
    const m = new Morph();
    const seen: number[] = [];
    for (let i = 0; i < 30; i++) seen.push(m.update(1 / 60, true, 8, 24));
    expect(m.isOpen(8)).toBe(true);
    expect(seen[seen.length - 1]).toBe(7);
    // 一帧最多走 24 / 60 = 0.4 帧：显示的帧号不跳
    for (let i = 1; i < seen.length; i++) expect(seen[i] - seen[i - 1]).toBeLessThanOrEqual(1);
    // 合上到一半又要张开
    for (let i = 0; i < 6; i++) m.update(1 / 60, false, 8, 24);
    const mid = m.pos;
    expect(mid).toBeGreaterThan(0);
    expect(mid).toBeLessThan(7);
    m.update(1 / 60, true, 8, 24);
    expect(m.pos).toBeGreaterThan(mid);
    for (let i = 0; i < 60; i++) m.update(1 / 60, false, 8, 24);
    expect(m.isClosed()).toBe(true);
    // 暂停（dt = 0）时不动
    m.update(0, true, 8, 24);
    expect(m.pos).toBe(0);
  });
});

describe('升档、过热爆炸的像素画法', () => {
  const count = (runs: { len: number }[]) => runs.reduce((n, r) => n + r.len, 0);
  const ringLook: RingLook = {
    frames: [
      { hold: 2, r: 0.3, w: 0.16, cool: -0.3, erode: 0 },
      { hold: 2, r: 0.6, w: 0.12, cool: 0, erode: 0 },
      { hold: 3, r: 1, w: 0.05, cool: 0.4, erode: 0.7 },
    ],
    bands: [0.22, 0.45, 0.68, 0.9],
    arcs: 9,
    jag: 0.03,
  };

  it('帧表：按每帧停几个游戏帧走，播完返回 -1', () => {
    expect(totalHold(ringLook.frames)).toBe(7);
    expect([0, 1, 2, 3, 6, 7].map((e) => frameAt(ringLook.frames, e))).toEqual([0, 0, 1, 1, 2, -1]);
  });

  it('冲击环：每个像素都在这一帧的环里（外沿以内、环粗以内）；最后一帧碎得只剩一部分', () => {
    const spec = { r: 60, seed: 3 };
    for (let f = 0; f < ringLook.frames.length; f++) {
      const F = ringLook.frames[f];
      for (const r of ringRuns(spec, f, ringLook)) {
        for (const x of [r.x, r.x + r.len - 1]) {
          const rho = Math.hypot(x + 0.5, r.y + 0.5);
          expect(rho).toBeLessThanOrEqual(spec.r * F.r * (1 + ringLook.jag) + 0.01);
          expect(rho).toBeGreaterThanOrEqual(spec.r * F.r * (1 - ringLook.jag) - Math.max(1.2, spec.r * F.w) - 0.01);
        }
      }
    }
    const full = count(ringRuns(spec, 1, ringLook));
    const last = count(ringRuns(spec, 2, ringLook));
    expect(full).toBeGreaterThan(100);
    expect(last).toBeLessThan(full * 0.6);
    expect(ringRuns(spec, 1, ringLook)).toEqual(ringRuns(spec, 1, ringLook));
  });

  const blastLook: BlastLook = {
    frames: [
      { hold: 3, kind: 'flash', grow: 1, rise: 0, cool: 0, erode: 0 },
      { hold: 2, kind: 'dark', grow: 1, rise: 0, cool: 0, erode: 0 },
      { hold: 3, kind: 'fire', grow: 0.9, rise: 0, cool: -0.2, erode: 0 },
      { hold: 6, kind: 'fire', grow: 0.85, rise: 0.3, cool: 0.8, erode: 0.8 },
    ],
    bands: [0.16, 0.3, 0.44, 0.58, 0.7, 0.86, 1.0],
    puffs: 8,
    spread: 0.46,
    puffR: [0.26, 0.42],
    core: 0.55,
    jag: 0.14,
    flashR: 0.7,
    coreMix: 0.6,
    coreReach: 0.85,
  };

  it('火球：第 1 帧整块浅色实心、第 2 帧整块深色实心；火球最热的白芯在正中，最后一帧没有白、只剩零星', () => {
    const spec = { r: 60, seed: 5 };
    const flash = blastRuns(spec, 0, blastLook);
    const dark = blastRuns(spec, 1, blastLook);
    expect(flash.every((r) => r.tone === 0)).toBe(true);
    expect(dark.every((r) => r.tone === DARK_TONE)).toBe(true);
    expect(count(flash)).toBe(count(dark));
    const fire = blastRuns(spec, 2, blastLook);
    const white = fire.filter((r) => r.tone === 0);
    expect(white.length).toBeGreaterThan(0);
    // 白芯都在中间那一块
    for (const r of white) expect(Math.hypot(r.x + r.len / 2, r.y)).toBeLessThan(spec.r * 0.6);
    const late = blastRuns(spec, 3, blastLook);
    expect(late.some((r) => r.tone === 0)).toBe(false);
    expect(count(late)).toBeLessThan(count(fire) * 0.4);
  });

  it('焦痕：消失时一块块被吃掉；余烬一颗一颗地灭，最后全灭', () => {
    const look = { levels: [0.5, 0.25, 0.08], jag: 0.16, speckle: 0.42, squash: 1 };
    const spec = { r: 48, seed: 8 };
    const a = count(scorchRuns(spec, 0, look));
    const b = count(scorchRuns(spec, 0.6, look));
    expect(a).toBeGreaterThan(500);
    expect(b).toBeLessThan(a * 0.7);
    const embers = emberPoints({ r: 57, seed: 8 }, 50, 1);
    expect(embers.length).toBe(50);
    const n = [0, 0.4, 0.8, 1].map((t) => emberRuns(embers, t).length);
    expect(n[0]).toBe(50);
    expect(n[1]).toBeLessThan(n[0]);
    expect(n[2]).toBeLessThan(n[1]);
    expect(n[3]).toBe(0);
  });

  it('烧地：火舌都在这片地上（往上最多窜一根火舌高）；快烧完时火变少；同一步算两次一样', () => {
    const look = { perArea: 260, width: 5, height: 16, sway: 4, bands: [0.18, 0.42, 0.7, 1.01], squash: 1, embers: 0.05 };
    const spec = { r: 69, seed: 4 };
    const runs = groundFireRuns(spec, 3, 0, look);
    for (const r of runs) {
      expect(r.y).toBeGreaterThanOrEqual(-spec.r - look.height - 2);
      expect(r.y).toBeLessThanOrEqual(spec.r + 2);
      expect(Math.abs(r.x)).toBeLessThanOrEqual(spec.r + look.width + look.sway + 2);
    }
    const hot = (rs: { tone: number; len: number }[]) => rs.filter((r) => r.tone < 3).reduce((n, r) => n + r.len, 0);
    expect(hot(groundFireRuns(spec, 3, 0.8, look))).toBeLessThan(hot(runs) * 0.6);
    expect(groundFireRuns(spec, 7, 0, look)).toEqual(groundFireRuns(spec, 7, 0, look));
  });
});

describe('敌人倒下', () => {
  // 过热冲击环的帧表：晚 2 帧出，半径 0.3 → 0.5 → 0.66 → 0.8 → 0.91 → 1
  const ring = [
    { hold: 2, r: 0.3 }, { hold: 2, r: 0.5 }, { hold: 2, r: 0.66 }, { hold: 3, r: 0.8 }, { hold: 3, r: 0.91 }, { hold: 4, r: 1 },
  ];

  it('爆炸炸死的在冲击环扫到它的那一刻倒：和环的每一帧对得上，越远越晚，最远就是环到头那一帧', () => {
    expect(ringArrival(0, ring, 2)).toBe(0);
    expect(ringArrival(0.3, ring, 2)).toBeCloseTo(2 / 60);
    expect(ringArrival(0.5, ring, 2)).toBeCloseTo(4 / 60);
    expect(ringArrival(0.4, ring, 2)).toBeCloseTo(3 / 60);
    expect(ringArrival(1, ring, 2)).toBeCloseTo(14 / 60);
    expect(ringArrival(1.3, ring, 2)).toBeCloseTo(14 / 60);
    expect(ringArrival(0.5, ring, 1)).toBeLessThan(ringArrival(0.5, ring, 2));
    for (let k = 0; k < 1; k += 0.05) expect(ringArrival(k, ring, 2)).toBeLessThanOrEqual(ringArrival(k + 0.05, ring, 2));
    // 原来按每秒 800 像素算、还被卡帧和慢动作拖住；现在整个爆炸半径都在 1/4 秒内扫完
    expect(ringArrival(1, ring, 2)).toBeLessThan(0.25);
  });

  it('砍死的随机晚 0–3 帧，整帧整帧地晚', () => {
    const seen = new Set<number>();
    for (let i = 0; i < 40; i++) seen.add(Math.round(staggerDelay(i / 40, 3) * 60));
    expect([...seen].sort()).toEqual([0, 1, 2, 3]);
  });

  it('滑一小段：先快后慢，到时间正好停在终点，不会超过', () => {
    expect(slideAt(0, 22, 0.22)).toBe(0);
    expect(slideAt(0.22, 22, 0.22)).toBe(22);
    expect(slideAt(1, 22, 0.22)).toBe(22);
    const a = slideAt(0.05, 22, 0.22);
    const b = slideAt(0.1, 22, 0.22) - a;
    const c = slideAt(0.15, 22, 0.22) - slideAt(0.1, 22, 0.22);
    expect(a).toBeGreaterThan(b);
    expect(b).toBeGreaterThan(c);
  });

  it('尸体：留够时间再一步步消失，最后收走', () => {
    const look = { stay: 3.5, stepSec: 0.1, steps: [0.66, 0.33] };
    expect(corpseAlpha(0, look)).toBe(1);
    expect(corpseAlpha(3.49, look)).toBe(1);
    expect(corpseAlpha(3.55, look)).toBe(0.66);
    expect(corpseAlpha(3.65, look)).toBe(0.33);
    expect(corpseAlpha(3.75, look)).toBe(0);
  });
});

describe('爆炸坑和物件的接地影子', () => {
  const look = { lobes: [3, 6] as [number, number], lobeAmp: 0.13, stretch: [1, 1.3] as [number, number], bowl: 0.36, rim: 0.72, cracks: [4, 8] as [number, number], crackLen: [0.7, 1.3] as [number, number], rays: 9, rayReach: 1.5, rubble: 0.55, rockCell: 4.5, ash: 0.035, dither: 1, tones: 6 };
  const count = (runs: { len: number }[]) => runs.reduce((n, r) => n + r.len, 0);

  it('同一个种子每次一样；换个种子坑就不一样', () => {
    expect(craterRuns(48, 5, 0, look)).toEqual(craterRuns(48, 5, 0, look));
    expect(craterRuns(48, 6, 0, look)).not.toEqual(craterRuns(48, 5, 0, look));
  });

  it('坑里色阶都在范围里、而且用到了好几级（不是一两块平涂）；消失时一块块变少', () => {
    const runs = craterRuns(48, 9, 0, look);
    const tones = new Set(runs.map((r) => r.tone));
    expect([...tones].every((t) => t >= 0 && t < look.tones)).toBe(true);
    expect(tones.size).toBeGreaterThanOrEqual(5);
    const a = count(runs);
    expect(count(craterRuns(48, 9, 0.5, look))).toBeLessThan(a * 0.7);
    expect(count(craterRuns(48, 9, 0.95, look))).toBeLessThan(a * 0.2);
  });

  it('发红的裂缝越往后越短，最后没了', () => {
    const n = [0, 0.5, 1].map((t) => craterGlowRuns(48, 9, t, look).length);
    expect(n[0]).toBeGreaterThan(10);
    expect(n[1]).toBeLessThan(n[0]);
    expect(n[2]).toBe(0);
  });

  it('接地影子：最深那条贴着底边，落影偏右下，碎土在四周', () => {
    const g = { footGrow: 1.15, rx: 0.62, ry: 0.2, dx: 0.1, dy: 0.12, coreRx: 0.46, coreH: 2, dirtReach: 1.5, dirt: 0.5 };
    const runs = groundingRuns(32, 3, g);
    const core = runs.filter((r) => r.tone === 0);
    expect(core.length).toBeGreaterThan(0);
    expect(core.every((r) => r.y >= -1 && r.y <= 2)).toBe(true);
    const shade = runs.filter((r) => r.tone === 1);
    const cx = shade.reduce((s, r) => s + (r.x + r.len / 2) * r.len, 0) / count(shade);
    expect(cx).toBeGreaterThan(0);
    expect(runs.some((r) => r.tone === 2)).toBe(true);
  });
});

describe('被爆炸掀飞', () => {
  const look = { dist: [300, 110] as [number, number], height: [80, 34] as [number, number], sec: [0.62, 0.42] as [number, number], eliteMul: 0.55 };

  it('离爆心越近飞得越远越高；精英重、飞得近；导弹冲刺力度大、飞得远', () => {
    const near = launchFor(0, 1, false, look);
    const far = launchFor(1, 1, false, look);
    expect(near.dist).toBe(300);
    expect(far.dist).toBe(110);
    expect(near.height).toBeGreaterThan(far.height);
    expect(launchFor(0, 1, true, look).dist).toBeCloseTo(300 * 0.55);
    expect(launchFor(0.5, 1.3, false, look).dist).toBeGreaterThan(launchFor(0.5, 1, false, look).dist);
    // 超出范围的按边上算
    expect(launchFor(2, 1, false, look)).toEqual(far);
  });

  it('抛物线：起飞和落地离地都是 0，中间最高；地面上先快后慢，到时间正好落在终点', () => {
    const l = { dist: 200, height: 60, sec: 0.5 };
    expect(launchAt(0, l)).toEqual({ d: 0, h: 0, landed: false });
    const mid = launchAt(0.25, l);
    expect(mid.h).toBeCloseTo(60);
    expect(mid.d).toBeGreaterThan(100);
    expect(launchAt(0.5, l)).toEqual({ d: 200, h: 0, landed: true });
    expect(launchAt(1, l).landed).toBe(true);
    const a = launchAt(0.1, l).d;
    const b = launchAt(0.2, l).d - a;
    expect(a).toBeGreaterThan(b);
  });
});

describe('落地扬尘', () => {
  const look = {
    frames: [
      { hold: 3, grow: 0.6, rise: 0, erode: 0 },
      { hold: 4, grow: 1, rise: 0.2, erode: 0.25 },
      { hold: 7, grow: 1.18, rise: 0.38, erode: 0.78 },
    ],
    puffs: 4, spread: 0.7, squash: 0.6, lead: 0.35, bands: [0.42, 0.68, 1.01] as readonly number[],
  };
  const px = (runs: { len: number }[]) => runs.reduce((n, r) => n + r.len, 0);

  it('同一个种子画出来一样；换种子不一样；超出帧数什么都不画', () => {
    expect(dustRuns(14, 0, 5, 1, look)).toEqual(dustRuns(14, 0, 5, 1, look));
    expect(dustRuns(14, 0, 5, 1, look)).not.toEqual(dustRuns(14, 0, 6, 1, look));
    expect(dustRuns(14, 0, 5, 3, look)).toEqual([]);
  });

  it('扁的（宽比高大），往滑出去的方向偏', () => {
    const runs = dustRuns(14, 0, 5, 0, look);
    const xs = runs.flatMap((r) => [r.x, r.x + r.len - 1]);
    const ys = runs.map((r) => r.y);
    expect(Math.max(...xs) - Math.min(...xs)).toBeGreaterThan((Math.max(...ys) - Math.min(...ys)) * 1.5);
    const mid = (rs: typeof runs) => rs.reduce((n, r) => n + (r.x + r.len / 2) * r.len, 0) / px(rs);
    expect(mid(runs)).toBeGreaterThan(mid(dustRuns(14, Math.PI, 5, 0, look)));
  });

  it('最后一帧被吃掉大半（散开），色阶不超出色板', () => {
    expect(px(dustRuns(14, 0, 5, 2, look))).toBeLessThan(px(dustRuns(14, 0, 5, 1, look)));
    for (let f = 0; f < 3; f++) for (const r of dustRuns(14, 0.7, 5, f, look)) expect(r.tone).toBeLessThan(3);
  });
});

describe('冲击波推开没炸死的', () => {
  const look = { dist: [190, 70] as [number, number], hop: [22, 8] as [number, number], sec: [0.38, 0.26] as [number, number], stunSec: 0.35, eliteMul: 0.45 };

  it('离爆心越近推得越远；精英推得近；导弹冲刺推得远', () => {
    const near = shoveFor(0.1, 1, false, look);
    const far = shoveFor(0.9, 1, false, look);
    expect(near.dist).toBeGreaterThan(far.dist);
    expect(near.hop).toBeGreaterThan(far.hop);
    expect(shoveFor(0.5, 1, true, look).dist).toBeLessThan(shoveFor(0.5, 1, false, look).dist);
    expect(shoveFor(0.5, 1.3, false, look).dist).toBeGreaterThan(shoveFor(0.5, 1, false, look).dist);
    expect(shoveFor(2, 1, false, look).dist).toBeCloseTo(70);
  });

  it('先快后慢滑到底、中间跳起来；滑停后愣一会儿，最后结束', () => {
    const s = shoveFor(0, 1, false, look);
    const a = shoveAt(s.sec * 0.25, s);
    const b = shoveAt(s.sec * 0.5, s);
    expect(a.d).toBeGreaterThan(s.dist * 0.5);
    expect(b.d).toBeGreaterThan(a.d);
    expect(b.h).toBeCloseTo(s.hop);
    expect(shoveAt(0, s)).toMatchObject({ d: 0, h: 0, stunned: false, done: false });
    expect(shoveAt(s.sec + 0.1, s)).toMatchObject({ d: s.dist, h: 0, stunned: true, done: false });
    expect(shoveAt(s.sec + s.stun, s)).toMatchObject({ d: s.dist, done: true });
  });
});

describe('几种死法随机挑', () => {
  it('图编号：第一种是原来那张，之后 _death2、_death3', () => {
    expect(variantId('enemy_cog_rat', '_death', 0)).toBe('enemy_cog_rat_death');
    expect(variantId('enemy_cog_rat_elite', '_death', 1)).toBe('enemy_cog_rat_elite_death2');
    expect(variantId('enemy_cog_rat', '_death', 4)).toBe('enemy_cog_rat_death5');
  });

  it('只有一种就总是它；没挑过时每种都可能；之后不和上一次一样，其余每种都挑得到', () => {
    expect(pickVariant(1, 0, 0.9)).toBe(0);
    expect(new Set([0, 0.25, 0.5, 0.75, 0.99].map((r) => pickVariant(5, -1, r)))).toEqual(new Set([0, 1, 2, 3, 4]));
    for (let last = 0; last < 5; last++) {
      const got = new Set<number>();
      for (let k = 0; k < 40; k++) {
        const i = pickVariant(5, last, k / 40);
        expect(i).not.toBe(last);
        expect(i).toBeGreaterThanOrEqual(0);
        expect(i).toBeLessThan(5);
        got.add(i);
      }
      expect(got.size).toBe(4);
    }
    expect(pickVariant(5, 2, 0.999999)).toBe(4);
  });
});

describe('尸体变灰', () => {
  const look = { steps: [0.45, 0.8, 1] as readonly number[], stepSec: 0.05, bright: 0.6, contrast: 0.7, mid: 110 };

  it('倒地那一刻就开始灰，一步步变，0.15 秒内到全灰、之后一直灰', () => {
    expect(greyStep(-0.01, look)).toBe(-1);
    expect(greyStep(0, look)).toBe(0);
    expect(greyStep(0.06, look)).toBe(1);
    expect(greyStep(0.11, look)).toBe(2);
    expect(greyStep(5, look)).toBe(2);
  });

  it('全灰时三个通道一样（没有颜色），比原来暗；毒绿这种艳色也变灰', () => {
    const [r, g, b] = greyPixel(124, 255, 79, 1, look);
    expect(r).toBe(g);
    expect(g).toBe(b);
    expect(r).toBeLessThan(0.299 * 124 + 0.587 * 255 + 0.114 * 79);
    // 明暗拉平：最亮和最暗之间的差变小
    const hi = greyPixel(255, 255, 255, 1, look)[0];
    const lo = greyPixel(20, 20, 20, 1, look)[0];
    expect(hi - lo).toBeLessThan((255 - 20) * 0.75);
  });

  it('中间那几步在原色和灰之间；k = 0 原样不动', () => {
    expect(greyPixel(200, 60, 40, 0, look)).toEqual([200, 60, 40]);
    const half = greyPixel(200, 60, 40, 0.45, look);
    const full = greyPixel(200, 60, 40, 1, look);
    expect(half[0]).toBeLessThan(200);
    expect(half[0]).toBeGreaterThan(full[0]);
    expect(Math.max(...half) - Math.min(...half)).toBeLessThan(160);
  });
});

describe('连击：挨打才清零', () => {
  it('不会自己断；reset 清零并返回断掉前的数；档位按门槛数', () => {
    const c = new Combo(null);
    for (let i = 0; i < 30; i++) c.kill();
    c.update(100);
    expect(c.count).toBe(30);
    expect(c.reset()).toBe(30);
    expect(c.count).toBe(0);
    const th = [25, 50, 100, 200, 500];
    expect(comboTier(24, th)).toBe(0);
    expect(comboTier(25, th)).toBe(1);
    expect(comboTier(199, th)).toBe(3);
    expect(comboTier(900, th)).toBe(5);
  });

  it('连击炉火：0 不烧，第 1 下有余烬，门槛之间线性涨，封顶', () => {
    const th = [25, 50, 100, 200, 500];
    const lv = [0.1, 0.3, 0.5, 0.7, 0.85, 1];
    expect(comboHeat(0, th, lv)).toBe(0);
    expect(comboHeat(1, th, lv)).toBeCloseTo(0.1);
    expect(comboHeat(25, th, lv)).toBeCloseTo(0.3);
    expect(comboHeat(13, th, lv)).toBeCloseTo(0.2);
    expect(comboHeat(75, th, lv)).toBeCloseTo(0.6);
    expect(comboHeat(500, th, lv)).toBe(1);
    expect(comboHeat(9999, th, lv)).toBe(1);
    // 只涨不跌
    let last = 0;
    for (let c = 0; c <= 600; c++) {
      const h = comboHeat(c, th, lv);
      expect(h).toBeGreaterThanOrEqual(last);
      last = h;
    }
  });
});

describe('机械改造', () => {
  it('每 3 级只抽机械改造；平时不抽；满级不再出', () => {
    const book = new UpgradeBook(UPGRADES);
    const rng = new Rng(3);
    for (let i = 0; i < 30; i++) {
      expect(book.roll(rng, 3, true).every((c) => c.route === 'mod')).toBe(true);
      expect(book.roll(rng).some((c) => c.route === 'mod')).toBe(false);
    }
    const stats = baseStats();
    for (let i = 0; i < 3; i++) book.take('zero', stats);
    expect(stats.zeroLv).toBe(3);
    for (let i = 0; i < 30; i++) expect(book.roll(rng, 3, true).some((c) => c.id === 'zero')).toBe(false);
  });

  it('零档：有改造才能从 1 档降到 0 档；0 档散热；导弹引爆后冲击波回收锁在 3 档', () => {
    const stats = baseStats();
    const d = new Drivetrain(() => stats);
    expect(d.shiftDown()).toBe(false);
    stats.zeroLv = 1;
    expect(d.shiftDown()).toBe(true);
    expect(d.gear).toBe(0);
    d.heat = 50;
    d.update(1);
    expect(d.heat).toBeLessThan(50);
    expect(d.shiftUp()).toBe(true);
    expect(d.gear).toBe(1);
    stats.rocketLv = 3;
    d.heat = 99;
    d.gear = 4;
    expect(d.launch()).toBe(true);
    d.detonate();
    expect(d.gear).toBe(3);
    expect(d.locked).toBe(true);
  });

  it('连锁斩击：下一只在当前目标身后、范围内、没砍过的里面挑最近的', () => {
    const c = [{ x: 100, y: 0 }, { x: 60, y: 5 }, { x: -50, y: 0 }, { x: 300, y: 0 }, { x: 40, y: 80 }];
    expect(chainNext({ x: 0, y: 0 }, 0, c, new Set(), 170, (70 * Math.PI) / 180)).toBe(1);
    expect(chainNext({ x: 0, y: 0 }, 0, c, new Set([1]), 170, (70 * Math.PI) / 180)).toBe(4);
    expect(chainNext({ x: 0, y: 0 }, 0, c, new Set([1]), 170, (45 * Math.PI) / 180)).toBe(0);
    expect(chainNext({ x: 0, y: 0 }, 0, c, new Set([0, 1]), 170, (30 * Math.PI) / 180)).toBe(-1);
    expect(inChainZone({ x: 0, y: 0 }, 0, { x: 150, y: 20 }, 210, (32 * Math.PI) / 180)).toBe(true);
    expect(inChainZone({ x: 0, y: 0 }, 0, { x: 0, y: 150 }, 210, (32 * Math.PI) / 180)).toBe(false);
  });

  it('火力倾斜：2 级起射程越扫越远，到两倍封顶；过热斩击越热出刀越快', () => {
    expect(zeroRange(260, 1.5, 3, 1, 2)).toBe(260);
    expect(zeroRange(260, 1.5, 3, 2, 2)).toBeCloseTo(390);
    expect(zeroRange(260, 9, 3, 3, 2)).toBeCloseTo(520);
    expect(attackIntervalMul(1, 1, false, 0.65, 0.55)).toBe(1);
    expect(attackIntervalMul(2, 0, false, 0.65, 0.55)).toBe(1);
    expect(attackIntervalMul(2, 1, false, 0.65, 0.55)).toBeCloseTo(0.65);
    expect(attackIntervalMul(2, 0.2, true, 0.65, 0.55)).toBe(0.55);
  });

  it('零档射程封顶到画面里：骑士离最近那条边的距离减边距（2026-11-30）', () => {
    const view = { x: 0, y: 0, width: 1280, height: 720 };
    // 骑士在画面正中：上下边最近 360，减 24 = 336；射程 260 没超，照旧
    expect(capToView(260, 640, 360, view, 24)).toBe(260);
    // 火力倾斜撑到 520：封到 336
    expect(capToView(520, 640, 360, view, 24)).toBe(336);
    // 骑士靠右边：离右边 100 → 76
    expect(capToView(520, 1180, 360, view, 24)).toBe(76);
    // 贴边：不会成负的
    expect(capToView(520, 10, 360, view, 24)).toBe(0);
  });

  it('冲击波回收：先扩、停、再缩回 0，然后结束', () => {
    const L = { expandMul: 1.35, expandSec: 0.16, holdSec: 0.22, returnSec: 0.3 };
    expect(recallAt(0, 200, L)?.r).toBeCloseTo(200);
    expect(recallAt(0.2, 200, L)).toEqual({ r: 270, phase: 'hold' });
    expect(recallAt(0.6, 200, L)?.phase).toBe('back');
    expect(recallAt(0.6, 200, L)!.r).toBeLessThan(270);
    expect(recallAt(0.7, 200, L)).toBeNull();
  });
});

describe('世界地图', () => {
  it('村庄 → 三层，每层左右两关（普通 / 精英最多一个），能走到下一层任一关；每关从 0 计时、打到 BOSS 死，最后一层打赢通关', () => {
    let k = 0;
    const rand = () => ((k = (k * 9301 + 49297) % 233280) / 233280);
    const nodes = buildRunMap({ floors: [1, 1, 1], eliteChance: 0.7 }, rand);
    expect(nodes[0].kind).toBe('start');
    expect(nodes.length).toBe(1 + 6);
    expect(nodes[0].next.length).toBe(2);
    for (let f = 1; f <= 3; f++) {
      const row = nodes.filter((n) => n.floor === f);
      expect(row.length).toBe(2);
      expect(row.filter((n) => n.kind === 'elite').length).toBeLessThanOrEqual(1);
      for (const n of row) {
        expect(n.t0).toBe(0);
        expect(n.t1).toBeNull();
        expect(n.last).toBe(f === 3);
        expect(n.next.length).toBe(f === 3 ? 0 : 2);
      }
    }
  });
});

describe('接地影子按美术量的着地圈画', () => {
  it('落影围着着地圈（中心在底边上方），只比它大一点、往右下偏一格', () => {
    const g = { footGrow: 1.15, rx: 0.6, ry: 0.22, dx: 0.06, dy: -0.1, coreRx: 0.5, coreH: 1, dirtReach: 1.2, dirt: 0 };
    const runs = groundingRuns(32, 3, g, { dx: 0, dy: -7.5, rx: 16, ry: 7.5 }).filter((r) => r.tone === 1);
    const ys = runs.map((r) => r.y);
    // 大半在底边上方（被物件挡住），只在底边下面露出几格
    expect(Math.min(...ys)).toBeLessThan(-10);
    expect(Math.max(...ys)).toBeLessThanOrEqual(4);
  });
});

describe('地上的痕迹裁在场地里（2026-11-29）', () => {
  it('不在里面的像素去掉，一条横条可以被切成几段；全在里面的原样', () => {
    const runs = [{ x: -5, y: 0, len: 10, tone: 1 }, { x: 0, y: 3, len: 4, tone: 2 }];
    // 全在里面
    expect(clipRuns(runs, () => true)).toEqual(runs);
    // 全在外面
    expect(clipRuns(runs, () => false)).toEqual([]);
    // 只留左半边（x < 0）：第一条剩左边 5 格，第二条没了
    expect(clipRuns(runs, (x) => x < 0)).toEqual([{ x: -5, y: 0, len: 5, tone: 1 }]);
    // 中间挖掉一段：切成两段，色阶不变
    expect(clipRuns(runs, (x, y) => y > 1 || x < -2 || x > 2)).toEqual([
      { x: -5, y: 0, len: 3, tone: 1 },
      { x: 2, y: 0, len: 3, tone: 1 },
      { x: 0, y: 3, len: 4, tone: 2 },
    ]);
  });

  it('在圆形场地边上炸：坑留在场地里的那一半，场地外一个像素都不剩', () => {
    // 场地是半径 200 的圆（美术像素），坑心正好在边上
    const inside = (x: number, y: number): boolean => Math.hypot(x + 200, y) <= 200;
    const all = craterRuns(40, 5, 0, FEEL.overheatFx.scorch.look);
    const kept = clipRuns(all, inside);
    const area = (rs: { len: number }[]): number => rs.reduce((n, r) => n + r.len, 0);
    expect(area(all)).toBeGreaterThan(500);
    // 留下来的每个像素都在场地里
    for (const r of kept) for (let i = 0; i < r.len; i++) expect(inside(r.x + i + 0.5, r.y + 0.5)).toBe(true);
    // 大约剩一半（坑心在边上）
    expect(area(kept)).toBeGreaterThan(area(all) * 0.3);
    expect(area(kept)).toBeLessThan(area(all) * 0.7);
  });
});

describe('物件的落影背着固定的灯（2026-11-29）', () => {
  const C = { minStrength: 0.1, selfDist: 40, lenMin: 0.7, lenMax: 1.4, squash: 0.7, taper: 0.35, fade: 0.7 };
  const look = { footGrow: 1.15, rx: 0.6, ry: 0.22, dx: 0.06, dy: -0.1, coreRx: 0, coreH: 1, dirtReach: 1.2, dirt: 0 };
  const foot = { dx: 0, dy: -7.5, rx: 16, ry: 7.5 };

  it('往哪倒：背着照到它最亮的那一盏；灯离得越远影子越长', () => {
    const brazier = { x: 0, y: 0, r: 260, a: 0.85 };
    // 物件在灯的右边 → 影子往右；在灯的下面 → 影子往下
    const right = castFrom([brazier], 150, 0, 32, C)!;
    expect(right.dx).toBeCloseTo(1);
    expect(right.dy).toBeCloseTo(0);
    const below = castFrom([brazier], 0, 150, 32, C)!;
    expect(below.dx).toBeCloseTo(0);
    expect(below.dy).toBeCloseTo(1);
    // 两盏灯：听近的、亮的那一盏
    const far = { x: 400, y: 0, r: 260, a: 0.85 };
    expect(castFrom([far, brazier], 150, 0, 32, C)!.dx).toBeCloseTo(1);
    expect(castFrom([far, brazier], 300, 0, 32, C)!.dx).toBeCloseTo(-1);
    // 越远越长，都在 lenMin～lenMax 倍物件高之间
    const near = castFrom([brazier], 60, 0, 32, C)!;
    const edge = castFrom([brazier], 200, 0, 32, C)!;
    expect(edge.len).toBeGreaterThan(near.len);
    expect(near.len).toBeGreaterThanOrEqual(32 * C.lenMin);
    expect(edge.len).toBeLessThanOrEqual(32 * C.lenMax);
  });

  it('没有灯照到、贴着灯、灯太暗：不倒（只留脚下那一圈）', () => {
    const brazier = { x: 0, y: 0, r: 260, a: 0.85 };
    expect(castFrom([], 100, 0, 32, C)).toBeNull();
    expect(castFrom([brazier], 300, 0, 32, C)).toBeNull();
    expect(castFrom([brazier], 20, 0, 32, C)).toBeNull();
    // 灯光最边上那一点点亮度不够
    expect(castFrom([brazier], 250, 0, 32, C)).toBeNull();
    expect(castFrom([{ ...brazier, a: 0.05 }], 100, 0, 32, C)).toBeNull();
  });

  it('画出来：只在背光那一边多出一截，朝着灯的那半边和原来一样', () => {
    const plain = groundingRuns(32, 3, look, foot);
    const ext = (runs: { x: number; y: number; len: number; tone: number }[], tone: number): { l: number; r: number; t: number; b: number; n: number } => {
      const rs = runs.filter((q) => q.tone === tone);
      return { l: Math.min(...rs.map((q) => q.x)), r: Math.max(...rs.map((q) => q.x + q.len)), t: Math.min(...rs.map((q) => q.y)), b: Math.max(...rs.map((q) => q.y)), n: rs.reduce((k, q) => k + q.len, 0) };
    };
    const ring = ext(plain, 1);
    // 不给方向：和原来一模一样，没有第 5 级
    expect(plain.some((q) => q.tone === CAST_TONE)).toBe(false);
    expect(groundingRuns(32, 3, look, foot, null, C)).toEqual(plain);
    // 灯在左边 → 影子往右拖
    const toRight = groundingRuns(32, 3, look, foot, { dx: 1, dy: 0, len: 30 }, C);
    const cr = ext(toRight, CAST_TONE);
    expect(cr.n).toBeGreaterThan(100);
    expect(cr.r).toBeGreaterThan(ring.r + 15);
    // 朝着灯的那半边没有加深的格子
    expect(cr.l).toBeGreaterThanOrEqual(0);
    // 灯在右边 → 影子往左拖
    const toLeft = groundingRuns(32, 3, look, foot, { dx: -1, dy: 0, len: 30 }, C);
    const cl = ext(toLeft, CAST_TONE);
    expect(cl.l).toBeLessThan(ring.l - 15);
    expect(cl.r).toBeLessThanOrEqual(2);
    // 灯在上面 → 影子往下拖，比往两边的短（地面是斜着看的）
    const down = ext(groundingRuns(32, 3, look, foot, { dx: 0, dy: 1, len: 30 }, C), CAST_TONE);
    expect(down.b).toBeGreaterThan(ring.b + 8);
    expect(down.b - ring.b).toBeLessThan(cr.r - ring.r);
  });
});

describe('像素火（NoiseFire）', () => {
  it('不点火就全是 0；点上火有高度、热量在 0–1；同一个种子算出来一样；熄火后慢慢矮下去灭掉', () => {
    const a = new NoiseFire(30, 24, 5);
    const b = new NoiseFire(30, 24, 5);
    for (let i = 0; i < 5; i++) {
      a.step(0, 0, 0.3);
      b.step(0, 0, 0.3);
    }
    expect(a.height()).toBe(0);
    for (let i = 0; i < 40; i++) {
      a.step(1, 12, 0.014, 0.6);
      b.step(1, 12, 0.014, 0.6);
    }
    expect(a.height()).toBeGreaterThan(12);
    let max = 0;
    for (let y = 0; y < 24; y++) for (let x = 0; x < 30; x++) {
      const v = a.at(x, y);
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
      expect(v).toBe(b.at(x, y));
      max = Math.max(max, v);
    }
    expect(max).toBeGreaterThan(0.6);
    const tall = a.height();
    a.step(0, 0, 0.3);
    expect(a.height()).toBeGreaterThan(0);
    for (let i = 0; i < 60; i++) a.step(0, 0, 0.3);
    expect(a.height()).toBe(0);
    expect(tall).toBeGreaterThan(0);
  });
});

describe('零档射击（2026-11-27 改：40/60/100 发、射速线性涨、冷却、急冷）', () => {
  it('fireSec 秒内正好打完，射速越来越快', () => {
    for (const total of [40, 60, 100]) {
      expect(zeroShotsDue(0, total, 3, 3)).toBe(0);
      expect(zeroShotsDue(3, total, 3, 3)).toBe(total);
      expect(zeroShotsDue(5, total, 3, 3)).toBe(total);
      const first = zeroShotsDue(1, total, 3, 3);
      const last = total - zeroShotsDue(2, total, 3, 3);
      expect(last).toBeGreaterThan(first * 2);
      let prev = 0;
      for (let t = 0; t <= 3; t += 0.05) {
        const n = zeroShotsDue(t, total, 3, 3);
        expect(n).toBeGreaterThanOrEqual(prev);
        prev = n;
      }
    }
  });

  const zeroStats = (): PlayerStats => ({ ...baseStats(), zeroLv: 1 });

  it('进 0 档急冷到 0，扫射时不散热', () => {
    const d = new Drivetrain(zeroStats);
    d.heat = 60;
    expect(d.shiftDown()).toBe(true);
    expect(d.gear).toBe(0);
    d.tickZero(0.25);
    expect(d.heat).toBeCloseTo(30, 0);
    d.tickZero(0.3);
    expect(d.heat).toBe(0);
    d.heat = 40;
    d.zeroFiring = true;
    d.update(1);
    expect(d.heat).toBe(40);
    d.zeroFiring = false;
    d.update(1);
    expect(d.heat).toBeLessThan(40);
  });

  it('打完一轮进冷却（MODS.zero.cooldownSec，2026-11-30 起 8 秒），期间 1 档降不到 0 档', () => {
    const d = new Drivetrain(zeroStats);
    d.shiftDown();
    d.shiftUp();
    d.startZeroCooldown();
    expect(d.zeroDenied()).toBe(true);
    expect(d.shiftDown()).toBe(false);
    expect(d.gear).toBe(1);
    expect(d.tickZero(MODS.zero.cooldownSec - 0.1)).toBe(false);
    expect(d.tickZero(0.2)).toBe(true);
    expect(d.zeroDenied()).toBe(false);
    expect(d.shiftDown()).toBe(true);
    expect(d.gear).toBe(0);
  });
});

import { ScoreKeeper, comboMultiplier, endlessScale, killPoints } from '../src/rules/score';
import { SCORE, ENDLESS } from '../src/data/score';
import { cleanName, emptyProgress, endlessUnlocked, enemyKnown, levelEnemies, levelKnown, levelOpen, levelPlayable, recordBest, sanitizeProgress } from '../src/rules/levels';
import { LEVELS } from '../src/data/levels';

describe('分数', () => {
  it('连击越高乘得越多，精英、BOSS 分高', () => {
    expect(comboMultiplier(0, SCORE)).toBe(1);
    expect(comboMultiplier(25, SCORE)).toBeGreaterThan(1);
    expect(comboMultiplier(500, SCORE)).toBe(SCORE.comboMul[SCORE.comboMul.length - 1]);
    expect(killPoints('cog_rat', false, 0, SCORE)).toBe(SCORE.kill.cog_rat);
    expect(killPoints('cog_rat', true, 0, SCORE)).toBe(SCORE.kill.cog_rat * SCORE.eliteMul);
    expect(killPoints('boss', false, 0, SCORE)).toBe(SCORE.boss);
    expect(killPoints('unknown', false, 0, SCORE)).toBe(0);
    const k = new ScoreKeeper(SCORE);
    k.kill('rivet_goblin', false, 100);
    k.clear();
    expect(k.total).toBe(Math.round(SCORE.kill.rivet_goblin * comboMultiplier(100, SCORE)) + SCORE.clear);
  });

  it('无尽模式越久越难，到封顶为止', () => {
    const a = endlessScale(0, 32, 760, ENDLESS);
    const b = endlessScale(5, 32, 760, ENDLESS);
    const c = endlessScale(500, 32, 760, ENDLESS);
    expect(a.hpMul).toBe(1);
    expect(b.hpMul).toBeGreaterThan(a.hpMul);
    expect(b.maxRate).toBeGreaterThan(a.maxRate);
    expect(c.maxRate).toBe(ENDLESS.rateCap);
    expect(c.maxAlive).toBe(ENDLESS.aliveCap);
    expect(c.eliteEvery).toBe(ENDLESS.eliteMinSec);
  });
});

describe('关卡解锁和图鉴', () => {
  it('教学关、第一关一开始能玩，打通一关解锁下一关', () => {
    const p = emptyProgress();
    expect(levelPlayable(0, p)).toBe(true);
    expect(levelPlayable(1, p)).toBe(true);
    expect(levelPlayable(2, p)).toBe(false);
    p.cleared.push(1);
    expect(levelPlayable(2, p)).toBe(true);
    expect(levelPlayable(3, p)).toBe(false);
    expect(endlessUnlocked(1, p)).toBe(true);
    expect(endlessUnlocked(2, p)).toBe(false);
  });

  it('封起来的关（第三关）打通了第二关、openUpTo 放开了也锁着，也不借别的关的场地', () => {
    const p = emptyProgress();
    p.cleared.push(0, 1, 2);
    expect(levelOpen(3, true, 3, p)).toBe(false);
    expect(levelOpen(3, false, 0, p)).toBe(true);
    expect(levelOpen(2, false, 2, emptyProgress())).toBe(true);
    expect(levelOpen(2, false, 0, emptyProgress())).toBe(false);
    const third = LEVELS.find((l) => l.id === 3)!;
    expect(third.sealed).toBe(true);
    expect(third.map).toBeNull();
    expect(third.grade).toBeUndefined();
    expect(LEVELS.filter((l) => !l.sealed).every((l) => l.map !== null)).toBe(true);
  });

  it('进过关卡才显示信息，杀过才解锁敌人；最高分只记更高的', () => {
    const p = emptyProgress();
    expect(levelKnown(1, p)).toBe(false);
    p.entered.push(1);
    expect(levelKnown(1, p)).toBe(true);
    expect(enemyKnown('cog_rat', p)).toBe(false);
    p.kills.cog_rat = 3;
    expect(enemyKnown('cog_rat', p)).toBe(true);
    expect(recordBest(p, 1, 'normal', 500)).toBe(true);
    expect(recordBest(p, 1, 'normal', 300)).toBe(false);
    expect(p.best['1:normal']).toBe(500);
  });

  it('坏存档补成空的，名字只留大写字母数字', () => {
    const p = sanitizeProgress({ entered: [1, 'x', 2.5], kills: { a: -1, b: 4 }, name: 'jack<script>y!!' });
    expect(p.entered).toEqual([1]);
    expect(p.kills).toEqual({ b: 4 });
    expect(p.name).toBe('JACKSCRIPTY');
    expect(sanitizeProgress(null)).toEqual(emptyProgress());
    expect(cleanName('  a  b  c d e f g h i  ')).toBe('A B C D E F');
  });

  it('一关会刷哪些怪：按这一关的时间线算', () => {
    const E = { a: { appearAt: 0, weight: 1 }, b: { appearAt: 30, weight: 1, fadeTo: 360 }, c: { appearAt: 700, weight: 1 }, d: { appearAt: 0, weight: 0 } };
    expect(levelEnemies(0, 600, E)).toEqual(['a', 'b']);
    expect(levelEnemies(400, 600, E)).toEqual(['a', 'c']);
  });
});

import { Serpent, Trail } from '../src/rules/serpent';
import { SERPENT } from '../src/data/balance';

describe('污泥巨蛇', () => {
  const arena = { cx: 0, cy: 0, r: 2800 };
  const rnd = () => 0.3;

  it('路：按走过的距离取点，路不够长算在洞里', () => {
    const t = new Trail({ x: 0, y: 0 }, 3, 1000);
    for (let x = 1; x <= 100; x++) t.push({ x, y: 0 });
    expect(t.total).toBeCloseTo(100, 5);
    const p = t.at(30);
    expect(p.x).toBeCloseTo(70, 5);
    expect(p.over).toBe(false);
    expect(t.at(150).over).toBe(true);
  });

  it('从洞里一节节游出来，整条出来才开始打', () => {
    const s = new Serpent(SERPENT, { x: 0, y: 0 }, 0, arena);
    expect(s.segs.every((g) => g.submerged)).toBe(true);
    let emerged = false;
    for (let i = 0; i < 60 * 30 && !emerged; i++) emerged = s.update(1 / 60, 1500, 0, rnd).some((e) => e.type === 'emerged');
    expect(emerged).toBe(true);
    expect(s.segs.every((g) => !g.submerged)).toBe(true);
    // 相邻两节距离接近 spacing（身体是沿着路排的）
    const d = Math.hypot(s.segs[3].x - s.segs[4].x, s.segs[3].y - s.segs[4].y);
    expect(d).toBeGreaterThan(SERPENT.spacing * 0.6);
    expect(d).toBeLessThan(SERPENT.spacing * 1.05);
  });

  // 出场时骑士在哪（相对场地中心）、朝哪边跑；洞在他前方 holeDy
  const holeFor = (kx: number, ky: number, deg: number): { x: number; y: number } => {
    const a = (deg * Math.PI) / 180;
    return { x: kx + Math.cos(a) * SERPENT.holeDy, y: ky + Math.sin(a) * SERPENT.holeDy };
  };

  it('出场先绕整个场地一圈：不朝骑士去，贴着场地边绕回出洞的方位，再回来找他才开打', () => {
    const cases: [number, number, number][] = [[0, 0, 0], [0, -700, -90], [0, -700, 90], [1500, 0, 0], [1500, 0, 180], [1500, 0, -90], [-900, 1200, 45]];
    for (const [kx, ky, deg] of cases) {
      const hole = holeFor(kx, ky, deg);
      const s = new Serpent(SERPENT, hole, Math.atan2(ky - hole.y, kx - hole.x), arena, true);
      const R = s.lapRadius;
      expect(R).toBeGreaterThan(arena.r * 0.7);
      let t = 0;
      let emerged = -1;
      let turned = 0;
      let prev = Math.atan2(s.y, s.x);
      let nearEarly = Infinity;
      let onRingAt = -1;
      for (let i = 0; i < 60 * 60 && emerged < 0; i++) {
        const lapping = s.lapping;
        // 骑士站着不动
        if (s.update(1 / 60, kx, ky, rnd).some((e) => e.type === 'emerged')) emerged = t;
        t += 1 / 60;
        const dc = Math.hypot(s.x, s.y);
        if (t < 2) nearEarly = Math.min(nearEarly, Math.hypot(s.x - kx, s.y - ky));
        if (lapping) {
          let d = Math.atan2(s.y, s.x) - prev;
          if (d > Math.PI) d -= Math.PI * 2;
          if (d < -Math.PI) d += Math.PI * 2;
          turned += d;
          prev = Math.atan2(s.y, s.x);
          if (onRingAt < 0 && dc > R - 80) onRingAt = t;
          // 贴上圈以后就一直贴着场地边走，不往里拐、不出场地
          if (onRingAt > 0 && t > onRingAt + 1.5) {
            expect(dc).toBeGreaterThan(R - 90);
            expect(dc).toBeLessThan(R + 130);
          }
        }
        // 绕圈、往回走的时候都还没开打
        if (emerged < 0) expect(s.mode).toBe('emerge');
      }
      // 头两秒蛇头离他远远的（原来 0.9 秒就撞到他身上）
      expect(nearEarly).toBeGreaterThan(250);
      // 真的贴着场地边绕了一整圈
      expect(onRingAt).toBeGreaterThan(0);
      expect(Math.abs(turned)).toBeGreaterThan(Math.PI * 2 * 0.98);
      // 从破土到开打十几秒（照出洞的速度绕要三十多秒）
      expect(emerged).toBeGreaterThan(9);
      expect(emerged).toBeLessThan(20);
      // 开打时已经回到他附近，整条都出来了
      expect(Math.hypot(s.x - kx, s.y - ky)).toBeLessThan(SERPENT.lap.backDist + 40);
      expect(s.segs.every((g) => !g.submerged)).toBe(true);
      expect(s.mode).toBe('roam');
    }
  });

  it('出场绕圈永远不把骑士围住：他身边 1000 像素里的蛇身，从他那看过去至少空着小半圈', () => {
    // 2026-11-29 Jacky：「永远不要绕骑士一圈，你绕骑士一圈，他根本就出不去，他不死了吗？」
    const R = arena.r - SERPENT.lap.margin;
    const cases: [number, number, number][] = [[0, 0, 0], [0, -700, 90], [1500, 0, 180], [R, 0, 90], [R - 300, 0, 0], [-900, 1200, 45]];
    for (const [kx, ky, deg] of cases) {
      const hole = holeFor(kx, ky, deg);
      const hc = Math.hypot(hole.x, hole.y);
      const cl = hc > arena.r - 400 ? (arena.r - 400) / hc : 1;
      const s = new Serpent(SERPENT, { x: hole.x * cl, y: hole.y * cl }, 0, arena, true);
      let worst = Math.PI * 2;
      let done = false;
      for (let i = 0; i < 60 * 60 && !done; i++) {
        done = s.update(1 / 60, kx, ky, rnd).some((e) => e.type === 'emerged');
        const angs = [{ x: s.x, y: s.y }, ...s.segs.filter((g) => !g.submerged)]
          .filter((p) => Math.hypot(p.x - kx, p.y - ky) < 1000)
          .map((p) => Math.atan2(p.y - ky, p.x - kx))
          .sort((a, b) => a - b);
        if (angs.length < 2) continue;
        let gap = angs[0] + Math.PI * 2 - angs[angs.length - 1];
        for (let j = 1; j < angs.length; j++) gap = Math.max(gap, angs[j] - angs[j - 1]);
        worst = Math.min(worst, gap);
      }
      expect(done).toBe(true);
      // 最大的空档至少 150°（绕骑士一圈的那一版只剩 40° 左右）
      expect(worst).toBeGreaterThan((150 * Math.PI) / 180);
    }
  });

  it('出场绕圈时骑士正好在场地边上：离他近了就慢下来，绕回他附近就停，不从画面外高速碾过去', () => {
    const R = arena.r - SERPENT.lap.margin;
    const kx = R;
    const ky = 0;
    const hole = holeFor(kx, ky, 90);
    const s = new Serpent(SERPENT, hole, 0, arena, true);
    let t = 0;
    let emerged = -1;
    let px = s.x;
    let py = s.y;
    let fast = 0;
    let minLate = Infinity;
    for (let i = 0; i < 60 * 60 && emerged < 0; i++) {
      if (s.update(1 / 60, kx, ky, rnd).some((e) => e.type === 'emerged')) emerged = t;
      t += 1 / 60;
      const v = Math.hypot(s.x - px, s.y - py) * 60;
      px = s.x;
      py = s.y;
      const dk = Math.hypot(s.x - kx, s.y - ky);
      fast = Math.max(fast, v);
      // 离他 backDist 以内不快过出洞的速度
      if (dk <= SERPENT.lap.backDist) expect(v).toBeLessThanOrEqual(SERPENT.emergeSpeed * 1.02);
      // 出洞那几秒过后，绕回来的时候不贴到他身上
      if (t > 6) minLate = Math.min(minLate, dk);
    }
    // 离他远的时候确实跑得快
    expect(fast).toBeGreaterThan(SERPENT.lap.speed * 0.9);
    expect(emerged).toBeGreaterThan(9);
    expect(emerged).toBeLessThan(25);
    expect(minLate).toBeGreaterThan(SERPENT.lap.backDist - 40);
  });

  it('出场绕圈时骑士一直追着蛇头跑：最多 maxSec 秒，不会一直绕下去', () => {
    const hole = holeFor(0, -700, -90);
    const s = new Serpent(SERPENT, hole, 0, arena, true);
    let t = 0;
    let emerged = false;
    for (; t < 80 && !emerged; t += 1 / 60) emerged = s.update(1 / 60, s.x + 300, s.y, rnd).some((e) => e.type === 'emerged');
    expect(emerged).toBe(true);
    expect(t).toBeLessThan(SERPENT.lap.maxSec + 3);
  });

  it('打爆一半变狂暴，全打爆进 final；打废的空壳留在原位，不补位', () => {
    const s = new Serpent(SERPENT, { x: 0, y: 0 }, 0, arena);
    for (let i = 0; i < 60 * 30; i++) s.update(1 / 60, 1500, 0, rnd);
    const before = s.segs[13].d;
    for (let i = 0; i < 7; i++) s.killSeg(i);
    for (let i = 0; i < 120; i++) s.update(1 / 60, 1500, 0, rnd);
    expect(s.phase2).toBe(true);
    expect(s.segs[13].d).toBeCloseTo(before, 3);
    expect(s.tailD()).toBeCloseTo(before, 3);
    let fin = false;
    for (let i = 7; i < 14; i++) s.killSeg(i);
    for (let i = 0; i < 3 && !fin; i++) fin = s.update(1 / 60, 1500, 0, rnd).some((e) => e.type === 'final');
    expect(fin).toBe(true);
    expect(s.speed()).toBeGreaterThan(SERPENT.finalSpeed);
  });

  // 打到狂暴、等到盘绕转完那一刻（骑士在原地兜圈：1 档每秒 150，圈半径 70）
  const coiled = (dead: number[]): { s: Serpent; step: () => string[]; knight: () => { x: number; y: number }; gap: () => number } => {
    let seed = 7;
    const rand = (): number => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
    const s = new Serpent(SERPENT, { x: 600, y: 0 }, Math.PI, arena);
    let ka = 0;
    const knight = (): { x: number; y: number } => ({ x: Math.cos(ka) * 70, y: Math.sin(ka) * 70 });
    const step = (): string[] => {
      ka += 150 / 70 / 60;
      const k = knight();
      return s.update(1 / 60, k.x, k.y, rand).map((e) => e.type);
    };
    // 骑士身边 1000 像素里的蛇身（蛇头、体节、空壳都算，玩家看到的就是这些），从他那看过去最大的空档有多少度
    const gap = (): number => {
      const k = knight();
      const angs = [{ x: s.x, y: s.y }, ...s.segs]
        .filter((q) => Math.hypot(q.x - k.x, q.y - k.y) < 1000)
        .map((q) => Math.atan2(q.y - k.y, q.x - k.x))
        .sort((a, b) => a - b);
      if (angs.length < 2) return 360;
      let g = angs[0] + Math.PI * 2 - angs[angs.length - 1];
      for (let j = 1; j < angs.length; j++) g = Math.max(g, angs[j] - angs[j - 1]);
      return (g * 180) / Math.PI;
    };
    for (let i = 0; i < 60 * 12; i++) step();
    for (const i of dead) s.killSeg(i);
    let coil = false;
    for (let i = 0; i < 60 * 60 && !coil; i++) coil = step().includes('coil');
    expect(coil).toBe(true);
    let un = false;
    for (let i = 0; i < 60 * (SERPENT.coil.sec + 1) && !un; i++) un = step().includes('uncoil');
    expect(un).toBe(true);
    expect(s.mode).toBe('uncoil');
    return { s, step, knight, gap };
  };

  it('狂暴盘绕转完要松开：蛇头背着骑士往外游开，缺口不再往里收，这一段不出招', () => {
    // 2026-11-29 Jacky：「巨蛇缠绕的问题就是在结束之后巨蛇没有给玩家让出一条冲出的道路」
    const R = SERPENT.coil.release;
    for (const dead of [[0, 1, 2, 3, 4, 5, 6], [0, 2, 4, 6, 8, 10, 12], [7, 8, 9, 10, 11, 12, 13]]) {
      const { s, step, knight, gap } = coiled(dead);
      const headD = (): number => Math.hypot(s.x - knight().x, s.y - knight().y);
      const gap0 = gap();
      // 转的时候本来就没围死
      expect(gap0).toBeGreaterThan(150);
      let t = 0;
      let roamAt = -1;
      let minGap = gap0;
      let far = headD();
      let gapAt4 = 0;
      for (let i = 0; i < 60 * 4; i++) {
        const was = s.mode;
        const ev = step();
        t += 1 / 60;
        const attack = ev.some((e) => e === 'aimLunge' || e === 'lunge' || e === 'aimSpit' || e === 'spit' || e === 'coil');
        // 松开的时候不出招；回头以后也要等一会儿
        if (was === 'uncoil') expect(attack).toBe(false);
        if (roamAt < 0 && s.mode !== 'uncoil') roamAt = t;
        else if (roamAt >= 0 && t - roamAt < R.attackDelaySec - 2 / 60) expect(attack).toBe(false);
        minGap = Math.min(minGap, gap());
        far = Math.max(far, headD());
        gapAt4 = gap();
      }
      // 一两秒就游开了，游到离骑士 dist 以外
      expect(roamAt).toBeGreaterThan(0.5);
      expect(roamAt).toBeLessThanOrEqual(R.maxSec + 0.05);
      expect(far).toBeGreaterThanOrEqual(R.dist - 5);
      // 缺口一直开着（原来转完 3 秒里从 187° 缩到 76°，蛇头贴到 170 像素），之后越开越大
      expect(minGap).toBeGreaterThan(150);
      expect(gapAt4).toBeGreaterThan(gap0);
    }
  });

  it('盘绕松开时骑士一直追着蛇头：最多 maxSec 秒就回头，不会一直往外游', () => {
    const { s } = coiled([0, 2, 4, 6, 8, 10, 12]);
    let t = 0;
    for (; t < 10 && s.mode === 'uncoil'; t += 1 / 60) s.update(1 / 60, s.x + 200, s.y, rnd);
    expect(s.mode).not.toBe('uncoil');
    expect(t).toBeLessThanOrEqual(SERPENT.coil.release.maxSec + 0.05);
  });

  it('扑咬：先预警，再沿直线冲；一直待在场地里', () => {
    const s = new Serpent(SERPENT, { x: 0, y: 0 }, 0, arena);
    const seen: string[] = [];
    for (let i = 0; i < 60 * 60; i++) {
      for (const e of s.update(1 / 60, 600, 200, rnd)) seen.push(e.type);
      expect(Math.hypot(s.x, s.y)).toBeLessThanOrEqual(arena.r + 1e-6);
    }
    const a = seen.indexOf('aimLunge');
    expect(a).toBeGreaterThanOrEqual(0);
    expect(seen.indexOf('lunge', a)).toBeGreaterThan(a);
    expect(seen).toContain('spit');
  });
});

import { potionChance } from '../src/rules/potion';
import { POTION, MODS } from '../src/data/balance';
import { MAP } from '../src/data/map';

describe('2026-11-29 难度：第一关伤害、BOSS 血量、零档打 BOSS、血瓶', () => {
  it('血瓶：普通怪按能量算，精英不再必掉、但比普通怪更容易掉', () => {
    expect(potionChance(false, 5, { perEnergy: 0.01, eliteChance: 0.6 })).toBeCloseTo(0.05);
    expect(potionChance(true, 5, { perEnergy: 0.01, eliteChance: 0.6 })).toBeCloseTo(1 - 0.95 * 0.4);
    expect(potionChance(true, 0, POTION)).toBeLessThan(1);
    expect(potionChance(false, 1000, POTION)).toBe(1);
    expect(POTION.perEnergy).toBeLessThan(0.015);
  });

  it('第一关小怪伤害加了、BOSS 血加了；第二关没动；零档打 BOSS 减半', () => {
    expect(MAP.difficulty[0].dmgMul).toBeGreaterThan(1);
    expect(MAP.difficulty[1].dmgMul).toBe(1);
    expect(MAP.difficulty[0].bossHpMul).toBeGreaterThan(1);
    // 2026-11-29 第二次：所有 BOSS 血量翻倍
    expect(MAP.difficulty.map((d) => d.bossHpMul)).toEqual([3, 1.6, 2.4]);
    expect(MODS.zero.bossDamageMul).toBe(0.25);
  });
});

import { hitPush } from '../src/rules/feel';

describe('打击感第三轮：挨刀推开、踉跄（2026-11-29）', () => {
  it('击退比怪追骑士快得多，轻的推得远、踉跄久，重的、精英几乎不动；爆炸那种 knock 0 不推', () => {
    const T = FEEL.target;
    const rat = hitPush(T.knockback, ENEMIES.cog_rat.knockMul!, false, T.staggerSec, T.eliteKnock);
    const boar = hitPush(T.knockback, ENEMIES.iron_boar.knockMul!, false, T.staggerSec, T.eliteKnock);
    const eliteRat = hitPush(T.knockback, ENEMIES.cog_rat.knockMul!, true, T.staggerSec, T.eliteKnock);
    // 原来 90，比齿轮鼠追人的 105 还慢；现在轻的怪初速要明显超过它追人的速度
    expect(rat.speed).toBeGreaterThan(ENEMIES.cog_rat.speed * 2);
    expect(boar.speed).toBeLessThan(rat.speed / 2);
    expect(rat.stagger).toBeGreaterThan(boar.stagger);
    expect(eliteRat.speed).toBeLessThan(rat.speed);
    expect(hitPush(0, 1, false, T.staggerSec, T.eliteKnock)).toEqual({ speed: 0, stagger: 0 });
  });

  it('闪白比刀光最亮那几帧长（3 帧 → 6 帧）', () => {
    expect(FEEL.target.flash).toBeGreaterThan(5 / 60);
  });
});

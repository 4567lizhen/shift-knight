import { describe, expect, it } from 'vitest';
import { ENEMIES, GEARS, HOUND, HOUND_RUSH } from '../src/data/balance';
import { levelEnemies } from '../src/rules/levels';
import { houndStep, RushClock, rushAhead, rushAngle, rushOrigin, rushSize, rushTime, type HoundState, type RushEvent } from '../src/rules/rush';
import { wrapAngle } from '../src/rules/geometry';

/** 按 dt 一步步推钟，收集所有事件和发生的时间 */
function run(clock: RushClock, from: number, to: number, endless: boolean, dt = 1 / 60): (RushEvent & { t: number })[] {
  const out: (RushEvent & { t: number })[] = [];
  for (let t = from; t <= to; t += dt) for (const ev of clock.update(t, endless)) out.push({ ...ev, t });
  return out;
}

describe('群袭的钟（第一关猛犬）', () => {
  it('普通模式：0:45、1:45、2:45、3:45 各嚎一次，嚎完 warnSec 秒窜出来，之后不再来', () => {
    const evs = run(new RushClock(HOUND_RUSH), 0, 300, false);
    const warns = evs.filter((e) => e.kind === 'warn');
    const bursts = evs.filter((e) => e.kind === 'burst');
    expect(warns.map((e) => Math.round(e.t))).toEqual([45, 105, 165, 225]);
    expect(bursts).toHaveLength(4);
    for (let i = 0; i < 4; i++) {
      expect(bursts[i].index).toBe(warns[i].index);
      expect(bursts[i].t - warns[i].t).toBeCloseTo(HOUND_RUSH.warnSec, 1);
    }
  });

  it('无尽模式：用完 at 以后每 60 秒一群，一群越来越大、封顶', () => {
    expect(rushTime(HOUND_RUSH, 4, false)).toBeNull();
    expect(rushTime(HOUND_RUSH, 4, true)).toBe(285);
    expect(rushTime(HOUND_RUSH, 6, true)).toBe(405);
    expect([0, 3, 4, 5, 6, 7, 20].map((i) => rushSize(HOUND_RUSH, i))).toEqual([8, 8, 10, 12, 14, 16, 16]);
    const evs = run(new RushClock(HOUND_RUSH), 0, 420, true);
    expect(evs.filter((e) => e.kind === 'warn').map((e) => Math.round(e.t))).toEqual([45, 105, 165, 225, 285, 345, 405]);
  });

  it('跳时间（调试 ?t=、打完 BOSS 接无尽）：过了好一阵的群不补', () => {
    const clock = new RushClock(HOUND_RUSH);
    expect(clock.update(200, false)).toEqual([]);
    // 下一群是 225（出口不提前裂开时，裂开和窜出来同一帧、裂开在前）
    expect(run(clock, 200, 230, false).map((e) => e.kind)).toEqual(['warn', 'open', 'burst']);
    // 普通模式打完 BOSS 在第 320 秒接无尽：285 那群已经过了，不补；下一群 345
    const evs = run(clock, 320, 350, true);
    expect(evs.filter((e) => e.kind === 'warn').map((e) => Math.round(e.t))).toEqual([345]);
  });

  it('出口提前 openLead 秒裂开，窜出来的时刻不变；提前量超过 warnSec 按 warnSec 算', () => {
    const evs = run(new RushClock(HOUND_RUSH, 0.43), 0, 60, false);
    const at = (k: string) => evs.find((e) => e.kind === k)!.t;
    expect(evs.map((e) => e.kind)).toEqual(['warn', 'open', 'burst']);
    expect(at('burst') - at('warn')).toBeCloseTo(HOUND_RUSH.warnSec, 1);
    expect(at('burst') - at('open')).toBeCloseTo(0.43, 1);
    // 提前量比嚎到窜出来还长：嚎的同一帧就裂开
    const late = run(new RushClock(HOUND_RUSH, 99), 0, 60, false);
    expect(late.find((e) => e.kind === 'open')!.t).toBeCloseTo(late.find((e) => e.kind === 'warn')!.t, 6);
  });
});

describe('出口定在哪（提前裂开时）', () => {
  it('按骑士 lead 秒后的位置往后 dist 定：直线跑的骑士在狗窜出来时离出口还是 dist', () => {
    const v = GEARS[1].speed;
    const lead = 0.43;
    const ahead = rushAhead(0, 0, v, 0, lead);
    const o = rushOrigin(ahead.x, ahead.y, Math.PI, HOUND_RUSH, () => 1e9);
    // lead 秒后骑士到了 (v·lead, 0)
    expect(Math.hypot(o.x - v * lead, o.y)).toBeCloseTo(HOUND_RUSH.dist, 6);
  });
});

describe('群袭从哪来', () => {
  it('在骑士跑的方向的正后方左右 behindSpread 以内', () => {
    for (const heading of [0, 1, -2, 3]) {
      for (const u of [0, 0.25, 0.5, 0.75, 1]) {
        const a = rushAngle(heading, u, HOUND_RUSH.behindSpread);
        const off = Math.abs(wrapAngle(a - (heading + Math.PI)));
        expect(off).toBeLessThanOrEqual(HOUND_RUSH.behindSpread + 1e-9);
      }
    }
  });

  it('出口离墙不够就转个方向；离骑士 dist', () => {
    // 圆场地，半径 1000，骑士贴着东边的墙，狗本来要从东边（墙外）来
    const clearance = (x: number, y: number) => 1000 - Math.hypot(x, y);
    const o = rushOrigin(900, 0, 0, HOUND_RUSH, clearance);
    expect(clearance(o.x, o.y)).toBeGreaterThanOrEqual(HOUND_RUSH.wallMargin);
    expect(Math.hypot(o.x - 900, o.y)).toBeCloseTo(HOUND_RUSH.dist, 6);
    // 场地中间：照原方向
    const m = rushOrigin(0, 0, 1, HOUND_RUSH, clearance);
    expect(m.angle).toBeCloseTo(1, 9);
  });
});

describe('猛犬怎么跑', () => {
  const fresh = (dir = 0): HoundState => ({ state: 'walk', stateT: 0, dir });

  it('冲刺速度在 2 档和 3 档之间（挂 2 档甩不掉，3 档能拉开），浮动以后也是', () => {
    const lo = HOUND.sprintSpeed * (1 - HOUND.speedJitter);
    const hi = HOUND.sprintSpeed * (1 + HOUND.speedJitter);
    expect(lo).toBeGreaterThan(GEARS[1].speed);
    // 最快的那只也只是和 3 档差不多：3 档一直跑不会被大部分追上
    expect(HOUND.sprintSpeed).toBeLessThan(GEARS[2].speed);
    expect(hi).toBeLessThan(GEARS[3].speed);
  });

  it('冲 sprintSec 秒后跑累，变慢', () => {
    const s = fresh();
    const dt = 1 / 60;
    let t = 0;
    let v = houndStep(s, HOUND, dt, 0, 0);
    expect(s.state).toBe('sprint');
    expect(v.speed).toBeCloseTo(HOUND.sprintSpeed, 6);
    while (s.state === 'sprint') {
      v = houndStep(s, HOUND, dt, 0, 0);
      t += dt;
    }
    expect(t).toBeCloseTo(HOUND.sprintSec, 1);
    expect(v.speed).toBeCloseTo(HOUND.tiredSpeed, 6);
  });

  it('冲刺时转弯有惯性：骑士突然到了身后，一帧转不过去', () => {
    const s = fresh(0);
    houndStep(s, HOUND, 1 / 60, 0, 0);
    houndStep(s, HOUND, 1 / 60, Math.PI * 0.9, 0);
    expect(Math.abs(s.dir)).toBeCloseTo((HOUND.sprintTurn * 1) / 60, 6);
  });

  it('挂 2 档直线跑：dist 外窜出来的狗大约 6 秒追上；3 档在冲刺结束前追不上', () => {
    const catchAt = (knightSpeed: number): number | null => {
      // 一维：狗在骑士后面 dist（显形那一下慢走不算），各自直线跑
      let gap = HOUND_RUSH.dist;
      const s = fresh();
      for (let t = 0; t < 12; t += 1 / 60) {
        const v = houndStep(s, HOUND, 1 / 60, 0, 0);
        gap -= (v.vx - knightSpeed) / 60;
        if (gap <= ENEMIES.hound.radius + 22) return t;
      }
      return null;
    };
    const g2 = catchAt(GEARS[1].speed);
    expect(g2).not.toBeNull();
    expect(g2!).toBeGreaterThan(5);
    expect(g2!).toBeLessThan(HOUND.sprintSec);
    expect(catchAt(GEARS[2].speed)).toBeNull();
  });
});

describe('猛犬只成群来', () => {
  it('平时的刷怪不刷它（权重 0），关卡选择照样列出来', () => {
    expect(ENEMIES.hound.weight).toBe(0);
    expect(levelEnemies(0, 600, ENEMIES)).toContain('hound');
    expect(levelEnemies(0, 600, ENEMIES)).not.toContain('dummy');
  });
});

import { describe, expect, it } from 'vitest';
import { SERPENT } from '../src/data/balance';
import { BURROW } from '../src/data/burrow';
import { ceilingChunk, erupt, fallRate, lockHole, rimY, shakeFloor, sinkAt, stepChunks, type Chunk } from '../src/rules/burrow';
import { Rng } from '../src/rules/rng';
import { Serpent } from '../src/rules/serpent';

const rnd = (seed = 7): (() => number) => {
  const r = new Rng(seed);
  return () => r.next();
};

describe('巨蛇破土出场（2026-11-29）', () => {
  it('洞口定下来时往前多放骑士这段时间会跑的路：一直往前跑的话，破土时洞还在前方 holeDy', () => {
    const speed = 240;
    const p = lockHole(1000, 1000, 0, speed, SERPENT.holeDy, BURROW.lockSec);
    // 破土那一刻骑士跑到了 1000 + speed × lockSec
    expect(p.x - (1000 + speed * BURROW.lockSec)).toBeCloseTo(SERPENT.holeDy);
    expect(p.y).toBeCloseTo(1000);
    // 站着不动：就在前方 holeDy
    expect(lockHole(0, 0, Math.PI / 2, 0, 380, 0.8).y).toBeCloseTo(380);
  });

  it('一节出洞：刚露头时沉得最深，沿着路越走越浅，走完就到地面；先快后慢', () => {
    const R = BURROW.rise.seg;
    expect(sinkAt(-10, R)).toBe(R.depth);
    expect(sinkAt(0, R)).toBe(R.depth);
    expect(sinkAt(R.len, R)).toBe(0);
    expect(sinkAt(R.len * 2, R)).toBe(0);
    let prev: number = R.depth;
    for (let d = 10; d < R.len; d += 10) {
      const s = sinkAt(d, R);
      expect(s).toBeLessThan(prev);
      prev = s;
    }
    // 走到一半已经升了一大半
    expect(sinkAt(R.len / 2, R)).toBeLessThan(R.depth * 0.3);
  });

  it('洞口前沿：正中最靠下，往两边收到洞心的高度', () => {
    const hole = { x: 500, y: 300, rx: 130, ry: 72 };
    expect(rimY(500, hole)).toBeCloseTo(372);
    expect(rimY(500 + 130, hole)).toBeCloseTo(300);
    expect(rimY(9999, hole)).toBeCloseTo(300);
    expect(rimY(560, hole)).toBeGreaterThan(300);
    expect(rimY(560, hole)).toBeLessThan(372);
  });

  it('整屏晃动：预警里越来越强，破土后保持一阵再收到 0', () => {
    const S = BURROW.shake;
    const rs = SERPENT.rumbleSec;
    expect(shakeFloor(-rs - 1, rs, S)).toBe(0);
    expect(shakeFloor(-rs, rs, S)).toBeCloseTo(S.rumbleFrom);
    expect(shakeFloor(-0.001, rs, S)).toBeCloseTo(S.rumbleTo, 2);
    let prev = 0;
    for (let t = -rs; t < 0; t += 0.1) {
      const v = shakeFloor(t, rs, S);
      expect(v).toBeGreaterThanOrEqual(prev);
      prev = v;
    }
    expect(shakeFloor(S.holdSec * 0.5, rs, S)).toBe(S.hold);
    expect(shakeFloor(S.holdSec + S.fadeSec * 0.5, rs, S)).toBeCloseTo(S.hold * 0.5);
    expect(shakeFloor(S.holdSec + S.fadeSec + 0.1, rs, S)).toBe(0);
    // 破土那一下比平时的上限（1）还高
    expect(S.peak).toBeGreaterThan(1);
  });

  it('天花板落石：预警里越掉越多，破土后慢慢变少，蛇出完就停', () => {
    const F = BURROW.fall;
    const rs = SERPENT.rumbleSec;
    expect(fallRate(-rs, rs, F)).toBeCloseTo(F.rumbleFrom);
    expect(fallRate(-0.001, rs, F)).toBeCloseTo(F.rumbleTo, 1);
    expect(fallRate(0, rs, F)).toBe(F.after);
    expect(fallRate(F.fadeSec / 2, rs, F)).toBeCloseTo(F.after / 2);
    expect(fallRate(F.fadeSec, rs, F)).toBe(0);
    expect(fallRate(-rs - 0.1, rs, F)).toBe(0);
  });

  it('破土抛出去的碎块：数量对，都往洞外飞、往上抛', () => {
    const hole = { x: 0, y: 0, rx: 130, ry: 72 };
    const cs = erupt(rnd(), hole, BURROW.erupt.n, BURROW.erupt, 16);
    expect(cs.length).toBe(BURROW.erupt.n);
    for (const c of cs) {
      expect(c.vz).toBeGreaterThan(0);
      expect(c.rest).toBeLessThan(0);
      // 起点在洞口里，速度方向朝外
      expect((c.x / hole.rx) ** 2 + (c.y / hole.ry) ** 2).toBeLessThanOrEqual(1.0001);
      expect(c.frame).toBeLessThan(16);
    }
    expect(cs.some((c) => c.dust)).toBe(true);
    expect(cs.some((c) => !c.dust)).toBe(true);
  });

  it('砖石：落地弹一下、落定、躺一会儿就没；土渣：落地就没，下落有最快速度', () => {
    const P = BURROW.chunk;
    const brick: Chunk = { ...ceilingChunk(() => 0.99, 100, 100, 600, 0, 8), dust: false };
    const dust: Chunk = { ...ceilingChunk(() => 0.1, 200, 100, 600, 1, 8), dust: true };
    const arr = [brick, dust];
    const lands: boolean[] = [];
    let dustGoneAt = -1;
    let maxDustFall = 0;
    for (let i = 0; i < 60 * 8 && arr.length > 0; i++) {
      stepChunks(arr, 1 / 60, P, () => 0.5, (c, first) => {
        if (!c.dust) lands.push(first);
      });
      if (arr.includes(dust)) maxDustFall = Math.max(maxDustFall, -dust.vz);
      else if (dustGoneAt < 0) dustGoneAt = i;
    }
    expect(arr.length).toBe(0);
    // 砖石：第一次着地（弹起来）+ 落定
    expect(lands).toEqual([true, false]);
    expect(brick.bounced).toBe(true);
    expect(brick.z).toBe(0);
    expect(maxDustFall).toBeLessThanOrEqual(P.dustMaxFall + 0.001);
    expect(dustGoneAt).toBeGreaterThan(0);
  });

  it('每一节从洞口游出来多远：没出洞是负的，出了洞跟着蛇头走的路一起涨', () => {
    const sp = new Serpent(SERPENT, { x: 0, y: 0 }, 0, { cx: 0, cy: 0, r: 5000 });
    expect(sp.outDist(-1)).toBe(0);
    expect(sp.outDist(0)).toBeLessThan(0);
    // 骑士在正右方很远：蛇笔直游出来
    for (let i = 0; i < 60; i++) sp.update(1 / 60, 4000, 0, () => 0.5);
    const head = sp.outDist(-1);
    expect(head).toBeGreaterThan(SERPENT.emergeSpeed * 0.9);
    expect(sp.outDist(0)).toBeCloseTo(head - SERPENT.headGap, 0);
    // 第一节已经出洞、沉得不深了；最后一节还在洞里
    expect(sp.segs[0].submerged).toBe(false);
    expect(sinkAt(sp.outDist(0), BURROW.rise.seg)).toBeLessThan(BURROW.rise.seg.depth);
    expect(sp.outDist(SERPENT.segs - 1)).toBeLessThan(0);
    expect(sp.segs[SERPENT.segs - 1].submerged).toBe(true);
  });
});

import { describe, expect, it } from 'vitest';
import { SERPENT } from '../src/data/balance';
import { BURROW } from '../src/data/burrow';
import { ceilingChunk, cutLine, erupt, fallRate, holeDist, lockHole, shakeFloor, sinkAt, stepChunks, type Chunk } from '../src/rules/burrow';
import { Rng } from '../src/rules/rng';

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

  it('离洞心多远按洞口的扁椭圆算：洞心 0，洞沿上哪个方向都是 1', () => {
    const hole = { x: 500, y: 300, rx: 118, ry: 62 };
    expect(holeDist(500, 300, hole)).toBe(0);
    expect(holeDist(500 + 118, 300, hole)).toBeCloseTo(1);
    expect(holeDist(500, 300 - 62, hole)).toBeCloseTo(1);
    expect(holeDist(500, 300 + 62, hole)).toBeCloseTo(1);
    const a = 0.7;
    expect(holeDist(500 + Math.cos(a) * 118, 300 + Math.sin(a) * 62, hole)).toBeCloseTo(1);
    expect(holeDist(500 + 236, 300, hole)).toBeCloseTo(2);
  });

  it('一节出洞：在洞心沉得最深，贴地点越往洞沿走越浅，翻过洞沿一点点就到地面；先快后慢', () => {
    const R = BURROW.rise.seg;
    expect(sinkAt(-1, R)).toBe(R.depth);
    expect(sinkAt(0, R)).toBe(R.depth);
    expect(sinkAt(R.reach, R)).toBe(0);
    expect(sinkAt(R.reach * 2, R)).toBe(0);
    let prev: number = R.depth;
    for (let d = 0.05; d < R.reach; d += 0.05) {
      const s = sinkAt(d, R);
      expect(s).toBeLessThan(prev);
      prev = s;
    }
    // 走到一半已经升了一大半；翻过洞沿时只剩一点点（被洞沿的石头挡着）
    expect(sinkAt(R.reach / 2, R)).toBeLessThan(R.depth * 0.3);
    expect(R.reach).toBeGreaterThanOrEqual(1);
    expect(sinkAt(1, R)).toBeLessThan(R.depth * 0.15);
  });

  it('沉着的一节画到哪条线：埋在地下的藏起来，在洞口里的看得到洞口前沿', () => {
    const hole = { x: 500, y: 300, rx: 118, ry: 62 };
    const band = BURROW.rise.band;
    // 升到地面了：就是它自己的地面线
    expect(cutLine(700, 310, 0, hole, band)).toBe(310);
    // 在洞心、沉得很深：看得到洞口前沿（正中最靠下）
    expect(cutLine(500, 300, 200, hole, band)).toBeCloseTo(362);
    // 在洞口里、沉得不深，球底还没到洞口前沿：整个都看得到（线 = 球底）
    expect(cutLine(500, 290, 30, hole, band)).toBeCloseTo(320);
    // 已经出了洞口（横着出去的）：只藏埋在地下的那几像素，不是齐腰裁掉一半
    // ——2026-11-29 Jacky：「一个球体的下半部分看不见」就是这里原来裁在洞心那条水平线上
    expect(cutLine(500 + 118 + 23, 300, 8, hole, band)).toBe(300);
    expect(cutLine(500 - 300, 305, 20, hole, band)).toBe(305);
    // 往镜头方向出了洞口：也一样
    expect(cutLine(500, 300 + 90, 12, hole, band)).toBe(390);
  });

  it('往哪个方向出洞，被挡住的那一截都是一点点变的：不会突然少一截，升完也不会突然变回整个球', () => {
    const hole = { x: 0, y: 0, rx: 118, ry: 62 };
    const band = BURROW.rise.band;
    for (const R of [BURROW.rise.seg, BURROW.rise.head]) {
      for (let deg = 0; deg < 360; deg += 15) {
        const a = (deg * Math.PI) / 180;
        // 一像素一像素地走：突然少一截 / 突然变回整个球，是一步就跳几十像素（原来升完那一下跳 80 多）
        let prevHidden = -1;
        let end = 0;
        for (let dist = 0; dist <= 400; dist += 1) {
          const cx = Math.cos(a) * dist;
          const cy = Math.sin(a) * dist;
          const sink = sinkAt(holeDist(cx, cy, hole), R);
          const hidden = cy + sink - cutLine(cx, cy, sink, hole, band);
          // 藏起来的不会比埋着的多，也不会是负的
          expect(hidden).toBeGreaterThanOrEqual(-1e-9);
          expect(hidden).toBeLessThanOrEqual(sink + 1e-9);
          // 每走一像素最多变这么多（刚露头往上顶得最快：一像素升 4 像素多）
          if (prevHidden >= 0) expect(Math.abs(hidden - prevHidden)).toBeLessThan(8);
          prevHidden = hidden;
          end = hidden;
        }
        expect(end).toBe(0);
      }
    }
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

});

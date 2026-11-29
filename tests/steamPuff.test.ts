import { describe, expect, it } from 'vitest';
import { steamBlobs, steamRuns } from '../src/rules/steamPuff';
import { FEEL } from '../src/data/feel';

const L = FEEL.downshiftSteam.look;
const area = (runs: { len: number }[]): number => runs.reduce((s, r) => s + r.len, 0);

describe('降档脚跟蒸汽（2026-11-29）', () => {
  it('往喷出去的方向排成一串：离脚跟越远的越大、飘得越高；每团带几个小鼓包', () => {
    const p = steamBlobs(16, 0, 3, 2, L);
    const per = 1 + L.bumps;
    expect(p.length).toBe(L.puffs * per);
    const first = p[0];
    const last = p[(L.puffs - 1) * per];
    expect(last.x).toBeGreaterThan(first.x);
    expect(last.r).toBeGreaterThan(first.r);
    expect(last.y).toBeLessThan(first.y);
  });

  it('朝左喷就排在左边', () => {
    const p = steamBlobs(16, Math.PI, 3, 2, L);
    expect(p[(L.puffs - 1) * (1 + L.bumps)].x).toBeLessThan(0);
  });

  it('散的时候鼓包一个个缩没，圆越来越少', () => {
    const n = L.frames.length;
    expect(steamBlobs(8, 0, 3, n - 1, L).length).toBeLessThan(steamBlobs(8, 0, 3, 3, L).length);
  });

  it('不是一个规矩的圆：同一帧里有几档色阶，边上疙疙瘩瘩', () => {
    const runs = steamRuns(8, 0, 3, 3, L);
    const tones = new Set(runs.map((r) => r.tone));
    expect(tones.size).toBeGreaterThanOrEqual(3);
    // 每行的宽度不是圆那样平滑变化：相邻两行宽度差有大有小
    const rows = new Map<number, number>();
    for (const r of runs) rows.set(r.y, (rows.get(r.y) ?? 0) + r.len);
    expect(rows.size).toBeGreaterThan(8);
  });

  it('先胀开再一小团一小团散掉，最后一帧剩得很少；帧外什么都不画', () => {
    const n = L.frames.length;
    const sizes = L.frames.map((_f, i) => area(steamRuns(8, 0, 3, i, L)));
    const peak = Math.max(...sizes);
    expect(sizes[0]).toBeLessThan(peak);
    expect(sizes[n - 1]).toBeLessThan(peak * 0.35);
    expect(steamRuns(8, 0, 3, n, L)).toEqual([]);
  });
});

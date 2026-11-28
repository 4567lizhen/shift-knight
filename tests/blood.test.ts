import { describe, expect, it } from 'vitest';
import { BLOOD } from '../src/data/feel';
import { bloodTones, poolCells, splatCells, spray, stainLook, stepDrops, type Drop } from '../src/rules/blood';
import { Rng } from '../src/rules/rng';

const rnd = (seed = 3): (() => number) => {
  const r = new Rng(seed);
  return () => r.next();
};
const lum = (c: number): number => 0.299 * ((c >> 16) & 255) + 0.587 * ((c >> 8) & 255) + 0.114 * (c & 255);

describe('血（2026-11-28 重做）', () => {
  it('一刀喷出去：血线 + 散开的血滴 + 血雾，数量对；减量时按比例少', () => {
    const L = BLOOD.kill;
    const d = spray(rnd(), 0, 0, 20, 0, L);
    expect(d.length).toBe(L.jet.n + L.spray.n + L.mist.n);
    expect(d.filter((q) => q.mist).length).toBe(L.mist.n);
    const half = spray(rnd(), 0, 0, 20, 0, L, 1, 0.5);
    expect(half.length).toBeLessThan(d.length * 0.6);
  });

  it('顺着刀砍过去的方向喷：落地点几乎都在前面；血线越快的越大', () => {
    const dir = Math.PI * 0.75;
    const ux = Math.cos(dir);
    const uy = Math.sin(dir);
    const drops = spray(rnd(5), 100, 100, 24, dir, BLOOD.kill);
    const landed: Drop[] = [];
    let t = 0;
    while (drops.length > 0 && t < 3) {
      stepDrops(drops, 1 / 60, BLOOD.gravity, BLOOD.drag, (q) => landed.push({ ...q }));
      t += 1 / 60;
    }
    expect(drops.length).toBe(0);
    // 血雾不落地成迹
    expect(landed.length).toBe(BLOOD.kill.jet.n + BLOOD.kill.spray.n);
    const ahead = landed.filter((q) => (q.x - 100) * ux + (q.y - 100) * uy > 0).length;
    expect(ahead / landed.length).toBeGreaterThan(0.9);
    for (const q of landed) expect(q.z).toBe(0);
    // 血线：数组前 jet.n 个，越往后（越快）越大
    const jet = spray(rnd(7), 0, 0, 20, 0, BLOOD.kill).slice(0, BLOOD.kill.jet.n);
    expect(jet[jet.length - 1].size).toBeGreaterThan(jet[0].size);
    expect(Math.hypot(jet[jet.length - 1].vx, jet[jet.length - 1].vy)).toBeGreaterThan(Math.hypot(jet[0].vx, jet[0].vy));
  });

  it('血滴有高度：先往上、再落下来，落地前一直离地', () => {
    const [d] = spray(rnd(), 0, 0, 20, 0, { ...BLOOD.hit, jet: { ...BLOOD.hit.jet, n: 1 }, spray: { ...BLOOD.hit.spray, n: 0 }, mist: { ...BLOOD.hit.mist, n: 0 } });
    const arr = [d];
    let top = d.z;
    let landed = false;
    for (let i = 0; i < 240 && !landed; i++) {
      stepDrops(arr, 1 / 60, BLOOD.gravity, BLOOD.drag, () => { landed = true; });
      if (!landed) {
        expect(d.z).toBeGreaterThan(0);
        top = Math.max(top, d.z);
      }
    }
    expect(landed).toBe(true);
    expect(top).toBeGreaterThan(20);
  });

  it('落地溅开：落得快的拖得长；格子不重复', () => {
    const slow = splatCells(rnd(), 2, 30, 0, BLOOD.streakPer);
    const fast = splatCells(rnd(), 2, 450, 0, BLOOD.streakPer);
    const reach = (cs: { dx: number }[]): number => Math.max(...cs.map((c) => c.dx));
    expect(reach(fast)).toBeGreaterThan(reach(slow));
    for (const cs of [slow, fast]) expect(new Set(cs.map((c) => `${c.dx},${c.dy}`)).size).toBe(cs.length);
    expect(splatCells(rnd(), 1, 0, 0, BLOOD.streakPer).length).toBeGreaterThanOrEqual(1);
  });

  it('击杀那一摊：大小跟半径走，从中间往外排（洇开），往喷的方向多淌一点', () => {
    const small = poolCells(rnd(), 3, 0);
    const big = poolCells(rnd(), 8, 0);
    expect(big.length).toBeGreaterThan(small.length * 4);
    expect(Math.hypot(big[0].dx, big[0].dy)).toBeLessThanOrEqual(1);
    const fwd = big.filter((c) => c.dx > 0).length;
    const back = big.filter((c) => c.dx < 0).length;
    expect(fwd).toBeGreaterThan(back);
  });

  it('地上的血：先湿、再暗、再干，然后一档档淡掉，最后没了', () => {
    const S = BLOOD.stain;
    expect(stainLook(0, S)).toEqual({ tone: 0, alpha: 1 });
    expect(stainLook(S.wet + 0.01, S).tone).toBe(1);
    expect(stainLook(S.dry + 0.01, S).tone).toBe(2);
    const a1 = stainLook(S.dry + S.hold + 0.01, S).alpha;
    const a2 = stainLook(S.dry + S.hold + S.fade * 0.99, S).alpha;
    expect(a1).toBeLessThan(1);
    expect(a2).toBeLessThan(a1);
    expect(stainLook(S.dry + S.hold + S.fade + 0.01, S).alpha).toBe(0);
  });

  it('四个颜色：亮的比本色亮，暗的、干的比本色暗', () => {
    for (const base of [0x8f1c1c, 0x6f9e2a]) {
      const [hi, mid, dark, dry] = bloodTones(base);
      expect(mid).toBe(base);
      expect(lum(hi)).toBeGreaterThan(lum(mid));
      expect(lum(dark)).toBeLessThan(lum(mid));
      expect(lum(dry)).toBeLessThan(lum(mid));
    }
  });

  it('绿血老了也是绿的、黑油老了也是黑的（不像红血那样干成褐色）；哥布林流绿血', () => {
    const [hi, mid, dark, dry] = BLOOD.palettes.goblin.tones!;
    for (const c of [hi, mid, dark, dry]) {
      const r = (c >> 16) & 255;
      const g = (c >> 8) & 255;
      const b = c & 255;
      expect(g).toBeGreaterThan(r);
      expect(g).toBeGreaterThan(b);
    }
    for (const c of BLOOD.palettes.oil.tones!.slice(1)) expect(lum(c)).toBeLessThan(40);
    expect(lum(BLOOD.palettes.oil.tones![0])).toBeGreaterThan(lum(BLOOD.palettes.oil.tones![1]));
    expect(BLOOD.kinds.goblin_wild).toBe('goblin');
    expect(BLOOD.kinds.rivet_goblin).toBe('goblin');
  });
});

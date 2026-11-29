import { describe, expect, it } from 'vitest';
import { FabBuild, FabSchedule } from '../src/rules/forgeFabs';
import { ironStep, type IronState } from '../src/rules/forgeEnemies';

const S = { firstSec: 15, every: 35, max: 3, buildFirst: 5, buildEvery: 14, ownMax: 3 };

describe('锻造室：制造仓', () => {
  it('浇满以后 15 秒升第一个，之后不到 3 个时每 35 秒补一个；到了 3 个不升；不允许（BOSS）不升', () => {
    const s = new FabSchedule(S);
    expect(s.update(14.9, 0, true)).toBe(false);
    expect(s.update(0.2, 0, true)).toBe(true);
    expect(s.update(34, 1, true)).toBe(false);
    expect(s.update(1.1, 1, true)).toBe(true);
    expect(s.update(40, 3, true)).toBe(false);
    expect(s.update(0.1, 2, false)).toBe(false);
    expect(s.update(0.1, 2, true)).toBe(true);
  });

  it('造铁人：升起来 5 秒放第一个，之后每 14 秒一个；自己的铁人活着 3 个就停下等', () => {
    const b = new FabBuild(S);
    expect(b.update(4.9, 0)).toBe(false);
    expect(b.update(0.2, 0)).toBe(true);
    expect(b.update(14.1, 1)).toBe(true);
    expect(b.update(20, 3)).toBe(false);
    expect(b.update(0.1, 2)).toBe(true);
  });
});

describe('锻造室：铁人', () => {
  const C = { punchRange: 70, punchSec: 0.45, slamRange: 300, slamSec: 1.1, slamEvery: 7, slamFirst: 3, recoverSec: 0.5 };
  const run = (state: IronState, t: number, cd: number, d: number, dt: number) => ironStep(state, t, cd, d, dt, C);

  it('远了就走；冷却好了、骑士在 300 以内先砸地（预警 1.1 秒），砸下去那一帧 slam', () => {
    expect(run('walk', 0, 0, 500, 0.1).state).toBe('walk');
    const a = run('walk', 0, 0, 200, 0.1);
    expect(a.state).toBe('slam');
    expect(a.cd).toBe(7);
    const b = run('slam', a.t, a.cd, 200, 1.2);
    expect(b.slam).toBe(true);
    expect(b.state).toBe('recover');
  });

  it('砸地冷却中、贴近了就抡拳：蓄力 0.45 秒后出拳', () => {
    const a = run('walk', 0, 5, 60, 0.1);
    expect(a.state).toBe('punch');
    const b = run('punch', a.t, a.cd, 60, 0.5);
    expect(b.punch).toBe(true);
    const c = run('recover', 0.5, b.cd, 60, 0.6);
    expect(c.state).toBe('walk');
  });
});

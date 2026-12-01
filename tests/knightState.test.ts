import { describe, expect, it } from 'vitest';
import { KNIGHT_STATES, knightCan, type KnightStateId } from '../src/rules/knightState';

/** 改成状态表之前 GameScene 里那几串条件（原样抄下来）：表必须对每一种状态组合都给出一样的答案 */
type F = Record<KnightStateId, boolean>;
const before = {
  hurt: (f: F) => !(f.packDash || f.ended || f.dying || f.winning || f.bossCam),
  shift: (f: F) => !(f.ended || f.winning || f.dying || f.packTakeover || f.packDash),
  input: (f: F) => !(f.ended || f.winning || f.dying),
  hits: (f: F) => !f.packDash,
  swing: (f: F) => !f.packTakeover,
  bossCam: (f: F) => !(f.packTakeover || f.packDash || f.dying || f.ended),
};

describe('骑士动作状态表', () => {
  it('所有状态组合（2^7 种）下，挨打、换挡、出刀、BOSS 镜头的答案都和原来那几串条件一样', () => {
    for (let mask = 0; mask < 1 << KNIGHT_STATES.length; mask++) {
      const f = Object.fromEntries(KNIGHT_STATES.map((s, i) => [s, (mask & (1 << i)) !== 0])) as F;
      // 出刀那一块在倒下、结束时 GameScene 根本不调（表里写 true），只比它会被调到的情况
      for (const [a, want] of Object.entries(before)) {
        if ((a === 'hits' || a === 'swing') && (f.dying || f.ended)) continue;
        if (a === 'swing' && f.packDash) continue; // 冲刺中整块出刀直接返回，走不到「出新的一刀」
        expect(knightCan((s) => f[s], a as keyof typeof before), `${a} @ ${JSON.stringify(f)}`).toBe(want(f));
      }
    }
  });

  it('什么状态都不在 = 平常，什么都能做', () => {
    for (const a of ['hurt', 'input', 'shift', 'hits', 'swing', 'bossCam'] as const) expect(knightCan(() => false, a)).toBe(true);
  });
});

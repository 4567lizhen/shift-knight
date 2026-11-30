import { describe, expect, it } from 'vitest';
import { ShiftInput } from '../src/rules/shiftInput';
import { MODS, SHIFT } from '../src/data/balance';

describe('按住 Shift 先放连锁斩击（这次按住用掉）', () => {
  it('用掉以后松手不算降档', () => {
    const s = new ShiftInput(() => 0.35);
    s.press(0);
    expect(s.update(0.2)).toBeNull();
    s.spend();
    expect(s.pendingTap).toBe(false);
    expect(s.release(0.25)).toBeNull();
  });

  it('用掉以后手不松、按到时长照样升档，而且只升一次', () => {
    const s = new ShiftInput(() => 0.35);
    s.press(0);
    s.spend();
    expect(s.update(0.3)).toBeNull();
    expect(s.update(0.35)).toBe('up');
    expect(s.update(0.5)).toBeNull();
    expect(s.release(0.6)).toBeNull();
  });

  it('下一次按住重新算：短按照样降档', () => {
    const s = new ShiftInput(() => 0.35);
    s.press(0);
    s.spend();
    s.release(0.25);
    s.press(1);
    expect(s.release(1.1)).toBe('down');
  });

  it('按住多久', () => {
    const s = new ShiftInput(() => 0.35);
    expect(s.heldSec(5)).toBe(0);
    s.press(1);
    expect(s.heldSec(1.2)).toBeCloseTo(0.2);
  });

  it('连锁斩击的按住时长永远比升档短', () => {
    expect(MODS.slash.chainHoldSec).toBeLessThan(SHIFT.holdThresholdSec);
  });
});

import { describe, expect, it } from 'vitest';
import { boardName, boardTime, clampScroll, cleanRows, scrollThumb } from '../src/rules/boardView';

describe('游戏里的排行榜页面（2026-11-29）', () => {
  it('服务器回来的榜单先洗一遍：坏的丢掉、名字只留大写字母数字、数字夹住、按分数从高到低', () => {
    const rows = cleanRows(
      [
        { name: 'bob', score: 120, time: 61, kills: 9, created: 1 },
        { name: '<img src=x>', score: 999, time: 10, kills: 1 },
        { name: '', score: 5000, time: 1, kills: 1 },
        null,
        'x',
        { name: 'ALICE', score: 300.9, time: -5, kills: 'many' },
        { name: 'A VERY LONG NAME HERE', score: 300, time: 99999999, kills: 3 },
        { score: 1 },
      ],
      50,
    );
    expect(rows.map((r) => r.name)).toEqual(['IMG SRCX', 'ALICE', 'A VERY LONG', 'BOB']);
    expect(rows[1]).toEqual({ name: 'ALICE', score: 300, time: 0, kills: 0 });
    // 同分保持服务器给的先后
    expect(rows[2].score).toBe(300);
    expect(rows[2].time).toBe(6 * 3600);
    // 不是数组 = 空
    expect(cleanRows({ scores: [] }, 50)).toEqual([]);
    expect(cleanRows(undefined, 50)).toEqual([]);
    // 最多留 limit 条
    expect(cleanRows(Array.from({ length: 80 }, (_v, i) => ({ name: 'P' + i, score: i, time: 1, kills: 1 })), 50).length).toBe(50);
  });

  it('名字和结算界面、服务器同一条规矩', () => {
    expect(boardName('  jacky_li-01  ')).toBe('JACKY_LI-01');
    expect(boardName('a   b')).toBe('A B');
    expect(boardName(42)).toBe('');
    expect(boardName('李臻')).toBe('');
  });

  it('时间写成 分:秒，超过一小时带上小时', () => {
    expect(boardTime(0)).toBe('0:00');
    expect(boardTime(59.9)).toBe('0:59');
    expect(boardTime(305)).toBe('5:05');
    expect(boardTime(3600 + 62)).toBe('1:01:02');
    expect(boardTime(-3)).toBe('0:00');
  });

  it('翻页：不会翻过头；一屏放得下就没有滚动条', () => {
    expect(clampScroll(-5, 37, 10)).toBe(0);
    expect(clampScroll(3, 37, 10)).toBe(3);
    expect(clampScroll(99, 37, 10)).toBe(27);
    expect(clampScroll(4, 6, 10)).toBe(0);
    expect(scrollThumb(0, 6, 10)).toBeNull();
    expect(scrollThumb(0, 10, 10)).toBeNull();
    const top = scrollThumb(0, 40, 10)!;
    expect(top.from).toBe(0);
    expect(top.to).toBeCloseTo(0.25);
    const end = scrollThumb(30, 40, 10)!;
    expect(end.from).toBeCloseTo(0.75);
    expect(end.to).toBe(1);
  });
});

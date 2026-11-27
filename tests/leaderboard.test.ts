import { describe, expect, it } from 'vitest';
import { MemoryStore, cleanName, handle, plausible, validate } from '../server/leaderboard/src/logic';

const post = (body: unknown, ip = '1.2.3.4') =>
  new Request('http://x/api/scores', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Ip': ip }, body: JSON.stringify(body) });
const opts = (t = 1_000_000) => ({ now: () => t, salt: 's', ip: (r: Request) => r.headers.get('X-Ip') ?? '' });
const entry = { name: 'Jacky', score: 7110, level: 1, mode: 'normal', time: 640, kills: 300 };

describe('排行榜：校验', () => {
  it('名字只留大写字母数字，最长 12', () => {
    expect(cleanName(' jack<b>y ')).toBe('JACKBY');
    expect(cleanName('abcdefghijklmnop')).toBe('ABCDEFGHIJKL');
  });

  it('不合理的分数、坏字段都拒收', () => {
    expect(validate(entry).ok).toBe(true);
    expect(validate({ ...entry, name: '!!!' }).ok).toBe(false);
    expect(validate({ ...entry, level: 0 }).ok).toBe(false);
    expect(validate({ ...entry, mode: 'hard' }).ok).toBe(false);
    expect(validate({ ...entry, score: 1.5 }).ok).toBe(false);
    expect(validate({ ...entry, score: -1 }).ok).toBe(false);
    expect(validate(null).ok).toBe(false);
    expect(plausible(10_000_000, 10, 600)).toBe(false);
    expect(plausible(1000, 100_000, 10)).toBe(false);
  });
});

describe('排行榜：接口', () => {
  it('交分数返回名次，查询按分数排', async () => {
    const store = new MemoryStore();
    let r = await handle(post(entry), store, opts());
    expect(await r.json()).toEqual({ ok: true, rank: 1, total: 1 });
    r = await handle(post({ ...entry, name: 'b', score: 9000 }, '5.6.7.8'), store, opts());
    expect(await r.json()).toEqual({ ok: true, rank: 1, total: 2 });
    r = await handle(new Request('http://x/api/scores?level=1&mode=normal&limit=10'), store, opts());
    const d = (await r.json()) as { scores: { name: string; score: number }[] };
    expect(d.scores.map((s) => s.name)).toEqual(['B', 'JACKY']);
    expect(r.headers.get('Access-Control-Allow-Origin')).toBe('*');
    // 别的关、别的模式分开排
    r = await handle(new Request('http://x/api/scores?level=1&mode=endless'), store, opts());
    expect(((await r.json()) as { scores: unknown[] }).scores).toEqual([]);
  });

  it('同一个 IP 一分钟最多交 5 次', async () => {
    const store = new MemoryStore();
    for (let i = 0; i < 5; i++) expect((await handle(post(entry), store, opts())).status).toBe(200);
    expect((await handle(post(entry), store, opts())).status).toBe(429);
    expect((await handle(post(entry, '9.9.9.9'), store, opts())).status).toBe(200);
    expect((await handle(post(entry), store, opts(1_000_000 + 61_000))).status).toBe(200);
  });

  it('坏请求、预检、网页', async () => {
    const store = new MemoryStore();
    expect((await handle(new Request('http://x/api/scores', { method: 'POST', body: 'not json' }), store, opts())).status).toBe(400);
    expect((await handle(new Request('http://x/api/scores?level=7&mode=normal'), store, opts())).status).toBe(400);
    expect((await handle(new Request('http://x/api/scores', { method: 'OPTIONS' }), store, opts())).status).toBe(204);
    expect((await handle(new Request('http://x/nope'), store, opts())).status).toBe(404);
    const page = await handle(new Request('http://x/'), store, { page: '<html>ok</html>' });
    expect(await page.text()).toBe('<html>ok</html>');
  });
});

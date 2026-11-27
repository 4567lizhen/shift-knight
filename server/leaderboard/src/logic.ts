/**
 * Shift Knight 排行榜（2026-11-27 Jacky：「玩家在结束一局游戏，无论是死亡还是胜利，无论是普通模式还是无尽模式，都可以将自己的分数发送至官网的排行榜上，
 * 与全球其他的玩家一较高下。当然这一行为完全是自愿的」）。
 * 这个文件是全部规则：校验、限流、排名、接口（Request → Response），不依赖 Cloudflare。
 * 上线时 src/index.ts 把它接到 D1；本地测试 dev.ts 和单元测试 tests/leaderboard.test.ts 用内存存储（MemoryStore）。
 * 没有任何钥匙：游戏只知道接口地址；防作弊只能挡住明显不合理的分数（分数是客户端算的，改得了），见 plausible()。
 */
export type Mode = 'normal' | 'endless';

export interface ScoreRow {
  name: string;
  score: number;
  level: number;
  mode: Mode;
  /** 这一局打了几秒 */
  time: number;
  kills: number;
  /** 提交时间（毫秒） */
  created: number;
}

export interface Store {
  insert(row: ScoreRow, ipHash: string): Promise<void>;
  top(level: number, mode: Mode, limit: number): Promise<ScoreRow[]>;
  /** score 在这一关这个模式里排第几（比它高的条数 + 1）、一共几条 */
  rank(level: number, mode: Mode, score: number): Promise<{ rank: number; total: number }>;
  /** 这个 IP（哈希）sinceMs 之后交过几次 */
  recentCount(ipHash: string, sinceMs: number): Promise<number>;
}

export const LIMITS = {
  levels: [1, 2, 3],
  nameMax: 12,
  scoreMax: 50_000_000,
  timeMax: 6 * 3600,
  killsMax: 2_000_000,
  /** 一只怪最多几分（最贵的怪 80 × 精英 5 × 连击 3）；再加 BOSS 和通关 */
  perKillMax: 1200,
  bonusMax: 5000 + 2000,
  /** 每秒最多杀几只（再多就不像人打的了） */
  killsPerSecMax: 80,
  /** 同一个 IP 每分钟最多交几次 */
  perMinute: 5,
  topMax: 50,
};

/** 名字：只留大写字母、数字、空格、- 和 _，最长 12 个（和游戏里 cleanName 一样） */
export function cleanName(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9 _-]/g, '').replace(/\s+/g, ' ').trim().slice(0, LIMITS.nameMax).trim();
}

/** 分数合不合理：不能比「每只都是最贵的怪 + BOSS + 通关」还高，杀怪速度不能离谱 */
export function plausible(score: number, kills: number, time: number): boolean {
  if (score > kills * LIMITS.perKillMax + LIMITS.bonusMax) return false;
  if (kills > Math.max(1, time) * LIMITS.killsPerSecMax) return false;
  return true;
}

export type Checked = { ok: true; row: Omit<ScoreRow, 'created'> } | { ok: false; error: string };

/** 校验一次提交（body 是玩家发来的 JSON，什么都可能有） */
export function validate(body: unknown): Checked {
  if (!body || typeof body !== 'object') return { ok: false, error: 'bad body' };
  const b = body as Record<string, unknown>;
  const name = typeof b.name === 'string' ? cleanName(b.name) : '';
  if (!name) return { ok: false, error: 'bad name' };
  const int = (v: unknown, max: number): number | null => (typeof v === 'number' && Number.isInteger(v) && v >= 0 && v <= max ? v : null);
  const level = int(b.level, 99);
  if (level === null || !LIMITS.levels.includes(level)) return { ok: false, error: 'bad level' };
  const mode = b.mode === 'normal' || b.mode === 'endless' ? b.mode : null;
  if (!mode) return { ok: false, error: 'bad mode' };
  const score = int(b.score, LIMITS.scoreMax);
  const time = int(b.time, LIMITS.timeMax);
  const kills = int(b.kills, LIMITS.killsMax);
  if (score === null || time === null || kills === null) return { ok: false, error: 'bad numbers' };
  if (!plausible(score, kills, time)) return { ok: false, error: 'implausible' };
  return { ok: true, row: { name, score, level, mode, time, kills } };
}

export async function hashIp(ip: string, salt: string): Promise<string> {
  const data = new TextEncoder().encode(`${salt}:${ip}`);
  const d = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(d)].slice(0, 12).map((x) => x.toString(16).padStart(2, '0')).join('');
}

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
  'Access-Control-Max-Age': '86400',
};

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...CORS } });
}

export interface HandleOpts {
  /** 排行榜网页（GET /） */
  page?: string;
  salt?: string;
  now?: () => number;
  /** 拿玩家 IP（Cloudflare 上是 CF-Connecting-IP 头） */
  ip?: (req: Request) => string;
}

/**
 * 接口：
 *   GET  /api/scores?level=1&mode=normal&limit=10   → { scores: ScoreRow[] }（分高的在前，同分先交的在前）
 *   POST /api/scores  { name, score, level, mode, time, kills }  → { ok: true, rank, total } / { ok: false, error }
 *   GET  /            → 排行榜网页
 */
export async function handle(req: Request, store: Store, o: HandleOpts = {}): Promise<Response> {
  const url = new URL(req.url);
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
  if (url.pathname === '/' && req.method === 'GET') {
    return new Response(o.page ?? 'Shift Knight leaderboard', { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  }
  if (url.pathname !== '/api/scores') return json({ ok: false, error: 'not found' }, 404);
  if (req.method === 'GET') {
    const level = Number(url.searchParams.get('level'));
    const mode = url.searchParams.get('mode');
    const limit = Math.max(1, Math.min(LIMITS.topMax, Number(url.searchParams.get('limit')) || 10));
    if (!LIMITS.levels.includes(level) || (mode !== 'normal' && mode !== 'endless')) return json({ ok: false, error: 'bad query' }, 400);
    return json({ ok: true, scores: await store.top(level, mode, limit) });
  }
  if (req.method === 'POST') {
    let body: unknown;
    try {
      body = await req.json();
    } catch {
      return json({ ok: false, error: 'bad json' }, 400);
    }
    const c = validate(body);
    if (!c.ok) return json(c, 400);
    const now = (o.now ?? Date.now)();
    const ipHash = await hashIp(o.ip?.(req) ?? 'unknown', o.salt ?? '');
    if ((await store.recentCount(ipHash, now - 60_000)) >= LIMITS.perMinute) return json({ ok: false, error: 'too many' }, 429);
    const row: ScoreRow = { ...c.row, created: now };
    await store.insert(row, ipHash);
    const r = await store.rank(row.level, row.mode, row.score);
    return json({ ok: true, rank: r.rank, total: r.total });
  }
  return json({ ok: false, error: 'method' }, 405);
}

/** 内存存储（本地测试、单元测试用；进程关了就没了） */
export class MemoryStore implements Store {
  rows: (ScoreRow & { ipHash: string })[] = [];

  async insert(row: ScoreRow, ipHash: string): Promise<void> {
    this.rows.push({ ...row, ipHash });
  }

  async top(level: number, mode: Mode, limit: number): Promise<ScoreRow[]> {
    return this.rows
      .filter((r) => r.level === level && r.mode === mode)
      .sort((a, b) => b.score - a.score || a.created - b.created)
      .slice(0, limit)
      .map(({ ipHash: _h, ...r }) => r);
  }

  async rank(level: number, mode: Mode, score: number): Promise<{ rank: number; total: number }> {
    const all = this.rows.filter((r) => r.level === level && r.mode === mode);
    return { rank: all.filter((r) => r.score > score).length + 1, total: all.length };
  }

  async recentCount(ipHash: string, sinceMs: number): Promise<number> {
    return this.rows.filter((r) => r.ipHash === ipHash && r.created >= sinceMs).length;
  }
}

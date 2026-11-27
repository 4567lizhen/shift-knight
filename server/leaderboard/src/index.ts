/**
 * Cloudflare Worker 入口：把 logic.ts 的接口接到 D1 数据库（绑定名 DB，表见 ../schema.sql）。
 * 部署步骤见 ../README.md。这里没有任何钥匙；SALT（IP 哈希用的盐）是可选的 Worker secret（wrangler secret put SALT）。
 */
import { handle, type Mode, type ScoreRow, type Store } from './logic';
import { PAGE } from './page';

interface D1Result<T> {
  results: T[];
}
interface D1Stmt {
  bind(...v: unknown[]): D1Stmt;
  all<T>(): Promise<D1Result<T>>;
  first<T>(): Promise<T | null>;
  run(): Promise<unknown>;
}
interface D1 {
  prepare(sql: string): D1Stmt;
}
interface Env {
  DB: D1;
  SALT?: string;
}

class D1Store implements Store {
  constructor(db: D1) {
    this.db = db;
  }

  private readonly db: D1;

  async insert(r: ScoreRow, ipHash: string): Promise<void> {
    await this.db
      .prepare('INSERT INTO scores (name, score, level, mode, time, kills, created, ip_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?)')
      .bind(r.name, r.score, r.level, r.mode, r.time, r.kills, r.created, ipHash)
      .run();
  }

  async top(level: number, mode: Mode, limit: number): Promise<ScoreRow[]> {
    const r = await this.db
      .prepare('SELECT name, score, level, mode, time, kills, created FROM scores WHERE level = ? AND mode = ? ORDER BY score DESC, created ASC LIMIT ?')
      .bind(level, mode, limit)
      .all<ScoreRow>();
    return r.results;
  }

  async rank(level: number, mode: Mode, score: number): Promise<{ rank: number; total: number }> {
    const above = await this.db.prepare('SELECT COUNT(*) AS n FROM scores WHERE level = ? AND mode = ? AND score > ?').bind(level, mode, score).first<{ n: number }>();
    const total = await this.db.prepare('SELECT COUNT(*) AS n FROM scores WHERE level = ? AND mode = ?').bind(level, mode).first<{ n: number }>();
    return { rank: (above?.n ?? 0) + 1, total: total?.n ?? 0 };
  }

  async recentCount(ipHash: string, sinceMs: number): Promise<number> {
    const r = await this.db.prepare('SELECT COUNT(*) AS n FROM scores WHERE ip_hash = ? AND created >= ?').bind(ipHash, sinceMs).first<{ n: number }>();
    return r?.n ?? 0;
  }
}

export default {
  fetch(req: Request, env: Env): Promise<Response> {
    return handle(req, new D1Store(env.DB), {
      page: PAGE,
      salt: env.SALT ?? 'shift-knight',
      ip: (r) => r.headers.get('CF-Connecting-IP') ?? 'unknown',
    });
  },
};

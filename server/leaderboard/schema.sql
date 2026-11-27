-- Shift Knight 排行榜（Cloudflare D1）。部署见 README.md：
--   npx wrangler d1 execute shift-knight-scores --remote --file=server/leaderboard/schema.sql
CREATE TABLE IF NOT EXISTS scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  score INTEGER NOT NULL,
  level INTEGER NOT NULL,
  mode TEXT NOT NULL,
  time INTEGER NOT NULL,
  kills INTEGER NOT NULL,
  created INTEGER NOT NULL,
  ip_hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS scores_board ON scores (level, mode, score DESC, created ASC);
CREATE INDEX IF NOT EXISTS scores_ip ON scores (ip_hash, created);

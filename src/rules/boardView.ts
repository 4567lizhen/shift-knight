/**
 * 游戏里的排行榜页面要用的小规则（2026-11-29 Jacky：「游戏内 leaderboard，不需要跳转到其他网站，可以直接在主菜单和结算界面进入」）。
 * 纯计算：服务器回来的东西怎么收拾干净、一行怎么写、一屏放不下怎么翻。页面在 src/game/leaderboardPage.ts。
 */
export interface BoardRow {
  name: string;
  score: number;
  time: number;
  kills: number;
}

const int = (v: unknown, max: number): number => (typeof v === 'number' && Number.isFinite(v) ? Math.max(0, Math.min(max, Math.floor(v))) : 0);

/** 名字只留大写字母、数字、空格、- 和 _，最长 12 个（和服务器、结算界面同一条规矩）：别人的名字是外面来的，画之前再洗一遍 */
export function boardName(s: unknown): string {
  return typeof s === 'string' ? s.toUpperCase().replace(/[^A-Z0-9 _-]/g, '').replace(/\s+/g, ' ').trim().slice(0, 12).trim() : '';
}

/** 服务器回的榜单：不是数组、缺字段、名字是空的都丢掉；最多留 limit 条；按分数从高到低（同分保持服务器的先后） */
export function cleanRows(data: unknown, limit: number): BoardRow[] {
  if (!Array.isArray(data)) return [];
  const out: BoardRow[] = [];
  for (const r of data) {
    if (!r || typeof r !== 'object') continue;
    const o = r as Record<string, unknown>;
    const name = boardName(o.name);
    if (!name) continue;
    out.push({ name, score: int(o.score, 99_999_999), time: int(o.time, 6 * 3600), kills: int(o.kills, 9_999_999) });
  }
  return out
    .map((r, i) => ({ r, i }))
    .sort((a, b) => b.r.score - a.r.score || a.i - b.i)
    .slice(0, Math.max(0, limit))
    .map((x) => x.r);
}

/** 一局打了多久：分:秒（超过一小时写 时:分:秒） */
export function boardTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, '0');
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
}

/** 从第几行开始显示：一屏 per 行，一共 total 行；不会翻过头 */
export function clampScroll(offset: number, total: number, per: number): number {
  return Math.max(0, Math.min(Math.max(0, total - per), Math.round(offset)));
}

/** 滚动条：滑块从轨道的哪里到哪里（0–1）；一屏放得下 = null（不画） */
export function scrollThumb(offset: number, total: number, per: number): { from: number; to: number } | null {
  if (total <= per) return null;
  return { from: offset / total, to: Math.min(1, (offset + per) / total) };
}

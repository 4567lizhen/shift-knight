import { LEADERBOARD } from '../data/leaderboard';

/** 交一次分数要的东西（和 server/leaderboard/src/logic.ts 的 validate 对应） */
export interface ScoreEntry {
  name: string;
  score: number;
  level: number;
  mode: 'normal' | 'endless';
  time: number;
  kills: number;
}

export type SubmitResult = { ok: true; rank: number; total: number } | { ok: false; error: string };

/** 排行榜地址：网址的 ?lb= 优先（本地测试），否则 LEADERBOARD.url；空 = 没有排行榜。带调试参数开的局没有排行榜（测试分数不进真榜） */
export function leaderboardUrl(): string {
  let p: URLSearchParams | null = null;
  try {
    p = new URLSearchParams(window.location.search);
  } catch {
    p = null;
  }
  const q = p?.get('lb') ?? null;
  if (q) return q.replace(/\/+$/, '');
  if (p && LEADERBOARD.debugParams.some((k) => p!.has(k))) return '';
  return LEADERBOARD.url.replace(/\/+$/, '');
}

/** 交分数（玩家自己点了 SUBMIT 才调）。网络不通、超时、服务器拒收都返回 ok: false */
export async function submitScore(e: ScoreEntry): Promise<SubmitResult> {
  const base = leaderboardUrl();
  if (!base) return { ok: false, error: 'offline' };
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), LEADERBOARD.timeoutMs);
  try {
    const r = await fetch(`${base}/api/scores`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...e, score: Math.floor(e.score), time: Math.floor(e.time), kills: Math.floor(e.kills) }),
      signal: ctl.signal,
    });
    const d = (await r.json()) as SubmitResult;
    return d && typeof d === 'object' && 'ok' in d ? d : { ok: false, error: 'bad reply' };
  } catch {
    return { ok: false, error: 'offline' };
  } finally {
    clearTimeout(timer);
  }
}

/** 网页版排行榜（同一个 Worker 的首页），打开新标签页 */
export function openBoard(level: number, mode: string): void {
  const base = leaderboardUrl();
  if (!base) return;
  window.open(`${base}/?level=${level}&mode=${mode}`, '_blank', 'noopener');
}

import { LEADERBOARD } from '../data/leaderboard';
import { cleanRows, type BoardRow } from '../rules/boardView';

export type BoardMode = 'normal' | 'endless';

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

/**
 * 看榜用的地址：和交分数同一个服务。带调试参数开的局也能看（只是读，不往上交）；?lb= 指定了地址的照它的来
 */
export function boardUrl(): string {
  let q: string | null = null;
  try {
    q = new URLSearchParams(window.location.search).get('lb');
  } catch {
    q = null;
  }
  return (q || LEADERBOARD.url).replace(/\/+$/, '');
}

/**
 * 读一张榜（哪一关、哪个模式的前 limit 名）。游戏里的排行榜页面用（2026-11-29 Jacky：不要跳到别的网站，直接在游戏里看）。
 * 网络不通、超时、服务器回的不对都返回 ok: false；回来的名字、数字都洗过一遍再用
 */
export async function fetchTop(level: number, mode: BoardMode, limit: number): Promise<{ ok: true; rows: BoardRow[] } | { ok: false }> {
  const base = boardUrl();
  if (!base) return { ok: false };
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), LEADERBOARD.timeoutMs);
  try {
    const r = await fetch(`${base}/api/scores?level=${level}&mode=${mode}&limit=${limit}`, { signal: ctl.signal });
    const d = (await r.json()) as { ok?: boolean; scores?: unknown };
    if (!d || d.ok !== true) return { ok: false };
    return { ok: true, rows: cleanRows(d.scores, limit) };
  } catch {
    return { ok: false };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 关卡选择和图鉴的规则（2026-11-27 Jacky：「所有的关卡和敌人信息都采用解锁制，玩家需要在游戏中击杀敌人或者进入关卡才会解锁对应的图鉴信息」）。
 * 纯规则：存档数据怎么读写在 src/game/progress.ts，这里只回答「能不能玩、看不看得到」。
 * 默认（Jacky 没定，主线先这么做）：教学关和第一关一开始就能玩，打通第 n 关解锁第 n + 1 关；关卡信息进过一次才显示，敌人信息杀过一只才显示。
 */
export interface ProgressData {
  v: number;
  /** 进过的关卡 */
  entered: number[];
  /** 普通模式打赢过 BOSS 的关卡（教学关练完也算） */
  cleared: number[];
  /** 每种敌人杀过几只（'boss' = 机械狂人） */
  kills: Record<string, number>;
  /** 最高分：键是「关卡:模式」，如 '1:normal'、'2:endless' */
  best: Record<string, number>;
  /** 看过的漫画（组号 1–4） */
  comics: number[];
  /** 上传排行榜用的名字（玩家自己填，空 = 还没填） */
  name: string;
}

export function emptyProgress(): ProgressData {
  return { v: 1, entered: [], cleared: [], kills: {}, best: {}, comics: [], name: '' };
}

/** 读进来的存档缺字段、格式不对都补成空的（存档是玩家浏览器里的，可能被改坏） */
export function sanitizeProgress(raw: unknown): ProgressData {
  const p = emptyProgress();
  if (!raw || typeof raw !== 'object') return p;
  const r = raw as Record<string, unknown>;
  const nums = (v: unknown): number[] => (Array.isArray(v) ? v.filter((x): x is number => Number.isInteger(x)) : []);
  const rec = (v: unknown): Record<string, number> => {
    const out: Record<string, number> = {};
    if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) if (typeof x === 'number' && Number.isFinite(x) && x >= 0) out[k] = x;
    return out;
  };
  p.entered = nums(r.entered);
  p.cleared = nums(r.cleared);
  p.kills = rec(r.kills);
  p.best = rec(r.best);
  p.comics = nums(r.comics);
  p.name = typeof r.name === 'string' ? cleanName(r.name) : '';
  return p;
}

/** 排行榜名字：只留大写字母、数字、空格、- 和 _，最长 12 个 */
export function cleanName(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9 _-]/g, '').replace(/\s+/g, ' ').trim().slice(0, 12).trim();
}

/** 这一关能不能开打：教学关和第一关一直能；后面的要前一关打通过 */
export function levelPlayable(level: number, p: ProgressData): boolean {
  return level <= 1 || p.cleared.includes(level - 1);
}

/**
 * 关卡选择里这一关开不开：封起来的关（sealed，2026-11-29 Jacky：「把第三关封起来」）不管存档怎样都锁着；
 * 其余的 openUpTo 以内直接开（测试用），再往后要前一关打通过
 */
export function levelOpen(level: number, sealed: boolean, openUpTo: number, p: ProgressData): boolean {
  return !sealed && (level <= openUpTo || levelPlayable(level, p));
}

/** 关卡详情（地形、有哪些敌人）显示不显示：进过才显示 */
export function levelKnown(level: number, p: ProgressData): boolean {
  return p.entered.includes(level);
}

/** 这种敌人的图鉴解锁没：杀过一只才解锁 */
export function enemyKnown(kind: string, p: ProgressData): boolean {
  return (p.kills[kind] ?? 0) > 0;
}

/** 无尽模式能不能直接从关卡选择进：这一关普通模式打通过才行 */
export function endlessUnlocked(level: number, p: ProgressData): boolean {
  return level >= 1 && p.cleared.includes(level);
}

/** 记一个最高分，返回是不是破了纪录 */
export function recordBest(p: ProgressData, level: number, mode: string, score: number): boolean {
  const k = `${level}:${mode}`;
  if (score <= (p.best[k] ?? 0)) return false;
  p.best[k] = Math.floor(score);
  return true;
}

export interface EnemyWindow {
  appearAt: number;
  weight: number;
  fadeTo?: number;
}

/**
 * 一关里会刷哪些怪：这一关的刷怪时间线从 timeOffset 起、打 floorSec 秒（到点 BOSS 进场），
 * 出场时间早于结束、而且没在开始前就退场的都算；权重 0 的（木头人）不算
 */
export function levelEnemies(timeOffset: number, floorSec: number, enemies: Readonly<Record<string, EnemyWindow>>): string[] {
  const end = timeOffset + floorSec;
  return Object.entries(enemies)
    .filter(([, e]) => e.weight > 0 && e.appearAt < end && (e.fadeTo === undefined || e.fadeTo > timeOffset))
    .sort((a, b) => a[1].appearAt - b[1].appearAt)
    .map(([k]) => k);
}

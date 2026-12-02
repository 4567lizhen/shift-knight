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
  /** 背包（v2 起，局外成长「背包更换」；规则在 src/rules/backpack/） */
  packs: PackProgress;
  /** 局外货币（v2 起留的位置，还没接任何玩法：怎么挣、花在哪等 Jacky 定） */
  currency: number;
}

/** 存档里的背包：买到 / 送的（owned；打关解锁的不用记，按 cleared 算）、正在背的、每个背包自己的局外升级几级 */
export interface PackProgress {
  owned: string[];
  equipped: string;
  /** 背包编号 → 升级编号 → 几级 */
  levels: Record<string, Record<string, number>>;
}

/** 存档现在的版本：1 = 比赛版（没有背包）；2 = 加了背包和局外货币 */
export const PROGRESS_VERSION = 2;

/** 新存档一开始背的背包（和 src/rules/backpack 的 DEFAULT_BACKPACK 一样；这里不引用它，存档规则不依赖背包表） */
const FIRST_PACK = 'boiler';

export function emptyProgress(): ProgressData {
  return {
    v: PROGRESS_VERSION, entered: [], cleared: [], kills: {}, best: {}, comics: [], name: '',
    packs: { owned: [FIRST_PACK], equipped: FIRST_PACK, levels: {} }, currency: 0,
  };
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
  // v1（比赛版）没有背包和货币：照新存档的默认值补上，原来的进度一样不丢
  p.packs = sanitizePacks(r.packs);
  p.currency = typeof r.currency === 'number' && Number.isFinite(r.currency) && r.currency >= 0 ? Math.floor(r.currency) : 0;
  return p;
}

function sanitizePacks(raw: unknown): PackProgress {
  const out: PackProgress = { owned: [FIRST_PACK], equipped: FIRST_PACK, levels: {} };
  if (!raw || typeof raw !== 'object') return out;
  const r = raw as Record<string, unknown>;
  if (Array.isArray(r.owned)) {
    for (const id of r.owned) if (typeof id === 'string' && id && !out.owned.includes(id)) out.owned.push(id);
  }
  if (typeof r.equipped === 'string' && r.equipped) out.equipped = r.equipped;
  if (r.levels && typeof r.levels === 'object') {
    for (const [pack, ups] of Object.entries(r.levels as Record<string, unknown>)) {
      if (!ups || typeof ups !== 'object') continue;
      const lv: Record<string, number> = {};
      for (const [id, n] of Object.entries(ups as Record<string, unknown>)) if (Number.isInteger(n) && (n as number) > 0) lv[id] = n as number;
      out.levels[pack] = lv;
    }
  }
  return out;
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
  /** 只成群来（群袭）：权重是 0 也算这一关会出的怪 */
  rushOnly?: boolean;
}

/**
 * 一关里会刷哪些怪：这一关的刷怪时间线从 timeOffset 起、打 floorSec 秒（到点 BOSS 进场），
 * 出场时间早于结束、而且没在开始前就退场的都算；权重 0 的（木头人）不算，只成群来的（猛犬）算
 */
export function levelEnemies(timeOffset: number, floorSec: number, enemies: Readonly<Record<string, EnemyWindow>>): string[] {
  const end = timeOffset + floorSec;
  return Object.entries(enemies)
    .filter(([, e]) => (e.weight > 0 || !!e.rushOnly) && e.appearAt < end && (e.fadeTo === undefined || e.fadeTo > timeOffset))
    .sort((a, b) => a[1].appearAt - b[1].appearAt)
    .map(([k]) => k);
}

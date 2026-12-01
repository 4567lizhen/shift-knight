/**
 * 回放对照（docs/设计/模块化改造方案.md 第 1 步）：模块化改造前后，用同一份脚本把游戏逐帧跑一遍，
 * 记下一串检查点，必须逐项相同才算「玩法没变」。这里是纯规则部分：带种子的随机数、脚本怎么写、两份检查点怎么比。
 * 场景那一半（按脚本按键、逐帧推进、记检查点、存文件）在 src/game/replay.ts；脚本在 src/data/replays.ts。
 */

/** 带种子的随机数（mulberry32）：回放时替掉 Math.random，同一个种子每次出同一串数 */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** 字符串 → 32 位种子（回放名字当种子） */
export function hashSeed(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** 回放里的一件事：t 秒（游戏开局后，按回放的固定帧数算）按下 / 松开 Shift，或者把方向转到 aim 度（0 = 正右，顺时针） */
export interface ReplayEvent {
  t: number;
  shift?: 'press' | 'release';
  aim?: number;
}

export interface ReplayScript {
  /** 回放名，也是随机数种子、存档文件名 */
  name: string;
  /**
   * 打开游戏时网址上要带的参数（关卡、种子、无敌、BOSS 试打这些调试参数都在网址上读）。
   * 跑的时候网址 = `/?mute&replay=<name>&<params>`
   */
  params: string;
  /** 跑多少秒（游戏时间，按固定 60 帧算）；骑士死了、关卡结束就提前停 */
  seconds: number;
  /** 开局把这些升级调到几级（'max' = 满级）；不写就是从零开始，升级时自动选第一张卡 */
  upgrades?: Record<string, number | 'max'>;
  events: ReplayEvent[];
  /** 每隔几秒记一个检查点 */
  checkEvery: number;
}

/** 按住 Shift sec 秒（长按 = 升档） */
export function hold(t: number, sec: number): ReplayEvent[] {
  return [{ t, shift: 'press' }, { t: t + sec, shift: 'release' }];
}

/** 短按 Shift（= 降档；1 档短按 = 进 0 档） */
export function tap(t: number): ReplayEvent[] {
  return hold(t, 0.08);
}

/** 从 t0 到 t1，每 every 秒方向转 stepDeg 度，从 startDeg 开始（绕圈跑） */
export function steerSpin(t0: number, t1: number, every: number, stepDeg: number, startDeg = 0): ReplayEvent[] {
  const out: ReplayEvent[] = [];
  let a = startDeg;
  for (let t = t0; t < t1; t += every) {
    out.push({ t, aim: a });
    a = (a + stepDeg) % 360;
  }
  return out;
}

/** 一个检查点：这一刻能看出玩法有没有变的数（都取整到固定位数，免得浮点尾巴误报） */
export interface Checkpoint {
  /** 第几帧 */
  f: number;
  [key: string]: number | string;
}

export interface ReplayResult {
  name: string;
  frames: number;
  endedAt: string;
  checkpoints: Checkpoint[];
}

/** 两份检查点第一处不同：返回一句话说明（哪一帧、哪一项、前后各是多少）；完全一样返回 null */
export function firstDiff(a: Checkpoint[], b: Checkpoint[]): string | null {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    const keys = new Set([...Object.keys(a[i]), ...Object.keys(b[i])]);
    for (const k of keys) {
      if (a[i][k] !== b[i][k]) return `第 ${i} 个检查点（第 ${a[i].f} 帧）的 ${k}：${String(a[i][k])} → ${String(b[i][k])}`;
    }
  }
  if (a.length !== b.length) return `检查点数量不同：${a.length} → ${b.length}`;
  return null;
}

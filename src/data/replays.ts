import { hold, steerSpin, tap, type ReplayEvent, type ReplayScript } from '../rules/replay';

/**
 * 回放对照的脚本（docs/设计/模块化改造方案.md 第 1 步；规则在 src/rules/replay.ts，跑法见 src/game/replay.ts 文件头）。
 * 每份脚本覆盖一块会被模块化改造碰到的玩法：换挡、过热、三个机械改造、升级、两个 BOSS、三个关卡。
 * 改脚本 = 基准要重录（tests/replays/baseline/），别在改造中途改。
 */

/** 绕圈跑 + 时不时来一个急转（换缓转 / 急转姿势、甩尾） */
function wander(t0: number, t1: number, start = 0): ReplayEvent[] {
  const out = steerSpin(t0, t1, 1.5, 28, start);
  for (let t = t0 + 7; t < t1; t += 11) out.push({ t, aim: (start + t * 37) % 360 });
  return out;
}

/** 从 1 档一档档升到 top 档，每档隔 gap 秒 */
function climb(t0: number, top: number, gap: number, from = 1): ReplayEvent[] {
  const out: ReplayEvent[] = [];
  for (let g = from; g < top; g++) out.push(...hold(t0 + (g - from) * gap, 0.5));
  return out;
}

/** 降 n 档（短按 n 次，每次隔 gap 秒） */
function drop(t0: number, n: number, gap: number): ReplayEvent[] {
  const out: ReplayEvent[] = [];
  for (let i = 0; i < n; i++) out.push(...tap(t0 + i * gap));
  return out;
}

const ALL_MAX: Record<string, 'max'> = {
  rocket: 'max', zero: 'max', slash: 'max', blast: 'max',
  damage: 'max', range: 'max', atkspeed: 'max', maxhp: 'max', pickup: 'max', regen: 'max',
};

export const REPLAYS: Record<string, ReplayScript> = {
  /** 第一关从零开始、不无敌：升降档、长时间高档到过热爆炸、升级自动选第一张 */
  l1_basic: {
    name: 'l1_basic',
    params: 'level=1&seed=11',
    seconds: 110,
    checkEvery: 1,
    events: [
      ...wander(0, 110, 0),
      ...climb(5, 3, 3),
      ...drop(20, 1, 1),
      ...climb(26, 5, 2.5, 2),
      // 5 档一直不降，等过热
      ...drop(70, 3, 1.2),
      ...climb(80, 4, 2),
      ...drop(100, 2, 1),
    ],
  },
  /** 第一关、无敌、开局改造全满：旋风斩（每次升档）、火箭冲刺（热时按住）、零档射击（1 档短按）、连锁斩（身前有怪按住） */
  l1_mods: {
    name: 'l1_mods',
    params: 'level=1&seed=12&god',
    seconds: 90,
    checkEvery: 1,
    upgrades: ALL_MAX,
    events: [
      ...wander(0, 90, 90),
      ...climb(5, 5, 2),
      ...hold(16, 0.9),
      ...hold(22, 0.9),
      ...drop(30, 4, 0.8),
      ...tap(36),
      ...hold(50, 0.25),
      ...hold(54, 0.25),
      ...climb(58, 4, 2, 2),
      ...drop(72, 3, 1),
      ...tap(76),
    ],
  },
  /** 第一关 BOSS 试打（巨蛇破土、绕圈、吐毒、体节铠甲），无敌、升级全满（?bossonly 自己给满） */
  l1_boss: {
    name: 'l1_boss',
    params: 'bossonly&seed=13&god',
    seconds: 80,
    checkEvery: 1,
    events: [...wander(0, 80, 180), ...climb(6, 4, 2), ...drop(40, 2, 1), ...climb(50, 5, 2, 2), ...drop(70, 3, 1)],
  },
  /** 第二关从零开始、无敌：锻造室的机关、铁人、蒸汽 */
  l2_basic: {
    name: 'l2_basic',
    params: 'level=2&seed=14&god',
    seconds: 100,
    checkEvery: 1,
    events: [...wander(0, 100, 45), ...climb(5, 4, 3), ...drop(35, 2, 1), ...climb(45, 5, 2.5, 2), ...drop(80, 3, 1.2)],
  },
  /** 第二关 BOSS 试打（MK II 三个阶段），无敌、升级全满 */
  l2_boss: {
    name: 'l2_boss',
    params: 'bossonly=2&seed=15&god',
    seconds: 90,
    checkEvery: 1,
    events: [...wander(0, 90, 270), ...climb(6, 5, 2), ...drop(30, 4, 0.8), ...tap(35), ...climb(50, 4, 2, 2), ...drop(75, 2, 1)],
  },
  /** 新手村（教学关）：木桩、改装台（2026-12-01 起三个技能练习区拿掉了） */
  village: {
    name: 'village',
    params: 'level=0&seed=16&god',
    seconds: 70,
    checkEvery: 1,
    events: [...wander(0, 70, 0), ...climb(5, 3, 3), ...drop(25, 2, 1), ...tap(28), ...climb(40, 4, 2), ...drop(60, 3, 1)],
  },
};

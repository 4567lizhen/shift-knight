/**
 * 第二关锻造室的机械敌人：新的几种动法（2026-11-28 Jacky 点头的方案 docs/调研/锻造室-机械敌人.md）。
 * 冲车用原来的 charger、炉渣炮用原来的 ranged，这里只放新的：滚轮的惯性、焊工的喷火、锅炉的升压自爆。
 * 纯规则，不 import Phaser；参数在 src/data/forgeEnemies.ts 的 FORGE_ENEMY_MOVES，接进游戏在 src/game/levels/forgeEnemies.ts；数全是假设。
 */

/**
 * 滚轮仔：速度往「朝目标 × speed」追，但每秒只追上 accel 这么多（指数接近）——转弯慢、冲过头要兜回来。
 * 返回新的速度
 */
export function inertia(vx: number, vy: number, dirX: number, dirY: number, speed: number, accel: number, dt: number): { vx: number; vy: number } {
  const len = Math.hypot(dirX, dirY) || 1;
  const tx = (dirX / len) * speed;
  const ty = (dirY / len) * speed;
  const k = 1 - Math.exp(-accel * dt);
  return { vx: vx + (tx - vx) * k, vy: vy + (ty - vy) * k };
}

export type WelderState = 'walk' | 'aim' | 'fire' | 'recover';

export interface WelderCfg {
  /** 离骑士多近开始停下 */
  range: number;
  /** 焊枪变亮（预警）多久 */
  aimSec: number;
  /** 喷火多久（这段时间里骑士在火里就挨一下） */
  fireSec: number;
  /** 喷完缓多久才再走 */
  recoverSec: number;
}

/** 焊工一帧：d = 离骑士多远。返回新状态、阶段里还剩多久、这一帧是不是刚开始喷火 */
export function welderStep(state: WelderState, t: number, d: number, dt: number, c: WelderCfg): { state: WelderState; t: number; flare: boolean } {
  if (state === 'walk') {
    if (d < c.range) return { state: 'aim', t: c.aimSec, flare: false };
    return { state, t: 0, flare: false };
  }
  const left = t - dt;
  if (left > 0) return { state, t: left, flare: false };
  if (state === 'aim') return { state: 'fire', t: c.fireSec, flare: true };
  if (state === 'fire') return { state: 'recover', t: c.recoverSec, flare: false };
  return { state: 'walk', t: 0, flare: false };
}

/** 骑士在不在焊工前面那一小股火里：焊工朝 dir，火长 len、半宽角 half（弧度） */
export function inTorch(ex: number, ey: number, dir: number, kx: number, ky: number, len: number, half: number, kr = 0): boolean {
  const dx = kx - ex;
  const dy = ky - ey;
  const d = Math.hypot(dx, dy);
  if (d > len + kr) return false;
  if (d < kr) return true;
  let a = Math.atan2(dy, dx) - dir;
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return Math.abs(a) <= half + Math.asin(Math.min(1, kr / d));
}

export type BombState = 'walk' | 'fuse' | 'boom';

export interface BombCfg {
  /** 离骑士多近开始升压 */
  range: number;
  /** 升压多久炸 */
  fuseSec: number;
}

/** 锅炉炸弹一帧：升压一开始就停不下来（骑士跑远了照样炸）；boom = 这一帧炸 */
export function bombStep(state: BombState, t: number, d: number, dt: number, c: BombCfg): { state: BombState; t: number; boom: boolean } {
  if (state === 'walk') {
    if (d < c.range) return { state: 'fuse', t: c.fuseSec, boom: false };
    return { state, t: 0, boom: false };
  }
  if (state === 'fuse') {
    const left = t - dt;
    if (left > 0) return { state, t: left, boom: false };
    return { state: 'boom', t: 0, boom: true };
  }
  return { state, t: 0, boom: false };
}

/** 无人机抓零件：手里已经有 carried 颗，最多 max 颗；返回这一颗抓不抓 */
export function canGrab(carried: number, max: number): boolean {
  return carried < max;
}

/** 无人机被打下来：手里的零件连本带利掉出来（mul 倍，向上取整） */
export function dropBack(carried: number, mul: number): number {
  return carried > 0 ? Math.ceil(carried * mul) : 0;
}

export type IronState = 'walk' | 'punch' | 'slam' | 'recover';

export interface IronCfg {
  /** 贴近多少开始抡拳；蓄力多久 */
  punchRange: number;
  punchSec: number;
  /** 骑士在多远以内才砸地；砸地前预警多久；两次砸地至少隔多久；刷出来以后多久才第一次砸 */
  slamRange: number;
  slamSec: number;
  slamEvery: number;
  slamFirst: number;
  /** 出完招缓多久再走 */
  recoverSec: number;
}

/**
 * 铁人一帧（2026-11-29 Jacky 认的：「慢走、贴近了抡拳；每隔几秒双拳砸地——先出洋红预警圈，砸下去一圈铁水溅开伤人」）。
 * cd = 离下一次能砸地还有多久。砸地优先（冷却好了、骑士在 slamRange 里、看得到）；不然贴近了抡拳。
 * 返回新状态、阶段里还剩多久、新冷却、这一帧是不是刚出拳 / 刚砸下去
 */
export function ironStep(state: IronState, t: number, cd: number, d: number, dt: number, c: IronCfg): { state: IronState; t: number; cd: number; punch: boolean; slam: boolean } {
  const ncd = Math.max(0, cd - dt);
  if (state === 'walk') {
    if (ncd <= 0 && d < c.slamRange) return { state: 'slam', t: c.slamSec, cd: c.slamEvery, punch: false, slam: false };
    if (d < c.punchRange) return { state: 'punch', t: c.punchSec, cd: ncd, punch: false, slam: false };
    return { state, t: 0, cd: ncd, punch: false, slam: false };
  }
  const left = t - dt;
  if (left > 0) return { state, t: left, cd: ncd, punch: false, slam: false };
  if (state === 'punch') return { state: 'recover', t: c.recoverSec, cd: ncd, punch: true, slam: false };
  if (state === 'slam') return { state: 'recover', t: c.recoverSec, cd: ncd, punch: false, slam: true };
  return { state: 'walk', t: 0, cd: ncd, punch: false, slam: false };
}

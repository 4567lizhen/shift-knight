import { ARENA } from '../data/balance';
import type { Rng } from './rng';

export interface Gate {
  index: number;
  /** 出入口朝外的方向（弧度） */
  angle: number;
  /** 墙内侧开口中心 */
  x: number;
  y: number;
}

/** 出入口均匀分布在圆周上，第 0 个在正上方 */
export function makeGates(cx: number, cy: number, n = ARENA.gates, r = ARENA.radius): Gate[] {
  return Array.from({ length: n }, (_, i) => {
    const angle = -Math.PI / 2 + (i / n) * Math.PI * 2;
    return { index: i, angle, x: cx + Math.cos(angle) * r, y: cy + Math.sin(angle) * r };
  });
}

/** 把点限制在圆内（考虑自身半径）。返回新坐标和是否撞墙。 */
export function clampToCircle(x: number, y: number, r: number, cx: number, cy: number, R: number): { x: number; y: number; hit: boolean } {
  const dx = x - cx;
  const dy = y - cy;
  const d = Math.hypot(dx, dy);
  const max = R - r;
  if (d <= max || d === 0) return { x, y, hit: false };
  return { x: cx + (dx / d) * max, y: cy + (dy / d) * max, hit: true };
}

/**
 * 选一个出入口：离玩家太近的尽量不用（免得贴脸刷怪），其余按距离加权，远的稍微多一些。
 * 全部都太近（理论上不会）时退回随机。
 */
export function pickGate(gates: readonly Gate[], px: number, py: number, rng: Rng): Gate {
  const far = gates.filter((g) => Math.hypot(g.x - px, g.y - py) >= ARENA.avoidNearPlayer);
  const pool = far.length > 0 ? far : gates;
  return rng.pickWeighted(pool, (g) => 0.5 + Math.hypot(g.x - px, g.y - py) / ARENA.radius);
}

/** 怪物出生点：出入口外侧 */
export function gateSpawnPoint(g: Gate, cx: number, cy: number, jitter: number): { x: number; y: number } {
  const r = ARENA.radius + ARENA.wallThickness + ARENA.spawnOutside;
  const side = g.angle + Math.PI / 2;
  return {
    x: cx + Math.cos(g.angle) * r + Math.cos(side) * jitter,
    y: cy + Math.sin(g.angle) * r + Math.sin(side) * jitter,
  };
}

/**
 * 怪物出生点（2026-11-27 Jacky：「去掉游戏中目前所有的刷怪的点位……我不希望怪物从一个特定的位置直接刷出来。怪物是应该从在这个地图的边缘慢慢出现的」）：
 * 场地边缘那一圈（墙内侧往里 inset）上随机一点。离玩家 avoid 以内的不用（免得贴脸冒出来）：随机试 tries 次，
 * 都太近（玩家贴着墙）就取玩家正对面那一点。angle = 这一点相对圆心的方向（朝外）。
 */
export function edgeSpawnPoint(
  cx: number, cy: number, px: number, py: number, rng: Rng,
  r = ARENA.radius - ARENA.edgeInset, avoid = ARENA.avoidNearPlayer, tries = 8,
): { x: number; y: number; angle: number } {
  const at = (angle: number) => ({ x: cx + Math.cos(angle) * r, y: cy + Math.sin(angle) * r, angle });
  for (let i = 0; i < tries; i++) {
    const p = at(rng.range(-Math.PI, Math.PI));
    if (Math.hypot(p.x - px, p.y - py) >= avoid) return p;
  }
  return at(Math.atan2(py - cy, px - cx) + Math.PI);
}

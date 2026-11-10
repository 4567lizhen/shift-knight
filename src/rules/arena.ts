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

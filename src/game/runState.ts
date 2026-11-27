import { MAP } from '../data/map';
import { buildRunMap, nodeById, type MapNode } from '../rules/runMap';

/**
 * 这一局走到地图的哪了（地图场景和战斗场景共用）。一局的其余进度（等级、升级、生命、改造）在 GameScene 里，
 * 关卡之间 GameScene 只是睡着，不重建。
 */
export const RUN = {
  nodes: [] as MapNode[],
  /** 现在站在哪个节点（打完的那个；刚开局是村庄） */
  at: 'start',
  /** 走过的节点 */
  visited: new Set<string>(),
  active: false,
};

export function newRun(seed: number): void {
  let s = seed | 0 || 1;
  const rand = (): number => {
    s = (Math.imul(s, 1103515245) + 12345) | 0;
    return (s >>> 0) / 4294967296;
  };
  RUN.nodes = buildRunMap(MAP.plan, rand);
  RUN.at = 'start';
  RUN.visited = new Set(['start']);
  RUN.active = true;
}

export function currentNode(): MapNode | undefined {
  return nodeById(RUN.nodes, RUN.at);
}

/**
 * 往下走一关（2026-11-27 Jacky：「我们这个游戏取消地图」——不再在地图上选，按顺序一层层打下去）：
 * 走到下一步的第一个节点（精英关已经关掉，每步两个都是普通关），记成「现在在这」，返回它；已经是最后一层就返回 undefined
 */
export function advance(): MapNode | undefined {
  const next = reachable()[0];
  if (!next) return undefined;
  RUN.at = next.id;
  RUN.visited.add(next.id);
  return next;
}

/** 从现在的位置能去哪几个 */
export function reachable(): MapNode[] {
  const cur = currentNode();
  return cur ? cur.next.map((id) => nodeById(RUN.nodes, id)!).filter(Boolean) : [];
}

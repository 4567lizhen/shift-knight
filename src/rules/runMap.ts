/**
 * 一局的世界地图（2026-11-25 Jacky：「添加世界地图：起点为机械城堡边缘的一个中世纪风格的村庄，玩家点击选择下一步的关卡，
 * 机械城堡占据地图大部分，分成多层（目前是三层），从地下室一直到塔顶」）。不依赖 Phaser。
 * 结构：村庄（起点）→ 每层若干「步」，每步左右两个节点，可以走到下一步的任意一个。
 * 2026-11-25 Jacky 改：每层一关 = 10 分钟发育 + 这一层的 BOSS，打赢才进下一层（MAP.plan.floors = [1, 1, 1]）。
 * 每关都从 0 计时、打到 BOSS 死为止，所以 t0 = 0、t1 = null；最后一层的节点 last = true（打赢就通关）。
 */

export type NodeKind = 'start' | 'fight' | 'elite' | 'boss';

export interface MapNode {
  id: string;
  kind: NodeKind;
  /** 第几层：0 = 村庄，1 = 地下室，2 = 中层，3 = 塔顶 */
  floor: number;
  /** 全局第几步（村庄是 0） */
  step: number;
  /** 左 0 / 右 1；村庄和 BOSS 只有一个，记 0 */
  lane: number;
  t0: number;
  t1: number | null;
  next: string[];
  /** 最后一层（打赢这一层的 BOSS 就通关） */
  last: boolean;
}

export interface MapPlan {
  /** 每层几步（不含村庄） */
  floors: readonly number[];
  /** 每步两个节点里，有多大概率其中一个是精英关（另一个总是普通关） */
  eliteChance: number;
}

/** 按种子生成一张地图。rand 给 0–1 */
export function buildRunMap(plan: MapPlan, rand: () => number): MapNode[] {
  const nodes: MapNode[] = [{ id: 'start', kind: 'start', floor: 0, step: 0, lane: 0, t0: 0, t1: null, next: [], last: false }];
  let prev: MapNode[] = [nodes[0]];
  let step = 1;
  const lastFloor = plan.floors.length;
  plan.floors.forEach((steps, fi) => {
    for (let s = 0; s < steps; s++) {
      const eliteLane = rand() < plan.eliteChance ? (rand() < 0.5 ? 0 : 1) : -1;
      const row: MapNode[] = [0, 1].map((lane) => ({
        id: `f${fi + 1}s${s}l${lane}`,
        kind: lane === eliteLane ? 'elite' : 'fight',
        floor: fi + 1,
        step,
        lane,
        t0: 0,
        t1: null,
        next: [],
        last: fi + 1 === lastFloor && s === steps - 1,
      }));
      for (const p of prev) p.next = row.map((n) => n.id);
      nodes.push(...row);
      prev = row;
      step++;
    }
  });
  return nodes;
}

export function nodeById(nodes: readonly MapNode[], id: string): MapNode | undefined {
  return nodes.find((n) => n.id === id);
}

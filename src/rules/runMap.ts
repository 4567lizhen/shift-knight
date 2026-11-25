/**
 * 一局的世界地图（2026-11-25 Jacky：「添加世界地图：起点为机械城堡边缘的一个中世纪风格的村庄，玩家点击选择下一步的关卡，
 * 机械城堡占据地图大部分，分成多层（目前是三层），从地下室一直到塔顶」）。不依赖 Phaser。
 * 结构：村庄（起点）→ 每层若干「步」，每步左右两个节点，可以走到下一步的任意一个 → 塔顶一个 BOSS 节点。
 * 每个节点在整局时间线上占一段 [t0, t1)（刷怪节奏、解锁的怪都按这条时间线，和原来一局 10 分钟一样）；BOSS 节点没有 t1，打赢为止。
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
}

export interface MapPlan {
  /** 每层几步（不含村庄和 BOSS 层）；每步打多少秒 */
  floors: readonly number[];
  stageSec: number;
  /** 每步两个节点里，有多大概率其中一个是精英关（另一个总是普通关） */
  eliteChance: number;
  /** BOSS 关从时间线的第几秒开始（BOSS 在 appearAt 进场，这里给早几秒） */
  bossAt: number;
}

/** 按种子生成一张地图。rand 给 0–1 */
export function buildRunMap(plan: MapPlan, rand: () => number): MapNode[] {
  const nodes: MapNode[] = [{ id: 'start', kind: 'start', floor: 0, step: 0, lane: 0, t0: 0, t1: 0, next: [] }];
  let prev: MapNode[] = [nodes[0]];
  let step = 1;
  let t = 0;
  plan.floors.forEach((steps, fi) => {
    for (let s = 0; s < steps; s++) {
      const eliteLane = rand() < plan.eliteChance ? (rand() < 0.5 ? 0 : 1) : -1;
      const row: MapNode[] = [0, 1].map((lane) => ({
        id: `f${fi + 1}s${s}l${lane}`,
        kind: lane === eliteLane ? 'elite' : 'fight',
        floor: fi + 1,
        step,
        lane,
        t0: t,
        t1: t + plan.stageSec,
        next: [],
      }));
      for (const p of prev) p.next = row.map((n) => n.id);
      nodes.push(...row);
      prev = row;
      step++;
      t += plan.stageSec;
    }
  });
  const boss: MapNode = { id: 'boss', kind: 'boss', floor: plan.floors.length + 1, step, lane: 0, t0: plan.bossAt, t1: null, next: [] };
  for (const p of prev) p.next = [boss.id];
  nodes.push(boss);
  return nodes;
}

export function nodeById(nodes: readonly MapNode[], id: string): MapNode | undefined {
  return nodes.find((n) => n.id === id);
}

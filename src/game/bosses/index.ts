import type { GameScene } from '../scenes/GameScene';
import type { BossModule } from './boss';
import { MalvexBoss } from './malvex';
import { SerpentBoss } from './serpent';

export type { BossModule } from './boss';

/**
 * 场景自己管的 BOSS 注册表：这一层的 BOSS 编号（MAP.bosses）→ 怎么建。加一个 BOSS 就在这里登记一行。
 * 锻造室的 MK II 不在这里（归关卡模块，见 levels/level.ts 的 startBoss）。
 */
const BOSSES: Record<string, (g: GameScene) => BossModule> = {
  serpent: (g) => new SerpentBoss(g),
  malvex: (g) => new MalvexBoss(g),
};

/** 不认识的编号（村庄那一层是空的）照原来的规矩当机械狂人 */
export function makeBoss(id: string, g: GameScene): BossModule {
  return (BOSSES[id] ?? BOSSES.malvex)(g);
}

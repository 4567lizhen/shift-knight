import type { LevelMap } from '../../data/levels';
import type { GameScene } from '../scenes/GameScene';
import { DungeonLevel } from './dungeon';
import { ForgeMap } from './forge';
import type { Level } from './level';
import { VillageMap } from './village';

export type { Level } from './level';

/**
 * 关卡模块注册表：场地编号（LevelDef.map）→ 怎么建。各关互相不引用；开哪一关就只建哪一关的模块。
 * 加一关 = 在 src/game/levels/ 新建模块、这里登记一行，再在 src/data/levels.ts 的 LEVEL_LOOK / LEVELS 各加一项（第三关还没设计，封着，不建）。
 */
const LEVEL_MODULES: Record<LevelMap, (g: GameScene, seed: number) => Level> = {
  village: (g) => new VillageMap(g),
  dungeon: (g) => new DungeonLevel(g),
  forge: (g, seed) => new ForgeMap(g, seed),
};

export function makeLevel(g: GameScene, map: LevelMap, seed: number): Level {
  return (LEVEL_MODULES[map] ?? LEVEL_MODULES.dungeon)(g, seed);
}

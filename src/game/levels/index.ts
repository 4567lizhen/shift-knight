import type { LevelMap } from '../../data/levels';
import type { GameScene } from '../scenes/GameScene';
import { DungeonLevel } from './dungeon';
import { ForgeMap } from './forge';
import type { Level } from './level';
import { VillageMap } from './village';

export type { Level } from './level';

/** 开哪一关就只建哪一关的模块（各关互相不引用；第三关还没设计，暂时用地牢的模块） */
export function makeLevel(g: GameScene, map: LevelMap, seed: number): Level {
  if (map === 'village') return new VillageMap(g);
  if (map === 'forge') return new ForgeMap(g, seed);
  return new DungeonLevel(g);
}

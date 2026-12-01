import type { GameScene } from '../scenes/GameScene';
import { BoilerKit } from './boiler/kit';
import type { PackKit } from './kit';

export type { PackKit } from './kit';

/**
 * 背包在场景里那一半的注册表：编号 → 怎么建（规则那一半的注册表在 src/rules/backpack/index.ts）。
 * 加一个背包就在这里登记一行。
 */
const KITS: Record<string, (g: GameScene) => PackKit> = {
  boiler: (g) => new BoilerKit(g),
};

/** 开局时建这一局的背包（不认识的编号用锅炉） */
export function makeKit(id: string, g: GameScene): PackKit {
  return (KITS[id] ?? KITS.boiler)(g);
}

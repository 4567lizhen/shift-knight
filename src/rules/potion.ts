/**
 * 血瓶掉不掉（src/data/balance.ts 的 POTION）：普通怪按它掉多少能量算概率（perEnergy × 能量）；
 * 精英另外有 eliteChance 的概率（2026-11-29 Jacky「减少血瓶掉落率」，原来精英必掉）。两样任一中就掉，返回合起来的概率
 */
export function potionChance(elite: boolean, energy: number, P: { perEnergy: number; eliteChance: number }): number {
  const base = Math.min(1, Math.max(0, P.perEnergy * energy));
  return elite ? 1 - (1 - base) * (1 - P.eliteChance) : base;
}

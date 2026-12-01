import { BASE_MAX_GEAR, PLAYER, SHIFT } from '../data/balance';
import { packStatDefaults, type PackStats } from './backpack';

/** 所有背包共用的属性：6 项共用升级改的那些 + 换挡（最高档、长按多久算升档） */
export interface CoreStats {
  damageMul: number;
  rangeMul: number;
  /** 攻速：自动出刀间隔 ÷ attackSpeedMul（2026-11-30 Jacky 加的升级，每级 +15%） */
  attackSpeedMul: number;
  maxHp: number;
  /** 拾取范围 = 方向圈半径 × pickupMul（2026-11-27 起；原来是固定的 pickupRadius） */
  pickupMul: number;
  regenPerSec: number;
  maxGear: number;
  holdThresholdSec: number;
}

/** 玩家当前的派生属性：基础值 + 升级。共用属性 + 各背包自己的属性（src/rules/backpack/）。规则层和场景都从这里读。 */
export type PlayerStats = CoreStats & PackStats;

export function baseStats(): PlayerStats {
  return {
    damageMul: 1,
    rangeMul: 1,
    attackSpeedMul: 1,
    maxHp: PLAYER.maxHp,
    pickupMul: 1,
    regenPerSec: 0,
    maxGear: BASE_MAX_GEAR,
    holdThresholdSec: SHIFT.holdThresholdSec,
    ...packStatDefaults(),
  };
}

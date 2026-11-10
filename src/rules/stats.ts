import { BASE_MAX_GEAR, PLAYER, SHIFT } from '../data/balance';

/** 玩家当前的派生属性：基础值 + 升级。规则层和场景都从这里读。 */
export interface PlayerStats {
  damageMul: number;
  rangeMul: number;
  maxHp: number;
  pickupRadius: number;
  regenPerSec: number;
  maxGear: number;
  holdThresholdSec: number;
  upshiftDash: boolean;
  heatMul: number;
  gear1CoolMul: number;
  lockCoolMul: number;
  blastRadiusMul: number;
  selfDamageMul: number;
  burnZone: boolean;
}

export function baseStats(): PlayerStats {
  return {
    damageMul: 1,
    rangeMul: 1,
    maxHp: PLAYER.maxHp,
    pickupRadius: PLAYER.pickupRadius,
    regenPerSec: 0,
    maxGear: BASE_MAX_GEAR,
    holdThresholdSec: SHIFT.holdThresholdSec,
    upshiftDash: false,
    heatMul: 1,
    gear1CoolMul: 1,
    lockCoolMul: 1,
    blastRadiusMul: 1,
    selfDamageMul: 1,
    burnZone: false,
  };
}

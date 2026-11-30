import { BASE_MAX_GEAR, PLAYER, SHIFT } from '../data/balance';

/** 玩家当前的派生属性：基础值 + 升级。规则层和场景都从这里读。 */
export interface PlayerStats {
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
  /** 机械改造各几级（0 = 没有） */
  rocketLv: number;
  zeroLv: number;
  slashLv: number;
  /** 降档保护时长倍数（变速箱 2 级） */
  graceMul: number;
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
    attackSpeedMul: 1,
    maxHp: PLAYER.maxHp,
    pickupMul: 1,
    regenPerSec: 0,
    maxGear: BASE_MAX_GEAR,
    holdThresholdSec: SHIFT.holdThresholdSec,
    rocketLv: 0,
    zeroLv: 0,
    slashLv: 0,
    graceMul: 1,
    heatMul: 1,
    gear1CoolMul: 1,
    lockCoolMul: 1,
    blastRadiusMul: 1,
    selfDamageMul: 1,
    burnZone: false,
  };
}

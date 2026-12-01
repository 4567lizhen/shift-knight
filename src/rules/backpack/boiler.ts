import type { UpgradeDef } from '../upgrades';
import type { BackpackDef } from './types';

/**
 * 背包一号「锅炉」（Game Off 参赛版的那一套）：换挡生热、过热爆炸；三条路线变速箱 / 冷却 / 爆破，
 * 三个机械改造导弹冲刺 / 零档射击 / 旋风斩。数值都是「假设」。
 */

/** 锅炉自己的属性（共用属性在 stats.ts 的 CoreStats） */
export interface BoilerStats {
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

const ROUTES: readonly UpgradeDef[] = [
  {
    id: 'gearbox',
    route: 'gearbox',
    // 2026-11-27 Jacky：「改成变速箱第一级就解锁五档」（原来五档是第 3 级，要连拿三次变速箱，经常整局都拿不到）
    levels: [
      { title: 'Fifth Gear', desc: 'Unlocks gear 5: fastest, with a forward shockwave', apply: (s) => { s.maxGear = 5; } },
      { title: 'Quick Clutch', desc: 'Upshift hold time -40%', apply: (s) => { s.holdThresholdSec *= 0.6; } },
      { title: 'Rev Buffer', desc: 'Downshift overheat protection lasts twice as long', apply: (s) => { s.graceMul = 2; } },
    ],
  },
  {
    id: 'cooler',
    route: 'cooler',
    levels: [
      { title: 'Heat Sinks', desc: 'Heat build-up -20%', apply: (s) => { s.heatMul *= 0.8; } },
      { title: 'Idle Vent', desc: 'Gear 1 cools 60% faster', apply: (s) => { s.gear1CoolMul *= 1.6; } },
      { title: 'Emergency Purge', desc: 'Overheat lock time halved', apply: (s) => { s.lockCoolMul *= 2; } },
    ],
  },
  {
    id: 'blast',
    route: 'blast',
    levels: [
      { title: 'Bigger Bang', desc: 'Overheat blast radius +30%', apply: (s) => { s.blastRadiusMul *= 1.3; } },
      { title: 'Blast Shield', desc: 'Overheat self-damage -50%', apply: (s) => { s.selfDamageMul *= 0.5; } },
      { title: 'Scorched Earth', desc: 'Overheat leaves a burning zone for 3s', apply: (s) => { s.burnZone = true; } },
    ],
  },
];

// 机械改造（每升 MODS.everyLevels 级出一次，只从这三条里抽）
const MODS: readonly UpgradeDef[] = [
  {
    id: 'rocket',
    route: 'mod',
    levels: [
      { title: 'Rocket Dash', desc: 'Upshift at the heat warning: launch like a missile, then explode bigger and harder', apply: (s) => { s.rocketLv = 1; } },
      { title: 'Magnet Bomb', desc: 'Parts from missile kills fly back to you after the blast. Each one heals', apply: (s) => { s.rocketLv = 2; } },
      { title: 'Shockwave Recall', desc: 'The missile blast sends a second wave back to you. Stay in gear 3 while overheated', apply: (s) => { s.rocketLv = 3; } },
    ],
  },
  {
    id: 'zero',
    route: 'mod',
    levels: [
      { title: 'Zero Gear', desc: 'Tap Shift in gear 1 to coast into gear 0: it charges for 1.2s, then fires at everything nearby', apply: (s) => { s.zeroLv = 1; } },
      { title: 'Spreading Fire', desc: 'Zero Gear range keeps growing while you fire, up to double', apply: (s) => { s.zeroLv = 2; } },
      { title: 'Bullet Time', desc: 'While Zero Gear charges and fires, everything but you slows down 5x', apply: (s) => { s.zeroLv = 3; } },
    ],
  },
  {
    id: 'slash',
    route: 'mod',
    levels: [
      // 2026-11-27 Jacky 重做：原来是「升到 4、5 档往前冲一段砍过去」
      { title: 'Whirlwind Slash', desc: 'Every upshift unleashes a 360 spin slash around you', apply: (s) => { s.slashLv = 1; } },
      { title: 'Overheat Frenzy', desc: 'The hotter you run, the faster you attack. Fastest while overheated', apply: (s) => { s.slashLv = 2; } },
      { title: 'Chain Slash', desc: 'Hold Shift with enemies ahead: leap foe to foe, untouchable, then a 360 slash', apply: (s) => { s.slashLv = 3; } },
    ],
  },
];

export const BOILER: BackpackDef<BoilerStats> = {
  id: 'boiler',
  routes: ROUTES,
  mods: MODS,
  stats: () => ({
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
  }),
};

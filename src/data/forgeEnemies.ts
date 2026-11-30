import type { EnemySpec } from './balance';
import { MAP } from './map';

/**
 * 第二关锻造室自己的六种机器（方案 docs/调研/锻造室-机械敌人.md，2026-11-28 Jacky：「可以」）。
 * 各关独立（2026-11-28 Jacky）：第一关的怪在这一关不出，这一关的怪也不进第一关那张 ENEMIES；
 * 游戏里由 ForgeMap 的 Level.enemies 交给刷怪，关卡选择从 LEVELS 的 enemies 读。行为在 src/game/levels/forgeEnemies.ts。
 * 数全是假设。
 */
export type ForgeEnemyId = 'cog_roller' | 'welder' | 'hook_drone' | 'ram_cart' | 'boiler_bomb' | 'slag_mortar' | 'iron_man' | 'forge_fab' | 'steam_trap';

/** 第二关的刷怪时间线接着第一关往后（难度、刷怪密度都按整条时间线算），这一关开打时是第几秒 */
const T0 = MAP.difficulty[1].timeOffset;

/**
 * appearAt 这里写「这一关开打后第几秒开始出」：滚轮 0:00、焊工 0:30、无人机 1:30、冲车 4:00、锅炉 4:00、炉渣炮 6:00（10 分钟时间线，普通模式 × 1/2）。
 * 生命再乘这一层的 MAP.difficulty hpMul（1.8）。move = level 的由锻造室模块自己管怎么走；冲车照冲锋的走、炉渣炮照远程的走
 */
const SPECS: Record<ForgeEnemyId, EnemySpec> = {
  cog_roller: { hp: 10, speed: 150, radius: 13, contactDamage: 5, move: 'level', energy: 1, appearAt: 0, weight: 10 },
  welder: { hp: 28, speed: 80, radius: 21, contactDamage: 8, move: 'level', energy: 2, appearAt: 30, weight: 7 },
  hook_drone: { hp: 14, speed: 165, radius: 14, contactDamage: 6, move: 'level', energy: 1, appearAt: 90, weight: 4 },
  // 2026-11-28 和第一关的野猪、甲虫一样少刷（Jacky：高级怪「刷的数量一定要少」）：冲车 180 → 240、权重 2 → 1、同时最多 4；炉渣炮 300 → 360、1.5 → 0.8、最多 3
  ram_cart: { hp: 80, speed: 70, radius: 32, contactDamage: 15, move: 'charger', energy: 5, appearAt: 240, weight: 1, maxAlive: 4 },
  boiler_bomb: { hp: 20, speed: 105, radius: 18, contactDamage: 4, move: 'level', energy: 2, appearAt: 240, weight: 2.5 },
  slag_mortar: { hp: 95, speed: 45, radius: 32, contactDamage: 6, move: 'ranged', energy: 6, appearAt: 360, weight: 0.8, maxAlive: 3 },
  // 2026-11-29 Jacky 定的新设计（数 Jacky：「可以，按这组数做」）：权重 0 = 不走正常刷怪，只从制造仓出来 / 只从井口升起来（src/game/forgeFabs.ts）
  // 铁人：制造仓造出来的精英（「比正常铁人厚三倍」），慢走、抡拳、双拳砸地；制造仓：不动、能打坏
  // 半径：正式图的身子约 53×44 美术像素（和骑士一样高、宽一倍）
  iron_man: { hp: 120, speed: 55, radius: 40, contactDamage: 8, move: 'level', energy: 6, appearAt: 0, weight: 0 },
  forge_fab: { hp: 300, speed: 0, radius: 64, contactDamage: 0, move: 'level', energy: 10, appearAt: 0, weight: 0 },
  // 蒸汽陷阱：从地下井口升起来、喷浓雾，不动、能打坏（src/game/forgeTraps.ts）
  steam_trap: { hp: 150, speed: 0, radius: 44, contactDamage: 0, move: 'level', energy: 4, appearAt: 0, weight: 0 },
};

/** 刷怪用的怪表：出场时间换成整条时间线上的秒数 */
export const FORGE_ENEMIES: Readonly<Record<ForgeEnemyId, EnemySpec>> = Object.fromEntries(
  Object.entries(SPECS).map(([id, s]) => [id, { ...s, appearAt: T0 + s.appearAt }]),
) as Record<ForgeEnemyId, EnemySpec>;

/**
 * 六种的动法参数（规则 src/rules/forgeEnemies.ts）：
 * roller：accel 每秒追上目标速度的比例（越小越像惯性大、转得慢）。
 * welder：range 内停下、aimSec 焊枪变亮、fireSec 喷火（火长 len、半宽角 halfDeg，伤 damage）、recoverSec 缓一下。
 * drone：pickR 飞过零件多近能抓、maxCarry 最多抓几颗、dropMul 打下来掉多少倍。会飞：不掉进沉下去的地板。
 * ram：冲锋撞墙愣 wallStunSec 秒。
 * bomb：range 内开始升压、fuseSec 后炸（半径 radius、伤骑士 damage、伤怪 enemyDamage）；先被打死就原地泄压爆一下（只伤怪 popDamage、半径 popRadius）。
 * slag：炉渣弹落地留一摊铁水（puddleR、puddleSec 秒、每秒 puddleDps）
 */
export const FORGE_ENEMY_MOVES = {
  roller: { accel: 2.2 },
  welder: { range: 80, aimSec: 0.5, fireSec: 0.25, recoverSec: 0.6, len: 78, halfDeg: 22, damage: 12 },
  drone: { pickR: 34, maxCarry: 5, dropMul: 1.5 },
  ram: { wallStunSec: 1.0 },
  bomb: { range: 120, fuseSec: 1.0, radius: 110, damage: 25, enemyDamage: 60, popRadius: 90, popDamage: 45 },
  slag: { puddleR: 46, puddleSec: 2, puddleDps: 12 },
  /**
   * 铁人（规则 ironStep）：贴近 punchRange 蓄 punchSec 出拳打 punchDamage；骑士在 slamRange 以内、冷却好了就双拳砸地——洋红预警圈 slamSec，
   * 砸下去半径 slamR 内伤 slamDamage，留一摊半径 puddleR 的铁水烧 puddleSec 秒（每秒照炉渣滩 slag.puddleDps）；两次砸地隔 slamEvery，刷出来 slamFirst 秒后才第一次砸
   */
  iron: { punchRange: 70, punchSec: 0.45, punchDamage: 14, slamRange: 300, slamSec: 1.1, slamEvery: 7, slamFirst: 3, slamR: 140, slamDamage: 20, puddleR: 60, puddleSec: 3, recoverSec: 0.5 },
} as const;

/** 关卡选择图鉴里的名字和一句话（英文，比赛版只做英文） */
export const FORGE_BESTIARY: Record<ForgeEnemyId, { name: string; blurb: string }> = {
  cog_roller: { name: 'Cog Roller', blurb: 'A brass cog with a grudge. Fast and heavy, it overshoots every turn.' },
  welder: { name: 'Welder Bot', blurb: 'Stops close, its torch flares, then a short jet of fire. Watch for the magenta cone.' },
  hook_drone: { name: 'Hook Drone', blurb: 'Steals the parts you leave on the floor. Shoot it down and they come back with interest.' },
  ram_cart: { name: 'Ram Cart', blurb: 'Aims, then rams in a straight line. Lure it under a hammer or onto a sinking floor.' },
  boiler_bomb: { name: 'Boiler Bomb', blurb: 'Builds up pressure and bursts. Break it first and the blast only hurts its friends.' },
  slag_mortar: { name: 'Slag Mortar', blurb: 'Lobs molten slag from afar. The puddles burn for a while.' },
  iron_man: { name: 'Iron Man', blurb: 'Poured fresh from the fabricator, still glowing. Slow, tough, and its double-fist slam splashes molten iron.' },
  forge_fab: { name: 'Fabricator', blurb: 'Rises from the floor and casts Iron Men. Break it before it fills the hall.' },
  steam_trap: { name: 'Steam Trap', blurb: 'Pops out of the floor, builds pressure and floods the hall with thick steam. Smash it to vent it early.' },
};

/**
 * 铁人双拳砸地的画面（2026-11-30 Jacky：「最好就是给地面砸裂的那种感觉，然后有粒子特效，然后溅射而出，这样它把地给砸烂了」；
 * 画法 src/game/levels/slamCrack.ts，图由美术会话用 PixelLab 出）。
 * crackId：钢板上的裂纹，几帧从拳头往外裂开（只画缝、阴影、翘起来的边，缝之间透明，底下照样是这块钢板）；
 * glowId：同画布的发光层，缝里透出底下铁水的光（只用 molten 这四个颜色，从凉到热），画在光照图上面、暗处也亮。
 * 冷却：离拳头 hotR（美术像素）以内是铁水渗上来的那一滩（= 伤人的那一摊，FORGE_ENEMY_MOVES.iron.puddleR），一直热到 puddleSec；
 * 越往外的细缝越早开始凉（最外圈一砸完就开始），每 coolStepSec 秒降一档颜色，降到最凉那档以下就没了；按 frameDt 一张预先算好。
 * 铁水凉完以后裂纹留 scarSec 秒，再 scarFadeSec 秒从边上一格格淡掉（scarSteps 张）。
 * debris：崩出去的碎钢片、铆钉（debrisId 每帧一块），抛物线落地弹一下躺一会儿淡掉（规则和破土的碎块同一套，src/rules/burrow.ts）；
 * soot：其中 dustFrac 的是一小串黑灰。light：缝里铁水往四周打的橙光（跟着热度变暗）；fog：把这关的蒸汽雾掀开多猛（0~1）。
 * 图没到之前照旧画冲击环 + 一摊铁水椭圆。数是假设，没试玩
 */
export const SLAM_CRACK = {
  crackId: 'forge_px_slam_crack',
  glowId: 'forge_px_slam_crack_glow',
  debrisId: 'fx_px_metal_debris',
  molten: [0x7a1e08, 0xc8481a, 0xf08a2a, 0xffd27a] as readonly number[],
  coolStepSec: 0.35,
  frameDt: 0.15,
  scarSec: 4,
  scarFadeSec: 1.2,
  scarSteps: 5,
  erodeNoise: 0.45,
  debris: { n: 26, speed: [140, 460] as [number, number], up: [280, 680] as [number, number], from: 0.45, dustFrac: 0.3 },
  physics: { gravity: 1900, dustMaxFall: 480, bounce: 0.35, bounceMin: 150, slide: 0.4, rest: [1.2, 2.4] as [number, number], fadeSec: 0.5, max: 160 },
  soot: { colors: [0x2b2d34, 0x3c4150, 0x5a6170] as readonly number[], trail: [2, 4] as [number, number], gap: 2 },
  shadow: { from: 120, alpha: 0.35 },
  light: { radius: 220, intensity: 1.1 },
  fog: 0.8,
} as const;

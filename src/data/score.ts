import type { EndlessRules, ScoreRules } from '../rules/score';

/**
 * 分数（规则在 src/rules/score.ts）。2026-11-27 Jacky：「无尽模式中和正常模式中都加入分数，也就是玩家可以通过连杀以及的总数不断积累分数」。
 * kill：每种怪一只几分（大约按血量和难缠程度）；eliteMul：精英 × 几；boss：BOSS 一只；
 * comboAt / comboMul：连击够到这些门槛（和右上角连击框的档位一样）时每只再乘几；clear：普通模式打赢 BOSS 的通关奖励。数都是假设，没试玩
 */
export const SCORE: ScoreRules = {
  kill: {
    cog_rat: 10, goblin_wild: 15, rivet_goblin: 25, steel_bat: 15, iron_boar: 60, mortar_beetle: 80, hound: 12, dummy: 0, serpent_seg: 150, serpent: 5000,
    // 第二关锻造室的机器（原来漏了，打死都是 0 分）和 MK II 的部位（脚、驾驶舱；内核按整只 BOSS 算 boss）
    cog_roller: 10, welder: 25, hook_drone: 15, ram_cart: 60, boiler_bomb: 20, slag_mortar: 80, mk2_foot: 400, mk2_cockpit: 1000, mk2_body: 0,
  },
  eliteMul: 5,
  boss: 5000,
  comboAt: [25, 50, 100, 200, 500],
  comboMul: [1, 1.2, 1.5, 2, 2.5, 3],
  clear: 2000,
};

/**
 * 无尽模式（2026-11-27 Jacky：「游戏在完成一个地图之后可以进入无尽模式，无尽模式中人物可以一直升级，怪物也会源源不断地涌入，怪物会越来越多，
 * 所以玩家要凭借自己的游戏经验和操作来尽可能地达到更高的分数」）。从进无尽那一刻起每过一分钟：
 * 小怪生命 + hpPerMin（倍数）、每秒最多刷的只数 + ratePerMin（封顶 rateCap）、同屏上限 + alivePerMin（封顶 aliveCap，再多帧率扛不住）、
 * 精英间隔 − eliteFasterPerMin 秒（最短 eliteMinSec）。不出 BOSS，死了才结束。数是假设
 */
export const ENDLESS: EndlessRules = {
  hpPerMin: 0.15,
  ratePerMin: 2,
  rateCap: 44,
  alivePerMin: 25,
  aliveCap: 900,
  eliteEverySec: 45,
  eliteMinSec: 15,
  eliteFasterPerMin: 3,
};

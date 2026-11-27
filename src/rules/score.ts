/**
 * 分数（2026-11-27 Jacky：「无尽模式中和正常模式中都加入分数，也就是玩家可以通过连杀以及的总数不断积累分数」）。
 * 每杀一只：这种怪的分（SCORE.kill）× 精英倍数 × 连击倍数（连击越高乘得越多，按连击档位 comboTier）；BOSS 一只固定分；
 * 普通模式通关加 clear 分。数值在 src/data/score.ts。纯规则，不碰 Phaser。
 */
export interface ScoreRules {
  kill: Readonly<Record<string, number>>;
  /** 精英乘几倍 */
  eliteMul: number;
  boss: number;
  /** 连击门槛（从小到大）和每一档的倍数（下标 = 够到了第几道门槛，0 = 一道都没够到） */
  comboAt: readonly number[];
  comboMul: readonly number[];
  clear: number;
}

/** 连击 count 时的倍数 */
export function comboMultiplier(count: number, R: ScoreRules): number {
  let t = 0;
  for (const th of R.comboAt) if (count >= th) t++;
  return R.comboMul[Math.min(R.comboMul.length - 1, t)] ?? 1;
}

/** 杀一只给几分（取整） */
export function killPoints(kind: string, elite: boolean, combo: number, R: ScoreRules): number {
  const base = kind === 'boss' ? R.boss : R.kill[kind] ?? 0;
  return Math.round(base * (elite ? R.eliteMul : 1) * comboMultiplier(combo, R));
}

export class ScoreKeeper {
  total = 0;
  constructor(private readonly R: ScoreRules) {}

  /** 记一次击杀，返回这一下加了几分 */
  kill(kind: string, elite: boolean, combo: number): number {
    const p = killPoints(kind, elite, combo, this.R);
    this.total += p;
    return p;
  }

  /** 普通模式通关的奖励分 */
  clear(): number {
    this.total += this.R.clear;
    return this.R.clear;
  }
}

/**
 * 无尽模式过了 minutes 分钟（从进无尽那一刻算）后的难度（2026-11-27 Jacky：「怪物也会源源不断地涌入，怪物会越来越多」）：
 * 小怪生命倍数、每秒最多刷几只、同屏最多几只、精英几秒一只，都随时间涨，涨到各自的封顶为止
 */
export interface EndlessRules {
  hpPerMin: number;
  ratePerMin: number;
  rateCap: number;
  alivePerMin: number;
  aliveCap: number;
  eliteEverySec: number;
  eliteMinSec: number;
  eliteFasterPerMin: number;
}

export function endlessScale(minutes: number, baseRate: number, baseAlive: number, R: EndlessRules): { hpMul: number; maxRate: number; maxAlive: number; eliteEvery: number } {
  const m = Math.max(0, minutes);
  return {
    hpMul: 1 + R.hpPerMin * m,
    maxRate: Math.min(R.rateCap, baseRate + R.ratePerMin * m),
    maxAlive: Math.round(Math.min(R.aliveCap, baseAlive + R.alivePerMin * m)),
    eliteEvery: Math.max(R.eliteMinSec, R.eliteEverySec - R.eliteFasterPerMin * m),
  };
}

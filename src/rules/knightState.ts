/**
 * 骑士的动作状态（docs/设计/模块化改造方案.md 第 6 步）：原来「能不能挨打 / 换挡 / 出刀 / 放 BOSS 镜头」散在好几处，
 * 每处自己列一串 ended || dying || 导弹 || 连斩……；现在每个状态在这张表里自己说能做什么，几个状态同时成立时，
 * 一件事要所有成立的状态都允许才能做（和原来那一串 || 一样）。加一个新动作 = 表里加一行 + GameScene.knightIn 里认出它。
 */
export type KnightStateId = 'ended' | 'dying' | 'winning' | 'bossCam' | 'packDash' | 'packTakeover' | 'intro';

/**
 * hurt：挨打（接触伤害、子弹、爆炸）。input：换挡命令照常处理（长按升档、短按降档）。shift：长按真能升档（方向圈的蓄力抖动）。
 * hits：出刀这一块照常跑（排着的第二刀照样落）。swing：出新的一刀。bossCam：BOSS 出场镜头能开始
 */
export type KnightAction = 'hurt' | 'input' | 'shift' | 'hits' | 'swing' | 'bossCam';

export const KNIGHT_STATES: readonly KnightStateId[] = ['ended', 'dying', 'winning', 'bossCam', 'packDash', 'packTakeover', 'intro'];

/**
 * 一局结束 ended、倒下 dying：这两种时候出刀那一块本来就不跑（GameScene 不调），表里写 true 不影响。
 * 打赢了 winning（BOSS 倒了，等结算）：不挨打、不换挡，刀照砍。BOSS 出场镜头 bossCam：骑士停住，不挨打。
 * 背包的冲刺 packDash（锅炉：导弹冲刺）：无敌、不出刀、不能再升档、不放 BOSS 镜头。
 * 背包接管 packTakeover（锅炉：连锁斩击，它自己给无敌帧）：不出新的一刀、不能升档、不放 BOSS 镜头。开场 intro：什么都照常
 */
export const KNIGHT_RULES: Readonly<Record<KnightStateId, Readonly<Record<KnightAction, boolean>>>> = {
  ended: { hurt: false, input: false, shift: false, hits: true, swing: true, bossCam: false },
  dying: { hurt: false, input: false, shift: false, hits: true, swing: true, bossCam: false },
  winning: { hurt: false, input: false, shift: false, hits: true, swing: true, bossCam: true },
  bossCam: { hurt: false, input: true, shift: true, hits: true, swing: true, bossCam: true },
  packDash: { hurt: false, input: true, shift: false, hits: false, swing: false, bossCam: false },
  packTakeover: { hurt: true, input: true, shift: false, hits: true, swing: false, bossCam: false },
  intro: { hurt: true, input: true, shift: true, hits: true, swing: true, bossCam: true },
};

/** 现在能不能做这件事：in(状态) = 这个状态成立没有；成立的状态全都允许才行（一个都不成立 = 平常，什么都能做） */
export function knightCan(inState: (s: KnightStateId) => boolean, a: KnightAction): boolean {
  for (const s of KNIGHT_STATES) if (inState(s) && !KNIGHT_RULES[s][a]) return false;
  return true;
}

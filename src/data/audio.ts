// 音乐分层与音效编号。数值都是「假设」，等 Jacky 在试听台和游戏里听过再调。

interface Layer {
  /** 各分轨音量 */
  stems: { drums: number; bass: number; other: number };
  /** 低通截止频率 Hz */
  cutoff: number;
  /** 高架提升 dB（4 档起更亮） */
  brightDb: number;
}

export const MUSIC = {
  /** 下标 0 = 1 档 */
  layers: [
    { stems: { drums: 1, bass: 1, other: 0 }, cutoff: 1100, brightDb: 0 },
    { stems: { drums: 1, bass: 1, other: 0.8 }, cutoff: 4500, brightDb: 0 },
    { stems: { drums: 1, bass: 1, other: 1 }, cutoff: 20000, brightDb: 0 },
    { stems: { drums: 1.15, bass: 1, other: 1 }, cutoff: 20000, brightDb: 3 },
    { stems: { drums: 1.25, bass: 1.05, other: 1 }, cutoff: 20000, brightDb: 5 },
  ] as Layer[],
  /** 过热锁档：只剩鼓 */
  locked: { stems: { drums: 1, bass: 0, other: 0 }, cutoff: 20000, brightDb: 0 } as Layer,
  /** 热量从这里开始加失真（85%，与过热警报一致） */
  distortFrom: 0.85,
  distortWet: 0.35,
  distortionAmount: 12,
  /** 慢动作时额外压的低通 */
  slowmoCutoff: 700,
  /** 暂停 / 升级弹窗时 */
  duckCutoff: 500,
  /** 过渡时间常数 s */
  smoothing: 0.08,
};

/** 攻击方式 → 挥刀音效编号（音频规范 sfx_slash_1..4） */
export const SLASH_SFX: Record<string, string> = {
  slash: 'sfx_slash_1',
  sweep: 'sfx_slash_2',
  combo: 'sfx_slash_3',
  thrust: 'sfx_slash_4',
};

/** 旁白编号（英文广播式报数） */
export const VO = {
  combo: (n: number) => `vo_combo_${n}`,
  shiftUp: 'vo_shift_up',
  topGear: 'vo_top_gear',
  overheat: 'vo_overheat',
  cooling: 'vo_cooling',
  levelUp: 'vo_level_up',
  bossIncoming: 'vo_boss_incoming',
  victory: 'vo_victory',
  knightDown: 'vo_knight_down',
};

/** 旁白优先级：同一时间只放一句，高的打断低的，同级或更低的直接跳过 */
export const VO_PRIORITY = { low: 1, mid: 2, high: 3, final: 4 };

export const VO_RULES = {
  /** 「Shift Up!」至少隔这么久才再说一次（假设） */
  shiftUpCooldownSec: 8,
  /** 过热后隔多久说「Cooling Down…」（假设） */
  coolingDelaySec: 1.3,
};

/**
 * 引擎循环音随档位变化（假设）：音高 = rateBase × 2^(semitonesPerGear × (档位 − 1) / 12)，音量 = volumeBase + volumePerGear × (档位 − 1)。
 * 2026-11-24「打击感」：原来是等差（0.80 / 0.95 / 1.10 / 1.25 / 1.40），换成半音是 +3.0 / +2.5 / +2.2 / +2.0，越高档越听不出差别；
 * 改成每档同样的半音数（调研 04 号笔记 G 项；Forza 的音频负责人：开手动挡的玩家靠引擎声判断换挡）。1 档、5 档和原来差不多
 */
export const ENGINE = {
  rateBase: 0.8,
  semitonesPerGear: 2.5,
  volumeBase: 0.7,
  volumePerGear: 0.12,
  /** 过热锁档时引擎声压低 */
  lockedRate: 0.6,
  lockedVolume: 0.5,
  /** 按住 Shift 蓄力时引擎往上拉转速（2026-11-24：没有档位格了，蓄力靠火焰和声音听出来） */
  holdRateBoost: 0.18,
};

/**
 * 音效出口的限流（2026-11-24「打击感」，调研 04 号笔记 D 项，照虚幻引擎「声音并发」的四个旋钮）：
 * 同一编号最多 perId 个、总共最多 total 个，满了顶掉最老的那个（原来是丢掉新的）；同一编号两次之间至少隔 retriggerMs 毫秒；
 * 音效出口接一个压缩器，一大堆声音同时响时不爆音。数是假设
 */
/**
 * 这些音效不加随机音高（音频会话 2026-11-25 第八批：有调的铜管、对过音高的连击 / 回血、要正好 2.5 秒的蓄力、子弹时间进出）
 */
export const SFX_EXACT: ReadonlySet<string> = new Set(['sfx_stage_clear', 'sfx_combo_tier', 'sfx_heal_tick', 'sfx_zero_charge', 'sfx_bullet_time_in', 'sfx_bullet_time_out', 'sfx_score_new', 'sfx_impact_low']);

export const SFX_LIMIT = {
  perId: 6,
  total: 24,
  retriggerMs: 40,
  compressor: { threshold: -14, knee: 8, ratio: 4, attack: 0.003, release: 0.15 },
};

/** 换曲和结算时的淡出时间 s */
export const MUSIC_FADE = { toBoss: 0.4, end: 0.3 };

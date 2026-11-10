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
  topGear: 'vo_top_gear',
  overheat: 'vo_overheat',
  cooling: 'vo_cooling',
  levelUp: 'vo_level_up',
  bossIncoming: 'vo_boss_incoming',
  victory: 'vo_victory',
  knightDown: 'vo_knight_down',
};

// 屏幕 UI（2026-11-24 按地牢目标画面 A 减）。Jacky：「尽可能减少 ui，只显示必要的 ui，
// 如换挡和过热这种可以在视觉效果上显示的就尽可能在角色身上显示」；完全去掉美漫风格。
// A 里只有：脚下细血条、顶上细能量条、小计时（随 A 一起选的，Jacky 没单独对 UI 表态）。

// 文字一律用像素字体（src/game/pixelFont.ts，完美像素 2026-11-24），不用系统字体。

export const UI = {
  /** 强调色（选中项、标题）：骑士装甲的暖金，代替原来的漫画黄 */
  accent: 0xe8a93a,
  text: 0xe6e1d8,
  dim: 0x9aa3ae,
  track: 0x0e0c12,
  /** 顶上能量条：从左上角起，占屏宽的比例 */
  energy: { x: 18, y: 14, widthFrac: 0.45, height: 6 },
  timer: { y: 18 },
  /**
   * BOSS 血条：屏幕底部正中，名字在条的正上方（2026-11-24 调研：原来在顶上，BOSS 名和计时器上下咬在一起；
   * 看的 8 款 BOSS 条里一半放底部，写了名字的都在条的正上方或正下方）。bottom = 条离屏幕底边多远。
   */
  boss: { bottom: 40, width: 520, height: 8, labelGap: 12 },
  /**
   * 升级三选一弹出后先锁这么多秒再收输入，而且不默认选中任何一张（2026-11-24 实测：弹出 0 帧就能按确认，连按空格时卡片只露 1 帧）。
   * 时长是假设。
   */
  cardLockSec: 0.4,
  /** 脚下血条（世界坐标，跟着骑士）：宽、高、离脚底多远；低于 low 变红 */
  hpBar: { width: 48, height: 4, below: 18, color: 0x6fd85a, lowColor: 0xff4a1c, low: 0.3 },
  // 开局底部那行操作提示（HOLD SHIFT: GEAR UP · TAP SHIFT: GEAR DOWN）2026-11-24 Jacky：「操作提示不保留」，已删。
  /**
   * 屏幕中间的大字播报（TOP GEAR!、OVERHEAT!、连击数、BOSS INCOMING! 等）。
   * 2026-11-24 跟着 A 关掉：换挡、过热改由骑士身上的火焰 / 背包光 / 蒸汽表现，连击和 BOSS 有旁白和音效。
   */
  announcements: false,
} as const;

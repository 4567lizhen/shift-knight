// 屏幕 UI（2026-11-24 按地牢目标画面 A 减）。Jacky：「尽可能减少 ui，只显示必要的 ui，
// 如换挡和过热这种可以在视觉效果上显示的就尽可能在角色身上显示」；完全去掉美漫风格。
// A 里只有：脚下细血条、顶上细能量条、小计时（随 A 一起选的，Jacky 没单独对 UI 表态）。

/** 不用美漫粗体和粗描边 */
export const UI_FONT = 'Trebuchet MS, Segoe UI, Arial, sans-serif';

export const UI = {
  /** 强调色（选中项、标题）：骑士装甲的暖金，代替原来的漫画黄 */
  accent: 0xe8a93a,
  text: 0xe6e1d8,
  dim: 0x9aa3ae,
  track: 0x0e0c12,
  /** 描边粗细 = 字号 × 这个比例（细描边，只为在亮处也看得清） */
  strokeFrac: 0.08,
  /** 顶上能量条：从左上角起，占屏宽的比例 */
  energy: { x: 18, y: 14, widthFrac: 0.45, height: 6 },
  timer: { y: 17, size: 20 },
  boss: { y: 44, width: 520, height: 8, labelSize: 13 },
  /** 脚下血条（世界坐标，跟着骑士）：宽、高、离脚底多远；低于 low 变红 */
  hpBar: { width: 48, height: 4, below: 18, color: 0x6fd85a, lowColor: 0xff4a1c, low: 0.3 },
  /** 开局的操作提示：第一次升档或过了这么多秒就淡出 */
  controlsHint: { text: 'HOLD SHIFT: GEAR UP   ·   TAP SHIFT: GEAR DOWN', size: 16, y: 0.86, maxSec: 10 },
  /**
   * 屏幕中间的大字播报（TOP GEAR!、OVERHEAT!、连击数、BOSS INCOMING! 等）。
   * 2026-11-24 跟着 A 关掉：换挡、过热改由骑士身上的火焰 / 背包光 / 蒸汽表现，连击和 BOSS 有旁白和音效。
   */
  announcements: false,
} as const;

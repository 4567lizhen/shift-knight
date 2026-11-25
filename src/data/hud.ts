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
  /**
   * 左下角的「档位 + 热量」表（2026-11-25 Jacky：「做一个热力条和档位的 UI……放在屏幕的左下角，并且把这个热力值和档位融合起来，
   * 也是要像素画风，要直观炫酷，而且有创意」）。这条是他明确要的，所以不受上面「尽可能减少 ui」那句管。
   * 规则在 src/rules/gauge.ts，画在 src/game/shiftGauge.ts。
   * 样子：左边一只圆表，一圈 16 颗分段灯是热量（琥珀 → 橙 → 红，红区 = 快过热），表心的大数字是档位；
   * 右边一排直线排开的 5 个档位格子，一格比一格高：几档亮几格，按住 Shift 时下一格从下往上涨；没解锁的档位封死；
   * 过热时格子全灭、一条横杠扣住、数字锁死。
   * 第一版右边是汽车的 H 型换挡槽，当天被否——Jacky：「档位做的不直接。我想要的是那种，就是一条直线代表你的档位，
   * 或者说是一个单纯的数字代表档位，就不要用这种车的这种档位……一点也不直观。而且现在就很少人会开手动挡了」。
   * 有美术的整套图（编号以 id 开头）就用图、坐标从 manifest 读；没有就按 fallback 用代码画占位的。单位：美术像素。数都是假设
   */
  gauge: {
    id: 'hud_px_gauge',
    /** 离屏幕左边、下边多远 */
    margin: 6,
    segments: 16,
    /** 一共几个档位格子 */
    gears: 5,
    /** 快过热时亮着的灯每秒闪几次；锁档时数字每秒闪几次 */
    warnBlinkHz: 6,
    lockBlinkHz: 3,
    /** 换挡后数字停在「两档之间」多久（秒） */
    rollSec: 0.07,
    /** 按住 Shift 蓄力时，下一格里往上涨的那块的颜色 */
    chargeColor: 0xffeaa4,
    /** 卡扣的声音：没有就不响 */
    sfxLock: 'sfx_gauge_lock',
    sfxUnlock: 'sfx_gauge_unlock',
    fallback: {
      w: 88,
      h: 48,
      /** 圆表：圆心、灯所在的半径；灯从 startDeg 顺时针排到 endDeg（0° 朝右，屏幕 y 朝下） */
      dial: { cx: 24, cy: 24, r: 19, startDeg: 135, endDeg: 405 },
      /** 前 10 颗琥珀、11–13 橙、之后红 */
      zones: [10, 13] as [number, number],
      /** 5 个档位格子里能亮的那块：[左, 上, 宽, 高]。一格比一格高，底边都在 y = 39 */
      bars: [[51, 29, 5, 10], [58, 25, 5, 14], [65, 21, 5, 18], [72, 17, 5, 22], [79, 13, 5, 26]] as [number, number, number, number][],
      /** 过热时那条横杠的 y */
      lockY: 30,
      colors: {
        plate: 0x1c1712, rim: 0x7a5626, groove: 0x080605, off: 0x3a2e22, seg: [0xf4b446, 0xf8882c, 0xee4c1e] as number[],
        digit: 0xffeaa4, gear: [0xf4b446, 0xf6a238, 0xf8882c, 0xf66a28, 0xee4c1e] as number[], sealed: 0x5a4630, lock: 0xc8341c,
      },
    },
  },
  /** 脚下血条（世界坐标，跟着骑士）：宽、高、离脚底多远；低于 low 变红 */
  hpBar: { width: 48, height: 4, below: 18, color: 0x6fd85a, lowColor: 0xff4a1c, low: 0.3 },
  // 开局底部那行操作提示（HOLD SHIFT: GEAR UP · TAP SHIFT: GEAR DOWN）2026-11-24 Jacky：「操作提示不保留」，已删。
  /**
   * 屏幕中间的大字播报（TOP GEAR!、OVERHEAT!、连击数、BOSS INCOMING! 等）。
   * 2026-11-24 跟着 A 关掉：换挡、过热改由骑士身上的火焰 / 背包光 / 蒸汽表现，连击和 BOSS 有旁白和音效。
   */
  announcements: false,
} as const;

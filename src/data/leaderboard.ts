/**
 * 线上排行榜（2026-11-27 Jacky：「玩家可以主动选择参加这种排行的形式，然后将自己的成绩发送到排行榜上」）。
 * 后端是 server/leaderboard（Cloudflare Worker + D1，部署步骤见那里的 README.md）。
 * url：Worker 的地址（不带末尾斜杠），空 = 还没上线，结算界面不显示排行榜那一格。调试：网址加 ?lb=http://localhost:8787（node server/leaderboard/dev.ts）。
 * 地址不是钥匙，可以写在这里；任何钥匙都不进仓库。
 */
export const LEADERBOARD = {
  /** 2026-11-28 部署在 Jacky 自己的 Cloudflare 账号上（Worker + D1 shift-knight-scores） */
  url: 'https://shift-knight-leaderboard.4567lizhen.workers.dev',
  /** 网址带这些调试参数（无敌、跳时间、刷怪、解锁 5 档、跳到 BOSS……）开的局不往线上交分（不然测试分数混进真榜）；?lb= 指定了地址的照常交 */
  debugParams: ['god', 't', 'stress', 'gear5', 'seed', 'boss', 'view', 'play', 'map', 'tutorial', 'level', 'endless', 'mute', 'debug', 'dirs4', 'shot', 'bossonly'] as readonly string[],
  timeoutMs: 8000,
  /** 游戏里的榜单一次读前几名（服务器最多给 50） */
  viewLimit: 50,
};

/**
 * 游戏里的排行榜页面（src/game/leaderboardPage.ts；2026-11-29 Jacky：「游戏内 leaderboard，不需要跳转到其他网站，
 * 可以直接在主菜单和结算界面进入的游戏内专属 leaderboard」）。用关卡选择那一套现成的图拼，没出新图。位置都是美术像素：
 * sheetY = 钢板顶边离屏幕顶多远；titleDy、back = 标题牌、返回键相对钢板左上角；下面几个 Y 相对钢板上「能放东西的那一块」的顶边。
 * cols：每一列的位置（名次、名字靠左对齐；分数、时间、击杀靠右对齐，写的是右边）。数是假设
 */
export const BOARD_PAGE = {
  sheetId: 'ui_lvl_sheet',
  titleId: 'ui_lvl_title',
  backId: 'ui_lvl_back',
  buttonId: 'ui_menu_button',
  dim: 0.82,
  sheetY: 44,
  titleDy: -22,
  back: [6, -24] as [number, number],
  /** 最多列几关的按钮（一排放得下三个 + 一个模式切换） */
  maxLevels: 3,
  tabsY: 2,
  tabGap: 4,
  headY: 40,
  rowsY: 48,
  rowH: 17,
  rows: 10,
  cols: { rank: 8, name: 52, score: 290, time: 360, kills: 440 },
  /** 滚轮一格翻几行；滚动条那一条多宽 */
  wheelRows: 3,
  scrollW: 8,
  headColor: 0x8a7a68,
  textColor: 0xe6e1d8,
  dimColor: 0xa89c8c,
  /** 前三名：金、银、铜 */
  rankColors: [0xffd25a, 0xd8dce6, 0xd08a4a] as readonly number[],
  stripeAlpha: 0.22,
  mineAlpha: 0.16,
} as const;

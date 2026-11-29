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
};

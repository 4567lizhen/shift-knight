/**
 * 线上排行榜（2026-11-27 Jacky：「玩家可以主动选择参加这种排行的形式，然后将自己的成绩发送到排行榜上」）。
 * 后端是 server/leaderboard（Cloudflare Worker + D1，部署步骤见那里的 README.md）。
 * url：Worker 的地址（不带末尾斜杠），空 = 还没上线，结算界面不显示排行榜那一格。调试：网址加 ?lb=http://localhost:8787（node server/leaderboard/dev.ts）。
 * 地址不是钥匙，可以写在这里；任何钥匙都不进仓库。
 */
export const LEADERBOARD = {
  url: '',
  timeoutMs: 8000,
};

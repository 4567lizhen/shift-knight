# Shift Knight 排行榜（Cloudflare Worker + D1）

玩家在结算界面自愿把分数交上来（每关、普通 / 无尽分开排），Worker 首页是网页版排行榜。

- `src/logic.ts`：全部规则。包括：
  - 校验：名字、关卡、模式、数值范围；
  - 防明显作弊：分数不能超过「每只都是最贵的怪 + BOSS + 通关」，每秒杀怪数有上限；
  - 同一 IP 每分钟最多交 5 次（IP 只存加盐哈希）；
  - 排名和接口。
- `src/index.ts`：把规则接到 D1。
- `src/page.ts`：网页版排行榜。
- `schema.sql`：建表。
- `dev.ts`：本地测试服务器（内存存储）。
- 单元测试：`tests/leaderboard.test.ts`（`npm test` 一起跑）。

**仓库里没有任何钥匙。** 游戏只知道接口地址（`src/data/leaderboard.ts` 的 `url`）。

## 本地试

```
node server/leaderboard/dev.ts
```

然后打开游戏，网址加 `?lb=http://localhost:8787`。打一局，在结算界面右下填名字、点 SUBMIT。`http://localhost:8787/` 是网页版排行榜。

## 现在的线上地址

2026-11-28 已部署在 Jacky 的 Cloudflare 账号上：https://shift-knight-leaderboard.4567lizhen.workers.dev （D1 数据库 `shift-knight-scores`，盐 `SALT` 已设）。
游戏里的地址在 `src/data/leaderboard.ts`。网址带调试参数（`?god`、`?level=`、`?mute` 等，见 `LEADERBOARD.debugParams`）开的局不往线上交分，免得测试分数混进真榜；要测就加 `?lb=地址` 明着指定。

真实的 `database_id` 写在 `server/leaderboard/wrangler.local.toml`（已加进 .gitignore，只在本机）；仓库里的 `wrangler.toml` 留着占位符。重新部署：

```
npx wrangler deploy --config server/leaderboard/wrangler.local.toml
```

## 从头上线（换账号时照这个做）

1. `npx wrangler login`：浏览器里登录 Cloudflare。登录状态存在本机，不进仓库。
2. `npx wrangler d1 create shift-knight-scores`：把 `wrangler.toml` 复制成 `wrangler.local.toml`（不进仓库），把打印出来的 `database_id` 填进这份本地配置。下面几步都加 `--config server/leaderboard/wrangler.local.toml`。
3. `npx wrangler d1 execute shift-knight-scores --remote --file=server/leaderboard/schema.sql`：建表。
4. 可选：`npx wrangler secret put SALT`，随便输一串，当 IP 哈希的盐。
5. `npx wrangler deploy --config server/leaderboard/wrangler.toml`：上线后会给一个 `https://shift-knight-leaderboard.<你的子域>.workers.dev` 地址。
6. 把这个地址填进 `src/data/leaderboard.ts` 的 `url`，重新打包游戏。

想挂在个人网站上，有两种做法：
- 网站页面里放一个链接，指向这个 Worker 的首页；
- 或者在 Cloudflare 里给 Worker 绑一个子域，比如 `scores.你的域名`。

## 已知限制

分数是游戏在玩家浏览器里算的，懂技术的人能伪造请求。这里只挡明显不合理的分数（见 `plausible()`），比赛用够了。真要防作弊，得把整局回放交上来在服务器上重算，这里没做。

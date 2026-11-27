/**
 * 本地测试服务器（不连 Cloudflare，分数存在内存里，关了就没了）：
 *   node server/leaderboard/dev.ts            → http://localhost:8787
 * 游戏网址加 ?lb=http://localhost:8787 就会往这里交分数（src/game/leaderboard.ts）。
 * Node 24 直接跑 TypeScript（只用可擦除的类型写法）。
 */
import { createServer } from 'node:http';
import { MemoryStore, handle } from './src/logic.ts';
import { PAGE } from './src/page.ts';

const store = new MemoryStore();
const port = Number(process.env.PORT ?? 8787);

createServer(async (req, res) => {
  const chunks: Buffer[] = [];
  for await (const c of req) chunks.push(c as Buffer);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;
  const request = new Request(`http://localhost:${port}${req.url}`, {
    method: req.method,
    headers: req.headers as Record<string, string>,
    body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body,
  });
  const r = await handle(request, store, { page: PAGE, salt: 'dev', ip: () => req.socket.remoteAddress ?? 'local' });
  res.writeHead(r.status, Object.fromEntries(r.headers));
  res.end(Buffer.from(await r.arrayBuffer()));
}).listen(port, () => console.log(`leaderboard dev server on http://localhost:${port}`));

// 回放对照（src/game/replay.ts）：开发服务器收页面 POST 来的回放结果，存成 tests/replays/out/<名字>.json。
// vite.config.ts 里用（只在 npm run dev 时挂上）。写成 .mjs 是因为项目没装 Node 的类型，类型在 replaySave.d.mts
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

export function replaySave() {
  return {
    name: 'replay-save',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/__replay/save', (req, res) => {
        const name = new URL(req.url ?? '', 'http://x').searchParams.get('name') ?? '';
        if (req.method !== 'POST' || !/^[a-z0-9_]+$/.test(name)) {
          res.statusCode = 400;
          res.end('bad request');
          return;
        }
        let body = '';
        req.on('data', (c) => (body += c));
        req.on('end', () => {
          const dir = join(process.cwd(), 'tests', 'replays', 'out');
          mkdirSync(dir, { recursive: true });
          writeFileSync(join(dir, `${name}.json`), body);
          res.end('ok');
        });
      });
    },
  };
}

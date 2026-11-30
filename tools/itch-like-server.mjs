// 照 itch 网页游戏服务器的样子开打包版：每个文件都压缩着发（content-encoding: gzip），而且限速。
// 用来看加载画面在 itch 上的样子（2026-11-30：itch 压缩着发 24 MB 的声音包，浏览器不知道总量，进度条卡住；本地 vite preview 不压缩，看不出来）。
//   node tools/itch-like-server.mjs [目录=builds/release/dist] [端口=4176] [每个文件每秒多少 MB=3]
import { createServer } from 'node:http';
import { readFileSync, statSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';
import { gzipSync } from 'node:zlib';

const root = process.argv[2] ?? 'builds/release/dist';
const port = Number(process.argv[3] ?? 4176);
const rate = Number(process.argv[4] ?? 3) * 1e6;
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.webp': 'image/webp', '.ttf': 'font/ttf', '.css': 'text/css', '.bin': 'application/octet-stream' };
const cache = new Map();

createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const file = normalize(join(root, path === '/' ? 'index.html' : path));
  if (!file.startsWith(normalize(root))) return res.writeHead(403).end();
  try {
    if (!statSync(file).isFile()) throw new Error();
  } catch {
    return res.writeHead(404).end();
  }
  let body = cache.get(file);
  if (!body) cache.set(file, (body = gzipSync(readFileSync(file))));
  res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream', 'content-encoding': 'gzip', 'content-length': body.length, 'cache-control': 'no-store' });
  // 每 50 毫秒发一块，按限速算块多大
  const chunk = Math.max(1, Math.round(rate / 20));
  let at = 0;
  const send = () => {
    if (at >= body.length) return res.end();
    res.write(body.subarray(at, at + chunk));
    at += chunk;
    setTimeout(send, 50);
  };
  send();
}).listen(port, () => console.log(`itch-like server: ${root} on http://localhost:${port} (gzip, ${rate / 1e6} MB/s per file)`));

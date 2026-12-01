// 网页包：把要加载的声音按格式各合成一个大文件，删掉单个的声音文件（itch 网页游戏解压后最多 1000 个文件）。
// npm run pack 里自动跑：先 vite build 出 dist/，再
//   npx esbuild tools/packAudio.ts --bundle --platform=node --outfile=builds/.packAudio.cjs && node builds/.packAudio.cjs dist
// 规则见 src/rules/audioFiles.ts。
import { existsSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { PACK_FORMATS, PACK_INDEX, audioLoads, pickFile, type AudioDef, type AudioPack } from '../src/rules/audioFiles';

const dist = process.argv[2] ?? 'dist';
const assets = join(dist, 'assets');
const manifest = JSON.parse(readFileSync(join(assets, 'manifest.audio.json'), 'utf-8')) as { assets: AudioDef[] };
const loads = manifest.assets.flatMap((a) => audioLoads(a));

const index: AudioPack = { version: 1, packs: {} };
const keep = new Set<string>([PACK_INDEX]);
let missing = 0;
for (const fmt of PACK_FORMATS) {
  const files = [...new Set(loads.map((l) => pickFile(l.files, fmt)))].sort();
  const parts: Buffer[] = [];
  const entries: Record<string, [number, number]> = {};
  let at = 0;
  for (const f of files) {
    const p = join(assets, f);
    if (!existsSync(p)) {
      console.warn(`[packAudio] 缺文件：${f}`);
      missing++;
      continue;
    }
    const b = readFileSync(p);
    entries[f] = [at, b.length];
    parts.push(b);
    at += b.length;
  }
  const packFile = `audio/pack.${fmt}.bin`;
  writeFileSync(join(assets, packFile), Buffer.concat(parts));
  index.packs[fmt] = { file: packFile, entries };
  keep.add(packFile);
  console.log(`[packAudio] ${fmt}：${Object.keys(entries).length} 个文件，${(at / 1e6).toFixed(1)} MB → ${packFile}`);
}
writeFileSync(join(assets, PACK_INDEX), JSON.stringify(index));

// 删掉 audio/ 下除了包和目录以外的所有文件（单个声音、没人加载的整曲），空文件夹也删
let removed = 0;
const sweep = (dir: string, rel: string): void => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    const r = rel ? `${rel}/${name}` : name;
    if (statSync(p).isDirectory()) {
      sweep(p, r);
      if (readdirSync(p).length === 0) rmSync(p, { recursive: true });
    } else if (!keep.has(r)) {
      rmSync(p);
      removed++;
    }
  }
};
sweep(join(assets, 'audio'), 'audio');
console.log(`[packAudio] 删掉单个声音文件 ${removed} 个`);

// 比赛版用不到的美术：第三关（塔顶）锁着，它的图只登记、代码里没有地方用（2026-11-30 合进 MK II 的特效图以后整包 1008 个文件，
// 超过 itch 的 1000 个上限）。只从打包产物里去掉——图和登记从 dist 删、仓库里不动，开发服务器照旧加载，做第三关时照常用。
// 以 / 结尾的是整个文件夹；不是的按文件名开头删（同一个文件夹里，连 normal/ 里同名开头的法线图一起删）。
// 2026-11-30 加了骑士出刀的 48 张（精灵表 + 法线图）以后整包 1041 个：旧骑士那几套（滑行循环 skate、前探 sprint、冲刺 dash、
// 换挡过渡 shift_up1 / up2 / down、旧挥刀 slash）只在网址带 ?oldknight 时用（对比用），代码里用之前都查了图在不在，比赛版不打包。
// glide / run 不能去：代码按它们认骑士有没有八个朝向
const PACK_SKIP_ART = [
  'art/spire/',
  ...['skate', 'sprint', 'dash', 'shift_up1', 'shift_up2', 'shift_down', 'slash'].map((k) => `art/characters/px/knight_px_${k}_`),
];
{
  const manPath = join(assets, 'manifest.art.json');
  const man = JSON.parse(readFileSync(manPath, 'utf-8')) as { assets: { id: string; path?: string }[] };
  const before = man.assets.length;
  const drop = man.assets.filter((a) => a.path && PACK_SKIP_ART.some((pre) => a.path!.startsWith(pre)));
  man.assets = man.assets.filter((a) => !drop.includes(a));
  let gone = 0;
  for (const pre of PACK_SKIP_ART) {
    if (pre.endsWith('/')) {
      const dir = join(assets, pre);
      if (existsSync(dir)) rmSync(dir, { recursive: true });
      continue;
    }
    const cut = pre.lastIndexOf('/');
    const name = pre.slice(cut + 1);
    for (const sub of [pre.slice(0, cut), `${pre.slice(0, cut)}/normal`]) {
      const dir = join(assets, sub);
      if (!existsSync(dir)) continue;
      for (const f of readdirSync(dir)) {
        if (f.startsWith(name)) {
          rmSync(join(dir, f));
          gone++;
        }
      }
    }
  }
  console.log(`[packAudio] 按文件名去掉 ${gone} 个文件`);
  writeFileSync(manPath, JSON.stringify(man));
  console.log(`[packAudio] 比赛版不打包的美术：${PACK_SKIP_ART.join(', ')}（登记 ${before} → ${man.assets.length} 条）`);
}

// 每个文件多大（开机加载画面按字节显示下载进度，src/game/loadingScreen.ts）：键 = 'assets/…'，和游戏里排队下载的地址一样
const sizes: Record<string, number> = {};
const measure = (dir: string, rel: string): void => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    const r = `${rel}/${name}`;
    if (statSync(p).isDirectory()) measure(p, r);
    else sizes[r] = statSync(p).size;
  }
};
measure(assets, 'assets');
writeFileSync(join(assets, 'sizes.json'), JSON.stringify({ files: sizes }));
console.log(`[packAudio] sizes.json：${Object.keys(sizes).length} 个文件，${(Object.values(sizes).reduce((a, b) => a + b, 0) / 1e6).toFixed(1)} MB`);
if (missing > 0) process.exit(1);

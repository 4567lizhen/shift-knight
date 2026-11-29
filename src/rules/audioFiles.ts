/**
 * 声音按什么键、从哪几个文件加载（游戏开机加载和打网页包共用一套，免得两边对不上）。
 *
 * 网页包（2026-11-29）：itch 的网页游戏解压后最多 1000 个文件，声音每个都存了 ogg 和 m4a 两份，光声音就有近 500 个文件，
 * 整包 1298 个传不上去。打包时（tools/packAudio.ts）把要加载的声音按格式各合成一个大文件（pack.ogg.bin / pack.m4a.bin）
 * 加一份目录（pack.json），删掉单个的声音文件；游戏开机时只下载浏览器能放的那一种，在浏览器里切开、做成 blob: 地址交给 Phaser。
 * 开发服务器没有这个包，照旧一个个加载。
 */

export interface AudioDef {
  id: string;
  files?: string[];
  variants?: string[];
  /** 分轨：名字 → 不带后缀的路径 */
  stems?: Record<string, string>;
}

export interface AudioLoad {
  /** Phaser 里的音频键 */
  key: string;
  /** 候选文件（相对 assets/），浏览器挑能放的第一个 */
  files: string[];
  /** 是分轨（不算这条声音自己的键） */
  stem: boolean;
}

const EXT = /\.(ogg|m4a|mp3|wav)$/i;
const withExt = (p: string): string[] => (EXT.test(p) ? [p] : [`${p}.ogg`, `${p}.m4a`]);

/**
 * 这条声音要加载哪些：有分轨的曲子只加载分轨（整曲 = 各分轨之和，不重复下载），有多个变体的每个变体一个键（id#0、id#1……）
 */
export function audioLoads(a: AudioDef): AudioLoad[] {
  const out: AudioLoad[] = [];
  const hasStems = Object.keys(a.stems ?? {}).length > 0;
  const sources = hasStems ? [] : a.variants ?? (a.files ? [a.files[0].replace(EXT, '')] : []);
  sources.forEach((p, i) => {
    const key = sources.length > 1 ? `${a.id}#${i}` : a.id;
    const files = a.files && sources.length === 1 ? [...a.files] : withExt(p);
    out.push({ key, files, stem: false });
  });
  for (const [name, p] of Object.entries(a.stems ?? {})) out.push({ key: `${a.id}:${name}`, files: withExt(p), stem: true });
  return out;
}

/** 文件后缀（小写，不带点） */
export function extOf(f: string): string {
  return (/\.([a-z0-9]+)$/i.exec(f)?.[1] ?? '').toLowerCase();
}

/** 打成哪几种格式的包（浏览器挑能放的那一种下载） */
export const PACK_FORMATS = ['ogg', 'm4a'] as const;

/** 包的目录（相对 assets/） */
export const PACK_INDEX = 'audio/pack.json';

export interface AudioPack {
  version: 1;
  /** 格式 → 包文件（相对 assets/）和里面每个文件的 [起点, 长度]（字节） */
  packs: Record<string, { file: string; entries: Record<string, [number, number]> }>;
}

/** 这一种格式的包里放这条声音的哪个文件：有这个格式的就用它，没有（只存了一种格式的）就用第一个 */
export function pickFile(files: readonly string[], format: string): string {
  return files.find((f) => extOf(f) === format) ?? files[0];
}

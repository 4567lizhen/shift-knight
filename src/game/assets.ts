import Phaser from 'phaser';
import { KNIGHT_DIRS, KNIGHT_TRY } from '../data/sprites';
import { NORMAL_MAP_DIR, NORMAL_MAPS } from '../data/normalMaps';
import { PLACEHOLDERS, COLORS, type PlaceholderSpec } from '../data/placeholders';
import { PACK_FORMATS, PACK_INDEX, audioLoads, pickFile, type AudioPack } from '../rules/audioFiles';

export interface ArtEntry {
  id: string;
  type: 'image' | 'spritesheet' | 'atlas';
  path: string;
  frameWidth?: number;
  frameHeight?: number;
  frames?: number;
  fps?: number;
  displayHeight?: number;
  origin?: [number, number];
  /** 原生像素画：放大时用最近邻，不做平滑。只影响这一张，别的素材照常平滑 */
  pixelArt?: boolean;
  /** 精灵条动画是否循环；开炮、召唤这类只播一遍的写 false */
  loop?: boolean;
  /**
   * 会发光的场景道具：x、y 是离锚点的美术像素，color 如 "#FFB46A"，intensity 亮度（不写 = 1）。
   * radius：能打碎的物件（箱子、油桶）按屏幕像素用；地牢场景套件（dungeon_px_*，2026-11-29 美术会话交接写的「美术像素」）按美术像素用
   */
  light?: { x: number; y: number; radius: number; color: string; intensity?: number };
  /** 平贴在地上的（炉栅、蒸汽口、月光斑……）：不按脚底排前后 */
  flat?: boolean;
  /**
   * 每帧停几拍（长度 = 帧数，1 拍 = 1 / fps 秒）。不写就是每帧 1 拍。
   * 给节奏不均匀的循环用：比如滑轮「蹬一下、滑一段」，蹬的那帧 1 拍、滑的那帧 3 拍（调研：匀速播放显得机械）
   */
  hold?: number[];
  /**
   * 前 loopFrom 帧是进入这个动作的过渡（只播一遍，动画编号 <id>:intro），之后从第 loopFrom 帧循环到最后（<id>:loop）。
   * 比如甩尾：第 0 帧是「起甩」，第 1 帧起才是循环
   */
  loopFrom?: number;
  /** 骑士背包核心的中心（美术像素，相对帧左上角）；null = 这个朝向被身体挡住，不画 */
  core?: [number, number] | null;
  /**
   * 左下角档位表（hud_px_gauge）各零件摆在哪：美术像素，相对底图的左上角。
   * cog 表后面的齿轮、arc 热量灯、digit 档位数字、gears 档位小灯的叠加图、lock 卡扣、steam 蒸汽、glow 外框烧红的叠加图 = 各自图片的左上角；
   * bars = 5 颗档位小灯里能亮的那块 [左, 上, 宽, 高]（代码按它画蓄力时往上涨的填充）；vent = 火从哪里往上窜（火的底边中点）
   */
  cog?: [number, number];
  arc?: [number, number];
  digit?: [number, number];
  gears?: [number, number];
  bars?: [number, number, number, number][];
  vent?: [number, number];
  lock?: [number, number];
  steam?: [number, number];
  glow?: [number, number];
  /** 档位表的剑变枪那层、挥剑亮光、开枪火光：各自图片的左上角（美术像素，相对底图左上角，可以是负数） */
  blade?: [number, number];
  glint?: [number, number];
  muzzle?: [number, number];
  /** 敌人死亡图：第几帧算「砸到地上」（放倒地声）。不写就是倒数第二帧 */
  land?: number;
  /** 物件真正着地那一圈：[中心 x, 中心 y, 半宽, 半高]（美术像素，相对本图左上；美术量的）。接地影子按它画 */
  ground?: [number, number, number, number];
  /**
   * 某一关自己的物件替的是第一关哪一件（比如第二关的小推车替木箱）：能不能打碎、挨几下、掉几个零件、炸不炸、碎的声音都照那一件
   * （BREAKABLES 里没有自己这条时）
   */
  replaces?: string;
  /** 摆在哪（美术像素，左上角），主菜单分层背景用 */
  pos?: [number, number];
  /** 烟囱口（美术像素），主菜单分层背景用 */
  chimneys?: [number, number][];
  status?: string;
  /** 齿轮的咬合点（美术像素，相对锚点） */
  sparks?: { x: number; y: number }[];
  /** 漏液点（美术像素，相对锚点）：天花板水管从这里滴液 */
  drips?: { x: number; y: number }[];
  /** 排水沟套件：第 i 帧连的方向（N=1、E=2、S=4、W=8 相加） */
  connections?: number[];
  /** 齿轮床：大齿轮、中齿轮轴心相对锚点的位置（美术像素） */
  bigGear?: { x: number; y: number };
  midGear?: { x: number; y: number };
}

export interface AudioEntry {
  id: string;
  type: 'music' | 'sfx' | 'voice';
  files?: string[];
  variants?: string[];
  bpm?: number;
  firstBeatMs?: number;
  loopStartMs?: number;
  loopEndMs?: number;
  /** 循环音效为 true；尾声这类只放一遍的曲子为 false */
  loop?: boolean;
  durationMs?: number;
  /** 分轨：名字 → 不带后缀的路径。加载后的音频键是 `${id}:${名字}` */
  stems?: Record<string, string>;
  volume?: number;
  status?: string;
}

interface Manifest<T> {
  version: number;
  assets: T[];
}

/** 已登记素材的显示信息，场景按编号查 */
export const ART = new Map<string, ArtEntry>();
export const AUDIO = new Map<string, AudioEntry & { keys: string[] }>();


/** 第一阶段：读两份 manifest；打包版（npm run pack）声音合成了大文件，再读声音包的目录（src/rules/audioFiles.ts） */
export function preloadManifests(scene: Phaser.Scene): void {
  scene.load.json('manifest.art', 'assets/manifest.art.json');
  scene.load.json('manifest.audio', 'assets/manifest.audio.json');
  if (import.meta.env.PROD) scene.load.json(PACK_JSON_KEY, `assets/${PACK_INDEX}`);
}

const PACK_JSON_KEY = 'audio.pack';
const PACK_BIN_KEY = 'audio.pack.bin';
/** 声音包切出来的 blob: 地址（声音都解码完就可以收掉） */
let packUrls: string[] = [];

export interface AudioPackPlan {
  format: string;
  url: string;
}

/** 打包版：这个浏览器下载哪一种格式的声音包；开发服务器（没有包）或者哪种都放不了返回 null（照旧一个个加载） */
export function audioPackPlan(scene: Phaser.Scene): AudioPackPlan | null {
  const idx = scene.cache.json.get(PACK_JSON_KEY) as AudioPack | undefined;
  if (!idx?.packs) return null;
  const can = scene.sys.game.device.audio as unknown as Record<string, boolean>;
  const format = PACK_FORMATS.find((f) => idx.packs[f] && can[f]) ?? Object.keys(idx.packs).find((f) => can[f]);
  return format ? { format, url: `assets/${idx.packs[format].file}` } : null;
}

/** 排队下载声音包（和图一起下） */
export function queueAudioPack(scene: Phaser.Scene, plan: AudioPackPlan): void {
  scene.load.binary(PACK_BIN_KEY, plan.url);
}

/** 下载好的声音包切成一个个 blob: 地址（文件路径 → 地址），切完把原包从缓存里扔掉 */
export function unpackAudio(scene: Phaser.Scene, plan: AudioPackPlan): Map<string, string> {
  const out = new Map<string, string>();
  const idx = scene.cache.json.get(PACK_JSON_KEY) as AudioPack | undefined;
  const buf = scene.cache.binary.get(PACK_BIN_KEY) as ArrayBuffer | undefined;
  const pack = idx?.packs[plan.format];
  if (!pack || !buf) return out;
  const type = plan.format === 'm4a' ? 'audio/mp4' : `audio/${plan.format}`;
  const blob = new Blob([buf]);
  for (const [path, [at, len]] of Object.entries(pack.entries)) {
    const url = URL.createObjectURL(blob.slice(at, at + len, type));
    out.set(path, url);
    packUrls.push(url);
  }
  scene.cache.binary.remove(PACK_BIN_KEY);
  return out;
}

/** 声音都解码完了：收掉 blob: 地址（只在 Web Audio 下收——HTML5 Audio 播放时还要用这个地址） */
export function releaseAudioPack(scene: Phaser.Scene): void {
  if (!(scene.sound instanceof Phaser.Sound.WebAudioSoundManager)) return;
  for (const u of packUrls) URL.revokeObjectURL(u);
  packUrls = [];
}

/** 第二阶段：按 manifest 排队加载素材（图 + 声音）。返回排了多少个。 */
export function queueAssets(scene: Phaser.Scene): number {
  return queueArt(scene) + queueAudio(scene);
}

/** 按 manifest 排队加载图。返回排了多少个 */
export function queueArt(scene: Phaser.Scene): number {
  let n = 0;
  const art = scene.cache.json.get('manifest.art') as Manifest<ArtEntry> | undefined;
  for (const a of art?.assets ?? []) {
    const url = `assets/${a.path}`;
    // 四格漫画（comic_*，1536×1024 的大图）不在开机时加载，播的时候再加载（loadLazy）
    if (isLazy(a.id)) {
      ART.set(a.id, a);
      continue;
    }
    if (a.type === 'spritesheet' && a.frameWidth && a.frameHeight) {
      // 有法线图的（人物法线打光，src/game/normalLight.ts）和原图装进同一张贴图：Phaser 的 normalMap，同样的帧切法
      const frameConfig = { frameWidth: a.frameWidth, frameHeight: a.frameHeight };
      if (NORMAL_MAPS.has(a.id)) scene.load.spritesheet({ key: a.id, url, normalMap: `${NORMAL_MAP_DIR}${a.id}.png`, frameConfig });
      else scene.load.spritesheet(a.id, url, frameConfig);
    } else if (a.type === 'atlas') {
      scene.load.atlas(a.id, url, url.replace(/\.png$/i, '.json'));
    } else {
      scene.load.image(a.id, url);
    }
    ART.set(a.id, a);
    n++;
  }
  // 骑士动作试用套（?knightset=<名字>，KNIGHT_TRY）：八个朝向各一张 68 格的精灵表，当成普通素材登记（锚点、大小和现在的骑士图一样）
  const tryName = new URLSearchParams(window.location.search).get('knightset');
  const trySet = tryName ? KNIGHT_TRY.sets[tryName] : undefined;
  if (tryName && trySet) {
    for (const d of KNIGHT_DIRS.names) {
      const a: ArtEntry = {
        id: `${KNIGHT_TRY.prefix}${d}`, type: 'spritesheet', path: `${KNIGHT_TRY.dir}${tryName}/knight_px_${tryName}_${d}.png`,
        frameWidth: 68, frameHeight: 68, frames: trySet.frames, fps: trySet.fps, displayHeight: 136, origin: [0.5, 0.75], pixelArt: true, loop: true,
      };
      scene.load.spritesheet(a.id, `assets/${a.path}`, { frameWidth: 68, frameHeight: 68 });
      ART.set(a.id, a);
      n++;
    }
  }
  return n;
}

/**
 * 按 manifest 排队加载声音。返回排了多少个。
 * 有分轨的曲子不下载整曲：整曲 = 各分轨之和，重复下载约 2.6 MB / 首（代价：不支持 Web Audio 的浏览器（极少）听不到这类曲子）。
 * packed：打包版切好的 blob: 地址（文件路径 → 地址），有就用它，没有的照旧按文件加载
 */
export function queueAudio(scene: Phaser.Scene, packed?: { format: string; urls: Map<string, string> }): number {
  let n = 0;
  const audio = scene.cache.json.get('manifest.audio') as Manifest<AudioEntry> | undefined;
  for (const a of audio?.assets ?? []) {
    const keys: string[] = [];
    for (const l of audioLoads(a)) {
      const blob = packed?.urls.get(pickFile(l.files, packed.format));
      if (packed && !blob) console.warn(`[assets] 声音包里没有：${l.key}`);
      scene.load.audio(l.key, blob ?? l.files.map((f) => `assets/${f}`));
      if (!l.stem) keys.push(l.key);
      n++;
    }
    AUDIO.set(a.id, { ...a, keys });
  }
  return n;
}

/** 开机不加载、用到再加载的素材：四格漫画 */
export function isLazy(id: string): boolean {
  return id.startsWith('comic_');
}

/** 加载几张开机时没加载的图（manifest 里有的才加载），都好了（或失败了）调 done */
export function loadLazy(scene: Phaser.Scene, ids: string[], done: () => void): void {
  const want = ids.filter((id) => ART.has(id) && !scene.textures.exists(id));
  if (want.length === 0) {
    done();
    return;
  }
  for (const id of want) scene.load.image(id, `assets/${ART.get(id)!.path}`);
  scene.load.once(Phaser.Loader.Events.COMPLETE, () => done());
  scene.load.start();
}

/** 给缺素材的编号画占位贴图，并为精灵条建动画 */
export function finalizeAssets(scene: Phaser.Scene): void {
  for (const [id, spec] of Object.entries(PLACEHOLDERS)) {
    if (!scene.textures.exists(id)) makePlaceholder(scene, id, spec);
  }
  for (const a of ART.values()) {
    if (a.pixelArt && scene.textures.exists(a.id)) {
      scene.textures.get(a.id).setFilter(Phaser.Textures.FilterMode.NEAREST);
      // 单张图没写帧大小：记下原图大小，originOf 才能把锚点取整到美术像素上
      if (a.type === 'image' && !a.frameWidth) {
        const img = scene.textures.get(a.id).getSourceImage();
        a.frameWidth = img.width;
        a.frameHeight = img.height;
      }
    }
    if (a.type === 'spritesheet' && scene.textures.exists(a.id) && (a.frames ?? 0) > 1) {
      // 有 hold 就把每帧按拍数重复排进去（节奏不均匀的循环）
      const from = Math.min(Math.max(0, a.loopFrom ?? 0), (a.frames ?? 1) - 1);
      const expand = (lo: number, hi: number): number[] => {
        const out: number[] = [];
        for (let i = lo; i < hi; i++) for (let k = 0; k < Math.max(1, Math.round(a.hold?.[i] ?? 1)); k++) out.push(i);
        return out;
      };
      if (from > 0) {
        scene.anims.create({ key: `${a.id}:intro`, frames: scene.anims.generateFrameNumbers(a.id, { frames: expand(0, from) }), frameRate: a.fps ?? 10, repeat: 0 });
      }
      const order = expand(from, a.frames ?? 1);
      scene.anims.create({
        key: `${a.id}:loop`,
        frames: scene.anims.generateFrameNumbers(a.id, { frames: order }),
        frameRate: a.fps ?? 10,
        repeat: a.loop === false ? 0 : -1,
      });
    }
  }
  // 通用小贴图
  if (!scene.textures.exists('px')) {
    const g = scene.make.graphics({ x: 0, y: 0 }, false);
    g.fillStyle(0xffffff, 1).fillRect(0, 0, 4, 4);
    g.generateTexture('px', 4, 4);
    g.destroy();
  }
  if (!scene.textures.exists('spark')) {
    const g = scene.make.graphics({ x: 0, y: 0 }, false);
    g.fillStyle(0xffffff, 1).fillCircle(6, 6, 6);
    g.generateTexture('spark', 12, 12);
    g.destroy();
  }
}

function makePlaceholder(scene: Phaser.Scene, id: string, spec: PlaceholderSpec): void {
  const s = spec.size;
  const pad = 4;
  const g = scene.make.graphics({ x: 0, y: 0 }, false);
  const c = s / 2 + pad;
  g.lineStyle(3, COLORS.outline, 1);
  g.fillStyle(spec.color, 1);
  if (id === 'tile_ground_stone') {
    // 石板地：两色棋盘 + 缝
    g.fillStyle(0x4a4535, 1).fillRect(0, 0, s, s);
    g.fillStyle(0x524c3b, 1).fillRect(0, 0, s / 2, s / 2).fillRect(s / 2, s / 2, s / 2, s / 2);
    g.lineStyle(2, 0x3a3529, 1).strokeRect(1, 1, s - 2, s - 2);
    g.generateTexture(id, s, s);
    g.destroy();
    return;
  }
  switch (spec.shape) {
    case 'circle':
      g.fillCircle(c, c, s / 2).strokeCircle(c, c, s / 2);
      break;
    case 'rect':
      g.fillRect(pad, pad + s * 0.1, s, s * 0.8).strokeRect(pad, pad + s * 0.1, s, s * 0.8);
      break;
    case 'diamond': {
      const pts = [new Phaser.Math.Vector2(c, pad), new Phaser.Math.Vector2(c + s / 2, c), new Phaser.Math.Vector2(c, c + s / 2), new Phaser.Math.Vector2(c - s / 2, c)];
      g.fillPoints(pts, true).strokePoints(pts, true);
      break;
    }
    case 'tri': {
      const pts = [new Phaser.Math.Vector2(c + s / 2, c), new Phaser.Math.Vector2(c - s / 2, c - s / 2), new Phaser.Math.Vector2(c - s / 2, c + s / 2)];
      g.fillPoints(pts, true).strokePoints(pts, true);
      break;
    }
  }
  if (id === 'knight') {
    // 动力核心（白色，由代码按热量着色）——占位里只画个白点
    g.fillStyle(0xffffff, 1).fillCircle(c, c, s * 0.18);
  }
  if (id.startsWith('enemy_') || id.startsWith('boss_')) {
    // 改造发光眼
    g.fillStyle(COLORS.toxic, 1).fillCircle(c + s * 0.18, c - s * 0.12, Math.max(2, s * 0.08));
  }
  g.generateTexture(id, s + pad * 2, s + pad * 2);
  g.destroy();
}

/** 素材显示尺寸：有 displayHeight 就按它缩放，占位贴图本来就是显示尺寸 */
export function displayScale(scene: Phaser.Scene, id: string): number {
  const a = ART.get(id);
  if (!a?.displayHeight) return 1;
  const h = a.frameHeight ?? scene.textures.get(id).getSourceImage().height;
  return a.displayHeight / h;
}

/**
 * 锚点，按整个美术像素取整（完美像素）：比如 11 像素宽的图锚点 0.5 会落在半个像素上，
 * 放大 2 倍后整张图错开 1 个屏幕像素，像素就不再是整齐的 2×2。取整成 5/11 或 6/11 这样的整格位置。
 */
export function originOf(id: string): [number, number] {
  const a = ART.get(id);
  const [ox, oy] = a?.origin ?? [0.5, 0.5];
  const w = a?.frameWidth;
  const h = a?.frameHeight;
  return [w ? Math.round(ox * w) / w : ox, h ? Math.round(oy * h) / h : oy];
}

import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { FONTS, FONT_AUTO, type TtfKind } from '../data/fonts';

/**
 * 像素字体（完美像素，2026-11-24）：自己画的 5×7 点阵大写字体，开局时生成贴图，注册成 Phaser 的位图字体。
 * 原创，不用下载第三方字体，也就没有授权问题。
 * 字的 1 个点 = 1 个美术像素 × size，所以字的颗粒和素材的像素一样大；位置按美术像素取整。
 */
export const PX_FONT = 'pxfont';

/** 每格 6×8：字形占左上 5×7，右边和下边各空 1 个点当字距和行距 */
const CELL_W = 6;
const CELL_H = 8;
const PER_ROW = 16;

/** 5×7 字形：每个字 7 行，用 | 分隔，# 是点 */
/** 5×7 字形（结算的计数轮自己一格格画数字也用它） */
export const GLYPHS: Record<string, string> = {
  A: '.###.|#...#|#...#|#####|#...#|#...#|#...#',
  B: '####.|#...#|#...#|####.|#...#|#...#|####.',
  C: '.###.|#...#|#....|#....|#....|#...#|.###.',
  D: '####.|#...#|#...#|#...#|#...#|#...#|####.',
  E: '#####|#....|#....|####.|#....|#....|#####',
  F: '#####|#....|#....|####.|#....|#....|#....',
  G: '.###.|#...#|#....|#.###|#...#|#...#|.####',
  H: '#...#|#...#|#...#|#####|#...#|#...#|#...#',
  I: '.###.|..#..|..#..|..#..|..#..|..#..|.###.',
  J: '..###|...#.|...#.|...#.|...#.|#..#.|.##..',
  K: '#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#',
  L: '#....|#....|#....|#....|#....|#....|#####',
  M: '#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#',
  N: '#...#|#...#|##..#|#.#.#|#..##|#...#|#...#',
  O: '.###.|#...#|#...#|#...#|#...#|#...#|.###.',
  P: '####.|#...#|#...#|####.|#....|#....|#....',
  Q: '.###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#',
  R: '####.|#...#|#...#|####.|#.#..|#..#.|#...#',
  S: '.####|#....|#....|.###.|....#|....#|####.',
  T: '#####|..#..|..#..|..#..|..#..|..#..|..#..',
  U: '#...#|#...#|#...#|#...#|#...#|#...#|.###.',
  V: '#...#|#...#|#...#|#...#|#...#|.#.#.|..#..',
  W: '#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|.#.#.',
  X: '#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#',
  Y: '#...#|#...#|.#.#.|..#..|..#..|..#..|..#..',
  Z: '#####|....#|...#.|..#..|.#...|#....|#####',
  '0': '.###.|#...#|#..##|#.#.#|##..#|#...#|.###.',
  '1': '..#..|.##..|..#..|..#..|..#..|..#..|.###.',
  '2': '.###.|#...#|....#|...#.|..#..|.#...|#####',
  '3': '#####|...#.|..#..|...#.|....#|#...#|.###.',
  '4': '...#.|..##.|.#.#.|#..#.|#####|...#.|...#.',
  '5': '#####|#....|####.|....#|....#|#...#|.###.',
  '6': '..##.|.#...|#....|####.|#...#|#...#|.###.',
  '7': '#####|....#|...#.|..#..|.#...|.#...|.#...',
  '8': '.###.|#...#|#...#|.###.|#...#|#...#|.###.',
  '9': '.###.|#...#|#...#|.####|....#|...#.|.##..',
  ' ': '.....|.....|.....|.....|.....|.....|.....',
  '.': '.....|.....|.....|.....|.....|.##..|.##..',
  ',': '.....|.....|.....|.....|.##..|..#..|.#...',
  ':': '.....|.##..|.##..|.....|.##..|.##..|.....',
  ';': '.....|.##..|.##..|.....|.##..|..#..|.#...',
  '!': '..#..|..#..|..#..|..#..|..#..|.....|..#..',
  '?': '.###.|#...#|....#|...#.|..#..|.....|..#..',
  '-': '.....|.....|.....|#####|.....|.....|.....',
  '+': '.....|..#..|..#..|#####|..#..|..#..|.....',
  '=': '.....|.....|#####|.....|#####|.....|.....',
  '%': '##...|##..#|...#.|..#..|.#...|#..##|...##',
  '/': '.....|....#|...#.|..#..|.#...|#....|.....',
  '(': '...#.|..#..|.#...|.#...|.#...|..#..|...#.',
  ')': '.#...|..#..|...#.|...#.|...#.|..#..|.#...',
  '[': '.###.|.#...|.#...|.#...|.#...|.#...|.###.',
  ']': '.###.|...#.|...#.|...#.|...#.|...#.|.###.',
  "'": '..#..|..#..|.#...|.....|.....|.....|.....',
  '"': '.#.#.|.#.#.|.....|.....|.....|.....|.....',
  '·': '.....|.....|.....|..#..|.....|.....|.....',
  '<': '...#.|..#..|.#...|#....|.#...|..#..|...#.',
  '>': '.#...|..#..|...#.|....#|...#.|..#..|.#...',
  '#': '.#.#.|.#.#.|#####|.#.#.|#####|.#.#.|.#.#.',
  '_': '.....|.....|.....|.....|.....|.....|#####',
  '*': '.....|#.#.#|.###.|#####|.###.|#.#.#|.....',
};
const CHARS = Object.keys(GLYPHS).join('');

/** 字体里没有的字换成有的：小写转大写、弯引号、长破折号、乘号、省略号 */
export function pxs(text: string): string {
  return text
    .toUpperCase()
    .replace(/[‘’]/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/[—–]/g, '-')
    .replace(/×/g, 'X')
    .replace(/…/g, '...')
    .replace(/[^\n]/g, (c) => (GLYPHS[c] ? c : ' '));
}

/** 生成字体贴图并注册（只做一次） */
export function ensurePixelFont(scene: Phaser.Scene): void {
  if (scene.cache.bitmapFont.exists(PX_FONT)) return;
  const rows = Math.ceil(CHARS.length / PER_ROW);
  const tex = scene.textures.exists(PX_FONT) ? null : scene.textures.createCanvas(PX_FONT, PER_ROW * CELL_W, rows * CELL_H);
  if (tex) {
    const ctx = tex.getContext();
    ctx.fillStyle = '#ffffff';
    [...CHARS].forEach((ch, i) => {
      const cx = (i % PER_ROW) * CELL_W;
      const cy = Math.floor(i / PER_ROW) * CELL_H;
      GLYPHS[ch].split('|').forEach((line, y) => {
        for (let x = 0; x < line.length; x++) if (line[x] === '#') ctx.fillRect(cx + x, cy + y, 1, 1);
      });
    });
    tex.refresh();
    tex.setFilter(Phaser.Textures.FilterMode.NEAREST);
  }
  const data = Phaser.GameObjects.RetroFont.Parse(scene, {
    image: PX_FONT,
    width: CELL_W,
    height: CELL_H,
    chars: CHARS,
    charsPerRow: PER_ROW,
    'spacing.x': 0,
    'spacing.y': 0,
    'offset.x': 0,
    'offset.y': 0,
    lineSpacing: 2,
  });
  scene.cache.bitmapFont.add(PX_FONT, data);
}

// ———————————————————————————— 第三方像素字体（data/fonts.ts）————————————————————————————

/** 第三方字体用的字符：可打印 ASCII（字体里有的就这些，别的字先换成 ASCII，见 ttfText） */
const TTF_CHARS = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join('');
/** 每种字体量出来的大写字母高度（点数），给老字号换算用 */
const TTF_CAP: Partial<Record<TtfKind, number>> = {};
/** 大写字母顶边离字形格子顶边几个点（格子上面给重音、括号留了空） */
const TTF_CAP_OFF: Partial<Record<TtfKind, number>> = {};
let ttfLoad: Promise<void> | null = null;

/** 读进两个 TTF（开局时调一次，等它读完再进菜单）。读不到就算了，PxText 会退回 5×7 字 */
export function loadTtfFonts(): Promise<void> {
  if (ttfLoad) return ttfLoad;
  ttfLoad = Promise.all(
    (Object.keys(FONTS) as TtfKind[]).map(async (k) => {
      const f = FONTS[k];
      try {
        const face = new FontFace(f.family, `url(${f.url})`);
        await face.load();
        document.fonts.add(face);
      } catch (e) {
        console.warn(`[font] 读不到 ${f.family}：`, e);
      }
    }),
  ).then(() => undefined);
  return ttfLoad;
}

/**
 * 把一种第三方字体按原生字号画成位图字并注册（只做一次）：每个字画在自己的格子里，透明度二值化（≥ 50% 才算一个点），
 * 所有字共用一条顶线，裁掉上下的空白。返回 false = 字体没读到。
 */
export function ensureTtfFont(scene: Phaser.Scene, kind: TtfKind): boolean {
  const f = FONTS[kind];
  if (scene.cache.bitmapFont.exists(f.key)) return true;
  // 必须是我们自己读进来、已经读完的那个字体（document.fonts.check 对没注册过的字体名也回 true，会拿系统字体顶替，2026-11-25 踩过）
  if (![...document.fonts].some((ff) => ff.family.replace(/"/g, '') === f.family && ff.status === 'loaded')) return false;
  const probe = document.createElement('canvas').getContext('2d')!;
  probe.font = `${f.px}px "${f.family}"`;
  const adv = [...TTF_CHARS].map((ch) => Math.max(1, Math.round(probe.measureText(ch).width)));
  const cellW = Math.max(...adv) + 4;
  const cellH = Math.ceil(f.px * 1.6);
  const per = 16;
  const rows = Math.ceil(TTF_CHARS.length / per);
  const W = per * cellW;
  const H = rows * cellH;
  const base = Math.round(f.px * 1.1);
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const ctx = c.getContext('2d', { willReadFrequently: true })!;
  ctx.font = `${f.px}px "${f.family}"`;
  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = '#ffffff';
  [...TTF_CHARS].forEach((ch, i) => ctx.fillText(ch, (i % per) * cellW + 1, Math.floor(i / per) * cellH + base));
  const img = ctx.getImageData(0, 0, W, H);
  // 二值化，同时量出所有字的最高点和最低点（相对格子）
  let top = cellH;
  let bottom = -1;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      const on = img.data[i + 3] >= 128;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
      img.data[i + 3] = on ? 255 : 0;
      if (on) {
        const ly = y % cellH;
        if (ly < top) top = ly;
        if (ly > bottom) bottom = ly;
      }
    }
  }
  ctx.putImageData(img, 0, 0);
  if (bottom < top) return false;
  // 大写字母高度：量 H 这个字
  const hi = TTF_CHARS.indexOf('H');
  let capTop = cellH;
  let capBottom = -1;
  for (let y = 0; y < cellH; y++) {
    for (let x = 0; x < cellW; x++) {
      const gx = (hi % per) * cellW + x;
      const gy = Math.floor(hi / per) * cellH + y;
      if (img.data[(gy * W + gx) * 4 + 3]) {
        capTop = Math.min(capTop, y);
        capBottom = Math.max(capBottom, y);
      }
    }
  }
  TTF_CAP[kind] = Math.max(1, capBottom - capTop + 1);
  TTF_CAP_OFF[kind] = Math.max(0, capTop - top);
  const tex = scene.textures.exists(f.key) ? null : scene.textures.addCanvas(f.key, c);
  tex?.setFilter(Phaser.Textures.FilterMode.NEAREST);
  const glyphH = bottom - top + 1;
  const chars: Record<number, unknown> = {};
  [...TTF_CHARS].forEach((ch, i) => {
    const x = (i % per) * cellW + 1;
    const y = Math.floor(i / per) * cellH + top;
    const w = adv[i];
    chars[ch.charCodeAt(0)] = {
      x, y, width: w, height: glyphH, centerX: Math.floor(w / 2), centerY: Math.floor(glyphH / 2),
      xOffset: 0, yOffset: 0, xAdvance: w, data: {}, kerning: {},
      u0: x / W, v0: y / H, u1: (x + w) / W, v1: (y + glyphH) / H,
    };
  });
  scene.cache.bitmapFont.add(f.key, {
    data: { retroFont: true, font: f.key, size: f.px, lineHeight: glyphH + f.lineGap, chars },
    texture: f.key,
    frame: null,
  });
  return true;
}

/**
 * 带黑边的字体（2026-11-27 Jacky：「所有的……游戏的 UI……都要加一个黑边儿」）：从已经注册的位图字体复制一份，
 * 每个字形外面一圈（四周、四角）描成纯黑，格子各边多 1 个点，字距不变（xOffset / yOffset 往回挪 1）。
 * 字形是白的、边是黑的，着色（setTint）以后边还是黑的。和 PxText 的 outline（垫几份染黑的字）不同，这是一个对象，
 * 放进 Container 里也跟着走，所以卡片、面板里的字也能用。返回新字体的编号；原字体不存在时原样返回
 */
function ensureEdgeFont(scene: Phaser.Scene, key: string): string {
  const ek = `${key}_edge`;
  if (scene.cache.bitmapFont.exists(ek)) return ek;
  const src = scene.cache.bitmapFont.get(key) as { data: { chars: Record<number, Record<string, unknown>> } & Record<string, unknown>; texture: string } | undefined;
  if (!src || !scene.textures.exists(src.texture)) return key;
  const img = scene.textures.get(src.texture).getSourceImage() as HTMLImageElement | HTMLCanvasElement;
  const sc = document.createElement('canvas');
  sc.width = img.width;
  sc.height = img.height;
  const sctx = sc.getContext('2d', { willReadFrequently: true });
  if (!sctx) return key;
  sctx.drawImage(img, 0, 0);
  const sd = sctx.getImageData(0, 0, sc.width, sc.height).data;
  const codes = Object.keys(src.data.chars).map(Number);
  const num = (g: Record<string, unknown>, f: string): number => Number(g[f] ?? 0);
  const cw = Math.max(...codes.map((c) => num(src.data.chars[c], 'width'))) + 2;
  const ch = Math.max(...codes.map((c) => num(src.data.chars[c], 'height'))) + 2;
  const per = 16;
  const W = per * cw;
  const H = Math.ceil(codes.length / per) * ch;
  const out = document.createElement('canvas');
  out.width = W;
  out.height = H;
  const octx = out.getContext('2d');
  if (!octx) return key;
  const od = octx.createImageData(W, H);
  const chars: Record<number, unknown> = {};
  codes.forEach((code, i) => {
    const g = src.data.chars[code];
    const gx = num(g, 'x');
    const gy = num(g, 'y');
    const gw = num(g, 'width');
    const gh = num(g, 'height');
    const cx = (i % per) * cw;
    const cy = Math.floor(i / per) * ch;
    const on = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < gw && y < gh && sd[((gy + y) * sc.width + gx + x) * 4 + 3] >= 128;
    for (let y = -1; y <= gh; y++) {
      for (let x = -1; x <= gw; x++) {
        const k = ((cy + y + 1) * W + cx + x + 1) * 4;
        if (on(x, y)) {
          od.data[k] = od.data[k + 1] = od.data[k + 2] = 255;
          od.data[k + 3] = 255;
        } else {
          let edge = false;
          for (let dy = -1; dy <= 1 && !edge; dy++) for (let dx = -1; dx <= 1 && !edge; dx++) if (on(x + dx, y + dy)) edge = true;
          if (edge) od.data[k + 3] = 255;
        }
      }
    }
    chars[code] = {
      ...g,
      x: cx, y: cy, width: gw + 2, height: gh + 2,
      centerX: Math.floor((gw + 2) / 2), centerY: Math.floor((gh + 2) / 2),
      xOffset: num(g, 'xOffset') - 1, yOffset: num(g, 'yOffset') - 1,
      u0: cx / W, v0: cy / H, u1: (cx + gw + 2) / W, v1: (cy + gh + 2) / H,
    };
  });
  octx.putImageData(od, 0, 0);
  const tex = scene.textures.exists(ek) ? null : scene.textures.addCanvas(ek, out);
  tex?.setFilter(Phaser.Textures.FilterMode.NEAREST);
  scene.cache.bitmapFont.add(ek, { data: { ...src.data, font: ek, chars }, texture: ek, frame: null });
  return ek;
}

/** 第三方字体里没有的字换成 ASCII */
function ttfText(text: string): string {
  return text
    .replace(/[‘’]/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/[—–·]/g, '-')
    .replace(/×/g, 'x')
    .replace(/…/g, '...')
    .replace(/[^\n\x20-\x7e]/g, ' ');
}

export interface PxOpts {
  /** 字的 1 个点 = 几个美术像素（1 = 正文，2 = 小标题，4 以上 = 大标题） */
  size?: number;
  color?: number;
  /** 锚点，和普通文字一样（0.5 = 居中） */
  origin?: [number, number];
  /** 自动换行的宽度（屏幕像素） */
  maxWidth?: number;
  /** 多行时的对齐：0 左、1 中、2 右 */
  align?: 0 | 1 | 2;
  /** 行距加减几个美术像素（负数 = 收紧）。升级卡说明面板放 5 行用 -1 */
  lineSpacing?: number;
  /**
   * 竖直方向按大写字母本身居中（单行用）：给的 y 是大写字母的中线。2026-11-27 Jacky：暂停菜单「很多文字它不在边框的正中心」——
   * 原来按整格字高居中，格子上面给重音留了空、下面给下伸笔画留了空，全大写的字看着就偏了
   */
  capCenter?: boolean;
  /**
   * 原来是「右下 1 个点的黑影」。2026-11-27 起统一成黑边（Jacky：UI 都要黑边）：shadow: true 等于 edge: true
   */
  shadow?: boolean;
  /** 字外面一圈黑边（烤进字形里，一个对象，放进 Container 也跟着走；见 ensureEdgeFont）。深色的字别用 */
  edge?: boolean;
  /**
   * 一圈描边的颜色（四周、四角各多 1 个美术像素，画在字下面）。字压在火、光上也看得清（2026-11-26 Jacky：连杀数字「给数字包一下边」）。
   * 有描边时显示 / 层级用 PxText.setVisible / setDepth，别直接改 obj，不然描边不跟着
   */
  outline?: number;
  /** 描边几个美术像素粗（默认 1）。2026-11-27 Jacky：连杀数字「添加黑边」——1 格的边压在深色舷窗里看不出来，连杀数字用 2 格 */
  outlineWidth?: number;
  /**
   * 字体：title（Alagard）/ body（m5x7）/ px（自己画的 5×7）。不给就按字号自动选：size ≥ 2 用 title，其余用 body。
   * 第三方字体没读到时一律退回 px。
   */
  font?: TtfKind | 'px';
  /**
   * 文字框 [宽, 高]（屏幕像素）：框外的字不画（2026-11-28 Jacky：关卡选择「文字超出文本框的部分会被这自然挡住，不会落在屏幕上」）。
   * 给了就换成能裁剪、能滚的 DynamicBitmapText；往下滚用 scrollTo，滚动条见 src/game/scrollBox.ts。不能和 outline 一起用
   */
  clip?: [number, number];
}

/**
 * 像素字：包一层 BitmapText，按美术像素放大，左上角落在美术像素格上。
 * 改字用 set()，挪位置用 at()（都会重新对齐格子）；要加进 Container 的，把 obj 加进去，位置按 Container 内的坐标给。
 */
export class PxText {
  readonly obj: Phaser.GameObjects.BitmapText;
  private ax: number;
  private ay: number;
  private readonly ox: number;
  private readonly oy: number;

  /** 用的是自己画的 5×7（要转大写）还是第三方字体 */
  private readonly px: boolean;
  /** capCenter：大写字母在格子里从第几个点开始、多高（字的点数，乘 k 才是屏幕像素） */
  private readonly capCenter: { off: number; h: number; k: number } | null;
  /** 描边：同一行字的 8 个深色副本，各往一个方向挪 1 个美术像素 */
  private readonly rim: Phaser.GameObjects.BitmapText[] = [];
  private static readonly RIM_DIRS: readonly (readonly [number, number])[] = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];
  /** 这一个字的描边往哪些方向错开（美术像素）：1 格粗就是四周四角 8 个；更粗的铺满一个圆角方块，不留缝 */
  private readonly rimDirs: readonly (readonly [number, number])[];

  constructor(scene: Phaser.Scene, x: number, y: number, text: string, o: PxOpts = {}) {
    ensurePixelFont(scene);
    const size = o.size ?? 1;
    const kind: TtfKind | 'px' = o.font ?? (size >= FONT_AUTO.autoTitleFrom ? 'title' : 'body');
    let key = PX_FONT;
    let k = PIXEL.scale * size;
    if (kind !== 'px' && ensureTtfFont(scene, kind)) {
      key = FONTS[kind].key;
      // 按大写字母高度换算，和原来 5×7 字的 size 看起来一样大（至少 1 倍）
      const cap = TTF_CAP[kind] ?? FONT_AUTO.oldCap;
      k = PIXEL.scale * Math.max(1, Math.round((FONT_AUTO.oldCap * size) / cap));
    }
    this.px = key === PX_FONT;
    this.capCenter = o.capCenter
      ? this.px
        ? { off: 0, h: FONT_AUTO.oldCap, k }
        : { off: TTF_CAP_OFF[kind as TtfKind] ?? 0, h: TTF_CAP[kind as TtfKind] ?? FONT_AUTO.oldCap, k }
      : null;
    // 黑边：换成同一种字带黑边的那份（字距不变）
    if (o.edge ?? o.shadow) key = ensureEdgeFont(scene, key);
    this.ax = x;
    this.ay = y;
    [this.ox, this.oy] = o.origin ?? [0, 0];
    this.obj = (o.clip ? scene.add.dynamicBitmapText(0, 0, key, '') : scene.add.bitmapText(0, 0, key, '')).setOrigin(0, 0).setScale(k);
    // 裁剪框按字体原生像素算（渲染时再乘放大倍数）
    if (o.clip) (this.obj as Phaser.GameObjects.DynamicBitmapText).setSize(o.clip[0] / k, o.clip[1] / k);
    if (o.color !== undefined) this.obj.setTint(o.color);
    // Phaser 拿放大以后的宽度和 maxWidth 比（屏幕像素），所以直接给，不用再除放大倍数（2026-11-27 前除了 k，字只用一半宽就换行）
    if (o.maxWidth) this.obj.setMaxWidth(o.maxWidth);
    if (o.align !== undefined) this.obj.align = o.align;
    // 行距按字体原生像素算，乘上放大倍数 k 才是屏幕像素；给的是美术像素，所以 × PIXEL.scale ÷ k
    if (o.lineSpacing) this.obj.setLineSpacing((o.lineSpacing * PIXEL.scale) / k);
    const ow = Math.max(1, Math.round(o.outlineWidth ?? 1));
    const dirs: [number, number][] = [];
    if (ow > 1) {
      for (let dy = -ow; dy <= ow; dy++) for (let dx = -ow; dx <= ow; dx++) if ((dx || dy) && dx * dx + dy * dy <= ow * ow + 1) dirs.push([dx, dy]);
    }
    this.rimDirs = ow > 1 ? dirs : PxText.RIM_DIRS;
    if (o.outline !== undefined) {
      for (let i = 0; i < this.rimDirs.length; i++) {
        const r = scene.add.bitmapText(0, 0, key, '').setOrigin(0, 0).setScale(k).setTint(o.outline);
        if (o.maxWidth) r.setMaxWidth(o.maxWidth);
        if (o.align !== undefined) r.align = o.align;
        if (o.lineSpacing) r.setLineSpacing((o.lineSpacing * PIXEL.scale) / k);
        this.rim.push(r);
      }
      this.setDepth(this.obj.depth);
    }
    this.set(text);
  }

  set(text: string): this {
    const t = this.px ? pxs(text) : ttfText(text);
    if (this.obj.text !== t) {
      this.obj.setText(t);
      for (const r of this.rim) r.setText(t);
      this.place();
    }
    return this;
  }

  /** 显示 / 藏起（连描边一起） */
  setVisible(v: boolean): this {
    this.obj.setVisible(v);
    for (const r of this.rim) r.setVisible(v);
    return this;
  }

  /** 透明度（连描边一起） */
  setAlpha(a: number): this {
    this.obj.setAlpha(a);
    for (const r of this.rim) r.setAlpha(a);
    return this;
  }

  /** 层级（描边压在字下面一点点） */
  setDepth(d: number): this {
    this.obj.setDepth(d);
    for (const r of this.rim) r.setDepth(d - 0.001);
    return this;
  }

  at(x: number, y: number): this {
    this.ax = x;
    this.ay = y;
    this.place();
    return this;
  }

  color(c: number): this {
    this.obj.setTint(c);
    return this;
  }

  get width(): number {
    return this.obj.width;
  }

  /** 整段字多高（屏幕像素，包括被文字框挡住的部分） */
  get height(): number {
    return this.obj.height;
  }

  /** 换行宽度（屏幕像素）；改完重新对齐格子 */
  setMaxWidth(w: number): this {
    this.obj.setMaxWidth(w);
    for (const r of this.rim) r.setMaxWidth(w);
    this.place();
    return this;
  }

  /** 给了 clip 的字：框里往下滚 y 个屏幕像素（按美术像素取整，字还落在格子上） */
  scrollTo(y: number): this {
    if (!(this.obj instanceof Phaser.GameObjects.DynamicBitmapText)) return this;
    const s = PIXEL.scale;
    this.obj.scrollY = (Math.round(y / s) * s) / this.obj.scaleY;
    return this;
  }

  private place(): void {
    const s = PIXEL.scale;
    const left = Math.round((this.ax - this.obj.width * this.ox) / s) * s;
    const cc = this.capCenter;
    const top = cc ? Math.round((this.ay - (cc.off + cc.h / 2) * cc.k) / s) * s : Math.round((this.ay - this.obj.height * this.oy) / s) * s;
    this.obj.setPosition(left, top);
    this.rim.forEach((r, i) => r.setPosition(left + this.rimDirs[i][0] * s, top + this.rimDirs[i][1] * s));
  }
}

const DOTS = new Map<string, string[]>();

/**
 * 一个字在某种字体里的点阵（只取大写字母那几行：顶 = 大写字母顶，高 = 大写字母高；左右裁到有点的列）。
 * 结算的计数轮自己一格格画数字、还要上下滚，用它（2026-11-27 Jacky：计数轮数字「太小了……根本看不清」，换成 Alagard 的数字）。
 * 字体没读到就退回 5×7。返回每行一个字符串，# 是点
 */
export function glyphDots(scene: Phaser.Scene, kind: TtfKind, ch: string): string[] {
  const id = `${kind}:${ch}`;
  const hit = DOTS.get(id);
  if (hit) return hit;
  const fallback = (GLYPHS[ch] ?? GLYPHS[' ']).split('|');
  if (!ensureTtfFont(scene, kind)) return fallback;
  const f = FONTS[kind];
  const data = scene.cache.bitmapFont.get(f.key)?.data as { chars: Record<number, { x: number; y: number; width: number; height: number }> } | undefined;
  const c = data?.chars[ch.charCodeAt(0)];
  const src = scene.textures.get(f.key).getSourceImage() as HTMLCanvasElement;
  const ctx = src.getContext?.('2d');
  if (!c || !ctx) return fallback;
  const off = TTF_CAP_OFF[kind] ?? 0;
  const capH = TTF_CAP[kind] ?? FONT_AUTO.oldCap;
  const img = ctx.getImageData(c.x, c.y + off, c.width, capH).data;
  let rows: string[] = [];
  for (let y = 0; y < capH; y++) {
    let line = '';
    for (let x = 0; x < c.width; x++) line += img[(y * c.width + x) * 4 + 3] >= 128 ? '#' : '.';
    rows.push(line);
  }
  // 左右裁掉空列
  let l = 0;
  let r = c.width - 1;
  while (l < r && rows.every((row) => row[l] === '.')) l++;
  while (r > l && rows.every((row) => row[r] === '.')) r--;
  rows = rows.map((row) => row.slice(l, r + 1));
  DOTS.set(id, rows);
  return rows;
}

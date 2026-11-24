import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';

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
const GLYPHS: Record<string, string> = {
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
  /** 右下 1 个点的黑影，压在亮处也看得清 */
  shadow?: boolean;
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

  constructor(scene: Phaser.Scene, x: number, y: number, text: string, o: PxOpts = {}) {
    ensurePixelFont(scene);
    const k = PIXEL.scale * (o.size ?? 1);
    this.ax = x;
    this.ay = y;
    [this.ox, this.oy] = o.origin ?? [0, 0];
    this.obj = scene.add.bitmapText(0, 0, PX_FONT, '').setOrigin(0, 0).setScale(k);
    if (o.color !== undefined) this.obj.setTint(o.color);
    if (o.maxWidth) this.obj.setMaxWidth(o.maxWidth / k);
    if (o.align !== undefined) this.obj.align = o.align;
    if (o.shadow) this.obj.setDropShadow(1, 1, 0x000000, 1);
    this.set(text);
  }

  set(text: string): this {
    const t = pxs(text);
    if (this.obj.text !== t) {
      this.obj.setText(t);
      this.place();
    }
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

  private place(): void {
    const s = PIXEL.scale;
    const left = Math.round((this.ax - this.obj.width * this.ox) / s) * s;
    const top = Math.round((this.ay - this.obj.height * this.oy) / s) * s;
    this.obj.setPosition(left, top);
  }
}

import type Phaser from 'phaser';
import { UI } from '../data/hud';
import { PIXEL } from '../data/pixel';

/**
 * 鼠标指针（2026-11-26 Jacky：游戏过程中不再有系统鼠标，换成骑士身边的方向圈；暂停、选升级这些「不在游戏里」的时候，
 * 用一个机械朋克风格的像素指针。造型 = 样图 C 的指针，PixelLab 出的图，见 UI.cursor）。
 * 图放大 UI.cursor.scale 倍（最近邻）画进一张小图当 CSS 光标用（不受游戏缩放影响），鼠标的点在针尖（最上面一行最左边那一格）。
 */
let menuCss = 'default';
let hoverCss = 'pointer';
/** 按下时的指针（往右下压 1 格、整体暗一点、针尖一点白光）；没有图时用系统指针 */
let pressedCss = 'default';
let mode: 'game' | 'menu' = 'menu';
let clickHooked = false;

/** 素材加载完以后调用一次（要用到 UI.cursor.id 那张图）；没有图就用系统指针 */
export function initCursors(scene: Phaser.Scene): void {
  if (typeof document === 'undefined' || !scene.textures.exists(UI.cursor.id)) return;
  const src = scene.textures.get(UI.cursor.id).getSourceImage() as HTMLImageElement | HTMLCanvasElement;
  const k = UI.cursor.scale;
  const cv = document.createElement('canvas');
  cv.width = src.width * k;
  cv.height = src.height * k;
  const ctx = cv.getContext('2d');
  if (!ctx) return;
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(src, 0, 0, cv.width, cv.height);
  // 针尖：最上面一行有颜色的格子里最左边那一格
  const raw = document.createElement('canvas');
  raw.width = src.width;
  raw.height = src.height;
  const rc = raw.getContext('2d');
  let hx = 0;
  let hy = 0;
  if (rc) {
    rc.drawImage(src, 0, 0);
    const d = rc.getImageData(0, 0, raw.width, raw.height).data;
    search: for (let y = 0; y < raw.height; y++) {
      for (let x = 0; x < raw.width; x++) {
        if (d[(y * raw.width + x) * 4 + 3] >= 128) {
          hx = x;
          hy = y;
          break search;
        }
      }
    }
  }
  const url = cv.toDataURL('image/png');
  menuCss = `url(${url}) ${hx * k} ${hy * k}, default`;
  hoverCss = `url(${url}) ${hx * k} ${hy * k}, pointer`;
  // 按下：同一张图往右下压 1 格、暗两成，针尖亮一下（热点不动，所以看着是指针被按进去了）
  const pc = document.createElement('canvas');
  pc.width = cv.width + k;
  pc.height = cv.height + k;
  const pctx = pc.getContext('2d');
  if (pctx) {
    pctx.imageSmoothingEnabled = false;
    pctx.drawImage(cv, k, k);
    pctx.globalCompositeOperation = 'source-atop';
    pctx.fillStyle = `rgba(0,0,0,${UI.cursor.press.darken})`;
    pctx.fillRect(0, 0, pc.width, pc.height);
    pctx.globalCompositeOperation = 'source-over';
    pctx.fillStyle = '#ffffff';
    pctx.fillRect((hx + 1) * k, (hy + 1) * k, k, k);
    pctx.fillStyle = UI.cursor.press.tipGlow;
    pctx.fillRect((hx + 2) * k, (hy + 1) * k, k, k);
    pctx.fillRect((hx + 1) * k, (hy + 2) * k, k, k);
    pressedCss = `url(${pc.toDataURL('image/png')}) ${hx * k} ${hy * k}, pointer`;
  }
  hookClickFeedback(scene.game);
}

/**
 * 点击反馈（2026-11-27 Jacky：「光标应该添加一个点击的反馈效果吧，不然点的时候这光标连动都不动一下，我怎么知道我点上了」）：
 * 菜单、暂停、选升级这些有指针的时候，按下鼠标 → 指针换成「按下」那张、点的地方冒一圈小小的黄铜色像素环和四颗火星，松开换回来。
 * 游戏进行中（指针藏起来、鼠标锁在画面里）不出。环画在画面上面一层小画布里，按美术像素放大（和游戏画面一样是方的像素）
 */
function hookClickFeedback(game: Phaser.Game): void {
  if (clickHooked || typeof document === 'undefined' || !game.canvas) return;
  clickHooked = true;
  const canvas = game.canvas;
  let before = '';
  let pressedAt = 0;
  // 记一个标记，不拿 style.cursor 的字符串比：浏览器读回来会改写（给 url 加引号），永远对不上，指针就一直停在按下那张（2026-11-27 实测）
  let pressed = false;
  let token = 0;
  const restore = (): void => {
    if (!pressed) return;
    pressed = false;
    const my = ++token;
    const wait = Math.max(0, UI.cursor.press.minMs - (performance.now() - pressedAt));
    window.setTimeout(() => {
      // 这期间又按下了：别把新的按下状态换掉
      if (my === token && !pressed) canvas.style.cursor = mode === 'menu' ? before || menuCss : 'none';
    }, wait);
  };
  canvas.addEventListener('pointerdown', (e) => {
    if (mode !== 'menu' || e.button !== 0) return;
    if (!pressed) before = canvas.style.cursor;
    pressed = true;
    token++;
    pressedAt = performance.now();
    canvas.style.cursor = pressedCss;
    clickRing(canvas, e.clientX, e.clientY);
  });
  window.addEventListener('pointerup', restore);
  canvas.addEventListener('pointerleave', restore);
}

/** 点的地方一圈像素环：几帧里从小撑大、一格格变暗，四颗火星往斜角飞，然后没了 */
function clickRing(canvas: HTMLCanvasElement, cx: number, cy: number): void {
  const R = UI.cursor.ring;
  const rect = canvas.getBoundingClientRect();
  // 1 个美术像素在屏幕上多大（CSS 像素）：画布显示宽度 ÷ 美术分辨率宽度
  const art = rect.width / (canvas.width / PIXEL.scale);
  const n = R.size;
  const c = document.createElement('canvas');
  c.width = n;
  c.height = n;
  c.style.cssText = `position:fixed;left:${Math.round(cx - (n / 2) * art)}px;top:${Math.round(cy - (n / 2) * art)}px;width:${n * art}px;height:${n * art}px;pointer-events:none;image-rendering:pixelated;z-index:10`;
  document.body.appendChild(c);
  const ctx = c.getContext('2d');
  if (!ctx) {
    c.remove();
    return;
  }
  const mid = n / 2;
  const t0 = performance.now();
  const frame = (): void => {
    const k = (performance.now() - t0) / R.ms;
    if (k >= 1) {
      c.remove();
      return;
    }
    ctx.clearRect(0, 0, n, n);
    const step = Math.min(R.colors.length - 1, Math.floor(k * R.colors.length));
    ctx.fillStyle = R.colors[step];
    // 环：半径一格格涨，按格子画（不平滑）
    const r = R.r0 + Math.round((R.r1 - R.r0) * Math.min(1, k * 1.4));
    const seen = new Set<number>();
    for (let a = 0; a < Math.PI * 2; a += 0.5 / r) {
      const x = Math.floor(mid + Math.cos(a) * r);
      const y = Math.floor(mid + Math.sin(a) * r);
      const key = y * n + x;
      if (seen.has(key)) continue;
      seen.add(key);
      ctx.fillRect(x, y, 1, 1);
    }
    // 四颗火星往斜角飞，比环晚一点灭
    // 火星在环外面一点、斜角上，越飞越远
    const d = (r + 2 + Math.round(2 * k)) * 0.71;
    ctx.fillStyle = R.colors[Math.max(0, step - 1)];
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) ctx.fillRect(Math.floor(mid + sx * d), Math.floor(mid + sy * d), 1, 1);
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

/** 停在按钮上的指针（给 setInteractive({ cursor }) 用） */
export function hoverCursor(): string {
  return hoverCss;
}

/** 现在是哪种（HUD 上只有图案的地方，鼠标放开时才冒名字；游戏进行中鼠标在管方向） */
export function cursorModeNow(): 'game' | 'menu' {
  return mode;
}

/** game：游戏进行中，藏起鼠标（方向圈代替）；menu：机械朋克指针 */
export function setCursorMode(scene: Phaser.Scene, m: 'game' | 'menu'): void {
  mode = m;
  scene.input.setDefaultCursor(m === 'game' ? 'none' : menuCss);
}

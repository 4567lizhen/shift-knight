import type Phaser from 'phaser';
import { UI } from '../data/hud';

/**
 * 鼠标指针（2026-11-26 Jacky：游戏过程中不再有系统鼠标，换成骑士身边的方向圈；暂停、选升级这些「不在游戏里」的时候，
 * 用一个机械朋克风格的像素指针。造型 = 样图 C 的指针，PixelLab 出的图，见 UI.cursor）。
 * 图放大 UI.cursor.scale 倍（最近邻）画进一张小图当 CSS 光标用（不受游戏缩放影响），鼠标的点在针尖（最上面一行最左边那一格）。
 */
let menuCss = 'default';
let hoverCss = 'pointer';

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
}

/** 停在按钮上的指针（给 setInteractive({ cursor }) 用） */
export function hoverCursor(): string {
  return hoverCss;
}

/** game：游戏进行中，藏起鼠标（方向圈代替）；menu：机械朋克指针 */
export function setCursorMode(scene: Phaser.Scene, mode: 'game' | 'menu'): void {
  scene.input.setDefaultCursor(mode === 'game' ? 'none' : menuCss);
}

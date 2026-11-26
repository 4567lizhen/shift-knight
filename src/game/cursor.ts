import type Phaser from 'phaser';
import { UI } from '../data/hud';

/**
 * 鼠标指针（2026-11-26 Jacky：游戏过程中不再有系统鼠标，换成骑士身边的方向圈；暂停、选升级这些「不在游戏里」的时候，
 * 用一个机械朋克风格的像素指针。造型 = 样图 C 的指针，见 UI.cursor）。
 * 指针按 UI.cursor.rows 一格格画进一张小图，当 CSS 光标用（不受游戏缩放影响，鼠标的点 = UI.cursor.hot 那一格，针尖）。
 */
let menuCss = 'default';
let hoverCss = 'pointer';

function draw(colors: Readonly<Record<string, number>>): string {
  const C = UI.cursor;
  const rows = C.rows;
  const w = Math.max(...rows.map((r) => r.length));
  const h = rows.length;
  const k = C.scale;
  const cv = document.createElement('canvas');
  cv.width = w * k;
  cv.height = h * k;
  const ctx = cv.getContext('2d');
  if (!ctx) return '';
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      const c = colors[row[x]] ?? C.colors[row[x]];
      if (c === undefined) continue;
      ctx.fillStyle = `#${c.toString(16).padStart(6, '0')}`;
      ctx.fillRect(x * k, y * k, k, k);
    }
  });
  return cv.toDataURL('image/png');
}

/** 游戏启动时画一次两张指针图 */
export function initCursors(): void {
  if (typeof document === 'undefined') return;
  const normal = draw(UI.cursor.colors);
  const hover = draw(UI.cursor.hoverColors);
  const [hx, hy] = UI.cursor.hot.map((v) => v * UI.cursor.scale);
  if (normal) menuCss = `url(${normal}) ${hx} ${hy}, default`;
  if (hover) hoverCss = `url(${hover}) ${hx} ${hy}, pointer`;
}

/** 停在按钮上的指针（给 setInteractive({ cursor }) 用） */
export function hoverCursor(): string {
  return hoverCss;
}

/** game：游戏进行中，藏起鼠标（方向圈代替）；menu：机械朋克指针 */
export function setCursorMode(scene: Phaser.Scene, mode: 'game' | 'menu'): void {
  scene.input.setDefaultCursor(mode === 'game' ? 'none' : menuCss);
}

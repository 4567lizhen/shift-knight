import Phaser from 'phaser';

const FEET = new Map<string, number>();

/**
 * 这一帧图里最下面一行不透明像素的下沿（从帧顶往下第几个美术像素）。有的动作帧里身子画得比锚点高
 * （野猪冲锋那几帧脚离锚点 7~14 格），影子要贴着画出来的脚，不能贴锚点（2026-11-28 Jacky：影子「离这个本身太远了……像是飘在空中」）。
 * 每帧只读一次像素、存起来；读不到（跨域、生成的纹理）就当脚在帧底
 */
export function frameFeet(frame: Phaser.Textures.Frame): number {
  const id = `${frame.texture.key}:${frame.name}`;
  const hit = FEET.get(id);
  if (hit !== undefined) return hit;
  const w = frame.cutWidth;
  const h = frame.cutHeight;
  let feet = h;
  try {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    if (ctx) {
      ctx.drawImage(frame.source.image as CanvasImageSource, frame.cutX, frame.cutY, w, h, 0, 0, w, h);
      const d = ctx.getImageData(0, 0, w, h).data;
      feet = 0;
      for (let y = h - 1; y >= 0 && feet === 0; y--) {
        for (let x = 0; x < w; x++) {
          if (d[(y * w + x) * 4 + 3] > 0) {
            feet = y + 1;
            break;
          }
        }
      }
      if (feet === 0) feet = h;
    }
  } catch {
    feet = h;
  }
  FEET.set(id, feet);
  return feet;
}

/** 精灵这一帧画出来的脚底在世界里的 y（锚点的 y 加上「脚比锚点高 / 低多少」× 显示缩放） */
export function feetY(sp: Phaser.GameObjects.Sprite | Phaser.GameObjects.Image, anchorY = sp.y): number {
  const fr = sp.frame;
  return anchorY + (frameFeet(fr) - sp.originY * fr.height) * Math.abs(sp.scaleY);
}

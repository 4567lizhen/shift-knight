import Phaser from 'phaser';

type Box = [number, number, number, number];

const CACHE = new Map<string, Box>();

/**
 * 一张图（所有帧叠在一起）看得见的部分的包围盒（美术像素，相对帧左上角）：[左, 上, 右, 下]，右、下不含。outline：外面还有几格代码画的黑边。
 * 四个角的 HUD 按这个摆（UI.inset，2026-11-27 Jacky：「先调整一下现在四个 UI 的位置和大小」）：留边量的是看得见的轮廓，
 * 不是图片的透明画布，图换了尺寸、帧里多了烟囱也不用改数。
 */
export function artBox(scene: Phaser.Scene, key: string, outline = 0): Box {
  const ck = `${key}:${outline}`;
  const hit = CACHE.get(ck);
  if (hit) return hit;
  const tex = scene.textures.get(key);
  const src = tex.getSourceImage() as HTMLImageElement | HTMLCanvasElement;
  const c = document.createElement('canvas');
  c.width = src.width;
  c.height = src.height;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  const names = tex.getFrameNames();
  const frames = (names.length ? names : ['__BASE']).map((n) => tex.get(n));
  let box: Box = [Infinity, Infinity, -Infinity, -Infinity];
  if (ctx) {
    ctx.drawImage(src, 0, 0);
    const data = ctx.getImageData(0, 0, c.width, c.height).data;
    for (const f of frames) {
      for (let y = 0; y < f.cutHeight; y++) {
        for (let x = 0; x < f.cutWidth; x++) {
          if (data[((f.cutY + y) * c.width + f.cutX + x) * 4 + 3] < 128) continue;
          if (x < box[0]) box[0] = x;
          if (y < box[1]) box[1] = y;
          if (x + 1 > box[2]) box[2] = x + 1;
          if (y + 1 > box[3]) box[3] = y + 1;
        }
      }
    }
  }
  const f0 = frames[0];
  if (!Number.isFinite(box[0])) box = [0, 0, f0.cutWidth, f0.cutHeight];
  box = [box[0] - outline, box[1] - outline, box[2] + outline, box[3] + outline];
  CACHE.set(ck, box);
  return box;
}

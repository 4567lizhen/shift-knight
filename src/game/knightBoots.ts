import Phaser from 'phaser';
import { KNIGHT_BOOTS } from '../data/knightBoots';

/** 两只靴底（世界坐标）：l = 骑士自己的左手边，r = 右手边 */
export interface BootPoints {
  lx: number;
  ly: number;
  rx: number;
  ry: number;
}

/**
 * 骑士这一帧两只靴底在哪（KNIGHT_BOOTS，tools/art/px_knight_boots.py 估的帧内位置），换成世界坐标。
 * 左右按 heading 的左右手分（火带两条线不会对调）；两只脚估到同一点上（贴地甩尾两条腿叠着）时左右各让开 split。
 * 这一帧没有数据（旧图、开场、倒地）= null。局内（GameScene.updateBoots）和 HOW TO PLAY 的示意格都用它
 */
export function bootPoints(sp: Phaser.GameObjects.Sprite, heading: number, split: number): BootPoints | null {
  const b = KNIGHT_BOOTS[sp.texture.key]?.[Number(sp.frame.name)];
  if (!b) return null;
  const fw = sp.frame.width;
  const fh = sp.frame.height;
  const sx = Math.abs(sp.scaleX);
  const sy = Math.abs(sp.scaleY);
  const at = (x: number, y: number): [number, number] => [
    sp.x + ((sp.flipX ? fw - x : x) - sp.originX * fw) * sx,
    sp.y + (y - sp.originY * fh) * sy,
  ];
  let L = at(b[0], b[1]);
  let R = at(b[2], b[3]);
  const rx = -Math.sin(heading);
  const ry = Math.cos(heading);
  if ((L[0] - sp.x) * rx + (L[1] - sp.y) * ry > (R[0] - sp.x) * rx + (R[1] - sp.y) * ry) [L, R] = [R, L];
  if (Math.hypot(L[0] - R[0], L[1] - R[1]) < split) {
    L = [L[0] - rx * split, L[1] - ry * split];
    R = [R[0] + rx * split, R[1] + ry * split];
  }
  return { lx: L[0], ly: L[1], rx: R[0], ry: R[1] };
}

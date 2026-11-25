import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { VILLAGE } from '../data/tutorial';
import { ART, displayScale, originOf } from './assets';
import { ysort } from './lighting';

/** manifest 里村庄几张图的额外字段（美术 2026-11-25 登记） */
interface YardArt {
  radius?: number;
}
interface FenceArt {
  layout?: [number, number, number][];
  radius?: number;
  gateWidth?: number;
}

/**
 * 村庄教学关的场景（2026-11-25 Jacky 定稿：白天、纯自然的村边练武场，样图 ②「风车和小溪」+ 样图 ① 的大橡树）。
 * 铺在地牢那块地上面（地牢的东西由 GameScene 藏起来）：草地大块随机铺满一片，正中是圆形练武场（泥地），一圈木栅栏，北边留门口。
 * 骑士只在栅栏里面跑，从北门出去就算练完（confine）。其余的景（茅屋、风车、橡树、小溪、远景……）美术到了按 VILLAGE.decor 摆。
 */
export class Village {
  private readonly objs: Phaser.GameObjects.GameObject[] = [];
  /** 练武场内圈半径（屏幕像素，骑士脚底不能超过）、北门半宽 */
  readonly innerR: number;
  readonly gateHalf: number;

  constructor(private readonly scene: Phaser.Scene, readonly cx: number, readonly cy: number) {
    const S = PIXEL.scale;
    const fence = ART.get('village_px_fence') as unknown as FenceArt | undefined;
    const yard = ART.get('village_px_yard') as unknown as YardArt | undefined;
    this.innerR = ((fence?.radius ?? yard?.radius ?? 275) - 12) * S;
    this.gateHalf = ((fence?.gateWidth ?? 76) / 2 - 12) * S;
    this.build();
  }

  private build(): void {
    const sc = this.scene;
    const S = PIXEL.scale;
    const V = VILLAGE;
    // 草地：大块随机铺满一片（4 块彼此无缝）
    if (sc.textures.exists('village_px_grass')) {
      const tile = (ART.get('village_px_grass')?.frameWidth ?? 128) * S;
      const frames = ART.get('village_px_grass')?.frames ?? 1;
      let seed = 11;
      const rnd = (): number => {
        seed = (Math.imul(seed, 1103515245) + 12345) | 0;
        return (seed >>> 0) / 4294967296;
      };
      for (let y = this.cy - V.groundHalf[1]; y < this.cy + V.groundHalf[1]; y += tile) {
        for (let x = this.cx - V.groundHalf[0]; x < this.cx + V.groundHalf[0]; x += tile) {
          this.objs.push(sc.add.image(x, y, 'village_px_grass', Math.floor(rnd() * frames)).setOrigin(0).setScale(S).setDepth(V.depth.grass));
        }
      }
    } else {
      this.objs.push(sc.add.rectangle(this.cx, this.cy, V.groundHalf[0] * 2, V.groundHalf[1] * 2, 0x5d8a3a).setDepth(V.depth.grass));
    }
    // 练武场：圆形泥地（锚点 = 圆心）
    if (sc.textures.exists('village_px_yard')) {
      this.objs.push(sc.add.image(this.cx, this.cy, 'village_px_yard').setOrigin(...originOf('village_px_yard')).setScale(displayScale(sc, 'village_px_yard')).setDepth(V.depth.yard));
    }
    // 栅栏：一段一帧，摆在 layout[k]（美术像素，相对圆心），前后按第三个数（排序 y）和骑士比
    const fence = ART.get('village_px_fence') as unknown as FenceArt | undefined;
    if (sc.textures.exists('village_px_fence') && fence?.layout) {
      fence.layout.forEach(([x, y, sortY], k) => {
        this.objs.push(
          sc.add.image(this.cx + x * S, this.cy + y * S, 'village_px_fence', k)
            .setOrigin(...originOf('village_px_fence'))
            .setScale(displayScale(sc, 'village_px_fence'))
            .setDepth(ysort(this.cy + sortY * S)),
        );
      });
    }
    // 其余的景：有图才摆
    for (const d of V.decor) {
      if (!sc.textures.exists(d.id)) continue;
      const img = sc.add.sprite(this.cx + d.x, this.cy + d.y, d.id).setOrigin(...originOf(d.id)).setScale(displayScale(sc, d.id));
      img.setDepth(d.depth ?? ysort(this.cy + d.y));
      if (sc.anims.exists(`${d.id}:loop`)) img.play(`${d.id}:loop`);
      this.objs.push(img);
    }
  }

  /** 把骑士关在栅栏里面；北门那一条（|dx| < 门半宽、在北边）可以出去 */
  confine(x: number, y: number, r: number): { x: number; y: number } {
    const dx = x - this.cx;
    const dy = y - this.cy;
    if (dy < 0 && Math.abs(dx) < this.gateHalf - r) return { x, y };
    const d = Math.hypot(dx, dy);
    const max = this.innerR - r;
    if (d <= max) return { x, y };
    // 在北门外面的路上：只能沿着门口那条往北走
    if (dy < -max * 0.9 && Math.abs(dx) < this.gateHalf * 2) return { x: this.cx + Math.max(-(this.gateHalf - r), Math.min(this.gateHalf - r, dx)), y };
    return { x: this.cx + (dx / d) * max, y: this.cy + (dy / d) * max };
  }

  destroy(): void {
    for (const o of this.objs) o.destroy();
    this.objs.length = 0;
  }
}

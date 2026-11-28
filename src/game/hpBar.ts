import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { LiquidFill } from './liquidFill';
import { artBox } from './hudLayout';

type Box = [number, number, number, number];

/** 血条框的图到了才画 */
export function hpArtReady(scene: Phaser.Scene): boolean {
  return scene.textures.exists(UI.hp.frameId);
}

/**
 * 左上角血条（2026-11-27 Jacky 选样图 A「锅炉管」）：心形阀门 + 铜管，玻璃窗里的红液按血量从左往右灌。
 * 掉血时少掉的那截先变浅色留一下再退（看得出这一下掉了多少）；回血时红液慢慢涨；血量低时红液一闪一闪；
 * 液面那一列颜色亮、上下错一格晃；红液里有几个亮点往右流。画法在 LiquidFill（BOSS 血条也用）。
 */
export class HpBar {
  private readonly frame: Phaser.GameObjects.Image;
  private readonly g: Phaser.GameObjects.Graphics;
  /** 玻璃窗里的红液（和 BOSS 血条的绿液共用一套画法，src/game/liquidFill.ts） */
  private readonly fill: LiquidFill;

  constructor(scene: Phaser.Scene) {
    const H = UI.hp;
    const s = PIXEL.scale;
    // 看得见的轮廓贴左上角，留 UI.inset（原来按 H.left / H.top 摆画布）
    const box = artBox(scene, H.frameId);
    const x = UI.inset - box[0];
    const y = UI.inset - box[1];
    this.frame = scene.add.image(x * s, y * s, H.frameId).setOrigin(0).setScale(s);
    this.g = scene.add.graphics();
    const w = (ART.get(H.frameId) as unknown as { window?: Box } | undefined)?.window ?? [52, 22, 85, 10];
    this.fill = new LiquidFill(H);
    this.fill.place(x + w[0], y + w[1], w[2], w[3]);
  }

  /** 四件一起闪（HudPulse）用的主图 */
  get pulseTargets(): Phaser.GameObjects.Image[] {
    return [this.frame];
  }

  setVisible(v: boolean): void {
    this.frame.setVisible(v);
    this.g.setVisible(v);
  }

  update(dt: number, hp: number, maxHp: number): void {
    this.fill.update(dt, hp / Math.max(1, maxHp));
    this.fill.draw(this.g.clear());
  }

  destroy(): void {
    this.frame.destroy();
    this.g.destroy();
  }
}

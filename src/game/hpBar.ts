import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';
import { ART } from './assets';
import { dot } from './pixelDraw';
import { artBox } from './hudLayout';

type Box = [number, number, number, number];

/** 血条框的图到了才画 */
export function hpArtReady(scene: Phaser.Scene): boolean {
  return scene.textures.exists(UI.hp.frameId);
}

/**
 * 左上角血条（2026-11-27 Jacky 选样图 A「锅炉管」）：心形阀门 + 铜管，玻璃窗里的红液按血量从左往右灌。
 * 掉血时少掉的那截先变浅色留一下再退（看得出这一下掉了多少）；回血时红液慢慢涨；血量低时红液一闪一闪；
 * 液面那一列颜色亮、上下错一格晃；红液里有几个亮点往右流。都按美术像素一格格画。
 */
export class HpBar {
  private readonly frame: Phaser.GameObjects.Image;
  private readonly g: Phaser.GameObjects.Graphics;
  private readonly win: Box;
  private readonly x: number;
  private readonly y: number;
  private shown = -1;
  private ghost = -1;
  private ghostWait = 0;
  private t = 0;
  private readonly specks: number[];

  constructor(scene: Phaser.Scene) {
    const H = UI.hp;
    const s = PIXEL.scale;
    // 看得见的轮廓贴左上角，留 UI.inset（原来按 H.left / H.top 摆画布）
    const box = artBox(scene, H.frameId);
    this.x = UI.inset - box[0];
    this.y = UI.inset - box[1];
    this.frame = scene.add.image(this.x * s, this.y * s, H.frameId).setOrigin(0).setScale(s);
    this.g = scene.add.graphics();
    const w = (ART.get(H.frameId) as unknown as { window?: Box } | undefined)?.window ?? [52, 22, 85, 10];
    this.win = [this.x + w[0], this.y + w[1], w[2], w[3]];
    this.specks = Array.from({ length: H.specks.count }, (_, i) => (i + 0.5) / H.specks.count);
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
    const H = UI.hp;
    this.t += dt;
    const frac = Phaser.Math.Clamp(hp / Math.max(1, maxHp), 0, 1);
    if (this.shown < 0) {
      this.shown = frac;
      this.ghost = frac;
    }
    // 掉血：红液马上到位，浅色那截等一下再退；回血：红液往上涨
    if (frac < this.shown) {
      if (this.ghost < this.shown) this.ghost = this.shown;
      this.shown = frac;
      this.ghostWait = H.ghost.delay;
    } else if (frac > this.shown) {
      this.shown = Math.min(frac, this.shown + dt * 0.8);
    }
    if (this.ghost > this.shown) {
      if (this.ghostWait > 0) this.ghostWait -= dt;
      else this.ghost = Math.max(this.shown, this.ghost - H.ghost.drainPerSec * dt);
    } else {
      this.ghost = this.shown;
    }
    this.draw();
  }

  destroy(): void {
    this.frame.destroy();
    this.g.destroy();
  }

  private draw(): void {
    const H = UI.hp;
    const L = H.liquid;
    const g = this.g.clear();
    const [wx, wy, ww, wh] = this.win;
    const n = Math.round(ww * this.shown);
    const ng = Math.round(ww * this.ghost);
    // 浅色那截（刚掉的血）
    for (let x = n; x < ng; x++) for (let y = 0; y < wh; y++) dot(g, wx + x, wy + y, H.ghost.color);
    if (n <= 0) return;
    // 血少时红液一闪一闪
    const lowOn = this.shown < H.low && Math.floor(this.t * H.lowHz * 2) % 2 === 0;
    const body = lowOn ? L.low : L.body;
    for (let y = 0; y < wh; y++) {
      const c = y <= 1 ? L.hi : y >= wh - 2 ? L.lo : body;
      // 液面那一列上下错一格晃
      const wave = Math.round(Math.sin(this.t * 5 + y * 0.9) * 0.6);
      const end = Math.min(ww, Math.max(1, n + wave));
      for (let x = 0; x < end; x++) dot(g, wx + x, wy + y, x === end - 1 && n < ww ? L.edge : c);
    }
    // 往右流的亮点（在红液里循环）
    const sp = H.specks;
    this.specks.forEach((p, i) => {
      const x = Math.floor(((p * ww + this.t * sp.speed * (1 + i * 0.3)) % ww));
      if (x >= n - 2) return;
      const y = 2 + ((i * 5) % Math.max(1, wh - 5));
      dot(g, wx + x, wy + y, sp.color);
    });
  }
}

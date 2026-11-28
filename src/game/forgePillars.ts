import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { PIXEL } from '../data/pixel';
import type { Pillar } from '../rules/forgePillars';
import { snap, ysort } from './lighting';

/** 铁柱正式图的编号（美术出了就用，没出画占位块） */
const ART_ID = 'forge_px_pillar';
const PLACEHOLDER = 'forge_pillar__placeholder';
const BRUSH = 'forge_pillar__seethrough';

/**
 * 锻造室落锤的画面（规则在 src/rules/forgePillars.ts，数在 FORGE.pillar）：
 * 地上的方形阴影（越落越大、越深，按美术像素一格格画，边上一圈网点）；铁柱从画面上方砸下来、压在脚印上、再升回去；
 * 挡住骑士的时候，骑士身边那一圈柱子挖空（边上网点过渡），透过去看得见人（2026-11-28 Jacky：「玩家周围的那个部分的铁锤会透视」）。
 * 铁柱画进每根自己的一张小画布（美术像素大小、放大 2 倍），挖空就在这张画布上擦
 */
export class PillarView {
  private readonly views = new Map<Pillar, Phaser.GameObjects.RenderTexture>();

  constructor(private readonly scene: Phaser.Scene) {}

  private texKey(): string {
    if (this.scene.textures.exists(ART_ID)) return ART_ID;
    if (!this.scene.textures.exists(PLACEHOLDER)) this.makePlaceholder();
    return PLACEHOLDER;
  }

  /**
   * 正式图没到前的占位块（美术像素）：上面一块方形顶面（脚印那么大），下面一截暗的正面，底边一截熏黑的碳渍，1 格黑边。
   * 不画黄黑警示条（2026-11-28 Jacky：中世纪的疯狂机械改造师不会有这种东西，「不符合我们的背景故事」）
   * 宽 = 脚印边长，高 = 顶面 + 正面
   */
  private makePlaceholder(): void {
    const P = FORGE.pillar;
    const w = Math.round((P.half * 2) / PIXEL.scale);
    const top = w;
    const front = Math.round(w * 1.2);
    const h = top + front;
    const g = this.scene.make.graphics({}, false);
    g.fillStyle(0x000000, 1).fillRect(0, 0, w, h);
    g.fillStyle(0x5a5856, 1).fillRect(1, 1, w - 2, top - 1);
    g.fillStyle(0x6e6a66, 1).fillRect(1, 1, w - 2, 2);
    g.fillStyle(0x34302e, 1).fillRect(1, top, w - 2, front - 1);
    g.fillStyle(0x000000, 1).fillRect(1, top, w - 2, 1);
    g.fillStyle(0x1e1c1c, 1).fillRect(1, h - 12, w - 2, 11);
    g.generateTexture(PLACEHOLDER, w, h);
    g.destroy();
  }

  /** 挖空用的笔刷（美术像素）：实心圆，外面 dither 格一圈棋盘格网点 */
  private brush(): string {
    if (this.scene.textures.exists(BRUSH)) return BRUSH;
    const S = FORGE.pillar.seeThrough;
    const R = S.r;
    const g = this.scene.make.graphics({}, false);
    g.fillStyle(0xffffff, 1);
    for (let y = -R; y < R; y++) {
      for (let x = -R; x < R; x++) {
        const d = Math.hypot(x + 0.5, y + 0.5);
        if (d < R - S.dither || (d < R && (x + y) % 2 === 0)) g.fillRect(x + R, y + R, 1, 1);
      }
    }
    g.generateTexture(BRUSH, R * 2, R * 2);
    g.destroy();
    return BRUSH;
  }

  /** 地上的阴影（画在 GameScene 的地面层，每帧清过）：一格格对齐美术像素，外面一圈棋盘格网点 */
  drawShadows(gg: Phaser.GameObjects.Graphics, pillars: readonly Pillar[]): void {
    const P = FORGE.pillar;
    const s = PIXEL.scale;
    for (const p of pillars) {
      const k = p.shadow(P.shadowFrom);
      if (k <= 0) continue;
      const warnK = p.phase === 'warn' ? p.k : p.phase === 'rise' ? 1 - p.k : 1;
      const a = P.shadowAlpha[0] + (P.shadowAlpha[1] - P.shadowAlpha[0]) * warnK;
      const half = Math.max(s, Math.round((P.half * k) / s) * s);
      const x0 = snap(p.x) - half;
      const y0 = snap(p.y) - half;
      gg.fillStyle(0x000000, a).fillRect(x0, y0, half * 2, half * 2);
      // 外面一圈网点（只在格子对角上点一格），边不那么硬
      gg.fillStyle(0x000000, a * 0.6);
      for (let i = 0; i < (half * 2) / s; i += 2) {
        gg.fillRect(x0 + i * s, y0 - s, s, s);
        gg.fillRect(x0 + i * s + s, y0 + half * 2, s, s);
        gg.fillRect(x0 - s, y0 + i * s + s, s, s);
        gg.fillRect(x0 + half * 2, y0 + i * s, s, s);
      }
    }
  }

  /** 每帧：铁柱跟着阶段落下、升起；挡住骑士就挖空骑士那一圈。不在了的清掉 */
  render(pillars: readonly Pillar[], kx: number, ky: number): void {
    const P = FORGE.pillar;
    const s = PIXEL.scale;
    for (const [p, rt] of this.views) {
      if (!pillars.includes(p) || p.phase === 'gone') {
        rt.destroy();
        this.views.delete(p);
      }
    }
    const key = this.texKey();
    const src = this.scene.textures.get(key).getSourceImage();
    const w = src.width as number;
    const h = src.height as number;
    for (const p of pillars) {
      if (p.phase === 'warn' || p.phase === 'gone') continue;
      let rt = this.views.get(p);
      if (!rt) {
        rt = this.scene.add.renderTexture(0, 0, w, h).setOrigin(0.5, 1).setScale(s);
        this.views.set(p, rt);
      }
      const baseY = p.y + P.half;
      const lift = p.lift * P.fallPx;
      rt.setPosition(snap(p.x), snap(baseY - lift)).setDepth(ysort(baseY));
      rt.clear();
      rt.draw(key, 0, 0);
      // 骑士在柱子后面、身子被柱子盖住：挖空骑士身边那一圈
      const top = baseY - lift - h * s;
      const bodyY = ky - P.seeThrough.liftPx;
      const behind = ky < baseY && Math.abs(kx - p.x) < (w * s) / 2 + P.seeThrough.r * s && bodyY > top - P.seeThrough.r * s && bodyY < baseY - lift;
      if (behind) {
        const lx = Math.round((kx - (p.x - (w * s) / 2)) / s);
        const ly = Math.round((bodyY - top) / s);
        const R = P.seeThrough.r;
        rt.erase(this.brush(), lx - R, ly - R);
      }
    }
  }

  destroy(): void {
    for (const rt of this.views.values()) rt.destroy();
    this.views.clear();
  }
}

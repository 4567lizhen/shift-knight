import Phaser from 'phaser';
import { PIXEL } from '../data/pixel';
import { UI } from '../data/hud';

export type PulseKind = 'up' | 'hurt' | 'heat' | 'level';

interface Flash {
  src: Phaser.GameObjects.Image;
  copy: Phaser.GameObjects.Image;
  delay: number;
  t: number;
  sec: number;
  alpha: number;
  blinks: number;
}

/**
 * 四个角的 HUD 一起动（2026-11-27 Jacky：四个 UI「看起来太独立了……不是特别的协调」，方案 C）：
 * 同一件事发生时四件一起反应，像是同一台机器上的几个表头——
 * 升档：一道光从左下档位表出发，依次闪过左上血条、右上连击框、右下经验罐（每件晚 step 秒），档位越高越亮；
 * 挨打：四件同时闪红，整个 HUD 抖一下；过热：四件一起烧成橙红、闪两下，抖得更重；升级：金光从经验罐倒着绕回去。
 * 闪光 = 每件东西自己轮廓的发光副本（整块染色、叠加混合、透明度一格格降），不加框、不挪原图。抖 = HUD 镜头按整个美术像素错开几帧。
 */
export class HudPulse {
  private readonly flashes: Flash[] = [];
  private shakeT = 0;
  private shakeAmp = 0;

  /** targets：按「左下档位、左上血条、右上连击、右下经验」的顺序，每件给它的几张主图（每次闪的时候现取，图换了也跟得上） */
  constructor(
    private readonly scene: Phaser.Scene,
    private readonly targets: () => Phaser.GameObjects.Image[][],
  ) {}

  pulse(kind: PulseKind, gear = 1): void {
    const P = UI.pulse;
    const spec = P[kind];
    const groups = this.targets();
    const order = kind === 'level' ? [3, 2, 1, 0] : [0, 1, 2, 3];
    const together = kind === 'hurt' || kind === 'heat';
    const alpha = kind === 'up' ? P.up.alpha[Math.max(0, Math.min(P.up.alpha.length - 1, gear - 1))] : (spec as { alpha: number }).alpha;
    order.forEach((gi, k) => {
      for (const src of groups[gi] ?? []) {
        if (!src || !src.active || !src.visible) continue;
        const copy = this.scene.add.image(src.x, src.y, src.texture.key, src.frame.name)
          .setOrigin(src.originX, src.originY)
          .setScale(src.scaleX, src.scaleY)
          .setDepth(src.depth + 0.01)
          .setTintFill(spec.color)
          .setBlendMode(Phaser.BlendModes.ADD)
          .setAlpha(0);
        this.flashes.push({ src, copy, delay: together ? 0 : k * P.step, t: 0, sec: spec.sec, alpha, blinks: 'blinks' in spec ? spec.blinks : 1 });
      }
    });
    if ('shake' in spec) {
      this.shakeT = Math.max(this.shakeT, spec.shakeSec);
      this.shakeAmp = Math.max(this.shakeAmp, spec.shake);
    }
  }

  update(dt: number): void {
    for (let i = this.flashes.length - 1; i >= 0; i--) {
      const f = this.flashes[i];
      if (f.delay > 0) {
        f.delay -= dt;
        continue;
      }
      f.t += dt;
      const u = f.t / f.sec;
      if (u >= 1 || !f.src.active) {
        f.copy.destroy();
        this.flashes.splice(i, 1);
        continue;
      }
      // 跟着原图（档位表会抖、会换帧）；亮度一格格降（4 档），过热那种闪两下
      f.copy.setPosition(f.src.x, f.src.y).setFrame(f.src.frame.name).setVisible(f.src.visible);
      const seg = (u * f.blinks) % 1;
      f.copy.setAlpha(f.alpha * Math.ceil((1 - seg) * 4) / 4);
    }
    // 抖：HUD 镜头错开整格（美术像素），越到后面越小
    const cam = this.scene.cameras.main;
    if (this.shakeT > 0) {
      this.shakeT -= dt;
      const s = PIXEL.scale;
      const a = Math.max(0, Math.round(this.shakeAmp * Math.min(1, this.shakeT / 0.1)));
      cam.setScroll((Math.floor(Math.random() * (a * 2 + 1)) - a) * s, (Math.floor(Math.random() * (a * 2 + 1)) - a) * s);
      if (this.shakeT <= 0) {
        this.shakeAmp = 0;
        cam.setScroll(0, 0);
      }
    }
  }

  destroy(): void {
    for (const f of this.flashes) f.copy.destroy();
    this.flashes.length = 0;
    // 场景关掉时镜头已经先销毁了（shutdown 里调到这里），这时候不用复位
    this.scene.cameras?.main?.setScroll(0, 0);
  }
}

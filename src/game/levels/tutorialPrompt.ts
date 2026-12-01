import Phaser from 'phaser';
import { TUTORIAL, TUTORIAL_UI } from '../../data/tutorial';
import { displayScale, originOf } from '../assets';
import { PxText } from '../pixelFont';
import { SpriteOutline } from '../spriteOutline';

/** 头顶画什么：转向（鼠标 + WASD）、长按 Shift、短按 Shift */
export type PromptKind = 'steer' | 'hold' | 'tap';

const g2 = (v: number): number => Math.round(v / 2) * 2;

/** 按教学步骤定头顶画什么：转向那一步 → 鼠标 + WASD；键位写 'HOLD SHIFT' → 长按，'TAP SHIFT' → 短按；别的步骤（自动攻击、出口）不画 */
export function promptKind(stepId: string, key: string | null): PromptKind | null {
  if (stepId === 'steer') return 'steer';
  if (key?.startsWith('HOLD')) return 'hold';
  if (key?.startsWith('TAP')) return 'tap';
  return null;
}

const KEY_IDS = ['ui_tut_key_w', 'ui_tut_key_a', 'ui_tut_key_s', 'ui_tut_key_d'] as const;

/**
 * 教学关骑士头顶的按键提示（TUTORIAL.head）：跟着骑士走，画在世界里。
 * 用屏幕上方木牌那套图（ui_tut_key_shift、ui_tut_mouse、ui_tut_key_w/a/s/d），垫一圈纯黑（UI 统一黑边）；
 * 图是用到时才建（有的图开场时还没加载完），没到时只写键位文字（HOLD SHIFT / TAP SHIFT / MOUSE / WASD）
 */
export class TutorialPrompt {
  private readonly sprites = new Map<string, Phaser.GameObjects.Sprite>();
  private readonly word: PxText;
  private readonly bar: Phaser.GameObjects.Graphics;
  private readonly edges: SpriteOutline[] = [];
  private t = 0;
  private kind: PromptKind | null = null;
  private wordText = '';

  constructor(private readonly scene: Phaser.Scene) {
    const H = TUTORIAL.head;
    this.bar = scene.add.graphics().setDepth(H.depth);
    this.word = new PxText(scene, 0, 0, '', { size: 2, color: TUTORIAL_UI.text, origin: [0, 0.5], shadow: true, font: 'title' });
    this.word.obj.setDepth(H.depth + 0.02).setVisible(false);
  }

  /** 这张图的精灵：建过就用建过的；图还没加载就是 null */
  private sprite(id: string): Phaser.GameObjects.Sprite | null {
    const had = this.sprites.get(id);
    if (had) return had;
    if (!this.scene.textures.exists(id)) return null;
    const s = this.scene.add.sprite(0, 0, id).setOrigin(...originOf(id)).setScale(displayScale(this.scene, id)).setDepth(TUTORIAL.head.depth + 0.02).setVisible(false);
    this.sprites.set(id, s);
    this.edges.push(new SpriteOutline(this.scene, s));
    return s;
  }

  /** 字变了才重排（每帧都 set 会重建字形） */
  private setWord(s: string): void {
    if (s === this.wordText) return;
    this.wordText = s;
    this.word.set(s);
  }

  /**
   * 每帧：x = 骑士贴图中线，top = 贴图顶边（世界坐标）；kind = null 收起来。held / hold = 玩家正按着 Shift、蓄力进度 0–1
   */
  update(dt: number, x: number, top: number, kind: PromptKind | null, held: boolean, hold: number): void {
    const H = TUTORIAL.head;
    if (kind !== this.kind) this.t = 0;
    this.kind = kind;
    this.t += dt;
    const g = this.bar.clear();
    for (const s of this.sprites.values()) s.setVisible(false);
    this.word.obj.setVisible(false);
    const bottom = top - H.gap;
    if (kind === 'steer') {
      const m = this.sprite('ui_tut_mouse');
      const keys = KEY_IDS.map((id) => this.sprite(id));
      if (m && keys.every((k) => k)) {
        // 鼠标两帧来回、WASD 轮着亮（和木牌一样）
        const ks = keys as Phaser.GameObjects.Sprite[];
        const kw = ks[0].displayWidth;
        const h = Math.max(m.displayHeight, ks[0].displayHeight);
        const w = m.displayWidth + 8 + kw * 4 + 2 * 3;
        const x0 = g2(x - w / 2);
        const cy = g2(bottom - h / 2);
        m.setVisible(true).setFrame(Math.floor(this.t * 2.5) % 2).setPosition(g2(x0 + m.displayWidth / 2), cy);
        const lit = Math.floor(this.t * 3) % 4;
        ks.forEach((k, i) => k.setVisible(true).setFrame(i === lit ? 1 : 0).setPosition(g2(x0 + m.displayWidth + 8 + i * (kw + 2) + kw / 2), cy));
      } else this.fallback('MOUSE / WASD', x, bottom);
    } else if (kind === 'hold' || kind === 'tap') {
      const s = this.sprite('ui_tut_key_shift');
      if (!s) this.fallback(kind === 'hold' ? 'HOLD SHIFT' : 'TAP SHIFT', x, bottom);
      else {
        // Shift 键帽 + HOLD / TAP；长按下面一条蓄力条（位置一直留着，长按短按两步键帽不跳）
        let down: boolean;
        let fill = 0;
        if (kind === 'hold') {
          const [on, off] = H.holdDemo;
          const p = this.t % (on + off);
          down = held || p < on;
          fill = held ? hold : p < on ? p / on : 0;
        } else {
          down = held || (this.t * H.tapHz) % 1 < H.tapDownSec * H.tapHz;
        }
        this.setWord(kind === 'hold' ? H.word.hold : H.word.tap);
        this.word.obj.setVisible(true);
        const sw = s.displayWidth;
        const w = sw + H.wordGap + Math.ceil(this.word.width);
        const x0 = g2(x - w / 2);
        const cy = g2(bottom - (H.barH + 4) - s.displayHeight / 2);
        s.setVisible(true).setFrame(down ? 1 : 0).setPosition(g2(x0 + sw / 2), cy);
        this.word.at(x0 + sw + H.wordGap, cy);
        if (kind === 'hold') {
          const by = g2(cy + s.displayHeight / 2 + 4);
          g.fillStyle(0x1a1008, 1).fillRect(x0 - 2, by - 2, sw + 4, H.barH + 4);
          g.fillStyle(TUTORIAL_UI.pip.done, 1).fillRect(x0, by, g2(sw * Math.min(1, Math.max(0, fill))), H.barH);
        }
      }
    }
    for (const e of this.edges) e.sync();
  }

  /** 图没到：只写键位 */
  private fallback(text: string, x: number, bottom: number): void {
    this.setWord(text);
    this.word.obj.setVisible(true);
    this.word.at(g2(x - this.word.width / 2), g2(bottom - 12));
  }

  destroy(): void {
    for (const s of this.sprites.values()) s.destroy();
    for (const e of this.edges) e.destroy();
    this.bar.destroy();
    this.word.obj.destroy();
  }
}

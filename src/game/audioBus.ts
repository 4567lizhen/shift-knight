import Phaser from 'phaser';
import { AUDIO } from './assets';
import { settings } from './settings';

/**
 * 音效统一出口。编号没登记就静音（灰盒阶段大部分都没有）。
 * - 同一编号多个变体时随机挑一个，再加 ±5% 音高；
 * - 同类同时发声上限 6，总上限 24。
 */
export class AudioBus {
  private readonly playing = new Map<string, number>();
  private total = 0;
  private readonly warned = new Set<string>();
  private music: Phaser.Sound.BaseSound | null = null;

  constructor(private readonly scene: Phaser.Scene) {}

  sfx(id: string, opts: { detune?: number; volume?: number } = {}): void {
    const entry = AUDIO.get(id);
    if (!entry || entry.keys.length === 0) {
      if (!this.warned.has(id)) {
        this.warned.add(id);
        console.debug(`[audio] 还没有素材：${id}`);
      }
      return;
    }
    if ((this.playing.get(id) ?? 0) >= 6 || this.total >= 24) return;
    const key = entry.keys[Math.floor(Math.random() * entry.keys.length)];
    if (!this.scene.cache.audio.exists(key)) return;
    const detune = (opts.detune ?? 0) + (Math.random() * 2 - 1) * 85; // ≈ ±5%
    const snd = this.scene.sound.add(key, { volume: (entry.volume ?? 1) * (opts.volume ?? 1) * settings().sfx, detune });
    this.playing.set(id, (this.playing.get(id) ?? 0) + 1);
    this.total++;
    snd.once('complete', () => {
      this.playing.set(id, (this.playing.get(id) ?? 1) - 1);
      this.total--;
      snd.destroy();
    });
    snd.play();
  }

  playMusic(id: string): void {
    const entry = AUDIO.get(id);
    if (!entry || !this.scene.cache.audio.exists(entry.keys[0])) return;
    this.music?.stop();
    this.music = this.scene.sound.add(entry.keys[0], { loop: true, volume: (entry.volume ?? 0.7) * settings().music });
    this.music.play();
  }

  stopMusic(): void {
    this.music?.stop();
    this.music = null;
  }
}

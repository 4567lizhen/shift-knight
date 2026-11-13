import Phaser from 'phaser';
import { AUDIO, type AudioEntry } from './assets';
import { settings } from './settings';

type Snd = Phaser.Sound.NoAudioSound | Phaser.Sound.HTML5AudioSound | Phaser.Sound.WebAudioSound;

/**
 * 音效、旁白、循环音、不分层的曲子的统一出口。编号没登记就静音。
 * - 音效：同一编号多个变体时随机挑一个，再加 ±5% 音高；同类同时发声上限 6，总上限 24。
 * - 旁白：不加随机音高（同一个播报员的声音不能忽高忽低）；同一时间只放一句，优先级高的打断低的，否则跳过。
 * - 循环音：每帧调 setLoop 即可，可以改音高和音量。
 * 声音是挂在全局声音管理器上的，场景关掉时要调 destroy()。
 */
export class AudioBus {
  private readonly playing = new Map<string, number>();
  private total = 0;
  private readonly warned = new Set<string>();
  private music: Snd | null = null;
  private musicBase = 0.7;
  private readonly loops = new Map<string, Snd>();
  private voiceSnd: Snd | null = null;
  private voicePriority = 0;

  constructor(private readonly scene: Phaser.Scene) {}

  private entry(id: string): (AudioEntry & { keys: string[] }) | null {
    const entry = AUDIO.get(id);
    if (!entry || entry.keys.length === 0) {
      if (!this.warned.has(id)) {
        this.warned.add(id);
        console.debug(`[audio] 还没有素材：${id}`);
      }
      return null;
    }
    return entry;
  }

  private pick(entry: AudioEntry & { keys: string[] }): string | null {
    const key = entry.keys[Math.floor(Math.random() * entry.keys.length)];
    return this.scene.cache.audio.exists(key) ? key : null;
  }

  sfx(id: string, opts: { detune?: number; volume?: number } = {}): void {
    const entry = this.entry(id);
    if (!entry) return;
    if ((this.playing.get(id) ?? 0) >= 6 || this.total >= 24) return;
    const key = this.pick(entry);
    if (!key) return;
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

  voice(id: string, priority = 1): void {
    const entry = this.entry(id);
    if (!entry) return;
    if (this.voiceSnd) {
      if (priority <= this.voicePriority) return;
      this.voiceSnd.destroy();
      this.voiceSnd = null;
    }
    const key = this.pick(entry);
    if (!key) return;
    const snd = this.scene.sound.add(key, { volume: (entry.volume ?? 1) * settings().sfx });
    this.voiceSnd = snd;
    this.voicePriority = priority;
    snd.once('complete', () => {
      if (this.voiceSnd === snd) this.voiceSnd = null;
      snd.destroy();
    });
    snd.play();
  }

  /** 循环音：on=false 停止。rate 改音高和速度，volume 是相对清单音量的倍率。 */
  setLoop(id: string, on: boolean, opts: { rate?: number; volume?: number } = {}): void {
    let snd = this.loops.get(id);
    if (!on) {
      if (snd?.isPlaying) snd.stop();
      return;
    }
    const entry = this.entry(id);
    if (!entry) return;
    if (!snd) {
      const key = this.pick(entry);
      if (!key) return;
      snd = this.scene.sound.add(key, { loop: true });
      this.loops.set(id, snd);
    }
    snd.setVolume((entry.volume ?? 1) * (opts.volume ?? 1) * settings().sfx);
    snd.setRate(opts.rate ?? 1);
    if (!snd.isPlaying) snd.play();
  }

  stopLoops(): void {
    for (const s of this.loops.values()) if (s.isPlaying) s.stop();
  }

  /** 不分层的曲子（主菜单、尾声）。清单里 loop: false 的只放一遍。 */
  playMusic(id: string): boolean {
    const entry = AUDIO.get(id);
    const key = entry?.keys[0];
    if (!entry || !key || !this.scene.cache.audio.exists(key)) return false;
    this.stopMusic();
    this.musicBase = entry.volume ?? 0.7;
    this.music = this.scene.sound.add(key, { loop: entry.loop ?? true, volume: this.musicBase * settings().music });
    this.music.play();
    return true;
  }

  /** 设置面板改了音量后调用，让正在放的曲子立刻跟上 */
  applySettings(): void {
    this.music?.setVolume(this.musicBase * settings().music);
  }

  stopMusic(): void {
    this.music?.destroy();
    this.music = null;
  }

  destroy(): void {
    this.stopMusic();
    for (const s of this.loops.values()) s.destroy();
    this.loops.clear();
    this.voiceSnd?.destroy();
    this.voiceSnd = null;
  }
}

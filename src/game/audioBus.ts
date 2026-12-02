import Phaser from 'phaser';
import { AUDIO, type AudioEntry } from './assets';
import { settings } from './settings';
import { SFX_EXACT, SFX_LIMIT } from '../data/audio';

type Snd = Phaser.Sound.NoAudioSound | Phaser.Sound.HTML5AudioSound | Phaser.Sound.WebAudioSound;

/** 每个音频上下文一个音效压缩器（场景重开不重复建） */
const SFX_BUS = new WeakMap<AudioContext, AudioNode>();

/**
 * 音效、旁白、循环音、不分层的曲子的统一出口。编号没登记就静音。
 * - 音效：同一编号多个变体时随机挑一个，再加 ±5% 音高；同类同时发声上限、总上限、最短重触发间隔见 SFX_LIMIT，满了顶掉最老的；
 *   音效经过一个压缩器再出去（只管音效，不压音乐）。
 * - 旁白：不加随机音高（同一个播报员的声音不能忽高忽低）；同一时间只放一句，优先级高的打断低的，否则跳过。
 * - 循环音：每帧调 setLoop 即可，可以改音高和音量。
 * 声音是挂在全局声音管理器上的，场景关掉时要调 destroy()。
 */
export class AudioBus {
  /** 正在响的音效：按编号分组，先来的在前（满了顶掉最前面那个） */
  private readonly playing = new Map<string, Snd[]>();
  private readonly order: { id: string; snd: Snd }[] = [];
  private readonly lastAt = new Map<string, number>();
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

  /** 这个编号有没有素材（给「新声音还没做出来时退回旧声音」用，不会打印缺素材的提示） */
  has(id: string): boolean {
    return (AUDIO.get(id)?.keys.length ?? 0) > 0;
  }

  /** pan：左右声道（-1 全左 … 1 全右；不写 = 正中。群袭的狗嚎从狗来的那一边响） */
  sfx(id: string, opts: { detune?: number; volume?: number; pan?: number } = {}): void {
    const entry = this.entry(id);
    if (!entry) return;
    const now = this.scene.game.loop.time;
    // 同一编号太密就不再起新的（同一帧里的第二声往往听不出来，只会叠成一团）
    if (now - (this.lastAt.get(id) ?? -1e9) < SFX_LIMIT.retriggerMs) return;
    const key = this.pick(entry);
    if (!key) return;
    const list = this.playing.get(id) ?? [];
    if (list.length >= SFX_LIMIT.perId) this.release(list[0]);
    else if (this.order.length >= SFX_LIMIT.total) this.release(this.order[0].snd);
    const detune = (opts.detune ?? 0) + (SFX_EXACT.has(id) ? 0 : (Math.random() * 2 - 1) * 85); // ≈ ±5%；SFX_EXACT 里的不加
    const snd = this.scene.sound.add(key, { volume: (entry.volume ?? 1) * (opts.volume ?? 1) * settings().sfx, detune });
    this.route(snd);
    if (opts.pan) (snd as Phaser.Sound.WebAudioSound).setPan?.(Math.max(-1, Math.min(1, opts.pan)));
    this.lastAt.set(id, now);
    const mine = this.playing.get(id) ?? [];
    mine.push(snd);
    this.playing.set(id, mine);
    this.order.push({ id, snd });
    snd.once('complete', () => this.release(snd));
    snd.play();
  }

  /** 把这个编号正在放的全停掉（零档蓄力提前松手用） */
  stop(id: string): void {
    for (const snd of [...(this.playing.get(id) ?? [])]) this.release(snd);
  }

  /** 一个音效结束或被顶掉：从记账里拿掉并销毁 */
  private release(snd: Snd): void {
    const i = this.order.findIndex((o) => o.snd === snd);
    if (i < 0) return;
    const { id } = this.order[i];
    this.order.splice(i, 1);
    const list = this.playing.get(id);
    if (list) {
      const j = list.indexOf(snd);
      if (j >= 0) list.splice(j, 1);
    }
    snd.destroy();
  }

  /** 把音效接到压缩器上（WebAudio 才有；接不上就照原样直接出去） */
  private route(snd: Snd): void {
    const ws = snd as Phaser.Sound.WebAudioSound & { pannerNode?: AudioNode | null; volumeNode?: AudioNode | null };
    const sm = this.scene.sound as Phaser.Sound.WebAudioSoundManager;
    const ctx = sm.context;
    const out = ws.pannerNode ?? ws.volumeNode;
    if (!ctx || !out) return;
    try {
      let bus = SFX_BUS.get(ctx);
      if (!bus) {
        const c = ctx.createDynamicsCompressor();
        const C = SFX_LIMIT.compressor;
        c.threshold.value = C.threshold;
        c.knee.value = C.knee;
        c.ratio.value = C.ratio;
        c.attack.value = C.attack;
        c.release.value = C.release;
        c.connect(sm.destination);
        SFX_BUS.set(ctx, c);
        bus = c;
      }
      out.disconnect();
      out.connect(bus);
    } catch {
      // 接不上就算了，声音照样从原来的出口出去
    }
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
    for (const o of [...this.order]) this.release(o.snd);
    for (const s of this.loops.values()) s.destroy();
    this.loops.clear();
    this.voiceSnd?.destroy();
    this.voiceSnd = null;
  }
}

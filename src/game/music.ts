import Phaser from 'phaser';
import { MUSIC } from '../data/audio';
import { AUDIO } from './assets';
import { settings } from './settings';

export interface MusicState {
  gear: number;
  heatFrac: number;
  locked: boolean;
  /** 0..1，1 = 正常速度；慢动作时变小 */
  timeScale: number;
  /** 暂停 / 升级弹窗时压低 */
  ducked: boolean;
  /** 大事件时音乐短暂压低（倍数，1 = 不压）。FEEL.juice.duck */
  punchDuck?: number;
}

/**
 * 音乐随档位分层（设计规范「音乐也跟着换挡」）。
 * 直接用 Web Audio：分轨同时起播、各自一个增益，汇总后经过低通滤波、高架均衡、失真，再接到 Phaser 的总音量。
 * - 1 档：鼓 + 贝斯，发闷；2 档：加入其余声部，滤波开一半；3 档：全开；4–5 档：更亮、鼓更响；
 * - 热量 ≥ 85%：轻微失真；过热锁档：只剩鼓；慢动作：再压一层低通。
 * 没有分轨时退化成整曲 + 同样的滤波和失真。
 */
export class MusicEngine {
  private ctx: AudioContext | null = null;
  private sources: AudioBufferSourceNode[] = [];
  private stemGains = new Map<string, GainNode>();
  private filter!: BiquadFilterNode;
  private shelf!: BiquadFilterNode;
  private dryGain!: GainNode;
  private wetGain!: GainNode;
  private master!: GainNode;
  private startAt = 0;
  private bpm = 0;
  private firstBeat = 0;
  private hasStems = false;
  private baseVolume = 0.7;

  constructor(private readonly scene: Phaser.Scene) {}

  start(id: string): boolean {
    this.stop();
    const sm = this.scene.sound as Phaser.Sound.WebAudioSoundManager;
    const entry = AUDIO.get(id);
    if (!entry || !('context' in sm) || !sm.context) return false;
    const ctx = sm.context;
    const stemNames = Object.keys(entry.stems ?? {});
    const buffers = new Map<string, AudioBuffer>();
    for (const name of stemNames) {
      const b = this.scene.cache.audio.get(`${id}:${name}`) as AudioBuffer | undefined;
      if (b) buffers.set(name, b);
    }
    this.hasStems = stemNames.length > 0 && buffers.size === stemNames.length;
    if (!this.hasStems) {
      buffers.clear();
      const whole = entry.keys.length > 0 ? (this.scene.cache.audio.get(entry.keys[0]) as AudioBuffer | undefined) : undefined;
      if (!whole) return false;
      buffers.set('full', whole);
    }

    this.ctx = ctx;
    this.master = ctx.createGain();
    this.baseVolume = entry.volume ?? 0.7;
    this.master.gain.value = this.baseVolume * settings().music;
    this.filter = ctx.createBiquadFilter();
    this.filter.type = 'lowpass';
    this.filter.Q.value = 0.8;
    this.shelf = ctx.createBiquadFilter();
    this.shelf.type = 'highshelf';
    this.shelf.frequency.value = 4000;
    const shaper = ctx.createWaveShaper();
    shaper.curve = makeDistortion(MUSIC.distortionAmount);
    shaper.oversample = '2x';
    this.dryGain = ctx.createGain();
    this.wetGain = ctx.createGain();
    this.wetGain.gain.value = 0;
    const sum = ctx.createGain();

    // 分轨 → 各自增益 → 汇总 → 低通 → 高架 → (干 + 失真湿) → 总增益 → Phaser 总音量
    sum.connect(this.filter);
    this.filter.connect(this.shelf);
    this.shelf.connect(this.dryGain);
    this.shelf.connect(shaper);
    shaper.connect(this.wetGain);
    this.dryGain.connect(this.master);
    this.wetGain.connect(this.master);
    // 接到 Phaser 的总出口（静音节点 → 总音量节点），这样总音量和静音对它同样生效
    this.master.connect(sm.destination);

    const when = ctx.currentTime + 0.06;
    const loopStart = (entry.loopStartMs ?? 0) / 1000;
    for (const [name, buf] of buffers) {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.loop = true;
      src.loopStart = loopStart;
      src.loopEnd = entry.loopEndMs ? Math.min(buf.duration, entry.loopEndMs / 1000) : buf.duration;
      const g = ctx.createGain();
      g.gain.value = name === 'other' ? 0 : 1;
      src.connect(g);
      g.connect(sum);
      src.start(when, loopStart);
      this.sources.push(src);
      this.stemGains.set(name, g);
    }
    this.startAt = when;
    this.bpm = entry.bpm ?? 0;
    this.firstBeat = (entry.firstBeatMs ?? 0) / 1000;
    this.apply({ gear: 1, heatFrac: 0, locked: false, timeScale: 1, ducked: false }, true);
    return true;
  }

  /** 每帧调用，平滑过渡到目标混音 */
  apply(s: MusicState, instant = false): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    const tc = instant ? 0.001 : MUSIC.smoothing;
    const L = MUSIC.layers;
    const gearIdx = Math.min(L.length, Math.max(1, s.gear)) - 1;
    const layer = s.locked ? MUSIC.locked : L[gearIdx];
    const set = (p: AudioParam, v: number) => p.setTargetAtTime(v, t, tc);

    if (this.hasStems) {
      for (const [name, g] of this.stemGains) set(g.gain, layer.stems[name as keyof typeof layer.stems] ?? 1);
    }
    let cutoff = layer.cutoff;
    if (s.timeScale < 0.9) cutoff = Math.min(cutoff, MUSIC.slowmoCutoff);
    if (s.ducked) cutoff = Math.min(cutoff, MUSIC.duckCutoff);
    set(this.filter.frequency, cutoff);
    set(this.shelf.gain, layer.brightDb);
    const wet = !s.locked && s.heatFrac >= MUSIC.distortFrom ? MUSIC.distortWet * ((s.heatFrac - MUSIC.distortFrom) / (1 - MUSIC.distortFrom)) : 0;
    set(this.wetGain.gain, wet);
    set(this.dryGain.gain, 1 - wet * 0.5);
    set(this.master.gain, this.baseVolume * settings().music * (s.punchDuck ?? 1));
  }

  /** 当前在第几拍（小数），没有音乐时返回 null。用于场景物件跟鼓点弹动。 */
  beat(): number | null {
    if (!this.ctx || !this.bpm) return null;
    const t = this.ctx.currentTime - this.startAt - this.firstBeat;
    if (t < 0) return null;
    return (t * this.bpm) / 60;
  }

  /** 停止。fadeSec > 0 时先淡出（换 BOSS 曲、结算时用），淡出期间可以立刻 start 下一首。 */
  stop(fadeSec = 0): void {
    const ctx = this.ctx;
    if (!ctx) return;
    const sources = this.sources;
    const master = this.master;
    this.sources = [];
    this.stemGains.clear();
    this.ctx = null;
    const end = ctx.currentTime + fadeSec;
    if (fadeSec > 0) {
      master.gain.cancelScheduledValues(ctx.currentTime);
      master.gain.setValueAtTime(master.gain.value, ctx.currentTime);
      master.gain.linearRampToValueAtTime(0, end);
    }
    for (const s of sources) {
      try {
        s.stop(end);
      } catch {
        /* 已经停了 */
      }
    }
    const cleanup = () => {
      for (const s of sources) s.disconnect();
      master.disconnect();
    };
    if (fadeSec > 0) window.setTimeout(cleanup, fadeSec * 1000 + 100);
    else cleanup();
  }
}

function makeDistortion(k: number): Float32Array<ArrayBuffer> {
  const n = 1024;
  const curve = new Float32Array(new ArrayBuffer(n * 4));
  for (let i = 0; i < n; i++) {
    const x = (i * 2) / n - 1;
    curve[i] = ((1 + k) * x) / (1 + k * Math.abs(x));
  }
  return curve;
}

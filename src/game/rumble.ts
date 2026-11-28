import Phaser from 'phaser';
import { RUMBLE, type RumbleEvent } from '../data/feel';
import { settings } from './settings';

interface Pulse {
  at?: number;
  ms: number;
  strong: number;
  weak: number;
}

interface Actuator {
  playEffect?: (type: string, params: { startDelay?: number; duration: number; weakMagnitude: number; strongMagnitude: number }) => Promise<unknown>;
}

/**
 * 手柄震动（2026-11-28 打击感第二轮，调研 05 第 6 节）：浏览器 Gamepad API 的 vibrationActuator.playEffect('dual-rumble')，
 * Chrome / Edge / Safari 支持，Firefox 不支持（没有就什么都不做）。强度跟着设置里的 SCREEN SHAKE 滑块一起调（拉到 0 = 不震）。
 * 同时来的只让优先级高的顶掉低的：正在震一个更重要的时，次要的不打断它
 */
export class Rumble {
  private busyUntil = 0;
  private busyPri = 0;

  constructor(private readonly scene: Phaser.Scene) {}

  private actuator(): Actuator | null {
    const pad = this.scene.input.gamepad?.pad1 as unknown as { vibration?: Actuator; pad?: { vibrationActuator?: Actuator } } | undefined;
    if (!pad) return null;
    return pad.vibration ?? pad.pad?.vibrationActuator ?? null;
  }

  play(name: RumbleEvent, scale = 1): void {
    const m = settings().shake * scale;
    if (m <= 0) return;
    const a = this.actuator();
    if (!a?.playEffect) return;
    const E = RUMBLE[name] as { pri: number; pulses: readonly Pulse[] };
    const now = this.scene.time.now;
    if (now < this.busyUntil && E.pri < this.busyPri) return;
    const total = E.pulses.reduce((t, p) => Math.max(t, (p.at ?? 0) + p.ms), 0);
    this.busyUntil = now + total;
    this.busyPri = E.pri;
    // 新的一次震动会顶掉正在震的，所以两段式（升档的「咔哒」）第二段用计时器晚一点再发，不用 startDelay
    const fire = (p: Pulse): void => {
      try {
        void a.playEffect!('dual-rumble', {
          duration: p.ms,
          strongMagnitude: Math.min(1, p.strong * m),
          weakMagnitude: Math.min(1, p.weak * m),
        })?.catch(() => undefined);
      } catch {
        // 不支持就算了
      }
    };
    for (const p of E.pulses) {
      if ((p.at ?? 0) > 0) this.scene.time.delayedCall(p.at!, () => fire(p));
      else fire(p);
    }
  }
}

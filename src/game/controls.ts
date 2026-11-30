import Phaser from 'phaser';
import { UI } from '../data/hud';
import { ShiftInput, type ShiftCommand } from '../rules/shiftInput';
import { pointerLock } from './pointerLock';

type Source = 'mouse' | 'keys' | 'pad';

/** 手柄上当 Shift 用的键：A（0）和右肩键 RB（5） */
const PAD_SHIFT_BUTTONS = new Set([0, 5]);

/**
 * 转向 + 唯一功能键。鼠标、WASD / 方向键、手柄左摇杆同时可用，最后动过的说了算。
 */
export class Controls {
  source: Source = 'keys';
  readonly shift: ShiftInput;
  private readonly keys: Record<'w' | 'a' | 's' | 'd' | 'up' | 'down' | 'left' | 'right', Phaser.Input.Keyboard.Key>;
  private pendingCommands: ShiftCommand[] = [];
  enabled = true;
  /**
   * 鼠标瞄点：相对骑士的偏移（屏幕像素），离骑士最远 UI.steerMouse.radius，按鼠标的移动量挪（锁没锁都一样）。
   * 触屏没有移动量，还是按手指的位置定方向
   */
  private aimX: number = UI.steerMouse.radius;
  private aimY = 0;

  constructor(private readonly scene: Phaser.Scene, holdThreshold: () => number) {
    this.shift = new ShiftInput(holdThreshold);
    const kb = scene.input.keyboard!;
    this.keys = kb.addKeys({
      w: 'W', a: 'A', s: 'S', d: 'D',
      up: 'UP', down: 'DOWN', left: 'LEFT', right: 'RIGHT',
    }) as Controls['keys'];

    // 键盘按住时浏览器会自动连发 keydown：只认第一下。主菜单长按 Shift 开始，进局时手还按着，连发的那些不能算一次新的按下（否则开局就升档）
    kb.on('keydown-SHIFT', (e: KeyboardEvent) => { if (!e.repeat) this.press(); });
    kb.on('keyup-SHIFT', () => this.release());
    scene.input.on('pointermove', () => { this.source = 'mouse'; });
    // 游戏进行中鼠标一动（pointerLock.ts 报移动量，锁没锁都报），按移动量挪瞄点
    pointerLock.onMove = (dx, dy) => {
      this.source = 'mouse';
      this.setAim(this.aimX + dx, this.aimY + dy);
    };
    scene.input.gamepad?.on('down', (_pad: Phaser.Input.Gamepad.Gamepad, button: Phaser.Input.Gamepad.Button) => {
      if (PAD_SHIFT_BUTTONS.has(button.index)) this.press();
    });
    scene.input.gamepad?.on('up', (_pad: Phaser.Input.Gamepad.Gamepad, button: Phaser.Input.Gamepad.Button) => {
      if (PAD_SHIFT_BUTTONS.has(button.index)) this.release();
    });

    // 切出窗口时浏览器收不到 Shift 的松开，按住状态会卡住（2026-11-24 实测：多升一档，回来第一下按键被吞）。失焦、切走标签页就当松手作废
    const drop = (): void => this.cancelHold();
    const ev = scene.game.events;
    ev.on(Phaser.Core.Events.BLUR, drop);
    ev.on(Phaser.Core.Events.HIDDEN, drop);
    scene.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      ev.off(Phaser.Core.Events.BLUR, drop);
      ev.off(Phaser.Core.Events.HIDDEN, drop);
    });
  }

  /** 输入自己的真实时钟：由场景每帧用真实 dt 推进，不受卡帧 / 慢动作影响（否则慢动作期间长按升档会变慢） */
  private clock = 0;

  tick(realDt: number): void {
    this.clock += realDt;
  }

  private now(): number {
    return this.clock;
  }

  private press(): void {
    if (!this.enabled) return;
    this.shift.press(this.now());
  }

  private release(): void {
    if (!this.enabled) {
      this.shift.cancel();
      return;
    }
    const c = this.shift.release(this.now());
    if (c) this.pendingCommands.push(c);
  }

  /** 每帧取出换挡指令 */
  pollShift(): ShiftCommand[] {
    const c = this.enabled ? this.shift.update(this.now()) : null;
    if (c) this.pendingCommands.push(c);
    const out = this.pendingCommands;
    this.pendingCommands = [];
    return out;
  }

  holdProgress(): number {
    return this.shift.progress(this.now());
  }

  /** Shift 已经按住多久（秒，真实时间）；没按住 = 0 */
  heldSec(): number {
    return this.enabled ? this.shift.heldSec(this.now()) : 0;
  }

  /** 这次按住用掉了（连锁斩击先放了）：松手不降档，按到时长照样升档 */
  spendTap(): void {
    this.shift.spend();
  }

  /** Shift 按下了、还没到升档的时长（松手就会降档）：降档保护从这一刻就开始算 */
  pendingTap(): boolean {
    return this.enabled && this.shift.pendingTap;
  }

  /** 瞄点放到 (x, y)（相对骑士），超出半径就拉回圈上 */
  private setAim(x: number, y: number): void {
    const R = UI.steerMouse.radius;
    const d = Math.hypot(x, y);
    const k = d > R ? R / d : 1;
    this.aimX = x * k;
    this.aimY = y * k;
  }

  /** 瞄点放到 angle 方向的圈上（回到游戏时调：接着现在的朝向，方向不跳） */
  aimAlong(angle: number): void {
    const R = UI.steerMouse.radius;
    this.aimX = Math.cos(angle) * R;
    this.aimY = Math.sin(angle) * R;
  }

  /** 返回想要的朝向（弧度），没有输入返回 null（保持当前朝向） */
  targetAngle(knightX: number, knightY: number): number | null {
    const k = this.keys;
    const kx = (k.d.isDown || k.right.isDown ? 1 : 0) - (k.a.isDown || k.left.isDown ? 1 : 0);
    const ky = (k.s.isDown || k.down.isDown ? 1 : 0) - (k.w.isDown || k.up.isDown ? 1 : 0);
    if (kx !== 0 || ky !== 0) this.source = 'keys';

    const pad = this.scene.input.gamepad?.pad1;
    if (pad) {
      const sx = pad.leftStick.x;
      const sy = pad.leftStick.y;
      if (Math.hypot(sx, sy) > 0.35) {
        this.source = 'pad';
        return Math.atan2(sy, sx);
      }
    }

    if (this.source === 'keys') {
      return kx !== 0 || ky !== 0 ? Math.atan2(ky, kx) : null;
    }
    if (this.source === 'mouse') {
      const p = this.scene.input.activePointer;
      if (p.wasTouch) {
        // 触屏：按手指的位置
        const cam = this.scene.cameras.main;
        const wp = cam.getWorldPoint(p.x, p.y);
        this.setAim((wp.x - knightX) * cam.zoom, (wp.y - knightY) * cam.zoom);
      }
      return Math.hypot(this.aimX, this.aimY) > UI.steerMouse.deadZone ? Math.atan2(this.aimY, this.aimX) : null;
    }
    return null;
  }

  cancelHold(): void {
    this.shift.cancel();
    this.pendingCommands = [];
  }
}

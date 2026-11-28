import Phaser from 'phaser';

/**
 * 游戏进行中把鼠标关在画面里（2026-11-27 Jacky：「玩游戏的时候，这个鼠标总是会跑出这个屏幕范围……限制在这个屏幕范围之内，不会跑出去」）。
 * 网页不能直接把系统鼠标框在一块区域里，成熟的做法是 Pointer Lock：浏览器把系统鼠标藏起来、只报移动量，
 * 我们自己记一个虚拟指针，按移动量挪、夹在画面里（游戏进行中本来就不显示鼠标，方向圈代替）。
 * - 进入游戏（GameScene 的鼠标模式切到 game）就锁；暂停、选升级、结算这些要点按钮的时候放开，系统鼠标回来；
 * - 锁要有玩家刚按过键 / 点过鼠标才能上（浏览器规定）：上不了时，玩家下一次在游戏里按键或点鼠标再试；
 * - 玩家按 Esc 或切出窗口，浏览器会强制解锁 → 告诉调用方（自动暂停，免得鼠标又能跑出去、转向乱掉）。
 * 整个游戏一个，跟着画布走。坐标都是游戏画面坐标（1280×720）。
 */
class PointerLock {
  private canvas: HTMLCanvasElement | null = null;
  private game: Phaser.Game | null = null;
  private wanted = false;
  private ourExit = false;
  /** 真的锁上过（只有锁上过再丢掉才算「被强制解锁」；有的浏览器外壳会锁一下马上放开，不能当成玩家按了 Esc） */
  private held = false;
  /** 虚拟指针（画面坐标） */
  x = 0;
  y = 0;
  /** 玩家被浏览器强制解锁的时刻（performance.now）；HUD 用它避开同一下 Esc 又把暂停切回去 */
  lostAt = -1e9;
  /** 被强制解锁时调（自动暂停） */
  onLost: (() => void) | null = null;
  /**
   * 游戏进行中鼠标动了（锁着、或者想锁但浏览器没给锁）：Controls 用来把输入源切成鼠标、按移动量挪瞄点。
   * dx、dy = 这一下的移动量（画面坐标）
   */
  onMove: ((dx: number, dy: number) => void) | null = null;

  attach(game: Phaser.Game): void {
    if (this.game === game || typeof document === 'undefined') return;
    this.game = game;
    this.canvas = game.canvas;
    document.addEventListener('pointerlockchange', () => this.changed());
    document.addEventListener('pointerlockerror', () => { /* 上不了锁：等下一次按键 / 点击再试 */ });
    document.addEventListener('mousemove', (e) => this.moved(e));
    // 想锁但还没锁上（刚才没有玩家操作、被浏览器拒了）：玩家在游戏里一按键、一点鼠标就再试
    const retry = (): void => {
      if (this.wanted && !this.locked) this.request();
    };
    this.canvas.addEventListener('mousedown', retry);
    document.addEventListener('keydown', retry);
  }

  get locked(): boolean {
    return !!this.canvas && document.pointerLockElement === this.canvas;
  }

  /** 游戏进行中 = true（锁上）；菜单、暂停、选升级 = false（放开） */
  setWanted(on: boolean, from?: { x: number; y: number }): void {
    this.wanted = on;
    if (on) {
      if (from && !this.locked) {
        this.x = from.x;
        this.y = from.y;
      }
      this.request();
    } else this.release();
  }

  private request(): void {
    const c = this.canvas;
    if (!c || this.locked || !c.requestPointerLock) return;
    try {
      const r = c.requestPointerLock() as unknown as Promise<void> | undefined;
      // 新版浏览器返回 Promise：被拒（没有玩家操作、刚按过 Esc 的冷却里）时别报未处理的错误
      if (r && typeof r.catch === 'function') r.catch(() => {});
    } catch {
      // 老浏览器直接抛错：同样等下一次再试
    }
  }

  private release(): void {
    if (!this.locked) return;
    this.ourExit = true;
    document.exitPointerLock();
  }

  private changed(): void {
    if (this.locked) {
      this.ourExit = false;
      this.held = true;
      return;
    }
    const had = this.held;
    this.held = false;
    // 锁着的时候不是我们自己放开的（Esc、切窗口）：通知调用方
    if (had && !this.ourExit && this.wanted) {
      this.lostAt = performance.now();
      this.onLost?.();
    }
    this.ourExit = false;
  }

  private moved(e: MouseEvent): void {
    if (!this.canvas || !this.game) return;
    const locked = this.locked;
    if (!locked && !this.wanted) return;
    // 移动量是 CSS 像素，换成画面坐标（画布按整数倍放大显示）
    const rect = this.canvas.getBoundingClientRect();
    const kx = rect.width > 0 ? this.game.scale.width / rect.width : 1;
    const ky = rect.height > 0 ? this.game.scale.height / rect.height : 1;
    const dx = (e.movementX || 0) * kx;
    const dy = (e.movementY || 0) * ky;
    if (locked) {
      this.x = Phaser.Math.Clamp(this.x + dx, 0, this.game.scale.width - 1);
      this.y = Phaser.Math.Clamp(this.y + dy, 0, this.game.scale.height - 1);
    }
    if (dx !== 0 || dy !== 0) this.onMove?.(dx, dy);
  }
}

export const pointerLock = new PointerLock();

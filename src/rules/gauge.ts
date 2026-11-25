/**
 * 左下角「档位 + 热量」表的规则（2026-11-25 Jacky：「做一个热力条和档位的 UI……把这个热力值和档位融合起来，也是要像素画风，要直观炫酷」）。
 * 第一版把档位画成汽车的 H 型换挡槽，被否了：「档位做的不直接。我想要的是那种，就是一条直线代表你的档位，或者说是一个单纯的数字代表档位，
 * 就不要用这种车的这种档位……一点也不直观」。所以现在档位只有两样：一个大数字，和一排直线排开的格子（几档亮几格）。
 * 这里只算「现在该显示哪一帧、每一格什么状态」，不依赖 Phaser：
 * - 热量弧：一圈分段灯，热量每涨一段亮一颗；快过热时亮着的灯在正常色和白色之间闪；
 * - 档位数字：换挡的一瞬间先显示「滚到一半」的那一帧，再落到新数字；过热锁档时显示锁死；
 * - 档位格子：当前是几档就从左亮几格；按住 Shift 蓄力时下一格从下往上涨；还没解锁的档位是封死的；过热锁档时全灭。
 */

/** 热量 0–1 → 亮几颗灯（0 = 全灭；只要有一点热量就亮第一颗；满了才亮最后一颗） */
export function litSegments(heatFrac: number, segments: number): number {
  if (heatFrac <= 0) return 0;
  if (heatFrac >= 1) return segments;
  return Math.max(1, Math.min(segments - 1, Math.ceil(heatFrac * segments)));
}

/**
 * 热量弧该用精灵表的第几帧：前 segments + 1 帧是「亮 0–n 颗」，后 segments + 1 帧是同样的颗数但全白（闪的时候用）。
 */
export function arcFrame(heatFrac: number, segments: number, flash: boolean): number {
  const lit = litSegments(heatFrac, segments);
  return flash && lit > 0 ? segments + 1 + lit : lit;
}

/**
 * 档位数字该用第几帧。帧的顺序：1、1→2、2、2→3、3、3→4、4、4→5、5、锁死、锁死（闪）。
 * rolling：刚换挡、还在滚的那一小会儿；from 是换之前的档位。
 */
export function digitFrame(gear: number, maxFrames: number, opts: { locked: boolean; blink: boolean; rolling: boolean; from: number }): number {
  const lockFrame = maxFrames - 2;
  if (opts.locked) return opts.blink ? lockFrame + 1 : lockFrame;
  const top = (lockFrame - 1) / 2 + 1; // 最高能显示到几档
  const g = Math.max(1, Math.min(top, gear));
  if (opts.rolling && opts.from !== g) {
    const lo = Math.max(1, Math.min(top - 1, Math.min(g, opts.from)));
    return (lo - 1) * 2 + 1;
  }
  return (g - 1) * 2;
}

/** 一格档位的状态 */
export interface GearBar {
  /** lit 亮着；off 没到这一档；sealed 这一档还没解锁 */
  state: 'lit' | 'off' | 'sealed';
  /** 是不是当前档位那一格（最右边亮着的） */
  current: boolean;
  /** 正在蓄力往这一档升：涨了几成（0–1）；别的格子是 0 */
  charge: number;
}

/**
 * 一排档位格子各是什么状态。count 一共几格；gear 当前档位（1 起）；maxGear 解锁到几档；
 * hold 按住 Shift 蓄力的进度 0–1；locked 过热锁档中（全灭，也不蓄力）。
 */
export function gearBars(count: number, gear: number, maxGear: number, hold: number, locked: boolean): GearBar[] {
  const out: GearBar[] = [];
  for (let i = 1; i <= count; i++) {
    if (i > maxGear) out.push({ state: 'sealed', current: false, charge: 0 });
    else if (locked) out.push({ state: 'off', current: false, charge: 0 });
    else if (i <= gear) out.push({ state: 'lit', current: i === gear, charge: 0 });
    else out.push({ state: 'off', current: false, charge: i === gear + 1 ? Math.max(0, Math.min(1, hold)) : 0 });
  }
  return out;
}

/** 蓄力的填充涨到多高（整数个美术像素）：一开始按就至少有 1 像素，蓄满正好填满 */
export function chargeHeight(charge: number, fullPx: number): number {
  if (charge <= 0) return 0;
  return Math.max(1, Math.min(fullPx, Math.round(charge * fullPx)));
}

/**
 * 表后面那只齿轮：按档位一格一格地跳（低档慢，听得出一声声「嘎哒」；高档快到连成一片）。
 * 过热锁档时卡死不动。update 返回这一帧跳了几格，调用方按格数换帧、放声音。
 */
export class CogTicker {
  private acc = 0;

  /** stepsPerSec：1 档到最高档每秒各跳几格 */
  constructor(private readonly stepsPerSec: readonly number[]) {}

  update(dt: number, gear: number, jammed: boolean): number {
    if (jammed || dt <= 0) return 0;
    const rate = this.stepsPerSec[Math.max(0, Math.min(this.stepsPerSec.length - 1, gear - 1))];
    this.acc += rate * dt;
    const n = Math.floor(this.acc);
    this.acc -= n;
    return n;
  }
}

/**
 * 表后齿轮烧红到第几级：热量越过第几道门槛就是第几级（0 = 不红）。分级而不是连续变，像素画里颜色是一档一档换的。
 * 2026-11-25 Jacky：「让这个剑上面的两个齿轮在高档位下转的更快……并且逐渐的发红发热」。
 */
export function heatLevel(heatFrac: number, thresholds: readonly number[]): number {
  let n = 0;
  for (const t of thresholds) if (heatFrac >= t) n++;
  return n;
}

/**
 * 剑变枪的变形进度（2026-11-25 Jacky：4、5 档武器变成突刺时，表上的剑「两侧的剑刃突然向上和向下张开，然后中间伸出一个枪管」）。
 * 进度是「现在播到精灵表的第几帧」：要张开就往最后一帧走，要合上就往第 0 帧走，每秒走 fps 帧；半路反悔就从半路往回走，不跳帧。
 */
export class Morph {
  pos = 0;

  /** 返回这一帧该显示第几帧 */
  update(dt: number, open: boolean, frames: number, fps: number): number {
    const target = open ? Math.max(0, frames - 1) : 0;
    const step = Math.max(0, fps * dt);
    if (this.pos < target) this.pos = Math.min(target, this.pos + step);
    else if (this.pos > target) this.pos = Math.max(target, this.pos - step);
    return Math.round(this.pos);
  }

  /** 完全张开了（最后一帧） */
  isOpen(frames: number): boolean {
    return this.pos >= frames - 1;
  }

  /** 完全合上了（第 0 帧） */
  isClosed(): boolean {
    return this.pos <= 0;
  }
}

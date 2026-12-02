import { steer, wrapAngle } from './geometry';

/**
 * 群袭（2026-12-02 Jacky：第一关加「一群猛犬」逼玩家升档——「当看到一群野狗扑过来的时候，人的本能反应就是躲避」）：
 * 隔一阵，一群怪先在骑士身后那一边嚎一声，过一会儿一只接一只从同一个地方窜出来、一起扑向骑士。
 * 规则层只管：什么时候来、来几只、从哪边来、狗怎么冲刺和跑累；狗嚎和窜出来在 src/game/rush.ts，动法登记在 src/game/enemies/moves.ts。
 * 不依赖 Phaser。数都在 src/data/balance.ts 的 HOUND_RUSH / HOUND。
 */
export interface RushRules {
  /** 这群是什么怪（这一关怪表里的编号） */
  enemy: string;
  /** 普通模式第几秒嚎（开打后的秒数，和界面上的计时一样）；用完就不再来 */
  at: readonly number[];
  /** 无尽模式：at 用完以后每隔几秒再来一群 */
  endlessEvery: number;
  /** 一群几只；无尽模式 at 用完以后每群多 endlessGrow 只，最多 endlessMax 只 */
  size: number;
  endlessGrow: number;
  endlessMax: number;
  /** 嚎完几秒窜出来 */
  warnSec: number;
  /** 窜出来的地方离骑士多远（px）；在骑士跑的方向的正后方左右 behindSpread 弧度以内随机 */
  dist: number;
  behindSpread: number;
  /** 窜出来的那一点离墙至少多远（px），不够就转个方向找 */
  wallMargin: number;
  /** 一只接一只窜出来，间隔几秒；每只在出口附近 scatter px 以内散开 */
  gapSec: number;
  scatter: number;
  /** 窜出来那一下几秒显形完（显形完之前碰不到骑士、也挨不了刀） */
  appearSec: number;
}

/** warn = 嚎；open = 出口定下来、开始裂开（窜出来前 openLead 秒，见 RushClock）；burst = 第一只窜出来 */
export type RushEvent = { kind: 'warn' | 'open' | 'burst'; index: number };

/** 第 i 群（从 0 数）几秒嚎；null = 没有这一群（普通模式 at 用完了） */
export function rushTime(R: RushRules, i: number, endless: boolean): number | null {
  if (i < R.at.length) return R.at[i];
  if (!endless || R.at.length === 0) return null;
  return R.at[R.at.length - 1] + (i - R.at.length + 1) * R.endlessEvery;
}

/** 第 i 群几只 */
export function rushSize(R: RushRules, i: number): number {
  if (i < R.at.length) return R.size;
  return Math.min(R.endlessMax, R.size + (i - R.at.length + 1) * R.endlessGrow);
}

/**
 * 群袭的钟：每帧给这一局的秒数（t）和现在是不是无尽模式，返回这一帧发生的事——嚎（warn）、出口裂开（open）、窜出来（burst）。
 * 已经过了好一阵还没嚎的（调试跳时间、打完 BOSS 接无尽）直接跳过，不一下子补好几群。
 * openLead = 出口提前几秒裂开（2026-12-02 第一关：地上先裂开喷毒泥，喷得最高时第一只窜出来；按出口的图算，夹在 0..warnSec）。
 * 窜出来的时刻不跟着变，还是嚎完 warnSec 秒；0 = 和窜出来同一帧（open 排在 burst 前面）
 */
export class RushClock {
  private next = 0;
  private pending: { kind: 'open' | 'burst'; index: number; at: number }[] = [];
  private readonly lead: number;

  constructor(private readonly R: RushRules, openLead = 0) {
    this.lead = Math.min(R.warnSec, Math.max(0, openLead));
  }

  update(t: number, endless: boolean): RushEvent[] {
    const out: RushEvent[] = [];
    for (;;) {
      const at = rushTime(this.R, this.next, endless);
      if (at === null || t < at) break;
      if (t - at <= this.R.warnSec) {
        out.push({ kind: 'warn', index: this.next });
        const burst = at + this.R.warnSec;
        this.pending.push({ kind: 'open', index: this.next, at: burst - this.lead }, { kind: 'burst', index: this.next, at: burst });
      }
      this.next++;
    }
    while (this.pending.length > 0 && t >= this.pending[0].at) {
      const p = this.pending.shift()!;
      out.push({ kind: p.kind, index: p.index });
    }
    return out;
  }
}

/** 出口裂开那一刻，骑士 lead 秒后大约在哪（照这一刻的速度直线跑）：出口按这一点往后 dist 定，狗窜出来时离骑士还是 dist 左右 */
export function rushAhead(kx: number, ky: number, vx: number, vy: number, lead: number): { x: number; y: number } {
  return { x: kx + vx * lead, y: ky + vy * lead };
}

/** 这一群从哪个方向来：骑士跑的方向的正后方，左右偏 behindSpread 以内（u = 0..1 的随机数） */
export function rushAngle(heading: number, u: number, spread: number): number {
  return wrapAngle(heading + Math.PI + (u * 2 - 1) * spread);
}

/**
 * 窜出来的那一点：从骑士往 angle 方向 dist px。那一点离墙不够 wallMargin（骑士贴着墙跑）就左右轮流转 step 弧度再试，最多转到正对面；
 * 一圈都不够（场地很窄）就用离墙最远的那个方向。clearance(x, y) = 离墙还有多远（场地外是负的）
 */
export function rushOrigin(
  kx: number, ky: number, angle: number, R: Pick<RushRules, 'dist' | 'wallMargin'>,
  clearance: (x: number, y: number) => number, step = Math.PI / 12,
): { x: number; y: number; angle: number } {
  const n = Math.ceil(Math.PI / step) * 2;
  let best = { x: kx, y: ky, angle, c: -Infinity };
  for (let k = 0; k <= n; k++) {
    const a = angle + (k % 2 === 0 ? 1 : -1) * Math.ceil(k / 2) * step;
    const x = kx + Math.cos(a) * R.dist;
    const y = ky + Math.sin(a) * R.dist;
    const c = clearance(x, y);
    if (c >= R.wallMargin) return { x, y, angle: wrapAngle(a) };
    if (c > best.c) best = { x, y, angle: a, c };
  }
  return { x: best.x, y: best.y, angle: wrapAngle(best.angle) };
}

/** 一块矩形（镜头看到的范围）和出口图的四边伸出多少（px，从锚点算） */
export interface ViewRect { x: number; y: number; width: number; height: number }
export interface Extent { l: number; r: number; t: number; b: number }

/**
 * 出口图放在 (x, y) 时离画面最近那条边还有多远（整张图都在画面里 = ≥ 0；伸出去了 = 负的，伸出去多少）。
 * view = 狗窜出来那一刻镜头大约看到的范围；covers = 画面上被界面挡住的几块（屏幕坐标，从画面左上角算：四个角的血条、档位表……），
 * 压在它们底下也算看不见：负的、被挡住多少（和那一块重叠的宽、高取小的）
 */
export function insideBy(view: ViewRect, x: number, y: number, ext: Extent, covers: readonly ViewRect[] = []): number {
  let v = Math.min(x - ext.l - view.x, view.x + view.width - (x + ext.r), y - ext.t - view.y, view.y + view.height - (y + ext.b));
  const x0 = x - ext.l - view.x;
  const x1 = x + ext.r - view.x;
  const y0 = y - ext.t - view.y;
  const y1 = y + ext.b - view.y;
  for (const c of covers) {
    const ox = Math.min(x1, c.x + c.width) - Math.max(x0, c.x);
    const oy = Math.min(y1, c.y + c.height) - Math.max(y0, c.y);
    if (ox > 0 && oy > 0) v = Math.min(v, -Math.min(ox, oy));
  }
  return v;
}

/**
 * 出口尽量出在画面里（2026-12-02 Jacky：骑士竖着跑时镜头往前探，正后方 dist 的出口落在画面外，「尽量出在屏幕里」）：
 * 只在骑士身后那片扇形里挑（center = 嚎那一刻的正后方，左右 behindSpread），离 dist 不变。
 * 从嚎的时候定的 angle 开始，按离它近远一个个试（同一边先试，左右声道不会反）：离墙够、整张出口图在画面里、没被界面挡住（inView ≥ 0）的第一个就用；
 * 扇形里没有能整个放进画面的，就用扇形里离墙够、露出来最多的那个；扇形里一个离墙够的都没有（贴墙），照 rushOrigin 往外转。
 * inView(x, y) = 出口放在这里时离画面边还有多远（insideBy）
 */
export function rushOriginInView(
  kx: number, ky: number, angle: number, center: number,
  R: Pick<RushRules, 'dist' | 'wallMargin' | 'behindSpread'>,
  clearance: (x: number, y: number) => number, inView: (x: number, y: number) => number,
  step = Math.PI / 36,
): { x: number; y: number; angle: number } {
  const n = Math.floor(R.behindSpread / step + 1e-9);
  const cand: number[] = [angle, center - R.behindSpread, center + R.behindSpread];
  for (let j = -n; j <= n; j++) cand.push(center + j * step);
  cand.sort((a, b) => Math.abs(wrapAngle(a - angle)) - Math.abs(wrapAngle(b - angle)));
  let best: { x: number; y: number; angle: number; v: number } | null = null;
  for (const a of cand) {
    const x = kx + Math.cos(a) * R.dist;
    const y = ky + Math.sin(a) * R.dist;
    if (clearance(x, y) < R.wallMargin) continue;
    const v = inView(x, y);
    if (v >= 0) return { x, y, angle: wrapAngle(a) };
    if (!best || v > best.v) best = { x, y, angle: a, v };
  }
  if (best) return { x: best.x, y: best.y, angle: wrapAngle(best.angle) };
  return rushOrigin(kx, ky, angle, R, clearance);
}

/** 猛犬的跑法：冲刺几秒、冲刺速度和转弯（转得比骑士慢，急拐弯会冲过头），跑累以后的速度和转弯；每只速度上下浮动 speedJitter（拉成一串） */
export interface HoundRules {
  sprintSec: number;
  sprintSpeed: number;
  /** 冲刺时每秒最多转几弧度 */
  sprintTurn: number;
  tiredSpeed: number;
  tiredTurn: number;
  speedJitter: number;
}

export interface HoundState {
  /** 'walk' = 刚刷出来还没开始冲（怪的对象会重复用，刷出来时状态是 walk） */
  state: string;
  /** 冲刺还剩几秒 */
  stateT: number;
  /** 现在朝哪边跑 */
  dir: number;
}

/**
 * 猛犬这一帧：更新状态（直接改 s），返回速度。toK = 往骑士的方向；jitter = 这只的速度浮动（-1..1）
 */
export function houndStep(s: HoundState, H: HoundRules, dt: number, toK: number, jitter: number): { vx: number; vy: number; speed: number } {
  if (s.state !== 'sprint' && s.state !== 'tired') {
    s.state = 'sprint';
    s.stateT = H.sprintSec;
    s.dir = toK;
  }
  if (s.state === 'sprint') {
    s.stateT -= dt;
    if (s.stateT <= 0) s.state = 'tired';
  }
  const sprint = s.state === 'sprint';
  s.dir = steer(s.dir, toK, sprint ? H.sprintTurn : H.tiredTurn, dt);
  const speed = (sprint ? H.sprintSpeed : H.tiredSpeed) * (1 + H.speedJitter * jitter);
  return { vx: Math.cos(s.dir) * speed, vy: Math.sin(s.dir) * speed, speed };
}

/**
 * 钻地 BOSS 破土出场的规则（2026-11-29 Jacky：「巨蛇的破土出场需要增加特效以及一个在地上的洞，不然现在的蛇是完完全全从地里面
 * 硬生生一个一个闪现出来的，非常的假。以及巨蛇在出现的时候，应该整个屏幕出现巨大的晃动，并且屏幕上会有天花板上掉下来土渣和碎砖块」）。
 * 只算数，不碰 Phaser；数值在 src/data/burrow.ts 的 BURROW，画在 src/game/burrowFx.ts。距离是屏幕像素、时间是秒。
 */

/** 洞口锁在哪：预警的最后 lockSec 秒洞口不再跟着骑士（地面要裂开，裂纹不能在地上滑）；往前多放「这段时间骑士会跑的路」，破土时还在他前方 ahead 左右 */
export function lockHole(kx: number, ky: number, heading: number, speed: number, ahead: number, lockSec: number): { x: number; y: number } {
  const d = ahead + Math.max(0, speed) * lockSec;
  return { x: kx + Math.cos(heading) * d, y: ky + Math.sin(heading) * d };
}

/** 地上的洞：洞心 + 洞口那个扁椭圆的两个半径 */
export interface Hole {
  x: number;
  y: number;
  rx: number;
  ry: number;
}

export interface RiseSpec {
  /** 刚出洞时沉在洞里多深 */
  depth: number;
  /** 贴地的那一点走到洞口半径的几倍处升到地面（1 = 正好在洞沿上；略大于 1 = 翻过洞沿时还埋着一点点，被洞沿的石头挡着） */
  reach: number;
}

/** 地上一点离洞心多远，按洞口那个扁椭圆算：0 = 洞心，1 = 正好在洞沿上。往哪个方向出洞都一样：到洞沿就是 1 */
export function holeDist(x: number, y: number, hole: Hole): number {
  return Math.hypot((x - hole.x) / hole.rx, (y - hole.y) / hole.ry);
}

/** 贴地的那一点离洞心 d（holeDist）时，还沉在洞里多深：洞心 = depth，到 reach = 0；先快后慢（一头顶出来，再慢慢爬平） */
export function sinkAt(d: number, R: RiseSpec): number {
  if (d <= 0) return R.depth;
  if (d >= R.reach) return 0;
  const k = 1 - d / R.reach;
  return R.depth * k * k;
}

/**
 * 还沉着 sink 的一节，画到屏幕上哪条横线为止（线以下的被地面挡住）。(cx, cy) = 它贴地的那一点（升到地面以后球底在的位置）。
 * - 埋在地下的那一截本来看不见：线就在 cy（它自己的地面线），埋多深藏多少；
 * - 但贴地点还在洞口里面的时候，地下那一截能从洞口看到，一直到洞口前沿（再往下由前洞沿那张图盖住）；
 * - 快到洞沿时（最后 band 那一圈）从「看到洞口前沿」平滑收回「只看到地面线以上」，不突然少一截。
 * 第一版只按洞口前沿裁：洞口两侧的前沿退回洞心那条水平线，横着游出去的体节被齐腰裁掉一半、升完又突然变回整个球
 * （2026-11-29 Jacky：「一个球体的下半部分看不见」）
 */
export function cutLine(cx: number, cy: number, sink: number, hole: Hole, band: number): number {
  if (sink <= 0) return cy;
  const u = Math.max(-1, Math.min(1, (cx - hole.x) / hole.rx));
  const rim = hole.y + hole.ry * Math.sqrt(1 - u * u);
  const w = Math.max(0, Math.min(1, (1 - holeDist(cx, cy, hole)) / band));
  return Math.max(cy, Math.min(rim, cy + sink * w));
}

export interface ShakeSpec {
  /** 预警：震动从 rumbleFrom 涨到 rumbleTo（越来越强，后半段涨得快） */
  rumbleFrom: number;
  rumbleTo: number;
  /** 破土那一下 */
  peak: number;
  /** 破土后先保持 hold 这么强 holdSec 秒，再用 fadeSec 秒收到 0 */
  hold: number;
  holdSec: number;
  fadeSec: number;
}

/**
 * 这一刻屏幕至少要震多强（trauma，位移 = 最大位移 × trauma²）：t 相对破土那一刻（负 = 还在预警），rumbleSec = 预警多长。
 * 破土那一下的峰值由调用方在那一帧直接给（之后自己衰减），这里返回的是「托底」：预警里越来越强，破土后保持一阵再慢慢收
 */
export function shakeFloor(t: number, rumbleSec: number, S: ShakeSpec): number {
  if (t < -rumbleSec) return 0;
  if (t < 0) {
    const k = 1 + t / rumbleSec;
    return S.rumbleFrom + (S.rumbleTo - S.rumbleFrom) * k * k;
  }
  if (t <= S.holdSec) return S.hold;
  const u = (t - S.holdSec) / S.fadeSec;
  return u >= 1 ? 0 : S.hold * (1 - u);
}

export interface FallSpec {
  /** 预警里每秒掉几块：从 rumbleFrom 涨到 rumbleTo */
  rumbleFrom: number;
  rumbleTo: number;
  /** 破土那一下一口气掉多少块 */
  burst: number;
  /** 破土后每秒几块，用 fadeSec 秒减到 0 */
  after: number;
  fadeSec: number;
}

/** 天花板这一刻每秒掉几块（不含破土那一下的一大波）：t 相对破土那一刻 */
export function fallRate(t: number, rumbleSec: number, F: FallSpec): number {
  if (t < -rumbleSec) return 0;
  if (t < 0) return F.rumbleFrom + (F.rumbleTo - F.rumbleFrom) * (1 + t / rumbleSec);
  const u = t / F.fadeSec;
  return u >= 1 ? 0 : F.after * (1 - u);
}

/** 一块飞着 / 落着 / 躺在地上的碎块。x, y = 它正下方的地面那一点，z = 离地多高 */
export interface Chunk {
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  /** 用素材的第几帧（画的时候用） */
  frame: number;
  /** 土渣（很小、不弹、落地就没）还是砖石土块（落地弹一下、躺一会儿） */
  dust: boolean;
  bounced: boolean;
  /** 躺在地上还剩几秒；< 0 = 还在空中 */
  rest: number;
  /** 一开始离地多高（影子按 z / z0 变深） */
  z0: number;
}

export interface ChunkPhysics {
  gravity: number;
  /** 土渣下落的最大速度（飘着落，不越掉越快） */
  dustMaxFall: number;
  /** 第一次落地弹起来的速度比例、落地后水平速度剩多少；砸得比 bounceMin 慢就不弹了 */
  bounce: number;
  bounceMin: number;
  slide: number;
  /** 落地后躺多久（秒，范围） */
  rest: readonly [number, number];
}

/**
 * 所有碎块往前走 dt 秒。land(c, first)：一块砸到地上（first = 第一次着地，之后是弹完落定）。
 * 落定的躺 rest 秒后从数组里拿掉（顺序会变）；土渣一着地就拿掉
 */
export function stepChunks(chunks: Chunk[], dt: number, P: ChunkPhysics, rand: () => number, land?: (c: Chunk, first: boolean) => void): void {
  for (let i = chunks.length - 1; i >= 0; i--) {
    const c = chunks[i];
    let gone = false;
    if (c.rest >= 0) {
      c.rest -= dt;
      gone = c.rest <= 0;
    } else {
      c.x += c.vx * dt;
      c.y += c.vy * dt;
      c.vz -= P.gravity * dt;
      if (c.dust && c.vz < -P.dustMaxFall) c.vz = -P.dustMaxFall;
      c.z += c.vz * dt;
      if (c.z <= 0) {
        c.z = 0;
        if (c.dust) {
          land?.(c, true);
          gone = true;
        } else if (!c.bounced && -c.vz > P.bounceMin) {
          land?.(c, true);
          c.bounced = true;
          c.vz = -c.vz * P.bounce;
          c.vx *= P.slide;
          c.vy *= P.slide;
        } else {
          land?.(c, !c.bounced);
          c.bounced = true;
          c.vx = c.vy = c.vz = 0;
          c.rest = P.rest[0] + (P.rest[1] - P.rest[0]) * rand();
        }
      }
    }
    if (gone) {
      chunks[i] = chunks[chunks.length - 1];
      chunks.pop();
    }
  }
}

export interface EruptSpec {
  /** 往外抛的速度、往上的速度（范围） */
  speed: readonly [number, number];
  up: readonly [number, number];
  /** 从洞口多大的范围里抛出来（占洞口半径的比例） */
  from: number;
  /** 其中多少是土渣 */
  dustFrac: number;
}

/** 破土 / 每出一节：从洞口往四面八方抛 n 块（洞是扁的椭圆：rx, ry）。frames = 砖石土块素材有几帧 */
export function erupt(rand: () => number, hole: Hole, n: number, E: EruptSpec, frames: number): Chunk[] {
  const out: Chunk[] = [];
  for (let i = 0; i < n; i++) {
    const a = rand() * Math.PI * 2;
    const r = Math.sqrt(rand()) * E.from;
    const sp = E.speed[0] + (E.speed[1] - E.speed[0]) * rand();
    const up = E.up[0] + (E.up[1] - E.up[0]) * rand();
    out.push({
      x: hole.x + Math.cos(a) * hole.rx * r,
      y: hole.y + Math.sin(a) * hole.ry * r,
      z: 1,
      vx: Math.cos(a) * sp,
      // 画面是斜着看的：往上、往下抛的距离看着短一些
      vy: Math.sin(a) * sp * (hole.ry / hole.rx),
      vz: up,
      frame: Math.floor(rand() * Math.max(1, frames)),
      dust: rand() < E.dustFrac,
      bounced: false,
      rest: -1,
      z0: 1,
    });
  }
  return out;
}

/** 天花板掉下来的一块：落在 (x, y)，从离地 z 高的地方开始掉（调用方挑的高度要在画面上沿以外） */
export function ceilingChunk(rand: () => number, x: number, y: number, z: number, dustFrac: number, frames: number): Chunk {
  return { x, y, z, vx: 0, vy: 0, vz: -40 * rand(), frame: Math.floor(rand() * Math.max(1, frames)), dust: rand() < dustFrac, bounced: false, rest: -1, z0: z };
}

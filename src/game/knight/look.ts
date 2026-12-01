import { DEG, facingSector, wrapAngle } from '../../rules/geometry';
import { FEEL } from '../../data/feel';
import { KNIGHT_DIRS } from '../../data/sprites';
import { originOf } from '../assets';
import { leanStep, leanTarget } from '../../rules/lean';
import type { GameScene } from '../scenes/GameScene';

export const PARTIAL_POSES = new URLSearchParams(window.location.search).has('partialposes');
/** 对比用（?oldknight）：骑士用回 2026-11-29 之前那几套按档位、按转弯换的姿势（滑行 / 前探 / 冲刺 / 倾身 / 漂移） */
export const OLD_KNIGHT = new URLSearchParams(window.location.search).has('oldknight');
/** 对比用（?noturnpose）：转弯时不换倾身 / 甩尾的图，一直是滑行（2026-11-29 调研：旧姿势 5 档左右摆时每秒换 4.8 次姿势） */
export const NO_TURN_POSE = new URLSearchParams(window.location.search).has('noturnpose');
/** 调试对比用（?dirs4）：骑士只用东、南、西、北四张朝向图，看四向和八向差多少。2026-11-25 Jacky 在考虑要不要改四向 */
export const DIRS4 = new URLSearchParams(window.location.search).has('dirs4');
/** 对比用（?nolean）：骑士贴图不跟着跑的方向和转弯倾斜（FEEL.lean，2026-11-30） */
export const NO_LEAN = new URLSearchParams(window.location.search).has('nolean');

/**
 * 骑士的样子（docs/设计/模块化改造方案.md 第 6 步）：这一帧用哪张朝向图、哪套姿势（滑行 / 缓转倾身 / 急转滑铲 / 停稳的站姿）、
 * 贴图往哪边倾多少。以后换人物、换动画（Jacky 可能请人重画骑士）只换这一块。
 * 骑士的状态（朝向、档位、转弯分级、贴图编号……）还在 GameScene 上，这里读写的都是 this.g 的；方法是原来 GameScene 里的，原样搬过来。
 */
export class KnightLook {
  constructor(private readonly g: GameScene) {}

  /** 8 朝向素材：按朝向换图，接着当前帧号播，步子不断；没有就左右翻转 */
  /** 滑行素材用固定姿势（见 KNIGHT_DIRS.glideStill） */
  knightStill(): boolean {
    return KNIGHT_DIRS.glideStill.enabled && this.g.knightPrefix === KNIGHT_DIRS.glideBob.prefix;
  }

  /** 够快才甩尾：急转 / 掉头并且档位 ≥ driftFromGear（低档转得快、跑得慢，只倾身） */
  sliding(): boolean {
    return (this.g.turn.kind === 'sharp' || this.g.turn.kind === 'uturn') && this.g.drive.gear >= FEEL.turn.driftFromGear;
  }

  /**
   * 骑士这一帧用哪套姿势：按转弯分级和档位，从最合适的往下找第一个有图的前缀（见 KNIGHT_DIRS.poses）。
   * 都没有就返回 null，用原来的滑行图。
   */
  private knightPosePrefix(dirName: string): string | null {
    const P = KNIGHT_DIRS.poses;
    const list: string[] = [];
    if (!NO_TURN_POSE) {
      if (this.g.turn.kind !== 'none') {
        const side = this.g.turn.side > 0 ? 'r' : 'l';
        if (this.sliding()) list.push(P.drift[side]);
        list.push(P.bank[side]);
      } else if (this.g.turn.recover > 0 && this.g.turn.recoverSide !== 0) {
        // 甩尾刚结束：先退回倾身，再回正
        list.push(P.bank[this.g.turn.recoverSide > 0 ? 'r' : 'l']);
      }
    }
    // 正式的移动循环（KNIGHT_DIRS.poses.move）：直行和各档都是它；转弯时照样换缓转倾身 / 急转贴地滑铲
    // （2026-11-30 Jacky：「急转慢转……人物在地上擦地、手撑地转向的这种动画也要同步进来，它是人物手感很重要的一个来源」，图照新滑行重出）
    if (!OLD_KNIGHT && this.poseReady(P.move.prefix)) {
      return list.find((pre) => this.poseReady(pre) && this.g.textures.exists(pre + dirName)) ?? P.move.prefix;
    }
    if (this.g.drive.gear >= P.dashFromGear) list.push(P.dash, P.sprint);
    else if (this.g.drive.gear >= P.sprintFromGear) list.push(P.sprint);
    list.push(P.skate);
    return list.find((pre) => this.poseReady(pre) && this.g.textures.exists(pre + dirName)) ?? null;
  }

  /**
   * 一套姿势要 8 个朝向都有图才启用：只有几个朝向有图时，转个身就在新旧两种画法之间跳。
   * 网址带 ?partialposes 时有一张用一张（美术先出一个朝向的小样，主线接进来看的时候用）。
   */
  private poseReady(prefix: string): boolean {
    if (PARTIAL_POSES) return true;
    let ok = this.g.poseOk.get(prefix);
    if (ok === undefined) {
      ok = KNIGHT_DIRS.names.every((n) => this.g.textures.exists(prefix + n));
      this.g.poseOk.set(prefix, ok);
    }
    return ok;
  }

  /**
   * 清掉骑士排着的动画（起势后面 chain 的循环）。chain 排的第一段在 nextAnim，后面的才在 nextAnimsQueue，两个都要清：
   * stop() 会把排着的那段马上播起来；起势被打断换成另一套时，旧的那段还排在前面，会顶掉新排的循环
   * （2026-11-30 实测：缓转收尾那一下冒出了急转循环的第 5 帧）
   */
  private clearKnightChain(): void {
    this.g.knight.anims.nextAnim = null;
    this.g.knight.anims.nextAnimsQueue.length = 0;
  }

  /** 停骑士的动画，不放出排着的那段 */
  private stopKnightAnim(): void {
    this.clearKnightChain();
    this.g.knight.anims.stop();
  }

  faceKnight(): void {
    if (this.g.knightFacing === null) {
      this.g.knight.setFlipX(Math.cos(this.g.heading) < 0);
      return;
    }
    const n = KNIGHT_DIRS.names.length;
    // 画面朝向 = 行进方向 + 转弯时的超前量（急转时身体先转过去）
    const face = this.g.heading + (this.sliding() ? this.g.turn.lead : 0);
    if (DIRS4) {
      this.g.knightFacing4 = facingSector(face, 4, this.g.knightFacing4, KNIGHT_DIRS.hysteresisDeg * DEG);
      this.g.knightFacing = this.g.knightFacing4 * (n / 4);
    } else {
      this.g.knightFacing = facingSector(face, n, this.g.knightFacing, KNIGHT_DIRS.hysteresisDeg * DEG);
    }
    const dirName = KNIGHT_DIRS.names[this.g.knightFacing];
    const pose = this.knightPosePrefix(dirName);
    // 一次性动作还在播：不换图
    if (this.g.knightClip) {
      if (this.g.knight.anims.isPlaying && this.g.knight.anims.currentAnim?.key === this.g.knightClip) return;
      this.g.knightClip = null;
      this.g.knightTex = '';
    }
    // 零档停稳：刹停的静止姿势（KNIGHT_DIRS.poses.stop），不播滑行循环（2026-11-26 Jacky：停着时不要「原地踏步」）
    const ST = KNIGHT_DIRS.poses.stop;
    // 正式那套停稳时用站姿图（poses.move.stand）；旧姿势（?oldknight）用刹停过渡里的那一帧。
    // 用新滑行时一律是站姿图：停稳那一刻姿势还是缓转 / 急转（转弯刚结束）也不落到旧的刹停图上
    const MV = KNIGHT_DIRS.poses.move;
    const single = !OLD_KNIGHT && this.poseReady(MV.prefix);
    const stopPrefix = single ? MV.stand : ST.prefix;
    if (this.g.kit.stopped() && this.g.textures.exists(stopPrefix + dirName)) {
      const tex = stopPrefix + dirName;
      if (this.g.knightTex !== tex || this.g.knightPhase !== 'stop') {
        this.stopKnightAnim();
        this.g.knight.setTexture(tex, single ? 0 : ST.frame).setOrigin(...originOf(tex));
        this.g.knightTex = tex;
        this.g.knightPhase = 'stop';
        this.g.knightDirLen = dirName.length;
      }
      this.g.knightPose = null;
      return;
    }
    // 换了一套直行姿势（滑行 / 前探 / 冲刺）：先播过渡
    const P = KNIGHT_DIRS.poses;
    const fam = (p: string | null): number => (p === P.skate ? 1 : p === P.sprint ? 2 : p === P.dash ? 3 : 0);
    const from = fam(this.g.knightPose);
    const to = fam(pose);
    if (from && to && from !== to) {
      const clip = to > from ? (to === 2 ? P.shiftUp1 : P.shiftUp2) : to === 1 ? P.shiftDown : null;
      this.g.knightPose = pose;
      if (clip && this.g.playKnightClip(clip)) return;
    }
    const tex = `${pose ?? this.g.knightPrefix}${dirName}`;
    // 倾身分两段：转的时候从浅倾播到全倾并停住（in）；转完回正前退回浅倾（out）
    const isBank = pose === KNIGHT_DIRS.poses.bank.l || pose === KNIGHT_DIRS.poses.bank.r;
    const phase = !isBank ? '' : this.g.turn.kind !== 'none' ? 'in' : 'out';
    if ((tex === this.g.knightTex && phase === this.g.knightPhase) || !this.g.textures.exists(tex)) return;
    const sameFamily = this.g.knightTex.slice(0, this.g.knightTex.length - this.g.knightDirLen) === (pose ?? this.g.knightPrefix) && phase === this.g.knightPhase;
    this.g.knightTex = tex;
    this.g.knightPhase = phase;
    this.g.knightDirLen = dirName.length;
    const key = `${tex}:loop`;
    if (pose === null && this.knightStill()) {
      this.stopKnightAnim();
      this.g.knight.setTexture(tex, KNIGHT_DIRS.glideStill.frame);
    } else if (phase === 'out') {
      this.stopKnightAnim();
      this.g.knight.setTexture(tex, 0);
    } else if (this.g.anims.exists(key)) {
      this.clearKnightChain();
      const intro = `${tex}:intro`;
      if (!sameFamily && this.g.anims.exists(intro)) {
        // 刚进入这套动作：先播一遍过渡帧（比如甩尾的「起甩」），再接循环
        this.g.knight.play(intro);
        this.g.knight.chain(key);
      } else {
        // 同一套姿势只是换朝向：接着原来的帧播，不从头来
        const cur = this.g.knight.anims.currentFrame;
        const total = this.g.anims.get(key).frames.length;
        const inLoop = this.g.knight.anims.currentAnim?.key.endsWith(':loop');
        this.g.knight.play({ key, startFrame: sameFamily && cur && inLoop ? (cur.index - 1) % total : 0 });
      }
    } else {
      this.stopKnightAnim();
      this.g.knight.setTexture(tex, 0);
    }
    this.g.knight.setOrigin(...originOf(tex));
    this.g.knightPose = pose;
  }

  /** 两只滑轮现在在哪（世界坐标）：行进方向的左、右两侧，稍微靠后 */
  /**
   * 骑士贴图这一帧倾多少（FEEL.lean）：往前倾按跑的方向和档位，转弯往弯心倒按转向角速度，弹簧跟过去（转完弯会晃一下回正）。
   * 开场、连锁斩击、灰盒、?nolean 时不倾
   */
  leanAngle(dt: number): number {
    const C = FEEL.lean;
    const dh = wrapAngle(this.g.heading - this.g.leanPrevHeading);
    this.g.leanPrevHeading = this.g.heading;
    if (NO_LEAN || !C.enabled || this.g.intro || this.g.kit.takesOver() || this.g.knightFacing === null) {
      this.g.lean.a = 0;
      this.g.lean.v = 0;
      return 0;
    }
    const rate = dt > 1e-4 ? dh / dt : 0;
    const speedK = this.g.kit.stopped() ? 0 : Math.max(0, this.g.drive.gear) / Math.max(1, this.g.stats.maxGear);
    leanStep(this.g.lean, leanTarget(this.g.heading, rate, speedK, C), dt, C);
    return this.g.lean.a;
  }
}

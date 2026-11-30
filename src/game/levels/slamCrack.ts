import Phaser from 'phaser';
import { FORGE_ENEMY_MOVES as M, SLAM_CRACK } from '../../data/forgeEnemies';
import { DEPTH, ENEMY_GLOW, LIGHTING, PIXEL } from '../../data/pixel';
import { COLORS } from '../../data/placeholders';
import { erupt, stepChunks, type Chunk } from '../../rules/burrow';
import { displayScale, originOf } from '../assets';
import { snap, ysort } from '../lighting';
import { erodeSteps, heatSteps } from '../pixelVariants';
import type { GameScene } from '../scenes/GameScene';
import type { AddLight } from './level';

/**
 * 一种砸裂的样子：裂纹图 crackId、发光层 glowId；中间 hotR（世界像素）以内一直热到砸下去 hold 秒才开始凉；
 * 碎片从 debrisR 以内崩出来、把雾掀开 fog；缝里打光 light。默认是铁人砸地（SLAM_CRACK + FORGE_ENEMY_MOVES.iron）
 */
export interface CrackLook {
  crackId: string;
  glowId: string;
  hotR: number;
  hold: number;
  debrisR: number;
  blowR: number;
  fog: number;
  light: { radius: number; intensity: number };
}

const IRON_LOOK: CrackLook = {
  crackId: SLAM_CRACK.crackId,
  glowId: SLAM_CRACK.glowId,
  hotR: M.iron.puddleR,
  hold: M.iron.puddleSec,
  debrisR: M.iron.slamR * 0.35,
  blowR: M.iron.slamR,
  fog: SLAM_CRACK.fog,
  light: SLAM_CRACK.light,
};

interface Crack {
  x: number;
  y: number;
  /** 砸下去以后过了几秒 */
  t: number;
  crack: Phaser.GameObjects.Sprite;
  glow: Phaser.GameObjects.Sprite | null;
  /** 裂纹最后一帧的铁水冷却贴图（heatSteps），裂开的动画放完才换上 */
  heat: { keys: string[]; dt: number } | null;
  /** 裂开的动画放完的那一刻（秒），之前发光层跟着裂纹换帧 */
  grown: number | null;
  /** 铁水凉完的那一刻；之后裂纹留 scarSec 再淡掉 */
  coldAt: number | null;
  seed: number;
}

/**
 * 第二关：铁人双拳砸地（SLAM_CRACK）。钢板从拳头往外裂开（美术会话出的裂纹几帧），缝里透出底下铁水的光（发光层，画在光照图上面）；
 * 细缝先凉、中间那一滩（伤人的那摊铁水）最后凉，按像素一档档换颜色（pixelVariants.heatSteps）；凉完裂纹留一会儿，从边上一格格淡掉。
 * 同时崩出碎钢片、铆钉和黑灰（抛物线、落地弹一下、躺一会儿淡掉，和破土碎块同一套规则），把蒸汽雾掀开，缝里的铁水往四周打橙光。
 * 图没到（add 返回 false）由调用的地方照旧画冲击环和铁水椭圆
 */
export class SlamCracks {
  private readonly cracks: Crack[] = [];
  private readonly chunks: Chunk[] = [];
  private readonly pool: Phaser.GameObjects.Image[] = [];
  private seed = 0;
  private readonly rand = Math.random;

  constructor(private readonly g: GameScene, private readonly look: CrackLook = IRON_LOOK) {
    // 开场先把最后一帧的冷却图、淡掉的图算好（第一次砸地时现算会卡一下）
    const S = SLAM_CRACK;
    if (!g.textures.exists(look.crackId)) return;
    const last = g.textures.get(look.crackId).frameTotal - 2;
    this.heatFor(last);
    erodeSteps(g, look.crackId, last, S.scarSteps, S.erodeNoise, 0);
  }

  /**
   * 第 frame 帧（裂开动画的最后一帧）缝里铁水的冷却图：中间那一滩热到砸下去 puddleSec 秒（减去裂开动画那一小段），
   * 按 frameDt 取整，每次砸地用同一套（缓存得上）
   */
  private heatFor(frame: number): { keys: string[]; dt: number } | null {
    const S = SLAM_CRACK;
    const L = this.look;
    const g = this.g;
    if (!g.textures.exists(L.glowId)) return null;
    const anim = g.anims.get(`${L.crackId}:loop`);
    const grow = anim ? anim.duration / 1000 : 0;
    const [ox, oy] = originOf(L.glowId);
    const gf = g.textures.getFrame(L.glowId, frame);
    if (!gf) return null;
    return heatSteps(g, L.glowId, frame, S.molten, ox * gf.cutWidth, oy * gf.cutHeight, {
      hotR: L.hotR / PIXEL.scale,
      hold: Math.max(0, Math.round((L.hold - grow) / S.frameDt) * S.frameDt),
      stepSec: S.coolStepSec,
      dt: S.frameDt,
    });
  }

  /** 这里砸了一下：有裂纹图就裂开、冒光、崩碎片，返回 true；没有图返回 false */
  add(x: number, y: number): boolean {
    const S = SLAM_CRACK;
    const L = this.look;
    const g = this.g;
    if (!g.textures.exists(L.crackId)) return false;
    // 裂纹贴在地板上（地面图层之上、所有站着的东西之下，和地板一起被光照压暗）
    const crack = g.add.sprite(snap(x), snap(y), L.crackId, 0).setOrigin(...originOf(L.crackId)).setScale(displayScale(g, L.crackId)).setDepth(-4.95);
    if (g.anims.exists(`${L.crackId}:loop`)) crack.play(`${L.crackId}:loop`);
    const glow = g.textures.exists(L.glowId)
      ? g.add.sprite(snap(x), snap(y), L.glowId, 0).setOrigin(...originOf(L.glowId)).setScale(displayScale(g, L.glowId)).setDepth(LIGHTING.depth + ENEMY_GLOW.depthAboveLighting)
      : null;
    this.cracks.push({ x, y, t: 0, crack, glow, heat: null, grown: null, coldAt: null, seed: ++this.seed });
    // 碎钢片、铆钉、黑灰往外崩
    const P = S.physics;
    const room = P.max - this.chunks.length;
    const frames = g.textures.exists(S.debrisId) ? Math.max(1, g.textures.get(S.debrisId).frameTotal - 1) : 1;
    if (room > 0) {
      const r = L.debrisR;
      for (const c of erupt(this.rand, { x, y, rx: r, ry: r }, Math.min(S.debris.n, room), S.debris, frames)) this.chunks.push(c);
    }
    g.atmosphere?.blow(x, y, L.blowR, L.fog, 1);
    return true;
  }

  update(dt: number): void {
    const S = SLAM_CRACK;
    const g = this.g;
    for (let i = this.cracks.length - 1; i >= 0; i--) {
      const c = this.cracks[i];
      c.t += dt;
      // 裂开的动画放完：发光层换成按像素一档档变凉的那一套（以最后一帧的锚点 = 拳头落点为中心）
      if (c.grown === null && !c.crack.anims.isPlaying) {
        c.grown = c.t;
        if (c.glow) c.heat = this.heatFor(Number(c.crack.frame.name) || 0);
      }
      if (c.glow) {
        if (c.grown === null) {
          c.glow.setFrame(c.crack.frame.name);
        } else {
          const k = c.heat && c.heat.keys.length > 0 ? Math.floor((c.t - c.grown) / c.heat.dt) : Infinity;
          if (!c.heat || k >= c.heat.keys.length) {
            c.glow.destroy();
            c.glow = null;
            c.coldAt = c.t;
          } else {
            c.glow.setTexture(c.heat.keys[k]);
          }
        }
      } else if (c.coldAt === null && c.grown !== null) {
        c.coldAt = c.t;
      }
      // 凉完：裂纹留 scarSec，再 scarFadeSec 从边上一格格淡掉
      if (c.coldAt !== null) {
        const fade = c.t - c.coldAt - S.scarSec;
        if (fade >= S.scarFadeSec) {
          c.crack.destroy();
          this.cracks.splice(i, 1);
          continue;
        }
        if (fade > 0) {
          const keys = erodeSteps(g, this.look.crackId, Number(c.crack.frame.name) || 0, S.scarSteps, S.erodeNoise, 0);
          const s = Math.min(keys.length - 1, Math.floor((fade / S.scarFadeSec) * keys.length));
          if (s >= 0 && keys[s]) c.crack.setTexture(keys[s]);
        }
      }
    }
    stepChunks(this.chunks, dt, S.physics, this.rand);
  }

  /** 地上：碎片落地前的影子、一小串黑灰；碎片本身用一池子图片 */
  drawGround(gg: Phaser.GameObjects.Graphics): void {
    const S = SLAM_CRACK;
    const g = this.g;
    const px = PIXEL.scale;
    const has = g.textures.exists(S.debrisId);
    const frames = has ? Math.max(1, g.textures.get(S.debrisId).frameTotal - 1) : 1;
    const scale = has ? displayScale(g, S.debrisId) : px;
    let used = 0;
    for (const c of this.chunks) {
      if (c.dust || !has) {
        const D = S.soot;
        const n = D.trail[0] + (c.frame % (D.trail[1] - D.trail[0] + 1));
        gg.fillStyle(D.colors[c.frame % D.colors.length], 1);
        for (let i = 0; i < n; i++) gg.fillRect(snap(c.x + ((c.frame * 7 + i * 3) % 3) * px - px), snap(c.y - c.z - i * D.gap), px, px);
        continue;
      }
      if (c.z > 0 && c.z < S.shadow.from) {
        gg.fillStyle(0x000000, S.shadow.alpha * (1 - c.z / S.shadow.from)).fillRect(snap(c.x - 3 * px), snap(c.y - px), 6 * px, 2 * px);
      }
      let im = this.pool[used];
      if (!im) {
        im = g.add.image(0, 0, S.debrisId, 0).setOrigin(0.5, 0.8).setScale(scale);
        this.pool.push(im);
      }
      used++;
      const resting = c.rest >= 0;
      const P = S.physics;
      const alpha = resting && c.rest < P.fadeSec ? Math.ceil((c.rest / P.fadeSec) * 3) / 3 : 1;
      im.setFrame(c.frame % frames)
        .setFlipX(c.frame % 2 === 1)
        .setPosition(snap(c.x), snap(c.y - c.z))
        .setAlpha(alpha)
        .setVisible(true)
        .setDepth(resting ? DEPTH.onGround : ysort(c.y) + 0.0015);
    }
    for (let i = used; i < this.pool.length; i++) this.pool[i].setVisible(false);
  }

  /** 缝里的铁水往四周打橙光：砸下去最亮，跟着凉下去变暗，凉完没有 */
  lights(add: AddLight): void {
    const L = this.look.light;
    const total = this.look.hold + SLAM_CRACK.molten.length * SLAM_CRACK.coolStepSec;
    for (const c of this.cracks) {
      if (c.coldAt !== null) continue;
      const k = Math.max(0, 1 - c.t / total);
      add(c.x, c.y, L.radius * (0.6 + 0.4 * k), COLORS.heat1, L.intensity * k);
    }
  }
}

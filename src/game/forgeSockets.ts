import Phaser from 'phaser';
import { FORGE } from '../data/forge';
import { FEEL } from '../data/feel';
import { COLORS } from '../data/placeholders';
import { PIXEL } from '../data/pixel';
import { FloorSocket, type SocketPhase } from '../rules/forgeSocket';
import { ART } from './assets';
import { snap, ysort } from './lighting';

/** 井口的图：每帧一张，第 0 帧盖着、最后一帧全开（PixelLab 逐帧画的盖板滑开） */
const SOCKET_ID = 'forge_px_socket';

interface View {
  s: FloorSocket;
  base: Phaser.GameObjects.Sprite;
  load: Phaser.GameObjects.Image;
  /** 机关图的高、顶面高（美术像素） */
  h: number;
  top: number;
  /** 升到头以后换成别的东西站在那（制造仓：换成能挨打的怪）：这张图不画 */
  hidden: boolean;
}

/**
 * 锻造室机关井口的画面（规则 src/rules/forgeSocket.ts，数在 FORGE.socket；2026-11-29 Jacky 要的「机关从地面升起来，和地面的材质不冲突」）：
 * - 井口本身是贴在地上的一张图（一圈铁框 + 对开盖板），盖着时就是地板的一格；盖板按帧滑开，露出井。
 * - 机关（现在演示用的是铁柱）从井里升起来：整张图往下挪到井口前沿以下，前沿以下的那截不画（被地板挡住），
 *   所以先看到顶面从前沿后面冒出来、填满井口，再看到正面一截截露出来。顶面还在井里时压暗。
 * - 预警：井口一圈洋红虚线；井开着时井里一点暗红的光。
 */
export class ForgeSockets {
  private readonly views: View[] = [];
  private t = 0;

  constructor(private readonly scene: Phaser.Scene) {}

  /** 有井口的图才摆得了（没有图就什么都不做，返回 null） */
  add(x: number, y: number, loadKey: string): FloorSocket | null {
    const tex = this.scene.textures;
    if (!tex.exists(SOCKET_ID) || !tex.exists(loadKey)) return null;
    const s = new FloorSocket(x, y, FORGE.socket);
    const base = this.scene.add.sprite(snap(x), snap(y), SOCKET_ID, 0).setScale(PIXEL.scale).setDepth(-7.9);
    const src = tex.get(loadKey).getSourceImage();
    const load = this.scene.add.image(0, 0, loadKey, 0).setOrigin(0.5, 1).setScale(PIXEL.scale).setVisible(false);
    this.views.push({ s, base, load, h: load.frame.height, top: FORGE.socket.loads[loadKey]?.top ?? Math.round((src.height as number) / 3), hidden: false });
    return s;
  }

  /** 井口里升起来的那张图换一张 / 换一帧（制造仓炸开、蒸汽陷阱打坏后沉回去用）；顶面高度按新图的 FORGE.socket.loads */
  setLoad(s: FloorSocket, key: string, frame = 0): void {
    const v = this.views.find((q) => q.s === s);
    if (!v || !this.scene.textures.exists(key)) return;
    if (v.load.texture.key !== key) {
      v.load.setTexture(key, frame);
      v.h = v.load.frame.height;
      v.top = FORGE.socket.loads[key]?.top ?? Math.round(v.h / 3);
    } else v.load.setFrame(frame);
  }

  /** 井口里升起来的那张图先不画（升到头换成怪站在那；打坏了收回去时也不画） */
  hideLoad(s: FloorSocket, hide: boolean): void {
    const v = this.views.find((q) => q.s === s);
    if (v) v.hidden = hide;
  }

  /** 机关升到头时脚底站在哪（世界坐标）：井口中线、前沿往上一格 */
  standPoint(s: FloorSocket): { x: number; y: number } | null {
    const v = this.views.find((q) => q.s === s);
    if (!v) return null;
    const lip = this.lip(v);
    return { x: lip.x, y: lip.y - PIXEL.scale };
  }

  /** 拿掉一个井口（地板那一格恢复原样） */
  remove(s: FloorSocket): void {
    const i = this.views.findIndex((q) => q.s === s);
    if (i < 0) return;
    this.views[i].base.destroy();
    this.views[i].load.destroy();
    this.views.splice(i, 1);
  }

  get sockets(): readonly FloorSocket[] {
    return this.views.map((v) => v.s);
  }

  /** 井口那个洞在图里的位置（美术像素）：美术量好写在 manifest 的 open 里，没写就用 FORGE.socket.open */
  private open(): readonly [number, number, number, number] {
    return (ART.get(SOCKET_ID) as { open?: [number, number, number, number] } | undefined)?.open ?? FORGE.socket.open;
  }

  /** 井口前沿（盖板靠近镜头那条边）的世界 y、井口中线的世界 x */
  private lip(v: View): { x: number; y: number } {
    const O = this.open();
    const fr = v.base.frame;
    const sc = PIXEL.scale;
    return { x: snap(v.s.x) - (fr.width * sc) / 2 + ((O[0] + O[2]) / 2) * sc, y: snap(v.s.y) - (fr.height * sc) / 2 + O[3] * sc };
  }

  update(dt: number): { socket: FloorSocket; entered: SocketPhase[] }[] {
    this.t += dt;
    const out: { socket: FloorSocket; entered: SocketPhase[] }[] = [];
    for (const v of this.views) {
      const entered = v.s.update(dt);
      if (entered.length > 0) out.push({ socket: v.s, entered });
    }
    return out;
  }

  render(): void {
    const sc = PIXEL.scale;
    for (const v of this.views) {
      const n = Math.max(1, (ART.get(SOCKET_ID) as { frames?: number } | undefined)?.frames ?? v.base.texture.frameTotal - 1);
      v.base.setFrame(Math.min(n - 1, Math.round(v.s.open * (n - 1))));
      const p = v.s.phase;
      const out = (p === 'rising' || p === 'up' || p === 'lowering') && !v.hidden;
      v.load.setVisible(out);
      if (!out) continue;
      // 藏在地板下面多少（美术像素）：升到头是 0；顶面和井口齐平时是 front；在井底时整个顶面都在前沿以下，一点都看不到
      const front = v.h - v.top;
      const deep = v.top + 2;
      const d = Math.round((1 - v.s.lift) * (front + deep));
      const lip = this.lip(v);
      const baseY = lip.y - sc;
      v.load.setPosition(lip.x, baseY + d * sc).setCrop(0, 0, v.load.width, Math.max(0, v.h - d)).setDepth(ysort(baseY));
      // 顶面还在井里：越深越暗
      const below = Math.max(0, Math.min(1, (d - front) / deep));
      const g = Math.round(255 * (1 - 0.65 * below));
      v.load.setTint(Phaser.Display.Color.GetColor(g, g, g));
    }
  }

  /** 预警：井口那个洞外面一圈洋红虚线，一亮一暗（画在 GameScene 的地面层，每帧清过） */
  drawGround(gg: Phaser.GameObjects.Graphics): void {
    const sc = PIXEL.scale;
    const O = this.open();
    for (const v of this.views) {
      if (v.s.phase !== 'warn') continue;
      const fr = v.base.frame;
      const x0 = snap(v.s.x) - (fr.width * sc) / 2 + O[0] * sc - 6;
      const y0 = snap(v.s.y) - (fr.height * sc) / 2 + O[1] * sc - 6;
      const w = (O[2] - O[0]) * sc + 12;
      const h = (O[3] - O[1]) * sc + 12;
      const on = Math.floor(this.t * (5 + 7 * v.s.k) * 2) % 2 === 0;
      gg.fillStyle(COLORS.danger, (on ? 0.95 : 0.5) * FEEL.telegraph.alphaMul);
      const dash = 12;
      for (let x = x0; x < x0 + w; x += dash * 2) {
        const len = Math.min(dash, x0 + w - x);
        gg.fillRect(x, y0, len, 4).fillRect(x, y0 + h - 4, len, 4);
      }
      for (let y = y0; y < y0 + h; y += dash * 2) {
        const len = Math.min(dash, y0 + h - y);
        gg.fillRect(x0, y, 4, len).fillRect(x0 + w - 4, y, 4, len);
      }
    }
  }

  /** 井开着：井里一点暗红的光往上照（机关升上来以后只剩缝里漏的一点） */
  lights(add: (x: number, y: number, r: number, color: number, k: number) => void): void {
    const L = FORGE.socket.light;
    for (const v of this.views) {
      const o = v.s.open;
      if (o <= 0) continue;
      const lip = this.lip(v);
      // 机关升上来把井口堵住，光就透不出来了
      add(lip.x, lip.y - 40, L.radius, L.color, L.k * o * (1 - 0.85 * v.s.lift) * (0.85 + 0.15 * Math.sin(this.t * 5 + v.s.x)));
    }
  }

  destroy(): void {
    for (const v of this.views) {
      v.base.destroy();
      v.load.destroy();
    }
    this.views.length = 0;
  }
}

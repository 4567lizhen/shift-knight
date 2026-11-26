import Phaser from 'phaser';
import { MAP } from '../../data/map';
import { SHIFT } from '../../data/balance';
import { PIXEL } from '../../data/pixel';
import { UI } from '../../data/hud';
import { PxText } from '../pixelFont';
import { AudioBus } from '../audioBus';
import { RUN, reachable } from '../runState';
import type { MapNode } from '../../rules/runMap';
import type { GameScene } from './GameScene';
import { setCursorMode } from '../cursor';

const S = PIXEL.scale;
const snap = (v: number): number => Math.round(v / S) * S;

/**
 * 世界地图（MAP；2026-11-25 Jacky）：村庄在最下面，机械城堡占满画面，从下往上三层：地下室、熔炉、塔顶。
 * 每一步左右两个关卡选一个（鼠标点、方向键 + 回车、Shift 短按换 / 长按确认），选了就进场。
 * 美术的地图（MAP.bgId）到了就铺图；没到前代码画一个城堡剖面占位（每层一个主色、有边界，参考哈迪斯的分区）。
 */
export class MapScene extends Phaser.Scene {
  private g!: Phaser.GameObjects.Graphics;
  private choices: MapNode[] = [];
  private cursor = 0;
  private holdT: number | null = null;
  private holdFired = false;
  private going = false;
  private t = 0;
  private bus!: AudioBus;
  private knight: Phaser.GameObjects.Image | null = null;
  private nodeAt = new Map<string, { x: number; y: number }>();

  constructor() {
    super('map');
  }

  create(): void {
    setCursorMode(this, 'menu');
    this.going = false;
    this.t = 0;
    this.holdT = null;
    this.bus = new AudioBus(this);
    if (this.bus.has('amb_map')) this.bus.setLoop('amb_map', true, { volume: 0.7 });
    this.events.once('shutdown', () => this.bus.destroy());
    const { width, height } = this.scale;
    this.layoutNodes();
    if (this.textures.exists(MAP.bgId)) this.add.image(0, 0, MAP.bgId).setOrigin(0).setDisplaySize(width, height);
    else this.drawCastle();
    this.g = this.add.graphics();
    // 层名：左边竖着排
    MAP.floors.forEach((f, i) => {
      const y = i === 0 ? MAP.layout.villageY : i === MAP.floors.length - 1 ? MAP.layout.bossY : (MAP.layout.bands[i][0] + MAP.layout.bands[i][1]) / 2;
      new PxText(this, 70, y, f.name, { size: 1, color: f.color, origin: [0, 0.5], shadow: true });
    });
    new PxText(this, width / 2, 34, 'CHOOSE YOUR PATH', { size: 2, color: UI.accent, origin: [0.5, 0.5], shadow: true, font: 'title' });
    const gm = this.scene.get('game') as GameScene | null;
    if (gm && gm.sys.isSleeping() && gm.progression) {
      new PxText(this, width - 70, height - 30, `LV ${gm.progression.level}   HP ${Math.ceil(gm.hp)} / ${gm.stats.maxHp}`, { color: UI.text, origin: [1, 0.5], shadow: true });
    }
    // 骑士在现在的位置
    const cur = this.nodeAt.get(RUN.at);
    const kt = ['knight_px_skate_north', 'knight_px_glide_north', 'knight_px_run_north'].find((k) => this.textures.exists(k));
    if (cur && kt) this.knight = this.add.image(cur.x, cur.y - 6, kt, 0).setOrigin(0.5, 1).setScale(1);
    this.choices = reachable();
    this.cursor = 0;

    const kb = this.input.keyboard!;
    kb.on('keydown-LEFT', () => this.move(-1));
    kb.on('keydown-RIGHT', () => this.move(1));
    kb.on('keydown-A', () => this.move(-1));
    kb.on('keydown-D', () => this.move(1));
    kb.on('keydown-ENTER', () => this.confirm());
    kb.on('keydown-SPACE', () => this.confirm());
    kb.on('keydown-SHIFT', (e: KeyboardEvent) => { if (!e.repeat) { this.holdT = 0; this.holdFired = false; } });
    kb.on('keyup-SHIFT', () => {
      const short = this.holdT !== null && !this.holdFired && this.holdT < SHIFT.holdThresholdSec;
      this.holdT = null;
      if (short) this.move(1);
    });
    this.input.on('pointermove', (p: Phaser.Input.Pointer) => {
      const i = this.pick(p.x, p.y);
      if (i >= 0 && i !== this.cursor) {
        this.cursor = i;
        this.bus.sfx(this.bus.has('sfx_map_hover') ? 'sfx_map_hover' : 'sfx_ui_move', { volume: 0.6 });
      }
    });
    this.input.on('pointerdown', (p: Phaser.Input.Pointer) => {
      const i = this.pick(p.x, p.y);
      if (i >= 0) {
        this.cursor = i;
        this.confirm();
      }
    });
  }

  /** 每个节点画在哪 */
  private layoutNodes(): void {
    const { width } = this.scale;
    const L = MAP.layout;
    const cx = width / 2;
    // 每层有几步：数一下
    const steps = new Map<number, number[]>();
    for (const n of RUN.nodes) {
      if (n.kind === 'start' || n.kind === 'boss') continue;
      const list = steps.get(n.floor) ?? [];
      if (!list.includes(n.step)) list.push(n.step);
      steps.set(n.floor, list);
    }
    for (const n of RUN.nodes) {
      if (n.kind === 'start') this.nodeAt.set(n.id, { x: cx, y: L.villageY });
      else if (n.kind === 'boss') this.nodeAt.set(n.id, { x: cx, y: L.bossY });
      else {
        const list = steps.get(n.floor)!.sort((a, b) => a - b);
        const k = list.indexOf(n.step);
        const [top, bottom] = L.bands[n.floor];
        const y = bottom - ((k + 0.5) / list.length) * (bottom - top);
        this.nodeAt.set(n.id, { x: cx + (n.lane === 0 ? -1 : 1) * L.laneDx * (k % 2 ? 0.8 : 1), y });
      }
    }
  }

  private pick(x: number, y: number): number {
    for (let i = 0; i < this.choices.length; i++) {
      const p = this.nodeAt.get(this.choices[i].id)!;
      if (Math.hypot(x - p.x, y - p.y) < 34) return i;
    }
    return -1;
  }

  private move(d: number): void {
    if (this.going || this.choices.length === 0) return;
    this.cursor = (this.cursor + d + this.choices.length) % this.choices.length;
    this.bus.sfx(this.bus.has('sfx_map_hover') ? 'sfx_map_hover' : 'sfx_ui_move', { volume: 0.6 });
  }

  private confirm(): void {
    if (this.going || this.choices.length === 0) return;
    this.going = true;
    const node = this.choices[this.cursor];
    this.bus.sfx(this.bus.has('sfx_map_select') ? 'sfx_map_select' : 'sfx_ui_confirm');
    RUN.at = node.id;
    RUN.visited.add(node.id);
    // 骑士沿路走过去，然后进场
    const to = this.nodeAt.get(node.id)!;
    if (this.knight) this.tweens.add({ targets: this.knight, x: to.x, y: to.y - 6, duration: 420, ease: 'Sine.easeInOut' });
    this.time.delayedCall(520, () => {
      this.cameras.main.fadeOut(220, 0, 0, 0);
      this.time.delayedCall(240, () => this.go(node));
    });
  }

  private go(node: MapNode): void {
    const game = this.scene.get('game') as GameScene;
    this.bus.stopLoops();
    if (game.sys.isSleeping()) {
      this.scene.stop();
      this.scene.wake('hud');
      this.scene.wake('game', { node });
    } else {
      this.scene.start('game', { node });
    }
  }

  override update(_time: number, delta: number): void {
    const dt = Math.min(delta / 1000, 1 / 20);
    this.t += dt;
    if (this.holdT !== null) {
      this.holdT += dt;
      if (!this.holdFired && this.holdT >= SHIFT.holdThresholdSec) {
        this.holdFired = true;
        this.confirm();
      }
    }
    this.drawNodes();
  }

  /** 节点、路：走过的路实线暗，能去的路点线一闪一闪，选中的那个亮 */
  private drawNodes(): void {
    const g = this.g;
    g.clear();
    const blink = Math.floor(this.t * 4) % 2 === 0;
    // 路
    for (const n of RUN.nodes) {
      const a = this.nodeAt.get(n.id)!;
      for (const id of n.next) {
        const b = this.nodeAt.get(id)!;
        const walked = RUN.visited.has(n.id) && RUN.visited.has(id);
        const open = n.id === RUN.at;
        if (!walked && !open) {
          this.dots(g, a.x, a.y, b.x, b.y, 0x3a3040, 14);
          continue;
        }
        const sel = open && this.choices[this.cursor]?.id === id;
        this.dots(g, a.x, a.y, b.x, b.y, walked ? 0x8a5a30 : sel ? 0xffe6a0 : blink ? 0xe8a93a : 0x8a5a30, walked ? 4 : 8);
      }
    }
    // 节点
    for (const n of RUN.nodes) {
      const p = this.nodeAt.get(n.id)!;
      const i = this.choices.findIndex((c) => c.id === n.id);
      const sel = i === this.cursor && i >= 0;
      const open = i >= 0;
      const done = RUN.visited.has(n.id);
      const floorColor = MAP.floors[Math.min(MAP.floors.length - 1, n.floor)].color;
      const r = n.kind === 'boss' ? 30 : n.kind === 'start' ? 18 : 22;
      this.disc(g, p.x, p.y, r + 4, 0x0a0709);
      this.disc(g, p.x, p.y, r + 2, sel ? 0xffe6a0 : open ? (blink ? floorColor : 0x8a5a30) : done ? 0x5a4030 : 0x2c2430);
      this.disc(g, p.x, p.y, r - 1, done && !open ? 0x221c26 : 0x17121a);
      const ic = sel ? 0xffffff : open ? floorColor : done ? 0x6a5a4a : 0x4a4050;
      this.icon(g, n.kind, p.x, p.y, ic);
      if (sel) {
        // 选中：外面一圈转着的点
        for (let k = 0; k < 12; k++) {
          const a = this.t * 2 + (k / 12) * Math.PI * 2;
          g.fillStyle(0xffe6a0, 1).fillRect(snap(p.x + Math.cos(a) * (r + 12)), snap(p.y + Math.sin(a) * (r + 12)), S, S);
        }
      }
    }
  }

  private dots(g: Phaser.GameObjects.Graphics, x0: number, y0: number, x1: number, y1: number, color: number, gap: number): void {
    const n = Math.max(1, Math.floor(Math.hypot(x1 - x0, y1 - y0) / gap));
    g.fillStyle(color, 1);
    for (let i = 2; i < n - 1; i++) g.fillRect(snap(x0 + ((x1 - x0) * i) / n), snap(y0 + ((y1 - y0) * i) / n), S, S);
  }

  private disc(g: Phaser.GameObjects.Graphics, cx: number, cy: number, r: number, color: number): void {
    g.fillStyle(color, 1);
    for (let dy = -r; dy <= r; dy += S) {
      const hw = Math.floor(Math.sqrt(Math.max(0, r * r - dy * dy)) / S) * S;
      if (hw > 0) g.fillRect(snap(cx) - hw, snap(cy) + dy, hw * 2, S);
    }
  }

  /** 节点图标：普通关两把交叉的剑、精英关骷髅、BOSS 王冠、村庄小房子 */
  private icon(g: Phaser.GameObjects.Graphics, kind: MapNode['kind'], cx: number, cy: number, c: number): void {
    g.fillStyle(c, 1);
    const px = (x: number, y: number, w = 1, h = 1): void => {
      g.fillRect(snap(cx) + x * S, snap(cy) + y * S, w * S, h * S);
    };
    if (kind === 'fight') {
      for (let i = -4; i <= 4; i++) {
        px(i, i);
        px(i, -i);
      }
      px(-5, 3, 3, 1);
      px(3, 3, 3, 1);
    } else if (kind === 'elite') {
      px(-3, -4, 7, 1);
      px(-4, -3, 9, 4);
      px(-3, 1, 7, 2);
      px(-2, 3, 5, 1);
      g.fillStyle(0x17121a, 1);
      px(-3, -2, 2, 2);
      px(2, -2, 2, 2);
      px(0, 1, 1, 1);
    } else if (kind === 'boss') {
      px(-6, 0, 13, 3);
      px(-6, -4, 1, 4);
      px(-2, -6, 1, 6);
      px(2, -6, 1, 6);
      px(6, -4, 1, 4);
      px(0, -8, 1, 2);
    } else {
      px(-4, -1, 9, 5);
      px(-3, -2, 7, 1);
      px(-2, -3, 5, 1);
      px(-1, -4, 3, 1);
      g.fillStyle(0x17121a, 1);
      px(-1, 1, 2, 3);
    }
  }

  /** 没有美术地图时：一个城堡剖面。天、远山、城墙、三层（每层一个主色的光）、窗、塔顶，最下面是村庄 */
  private drawCastle(): void {
    const { width, height } = this.scale;
    const g = this.add.graphics();
    const r = (x: number, y: number, w: number, h: number, c: number, a = 1): void => {
      g.fillStyle(c, a).fillRect(snap(x), snap(y), snap(w), snap(h));
    };
    // 天：一段段的夜色
    const sky = [0x0b0912, 0x100c18, 0x15101f, 0x1b1426, 0x23192c];
    sky.forEach((c, i) => r(0, (i * height) / sky.length, width, height / sky.length + 2, c));
    // 星
    let seed = 7;
    const rnd = (): number => {
      seed = (Math.imul(seed, 1103515245) + 12345) | 0;
      return (seed >>> 0) / 4294967296;
    };
    for (let i = 0; i < 90; i++) r(rnd() * width, rnd() * height * 0.6, 2, 2, 0x5a5070, 0.6 + rnd() * 0.4);
    // 城堡主体
    const L = MAP.layout;
    const left = 250;
    const right = width - 250;
    r(left - 6, 150, right - left + 12, 480, 0x0a0709);
    r(left, 156, right - left, 470, 0x1d1822);
    // 塔：中间高塔 + 两边小塔
    r(width / 2 - 70, 40, 140, 130, 0x0a0709);
    r(width / 2 - 64, 46, 128, 124, 0x241d2a);
    r(width / 2 - 12, 10, 24, 40, 0x0a0709);
    for (const x of [left - 30, right - 30]) {
      r(x, 120, 60, 80, 0x0a0709);
      r(x + 4, 126, 52, 74, 0x221c28);
    }
    // 三层的分区：每层一块主色的底光 + 黄铜分隔线
    for (let f = 1; f < MAP.floors.length - 1; f++) {
      const [top, bottom] = L.bands[f];
      r(left, top - 40, right - left, bottom - top + 80, MAP.floors[f].color, 0.07);
      r(left, bottom + 40, right - left, 4, 0x8a5a30);
      r(left, bottom + 44, right - left, 2, 0x0a0709);
    }
    r(left, 200, right - left, 4, 0x8a5a30);
    r(width / 2 - 64, 46, 128, 124, MAP.floors[MAP.floors.length - 1].color, 0.12);
    // 窗：暖光的小方块
    for (let i = 0; i < 46; i++) {
      const x = left + 20 + rnd() * (right - left - 40);
      const y = 170 + rnd() * 440;
      r(x, y, 6, 10, 0x0a0709);
      r(x + 2, y + 2, 2, 6, rnd() < 0.6 ? 0xe8a93a : 0x7cff4f, 0.8);
    }
    // 齿轮（借档位表的齿轮图）
    if (this.textures.exists('hud_px_gauge_cog')) {
      this.add.image(left + 40, 300, 'hud_px_gauge_cog').setScale(S).setAlpha(0.5);
      this.add.image(right - 50, 420, 'hud_px_gauge_cog').setScale(S).setAlpha(0.4);
    }
    // 村庄：地面 + 几间小屋
    r(0, 630, width, 90, 0x1a1410);
    r(0, 628, width, 2, 0x3a2a1a);
    for (let i = 0; i < 9; i++) {
      const x = 120 + i * 130 + (i % 2) * 20;
      if (Math.abs(x - width / 2) < 90) continue;
      const y = 650 + (i % 3) * 14;
      r(x, y, 46, 30, 0x2a1e16);
      for (let k = 0; k < 6; k++) r(x - 4 + k * 4, y - 4 - k * 4, 54 - k * 8, 4, 0x4a2a1a);
      r(x + 18, y + 10, 8, 10, 0xe8a93a, 0.85);
    }
    // 城门
    r(width / 2 - 30, 586, 60, 44, 0x0a0709);
  }
}

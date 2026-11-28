// 第二关锻造室 THE FORGE（2026-11-28 Jacky：「地形：由长方形拼接而成的钢铁锻造室，四周重型机器一直在工作，生产改造怪物的各种材料和部件。
// 特色：会影响人物和怪物方向的地面传送带，时不时从天而降砸飞骑士和敌人的重型锻造锤，从天花板喷射会遮挡视野的泄露蒸汽炉」）。
// 规则在 src/rules/forge.ts、src/rules/arenaShape.ts、src/rules/flowField.ts。数全是假设，没试玩。
// 坐标：世界像素，相对场地中心（游戏里加上 WORLD.cx / cy），y 向下。示意图在 review/美术样张/锻造室/锻造室_场地布局_三选一.png。
import type { Rect } from '../rules/arenaShape';
import type { BeltDef, HammerCfg, HammerDef, SteamCfg, SteamDef } from '../rules/forge';

const R = (x0: number, y0: number, x1: number, y1: number): Rect => ({ x0, y0, x1, y1 });

export interface ForgeLayout {
  /** 能走的长方形（并集） */
  rects: readonly Rect[];
  /** 挖掉、不能走的块 */
  holes: readonly Rect[];
  /** 骑士开局站哪儿 */
  start: readonly [number, number];
  belts: readonly BeltDef[];
  hammers: readonly HammerDef[];
  steam: readonly SteamDef[];
}

/**
 * 三个布局（2026-11-28 提给 Jacky 三选一，还没定；面积都和第一关的圆差不多，约 2400 万平方像素）。
 * A 风车形错位拼接（推荐）：主厅 + 四个工段各贴主厅一角错开；每个工段一条传送带，尽头正对一台锤。
 * B 十字形：中间方厅 + 四条宽走廊，走廊尽头是死角。
 * C 回字形：绕着中间一座大熔炉跑圈（熔炉是第二关会话加的，Jacky 原话里没有）。
 */
export const FORGE_LAYOUTS: Record<'A' | 'B' | 'C', ForgeLayout> = {
  A: {
    rects: [R(-2000, -1400, 2000, 1400), R(-2000, -2600, 400, -1400), R(2000, -1400, 3400, 1200), R(-400, 1400, 2000, 2600), R(-3400, -1200, -2000, 1400)],
    holes: [],
    start: [0, 300],
    belts: [
      { x0: -1700, y0: -2100, x1: 0, y1: -1910, dir: 'E' },
      { x0: 2600, y0: -1100, x1: 2790, y1: 500, dir: 'S' },
      { x0: 0, y0: 1910, x1: 1700, y1: 2100, dir: 'W' },
      { x0: -2790, y0: -500, x1: -2600, y1: 1100, dir: 'N' },
    ],
    hammers: [{ x: 250, y: -2005 }, { x: 2695, y: 760 }, { x: -250, y: 2005 }, { x: -2695, y: -760 }, { x: 900, y: -500 }, { x: -900, y: 500 }],
    steam: [
      { x: -1600, y: -1000 }, { x: 1600, y: 1000 }, { x: 1500, y: -1050 }, { x: -1500, y: 1050 },
      { x: 3000, y: -1100 }, { x: -3000, y: 1100 }, { x: 1500, y: 2300 }, { x: -1500, y: -2300 },
    ],
  },
  B: {
    rects: [R(-1300, -1300, 1300, 1300), R(-1100, -3300, 1100, -1300), R(-1100, 1300, 1100, 3300), R(-3500, -1000, -1300, 1000), R(1300, -1000, 3500, 1000)],
    holes: [],
    start: [0, 300],
    belts: [
      { x0: -95, y0: -3000, x1: 95, y1: -1500, dir: 'S' },
      { x0: -95, y0: 1500, x1: 95, y1: 3000, dir: 'N' },
      { x0: -3200, y0: -95, x1: -1500, y1: 95, dir: 'E' },
      { x0: 1500, y0: -95, x1: 3200, y1: 95, dir: 'W' },
    ],
    hammers: [{ x: 0, y: -1250 }, { x: 0, y: 1250 }, { x: -1250, y: 0 }, { x: 1250, y: 0 }],
    steam: [{ x: -800, y: -2900 }, { x: 800, y: 2900 }, { x: -3100, y: 700 }, { x: 3100, y: -700 }, { x: -900, y: -900 }, { x: 900, y: 900 }],
  },
  C: {
    rects: [R(-3000, -2200, 3000, 2200)],
    holes: [R(-1000, -600, 1000, 600)],
    start: [-1300, 1500],
    belts: [
      { x0: -95, y0: -2000, x1: 95, y1: -800, dir: 'S' },
      { x0: -95, y0: 800, x1: 95, y1: 2000, dir: 'N' },
      { x0: -2800, y0: -95, x1: -1200, y1: 95, dir: 'E' },
      { x0: 1200, y0: -95, x1: 2800, y1: 95, dir: 'W' },
    ],
    hammers: [{ x: -1550, y: -1150 }, { x: 1550, y: -1150 }, { x: -1550, y: 1150 }, { x: 1550, y: 1150 }],
    steam: [{ x: -2500, y: -1700 }, { x: 2500, y: -1700 }, { x: -2500, y: 1700 }, { x: 2500, y: 1700 }, { x: -600, y: -1500 }, { x: 600, y: 1500 }],
  },
};

export const FORGE = {
  /** 用哪个布局（Jacky 选了以后改这里；网址 ?forge=B 临时换） */
  layout: 'A' as 'A' | 'B' | 'C',
  /**
   * 传送带：站上去的骑士和怪都被往箭头方向带，只加速度、不改朝向。
   * speed 定在 1 档（150）和 2 档（210）之间：1 档逆着走只剩 30、几乎走不动；4 档（360）逆着走只慢三分之一。boss：BOSS 带不带
   */
  belt: { speed: 120, boss: false },
  /**
   * 锻造锤：固定落点（地上一块铁砧），平时吊在半空。每台各自等 idle 秒 → 预警 warnSec（洋红虚线圈 + 链条声）→ 砸下 dropSec → 停 holdSec → 升回 riseSec。
   * 砸到底那一刻：半径 radius 内骑士吃 knightDamage（照常有受伤后的无敌时间）、怪吃 enemyDamage，都按爆炸的方式掀飞（launchMul 乘在爆炸力度上）。
   * hang：吊在最高处时锤头在铁砧上方多少屏幕像素（画的时候往上挪）。
   * knightKnock：骑士被砸飞的初速（px/s，背离锤心），knockDecay：每秒衰减（越大停得越快；初速 / 衰减 ≈ 飞多远，约 190 px）
   */
  hammer: {
    idle: [5, 9], first: [2, 8], warnSec: 1.0, dropSec: 0.12, holdSec: 0.45, riseSec: 1.1,
    radius: 150, knightDamage: 20, enemyDamage: 90, launchMul: 0.9, hang: 220, knightKnock: 1150, knockDecay: 6,
  } satisfies HammerCfg & Record<string, unknown>,
  /**
   * 蒸汽炉：天花板上固定几处。每处等 idle 秒 → 嘶嘶响、冒小股汽 hissSec → 喷 burstSec（一团汽从三成大涨满）→ 满着 lingerSec → 散 fadeSec。
   * 只挡视线、不掉血；骑士冲过去吹开（复用雾的吹开），怪身上的毒绿灯透得过（提议）
   */
  steam: {
    idle: [7, 13], first: [3, 12], hissSec: 1.0, burstSec: 0.5, lingerSec: 4, fadeSec: 1.5, radius: 280,
  } satisfies SteamCfg,
  /** 怪绕路的流场：格子边长、格子中心离墙至少多远算能走、多久按骑士位置重算一次（秒） */
  flow: { cell: 64, clearance: 24, updateSec: 0.25 },
};

/** 三个布局里离中心最远的那条边（世界像素）：WORLD 要装得下（src/data/balance.ts） */
export const FORGE_HALF_EXTENT = Math.max(
  ...Object.values(FORGE_LAYOUTS).flatMap((l) => l.rects.flatMap((r) => [Math.abs(r.x0), Math.abs(r.x1), Math.abs(r.y0), Math.abs(r.y1)])),
);

// 世界地图和关卡（2026-11-25 Jacky：「添加世界地图：起点为机械城堡边缘的一个中世纪风格的村庄，玩家点击选择下一步的关卡，
// 机械城堡占据地图大部分，分成多层（目前是三层），从地下室一直到塔顶。机械城堡的整体地图的美术设计和分区参考游戏哈迪斯」）。
// 规则在 src/rules/runMap.ts，画在 src/game/scenes/MapScene.ts。屏幕像素（1280×720）。数都是假设。

import { BOSS } from './balance';

export const MAP = {
  /**
   * 地下室、中层各 2 步，每步左右两个关卡选一个；塔顶 BOSS。每关 120 秒，四关打完到 8:00，BOSS 关从 8:56 的时间线开始（BOSS 9:00 进场），
   * 刷怪节奏、怪的种类和原来一局 10 分钟一样往上走。每步有 eliteChance 的概率其中一个是精英关
   */
  plan: { floors: [2, 2] as readonly number[], stageSec: 120, eliteChance: 0.7, bossAt: BOSS.appearAt - 4 },
  /** 精英关：刷出来的怪每只有 eliteRate 的概率变精英；打完多升一级 */
  elite: { eliteRate: 0.06, bonusLevels: 1 },
  /** 每层的名字和代表色（地图上画分区、关卡开头报幕用） */
  floors: [
    { name: 'THE VILLAGE', color: 0xe8a93a },
    { name: 'THE UNDERWORKS', color: 0x7cff4f },
    { name: 'THE FORGE', color: 0xff7a2a },
    { name: 'THE SPIRE', color: 0xd0302a },
  ] as readonly { name: string; color: number }[],
  /** 地图背景图（美术到了就用图；manifest 编号）。没到前代码画城堡剖面 */
  bgId: 'map_bg',
  /** 节点位置：左右两条路离中线多远；每层竖直范围（上、下），村庄和 BOSS 的 y */
  layout: { laneDx: 190, bands: [[0, 0], [470, 600], [250, 380], [0, 0]] as readonly [number, number][], villageY: 660, bossY: 120 },
  /** 关卡打完：多久后回地图（秒，世界时间） */
  clearSec: 2.6,
  /** 进场：骑士在地上躺着 → 站起来 → 起跑（有 knight_px_standup 的图就播图；没有就用代码的占位：暗着亮起来、冒烟、点火冲出去） */
  intro: { id: 'knight_px_standup', riseSec: 1.1, dashAt: 1.3, endSec: 1.6, puff: 10 },
} as const;

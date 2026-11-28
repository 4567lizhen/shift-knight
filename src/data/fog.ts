import type { FogFluidCfg } from '../rules/fogFluid';
import { DEPTH } from './pixel';

/**
 * 贴地的流体雾（2026-11-28 Jacky：「就那种在地上没有人高，然后默默的没过小腿的位置，然后淡淡的飘荡，人走过去或者怪走过去会吹开这个烟雾。
 * 就包括主角的斩击啊，或者说射击，或者说一系列技能或爆炸，能影响到这个烟雾的效果」「稍微有那种流体模仿的那种感觉」）。
 * 规则 src/rules/fogFluid.ts，画面 src/game/fluidFog.ts，调研 docs/调研/交互式地面雾.md。哪一关用它在 src/data/levels.ts 的 LEVEL_LOOK（fog: 'fluid'）。
 * 数都是假设（照离线小样定的），等 Jacky 在游戏里看着调。距离、半径是屏幕像素，速度是屏幕像素 / 秒，带 Art 的是美术像素。
 */
export const FOG_FLUID = {
  /**
   * 网格：一格 cellArt 个美术像素见方；只算镜头看得到的那一块，四边各多算 margin 格。
   * 2026-11-28 游戏里实测（Ryzen 7 9800X3D）：一格 4 时 176×106 格、每帧 1.6 毫秒，弱机器上太贵；改成 6（123×76 格）。
   * 雾的一缕一缕是着色器里的细噪声给的，网格粗一点看不出来
   */
  cellArt: 6,
  margin: 8,
  /** 一步最多算这么长（卡帧时不让雾一下子窜出去） */
  maxDt: 1 / 30,
  /** 解算：见 FogFluidCfg。drag 越大搅起来的风停得越快；regen 越大吹开的洞自己长回来越快（约 1 / regen 秒回六成） */
  sim: { iters: 8, drag: 2.0, regen: 0.28, vort: 8, srcDecay: 9 } satisfies FogFluidCfg,
  /**
   * 原始浓淡：一张 size 格见方的噪声（2 的整数次幂），低于 lo 的地方没雾、高于 hi 的最浓，整体乘 amount；
   * 每秒往右 / 往下飘 driftX / driftY 格（「淡淡的飘荡」）
   */
  base: { seed: 11, size: 128, lo: -0.6, hi: 0.9, amount: 1, driftX: 1.1, driftY: 0.35 },
  /**
   * 画面（一遍着色器，按美术像素出图）：浓淡过了 levels 的每一道门槛多一档，四档的不透明度是 alphas；
   * 档和档之间 dither 那么宽的一段用 4×4 网点过渡（0 = 硬边，1 = 整段都是网点）。color 是雾本身的颜色，画在主光照图下面，会被灯照亮、被环境光压暗。
   * detail：一张细噪声（size 格，1 格 = 1 个美术像素）乘在浓淡上，雾才是一缕一缕的：浓淡 ×（base + amount × 细噪声）；
   *   细噪声顺着雾的流速被拉长 flowSec 秒再换一轮（两轮交替淡入淡出），flowK = 拉多长；自己每秒飘 driftX / driftY 个美术像素。
   * velMax：速度打包进贴图时 ±多少格 / 秒撑满。depth：地面光照图之上、火带和所有角色之下
   */
  look: {
    color: 0x9aaab8,
    levels: [0.2, 0.4, 0.6, 0.8] as [number, number, number, number],
    alphas: [0.14, 0.26, 0.37, 0.47] as [number, number, number, number],
    dither: 0.75,
    detail: {
      seed: 5, size: 128, octaves: [[4, 0.4], [8, 0.33], [16, 0.27]] as readonly (readonly [number, number])[],
      base: 0.05, amount: 1.75, flowSec: 0.9, flowK: 0.55, driftX: 2, driftY: 0.7,
    },
    velMax: 64,
    depth: DEPTH.actors - 0.008,
  },
  /**
   * 没过小腿：每个站着的东西最下面 kneeArt 个美术像素那一截再盖一层雾（和地上的雾同一张图，所以浓淡、网点都接得上）。
   * 靠上的 upperFrac 那一段只盖 upperAlpha（越往上越淡）；passes = 盖几遍（游戏里看过：两遍时箱子、油桶底下像结了一层白霜，改成一遍，和地上的雾一样浓）；
   * 脚下的雾比 minDensity 还淡的不盖。depth：所有角色之上、主光照图之下
   */
  legs: { kneeArt: 10, upperFrac: 0.45, upperAlpha: 0.5, passes: 1, minDensity: 0.08, depth: DEPTH.actors + 1.05 },
  /**
   * 骑士在雾里跑：脚边 radius 以内的雾被往他跑的方向带（k = 带得多紧）；跑得越快犁得越开——
   * 每秒吹薄 clearRate × 速度 / refSpeed（范围是 radius × clearMul）
   */
  knight: { radius: 28, k: 0.5, clearMul: 1.8, clearRate: 18, refSpeed: 280 },
  /** 怪在雾里走：范围 = 怪的半径 × radiusMul（最小 minRadius），其余同上 */
  mover: { radiusMul: 0.6, minRadius: 12, k: 0.5, clearRate: 3, refSpeed: 105 },
  /**
   * 挥刀：以骑士为圆心、刀光那么大的扇形里，雾被往外扇。扇形里每隔 stepDeg 度、在半径的 rings 这几圈上各加一阵风
   * （speed，往外），每阵风的范围 radius，同时吹薄 clear
   */
  slash: { speed: 300, radius: 26, clear: 0.45, rings: [0.45, 0.8] as readonly number[], stepDeg: 12 },
  /** 零档射击、直线的招：沿弹道每隔 stepPx 加一阵往前的风（speed），范围 radius，吹薄 clear */
  shot: { speed: 260, radius: 14, clear: 0.3, stepPx: 36 },
  /**
   * 爆炸（过热、油桶、铁柱、BOSS 的招……所有原来「吹开一个洞」的地方）：半径 R、力度 s（0~1）。
   * 中间 clearFrac × R 以内直接吹薄 s；burstFrac × R 以内往外冒（rate × s）；一圈上随机 jets 股强弱不一的气流（jetSpeed，范围 jetRadius，
   * 落在 jetRing × R 之间），圈边才不是一个正圆；inrushSec 秒后空气回吸一下（inrushFrac × R 以内，力度 = rate × s × inrush），雾打着旋流回来。
   * maxRadius：再大的也按这个算（清场那种 900 的不把整屏吹空）
   */
  blast: {
    clearFrac: 0.7, burstFrac: 0.45, rate: 45, jets: 14, jetSpeed: [120, 440] as [number, number], jetRadius: 28,
    jetRing: [0.55, 0.8] as [number, number], inrushSec: 0.45, inrush: 0.3, inrushFrac: 0.6, maxRadius: 420,
  },
} as const;

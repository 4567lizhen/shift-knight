/** 精灵怎么选图。素材本身的尺寸、锚点、帧率在 manifest.art.json 里。 */

/**
 * 8 朝向的像素骑士：编号 = 前缀 + 朝向名。前缀按顺序找，第一个有 east 的那套就用它。
 * 骑士是一直在滑行（Jacky 2026-11-23：「脚下的滑轮在带着他前进」），所以优先用 glide，没有再用 run。
 * 顺序对应 facingSector 的扇区号：0 正右，往下顺时针（屏幕 y 朝下）。
 * 两套都没有就退回旧的单张 + 左右翻转。
 */
export const KNIGHT_DIRS = {
  prefixes: ['knight_px_glide_', 'knight_px_run_'],
  names: ['east', 'south_east', 'south', 'south_west', 'west', 'north_west', 'north', 'north_east'],
  /** 朝向离开当前扇区中心超过 22.5° + 这么多度才换图 */
  hysteresisDeg: 6,
  /** 脚下阴影离锚点多远（屏幕像素）。像素骑士锚点在脚底；旧的灰盒骑士锚点在身体中心，用 18 */
  shadowOffsetY: 2,
  greyboxShadowOffsetY: 18,
  /**
   * 滑行素材只有 1 帧时，由代码做起伏：上下各 artPx 个美术像素，每秒 hz 次（假设）。
   * 有多帧循环时（2026-11-23 起是 9 帧，身体自带起伏）自动不做，免得两层起伏叠在一起。
   */
  glideBob: { prefix: 'knight_px_glide_', artPx: 1, hz: 1.6 },
} as const;

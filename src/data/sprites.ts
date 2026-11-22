/** 精灵怎么选图。素材本身的尺寸、锚点、帧率在 manifest.art.json 里。 */

/**
 * 8 朝向的像素骑士：编号 = prefix + 朝向名。
 * 顺序对应 facingSector 的扇区号：0 正右，往下顺时针（屏幕 y 朝下）。
 * 素材缺了（比如 prefix + 'east' 不存在）就退回旧的单张 + 左右翻转。
 */
export const KNIGHT_DIRS = {
  prefix: 'knight_px_run_',
  names: ['east', 'south_east', 'south', 'south_west', 'west', 'north_west', 'north', 'north_east'],
  /** 朝向离开当前扇区中心超过 22.5° + 这么多度才换图 */
  hysteresisDeg: 6,
} as const;

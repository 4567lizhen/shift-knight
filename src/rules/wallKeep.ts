/**
 * 蝙蝠离墙保持距离（2026-11-29 Jacky：「如果它靠墙的话，这所有的蝙蝠都会堆在墙上，就显得很假。你应该让蝙蝠就是永远不会靠在墙上，
 * 就会它会隔着墙一段距离飞行。当然……如果主角在墙的话，它还是会往墙上飞的」）。
 * 原来：蝙蝠绕着骑士飞，飞的方向比「直冲骑士」偏 69°，骑士离墙不远时这一偏就把它们推进墙里，被墙挡住后沿着墙蹭，一只只贴在墙上。
 */
export interface WallKeepSpec {
  /** 平时离墙至少多远 */
  keep: number;
  /** 离骑士这么近以内不管墙（要扑他） */
  near: number;
  /** 从 near 再往外这么远，要离墙的距离慢慢从 0 涨回去 */
  fade: number;
  /** 进了不该进的那一圈，往里推的速度（贴到墙上时 = push × 自己的速度） */
  push: number;
}

/**
 * 这只蝙蝠现在至少要离墙多远：离骑士 near + fade 以外一律 keep；离骑士 near 以内是 0（他在墙边时照样扑到墙边去），中间慢慢放开。
 * 不看骑士自己离墙多远：试过「骑士多靠墙、蝙蝠就能多靠墙」，结果骑士一贴墙，整面墙沿线的蝙蝠又都贴上去了
 */
export function wallAllowance(S: WallKeepSpec, dKnight: number): number {
  const w = Math.max(0, Math.min(1, (dKnight - S.near) / S.fade));
  return S.keep * w;
}

/**
 * 蝙蝠绕着骑士飞，方向 = 朝骑士的方向 toK 再偏 off（正负 = 顺 / 逆时针绕）。到了墙边，这一偏正把它往墙里带、反过来绕就好一些时，
 * 该换个方向绕了（像蝙蝠碰到墙折回去）。不换的话只能硬往外推，骑士贴着墙时这一推正好背着骑士，蝙蝠在外面兜着圈半天聚不过来。
 * (nx, ny) = 离墙往里的单位方向
 */
export function shouldFlipOrbit(toK: number, off: number, nx: number, ny: number): boolean {
  const ahead = Math.cos(toK + off) * nx + Math.sin(toK + off) * ny;
  const back = Math.cos(toK - off) * nx + Math.sin(toK - off) * ny;
  return ahead < 0 && back > ahead;
}

/**
 * 离墙比 allow 近：先去掉朝墙那一份速度（还能顺着墙飞），再加一份往里推（越靠墙推得越狠）。
 * clear = 离墙多远；(nx, ny) = 离墙往里的单位方向
 */
export function keepOffWall(vx: number, vy: number, clear: number, nx: number, ny: number, allow: number, speed: number, push: number): { vx: number; vy: number } {
  if (allow <= 0 || clear >= allow) return { vx, vy };
  const vn = vx * nx + vy * ny;
  let ox = vx;
  let oy = vy;
  if (vn < 0) {
    ox -= vn * nx;
    oy -= vn * ny;
  }
  const k = push * speed * Math.min(1, (allow - clear) / allow);
  return { vx: ox + nx * k, vy: oy + ny * k };
}

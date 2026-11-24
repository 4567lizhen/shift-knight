// 导出游戏里腐蚀液的布局（和游戏里同一个种子、同一套参数），给美术会话按这些位置画「顺着石缝」的毒液。
// 单位：美术像素，原点 = 场地圆心，x 向右、y 向下。每摊由几个椭圆拼成（第一个是主椭圆）。
// 用法：npx esbuild tools/export_acid_layout.ts --bundle --platform=node --log-level=warning | node - > tools/acid_layout.json
import { ACID, ARENA } from '../src/data/balance';
import { PIXEL } from '../src/data/pixel';
import { layoutAcid } from '../src/rules/acid';
import { makeGates } from '../src/rules/arena';
import { DEG } from '../src/rules/geometry';
import { Rng } from '../src/rules/rng';

const s = PIXEL.scale;
const gates = makeGates(0, 0);
const pools = layoutAcid(new Rng(ACID.seed), {
  cx: 0,
  cy: 0,
  arenaRadius: ARENA.radius,
  count: ACID.count,
  ring: ACID.ring,
  centerClear: ACID.centerClear,
  wallClear: ACID.wallClear,
  gateAngles: gates.map((g) => g.angle),
  gateClearRad: ACID.gateClearDeg * DEG,
  minGap: ACID.minGap,
  size: ACID.size,
  squash: ACID.squash,
  blobs: ACID.blobs,
});
const r = (v: number) => Math.round((v / s) * 10) / 10;
const out = {
  note: '腐蚀液布局，单位美术像素，原点场地圆心，x 右 y 下。每摊 blobs[0] 是主椭圆。由 tools/export_acid_layout.ts 导出，和游戏同一个种子。',
  arenaRadiusArt: ARENA.radius / s,
  count: pools.length,
  pools: pools.map((p, i) => ({
    id: i,
    x: r(p.x),
    y: r(p.y),
    reach: r(p.reach),
    blobs: p.blobs.map((b) => ({ x: r(b.x), y: r(b.y), rx: r(b.rx), ry: r(b.ry) })),
  })),
};
console.log(JSON.stringify(out, null, 1));

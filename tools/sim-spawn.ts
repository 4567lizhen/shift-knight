// 刷怪模拟（数值表用）：按现在的规则（src/rules/spawn.ts、SPAWN.normal）算普通模式每关 5 分钟、每分钟各种怪刷多少只（不算被杀、同屏上限和大怪限量，20 局平均）。
// 跑法：npx esbuild tools/sim-spawn.ts --bundle --platform=node --outfile=<临时目录>/sim.js && node <临时目录>/sim.js
import { SpawnDirector } from '../src/rules/spawn';
import { ENEMIES, SPAWN, ELITE } from '../src/data/balance';
import { FORGE_ENEMIES } from '../src/data/forgeEnemies';
import { MAP } from '../src/data/map';
import { Rng } from '../src/rules/rng';

const levels = [
  { name: 'L1', diff: MAP.difficulty[0], table: ENEMIES },
  { name: 'L2', diff: MAP.difficulty[1], table: FORGE_ENEMIES },
  { name: 'L3', diff: MAP.difficulty[2], table: ENEMIES },
];
const out: Record<string, unknown> = { SPAWN, ELITE, floorSec: MAP.floorSec, timelineSec: MAP.timelineSec };
for (const L of levels) {
  const runs = 20;
  const perMin: Record<string, number>[] = [];
  const elites: Record<string, number> = {};
  for (let r = 0; r < runs; r++) {
    const off = L.diff.timeOffset;
    const d = new SpawnDirector(off, L.table as never, { ...SPAWN.normal, from: off, mul: L.diff.rateMul });
    const rng = new Rng(100 + r);
    const dt = 0.05;
    for (let i = 0; i < MAP.floorSec / dt; i++) {
      const el = i * dt;
      const t = off + el;
      const tA = off + (el * MAP.timelineSec) / MAP.floorSec;
      const m = Math.floor(el / 60);
      for (const o of d.update(t, dt, 0, rng, tA)) {
        perMin[m] ??= {};
        const k = o.elite ? `ELITE ${o.id}` : o.id;
        perMin[m][k] = (perMin[m][k] ?? 0) + 1 / runs;
        if (o.elite) elites[o.id] = (elites[o.id] ?? 0) + 1 / runs;
      }
    }
  }
  const probe = new SpawnDirector(L.diff.timeOffset, L.table as never, { ...SPAWN.normal, from: L.diff.timeOffset, mul: L.diff.rateMul });
  const rate = [0, 1, 2, 3, 4, 5].map((m) => +probe.rate(L.diff.timeOffset + m * 60).toFixed(1));
  out[L.name] = { perMin: perMin.map((o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, Math.round(v)]))), elites, ratePerSecAtMinute: rate };
}
console.log(JSON.stringify(out, null, 1));

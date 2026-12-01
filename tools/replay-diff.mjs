// 回放对照的比对（docs/设计/模块化改造方案.md 第 1 步；回放怎么跑见 src/game/replay.ts 文件头）。
//   node tools/replay-diff.mjs            比 tests/replays/out/ 和 tests/replays/baseline/ 里同名的每一份
//   node tools/replay-diff.mjs --accept   把 out/ 的结果存成新的基准（只在确定玩法该变的时候用）
// 一份一行：一样就写「一样」，不一样就写第一处不同（第几个检查点、哪一项、前后各是多少）。有不一样的退出码是 1。
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const out = 'tests/replays/out';
const base = 'tests/replays/baseline';
const names = existsSync(out) ? readdirSync(out).filter((f) => f.endsWith('.json')) : [];
if (process.argv.includes('--accept')) {
  mkdirSync(base, { recursive: true });
  for (const f of names) copyFileSync(join(out, f), join(base, f));
  console.log(`存成基准：${names.join(', ')}`);
  process.exit(0);
}

function firstDiff(a, b) {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    const keys = new Set([...Object.keys(a[i]), ...Object.keys(b[i])]);
    for (const k of keys) if (a[i][k] !== b[i][k]) return `第 ${i} 个检查点（第 ${a[i].f} 帧）的 ${k}：${a[i][k]} → ${b[i][k]}`;
  }
  return a.length === b.length ? null : `检查点数量不同：${a.length} → ${b.length}`;
}

let bad = 0;
for (const f of names) {
  const p = join(base, f);
  if (!existsSync(p)) {
    console.log(`${f}：没有基准`);
    bad++;
    continue;
  }
  const a = JSON.parse(readFileSync(p, 'utf-8'));
  const b = JSON.parse(readFileSync(join(out, f), 'utf-8'));
  const d = firstDiff(a.checkpoints, b.checkpoints);
  console.log(`${f}：${d ?? `一样（${b.checkpoints.length} 个检查点，${b.frames} 帧，${b.endedAt}）`}`);
  if (d) bad++;
}
if (names.length === 0) console.log('tests/replays/out/ 里没有结果');
process.exit(bad ? 1 : 0);

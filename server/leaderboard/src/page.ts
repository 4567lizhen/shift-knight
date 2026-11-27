/** 排行榜网页（Worker 的 GET /）：三关 × 普通 / 无尽，每格前 20 名。纯静态 HTML，数据从同一个 Worker 的 /api/scores 拿 */
export const PAGE = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shift Knight Leaderboard</title>
<style>
  :root { --bg: #14100e; --panel: #221816; --edge: #c8913a; --ink: #f0e2c0; --dim: #8a7a68; --hot: #ffb040; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.4 ui-monospace, Consolas, monospace; }
  main { max-width: 760px; margin: 0 auto; padding: 24px 16px 48px; }
  h1 { margin: 0 0 4px; color: var(--hot); letter-spacing: 2px; font-size: 28px; }
  p.sub { margin: 0 0 20px; color: var(--dim); }
  .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
  button { background: var(--panel); color: var(--ink); border: 2px solid #000; outline: 2px solid var(--edge); outline-offset: -4px;
    padding: 8px 14px; font: inherit; cursor: pointer; }
  button[aria-pressed="true"] { background: var(--edge); color: #1a0f08; }
  table { width: 100%; border-collapse: collapse; margin-top: 12px; background: var(--panel); border: 2px solid #000; outline: 2px solid var(--edge); outline-offset: -4px; }
  th, td { padding: 8px 12px; text-align: left; }
  th { color: var(--dim); font-weight: normal; border-bottom: 2px solid #000; }
  td.n { text-align: right; font-variant-numeric: tabular-nums; }
  tr:nth-child(2) td { color: var(--hot); }
  .empty { padding: 24px; color: var(--dim); text-align: center; }
</style>
</head>
<body>
<main>
  <h1>SHIFT KNIGHT</h1>
  <p class="sub">Global leaderboard. Scores are sent by players who chose to submit them.</p>
  <div class="tabs" id="levels"></div>
  <div class="tabs" id="modes"></div>
  <table><thead><tr><th>#</th><th>NAME</th><th class="n">SCORE</th><th class="n">TIME</th><th class="n">KILLS</th></tr></thead><tbody id="rows"></tbody></table>
</main>
<script>
  const LEVELS = [[1, 'THE UNDERWORKS'], [2, 'THE FORGE'], [3, 'THE SPIRE']];
  const MODES = [['normal', 'NORMAL'], ['endless', 'ENDLESS']];
  let level = 1, mode = 'normal';
  const q = new URLSearchParams(location.search);
  if (q.get('level')) level = Number(q.get('level')) || 1;
  if (q.get('mode') === 'endless') mode = 'endless';
  function tabs(id, items, cur, set) {
    const el = document.getElementById(id);
    el.innerHTML = '';
    for (const [v, label] of items) {
      const b = document.createElement('button');
      b.textContent = label;
      b.setAttribute('aria-pressed', String(v === cur));
      b.onclick = () => { set(v); render(); };
      el.appendChild(b);
    }
  }
  const mmss = (t) => String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0');
  async function render() {
    tabs('levels', LEVELS, level, (v) => (level = v));
    tabs('modes', MODES, mode, (v) => (mode = v));
    const rows = document.getElementById('rows');
    rows.innerHTML = '<tr><td colspan="5" class="empty">Loading...</td></tr>';
    try {
      const r = await fetch('/api/scores?level=' + level + '&mode=' + mode + '&limit=20');
      const d = await r.json();
      rows.innerHTML = '';
      if (!d.scores || d.scores.length === 0) {
        rows.innerHTML = '<tr><td colspan="5" class="empty">No scores yet. Be the first!</td></tr>';
        return;
      }
      d.scores.forEach((s, i) => {
        const tr = document.createElement('tr');
        for (const [v, n] of [[i + 1, false], [s.name, false], [s.score, true], [mmss(s.time), true], [s.kills, true]]) {
          const td = document.createElement('td');
          td.textContent = String(v);
          if (n) td.className = 'n';
          tr.appendChild(td);
        }
        rows.appendChild(tr);
      });
    } catch (e) {
      rows.innerHTML = '<tr><td colspan="5" class="empty">Could not load scores.</td></tr>';
    }
  }
  render();
</script>
</body>
</html>`;

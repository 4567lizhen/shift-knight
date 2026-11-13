"""生成 review/音频样张/试听.html 和 data/embed.js。

试听页直接双击打开（file://）就能用：
- 普通播放走 <audio>，用相对路径；
- 档位试听台和音效连打要用 WebAudio，file:// 下不能 fetch，所以把这几条音频
  以 base64 放进 data/embed.js，由 <script> 引入。
"""
from __future__ import annotations

import base64
import json
import sys
from collections import defaultdict
from pathlib import Path

import el

REVIEW = el.REVIEW
DATA = REVIEW / "data"


def load(name: str):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def ledger() -> list[dict]:
    if not el.LEDGER.exists():
        return []
    return [json.loads(x) for x in el.LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def main() -> None:
    music = load("music.json") or []
    loop = load("loop.json")
    sfx = load("sfx.json") or []
    vo = load("vo.json") or []
    led = ledger()

    cost = {}
    for e in led:
        cost[e["label"]] = cost.get(e["label"], 0) + int(e.get("credits", 0))
    by_kind = defaultdict(int)
    for e in led:
        by_kind[e.get("kind", "其他")] += int(e.get("credits", 0))
    total = sum(by_kind.values())

    first_note = {
        "a": "（开头有半拍弱起；小节线落在哪一拍没确认）",
        "b": "（第一拍就是重拍）",
        "c": "（第一拍就是重拍；原始文件开头有整 1 小节静音，已削掉）",
    }
    for m in music:
        m["credits"] = cost.get(m["name"], 0)
        m["note_first"] = first_note.get(m["key"], "")
    for s in sfx:
        s["credits"] = cost.get("sfx_" + s["file"], 0)
    for v in vo:
        v["credits"] = cost.get(f"vo_{v['model']}_{v['voice_key']}_{v['line_key']}", 0)
    if loop:
        loop["stem_credits"] = cost.get("stems_" + loop["source"], 0)

    embed = {"stems": {}, "sfx": {}}
    if loop:
        for k in ("drums", "bass", "other"):
            embed["stems"][k] = b64(REVIEW / "music" / "loop" / f"main_{k}_b_loop.ogg")
    for s in sfx:
        embed["sfx"][s["file"]] = b64(REVIEW / "sfx" / f"{s['file']}.ogg")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "embed.js").write_text("window.SK_EMBED = " + json.dumps(embed) + ";\n", encoding="utf-8")

    stem_check = None
    if loop:
        p = el.RAW / "stems" / loop["source"] / "stem_check.json"
        if p.exists():
            stem_check = json.loads(p.read_text(encoding="utf-8"))
        p = el.RAW / "stems" / loop["source"] / "bleed.json"
        if p.exists() and stem_check is not None:
            stem_check["bleed"] = json.loads(p.read_text(encoding="utf-8"))

    page_data = {"music": music, "loop": loop, "sfx": sfx, "vo": vo, "stem_check": stem_check,
                 "cost": {"total": total, "by_kind": dict(by_kind), "budget": el.BUDGET}}
    html = TEMPLATE.replace("/*__DATA__*/", "window.SK = " + json.dumps(page_data, ensure_ascii=False) + ";")
    (REVIEW / "试听.html").write_text(html, encoding="utf-8")
    print("已写", REVIEW / "试听.html", "| embed.js", round((DATA / "embed.js").stat().st_size / 1e6, 2), "MB",
          "| 账本合计", total)


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shift Knight 音频样张 · 第一批</title>
<style>
  :root {
    --bg: #14161a; --panel: #1d2026; --panel2: #262a32; --line: #343945;
    --text: #e8e6e1; --dim: #9aa0ab; --heat: #ff8a3d; --hot: #ff4d3d; --cyan: #4fd8e0; --ok: #7bd88f;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
    font: 15px/1.6 "Segoe UI", "Microsoft YaHei", system-ui, sans-serif; }
  main { max-width: 1080px; margin: 0 auto; padding: 28px 20px 80px; }
  h1 { font-size: 26px; margin: 0 0 4px; letter-spacing: .5px; }
  h2 { font-size: 20px; margin: 44px 0 14px; padding-bottom: 8px; border-bottom: 1px solid var(--line); }
  h3 { font-size: 16px; margin: 0 0 8px; }
  .sub { color: var(--dim); }
  .grid { display: grid; gap: 14px; }
  .g3 { grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }
  .g2 { grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px; }
  audio { width: 100%; height: 36px; margin: 8px 0; }
  table { border-collapse: collapse; width: 100%; font-size: 13.5px; }
  td, th { padding: 5px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
  th { color: var(--dim); font-weight: 500; white-space: nowrap; }
  td.num { font-variant-numeric: tabular-nums; }
  .tag { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px;
    background: var(--panel2); color: var(--dim); margin-right: 6px; }
  .tag.ok { color: var(--ok); } .tag.warn { color: var(--heat); }
  details { margin-top: 8px; } summary { cursor: pointer; color: var(--dim); font-size: 13px; }
  details p, details li { font-size: 13px; color: var(--dim); margin: 4px 0; }
  code { background: var(--panel2); padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }
  button { font: inherit; color: var(--text); background: var(--panel2); border: 1px solid var(--line);
    border-radius: 8px; padding: 7px 14px; cursor: pointer; }
  button:hover { border-color: var(--dim); }
  button.on { background: var(--heat); color: #1a1208; border-color: var(--heat); font-weight: 600; }
  button.on.cold { background: var(--cyan); border-color: var(--cyan); }
  button.on.danger { background: var(--hot); border-color: var(--hot); color: #fff; }
  button.play { width: 40px; height: 40px; border-radius: 50%; padding: 0; font-size: 15px; }
  button.play.on { background: var(--cyan); border-color: var(--cyan); color: #06282b; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 10px 0; }
  .row .lab { color: var(--dim); width: 76px; font-size: 13px; }
  .beats { display: flex; gap: 10px; align-items: center; }
  .dot { width: 22px; height: 22px; border-radius: 50%; background: var(--panel2); border: 1px solid var(--line);
    transition: transform .12s ease-out, background .12s; }
  .dot.hit { background: var(--cyan); transform: scale(1.35); transition: none; }
  .dot.hit.one { background: var(--heat); }
  .sfxrow { display: flex; gap: 12px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .sfxrow:last-child { border-bottom: 0; }
  .sfxrow .what { flex: 1; }
  .small { font-size: 12.5px; color: var(--dim); }
  .choices li { margin: 6px 0; }
  .vo td { text-align: center; } .vo td:first-child, .vo th:first-child { text-align: left; }
  .bar { height: 8px; background: var(--panel2); border-radius: 4px; overflow: hidden; margin-top: 6px; }
  .bar > i { display: block; height: 100%; background: var(--cyan); }
  #stopAll { position: fixed; top: 14px; right: 18px; z-index: 20; padding: 9px 16px; font-weight: 600;
    background: var(--panel2); border-color: var(--dim); box-shadow: 0 4px 14px rgba(0,0,0,.45); }
  #stopAll.live { background: var(--hot); border-color: var(--hot); color: #fff; }
</style>
</head>
<body>
<button id="stopAll">■ 全部停止</button>
<main>
  <h1>Shift Knight 音频样张 · 第一批</h1>
  <div class="sub">2026-11-10 · 只定方向，不是成品 · 全部由 ElevenLabs 生成，ffmpeg 处理</div>

  <h2>要你定的</h2>
  <div class="card">
    <ol class="choices">
      <li><b>战斗曲方向</b>：A 交响摇滚 / B 电子摇滚 / C 凯尔特，或者说想往哪边偏。</li>
      <li><b>档位分层</b>：用「分轨分层」还是「整曲 + 滤波」。在下面的档位试听台两种都能切着听。</li>
      <li><b>B 曲的循环接缝</b>听起来顺不顺。</li>
      <li><b>五个音效</b>各选取向 1 或取向 2，都不对也直说。</li>
      <li><b>旁白嗓音</b>：Charlie / Harry / Adam，以及两代模型哪个更像体育播报。</li>
    </ol>
    <div id="cost"></div>
  </div>

  <h2>一、战斗曲方向（3 段）</h2>
  <div class="grid g3" id="music"></div>

  <h2>二、循环与分轨试验（用 B 曲）</h2>
  <div class="grid g2">
    <div class="card">
      <h3>接缝试听</h3>
      <div class="small">最后 4 小节接回开头 4 小节，接缝在 <b id="seamAt"></b> 秒处</div>
      <audio controls preload="none" id="seamAudio"></audio>
      <div class="small" style="margin-top:10px">整段连播两遍，接缝在 <b id="seamAt2"></b> 秒处</div>
      <audio controls preload="none" id="twiceAudio"></audio>
      <table id="loopFacts" style="margin-top:10px"></table>
    </div>
    <div class="card">
      <h3>档位试听台</h3>
      <div class="row">
        <button id="mxPlay" class="play" title="播放 / 停止">▶</button>
        <div class="beats"><span class="dot" data-b="0"></span><span class="dot" data-b="1"></span><span class="dot" data-b="2"></span><span class="dot" data-b="3"></span></div>
        <span class="small" id="mxPos">小节 – / 32</span>
      </div>
      <div class="row"><span class="lab">做法</span>
        <button data-mode="stems" class="on cold">分轨分层</button>
        <button data-mode="filter">整曲 + 滤波</button>
      </div>
      <div class="row"><span class="lab">档位</span>
        <button data-gear="1">1 档</button><button data-gear="2">2 档</button>
        <button data-gear="3" class="on">3 档</button><button data-gear="4">4–5 档</button>
      </div>
      <div class="row"><span class="lab">热量</span>
        <button data-heat="1">热量 ≥ 85%</button>
        <button data-lock="1">过热锁档</button>
      </div>
      <div class="row"><span class="lab">单听一轨</span>
        <button data-solo="drums">鼓</button><button data-solo="bass">贝斯</button><button data-solo="other">其余</button>
      </div>
      <details><summary>这几个状态各自做了什么（数值是我先填的假设）</summary>
        <table id="gearTable"></table>
      </details>
      <table id="stemFacts" style="margin-top:10px"></table>
    </div>
  </div>

  <h2>三、音效（5 种 × 2 个取向）</h2>
  <div class="grid g2" id="sfx"></div>

  <h2>四、英文旁白（3 句 × 3 个嗓音 × 2 代模型）</h2>
  <div id="vo"></div>

  <h2>没验证的</h2>
  <div class="card small" id="unverified"></div>
</main>

<script>/*__DATA__*/</script>
<script src="data/embed.js"></script>
<script>
(() => {
  const SK = window.SK, EMB = window.SK_EMBED || {stems: {}, sfx: {}};
  const $ = (s, r = document) => r.querySelector(s);
  const el = (tag, attrs = {}, html = '') => { const e = document.createElement(tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]); e.innerHTML = html; return e; };
  const probe = document.createElement('audio');
  const EXT = probe.canPlayType('audio/ogg; codecs="vorbis"') ? '.ogg' : '.m4a';
  const f1 = (x, n = 1) => (x === null || x === undefined) ? '–' : Number(x).toFixed(n);
  const setSrc = (a, base) => { a.innerHTML = `<source src="${base}.ogg" type="audio/ogg"><source src="${base}.m4a" type="audio/mp4">`; };

  // ---------- 积分 ----------
  const c = SK.cost; const kindName = {music: '音乐', stems: '分轨', sfx: '音效', vo: '旁白'};
  $('#cost').innerHTML = `<div class="small">本轮花了 <b>${c.total.toLocaleString()}</b> / ${c.budget.toLocaleString()} 积分：` +
    Object.entries(c.by_kind).map(([k, v]) => `${kindName[k] || k} ${v.toLocaleString()}`).join(' · ') +
    `</div><div class="bar"><i style="width:${Math.min(100, c.total / c.budget * 100)}%"></i></div>`;

  // ---------- 音乐 ----------
  for (const m of SK.music) {
    const b = m.beat, card = el('div', {class: 'card'});
    const stable = b.stable ? '<span class="tag ok">节拍稳</span>' : '<span class="tag warn">节拍不稳</span>';
    card.innerHTML = `<h3>${m.title}</h3>${stable}<span class="tag">${f1(m.duration_s)} 秒</span><span class="tag">${m.credits} 积分</span>
      <audio controls preload="none"></audio>
      <table>
        <tr><th>实测 BPM</th><td class="num"><b>${f1(b.bpm, 2)}</b>（每 8 小节局部 ${f1(b.local_bpm_range[0], 2)}–${f1(b.local_bpm_range[1], 2)}）</td></tr>
        <tr><th>节拍抖动</th><td class="num">中位 ${f1(b.jitter_ms.median, 2)} ms · 95% 在 ${f1(b.jitter_ms.p95, 2)} ms 内 · 最大 ${f1(b.jitter_ms.max, 2)} ms</td></tr>
        <tr><th>相位漂移</th><td class="num">最大 ${f1(b.max_phase_dev_ms)} ms（${b.beats_with_clear_onset}/${b.beats_total} 拍有清晰起音）</td></tr>
        <tr><th>第一拍偏移</th><td class="num">${f1(b.first_beat_ms)} ms ${m.note_first || ''}</td></tr>
        <tr><th>响度</th><td class="num">${f1(m.loudness_after.lufs)} LUFS · 真峰值 ${f1(m.loudness_after.true_peak_db)} dBTP（原始 ${f1(m.loudness_before.lufs)} LUFS）</td></tr>
        <tr><th>参数</th><td><code>${m.model}</code> · composition_plan 三段 ${m.section_ms.join(' / ')} ms · MP3 192k → OGG + M4A</td></tr>
      </table>
      <details><summary>提示词</summary>
        <p><b>这个方向独有：</b>${m.styles.join('；')}</p>
        <p><b>三段共用：</b>${m.common_styles.join('；')}</p>
        <p><b>不要：</b>${m.negative_styles.join('；')}</p>
        <p><b>段落：</b></p><ul>${m.sections.map(s => `<li>${s}</li>`).join('')}</ul>
      </details>`;
    setSrc($('audio', card), 'music/' + m.name);
    $('#music').append(card);
  }

  // ---------- 循环 ----------
  const L = SK.loop;
  if (L) {
    setSrc($('#seamAudio'), 'music/loop/main_b_loop_seam_preview');
    setSrc($('#twiceAudio'), 'music/loop/main_b_loop_x2');
    $('#seamAt').textContent = f1(L.seam_preview.seam_at_s, 2);
    $('#seamAt2').textContent = f1(L.loop_ms / 1000, 2);
    const s = L.seam, m = L.files.main;
    $('#loopFacts').innerHTML = `
      <tr><th>循环长度</th><td class="num">${L.bars} 小节 = ${f1(L.loop_ms, 3)} ms = ${L.loop_samples.toLocaleString()} 采样（整数）</td></tr>
      <tr><th>循环内节拍</th><td class="num">${f1(L.beat.bpm, 2)} BPM · 第一拍 ${f1(L.beat.first_beat_ms)} ms · 抖动 95% 在 ${f1(L.beat.jitter_ms.p95, 2)} ms 内</td></tr>
      <tr><th>接缝做法</th><td>末尾 ${L.seam_fade_ms} ms 淡出，开头保留原始起音</td></tr>
      <tr><th>接缝处起音强度</th><td class="num">${f1(s.onset_at_seam)}（曲内其他小节线：${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}，中位 ${f1(s.onset_at_inner_barlines.median)}）</td></tr>
      <tr><th>接缝前 30 ms 电平</th><td class="num">${f1(s.level_30ms_before_seam_db)} dB（其他小节线前：${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)} dB）</td></tr>
      <tr><th>编码后长度</th><td class="num">OGG 差 ${m.decoded_ogg.length_diff_samples} 采样、偏移 ${m.decoded_ogg.offset_ms} ms；M4A 差 ${m.decoded_m4a.length_diff_samples} 采样、偏移 ${m.decoded_m4a.offset_ms} ms（ffmpeg 解码）</td></tr>
      <tr><th>响度</th><td class="num">${f1(m.loudness.lufs)} LUFS · 真峰值 ${f1(m.loudness.true_peak_db)} dBTP</td></tr>`;
    const sc = SK.stem_check;
    if (sc) {
      const st = sc.stems, row = (k, n) => st[k] && st[k].percussive_share !== undefined ?
        `<tr><td>${n}</td><td class="num">${f1(st[k].level_vs_mix_db)} dB</td><td class="num">${f1(st[k].percussive_share * 100)}%</td><td class="num">${f1(st[k].below_250hz_share * 100)}%</td></tr>` :
        `<tr><td>${n}</td><td colspan="3">空轨（${st[k] ? f1(st[k].level_vs_mix_db) : '–'} dB）</td></tr>`;
      $('#stemFacts').innerHTML = `<tr><th>接口给的 6 轨</th><th>相对整曲</th><th>打击性能量</th><th>250 Hz 以下</th></tr>` +
        row('drums', '鼓') + row('bass', '贝斯') + row('guitar', '吉他') + row('other', '其他') + row('piano', '钢琴') + row('vocals', '人声') +
        `<tr><td colspan="4" class="small">整曲的打击性能量占 ${f1(sc.mix_percussive_share * 100)}%。六轨相加和原曲的差：${f1(sc.residual_vs_mix_db)} dB。
         游戏用的「其余」轨 = 原曲 − 鼓 − 贝斯，三轨相加严格等于原曲。分轨 ${L.stem_credits} 积分。</td></tr>` +
        (sc.bleed ? `<tr><td colspan="4" class="small">串音旁证：旋律漏进鼓轨的相关度 ${f1(sc.bleed.melody_in_drums.drums_vs_rest, 2)}（对照：吉他轨 ${f1(sc.bleed.melody_in_drums.control_guitar_vs_rest, 2)}，噪声底 ±${f1(sc.bleed.melody_in_drums.noise_floor_shuffled_p95, 2)}）；
         鼓漏进「其余」轨的高频瞬态最多 ${f1(sc.bleed.drums_in_other.other_vs_drums_hf_transient_db)} dB（相对鼓轨，${sc.bleed.drums_in_other.hits_checked} 次鼓击）。</td></tr>` : '');
    }
  }

  // ---------- 档位试听台 ----------
  // 假设值，只为了能听出区别；真正的数值由主线放在 src/data/
  const GEAR = {
    stems:  { 1: {d: 1, b: 1, o: 0,   lp: 500,   shelf: 0, vol: 1},
              2: {d: 1, b: 1, o: 0.8, lp: 2600,  shelf: 0, vol: 1},
              3: {d: 1, b: 1, o: 1,   lp: 20000, shelf: 0, vol: 1},
              4: {d: 1.25, b: 1, o: 1, lp: 20000, shelf: 4, vol: 1},
              lock: {d: 1, b: 0, o: 0, lp: 20000, shelf: 0, vol: 1} },
    filter: { 1: {d: 1, b: 1, o: 1, lp: 350,   shelf: 0, vol: 0.9},
              2: {d: 1, b: 1, o: 1, lp: 1800,  shelf: 0, vol: 1},
              3: {d: 1, b: 1, o: 1, lp: 20000, shelf: 0, vol: 1},
              4: {d: 1, b: 1, o: 1, lp: 20000, shelf: 4, vol: 1.08},
              lock: {d: 1, b: 1, o: 1, lp: 180, shelf: 0, vol: 0.8} },
  };
  const desc = (g) => `鼓 ×${g.d} · 贝斯 ×${g.b} · 其余 ×${g.o} · 低通 ${g.lp >= 20000 ? '全开' : g.lp + ' Hz'}${g.shelf ? ' · 高频 +' + g.shelf + ' dB' : ''}${g.vol !== 1 ? ' · 总音量 ×' + g.vol : ''}`;
  $('#gearTable').innerHTML = '<tr><th></th><th>分轨分层</th><th>整曲 + 滤波</th></tr>' +
    [['1', '1 档'], ['2', '2 档'], ['3', '3 档'], ['4', '4–5 档'], ['lock', '过热锁档']].map(([k, n]) =>
      `<tr><td>${n}</td><td>${desc(GEAR.stems[k])}</td><td>${desc(GEAR.filter[k])}</td></tr>`).join('') +
    '<tr><td>热量 ≥ 85%</td><td colspan="2">在上面的基础上混入 35% 的软削波失真</td></tr>';

  let ctx = null, bufs = {}, nodes = null, startAt = 0, raf = 0;
  const state = {mode: 'stems', gear: '3', heat: false, lock: false, solo: null};
  const b64buf = (s) => { const bin = atob(s), u = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; };
  async function audio() {
    if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === 'suspended') await ctx.resume();
    return ctx;
  }
  async function decode(group, key) {
    const id = group + '/' + key;
    if (!bufs[id]) bufs[id] = await (await audio()).decodeAudioData(b64buf(EMB[group][key]));
    return bufs[id];
  }
  function curve(k) { const n = 2048, c = new Float32Array(n);
    for (let i = 0; i < n; i++) { const x = i * 2 / n - 1; c[i] = Math.tanh(k * x) / Math.tanh(k); } return c; }
  function apply(now = false) {
    if (!nodes) return;
    const g = state.lock ? GEAR[state.mode].lock : GEAR[state.mode][state.gear];
    const t = ctx.currentTime, tc = now ? 0.001 : 0.06;
    const lv = {drums: g.d, bass: g.b, other: g.o};
    for (const k of ['drums', 'bass', 'other']) {
      const v = state.solo ? (state.solo === k ? 1 : 0) : lv[k];
      nodes.g[k].gain.setTargetAtTime(v, t, tc);
    }
    nodes.lp.frequency.setTargetAtTime(state.solo ? 20000 : g.lp, t, tc);
    nodes.shelf.gain.setTargetAtTime(state.solo ? 0 : g.shelf, t, tc);
    const wet = (state.heat && !state.solo) ? 0.35 : 0;
    nodes.wet.gain.setTargetAtTime(wet, t, tc);
    nodes.dry.gain.setTargetAtTime(1 - wet * 0.6, t, tc);
    nodes.master.gain.setTargetAtTime((window.SK_MUTE ? 0 : 0.85) * (state.solo ? 1 : g.vol), t, tc);
  }
  async function mxStart() {
    await audio();
    const names = ['drums', 'bass', 'other'];
    const bs = await Promise.all(names.map(n => decode('stems', n)));
    const sum = ctx.createGain(), lp = ctx.createBiquadFilter(), shelf = ctx.createBiquadFilter();
    lp.type = 'lowpass'; lp.Q.value = 0.7; lp.frequency.value = 20000;
    shelf.type = 'highshelf'; shelf.frequency.value = 5000; shelf.gain.value = 0;
    const dry = ctx.createGain(), wet = ctx.createGain(), ws = ctx.createWaveShaper(), master = ctx.createGain();
    ws.curve = curve(6); ws.oversample = '2x'; wet.gain.value = 0; master.gain.value = 0;
    sum.connect(lp).connect(shelf); shelf.connect(dry).connect(master); shelf.connect(ws).connect(wet).connect(master);
    master.connect(ctx.destination);
    const g = {}, srcs = [];
    startAt = ctx.currentTime + 0.08;
    names.forEach((n, i) => { const s = ctx.createBufferSource(); s.buffer = bs[i]; s.loop = true;
      g[n] = ctx.createGain(); s.connect(g[n]).connect(sum); s.start(startAt); srcs.push(s); });
    nodes = {g, lp, shelf, dry, wet, master, srcs, dur: bs[0].duration};
    apply(true);
    $('#mxPlay').textContent = '■'; $('#mxPlay').classList.add('on');
    tick();
  }
  function mxStop() {
    if (!nodes) return;
    nodes.srcs.forEach(s => { try { s.stop(); } catch (e) {} });
    nodes.master.disconnect(); nodes = null; cancelAnimationFrame(raf);
    $('#mxPlay').textContent = '▶'; $('#mxPlay').classList.remove('on');
    document.querySelectorAll('.dot').forEach(d => d.classList.remove('hit', 'one'));
    $('#mxPos').textContent = '小节 – / 32';
  }
  let lastBeat = -1;
  function tick() {
    if (!nodes) return;
    const beatDur = 60 / L.bpm, first = L.beat.first_beat_ms / 1000;
    const lat = (ctx.outputLatency || ctx.baseLatency || 0);
    let pos = (ctx.currentTime - lat - startAt);
    if (pos >= 0) {
      pos = pos % nodes.dur;
      const bi = Math.floor((pos - first) / beatDur + 1e-6);
      if (bi !== lastBeat && bi >= 0) {
        lastBeat = bi;
        document.querySelectorAll('.dot').forEach(d => {
          const on = Number(d.dataset.b) === bi % 4;
          d.classList.toggle('hit', on); d.classList.toggle('one', on && bi % 4 === 0);
          if (on) setTimeout(() => d.classList.remove('hit', 'one'), 110);
        });
        $('#mxPos').textContent = `小节 ${Math.floor(bi / 4) + 1} / ${L.bars}`;
      }
    }
    raf = requestAnimationFrame(tick);
  }
  window.SK_MIXER = {start: mxStart, stop: mxStop, state, get nodes() { return nodes; }, get ctx() { return ctx; }, decode};
  $('#mxPlay').onclick = async () => { if (nodes) { mxStop(); live(); } else { stopAll('mixer'); await mxStart(); live(); } };
  const sync = () => {
    document.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('on', b.dataset.mode === state.mode));
    document.querySelectorAll('[data-gear]').forEach(b => b.classList.toggle('on', !state.lock && b.dataset.gear === state.gear));
    $('[data-heat]').classList.toggle('on', state.heat); $('[data-heat]').classList.toggle('danger', state.heat);
    $('[data-lock]').classList.toggle('on', state.lock); $('[data-lock]').classList.toggle('danger', state.lock);
    document.querySelectorAll('[data-solo]').forEach(b => { b.classList.toggle('on', state.solo === b.dataset.solo); b.classList.add('cold'); });
    document.querySelectorAll('[data-mode]').forEach(b => b.classList.add('cold'));
    apply();
  };
  document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { state.mode = b.dataset.mode; sync(); });
  document.querySelectorAll('[data-gear]').forEach(b => b.onclick = () => { state.gear = b.dataset.gear; state.lock = false; state.solo = null; sync(); });
  $('[data-heat]').onclick = () => { state.heat = !state.heat; sync(); };
  $('[data-lock]').onclick = () => { state.lock = !state.lock; state.solo = null; sync(); };
  document.querySelectorAll('[data-solo]').forEach(b => b.onclick = () => { state.solo = state.solo === b.dataset.solo ? null : b.dataset.solo; sync(); });
  sync();

  // ---------- 简单播放按钮（音效、旁白共用）----------
  let cur = null, curBtn = null;
  function playBtn(btn, base) {
    btn.onclick = () => {
      const same = cur && curBtn === btn;
      stopAll(null);
      if (same) return;
      cur = new Audio(base + EXT); cur.muted = !!window.SK_MUTE; curBtn = btn; btn.classList.add('on');
      cur.onended = () => { btn.classList.remove('on'); cur = null; live(); };
      cur.play(); live();
    };
  }

  // ---------- 同一时间只放一条；右上角一键全停 ----------
  const rapid = [];
  function stopAll(except) {
    document.querySelectorAll('audio').forEach(a => { if (a !== except && !a.paused) a.pause(); });
    if (cur) { cur.pause(); if (curBtn) curBtn.classList.remove('on'); cur = null; }
    if (except !== 'mixer' && nodes) mxStop();
    while (rapid.length) { try { rapid.pop().stop(); } catch (e) {} }
    live();
  }
  function live() {
    const any = !!nodes || !!cur || [...document.querySelectorAll('audio')].some(a => !a.paused);
    $('#stopAll').classList.toggle('live', any);
  }
  document.addEventListener('play', e => { if (e.target.tagName === 'AUDIO') { stopAll(e.target); live(); } }, true);
  ['pause', 'ended'].forEach(ev => document.addEventListener(ev, live, true));
  $('#stopAll').onclick = () => stopAll(null);
  window.SK_STOP_ALL = stopAll;

  // ---------- 音效 ----------
  const groups = {};
  for (const s of SK.sfx) (groups[s.id] = groups[s.id] || []).push(s);
  const gname = {sfx_slash_2: '挥砍（横扫）', sfx_hit: '金属受击', sfx_kill_small: '小怪击杀', sfx_upshift: '升档', sfx_overheat_boom: '过热爆炸'};
  const rapidable = {sfx_slash_2: 170, sfx_hit: 90, sfx_kill_small: 130};
  for (const id in groups) {
    const card = el('div', {class: 'card'});
    card.innerHTML = `<h3>${gname[id] || id} <code>${id}</code></h3>`;
    for (const s of groups[id]) {
      const r = el('div', {class: 'sfxrow'});
      r.innerHTML = `<button class="play">▶</button><div class="what"><div>${s.what}</div>
        <div class="small">${f1(s.duration_s, 2)} 秒（要了 ${s.seconds} 秒）· 起音 ${f1(s.attack_to_half_peak_ms)} ms · 峰值 ${f1(s.peak_dbfs)} dBFS · ${s.credits} 积分</div>
        <details><summary>提示词</summary><p>${s.text}</p><p><code>${s.model}</code> · prompt_influence ${s.influence}</p></details></div>`;
      playBtn($('button', r), 'sfx/' + s.file);
      card.append(r);
    }
    if (rapidable[id]) {
      const row = el('div', {class: 'row'});
      row.innerHTML = `<button>连打 12 下</button><span class="small">两个取向随机挑 + ±5% 音高，间隔 ${rapidable[id]} ms</span>`;
      $('button', row).onclick = async () => {
        await audio();
        const bs = await Promise.all(groups[id].map(s => decode('sfx', s.file)));
        const out = ctx.createGain(); out.gain.value = window.SK_MUTE ? 0 : 0.8; out.connect(ctx.destination);
        const t0 = ctx.currentTime + 0.05;
        for (let i = 0; i < 12; i++) { const s = ctx.createBufferSource();
          s.buffer = bs[Math.floor(Math.random() * bs.length)]; s.detune.value = (Math.random() * 2 - 1) * 85;
          s.connect(out); s.start(t0 + i * rapidable[id] / 1000); rapid.push(s); }
      };
      card.append(row);
    }
    $('#sfx').append(card);
  }

  // ---------- 旁白 ----------
  const models = [...new Set(SK.vo.map(v => v.model))];
  const mname = {eleven_v4: 'Eleven v4（最新一代）', eleven_v3: 'Eleven v3（上一代）'};
  for (const model of models) {
    const rows = SK.vo.filter(v => v.model === model);
    const lines = [...new Set(rows.map(v => v.line))], voices = [...new Set(rows.map(v => v.voice))];
    const card = el('div', {class: 'card', style: 'margin-bottom:14px'});
    let h = `<h3>${mname[model] || model} <code>${model}</code></h3><table class="vo"><tr><th>嗓音</th>${lines.map(l => `<th>${l}</th>`).join('')}</tr>`;
    for (const vn of voices) {
      const first = rows.find(v => v.voice === vn);
      h += `<tr><td><b>${vn}</b><div class="small">${first.voice_what}</div></td>` + lines.map(l => {
        const v = rows.find(x => x.voice === vn && x.line === l);
        return v ? `<td><button class="play" data-vo="vo/${model}/${v.voice_key}_${v.line_key}">▶</button><div class="small">${f1(v.duration_s, 2)} 秒 · ${f1(v.loudness_after.lufs)} LUFS</div></td>` : '<td>–</td>';
      }).join('') + '</tr>';
    }
    h += '</table>';
    const any = rows[0];
    h += `<details><summary>参数</summary><p>写给模型的文本带表演提示，例如 <code>${any.text}</code></p>
      <p>stability ${any.settings.stability} · similarity_boost ${any.settings.similarity_boost} · style ${any.settings.style} · 每条 ${any.credits} 积分上下 · 处理到 −16 LUFS、真峰值不超过 −1 dBTP、单声道</p></details>`;
    card.innerHTML = h;
    card.querySelectorAll('[data-vo]').forEach(b => playBtn(b, b.dataset.vo));
    $('#vo').append(card);
  }

  // ---------- 自检：地址后面加 #selfcheck，静音加载页面上所有音频并把结果写进页面 ----------
  if (location.hash === '#selfcheck') (async () => {
    const pre = document.createElement('pre'); pre.id = 'selfcheck'; document.body.append(pre);
    const out = {protocol: location.protocol, embedStems: Object.keys(EMB.stems).length, embedSfx: Object.keys(EMB.sfx).length, stage: 'start'};
    const show = () => { pre.textContent = 'SELFCHECK ' + JSON.stringify(out); };
    show();
    const check = (url) => new Promise(res => { const a = new Audio(); a.muted = true; a.preload = 'metadata';
      a.onloadedmetadata = () => res({url, ok: true}); a.onerror = () => res({url, ok: false});
      setTimeout(() => res({url, ok: 'timeout'}), 8000); a.src = url; });
    const urls = new Set();
    document.querySelectorAll('audio source').forEach(s => urls.add(s.getAttribute('src')));
    SK.sfx.forEach(s => ['.ogg', '.m4a'].forEach(e => urls.add('sfx/' + s.file + e)));
    document.querySelectorAll('[data-vo]').forEach(b => ['.ogg', '.m4a'].forEach(e => urls.add(b.dataset.vo + e)));
    const res = await Promise.all([...urls].map(check));
    out.total = res.length; out.loaded = res.filter(x => x.ok === true).length; out.bad = res.filter(x => x.ok !== true); out.stage = 'audio-checked'; show();
    try { const C = window.OfflineAudioContext || window.webkitOfflineAudioContext; const oc = new C(2, 44100, 44100);
      const b = await oc.decodeAudioData(b64buf(EMB.stems.drums)); out.stemDecodedSamples = b.length; out.stemSampleRate = b.sampleRate;
    } catch (e) { out.decodeError = String(e); }
    out.stage = 'done'; show();
  })();

  // ---------- 没验证 ----------
  $('#unverified').innerHTML = `<ul>
    <li>所有「好不好听、像不像」都没验证：我只能量数字，听不了。分轨有没有明显串音，要你在试听台用「单听一轨」判断。</li>
    <li>A 曲的小节线落在哪一拍没确定（开头有半拍弱起）；B、C 的第一拍就是重拍。</li>
    <li>循环在 ffmpeg 和 Chromium 里核对过：OGG 和 M4A 解码后长度一致、没有偏移。Safari 和 Firefox 没测。</li>
    <li>音乐和游戏画面的实际同步（浏览器输出延迟）没测，要等主线接上以后看。</li>
    <li>音效的「连打」只是在这个页面里模拟，没在游戏里和音乐一起听过。</li>
  </ul>`;
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

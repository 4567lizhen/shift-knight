"""生成第二批（量产）的试听页：review/音频样张/试听-第二批.html + data2/embed.js。

和第一批的试听页一样双击就能开：普通播放走 <audio>，需要无缝循环、分轨同步、连打的部分
用 WebAudio，音频以 base64 放在 data2/embed.js 里（file:// 下不能 fetch）。
档位试听台的参数抄自 src/data/audio.ts 当时的值（主线标的是「假设」），只为了让试听和游戏里听到的一致。
"""
from __future__ import annotations

import base64
import json
import sys
from collections import defaultdict
from pathlib import Path

import b2_defs as D
import el
import ff
import process as P

REVIEW = el.REVIEW
DATA = REVIEW / "data2"
EMB = P.WORK / "b2" / "embed"


def load(name: str, base: Path = DATA):
    p = base / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def small_ogg(wav: Path, key: str, q: float = 3) -> str:
    """给 embed.js 用的小码率副本。"""
    EMB.mkdir(parents=True, exist_ok=True)
    out = EMB / f"{key}.ogg"
    if not out.exists() or out.stat().st_mtime < wav.stat().st_mtime:
        ff.run(["-i", str(wav), "-ar", "44100", "-c:a", "libvorbis", "-q:a", str(q), str(out)])
    return base64.b64encode(out.read_bytes()).decode("ascii")


def main() -> None:
    vo = load("vo.json") or []
    vo_check = load("vo_check.json") or {}
    sfx = load("sfx.json") or []
    boss = load("loop_boss.json")
    boss_full = load("boss_full.json")
    menu = load("loop_menu.json")
    village = load("loop_village.json")
    serpents = [x for x in (load("loop_boss_serpent.json"), load("loop_boss_serpent_b.json")) if x]
    mk2s = [x for x in (load("loop_boss_mk2.json"), load("loop_boss_mk2_p2.json"), load("loop_boss_mk2_p3.json")) if x]
    stingers = load("stingers.json") or []
    # 第十七批（2026-11-30）：第二关战斗曲三个方向的小样
    FORGE_DESC = {
        "forge_e1": ("dubstep：半拍的鼓（军鼓在第 3 拍），贝斯一直在 F 上（提示词要它会吼、会变声），主奏在贝斯的空档里弯音、滑音（照提示词，没听过）。"
                     "注意它和 MK II 阶段一都是半拍，BOSS 来时少了「掉到半拍」那一下对比。",
                     "F（低音 40 小节都在 F 上，靠贝斯音色变来变去撑着）"),
        "forge_e2": ("complextro / 电子浩室：轻的四拍底鼓 + 拍手，贝斯每拍换一种音色、切得很碎，主奏带滑音（这两样照提示词，没听过）。低频最多（150 Hz 以下 73%）。",
                     "F（低音几乎一直在 F 上）"),
        "forge_e3": ("旋律 dubstep / future bass：提示词要的是很大的弯音和弦、上下滑的主奏（没听过）；鼓最轻（量的：大鼓只在每小节第 1 拍），频段最匀（2–6 kHz 12%）。"
                     "高潮也是半拍，和 MK II 阶段一一样。",
                     "F 小调：低音每两小节换一次，F – 降 A – 降 E – 降 B"),
        "forge_a_edm": ("（第二轮）管风琴还是主奏（飞快的琶音 + 往上冲的主旋律），底下换成现代 EDM：四拍底鼓、一呼一吸的超锯齿和弦、粗合成器贝斯，铁砧和低音铜管点缀。"
                        "整个循环 32 小节都是全力，没有变小的地方。",
                        "以 F 为中心（低音在 F、降 G、降 A、G 之间走，半音挤着走）。和 MK II 同一个主音"),
        "forge_b_edm": ("（第二轮）手摇琴还是主奏，两把锤子砸铁砧叠在 EDM 鼓上，底下四拍底鼓、超锯齿和弦、合成器贝斯。"
                        "<b>每 16 小节最后 2 小节会收一下</b>（小 4–10 dB，EDM 常见的「憋一下再砸进来」），循环里有两处。2–6 kHz 只占 4%（第一轮的 B 是 18%），手摇琴可能被 EDM 盖住了。",
                        "D 小调附近（低音在 A、D、C 上）。手摇琴常见的定弦就是 D / G，两轮都被它拉到 D 上，写 F 小调没用"),
        "forge_a": ("（第一轮）蒸汽管风琴弹飞快的琶音当主奏，重摇滚鼓，管风琴低音 + 合成器低音，铁砧和低音铜管点缀。对上「疯狂机械师」：乱、急。",
                    "F 小调：低音在 F 和 C 之间走，带还原 E（和声小调的味道）。和 MK II 同调"),
        "forge_b2": ("（第一轮）手摇琴（带摇把的中世纪乐器）拉主旋律，两把锤子轮流砸铁砧打拍子，低音弦乐走贝斯。对上「整座锻造厂在干活」。",
                     "D 小调（要的是 F 小调，模型没听）。接 MK II 时往上抬一个小三度，是「更紧张」不是打架"),
        "forge_c": ("（第一轮）军鼓 + 圆号小号主旋律，大号走低音。对上「制造仓一直往外放铁人」。<b>没过关，不能直接用</b>：试了三次（换了两次写法），"
                    "三次都是节拍偏松（每拍偏离网格的 95% 分位 16–36 ms，A、B 是 2–8 ms）、低音 40 小节里几乎一直是同一个音。这里放的是三次里最好的第一次，只给你听个意思。",
                    "G 上一个持续音，40 小节不动"),
    }
    forge = []
    for nm in ("forge_e1", "forge_e2", "forge_e3", "forge_a_edm", "forge_b_edm", "forge_a", "forge_b2", "forge_c"):
        pr, pk = load(f"prof_{nm}.json"), load(f"pick_{nm}.json")
        if pr and pk:
            fl = sorted(r["flatness"] for r in pr["per4"])
            forge.append({"name": nm, "title": pk["title"], "desc": FORGE_DESC[nm][0], "key_note": FORGE_DESC[nm][1], "failed": nm == "forge_c", "round": 3 if nm.startswith("forge_e") else (2 if nm.endswith("_edm") else 1), "prof": {k: pr[k] for k in (
                "bpm", "stable", "key", "key_r", "bands_pct", "bars")}, "flat_med": fl[len(fl) // 2],
                "pick": pk["pick"], "beat": pk["beat"], "seam": pk["seam"], "lufs": pk["loudness"]["lufs"],
                "credits": pk["credits"], "seam_at": pk["seam_preview"]["seam_at_s"] if "seam_at_s" in pk["seam_preview"] else 6.857})
    main_loop = load("loop.json", REVIEW / "data")

    led = [json.loads(x) for x in el.LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    by_kind = defaultdict(int)
    for e in led:
        if e.get("batch") == 2:
            by_kind[e.get("kind", "其他")] += int(e.get("credits", 0))
    cost = {"total": sum(by_kind.values()), "by_kind": dict(by_kind), "cap": 8000}

    for v in vo:
        v["heard"] = (vo_check.get(v["key"]) or {}).get("heard")
        v["heard_ok"] = (vo_check.get(v["key"]) or {}).get("ok")

    embed = {"stems": {}, "sfx": {}, "loops": {}}
    tracks = {}
    if main_loop:
        w = P.WORK / "music" / "loop"
        embed["stems"]["main"] = {k: small_ogg(w / f"main_{k}_b_loop.wav", f"main_{k}") for k in ("drums", "bass", "other")}
        tracks["main"] = {"title": "主战斗（B 电子摇滚）", "bpm": main_loop["bpm"], "bars": main_loop["bars"],
                          "firstBeatMs": main_loop["beat"]["first_beat_ms"]}
    if boss:
        w = P.WORK / "b2" / "music"
        embed["stems"]["boss"] = {k: small_ogg(w / f"boss_{k}_loop.wav", f"boss_{k}") for k in ("drums", "bass", "other")}
        tracks["boss"] = {"title": "BOSS（A 交响摇滚）", "bpm": boss["bpm"], "bars": boss["bars"],
                          "firstBeatMs": boss["beat"]["first_beat_ms"]}
    for sp in serpents:
        pre = next(k for k in sp["files"] if not k.endswith(("_drums", "_bass", "_other")))  # boss_serpent / boss_serpent_b
        w = P.WORK / "b2" / "music"
        embed["stems"][pre] = {k: small_ogg(w / f"{pre}_{k}_loop.wav", f"{pre}_{k}") for k in ("drums", "bass", "other")}
        tracks[pre] = {"title": "巨蛇 " + sp["title"], "bpm": sp["bpm"], "bars": sp["bars"], "firstBeatMs": sp["beat"]["first_beat_ms"]}
    for sp in mk2s:
        pre = next(k for k in sp["files"] if not k.endswith(("_drums", "_bass", "_other")))  # boss_mk2 / _p2 / _p3
        w = P.WORK / "b2" / "music"
        embed["stems"][pre] = {k: small_ogg(w / f"{pre}_{k}_loop.wav", f"{pre}_{k}") for k in ("drums", "bass", "other")}
        tracks[pre] = {"title": sp["title"], "bpm": sp["bpm"], "bars": sp["bars"], "firstBeatMs": sp["beat"]["first_beat_ms"]}
    # 第十七批：第二关锻造室的战斗曲（定稿 E2），进档位试听台
    fl = load("loop_forge.json")
    if fl:
        w = P.WORK / "b2" / "music"
        embed["stems"]["forge"] = {k: small_ogg(w / f"forge_{k}_loop.wav", f"forge_{k}") for k in ("drums", "bass", "other")}
        tracks["forge"] = {"title": "第二关锻造室（E2 complextro）", "bpm": fl["bpm"], "bars": fl["bars"],
                           "firstBeatMs": max(0, fl["beat"]["first_beat_ms"])}
    if menu:
        embed["loops"]["menu"] = small_ogg(P.WORK / "b2" / "music" / "menu_loop.wav", "menu", q=4)
    if village:
        embed["loops"]["village"] = small_ogg(P.WORK / "b2" / "music" / "village_loop.wav", "village", q=4)
    for s in sfx:
        b = base64.b64encode((REVIEW / "b2" / "sfx" / f"{s['file']}.ogg").read_bytes()).decode("ascii")
        embed["sfx"][s["file"]] = b
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "embed.js").write_text("window.SK_EMBED = " + json.dumps(embed) + ";\n", encoding="utf-8")

    page = {"vo": vo, "sfx": sfx, "boss": boss, "boss_full": boss_full, "menu": menu, "village": village, "serpents": serpents,
            "stingers": stingers, "mk2": mk2s, "forge": forge,
            "tracks": tracks, "cost": cost, "sfx_volume": D.SFX_VOLUME,
            "voice": D.VOICE["name"], "vo_model": D.VO_MODEL}
    html = TEMPLATE.replace("/*__DATA__*/", "window.SK = " + json.dumps(page, ensure_ascii=False) + ";")
    (REVIEW / "试听-第二批.html").write_text(html, encoding="utf-8")
    print("已写", REVIEW / "试听-第二批.html", "| embed.js", round((DATA / "embed.js").stat().st_size / 1e6, 2), "MB",
          "| 第二批积分", cost["total"])


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shift Knight 音频 · 第二批（量产）</title>
<style>
  :root { --bg: #14161a; --panel: #1d2026; --panel2: #262a32; --line: #343945;
    --text: #e8e6e1; --dim: #9aa0ab; --heat: #ff8a3d; --hot: #ff4d3d; --cyan: #4fd8e0; --ok: #7bd88f; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
    font: 15px/1.6 "Segoe UI", "Microsoft YaHei", system-ui, sans-serif; }
  main { max-width: 1120px; margin: 0 auto; padding: 28px 20px 80px; }
  h1 { font-size: 26px; margin: 0 0 4px; }
  h2 { font-size: 20px; margin: 44px 0 14px; padding-bottom: 8px; border-bottom: 1px solid var(--line); }
  h3 { font-size: 16px; margin: 0 0 8px; }
  .sub, .small { color: var(--dim); } .small { font-size: 12.5px; }
  .grid { display: grid; gap: 14px; } .g2 { grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); }
  .g3 { grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px; }
  audio { width: 100%; height: 36px; margin: 8px 0; }
  table { border-collapse: collapse; width: 100%; font-size: 13.5px; }
  td, th { padding: 5px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
  th { color: var(--dim); font-weight: 500; white-space: nowrap; } td.num { font-variant-numeric: tabular-nums; }
  .tag { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px;
    background: var(--panel2); color: var(--dim); margin-right: 6px; }
  .tag.ok { color: var(--ok); } .tag.warn { color: var(--heat); } .tag.new { color: var(--cyan); }
  details { margin-top: 6px; } summary { cursor: pointer; color: var(--dim); font-size: 13px; }
  details p { font-size: 13px; color: var(--dim); margin: 4px 0; }
  code { background: var(--panel2); padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }
  button { font: inherit; color: var(--text); background: var(--panel2); border: 1px solid var(--line);
    border-radius: 8px; padding: 7px 14px; cursor: pointer; }
  button:hover { border-color: var(--dim); }
  button.on { background: var(--heat); color: #1a1208; border-color: var(--heat); font-weight: 600; }
  button.on.cold { background: var(--cyan); border-color: var(--cyan); color: #06282b; }
  button.on.danger { background: var(--hot); border-color: var(--hot); color: #fff; }
  button.play { width: 40px; height: 40px; border-radius: 50%; padding: 0; font-size: 15px; flex: none; }
  button.play.on { background: var(--cyan); border-color: var(--cyan); color: #06282b; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 10px 0; }
  .row .lab { color: var(--dim); width: 76px; font-size: 13px; }
  .beats { display: flex; gap: 10px; align-items: center; }
  .dot { width: 22px; height: 22px; border-radius: 50%; background: var(--panel2); border: 1px solid var(--line);
    transition: transform .12s ease-out, background .12s; }
  .dot.hit { background: var(--cyan); transform: scale(1.35); transition: none; }
  .dot.hit.one { background: var(--heat); }
  .item { display: flex; gap: 12px; align-items: center; padding: 9px 0; border-bottom: 1px solid var(--line); }
  .item:last-child { border-bottom: 0; } .item .what { flex: 1; min-width: 0; }
  .vo { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
  .vo .cell { display: flex; gap: 10px; align-items: center; background: var(--panel2); border-radius: 8px; padding: 10px; }
  .bar { height: 8px; background: var(--panel2); border-radius: 4px; overflow: hidden; margin-top: 6px; }
  .bar > i { display: block; height: 100%; background: var(--cyan); }
  #stopAll { position: fixed; top: 14px; right: 18px; z-index: 20; padding: 9px 16px; font-weight: 600;
    background: var(--panel2); border-color: var(--dim); box-shadow: 0 4px 14px rgba(0,0,0,.45); }
  #stopAll.live { background: var(--hot); border-color: var(--hot); color: #fff; }
  input[type=range] { accent-color: var(--cyan); width: 160px; }
</style>
</head>
<body>
<button id="stopAll">■ 全部停止</button>
<main>
  <h1>Shift Knight 音频 · 第二批（量产）</h1>
  <div class="sub">2026-11-10 · 按你定的方向出的全套第一版：B 主战斗、A 打 BOSS、分轨分层、Adam 旁白</div>
  <div class="card" style="margin-top:16px"><div id="cost"></div></div>

  <h2>一、音乐</h2>
  <div class="card" id="forgeCard" style="margin-bottom:12px">
    <h3>第二关战斗曲：你挑了 E2，已登记成 <code>music_forge</code> <span class="tag new">新</span></h3>
    <div class="small"><b>E2 已经拆了分轨（鼓、贝斯、其余三条都有声音）、做成循环、登记进清单，上面的档位试听台里能切档位、过热听。</b>
      下面三版是第三轮的小样（E2 的循环就是它卡片里那段）。</div>
    <div class="small"><b>起伏是用分轨排的</b>（你说「用分轨把起伏排出来」）：1–12 小节高潮 → 13–16 落下来（底鼓拿掉、贝斯只留低的）→
      17–20 底鼓回来 → 21–24 三条一起高通扫上去、越来越薄，第 24 小节最后一拍全静 → 25–32 高潮，贝斯整个砸回来。高潮和排之前一样响。</div>
    <div class="row"><span class="lab">排过的</span><span class="small">游戏里现在放的（整段循环，会自己接回开头）</span></div>
    <audio controls loop preload="none" id="forgeArr"></audio>
    <div class="row"><span class="lab">那一段</span><span class="small">第 9–28 小节：高潮 → 落下来 → 冲上去 → 砸回来（20 小节，34 秒）</span></div>
    <audio controls preload="none" id="forgeWave"></audio>
    <div class="row"><span class="lab">排之前</span><span class="small">原样，对照用</span></div>
    <audio controls loop preload="none" id="forgeFlat"></audio>
    <div class="small">你说想要《孤胆车神：维加斯》原声那种感觉（有起伏、鼓不抢、大量滑音和变声贝斯），这一轮是三种 EDM：
      E1 dubstep、E2 complextro、E3 旋律 dubstep / future bass。都没有人声、没有管风琴和手摇琴，第二关的味道放在金属、机器吼的音色和铁砧里。
      都是 140 BPM、32 小节无缝循环、节拍很稳。<b>「有起伏」我没做出来</b>：每版都写了「铺垫 → 高潮 → 变奏 → 再铺垫」，又换了一种写法重出一次，
      量下来 32 小节里每个频段每小节的电平都只差 2–3 dB，铺垫和高潮分不太开。滑音、变声贝斯有多少我量不出来，要你听。前两轮收在最下面。
      都还没拆分轨，所以不在下面的档位试听台里——挑定的那一版再拆。音量都拉到同一个响度（−16 LUFS），和游戏里一样。</div>
    <div class="row"><span class="lab">对照</span><span class="small">第一关现在的曲子 <code>music_main</code>（第二关现在也放它）</span></div>
    <audio controls preload="none" id="forgeRef"></audio>
    <div id="forgeCards"></div>
    <details style="margin-top:10px"><summary>前两轮：加 EDM 的管风琴 / 手摇琴；第一轮的管风琴、手摇琴、进行曲（没过关）</summary><div id="forgeOld"></div></details>
  </div>
  <div class="grid g2">
    <div class="card">
      <h3>档位试听台</h3>
      <div class="row"><span class="lab">曲子</span><span id="trackBtns"></span></div>
      <div class="row">
        <button id="mxPlay" class="play">▶</button>
        <div class="beats"><span class="dot" data-b="0"></span><span class="dot" data-b="1"></span><span class="dot" data-b="2"></span><span class="dot" data-b="3"></span></div>
        <span class="small" id="mxPos">小节 – / 32</span>
      </div>
      <div class="row"><span class="lab">档位</span>
        <button data-gear="1">1 档</button><button data-gear="2">2 档</button><button data-gear="3" class="on">3 档</button>
        <button data-gear="4">4 档</button><button data-gear="5">5 档</button>
      </div>
      <div class="row"><span class="lab">热量</span>
        <button data-heat="1">热量 ≥ 85%</button><button data-lock="1">过热锁档</button>
      </div>
      <div class="row"><span class="lab">单听一轨</span>
        <button data-solo="drums">鼓</button><button data-solo="bass">贝斯</button><button data-solo="other">其余</button>
      </div>
      <div class="row"><span class="lab">叠上打斗</span>
        <button id="fight">模拟打斗 8 秒</button>
      </div>
      <details><summary>各档做了什么（抄自游戏代码里现在的数值）</summary><table id="gearTable"></table></details>
    </div>
    <div class="card">
      <h3>BOSS 曲 <span class="tag new">新</span></h3>
      <div class="small">接缝试听：最后 4 小节接回开头 4 小节，接缝在 <b id="bossSeamAt"></b> 秒处</div>
      <audio controls preload="none" id="bossSeam"></audio>
      <div class="small">生成出来的整段（没切循环，结尾是自然收掉的）</div>
      <audio controls preload="none" id="bossFull"></audio>
      <table id="bossFacts"></table>
    </div>
    <div class="card">
      <h3>主菜单循环 <span class="tag new">新</span></h3>
      <div class="row"><button class="play" id="menuLoop">▶</button><span class="small">无缝循环播放</span></div>
      <table id="menuFacts"></table>
    </div>
    <div class="card">
      <h3>第一关 BOSS 污泥巨蛇：两版战斗曲，挑一版 <span class="tag new">新</span></h3>
      <div class="small">上面「档位试听台」的曲子里多了这两版，可以切档位、过热听。这里是接缝试听和量出来的数。</div>
      <div id="serpentCards"></div>
    </div>
    <div class="card">
      <h3>第二关 BOSS MK II：三段战斗曲，跟着阶段换 <span class="tag new">新</span></h3>
      <div class="small">上面「档位试听台」里多了这三段，可以切档位、过热听。三段同一个速度、同一套乐器，换阶段时换下一段。</div>
      <div class="small">换阶段连起来听（照代码的做法：爆炸那一刻旧的一段 0.4 秒淡出、新的一段从头开始）：
        阶段一最后 8 小节 → 双腿炸开 → 阶段二 8 小节 → 最后一片护甲碎 → 阶段三 8 小节</div>
      <audio controls preload="none" id="mk2Phases"></audio>
      <div id="mk2Cards"></div>
    </div>
    <div class="card">
      <h3>村庄音乐（新手教学关）<span class="tag new">新</span></h3>
      <div class="row"><button class="play" id="villageLoop">▶</button><span class="small">无缝循环播放</span></div>
      <div class="row"><button class="play" id="villageBoth">▶</button><span class="small">音乐 + 村庄环境一起（照清单音量，和游戏里一样的比例）</span></div>
      <div class="small">接缝试听：最后 4 小节接回开头 4 小节，接缝在 <b id="villageSeamAt"></b> 秒处</div>
      <audio controls preload="none" id="villageSeam"></audio>
      <table id="villageFacts"></table>
    </div>
    <div class="card">
      <h3>通关 / 失败尾声 <span class="tag new">新</span></h3>
      <div id="stingers"></div>
    </div>
  </div>

  <h2>二、旁白（12 句，Adam）</h2>
  <div class="card"><div class="vo" id="vo"></div>
    <details><summary>参数</summary><p id="voParams"></p></details>
  </div>

  <h2>三、音效</h2>
  <div class="grid g2" id="sfx"></div>

  <h2>没验证的</h2>
  <div class="card small" id="unverified"></div>
</main>

<script>/*__DATA__*/</script>
<script src="data2/embed.js"></script>
<script>
(() => {
  const SK = window.SK, EMB = window.SK_EMBED || {stems: {}, sfx: {}, loops: {}};
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const el = (tag, attrs = {}, html = '') => { const e = document.createElement(tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]); e.innerHTML = html; return e; };
  const EXT = document.createElement('audio').canPlayType('audio/ogg; codecs="vorbis"') ? '.ogg' : '.m4a';
  const f1 = (x, n = 1) => (x === null || x === undefined) ? '–' : Number(x).toFixed(n);
  const setSrc = (a, base) => { a.innerHTML = `<source src="${base}.ogg" type="audio/ogg"><source src="${base}.m4a" type="audio/mp4">`; };
  const vol = () => window.SK_MUTE ? 0 : 1;

  // ---------- 积分 ----------
  const c = SK.cost, kn = {music: '音乐', stems: '分轨', sfx: '音效', vo: '旁白', stt: '语音识别核对'};
  $('#cost').innerHTML = `<div class="small">这一批花了 <b>${c.total.toLocaleString()}</b> 积分（上限 ${c.cap.toLocaleString()}）：` +
    Object.entries(c.by_kind).map(([k, v]) => `${kn[k] || k} ${v.toLocaleString()}`).join(' · ') +
    `</div><div class="bar"><i style="width:${Math.min(100, c.total / c.cap * 100)}%"></i></div>`;

  // ---------- WebAudio 公共部分 ----------
  let ctx = null; const bufs = {};
  const b64buf = (s) => { const bin = atob(s), u = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; };
  async function audio() { if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === 'suspended') await ctx.resume(); return ctx; }
  async function decode(id, b64) { if (!bufs[id]) bufs[id] = await (await audio()).decodeAudioData(b64buf(b64)); return bufs[id]; }
  const sfxBuf = (file) => decode('sfx/' + file, EMB.sfx[file]);

  // ---------- 档位试听台（数值抄自 src/data/audio.ts，2026-11-10） ----------
  const LAYERS = {
    1: {d: 1, b: 1, o: 0, lp: 1100, shelf: 0}, 2: {d: 1, b: 1, o: 0.8, lp: 4500, shelf: 0},
    3: {d: 1, b: 1, o: 1, lp: 20000, shelf: 0}, 4: {d: 1.15, b: 1, o: 1, lp: 20000, shelf: 3},
    5: {d: 1.25, b: 1.05, o: 1, lp: 20000, shelf: 5}, lock: {d: 1, b: 0, o: 0, lp: 20000, shelf: 0},
  };
  const MUSIC_GAIN = 0.7 * 0.8, SFX_SETTING = 0.9, MASTER = 0.8;  // manifest 音量 × 设置里的默认值
  const desc = (g) => `鼓 ×${g.d} · 贝斯 ×${g.b} · 其余 ×${g.o} · 低通 ${g.lp >= 20000 ? '全开' : g.lp + ' Hz'}${g.shelf ? ' · 高频 +' + g.shelf + ' dB' : ''}`;
  $('#gearTable').innerHTML = [['1', '1 档'], ['2', '2 档'], ['3', '3 档'], ['4', '4 档'], ['5', '5 档'], ['lock', '过热锁档']]
    .map(([k, n]) => `<tr><td>${n}</td><td>${desc(LAYERS[k])}</td></tr>`).join('') +
    '<tr><td>热量 ≥ 85%</td><td>混入 35% 的失真</td></tr>';

  let nodes = null, startAt = 0, raf = 0, lastBeat = -1;
  const state = {track: Object.keys(SK.tracks)[0], gear: '3', heat: false, lock: false, solo: null};
  function curve(amount) { const n = 2048, c = new Float32Array(n), k = amount;
    for (let i = 0; i < n; i++) { const x = i * 2 / n - 1; c[i] = (1 + k) * x / (1 + k * Math.abs(x)); } return c; }
  function apply(now = false) {
    if (!nodes) return;
    const g = state.lock ? LAYERS.lock : LAYERS[state.gear];
    const t = ctx.currentTime, tc = now ? 0.001 : 0.08;
    const lv = {drums: g.d, bass: g.b, other: g.o};
    for (const k of ['drums', 'bass', 'other'])
      nodes.g[k].gain.setTargetAtTime(state.solo ? (state.solo === k ? 1 : 0) : lv[k], t, tc);
    nodes.lp.frequency.setTargetAtTime(state.solo ? 20000 : g.lp, t, tc);
    nodes.shelf.gain.setTargetAtTime(state.solo ? 0 : g.shelf, t, tc);
    const wet = (state.heat && !state.solo) ? 0.35 : 0;
    nodes.wet.gain.setTargetAtTime(wet, t, tc);
    nodes.dry.gain.setTargetAtTime(1 - wet * 0.5, t, tc);
    nodes.master.gain.setTargetAtTime(vol() * MUSIC_GAIN * MASTER * 1.6, t, tc);
  }
  async function mxStart() {
    await audio();
    const names = ['drums', 'bass', 'other'], tr = state.track;
    const bs = await Promise.all(names.map(n => decode(`stems/${tr}/${n}`, EMB.stems[tr][n])));
    if (nodes) mxStop();
    const sum = ctx.createGain(), lp = ctx.createBiquadFilter(), shelf = ctx.createBiquadFilter();
    lp.type = 'lowpass'; lp.Q.value = 0.8; lp.frequency.value = 20000;
    shelf.type = 'highshelf'; shelf.frequency.value = 4000; shelf.gain.value = 0;
    const dry = ctx.createGain(), wet = ctx.createGain(), ws = ctx.createWaveShaper(), master = ctx.createGain();
    ws.curve = curve(12); ws.oversample = '2x'; wet.gain.value = 0; master.gain.value = 0;
    sum.connect(lp).connect(shelf); shelf.connect(dry).connect(master); shelf.connect(ws).connect(wet).connect(master);
    master.connect(ctx.destination);
    const g = {}, srcs = [];
    startAt = ctx.currentTime + 0.08; lastBeat = -1;
    names.forEach((n, i) => { const s = ctx.createBufferSource(); s.buffer = bs[i]; s.loop = true;
      g[n] = ctx.createGain(); s.connect(g[n]).connect(sum); s.start(startAt); srcs.push(s); });
    nodes = {g, lp, shelf, dry, wet, master, srcs, dur: bs[0].duration, track: tr};
    apply(true);
    $('#mxPlay').textContent = '■'; $('#mxPlay').classList.add('on'); tick(); live();
  }
  function mxStop() {
    if (!nodes) return;
    nodes.srcs.forEach(s => { try { s.stop(); } catch (e) {} });
    nodes.master.disconnect(); nodes = null; cancelAnimationFrame(raf);
    $('#mxPlay').textContent = '▶'; $('#mxPlay').classList.remove('on');
    $$('.dot').forEach(d => d.classList.remove('hit', 'one'));
    $('#mxPos').textContent = '小节 – / 32';
  }
  function tick() {
    if (!nodes) return;
    const T = SK.tracks[nodes.track], beatDur = 60 / T.bpm, first = T.firstBeatMs / 1000;
    let pos = ctx.currentTime - (ctx.outputLatency || ctx.baseLatency || 0) - startAt;
    if (pos >= 0) {
      pos = pos % nodes.dur;
      const bi = Math.floor((pos - first) / beatDur + 1e-6);
      if (bi !== lastBeat && bi >= 0) { lastBeat = bi;
        $$('.dot').forEach(d => { const on = Number(d.dataset.b) === bi % 4;
          d.classList.toggle('hit', on); d.classList.toggle('one', on && bi % 4 === 0);
          if (on) setTimeout(() => d.classList.remove('hit', 'one'), 110); });
        $('#mxPos').textContent = `小节 ${Math.floor(bi / 4) + 1} / ${T.bars}`; }
    }
    raf = requestAnimationFrame(tick);
  }
  for (const k in SK.tracks) { const b = el('button', {'data-track': k}, SK.tracks[k].title);
    b.onclick = async () => { state.track = k; sync(); if (nodes) { await mxStart(); } }; $('#trackBtns').append(b, ' '); }
  const sync = () => {
    $$('[data-track]').forEach(b => { b.classList.toggle('on', b.dataset.track === state.track); b.classList.add('cold'); });
    $$('[data-gear]').forEach(b => b.classList.toggle('on', !state.lock && b.dataset.gear === state.gear));
    $('[data-heat]').classList.toggle('on', state.heat); $('[data-heat]').classList.toggle('danger', state.heat);
    $('[data-lock]').classList.toggle('on', state.lock); $('[data-lock]').classList.toggle('danger', state.lock);
    $$('[data-solo]').forEach(b => { b.classList.toggle('on', state.solo === b.dataset.solo); b.classList.add('cold'); });
    apply();
  };
  $('#mxPlay').onclick = async () => { if (nodes) { mxStop(); live(); } else { stopAll('mixer'); await mxStart(); } };
  $$('[data-gear]').forEach(b => b.onclick = () => { state.gear = b.dataset.gear; state.lock = false; state.solo = null; sync(); });
  $('[data-heat]').onclick = () => { state.heat = !state.heat; sync(); };
  $('[data-lock]').onclick = () => { state.lock = !state.lock; state.solo = null; sync(); };
  $$('[data-solo]').forEach(b => b.onclick = () => { state.solo = state.solo === b.dataset.solo ? null : b.dataset.solo; sync(); });

  // ---------- 一次性音效的调度（连打、模拟打斗、能量连拾共用） ----------
  const oneShots = [];
  const groups = {};
  for (const s of SK.sfx) if (!s.hold) (groups[s.id] = groups[s.id] || []).push(s);  // 备选的不进游戏，连打和模拟里也不用
  async function shot(id, when, detune = 0, gain = 1, exact = false) {
    const vs = groups[id]; if (!vs) return;
    const v = vs[Math.floor(Math.random() * vs.length)];
    const buf = await sfxBuf(v.file);
    const s = ctx.createBufferSource(), g = ctx.createGain();
    s.buffer = buf; s.detune.value = detune + (exact ? 0 : (Math.random() * 2 - 1) * 85);  // exact：不加随机音高
    g.gain.value = vol() * (SK.sfx_volume[id] ?? 0.6) * SFX_SETTING * MASTER * 1.6 * gain;
    s.connect(g).connect(ctx.destination); s.start(Math.max(when, ctx.currentTime)); oneShots.push(s);
    s.onended = () => { const i = oneShots.indexOf(s); if (i >= 0) oneShots.splice(i, 1); live(); };
  }
  async function preload(ids) { await audio(); await Promise.all(ids.flatMap(id => (groups[id] || []).map(v => sfxBuf(v.file)))); }

  // 模拟打斗：按当前档位的攻击方式和间隔出刀，每刀带 1–3 次受击，时不时击杀和捡能量
  const ATTACK = {1: ['sfx_slash_1', 0.55, 1], 2: ['sfx_slash_2', 0.50, 1], 3: ['sfx_slash_3', 0.45, 2],
                  4: ['sfx_slash_4', 0.40, 1], 5: ['sfx_slash_4', 0.35, 1]};
  $('#fight').onclick = async () => {
    await preload(['sfx_slash_1', 'sfx_slash_2', 'sfx_slash_3', 'sfx_slash_4', 'sfx_hit', 'sfx_hit_flesh', 'sfx_hit_metal',
                   'sfx_kill_confirm', 'sfx_kill_small', 'sfx_kill_big', 'sfx_orb']);
    const [sid, gap, swings] = ATTACK[state.lock ? 1 : state.gear];
    const t0 = ctx.currentTime + 0.1; let streak = 0;
    for (let t = 0; t < 8; t += gap) {
      for (let k = 0; k < swings; k++) {
        const ts = t0 + t + k * 0.12; shot(sid, ts);
        // 2026-11-29 起和代码一样：一刀只响一声命中，按离骑士最近那只的材质挑肉 / 铁（这里一半一半），
        // 音量 0.8 + 每多砍一只 0.05（最多 1.4）；砍死了再叠击杀确认音（0.8 + 每多杀一只 0.05，最多 1.2）
        const hits = 1 + Math.floor(Math.random() * 3);
        const mat = groups['sfx_hit_flesh'] ? (Math.random() < 0.5 ? 'sfx_hit_flesh' : 'sfx_hit_metal') : 'sfx_hit';
        shot(mat, ts + 0.07, 0, Math.min(1.4, 0.8 + hits * 0.05));
        if (Math.random() < 0.55) { shot(Math.random() < 0.12 ? 'sfx_kill_big' : 'sfx_kill_small', ts + 0.10);
          shot('sfx_kill_confirm', ts + 0.07, 0, 0.85);
          shot('sfx_orb', ts + 0.45, Math.min(streak++, 12) * 60, 0.6); }
      }
    }
    live();
  };

  // ---------- 无缝循环播放（主菜单、引擎、冷却） ----------
  const loops = new Map();
  async function loopToggle(btn, id, b64, gain, rateInput) {
    if (loops.has(btn)) { loops.get(btn).src.stop(); loops.delete(btn); btn.classList.remove('on'); btn.textContent = '▶'; live(); return; }
    stopAll(null);
    const buf = await decode(id, b64);
    const src = ctx.createBufferSource(), g = ctx.createGain();
    src.buffer = buf; src.loop = true; g.gain.value = vol() * gain;
    if (rateInput) { src.playbackRate.value = Number(rateInput.value); rateInput.oninput = () => { src.playbackRate.value = Number(rateInput.value); }; }
    src.connect(g).connect(ctx.destination); src.start();
    loops.set(btn, {src}); btn.classList.add('on'); btn.textContent = '■'; live();
  }

  // ---------- 简单播放按钮 ----------
  let cur = null, curBtn = null;
  function playBtn(btn, base) {
    btn.onclick = () => {
      const same = cur && curBtn === btn; stopAll(null); if (same) return;
      cur = new Audio(base + EXT); cur.muted = !!window.SK_MUTE; curBtn = btn; btn.classList.add('on');
      cur.onended = () => { btn.classList.remove('on'); cur = null; live(); };
      cur.play(); live();
    };
  }

  // ---------- 同一时间只放一条；右上角一键全停 ----------
  function stopAll(except) {
    $$('audio').forEach(a => { if (a !== except && !a.paused) a.pause(); });
    if (cur) { cur.pause(); if (curBtn) curBtn.classList.remove('on'); cur = null; }
    if (except !== 'mixer' && nodes) mxStop();
    for (const [btn, l] of loops) { try { l.src.stop(); } catch (e) {} btn.classList.remove('on'); btn.textContent = '▶'; }
    loops.clear();
    while (oneShots.length) { try { oneShots.pop().stop(); } catch (e) {} }
    live();
  }
  function live() {
    const any = !!nodes || !!cur || loops.size > 0 || oneShots.length > 0 || $$('audio').some(a => !a.paused);
    $('#stopAll').classList.toggle('live', any);
  }
  document.addEventListener('play', e => { if (e.target.tagName === 'AUDIO') { stopAll(e.target); live(); } }, true);
  ['pause', 'ended'].forEach(ev => document.addEventListener(ev, live, true));
  $('#stopAll').onclick = () => stopAll(null);
  window.SK_PAGE = {stopAll, mxStart, mxStop, state, sync, get nodes() { return nodes; }, get ctx() { return ctx; }, loops, oneShots, decode};

  // ---------- 音乐卡片 ----------
  const B = SK.boss, BF = SK.boss_full, M = SK.menu;
  if (B) {
    setSrc($('#bossSeam'), 'b2/music/boss_loop_seam_preview'); $('#bossSeamAt').textContent = f1(B.seam_preview.seam_at_s, 2);
    if (BF) setSrc($('#bossFull'), 'b2/music/boss_full');
    const s = B.seam, st = B.six_stems || {};
    $('#bossFacts').innerHTML = `
      <tr><th>节拍</th><td class="num">${f1(B.beat.bpm, 2)} BPM · 第一拍 ${f1(B.beat.first_beat_ms)} ms · 抖动 95% 在 ${f1(B.beat.jitter_ms.p95, 2)} ms 内 · ${B.beat.stable ? '稳' : '不稳'}</td></tr>
      <tr><th>循环</th><td class="num">${B.bars} 小节 = ${f1(B.loop_ms, 3)} ms，从生成结果的第 ${Math.round((B.start_sample_in_raw - 1105) / (B.loop_samples / B.bars)) + 1} 小节起</td></tr>
      <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}，中位 ${f1(s.onset_at_inner_barlines.median)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
      <tr><th>分轨</th><td class="num">鼓 ${f1(st.drums)} · 贝斯 ${f1(st.bass)} · 吉他 ${f1(st.guitar)} · 其他 ${f1(st.other)} · 钢琴 ${f1(st.piano)} · 人声 ${f1(st.vocals)} dB（相对整曲）；六轨相加和原曲差 ${f1(B.six_stems_residual_db)} dB</td></tr>
      <tr><th>响度</th><td class="num">${f1(B.files.boss.loudness.lufs)} LUFS · 真峰值 ${f1(B.files.boss.loudness.true_peak_db)} dBTP</td></tr>
      <tr><th>积分</th><td class="num">生成 ${B.credits.music} · 分轨 ${B.credits.stems}</td></tr>`;
  }
  if (M) {
    $('#menuLoop').onclick = () => loopToggle($('#menuLoop'), 'loops/menu', EMB.loops.menu, MUSIC_GAIN * MASTER * 1.6);
    const s = M.seam;
    $('#menuFacts').innerHTML = `
      <tr><th>节拍</th><td class="num">${f1(M.beat.bpm, 2)} BPM · 第一拍 ${f1(M.beat.first_beat_ms)} ms · ${M.beat.stable ? '稳' : '检测不稳（鼓很轻，见记录）'}</td></tr>
      <tr><th>循环</th><td class="num">${M.bars} 小节 = ${f1(M.loop_ms, 3)} ms</td></tr>
      <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
      <tr><th>响度 / 积分</th><td class="num">${f1(M.files.menu.loudness.lufs)} LUFS · ${M.credits.music} 积分</td></tr>`;
  }
  for (const S of SK.serpents || []) {
    const pre = Object.keys(S.files).find(k => !/_(drums|bass|other)$/.test(k));
    const box = el('div', {class: 'item'});
    const st = S.six_stems || {}, s = S.seam;
    box.innerHTML = `<div class="what"><div><b>${S.title}</b> <code>${pre === 'boss_serpent' ? 'A 版' : 'B 版'}</code></div>
      <div class="small">接缝试听：最后 4 小节接回开头 4 小节，接缝在 ${f1(S.seam_preview.seam_at_s, 2)} 秒处</div>
      <audio controls preload="none"></audio>
      <table>
        <tr><th>节拍</th><td class="num">${f1(S.beat.bpm, 2)} BPM · 第一拍 ${f1(S.beat.first_beat_ms)} ms · 相位最大偏 ${f1(S.beat.max_phase_dev_ms)} ms · ${S.beat.stable ? '稳' : '检测不稳（见记录）'}</td></tr>
        <tr><th>循环</th><td class="num">${S.bars} 小节 = ${f1(S.loop_ms, 3)} ms</td></tr>
        <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
        <tr><th>分轨</th><td class="num">鼓 ${f1(st.drums)} · 贝斯 ${f1(st.bass)} · 吉他 ${f1(st.guitar)} · 其他 ${f1(st.other)} dB（相对整曲）；六轨相加和原曲差 ${f1(S.six_stems_residual_db)} dB</td></tr>
        <tr><th>响度 / 积分</th><td class="num">${f1(S.files[pre].loudness.lufs)} LUFS · 生成 ${S.credits.music} · 分轨 ${S.credits.stems}</td></tr>
      </table></div>`;
    setSrc($('audio', box), `b2/music/${pre}_loop_seam_preview`);
    $('#serpentCards').append(box);
  }
  if ((SK.forge || []).length) {
    setSrc($('#forgeRef'), 'music/loop/main_b_loop');
    setSrc($('#forgeArr'), 'b2/music/forge_loop'); setSrc($('#forgeWave'), 'b2/music/forge_wave_preview'); setSrc($('#forgeFlat'), 'b2/music/forge_flat_loop');
    for (const F of SK.forge) {
      const box = el('div', {class: 'item'});
      const p = F.prof, s = F.seam, b = p.bands_pct;
      box.innerHTML = `<div class="what"><div><b>${F.title}</b> <code>${F.name}</code>${F.failed ? ' <span class="tag">没过关</span>' : ''}</div>
        <div class="small">${F.desc}</div>
        <div class="small">整段循环（32 小节，原曲第 ${F.pick.first_bar}–${F.pick.first_bar + 31} 小节，可以拖着听，会自己接回开头）</div>
        <audio controls loop preload="none" data-k="loop"></audio>
        <div class="small">接缝：最后 4 小节接回开头 4 小节，接缝在 ${f1(F.seam_at, 2)} 秒处</div>
        <audio controls preload="none" data-k="seam"></audio>
        <div class="small">接 BOSS：最后 8 小节 → MK II 出场（照代码：这首 0.4 秒淡出、MK II 阶段一从头起、叠登场音效），换曲在 13.71 秒处</div>
        <audio controls preload="none" data-k="boss"></audio>
        <table>
          <tr><th>节拍</th><td class="num">${f1(F.beat.bpm, 2)} BPM · ${F.beat.stable ? '稳' : '检测不稳（见记录）'}（整首 ${f1(p.bpm, 2)}，${p.bars} 小节）</td></tr>
          <tr><th>调</th><td class="num">${F.key_note}</td></tr>
          <tr><th>像不像噪音</th><td class="num">频谱平坦度中位 ${f1(F.flat_med, 3)}（越大越像噪音；MK II 0.04–0.08，第一稿噪音墙 0.29）</td></tr>
          <tr><th>频段</th><td class="num">150 Hz 以下 ${b[0]}% · 150–600 ${b[1]}% · 600–2k ${b[2]}% · 2–6k ${b[3]}% · 6k 以上 ${b[4]}%</td></tr>
          <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
          <tr><th>响度</th><td class="num">${f1(F.lufs)} LUFS</td></tr>
        </table></div>`;
      setSrc($('[data-k=loop]', box), `b2/music/${F.name}_loop`);
      setSrc($('[data-k=seam]', box), `b2/music/${F.name}_loop_seam_preview`);
      setSrc($('[data-k=boss]', box), `b2/music/${F.name}_to_boss_preview`);
      $(F.round === 3 ? '#forgeCards' : '#forgeOld').append(box);
    }
  } else $('#forgeCard').remove();
  if ((SK.mk2 || []).length) setSrc($('#mk2Phases'), 'b2/music/boss_mk2_phases_preview');
  for (const S of SK.mk2 || []) {
    const pre = Object.keys(S.files).find(k => !/_(drums|bass|other)$/.test(k));
    const box = el('div', {class: 'item'});
    const st = S.six_stems || {}, s = S.seam;
    box.innerHTML = `<div class="what"><div><b>${S.title}</b> <code>${pre}</code></div>
      <div class="small">接缝试听：最后 4 小节接回开头 4 小节，接缝在 ${f1(S.seam_preview.seam_at_s, 2)} 秒处</div>
      <audio controls preload="none"></audio>
      <table>
        <tr><th>节拍</th><td class="num">${f1(S.beat.bpm, 2)} BPM · 第一拍 ${f1(S.beat.first_beat_ms)} ms · 相位最大偏 ${f1(S.beat.max_phase_dev_ms)} ms · ${S.beat.stable ? '稳' : '检测不稳（见记录）'}</td></tr>
        <tr><th>循环</th><td class="num">${S.bars} 小节 = ${f1(S.loop_ms, 3)} ms（原曲第 ${S.section.first_bar} 小节起）</td></tr>
        <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
        <tr><th>分轨</th><td class="num">鼓 ${f1(st.drums)} · 贝斯 ${f1(st.bass)} · 吉他 ${f1(st.guitar)} · 其他 ${f1(st.other)} dB（相对整曲）；六轨相加和原曲差 ${f1(S.six_stems_residual_db)} dB</td></tr>
        <tr><th>响度 / 积分</th><td class="num">${f1(S.files[pre].loudness.lufs)} LUFS · 生成 ${S.credits.music} · 分轨 ${S.credits.stems}</td></tr>
      </table></div>`;
    setSrc($('audio', box), `b2/music/${pre}_loop_seam_preview`);
    $('#mk2Cards').append(box);
  }
  const V = SK.village;
  if (V) {
    $('#villageLoop').onclick = () => loopToggle($('#villageLoop'), 'loops/village', EMB.loops.village, MUSIC_GAIN * MASTER * 1.6);
    // 两条循环一起放（loopToggle 一次只放一条）：音乐照 music 音量，环境照清单里 amb_village 的音量 × 音效设置
    $('#villageBoth').onclick = async () => {
      const btn = $('#villageBoth');
      if (loops.has(btn)) { loops.get(btn).src.stop(); loops.delete(btn); btn.classList.remove('on'); btn.textContent = '▶'; live(); return; }
      stopAll(null);
      const [bm, ba] = await Promise.all([decode('loops/village', EMB.loops.village), decode('sfx/amb_village', EMB.sfx.amb_village)]);
      const mk = (buf, gain) => { const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = buf; s.loop = true;
        g.gain.value = vol() * gain; s.connect(g).connect(ctx.destination); return s; };
      const a = mk(bm, MUSIC_GAIN * MASTER * 1.6), b = mk(ba, (SK.sfx_volume.amb_village ?? 0.3) * SFX_SETTING * MASTER * 1.6);
      const t = ctx.currentTime + 0.05; a.start(t); b.start(t);
      loops.set(btn, {src: {stop: () => { a.stop(); b.stop(); }}}); btn.classList.add('on'); btn.textContent = '■'; live();
    };
    setSrc($('#villageSeam'), 'b2/music/village_loop_seam_preview'); $('#villageSeamAt').textContent = f1(V.seam_preview.seam_at_s, 2);
    const s = V.seam;
    $('#villageFacts').innerHTML = `
      <tr><th>调 / 速度</th><td class="num">G 调（带 F，混合利底亚）· ${f1(V.bpm, 0)} BPM · 节拍检测 ${f1(V.beat.bpm, 2)} BPM、相位最大偏 ${f1(V.beat.max_phase_dev_ms)} ms · ${V.beat.stable ? '稳' : '不稳'}</td></tr>
      <tr><th>循环</th><td class="num">${V.bars} 小节 = ${f1(V.loop_ms, 3)} ms，从生成结果的第 ${V.start_bar} 小节起；最后半小节借第 ${V.tail_from_bar} 小节的（接回开头的弱起，见记录）</td></tr>
      <tr><th>接缝</th><td class="num">起音强度 ${f1(s.onset_at_seam)}（曲内小节线 ${f1(s.onset_at_inner_barlines.min)}–${f1(s.onset_at_inner_barlines.max)}，中位 ${f1(s.onset_at_inner_barlines.median)}）· 接缝前电平 ${f1(s.level_30ms_before_seam_db)} dB（其他 ${f1(s.level_30ms_before_inner_barlines_db.min)} 到 ${f1(s.level_30ms_before_inner_barlines_db.max)}）</td></tr>
      <tr><th>响度 / 积分</th><td class="num">${f1(V.files.village.loudness.lufs)} LUFS · ${V.credits.music} 积分</td></tr>`;
  }
  const sname = {victory: '通关', defeat: '失败'};
  for (const s of SK.stingers) {
    const d = el('div', {}, `<div>${sname[s.name] || s.name} <span class="small">${f1(s.duration_s, 1)} 秒 · ${f1(s.loudness_after.lufs)} LUFS · 结尾电平 ${f1(s.tail_level_db)} dB · ${s.credits} 积分</span></div><audio controls preload="none"></audio>`);
    setSrc($('audio', d), 'b2/music/' + s.name); $('#stingers').append(d);
  }

  // ---------- 旁白 ----------
  for (const v of SK.vo) {
    const cell = el('div', {class: 'cell'}, `<button class="play">▶</button><div><div><b>${v.show}</b> ${v.round1 ? '' : '<span class="tag new">新</span>'}</div>
      <div class="small">${f1(v.duration_s, 2)} 秒 · ${f1(v.loudness_after.lufs)} LUFS</div>
      <div class="small">识别：${v.heard ? '“' + v.heard + '”' : '–'} ${v.heard_ok ? '<span class="tag ok">对</span>' : '<span class="tag warn">不符</span>'}</div></div>`);
    playBtn($('button', cell), 'b2/vo/' + v.key); $('#vo').append(cell);
  }
  if (SK.vo.length) { const a = SK.vo[0];
    $('#voParams').innerHTML = `<code>${SK.vo_model}</code> · ${SK.voice} · stability ${a.settings.stability} · similarity_boost ${a.settings.similarity_boost} · style ${a.settings.style} · 文本带表演提示，例如 <code>${a.text}</code> · 处理到 −16 LUFS、单声道。「识别」是把成品交给语音识别听出来的内容，用来确认没有念错、念重。`; }

  // ---------- 音效 ----------
  const gnames = [...new Set(SK.sfx.map(s => s.group))];
  const idName = {sfx_slash_1: '单斩', sfx_slash_2: '横扫', sfx_slash_3: '连斩', sfx_slash_4: '突刺', sfx_hit: '受击', sfx_kill_small: '小怪击杀',
                  sfx_prop_hit: '砍物件', sfx_crate_break: '碎木箱', sfx_barrel_explode: '炸油桶'};
  const rapid = {sfx_slash_1: 170, sfx_slash_2: 170, sfx_slash_3: 120, sfx_slash_4: 170, sfx_hit: 90, sfx_kill_small: 130,
                 sfx_prop_hit: 110, sfx_crate_break: 260, sfx_barrel_explode: 300};
  for (const gname of gnames) {
    const card = el('div', {class: 'card'}, `<h3>${gname}</h3>`);
    const items = SK.sfx.filter(s => s.group === gname);
    for (const s of items) {
      const r = el('div', {class: 'item'});
      const facts = s.loop ? `${f1(s.duration_s, 2)} 秒循环 · 首尾落差 ${f1(s.loop.wrap_jump, 3)}（平时相邻采样的落差 ${f1(s.loop.typical_step_p99, 3)}）`
        : `${f1(s.duration_s, 2)} 秒 · 起音 ${f1(s.attack_to_half_peak_ms)} ms`;
      r.innerHTML = `<button class="play">▶</button><div class="what"><div>${s.what} ${s.round1 ? '' : '<span class="tag new">新</span>'}${s.hold ? '<span class="tag warn">备选</span>' : ''} <code>${s.id}</code></div>
        <div class="small">${facts}${s.credits ? ' · ' + s.credits + ' 积分' : ''}</div>
        ${s.loop && s.id === 'sfx_engine_loop' ? '<div class="row" style="margin:4px 0"><span class="small">音高</span><input type="range" min="0.7" max="1.6" step="0.01" value="1"></div>' : ''}
        ${s.text ? `<details><summary>提示词</summary><p>${s.text}</p><p><code>${s.model}</code></p></details>` : ''}</div>`;
      const btn = $('button', r);
      if (s.loop) btn.onclick = () => loopToggle(btn, 'sfx/' + s.file, EMB.sfx[s.file], (SK.sfx_volume[s.id] ?? 0.5) * 1.6, $('input', r));
      else playBtn(btn, 'b2/sfx/' + s.file);
      card.append(r);
    }
    const ids = [...new Set(items.map(s => s.id))].filter(id => rapid[id]);
    if (ids.length) { const row = el('div', {class: 'row'});
      for (const id of ids) { const b = el('button', {}, `${idName[id]} 连打 12 下`);
        b.onclick = async () => { await preload([id]); const t0 = ctx.currentTime + 0.05;
          for (let i = 0; i < 12; i++) shot(id, t0 + i * rapid[id] / 1000); live(); };
        row.append(b); }
      card.append(row); }
    if (items.some(s => s.id === 'sfx_orb')) { const row = el('div', {class: 'row'}); const b = el('button', {}, '连续拾取 10 颗');
      b.onclick = async () => { await preload(['sfx_orb']); const t0 = ctx.currentTime + 0.05;
        for (let i = 0; i < 10; i++) shot('sfx_orb', t0 + i * 0.11, i * 60, 0.6); live(); };
      row.append(b); card.append(row); }
    // 零件拾取：和游戏里一样逐个升调（每颗 +60 音分，最多 24 颗），再加 ±85 音分的随机
    if (items.some(s => s.id === 'sfx_part')) { const row = el('div', {class: 'row'});
      const mk = (label, n, step) => { const b = el('button', {}, label);
        b.onclick = async () => { await preload(['sfx_part', 'sfx_part_big']); const t0 = ctx.currentTime + 0.05;
          for (let i = 0; i < n; i++) shot('sfx_part', t0 + i * 0.08, step(i), 0.6);
          if (label.includes('大零件')) shot('sfx_part_big', t0 + n * 0.08 + 0.05); live(); };
        row.append(b); };
      mk('连捡 24 颗（逐个升调）', 24, i => Math.min(i + 1, 24) * 60);
      mk('升到顶以后再捡 12 颗', 12, () => 1440);
      mk('捡 6 颗小的 + 1 个大零件', 6, i => (i + 1) * 60);
      card.append(row); }
    // 档位表的嘎哒声：和游戏里一样，1 档每秒 3 次（代码音量 0.5）、2 档每秒 5 次（0.32），随机挑变体 + 随机音高
    if (items.some(s => s.id === 'sfx_gauge_tick')) { const row = el('div', {class: 'row'});
      const mk = (label, perSec, gain, secs) => { const b = el('button', {}, label);
        b.onclick = async () => { await preload(['sfx_gauge_tick']); const t0 = ctx.currentTime + 0.05;
          for (let i = 0; i < perSec * secs; i++) shot('sfx_gauge_tick', t0 + i / perSec, 0, gain); live(); };
        row.append(b); };
      mk('1 档的嘎哒：每秒 3 次，响 15 秒', 3, 0.5, 15);
      mk('2 档的嘎哒：每秒 5 次，响 15 秒', 5, 0.32, 15);
      const b = el('button', {}, '升到 3 档：升档声 + 点火');
      b.onclick = async () => { await preload(['sfx_upshift', 'sfx_gauge_ignite']); const t0 = ctx.currentTime + 0.05;
        shot('sfx_upshift', t0, 120); shot('sfx_gauge_ignite', t0); live(); };
      row.append(b); card.append(row); }
    // 敌人倒地：游戏里同一帧倒下的攒成一声、同一编号 40 ms 内不重复触发，所以最密是每 40 ms 一声
    if (items.some(s => s.id === 'sfx_fall_small')) { const row = el('div', {class: 'row'});
      const mk = (label, fn) => { const b = el('button', {}, label);
        b.onclick = async () => { await preload(['sfx_fall_small', 'sfx_fall_big', 'sfx_kill_small', 'sfx_kill_big']); fn(ctx.currentTime + 0.05); live(); };
        row.append(b); };
      // 代码里（2026-11-25 看到的，主线标的是假设）：一帧里倒 n 只小怪，音量乘 min(1.2, 0.55 + 0.07n)；大怪 min(1.2, 0.7 + 0.1n)
      const smallGain = () => Math.min(1.2, 0.55 + 0.07 * (1 + Math.floor(Math.random() * 9)));
      mk('小怪成片倒下：半秒里连响 12 声', t0 => { for (let i = 0; i < 12; i++) shot('sfx_fall_small', t0 + i * 0.04, 0, smallGain()); });
      mk('大怪倒地 3 只（隔 0.25 秒）', t0 => { for (let i = 0; i < 3; i++) shot('sfx_fall_big', t0 + i * 0.25, 0, 0.8); });
      // 一炮打死一片：击杀声照代码里 5 只以上的放法（大的 ×1.15 + 压低八度的小的 ×0.8），0.3 秒后开始由近到远倒下
      mk('一炮下去：击杀声，随后成片倒地', t0 => { shot('sfx_kill_big', t0, 0, 1.15); shot('sfx_kill_small', t0, -1200, 0.8);
        for (let i = 0; i < 10; i++) shot('sfx_fall_small', t0 + 0.3 + i * 0.045, 0, smallGain());
        shot('sfx_fall_big', t0 + 0.3 + 0.2, 0, 0.8); });
      card.append(row); }
    // 第八批（2026-11-25）：每组一两个「连起来听」的按钮。先后顺序和间隔都是我假设的，代码还没接。
    const seq = (label, ids, fn) => { const row = el('div', {class: 'row'}); const b = el('button', {}, label);
      b.onclick = async () => { await preload(ids); fn(ctx.currentTime + 0.05); live(); };
      row.append(b); card.append(row); };
    if (items.some(s => s.id === 'sfx_player_down'))
      seq('整段：扑倒 → 滚三圈 → 咽气', ['sfx_player_down', 'sfx_player_roll', 'sfx_player_last_breath'], t0 => {
        shot('sfx_player_down', t0); for (let i = 0; i < 3; i++) shot('sfx_player_roll', t0 + 0.4 + i * 0.3);
        shot('sfx_player_last_breath', t0 + 1.45); });
    if (items.some(s => s.id === 'sfx_knight_standup'))
      seq('站起 → 起跑', ['sfx_knight_standup', 'sfx_knight_dash_off'], t0 => {
        shot('sfx_knight_standup', t0); shot('sfx_knight_dash_off', t0 + 1.1); });
    if (items.some(s => s.id === 'sfx_combo_tier'))
      seq('五档依次响（每档升 2 个半音，升多少是我假设的）', ['sfx_combo_tier'], t0 => {
        for (let i = 0; i < 5; i++) shot('sfx_combo_tier', t0 + i * 0.9, i * 200, 1, true); });
    if (items.some(s => s.id === 'sfx_magnet_pull')) {
      seq('吸零件 → 回血 12 下（间隔 60 ms）', ['sfx_magnet_pull', 'sfx_heal_tick'], t0 => {
        shot('sfx_magnet_pull', t0); for (let i = 0; i < 12; i++) shot('sfx_heal_tick', t0 + 0.45 + i * 0.06, 0, 1, true); });
      seq('回血 30 下（间隔 40 ms，最密）', ['sfx_heal_tick'], t0 => {
        for (let i = 0; i < 30; i++) shot('sfx_heal_tick', t0 + i * 0.04, 0, 1, true); }); }
    if (items.some(s => s.id === 'sfx_zero_shot')) {
      const burst = (t, secs) => { for (let i = 0; i < secs * 8; i++) shot('sfx_zero_shot', t + i * 0.125); };
      seq('挂零档 → 蓄力 2.5 秒 → 连射 2 秒', ['sfx_gear_zero', 'sfx_zero_charge', 'sfx_zero_shot'], t0 => {
        shot('sfx_gear_zero', t0); shot('sfx_zero_charge', t0 + 0.5, 0, 1, true); burst(t0 + 3.0, 2); });
      seq('连射 2 秒（每秒 8 发）', ['sfx_zero_shot'], t0 => burst(t0, 2));
      seq('进子弹时间 → 连射 2 秒 → 退出', ['sfx_bullet_time_in', 'sfx_bullet_time_out', 'sfx_zero_shot'], t0 => {
        shot('sfx_bullet_time_in', t0, 0, 1, true); burst(t0 + 0.9, 2); shot('sfx_bullet_time_out', t0 + 2.9, 0, 1, true); }); }
    if (items.some(s => s.id === 'sfx_chain_slash'))
      seq('冲刺斩 → 连锁 6 跳（间隔 100 ms）→ 收尾', ['sfx_dash_slash', 'sfx_chain_slash', 'sfx_chain_finisher'], t0 => {
        shot('sfx_dash_slash', t0); for (let i = 0; i < 6; i++) shot('sfx_chain_slash', t0 + 0.45 + i * 0.1);
        shot('sfx_chain_finisher', t0 + 0.45 + 0.6 + 0.05); });
    if (items.some(s => s.id === 'sfx_dummy_hit')) {
      seq('打木头人 5 下 → 第 6 下打碎', ['sfx_dummy_hit', 'sfx_dummy_break'], t0 => {
        for (let i = 0; i < 5; i++) shot('sfx_dummy_hit', t0 + i * 0.45); shot('sfx_dummy_break', t0 + 5 * 0.45); });
      seq('依次穿过三面小旗 → 完成一步（旗子一面比一面高，是我的提议）', ['sfx_tut_flag', 'sfx_tut_step'], t0 => {
        [0, 300, 500].forEach((d, i) => shot('sfx_tut_flag', t0 + i * 0.9, d, 1, true)); shot('sfx_tut_step', t0 + 3 * 0.9, 0, 1, true); });
      seq('最后一步 → 教学完成', ['sfx_tut_step', 'sfx_tut_done'], t0 => {
        shot('sfx_tut_step', t0, 0, 1, true); shot('sfx_tut_done', t0 + 0.8, 0, 1, true); }); }
    if (items.some(s => s.id === 'sfx_mk2_step')) {
      // 时间照 sk-forge 会话的 src/data/mk2.ts（数是假设，代码还在写）
      seq('MK II 阶段一：走 4 步', ['sfx_mk2_step'], t0 => { for (let i = 0; i < 4; i++) shot('sfx_mk2_step', t0 + i * 0.75); });
      seq('踩踏：抬脚 0.8 秒 → 砸下', ['sfx_mk2_stomp_lift', 'sfx_mk2_stomp'], t0 => { shot('sfx_mk2_stomp_lift', t0); shot('sfx_mk2_stomp', t0 + 0.8); });
      seq('锤扫（两下）', ['sfx_mk2_hammer'], t0 => { shot('sfx_mk2_hammer', t0); shot('sfx_mk2_hammer', t0 + 1.2); });
      seq('整舱导弹：齐射 → 预警 2.5 秒 → 落满', ['sfx_mk2_missile_launch', 'sfx_mk2_missile_rain'], t0 => {
        shot('sfx_mk2_missile_launch', t0); shot('sfx_mk2_missile_rain', t0 + 2.5); });
      seq('架枪扫射：转起来 1 秒 → 每秒 8 发打 2.4 秒 → 换弹 1.5 秒 → 再打', ['sfx_mk2_gun_windup', 'sfx_mk2_gun', 'sfx_mk2_reload'], t0 => {
        shot('sfx_mk2_gun_windup', t0);
        for (let t = 1.0; t < 3.4; t += 0.125) shot('sfx_mk2_gun', t0 + t);
        shot('sfx_mk2_reload', t0 + 3.4);
        for (let t = 4.9; t < 7.0; t += 0.125) shot('sfx_mk2_gun', t0 + t); });
      seq('两只脚打空：跪下 2 秒 → 双腿炸开', ['sfx_mk2_kneel', 'sfx_mk2_legs_explode'], t0 => { shot('sfx_mk2_kneel', t0); shot('sfx_mk2_legs_explode', t0 + 2.0); });
      seq('阶段二：爬 → 蓄力 0.6 秒 → 冲出去撞墙（愣 1.2 秒）', ['sfx_mk2_crawl', 'sfx_mk2_dash_rev', 'sfx_mk2_wall_crash'], t0 => {
        shot('sfx_mk2_crawl', t0); shot('sfx_mk2_dash_rev', t0 + 1.4); shot('sfx_mk2_crawl', t0 + 2.0, 450); shot('sfx_mk2_wall_crash', t0 + 2.6); });
      seq('同一个工段撞两次 → 预警 3 秒 → 塌进熔炉', ['sfx_mk2_wall_crash', 'sfx_forge_floor_warn', 'sfx_mk2_bay_collapse'], t0 => {
        shot('sfx_mk2_wall_crash', t0); shot('sfx_mk2_wall_crash', t0 + 2.5); shot('sfx_forge_floor_warn', t0 + 2.6); shot('sfx_mk2_bay_collapse', t0 + 5.6); });
      seq('火箭弹 3 发 → 落地炸开；接一下扇射', ['sfx_mk2_rocket', 'sfx_mk2_rocket_hit', 'sfx_mk2_fan'], t0 => {
        for (let i = 0; i < 3; i++) { shot('sfx_mk2_rocket', t0 + i * 0.3); shot('sfx_mk2_rocket_hit', t0 + 1.3 + i * 0.35); }
        shot('sfx_mk2_fan', t0 + 2.8); });
      seq('4 片护甲一片片碎掉', ['sfx_mk2_armor_break'], t0 => { for (let i = 0; i < 4; i++) shot('sfx_mk2_armor_break', t0 + i * 1.0); });
      seq('护甲碎完：剩下 4 个工段每 0.8 秒塌一块（叠着响）', ['sfx_mk2_bay_collapse'], t0 => { for (let i = 0; i < 4; i++) shot('sfx_mk2_bay_collapse', t0 + i * 0.8); });
      seq('阶段三：激光蓄力 1 秒 → 转（这里只放 2 秒）→ 八向爆射两轮', ['sfx_mk2_laser_charge', 'sfx_mk2_laser', 'sfx_mk2_laser_burst'], t0 => {
        shot('sfx_mk2_laser_charge', t0); shot('sfx_mk2_laser', t0 + 1.0);
        shot('sfx_mk2_laser_charge', t0 + 3.6); shot('sfx_mk2_laser_burst', t0 + 4.4); shot('sfx_mk2_laser_burst', t0 + 5.4); });
      seq('内核脉冲（两次）', ['sfx_mk2_core_pulse'], t0 => { shot('sfx_mk2_core_pulse', t0); shot('sfx_mk2_core_pulse', t0 + 2.4); });
      seq('内核大爆炸（通关）', ['sfx_mk2_core_explode'], t0 => shot('sfx_mk2_core_explode', t0)); }
    if (items.some(s => s.id === 'sfx_hound_howl')) {
      // 第十八批（2026-12-02）：猛犬群袭的狗嚎。照代码（src/game/rush.ts）：狗窜出来前 1.5 秒在骑士身后那一边响，偏左 / 右 0.8。
      // 候选都还没登记（备选），所以按文件放：第一关的曲子 3 档全开放着，第 1 秒狗嚎从左边来，1.5 秒后狗到、开始砍（假设的节奏）
      async function shotFile(file, when, gain, pan) {
        const buf = await sfxBuf(file); const s = ctx.createBufferSource(), g = ctx.createGain(), p = ctx.createStereoPanner();
        s.buffer = buf; p.pan.value = pan; g.gain.value = vol() * gain * SFX_SETTING * MASTER * 1.6;
        s.connect(g).connect(p).connect(ctx.destination); s.start(Math.max(when, ctx.currentTime)); oneShots.push(s);
        s.onended = () => { const i = oneShots.indexOf(s); if (i >= 0) oneShots.splice(i, 1); live(); }; }
      async function musicBed(t0, sec) {
        if (!EMB.stems.main) return;
        for (const k of ['drums', 'bass', 'other']) {
          const buf = await decode('stems/main_' + k, EMB.stems.main[k]);
          const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = buf;
          const v = vol() * MUSIC_GAIN * MASTER * 1.6; g.gain.setValueAtTime(v, t0); g.gain.setValueAtTime(v, t0 + sec - 0.4);
          g.gain.linearRampToValueAtTime(0, t0 + sec); s.connect(g).connect(ctx.destination);
          s.start(t0, 3 * 4 * 60 / 140); s.stop(t0 + sec); oneShots.push(s);
          s.onended = () => { const i = oneShots.indexOf(s); if (i >= 0) oneShots.splice(i, 1); live(); }; } }
      const hv = SK.sfx_volume['sfx_hound_howl'] ?? 1.0;
      const cands = items.filter(s => s.id === 'sfx_hound_howl' && !/_(solo|charge)_/.test(s.file));
      const row = el('div', {class: 'row'}); row.append(el('span', {class: 'small'}, '叠在第一关音乐上（第 1 秒从左边嚎，1.5 秒后狗到、开始砍）：'));
      for (const c of cands) { const b = el('button', {}, c.file.replace('hound_', '').replace('mix_', '').toUpperCase().replace('_', ' ') + (c.file.startsWith('hound_mix') ? '+' : ''));
        b.title = c.what;
        b.onclick = async () => { await audio(); await preload(['sfx_slash_2', 'sfx_hit_flesh', 'sfx_kill_small', 'sfx_kill_confirm']);
          const t0 = ctx.currentTime + 0.1; await musicBed(t0, 6.5); await shotFile(c.file, t0 + 1.0, hv, -0.8);
          for (let t = 2.5; t < 6; t += 0.5) { shot('sfx_slash_2', t0 + t); shot(groups['sfx_hit_flesh'] ? 'sfx_hit_flesh' : 'sfx_hit', t0 + t + 0.07, 0, 0.9);
            if (Math.random() < 0.4) { shot('sfx_kill_confirm', t0 + t + 0.07, 0, 0.85); shot('sfx_kill_small', t0 + t + 0.1); } }
          live(); };
        row.append(b, ' '); }
      card.append(row); }
    if (items.some(s => s.id === 'sfx_hit_flesh')) {
      // 第十六批（2026-11-29）：命中音分材质。照代码：一刀只响一声，音量 0.8 + 每多砍一只 0.05（最多 1.4）；砍死了叠击杀确认音
      const six = (t0, id, kill) => { for (let i = 0; i < 6; i++) { const t = t0 + i * 0.45; shot(id, t, 0, 0.85); if (kill && i % 2) shot('sfx_kill_confirm', t, 0, 0.85); } };
      seq('新旧对照：旧的命中声 6 刀 → 砍肉 6 刀 → 砍铁 6 刀（隔 0.45 秒，每刀砍一只）', ['sfx_hit', 'sfx_hit_flesh', 'sfx_hit_metal'], t0 => {
        six(t0, 'sfx_hit'); six(t0 + 3.2, 'sfx_hit_flesh'); six(t0 + 6.4, 'sfx_hit_metal'); });
      seq('砍肉 6 刀：只有命中 / 命中 + 击杀确认 交替', ['sfx_hit_flesh', 'sfx_kill_confirm'], t0 => six(t0, 'sfx_hit_flesh', true));
      seq('砍铁 6 刀：只有命中 / 命中 + 击杀确认 交替', ['sfx_hit_metal', 'sfx_kill_confirm'], t0 => six(t0, 'sfx_hit_metal', true));
      // 5 档每 0.35 秒一刀；挥刀声和命中声隔 70 ms、怪里一半肉一半铁，都是我假设的
      seq('5 档最快连砍 4 秒：突刺 + 命中（肉铁混着，每刀砍 1–8 只），时不时砍死', ['sfx_slash_4', 'sfx_hit_flesh', 'sfx_hit_metal', 'sfx_kill_confirm', 'sfx_kill_small'], t0 => {
        for (let t = 0; t < 4; t += 0.35) { const n = 1 + Math.floor(Math.random() * 8); const ts = t0 + t;
          shot('sfx_slash_4', ts); shot(Math.random() < 0.5 ? 'sfx_hit_flesh' : 'sfx_hit_metal', ts + 0.07, 0, Math.min(1.4, 0.8 + n * 0.05));
          if (Math.random() < 0.5) { const k = 1 + Math.floor(Math.random() * n); shot('sfx_kill_confirm', ts + 0.07, 0, Math.min(1.2, 0.8 + k * 0.05)); shot('sfx_kill_small', ts + 0.1); } } });
      seq('一刀砍死一片铁家伙：命中（8 只）+ 确认音 + 击杀声', ['sfx_hit_metal', 'sfx_kill_confirm', 'sfx_kill_big', 'sfx_kill_small'], t0 => {
        shot('sfx_hit_metal', t0, 0, 1.2); shot('sfx_kill_confirm', t0, 0, 1.1); shot('sfx_kill_big', t0, 0, 1.15); shot('sfx_kill_small', t0, -1200, 0.8); }); }
    if (items.some(s => s.id === 'sfx_kill_confirm')) {
      // 和游戏里一样：命中声 + 砍死了再叠确认音（代码音量 0.8 + 每多杀一只 0.05）
      seq('连砍 6 刀：只有命中 / 命中 + 击杀确认 交替', ['sfx_hit', 'sfx_kill_confirm'], t0 => {
        for (let i = 0; i < 6; i++) { const t = t0 + i * 0.45; shot('sfx_hit', t, 0, 0.85); if (i % 2) shot('sfx_kill_confirm', t, 0, 0.85); } });
      seq('一刀砍死一片：命中 + 确认音 + 击杀声', ['sfx_hit', 'sfx_kill_confirm', 'sfx_kill_big', 'sfx_kill_small'], t0 => {
        shot('sfx_hit', t0, 0, 1.2); shot('sfx_kill_confirm', t0, 0, 1.1); shot('sfx_kill_big', t0, 0, 1.15); shot('sfx_kill_small', t0, -1200, 0.8); });
      seq('大事件：过热爆炸 + 低频冲击', ['sfx_overheat_boom', 'sfx_impact_low'], t0 => { shot('sfx_overheat_boom', t0); shot('sfx_impact_low', t0); });
      seq('只听低频冲击（三个变体，戴耳机听）', ['sfx_impact_low'], t0 => { for (let i = 0; i < 3; i++) shot('sfx_impact_low', t0 + i * 0.8); }); }
    if (items.some(s => s.id === 'sfx_forge_welder')) {
      seq('焊工：瞄 0.5 秒 → 喷火（两个焊工）', ['sfx_forge_welder'], t0 => { shot('sfx_forge_welder', t0); shot('sfx_forge_welder', t0 + 1.4); });
      seq('无人机连着抓零件（1.5 秒里 4 次）', ['sfx_forge_drone_grab'], t0 => { [0, 0.35, 0.8, 1.2].forEach(t => shot('sfx_forge_drone_grab', t0 + t)); });
      seq('锅炉炸弹：升压 1 秒 → 在身边炸开', ['sfx_forge_bomb_fuse', 'sfx_forge_bomb_boom'], t0 => {
        shot('sfx_forge_bomb_fuse', t0); shot('sfx_forge_bomb_boom', t0 + 1.0); });
      seq('打死一个锅炉炸弹 → 连锁泄压 5 个', ['sfx_forge_bomb_pop'], t0 => { for (let i = 0; i < 5; i++) shot('sfx_forge_bomb_pop', t0 + i * 0.09); });
      seq('冲车撞墙，愣 1 秒', ['sfx_forge_ram_crash'], t0 => shot('sfx_forge_ram_crash', t0)); }
    if (items.some(s => s.id === 'sfx_forge_hammer_warn')) {
      // 时间照锻造室的 src/data/forge.ts：锤预警 1.0 秒 → 落下 0.12 秒砸到底；蒸汽嘶 1.0 秒 → 喷；地板预警 3 秒 → 沉
      seq('锻造锤：预警 1 秒 → 砸到底（三台轮流）', ['sfx_forge_hammer_warn', 'sfx_forge_hammer_slam'], t0 => {
        for (let i = 0; i < 3; i++) { const t = t0 + i * 2.6; shot('sfx_forge_hammer_warn', t, 0, 0.6); shot('sfx_forge_hammer_slam', t + 1.12, 0, 0.8); } });
      seq('蒸汽炉：嘶 1 秒 → 喷', ['sfx_forge_steam_hiss', 'sfx_forge_steam_burst'], t0 => {
        shot('sfx_forge_steam_hiss', t0, 0, 0.5); shot('sfx_forge_steam_burst', t0 + 1.0, 0, 0.7); });
      seq('撞拉杆 → 地板预警 3 秒 → 沉下去', ['sfx_forge_lever', 'sfx_forge_floor_warn', 'sfx_forge_floor_sink'], t0 => {
        shot('sfx_forge_lever', t0, 0, 0.8); shot('sfx_forge_floor_warn', t0 + 0.1, 0, 0.9); shot('sfx_forge_floor_sink', t0 + 3.1); });
      seq('满地低雾', ['sfx_forge_flood'], t0 => shot('sfx_forge_flood', t0, 0, 0.9)); }
    if (items.some(s => s.id === 'sfx_serpent_rumble')) {
      seq('登场：地面震动 2 秒 → 破土而出 + 吼（同时全场小怪被震死）', ['sfx_serpent_rumble', 'sfx_serpent_emerge', 'sfx_kill_big', 'sfx_kill_small'], t0 => {
        shot('sfx_serpent_rumble', t0); shot('sfx_serpent_emerge', t0 + 2.0);
        shot('sfx_kill_big', t0 + 2.1, 0, 1.15); shot('sfx_kill_small', t0 + 2.1, -1200, 0.8); });
      seq('扑咬：嘶（往后缩）→ 0.7 秒后猛冲', ['sfx_serpent_hiss', 'sfx_serpent_lunge'], t0 => {
        shot('sfx_serpent_hiss', t0); shot('sfx_serpent_lunge', t0 + 0.7); });
      seq('吐酸 → 0.6 秒后落地炸开（三口）', ['sfx_serpent_spit', 'sfx_serpent_splat'], t0 => {
        for (let i = 0; i < 3; i++) { shot('sfx_serpent_spit', t0 + i * 0.5); shot('sfx_serpent_splat', t0 + i * 0.5 + 0.6); } });
      seq('连着打爆 5 节身体', ['sfx_serpent_seg_break'], t0 => { for (let i = 0; i < 5; i++) shot('sfx_serpent_seg_break', t0 + i * 0.55); });
      seq('砍蛇头没用（4 下）→ 鼓包鼓起来爆开', ['sfx_serpent_clang', 'sfx_serpent_pustule'], t0 => {
        for (let i = 0; i < 4; i++) shot('sfx_serpent_clang', t0 + i * 0.4); shot('sfx_serpent_pustule', t0 + 1.8); });
      seq('打死', ['sfx_serpent_death'], t0 => shot('sfx_serpent_death', t0)); }
    if (items.some(s => s.id === 'sfx_zero_cool'))
      seq('切进零档：挂零档 + 降档 + 冷却 + 蓄力一起（和游戏里一样）', ['sfx_gear_zero', 'sfx_downshift', 'sfx_zero_cool', 'sfx_zero_charge'], t0 => {
        shot('sfx_gear_zero', t0); shot('sfx_downshift', t0); shot('sfx_zero_cool', t0); shot('sfx_zero_charge', t0, 0, 0.8, true); });
    if (items.some(s => s.id === 'sfx_zero_denied'))
      seq('冷却中连按三次（不行）→ 冷却完（好了）', ['sfx_zero_denied', 'sfx_zero_ready'], t0 => {
        for (let i = 0; i < 3; i++) shot('sfx_zero_denied', t0 + i * 0.45); shot('sfx_zero_ready', t0 + 1.8); });
    if (items.some(s => s.id === 'sfx_scroll_open')) {
      seq('卷轴展开 → 点三个小方块 → 点到一个锁着的 → 收起', ['sfx_scroll_open', 'sfx_ui_tile', 'sfx_ui_locked', 'sfx_scroll_close'], t0 => {
        shot('sfx_scroll_open', t0); [0.9, 1.3, 1.7].forEach(t => shot('sfx_ui_tile', t0 + t)); shot('sfx_ui_locked', t0 + 2.2);
        shot('sfx_scroll_close', t0 + 2.9); });
      seq('漫画连翻四格 → 刷新最高分', ['sfx_comic_page', 'sfx_score_new'], t0 => {
        for (let i = 0; i < 4; i++) shot('sfx_comic_page', t0 + i * 0.7); shot('sfx_score_new', t0 + 3.2, 0, 1, true); }); }
    if (items.some(s => s.id === 'sfx_map_hover'))
      seq('悬停 5 下 → 选定 → 过关', ['sfx_map_hover', 'sfx_map_select', 'sfx_stage_clear'], t0 => {
        for (let i = 0; i < 5; i++) shot('sfx_map_hover', t0 + i * 0.22); shot('sfx_map_select', t0 + 1.3);
        shot('sfx_stage_clear', t0 + 2.0, 0, 1, true); });
    $('#sfx').append(card);
  }
  sync();

  // ---------- 自检（地址后加 #selfcheck） ----------
  if (location.hash === '#selfcheck') (async () => {
    const pre = document.createElement('pre'); pre.id = 'selfcheck'; document.body.append(pre);
    const out = {protocol: location.protocol, embedTracks: Object.keys(EMB.stems), embedSfx: Object.keys(EMB.sfx).length, embedLoops: Object.keys(EMB.loops), stage: 'start'};
    const show = () => { pre.textContent = 'SELFCHECK ' + JSON.stringify(out); }; show();
    const check = (url) => new Promise(res => { const a = new Audio(); a.muted = true; a.preload = 'metadata';
      a.onloadedmetadata = () => res({url, ok: true}); a.onerror = () => res({url, ok: false});
      setTimeout(() => res({url, ok: 'timeout'}), 8000); a.src = url; });
    const urls = new Set();
    $$('audio source').forEach(s => urls.add(s.getAttribute('src')));
    SK.sfx.forEach(s => ['.ogg', '.m4a'].forEach(e => urls.add('b2/sfx/' + s.file + e)));
    SK.vo.forEach(v => ['.ogg', '.m4a'].forEach(e => urls.add('b2/vo/' + v.key + e)));
    const res = await Promise.all([...urls].map(check));
    out.total = res.length; out.loaded = res.filter(x => x.ok === true).length; out.bad = res.filter(x => x.ok !== true); out.stage = 'audio-checked'; show();
  })();

  $('#unverified').innerHTML = `<ul>
    <li>这一批新出的东西（标「新」的）听感都没验证：我只量了节拍、响度、起音时间，旁白另外用语音识别核对了内容。</li>
    <li>BOSS 曲的分轨单听干不干净、主菜单循环的气氛对不对，要你听。</li>
    <li>「模拟打斗」的出刀间隔按设计规范各档的攻击间隔，音量按 manifest 里的假设值，只是让你预览叠在音乐上的感觉，不等于游戏里的实际节奏。</li>
    <li>音效和音乐的音量平衡没在游戏里听过。</li>
    <li>循环音（引擎、冷却）游戏代码还没接；过热警报代码现在是一次性播放，所以我做成了一次性的。</li>
    <li>档位表的嘎哒声要一直当背景响：连着听 15 秒烦不烦、叠在音乐上（先点上面的主战斗曲再点嘎哒的按钮）抢不抢戏，要你听。点火声很低调，和升档声叠在一起还听不听得出来，也要你听。</li>
    <li>猛犬群袭的狗嚎（2026-12-02 第十八批）：你选了 B「一群一起嚎」，登记的是 B 1、B 2（B 3 开头 0.3 秒很小，当预警慢了，没登记）。游戏里静音验过：第一群狗来之前放的是它、偏到狗来的那一边。在游戏里听不听得清、音量够不够，要你试玩时听；音量是假设。</li>
    <li>第二关战斗曲（2026-11-30 第十七批）：都没人听过。我量了节拍、调、像不像噪音、接缝（见卡片最上面那张），第二关战斗曲你挑了 E2，已登记成 music_forge（档位试听台里能听分层）。起伏是我用分轨排的（落下来 4 小节、往回推 4 小节、冲上去 4 小节），排得顺不顺、落下来的时候会不会太空，要你听；分轨单听干不干净也要你听。挑定以后我再拆分轨、登记成 music_forge。</li>
    <li>命中音分材质（2026-11-29 第十六批）：砍肉、砍铁两组都没人听过。我量了长度（140–150 ms）、起音、频段、响度（两组都对齐旧命中声的平均），肉和铁的频谱差（9–14 dB），和击杀确认音叠上来以后在 2–5 kHz 多出来多少（2.7–11.5 dB）。像不像「砍进肉」「砍在铁上」、连砍听不听得烦，要你听。上面的「模拟打斗」也改成了现在的代码：一刀只响一声命中，砍死叠确认音。</li>
    <li>第二关 BOSS MK II（2026-11-28 第十五批）：三段战斗曲和 24 个音效都没人听过。曲子的节拍、接缝、分轨我量过（见卡片）；阶段一和阶段二、三是分开生成的（一次生成里模型不肯换鼓型），换阶段时的衔接要你听。音效「连起来听」的先后和间隔照 sk-forge 会话的 mk2.ts，那边的代码还在写，没由游戏触发过。</li>
    <li>打击感第二轮（2026-11-28 第十四批）：击杀确认和低频冲击都没人听过。低频冲击的 40–60 Hz 那层笔记本喇叭放不出来，要戴耳机或者接音箱听；100–200 Hz 那层笔记本上应该听得到，要你确认。</li>
    <li>锻造室的 6 种机械敌人（2026-11-28 第十三批）：没人听过。焊工 0.5 秒处喷火、锅炉升压正好 1 秒是按锻造室代码里的数对的；「连起来听」里抓零件和连锁泄压的间隔是我假设的。</li>
    <li>第二关锻造室的机关（2026-11-28 第十二批，8 个编号）：没人听过。时长按锻造室代码里的数对过（锤预警 1 秒、蒸汽嘶 1 秒、地板预警 3 秒、低雾嘶 1.5 秒），「连起来听」的按钮照这些时间、按代码里乘的音量放。</li>
    <li>第一关 BOSS 污泥巨蛇（2026-11-27 第十一批）：两版战斗曲和 10 个音效都没人听过。两版曲子的节拍、接缝、分轨我量过（见卡片），哪一版更像「下水道里的巨蛇」要你挑；挑完告诉我，我把它定成 music_boss_serpent。音效的「连起来听」按钮里先后顺序和间隔是我假设的，代码还没接。</li>
    <li>第十批（2026-11-27：零档冷却、关卡选择卷轴、图鉴、漫画、最高分，9 个编号）：一条都没人听过。我量了起音、长度、频段、响度，最高分那条量了音高走向（A → D，D 大调）。零档那组照游戏里同时放的几声一起放了一个按钮，冷却声和挂零档声挤不挤要你听。</li>
    <li>村庄新手教学关（2026-11-25 第九批）：音乐、环境、7 个音效都没人听过。我量了音乐的节拍（112 BPM，相位偏差不到 1 ms）、接缝、响度；音效的起音、频段、音高（「完成一步」D6 → G6、小旗 B4、教学完成的号角落在 G5，都在村庄音乐的调里）；环境里每个点缀在自己的频段里比底高多少。「音乐 + 村庄环境一起」那个按钮是照清单音量放的，两者的比例要你听。</li>
    <li>第八批（2026-11-25：玩家死亡、开场站起、连击升档、三种改造技能、世界地图，21 个编号）：一条都没人听过，游戏代码也还没接。我量了每条的起音、长度、音高走向（蓄力一路升、挂零档和进子弹时间一路降、退出一路升）、响度，和会连放的几个（枪声、连锁斩、回血）叠起来的样子。每组下面「连起来听」的按钮里，先后顺序和间隔是我假设的。地图氛围是三层拼的 12 秒循环，耳机里够不够「远」、小音箱上听不听得见，要你听。</li>
    <li>敌人倒地（2026-11-25 新增）：我只量了起音、频谱、响度，和照最密的放法叠 12 声以后的样子，没人听过。「一炮下去」那个按钮里，倒地声在击杀声之后 0.3 秒开始、每 45 ms 一声，是我假设的节奏，不等于游戏里的；垫在击杀声后面够不够低、成片倒下像不像，要你听。</li>
    <li>2026-11-25 新增的三组（零件拾取、可破坏物件、档位热量表）：我只量了音高、起音、频谱和响度，没人听过。小零件的三个变体量出来是同一个音（G6），连捡升调好不好听、升到顶刺不刺耳要你听。</li>
    <li>Safari 和 Firefox 下的循环没测。</li>
  </ul>`;
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

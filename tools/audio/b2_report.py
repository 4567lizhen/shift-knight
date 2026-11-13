"""把第二批的账本和测量结果打印成 Markdown 表格，贴进 docs/记录/音频.md 用。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import el

DATA = el.REVIEW / "data2"


def load(name: str):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> None:
    led = [json.loads(x) for x in el.LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    b2 = [e for e in led if e.get("batch") == 2]
    kind = defaultdict(lambda: [0, 0])
    for e in b2:
        kind[e.get("kind", "其他")][0] += 1
        kind[e.get("kind", "其他")][1] += int(e.get("credits", 0))
    names = {"music": "音乐", "stems": "分轨", "sfx": "音效", "vo": "旁白", "stt": "语音识别核对"}
    print("### 积分汇总\n\n| 类别 | 调用次数 | 积分 |\n|---|---|---|")
    for k, (n, c) in kind.items():
        print(f"| {names.get(k, k)} | {n} | {c:,} |")
    total = sum(v[1] for v in kind.values())
    print(f"| **第二批合计** | {len(b2)} | **{total:,}** |")
    print(f"\n两批累计 {el.ledger_total():,}。")

    print("\n### 重出和废弃\n\n| 调用 | 积分 | 备注 |\n|---|---|---|")
    seen = defaultdict(int)
    for e in b2:
        seen[e["label"]] += 1
    for e in b2:
        if e.get("retake") or seen[e["label"]] > 1 or e.get("note"):
            print(f"| `{e['label']}` | {e.get('credits', 0)} | {'重出。' if e.get('retake') else ''}{e.get('note', '')} |")

    print("\n### 音乐\n\n| 编号 | 内容 | 循环 | 实测 BPM | 第一拍 (ms) | 抖动 95% (ms) | 接缝起音（曲内范围） | 响度 (LUFS) | 积分 |\n|---|---|---|---|---|---|---|---|---|")
    for mid, name, f in (("music_boss", "BOSS 曲（A 方向）", "loop_boss.json"), ("music_menu", "主菜单循环", "loop_menu.json")):
        d = load(f)
        if not d:
            continue
        s = d["seam"]
        prefix = "boss" if "boss" in f else "menu"
        c = d["credits"]
        print(f"| `{mid}` | {name} | {d['bars']} 小节 = {d['loop_ms']:.3f} ms，从第 {round((d['start_sample_in_raw'] - 1105) / (d['loop_samples'] / d['bars'])) + 1} 小节起 | "
              f"{d['beat']['bpm']:.3f} | {d['beat']['first_beat_ms']} | {d['beat']['jitter_ms']['p95']} | "
              f"{s['onset_at_seam']}（{s['onset_at_inner_barlines']['min']}–{s['onset_at_inner_barlines']['max']}） | "
              f"{d['files'][prefix]['loudness']['lufs']} | 生成 {c['music']}" + (f"，分轨 {c['stems']}" if c.get("stems") else "") + " |")
    for s in load("stingers.json") or []:
        print(f"| `music_{s['name']}` | {'通关' if s['name'] == 'victory' else '失败'}尾声 | 不循环，{s['duration_s']:.1f} 秒 | – | – | – | – | {s['loudness_after']['lufs']} | {s['credits']} |")

    b = load("loop_boss.json")
    if b:
        st = b["six_stems"]
        print(f"\nBOSS 曲分轨：延迟 {b['stem_lag_samples']} 采样；六轨相对整曲 鼓 {st['drums']} / 贝斯 {st['bass']} / 吉他 {st['guitar']} / 其他 {st['other']} / 钢琴 {st['piano']} / 人声 {st['vocals']} dB；"
              f"六轨相加和原曲差 {b['six_stems_residual_db']} dB；游戏用的三轨相加误差 {b['stems_sum_error_db']} dB。")

    print("\n### 旁白\n\n| 编号 | 句子 | 时长 (秒) | 响度 (LUFS) | 语音识别听到的 | 积分 |\n|---|---|---|---|---|---|")
    chk = load("vo_check.json") or {}
    for v in load("vo.json") or []:
        h = chk.get(v["key"], {})
        print(f"| `{v['id']}` | {v['show']} | {v['duration_s']:.2f} | {v['loudness_after']['lufs']} | {h.get('heard', '–')} {'✓' if h.get('ok') else '✗'} | {'沿用第一批' if v['round1'] else v['credits']} |")

    print("\n### 音效\n\n| 编号 | 文件 | 内容 | 时长 (秒) | 起音到半峰 (ms) | 积分 |\n|---|---|---|---|---|---|")
    for s in load("sfx.json") or []:
        print(f"| `{s['id']}` | `{s['file']}` | {s['what']}{'（循环）' if s['loop'] else ''} | {s['duration_s']:.2f} | {s['attack_to_half_peak_ms']} | {'沿用第一批' if s['round1'] else s['credits']} |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

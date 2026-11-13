"""把账本和测量结果打印成 Markdown 表格，贴进 docs/记录/音频.md 用。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import el

DATA = el.REVIEW / "data"


def load(name: str):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def main() -> None:
    led = [json.loads(x) for x in el.LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    kind = defaultdict(lambda: [0, 0])
    for e in led:
        kind[e.get("kind", "其他")][0] += 1
        kind[e.get("kind", "其他")][1] += int(e.get("credits", 0))
    print("### 积分汇总\n\n| 类别 | 调用次数 | 积分 |\n|---|---|---|")
    names = {"music": "音乐", "stems": "分轨", "sfx": "音效", "vo": "旁白"}
    for k, (n, c) in kind.items():
        print(f"| {names.get(k, k)} | {n} | {c:,} |")
    print(f"| **合计** | {len(led)} | **{sum(v[1] for v in kind.values()):,}** |")

    print("\n### 逐次调用\n\n| 时间 | 调用 | 模型 / 参数 | 积分 | 备注 |\n|---|---|---|---|---|")
    for e in led:
        if e.get("kind") == "music":
            par = f"{e['model']}，{e['requested_ms']} ms"
        elif e.get("kind") == "stems":
            par = e["variation"]
        elif e.get("kind") == "sfx":
            par = f"{e['model']}，{e['seconds']} 秒"
        elif e.get("kind") == "vo":
            par = f"{e['model']}，{e['voice']}，{e['chars']} 字符"
        else:
            par = ""
        print(f"| {e['ts'][11:]} | `{e['label']}` | {par} | {e.get('credits', 0)} | {e.get('note', '')} |")

    music = load("music.json")
    print("\n### 音乐节拍实测\n\n| 样张 | 实测 BPM | 每 8 小节局部 BPM | 抖动 中位 / 95% / 最大 (ms) | 最大相位漂移 (ms) | 清晰起音的拍 | 第一拍 (ms) 处理后 / 原始 | 原始开头静音 (ms) | 原始响度 → 处理后 (LUFS) | 判定 |\n|---|---|---|---|---|---|---|---|---|---|")
    for m in music:
        b, r = m["beat"], m["raw_beat"]
        print(f"| {m['title']} | {b['bpm']:.3f} | {b['local_bpm_range'][0]:.3f}–{b['local_bpm_range'][1]:.3f} | "
              f"{b['jitter_ms']['median']} / {b['jitter_ms']['p95']} / {b['jitter_ms']['max']} | {b['max_phase_dev_ms']} | "
              f"{b['beats_with_clear_onset']}/{b['beats_total']} | {b['first_beat_ms']} / {r['first_beat_ms']} | {r['leading_silence_ms']} | "
              f"{m['loudness_before']['lufs']} → {m['loudness_after']['lufs']} | {'稳' if b['stable'] else '不稳'} |")

    sfx = load("sfx.json")
    cost = defaultdict(int)
    for e in led:
        cost[e["label"]] += int(e.get("credits", 0))
    print("\n### 音效\n\n| 文件 | 编号 | 取向 | 要的时长 → 处理后 (秒) | 起音到半峰 (ms) | 积分 |\n|---|---|---|---|---|---|")
    for s in sfx:
        print(f"| `{s['file']}` | `{s['id']}` | {s['what']} | {s['seconds']} → {s['duration_s']:.2f} | {s['attack_to_half_peak_ms']} | {cost['sfx_' + s['file']]} |")

    vo = load("vo.json")
    print("\n### 旁白\n\n| 模型 | 嗓音 | 句子 | 时长 (秒) | 处理前 → 处理后 (LUFS) | 真峰值 (dBTP) | 积分 |\n|---|---|---|---|---|---|---|")
    for v in vo:
        c = cost[f"vo_{v['model']}_{v['voice_key']}_{v['line_key']}"]
        print(f"| {v['model']} | {v['voice']} | {v['line']} | {v['duration_s']:.2f} | {v['loudness_before']['lufs']} → {v['loudness_after']['lufs']} | {v['loudness_after']['true_peak_db']} | {c} |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

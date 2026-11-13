"""根据 review/音频样张/data/*.json 写 public/assets/manifest.audio.json。

本轮登记的全是样张（status = sample），方向还没定：
- music_main：B 方向的 32 小节循环 + 三条分轨，先让主线能接节拍和档位分层；
- 五个音效各两个变体；
- 三句旁白先用一个嗓音占位（VO_PLACEHOLDER）。
字段写法以 src/game/assets.ts 现在实际读的为准（旁白的 type 是 voice）。
"""
from __future__ import annotations

import json
import shutil
import sys

import el

DATA = el.REVIEW / "data"
PUBLIC = el.ROOT / "public" / "assets"

# 2026-11-10 Jacky：游戏一加载就自动循环放 music_main，主线的预览窗每次重载都会响，
# 盖住了他在试听页里听别的曲子。方向定下来之前先不登记音乐；文件留在 public/assets/audio/music/，
# 要恢复就把这里改回 True 再跑一遍本脚本。
REGISTER_MUSIC = False
# 同一天：撤掉音乐后复测，预览窗里的游戏还在断续放打斗音效，同样干扰试听，所以音效和旁白也先不登记。
# 文件都留在 public/assets/audio/，改回 True 再跑一遍就恢复。
REGISTER_SFX_VO = False

# 旁白：Jacky 2026-11-10 选定 eleven_v4 + Adam（v4 比 v3 强很多，Adam 最符合预期）
VO_PLACEHOLDER = ("eleven_v4", "adam")

# Jacky 2026-11-10 选的取向。没列在这里的音效两个取向都留着，当随机变体用。
# - 升档用取向 1（引擎拉转速 + 入挡），暂定：角色模型和立绘出来后可能再调。
# - 过热爆炸用取向 2；取向 1 像 TNT，不像装备过热炸开。
SFX_CHOSEN = {"sfx_upshift": ["upshift_1"], "sfx_overheat_boom": ["overheat_boom_2"]}

# 音量是假设：音效按峰值 −1 dBFS 做的，直接满音量叠在 −16 LUFS 的音乐上会太响；没在游戏里听过
SFX_VOLUME = {"sfx_slash_2": 0.5, "sfx_hit": 0.6, "sfx_kill_small": 0.6, "sfx_upshift": 0.7,
              "sfx_overheat_boom": 0.9}


def load(name: str):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> None:
    assets = []
    loop = load("loop.json") if REGISTER_MUSIC else None
    if loop:
        assets.append({
            "id": "music_main", "type": "music",
            "files": ["audio/music/main.ogg", "audio/music/main.m4a"],
            "bpm": 140,
            "firstBeatMs": int(round(loop["beat"]["first_beat_ms"])),
            "loopStartMs": 0,
            "loopEndMs": int(round(loop["loop_ms"])),
            "bars": loop["bars"], "beatsPerBar": 4,
            "loopSamples": loop["loop_samples"], "sampleRate": 44100,
            "stems": {"drums": "audio/music/main_drums", "bass": "audio/music/main_bass",
                      "other": "audio/music/main_other"},
            "volume": 0.7,
            "status": "sample",
            "note": "方向未定，先用 B（电子摇滚）占位。整个文件就是 32 小节循环体，直接整文件循环；"
                    "三条分轨和整曲等长、同增益，other = 整曲 − 鼓 − 贝斯，三轨相加等于整曲。"
                    f"实测 {loop['beat']['bpm']} BPM。",
        })
    groups: dict[str, list[str]] = {}
    for s in load("sfx.json") or []:
        chosen = SFX_CHOSEN.get(s["id"])
        if chosen is not None and s["file"] not in chosen:
            # 没选中的取向不留在会进仓库的目录里（review/ 和 raw/ 里还有）
            for ext in ("ogg", "m4a"):
                (PUBLIC / "audio" / "sfx" / f"{s['file']}.{ext}").unlink(missing_ok=True)
            continue
        groups.setdefault(s["id"], []).append("audio/sfx/" + s["file"])
    for sid, variants in groups.items():
        if not REGISTER_SFX_VO:
            break
        assets.append({"id": sid, "type": "sfx", "variants": variants,
                       "volume": SFX_VOLUME.get(sid, 0.6), "status": "sample",
                       "note": "样张；Jacky 已选取向，量产时再补足变体数。音量是假设"})
    model, voice = VO_PLACEHOLDER
    for v in load("vo.json") or []:
        if v["model"] != model or v["voice_key"] != voice:
            continue
        name = v["line_key"]
        dst = PUBLIC / "audio" / "vo"
        dst.mkdir(parents=True, exist_ok=True)
        for ext in ("ogg", "m4a"):
            shutil.copyfile(el.REVIEW / "vo" / model / f"{voice}_{name}.{ext}", dst / f"{name}.{ext}")
        if not REGISTER_SFX_VO:
            continue
        assets.append({"id": v["id"], "type": "voice",
                       "files": [f"audio/vo/{name}.ogg", f"audio/vo/{name}.m4a"],
                       "volume": 1.0, "status": "sample",
                       "note": f"样张；嗓音已定：{v['voice']}（{model}）"})
    out = PUBLIC / "manifest.audio.json"
    out.write_text(json.dumps({"version": 1, "assets": assets}, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print("已写", out, "共", len(assets), "条")
    # 核对登记的文件都在
    missing = []
    for a in assets:
        paths = a.get("files") or [p + e for p in a.get("variants", []) for e in (".ogg", ".m4a")]
        for st in (a.get("stems") or {}).values():
            paths += [st + ".ogg", st + ".m4a"]
        for p in paths:
            if not (PUBLIC / p).exists():
                missing.append(p)
    print("缺文件：", missing or "无")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

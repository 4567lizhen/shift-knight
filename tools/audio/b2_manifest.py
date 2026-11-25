"""第二批的 manifest。用法：python b2_manifest.py [--register]

默认只写「备好的」完整清单到 tools/audio/manifest.staged.json，不动游戏正在读的那份：
2026-11-10 Jacky 让我先把游戏里的声音关掉（主线的预览窗在后台跑游戏，会一直响），
所以 public/assets/manifest.audio.json 保持为空，直到他说登记回去。
加 --register 才会把完整清单写进 public/assets/manifest.audio.json。

编号以 src/data/audio.ts 和 GameScene 里实际调用的为准。全部 status = sample。
"""
from __future__ import annotations

import json
import sys

import b2_defs as D
import el

DATA2 = el.REVIEW / "data2"
DATA1 = el.REVIEW / "data"
PUBLIC = el.ROOT / "public" / "assets"
STAGED = el.ROOT / "tools" / "audio" / "manifest.staged.json"


# 个别编号单独写说明
NOTES = {
    "sfx_fall_small": "2026-11-25 新增：小怪倒地，180 ms 的一声闷响带一点铁件，三个变体已拉平响度，起音都在 5 ms 以内。"
                      "垫在击杀声后面用：按声级比 sfx_kill_small 的平均低约 4 dB。Jacky 还没听。音量是假设，代码按只数另乘的倍率没算在内。",
    "sfx_fall_big": "2026-11-25 新增：大怪倒地，380 ms，重重砸地 + 铁壳哐的一声，两个变体已拉平响度。"
                    "按声级比 sfx_kill_big 的平均低约 4 dB。Jacky 还没听。音量是假设，代码按只数另乘的倍率没算在内。",
    "sfx_gauge_tick": "2026-11-25 新增：档位表后面的齿轮跳一格的嘎哒声，60 ms，四个变体是同一段棘轮素材里的四下，已拉平响度。"
                      "偏低、不亮（2 kHz 以上的能量不到 6%）。Jacky 还没听。音量是假设：按声级比 sfx_part 低约 5.6 dB，代码还会再乘 0.5 / 0.32。",
    "sfx_gauge_ignite": "2026-11-25 新增：升到 3 档时表顶的火点着的一小声「呼」，340 ms，低调。会和 sfx_upshift 叠在一起。Jacky 还没听。音量是假设。",
    "sfx_part": "2026-11-25 新增：捡到小零件，75 ms 的一声叮，三个变体都对到 G6（1568 Hz）并拉平了响度，"
                "代码逐个升调用。Jacky 还没听。音量是假设（比旧的 sfx_orb 轻约 2.5 dB）。",
    "sfx_part_big": "2026-11-25 新增：捡到大零件，240 ms 的哐叮，主音同样是 G6，下面多一层中低频。Jacky 还没听。音量是假设。",
    "sfx_prop_hit": "2026-11-25 新增：砍到没碎的物件，120 ms 的闷响；变体 1 是木头、变体 2 是铁皮。Jacky 还没听。音量是假设。",
    "sfx_crate_break": "2026-11-25 新增：木箱碎开，约 430 ms。Jacky 还没听。音量是假设。",
    "sfx_gearbox_break": "2026-11-25 新增：齿轮箱裂开，600 ms，壳子崩开 + 零件洒地。Jacky 还没听。音量是假设。",
    "sfx_barrel_explode": "2026-11-25 新增：油桶 / 铁罐爆炸，约 680 ms，脆的一声炸 + 铁皮桶身。比 sfx_overheat_boom 短得多、"
                          "低频少得多。Jacky 还没听。音量是假设。",
    "sfx_gauge_lock": "2026-11-25 新增：过热时档位表的卡扣扣死，190 ms 的咔哒（先一声轻的，60 ms 后一声重的）。Jacky 还没听。音量是假设。",
    "sfx_gauge_unlock": "2026-11-25 新增：冷却完卡扣弹开，150 ms，比扣死轻。Jacky 还没听。音量是假设。",
    "sfx_gear_clank": "2026-11-24 新增：地牢墙上巨大齿轮咬合的一声，环境音。两个变体已拉平响度。Jacky 还没听。"
                      "音量是假设值：贴脸时峰值和横扫挥砍相当、整体响度低约 6 dB；代码还会按距离乘 0.2–1。",
    "sfx_acid_sizzle": "2026-11-24 新增：骑士站在绿色腐蚀液里的循环音，1.8 秒无缝循环。Jacky 还没听。"
                       "音量是按响度算的假设值（在游戏里比 sfx_cooldown 低约 5 dB）。",
}


def load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def loop_entry(mid: str, prefix: str, loop: dict, stems: bool, note: str) -> dict:
    e = {
        "id": mid, "type": "music",
        "files": [f"audio/music/{prefix}.ogg", f"audio/music/{prefix}.m4a"],
        "bpm": 140, "firstBeatMs": int(round(loop["beat"]["first_beat_ms"])),
        "loopStartMs": 0, "loopEndMs": int(round(loop["loop_ms"])),
        "bars": loop["bars"], "beatsPerBar": 4, "loopSamples": loop["loop_samples"], "sampleRate": 44100,
    }
    if stems:
        e["stems"] = {k: f"audio/music/{prefix}_{k}" for k in ("drums", "bass", "other")}
    e.update({"volume": 0.7, "status": "sample", "note": note})
    return e


def build() -> list:
    assets = []
    main = load(DATA1 / "loop.json")
    boss = load(DATA2 / "loop_boss.json")
    menu = load(DATA2 / "loop_menu.json")
    if main:
        assets.append(loop_entry("music_main", "main", main, True,
                                 "B 方向（电子摇滚 + 工业打击）。Jacky 2026-11-10 定为主战斗曲，循环接缝他听过、通过。"
                                 "整个文件就是 32 小节循环体；三条分轨和整曲等长、同增益，other = 整曲 − 鼓 − 贝斯。"))
    if boss:
        assets.append(loop_entry("music_boss", "boss", boss, True,
                                 "A 方向（交响摇滚 + 铜管），第一版，Jacky 还没听。结构和 music_main 完全一样：32 小节、同 BPM、三条分轨。"))
    if menu:
        assets.append(loop_entry("music_menu", "menu", menu, False,
                                 "主菜单短循环，16 小节，第一版，Jacky 还没听。没有分轨。代码里还没有用到这个编号。"))
    for s in load(DATA2 / "stingers.json") or []:
        assets.append({"id": f"music_{s['name']}", "type": "music",
                       "files": [f"audio/music/{s['name']}.ogg", f"audio/music/{s['name']}.m4a"],
                       "durationMs": int(round(s["duration_s"] * 1000)), "loop": False,
                       "volume": 0.8, "status": "sample",
                       "note": "一次性的尾声，不循环（现在 AudioBus.playMusic 一律循环，接的时候要注意）。第一版，Jacky 还没听。"})

    groups: dict[str, list] = {}
    meta: dict[str, dict] = {}
    for s in load(DATA2 / "sfx.json") or []:
        if s.get("hold"):
            continue  # 备选：只在试听页里，不进游戏
        groups.setdefault(s["id"], []).append("audio/sfx/" + s["file"])
        meta.setdefault(s["id"], {"loop": s["loop"], "all_round1": True})
        meta[s["id"]]["all_round1"] &= s["round1"]
    for sid, variants in groups.items():
        e = {"id": sid, "type": "sfx", "variants": variants, "volume": D.SFX_VOLUME.get(sid, 0.6)}
        if meta[sid]["loop"]:
            e["loop"] = True
        e["status"] = "sample"
        e["note"] = NOTES.get(sid) or (("Jacky 听过并认可。" if meta[sid]["all_round1"] else "含第二批新出的变体，Jacky 还没听。") + "音量是假设。")
        assets.append(e)

    for v in load(DATA2 / "vo.json") or []:
        assets.append({"id": v["id"], "type": "voice",
                       "files": [f"audio/vo/{v['key']}.ogg", f"audio/vo/{v['key']}.m4a"],
                       "volume": 1.0, "status": "sample",
                       "note": f"{v['voice']}（{v['model']}），" + ("Jacky 听过并认可。" if v["round1"] else "第二批新出，内容用语音识别核对过，Jacky 还没听。")})
    return assets


def main() -> None:
    assets = build()
    doc = json.dumps({"version": 1, "assets": assets}, ensure_ascii=False, indent=2) + "\n"
    STAGED.write_text(doc, encoding="utf-8")
    missing = []
    used = set()
    for a in assets:
        paths = list(a.get("files") or [p + e for p in a.get("variants", []) for e in (".ogg", ".m4a")])
        for st in (a.get("stems") or {}).values():
            paths += [st + ".ogg", st + ".m4a"]
        for p in paths:
            used.add(p)
            if not (PUBLIC / p).exists():
                missing.append(p)
    # public/assets/audio 里没被清单用到的文件（第一批留下的）清掉，免得进仓库
    stale = [f for f in (PUBLIC / "audio").rglob("*") if f.is_file()
             and f.relative_to(PUBLIC).as_posix() not in used]
    for f in stale:
        f.unlink()
    files = [f for f in (PUBLIC / "audio").rglob("*") if f.is_file()]
    print("备好的清单：", STAGED, "共", len(assets), "条；缺文件：", missing or "无",
          "；清掉没用到的旧文件", [f.name for f in stale] or "无")
    print("public/assets/audio：", len(files), "个文件", round(sum(f.stat().st_size for f in files) / 1e6, 1), "MB")
    if "--register" in sys.argv:
        (PUBLIC / "manifest.audio.json").write_text(doc, encoding="utf-8")
        print("已登记进 public/assets/manifest.audio.json")
    else:
        print("没有改 public/assets/manifest.audio.json（游戏仍然静音）。要登记：python b2_manifest.py --register")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

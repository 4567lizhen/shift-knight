"""出英文旁白样张。用法：python gen_vo.py [模型...]   默认 eleven_v3 和 eleven_v4 都出

3 句 × 3 个预置嗓音（都是 ElevenLabs 自带的 premade 声音，不克隆任何人）。
原始 MP3 存到 raw/audio/vo/<模型>/<嗓音>_<句子>.mp3。
"""
from __future__ import annotations

import json
import sys

import el

VOICES = [
    {"key": "charlie", "voice_id": "IKne3meq5aSn9XLyUdCD", "name": "Charlie",
     "what": "年轻男声，澳洲口音，自带亢奋感（官方标签 hyped）"},
    {"key": "harry", "voice_id": "SOYHLrjzK2X1ezoPC6cr", "name": "Harry",
     "what": "年轻男声，美式，粗粝的战士嗓（官方标签 Fierce Warrior）"},
    {"key": "adam", "voice_id": "pNInz6obpgDQGcFmaJgB", "name": "Adam",
     "what": "中年男声，美式，明亮强势、穿透力强（官方标签 Dominant, Firm）"},
]

LINES = [
    {"key": "top_gear", "id": "vo_top_gear", "show": "Top Gear!",
     "text": "[hyped arena sports announcer, shouting] TOP GEAR!"},
    {"key": "overheat", "id": "vo_overheat", "show": "Overheat!",
     "text": "[hyped arena sports announcer, shouting in alarm] OVERHEAT!"},
    {"key": "combo_50", "id": "vo_combo_50", "show": "50 Combo!",
     "text": "[hyped arena sports announcer, shouting] FIFTY COMBO!"},
]

SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.6, "use_speaker_boost": True}


def main() -> None:
    models = sys.argv[1:] or ["eleven_v3", "eleven_v4"]
    base = el.RAW / "vo"
    base.mkdir(parents=True, exist_ok=True)
    (base / "vo_requests.json").write_text(
        json.dumps({"voices": VOICES, "lines": LINES, "voice_settings": SETTINGS, "models": models},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    for model in models:
        out = base / model
        out.mkdir(parents=True, exist_ok=True)
        for v in VOICES:
            for ln in LINES:
                dst = out / f"{v['key']}_{ln['key']}.mp3"
                if dst.exists():
                    print("  已有，跳过", dst.name)
                    continue
                el.guard(200)
                body = {"text": ln["text"], "model_id": model, "voice_settings": SETTINGS,
                        "language_code": "en"}
                label = f"vo_{model}_{v['key']}_{ln['key']}"
                r = el.billed_post(
                    label, f"/v1/text-to-speech/{v['voice_id']}",
                    params={"output_format": "mp3_44100_192"}, json_body=body, timeout=300,
                    meta={"kind": "vo", "model": model, "voice": v["name"], "chars": len(ln["text"])},
                    save_to=dst,
                )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

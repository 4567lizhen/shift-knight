"""分轨分离。用法：python stems.py <raw/audio/music 下的名字，不带后缀> [two_stems_v1|six_stems_v1]

上传接口直接返回的原始 MP3，结果 ZIP 解到 raw/audio/stems/<名字>/。
"""
from __future__ import annotations

import io
import sys
import zipfile

import el


def main() -> None:
    name = sys.argv[1]
    variation = sys.argv[2] if len(sys.argv) > 2 else "six_stems_v1"
    src = el.RAW / "music" / f"{name}.mp3"
    out = el.RAW / "stems" / name
    out.mkdir(parents=True, exist_ok=True)

    el.guard(4000)
    with src.open("rb") as f:
        r = el.billed_post(
            f"stems_{name}", "/v1/music/stem-separation",
            params={"output_format": "mp3_44100_192"},
            files={"file": (src.name, f, "audio/mpeg")},
            data={"stem_variation_id": variation},
            timeout=1200,
            meta={"kind": "stems", "variation": variation, "source": src.name},
        )
    if r.status_code != 200:
        sys.exit(1)
    (out / "stems.zip").write_bytes(r.content)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for info in z.infolist():
            # 只取文件名，防止压缩包里的路径跑到目录外面
            safe = info.filename.replace("\\", "/").split("/")[-1]
            if not safe:
                continue
            (out / safe).write_bytes(z.read(info))
            print("  ", safe, info.file_size, "字节")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

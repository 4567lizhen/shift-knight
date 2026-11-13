"""找 ffmpeg / ffprobe 并封装几个常用操作。"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def _find(name: str) -> str:
    p = shutil.which(name)
    if p:
        return p
    base = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages")
    hits = sorted(glob.glob(os.path.join(base, "Gyan.FFmpeg_*", "ffmpeg-*", "bin", name + ".exe")))
    if not hits:
        raise SystemExit(f"找不到 {name}，请确认 winget 的 Gyan.FFmpeg 已安装")
    return hits[-1]


FFMPEG = _find("ffmpeg")
FFPROBE = _find("ffprobe")


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-y", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        raise RuntimeError("ffmpeg 失败：\n" + p.stderr[-2000:])
    return p


def duration(path: Path | str) -> float:
    p = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    return float(json.loads(p.stdout)["format"]["duration"])


def to_wav(src: Path | str, dst: Path | str, sr: int = 44100, channels: int | None = None) -> None:
    args = ["-i", str(src), "-ar", str(sr)]
    if channels:
        args += ["-ac", str(channels)]
    args += ["-c:a", "pcm_s24le", str(dst)]
    run(args)


def read(path: Path | str) -> tuple[np.ndarray, int]:
    """读成 float64，形状 (采样数, 声道数)。"""
    y, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return y, sr


def write(path: Path | str, y: np.ndarray, sr: int) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y, sr, subtype="PCM_24")


def loudness(path: Path | str) -> dict:
    """用 loudnorm 的分析模式量整体响度和真峰值。"""
    p = run(["-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.S)
    d = json.loads(m.group(0))
    out = {}
    for k_src, k in (("input_i", "lufs"), ("input_tp", "true_peak_db"), ("input_lra", "lra")):
        try:
            out[k] = float(d[k_src])
        except ValueError:
            out[k] = float("-inf")
    return out


def encode_pair(wav: Path | str, out_noext: Path | str, mono: bool = False,
                vorbis_q: float = 6, aac_kbps: int = 192) -> list[Path]:
    """同一份 WAV 导出 OGG Vorbis 和 M4A(AAC)，44.1 kHz。"""
    out_noext = Path(out_noext)
    out_noext.parent.mkdir(parents=True, exist_ok=True)
    ch = ["-ac", "1"] if mono else []
    ogg = out_noext.with_name(out_noext.name + ".ogg")
    m4a = out_noext.with_name(out_noext.name + ".m4a")
    run(["-i", str(wav), "-ar", "44100", *ch, "-c:a", "libvorbis", "-q:a", str(vorbis_q), str(ogg)])
    run(["-i", str(wav), "-ar", "44100", *ch, "-c:a", "aac", "-b:a", f"{aac_kbps}k",
         "-movflags", "+faststart", str(m4a)])
    return [ogg, m4a]

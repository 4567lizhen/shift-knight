"""重做收尾：public/assets/art/enemies/px 下被重新存过、但像素和 git HEAD 一模一样的图，还原成原文件（免得提交里多出只是重新压缩的改动）。

    python tools/art/px_redo_tidy.py
"""
import io
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


def main():
    out = subprocess.run(['git', 'diff', '--name-only', '--', 'public/assets/art/enemies/px'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    same = []
    for p in out:
        head = subprocess.run(['git', 'show', f'HEAD:{p}'], cwd=ROOT, capture_output=True).stdout
        if not head:
            continue
        a = np.asarray(Image.open(io.BytesIO(head)).convert('RGBA'))
        b = np.asarray(Image.open(ROOT / p).convert('RGBA'))
        if a.shape == b.shape and (a == b).all():
            (ROOT / p).write_bytes(head)
            same.append(p)
    print('像素没变、已还原：', same or '无')


if __name__ == '__main__':
    main()

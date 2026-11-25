"""骑士动作自动质检（主线的验收线）：
- 循环相邻两帧变化的像素 ≤ 约 10–12%（含首尾接缝）；
- 重心（不透明像素的平均位置）横向晃动 ≤ 1 像素；
- 外接框不跳；
- 输出每套的高、宽（剪影对比用）。
    python tools/art/knight_qc.py <精灵表.png> [帧宽=68] ...
"""
import sys

import numpy as np
from PIL import Image


def frames_of(path, fw=68):
    im = np.asarray(Image.open(path).convert('RGBA'))
    n = im.shape[1] // fw
    return [im[:, i * fw:(i + 1) * fw] for i in range(n)]


def stats(frames):
    al = [f[..., 3] > 0 for f in frames]
    n = len(frames)
    ch = []
    for i in range(n):
        a, b = frames[i], frames[(i + 1) % n]
        diff = (a != b).any(-1) & (al[i] | al[(i + 1) % n])
        ch.append(diff.sum() / max(1, (al[i] | al[(i + 1) % n]).sum()))
    cx = [np.where(m)[1].mean() for m in al]
    cy = [np.where(m)[0].mean() for m in al]
    bb = []
    for m in al:
        ys, xs = np.where(m)
        bb.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    bb = np.array(bb)
    return {
        'frames': n,
        'change_max': float(max(ch)) if n > 1 else 0.0,
        'change': [round(float(c), 3) for c in ch] if n > 1 else [],
        'cx_sway': float(max(cx) - min(cx)),
        'cy_sway': float(max(cy) - min(cy)),
        'bbox_jump': int((bb.max(0) - bb.min(0)).max()),
        'h': int((bb[:, 3] - bb[:, 1]).max()),
        'w': int((bb[:, 2] - bb[:, 0]).max()),
        'feet': int(bb[:, 3].max()),
    }


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for p in sys.argv[1:]:
        print(p, stats(frames_of(p)))

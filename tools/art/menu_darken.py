"""远景压暗：越靠塔、越靠左上越暗；橙窗、毒绿这些自发光不压；标题和骑士不压。压完再走 concept_pixelize。
python menu_darken.py <原图> <输出> [强度=0.55]
"""
import sys
import numpy as np
from PIL import Image


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def main(src, out, k=0.55):
    im = np.asarray(Image.open(src).convert('RGB')).astype(float)
    H, W, _ = im.shape
    y, x = np.mgrid[0:H, 0:W]
    u, v = x / W, y / H
    # 暗的方向：左上（塔、黑暗团）→ 右下（近景、骑士）。0.55 线以左上满强度，0.95 以右下为 0
    d = (u * 0.75 + v * 0.55)
    m = 1 - smooth((d - 0.40) / 0.45)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    L = 0.2126 * r + 0.7152 * g + 0.0722 * b
    # 标题只保护字本身（框里偏亮或偏暖的像素，往外扩一圈），背景照样压，免得留方框
    box = (u > 0.015) & (u < 0.36) & (v > 0.025) & (v < 0.40)
    lg = box & ((L > 55) | ((r - b) > 30))
    from PIL import ImageFilter as _F
    lg = np.asarray(Image.fromarray((lg * 255).astype(np.uint8)).filter(_F.MaxFilter(7))) > 0
    m[lg & box] = 0
    orange = (r > 140) & (r > g * 1.25) & (g > b * 1.2)
    green = (g > 90) & (g > r * 1.3) & (g > b * 1.3)
    emis = (orange | green) & (L > 70)
    # 发光点周围一圈也少压一些（光晕留着）
    from PIL import ImageFilter
    em = Image.fromarray((emis * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6))
    halo = np.asarray(em).astype(float) / 255
    f = 1 - k * m * (1 - np.clip(halo * 1.5, 0, 1))
    f[emis] = 1
    o = im * f[..., None]
    # 暗处偏冷一点（和近景的暖拉开）
    cool = m * k * 0.25
    o[..., 0] *= 1 - cool * 0.5
    o[..., 2] *= 1 + cool * 0.3
    Image.fromarray(np.clip(o, 0, 255).astype(np.uint8)).save(out)
    print(out, '压暗强度', k)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.55)

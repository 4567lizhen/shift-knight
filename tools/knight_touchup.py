"""骑士帧自动补小毛病：缺的描边补一格深色、几格大的小洞补上（2026-11-26 Jacky：「这种小格缺几个像素的话，直接自动补就好了」）。

    python tools/knight_touchup.py <输入文件夹> <输出文件夹> [编号前缀 ...]

标准和 tools/sprite_qc.py 一样：
1. 缺描边：轮廓上（挨着透明格）亮度 ≥ LIGHT 的格子 = 这里缺深色描边 → 在它外面挨着的透明格（上下左右）涂一格描边色。
   描边画在外面，人物原来的像素一格不动。
2. 小洞：被人物围住、不通到画面边上的透明块，不超过 SMALL_HOLE 格 → 从洞边往里，每格涂成周围（八邻）最多的那个颜色。
   先补描边再补洞：补描边可能把一条窄缝两边合上，留下的小坑在这一步补掉。
大的封闭空当（手臂和身体之间之类，> SMALL_HOLE 格）不动：可能是设计，也可能是 AI 挖空了一大块，要另外看。
帧大小按图高认（68 或 80，横排一帧一格）。
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sprite_qc as Q   # noqa: E402

OUTLINE = (0x1e, 0x15, 0x17)   # 骑士图里 AI 画的描边色（tools/art/px_knight_skel.py 的 OUTLINE）


def lum(c):
    return Q.lum(tuple(int(v) for v in c))


def touch(f):
    """一帧（H×W×4 uint8）→ (补好的帧, 补的描边格数, 补的洞格数)"""
    f = f.copy()
    h, w = f.shape[:2]
    op = f[..., 3] >= Q.ALPHA
    add = np.zeros_like(op)
    for y, x in zip(*np.nonzero(op)):
        if lum(f[y, x, :3]) < Q.LIGHT:
            continue
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and not op[yy, xx]:
                add[yy, xx] = True
    f[add, :3] = OUTLINE
    f[add, 3] = 255
    n_line = int(add.sum())
    op = f[..., 3] >= Q.ALPHA
    # 小洞：从画面四边能走到的透明格是外面，剩下的透明块是洞
    outside = np.zeros_like(op)
    q = deque((y, x) for y in range(h) for x in range(w) if (y in (0, h - 1) or x in (0, w - 1)) and not op[y, x])
    for y, x in q:
        outside[y, x] = True
    while q:
        y, x = q.popleft()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and not op[yy, xx] and not outside[yy, xx]:
                outside[yy, xx] = True
                q.append((yy, xx))
    seen = np.zeros_like(op)
    n_hole = 0
    for y0, x0 in zip(*np.nonzero(~op & ~outside)):
        if seen[y0, x0]:
            continue
        reg, q = [], deque([(y0, x0)])
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            reg.append((y, x))
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and not op[yy, xx] and not outside[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    q.append((yy, xx))
        if len(reg) > Q.SMALL_HOLE:
            continue
        todo = set(reg)
        while todo:
            done = []
            for y, x in todo:
                nb = [tuple(f[y + dy, x + dx, :3]) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                      if (dy or dx) and 0 <= y + dy < h and 0 <= x + dx < w and f[y + dy, x + dx, 3] >= Q.ALPHA]
                if nb:
                    done.append((y, x, max(set(nb), key=nb.count)))
            for y, x, c in done:
                f[y, x, :3] = c
                f[y, x, 3] = 255
                todo.discard((y, x))
                n_hole += 1
            if not done:
                break
    return f, n_line, n_hole


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    pre = sys.argv[3:] or ['knight_px_']
    dst.mkdir(parents=True, exist_ok=True)
    tl = th = 0
    for p in sorted(src.glob('*.png')):
        if not any(p.name.startswith(x) for x in pre):
            continue
        a = np.asarray(Image.open(p).convert('RGBA'))
        c = a.shape[0]
        out = []
        for i in range(a.shape[1] // c):
            f, nl, nh = touch(a[:, i * c:(i + 1) * c])
            out.append(f)
            tl += nl
            th += nh
        Image.fromarray(np.concatenate(out, axis=1)).save(dst / p.name)
    print(f'补描边 {tl} 格，补小洞 {th} 格 → {dst}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

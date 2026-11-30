"""第二关开局浇铁水：铁水桶 + 圆池，真游戏里三个时刻 + 素材条。

    python tools/art/forge_ladle_sheet.py   → review/美术样张/锻造室/开局浇铁水_桶和圆池.png（+ 动图 开局浇铁水.gif）
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
A = ROOT / 'public' / 'assets' / 'art' / 'forge'
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUT = ROOT / 'review' / '美术样张' / '锻造室' / '开局浇铁水_桶和圆池.png'


def strip(path, n, z=2, bg=(70, 74, 90, 255)):
    im = Image.open(path).convert('RGBA')
    fw = im.width // n
    out = Image.new('RGBA', (n * (fw * z + 6) + 6, im.height * z + 12), bg)
    for i in range(n):
        out.alpha_composite(im.crop((i * fw, 0, i * fw + fw, im.height)).resize((fw * z, im.height * z), Image.NEAREST), (6 + i * (fw * z + 6), 6))
    return out.convert('RGB')


def main():
    S = SUM.Sheet()
    S.text('第二关开局：铁水桶浇进圆池', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「开局就浇……玩家出生在铁水罐的下方……看着铁水浇下来」「地图中间有一个圆形的铁水槽」 · 上面是真游戏截图（素材正式的，摆法临时的，代码没动）', SUM.F_S, SUM.DIM)
    S.gap(10)
    y = S.y
    w = 1280
    S.items.append(('t', SUM.PAD, y, '新池子（直径约 450，Jacky 定的布局）：桶在浇，四条渠接在网格上', SUM.F_L, SUM.GOLD))
    S.items.append(('i', SUM.PAD, y + 46, Image.open(SHOTS / 'forge_pool448_2.png').convert('RGB')))
    S.items.append(('t', SUM.PAD + w + 28, y, '新池子：镜头跟着骑士时', SUM.F_L, SUM.GOLD))
    S.items.append(('i', SUM.PAD + w + 28, y + 46, Image.open(SHOTS / 'forge_pool448_1.png').convert('RGB')))
    S.y = y + 46 + 720 + 10
    S.text('（截图里池子上面的箱子、桶是原来地图上的摆件，代码接的时候会清掉；骑士站在铁水里也只是摆拍）', SUM.F_S, SUM.DIM)
    y = S.y + 6
    w = 856
    for i, (lab, fn) in enumerate((('旧池子 1 开局：桶从上面降下来', 'forge_ladle_1.png'), ('旧池子 2 浇：铁水浇进池子、溅火星', 'forge_ladle_2.png'),
                                   ('旧池子 3 浇完：空桶回正，池子满了', 'forge_ladle_3.png'))):
        S.items.append(('t', SUM.PAD + i * (w + 10), y, lab, SUM.F_S, SUM.DIM))
        S.items.append(('i', SUM.PAD + i * (w + 10), y + 36, Image.open(SHOTS / fn).convert('RGB').resize((w, 482), Image.LANCZOS)))
    S.y = y + 36 + 482 + 16
    S.text('素材（不打光，放大 2 倍）', SUM.F_H, SUM.GOLD)
    for lab, fn, n in (('倾斜（9 帧，第 0 帧 = 满桶立着）', 'forge_ladle_tilt.png', 9), ('一直在浇（8 帧循环）', 'forge_ladle_pour.png', 8),
                       ('浇完回正、桶空了（8 帧）', 'forge_ladle_back.png', 8)):
        S.text(lab, SUM.F_S, SUM.INK, dy=2)
        st = strip(A / fn, n)
        if st.width > SUM.W - 2 * SUM.PAD:
            k = (SUM.W - 2 * SUM.PAD) / st.width
            st = st.resize((int(st.width * k), int(st.height * k)), Image.NEAREST)
        S.image(st, SUM.PAD)
    y = S.y
    S.text('落点溅火星（8 帧循环）', SUM.F_S, SUM.INK, dy=2)
    S.image(strip(A / 'forge_ladle_splash.png', 8, 3), SUM.PAD)
    y2 = S.y
    pool = Image.open(A / 'forge_pool.png').convert('RGBA')
    pb = Image.new('RGBA', pool.size, (70, 74, 90, 255))
    pb.alpha_composite(pool)
    S.items.append(('t', SUM.W - SUM.PAD - 400, y, '圆池（空的，铁水由代码画）', SUM.F_S, SUM.INK))
    S.items.append(('i', SUM.W - SUM.PAD - 400, y + 36, pb.resize((384, 384), Image.LANCZOS).convert('RGB')))
    for t in ('· 链子和一股往下流的细铁水（给水渠从平台边往下流用）也出了，都能竖着无缝接长。',
              '· 桶浇下去的铁水流从出铁嘴一直流到桶图最底下，落点正好在池子中间；桶挂得多高可以调，链子往上接到画面外。',
              '· 开局镜头要往上看一点：跟着骑士的话桶的上半截在画面外（截图 1）。',
              '· 池子按 Jacky 定的布局放大了：框外沿直径约 508 屏幕像素，铁水面直径 396（半径 198）；四个口子的槽底和渠格子的第 11–20 格对齐。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    S.y = max(S.y, y + 36 + 384 + 14)
    out = S.render()
    out.save(OUT, optimize=True)
    print('→', OUT.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

"""第二关圆池喷发（爆的那一下）给 Jacky 看的一张大图 + 一个动图。

    python tools/art/forge_erupt_sheet.py   → review/美术样张/锻造室/第二关_圆池喷发.png、第二关_圆池喷发.gif
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
OUTD = ROOT / 'review' / '美术样张' / '锻造室'
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'erupt'
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'erupt'
SPRITE = ROOT / 'public' / 'assets' / 'art' / 'forge' / 'forge_erupt.png'
CROP = (286, 70, 666, 480)                     # 截图里圆池那一块（380×410；第二版镜头池心在屏幕 (476, 380)）
CROP_V1 = (292, 70, 672, 480)                  # 第一版那几张镜头池心在 (482, 380)
POOL = (255, 214, 90)                          # 池满时池面的黄
WHAT = ('池心拱起、裂开', '表层撕开', '撕开的表层甩成一圈冠', '冠甩到最高', '冠塌下去，中间冲起来', '喷流往上冲',
        '喷流冲到顶', '最顶上先断开', '断成一串铁水滴', '铁水滴落回去、荡涟漪', '涟漪变淡', '只剩淡淡的涟漪')


def shot(i, sub='round'):
    return Image.open(SHOTS / sub / f'erupt_{i:02d}.png').convert('RGB').crop(CROP if sub == 'round' else CROP_V1)


def frames():
    sh = Image.open(SPRITE).convert('RGBA')
    return [sh.crop((i * 160, 0, i * 160 + 160, sh.height)) for i in range(sh.width // 160)]


def on_pool(f, z):
    bg = Image.new('RGBA', (f.width * z, f.height * z), POOL + (255,))
    bg.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST))
    return bg.convert('RGB')


def main():
    S = SUM.Sheet()
    S.text('第二关：圆池喷发「爆」的那一下（第二版：贴着池面的涟漪改成正圆）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「中间这个大泡是什么鬼？浪的顶上还有个圆形球体？这完全不符合物理学……去 Pixel Lab 上生成」', SUM.F_S, SUM.DIM)
    S.text('照真的熔岩冒大泡出的：表层拱起 → 撕开甩成一圈冠 → 冠塌下去时中间冲起一股喷流，越往上越细、断成一串铁水滴（柱顶没有球）→ 落回去荡成涟漪。', SUM.F_S, SUM.DIM, dy=2)
    S.text('憋（池子翻滚）和落（飞出画框的铁水滴、池边的大涟漪）锻造室用代码做', SUM.F_S, SUM.DIM, dy=2)
    S.gap(10)
    # —— 真游戏里 12 帧 ——
    S.text('真游戏里放一遍（池满时的亮黄池面；图是我在浏览器里临时摆上去的）', SUM.F_H, SUM.GOLD)
    w, h = CROP[2] - CROP[0], CROP[3] - CROP[1]
    gx = 16
    for row in range(2):
        y = S.y
        for k in range(6):
            i = row * 6 + k
            x = SUM.PAD + k * (w + gx)
            S.items.append(('i', x, y, shot(i)))
            S.items.append(('t', x, y + h + 6, f'{i + 1}  {WHAT[i]}', SUM.F_S, SUM.INK))
        S.y = y + h + 50
    S.gap(6)
    # —— 素材本身 ——
    S.text('素材本身（放大 2 倍，底色 = 池满时池面的黄）', SUM.F_H, SUM.GOLD)
    fs = frames()
    z = 2
    for row in range(2):
        y = S.y
        for k in range(6):
            i = row * 6 + k
            x = SUM.PAD + k * (160 * z + 80)
            S.items.append(('i', x, y, on_pool(fs[i], z)))
            S.items.append(('t', x, y + fs[i].height * z + 4, str(i + 1), SUM.F_S, SUM.INK))
        S.y = y + fs[0].height * z + 44
    S.gap(6)
    # —— 第一版 / 第二版 ——
    S.text('第一版（上）→ 第二版（下）：池面是正俯视的（圆池本身就是正圆），贴着池面的涟漪要正圆', SUM.F_H, SUM.GOLD)
    S.text('第一版照需求写的「压扁成 0.45」画了，和圆池、池面大涟漪对不上（锻造室指出）。第二版重出：第 0 帧 = 拱起叠在正圆涟漪上，模型一路保持正圆；', SUM.F_S, SUM.INK, dy=2)
    S.text('往上冲的冠、喷流、铁水滴还按约 45° 画。画布往下加高到 208（中心不变），放得下半径 50 多格的圈', SUM.F_S, SUM.INK, dy=2)
    pick = (0, 3, 6, 9, 10)
    cw, ch = 380, 360
    for r, (sub, lab) in enumerate((('bright', '第一版'), ('round', '第二版（用）'))):
        y = S.y
        S.items.append(('t', SUM.PAD, y + ch // 2 - 20, lab, SUM.F_L, SUM.GOLD if r else SUM.DIM))
        for k, i in enumerate(pick):
            off = 0 if sub == 'bright' else -6
            im = Image.open(SHOTS / sub / f'erupt_{i:02d}.png').convert('RGB').crop((300 + off, 100, 300 + off + cw, 100 + ch))
            S.items.append(('i', SUM.PAD + 230 + k * (cw + 12), y, im))
        S.y = y + ch + 12
    S.gap(10)
    # —— 没用的粗柱子 ——
    S.text('试过、没用的：粗铁水柱（同一张拱起、描述改成「一股粗的」，出了三段）', SUM.F_H, SUM.GOLD)
    S.text('柱子像一根实心的尖牙，往上断开时串成一串圆珠子——正是「柱顶顶着球」。用的是细喷流那段：断开的铁水滴长短不一、是水滴形', SUM.F_S, SUM.INK, dy=2)
    y = S.y
    for k, i in enumerate((5, 6, 7, 8)):
        f = Image.open(RAW / 'anim_thick_gen_swell_9972_9_9982_12' / f'{i:02d}.png').convert('RGBA')
        S.items.append(('i', SUM.PAD + k * (160 * z + 40), y, on_pool(f, z)))
    S.y = y + 176 * z + 20
    S.text('· 图：forge_px_erupt，每帧 160×208，12 帧、12 fps、不循环；锚点 = 喷发中心（第 150 行中间）。第 9–12 帧最外圈涟漪半径 55 / 55 / 62 / 56 格。PixelLab：第一版约 30 次，改正圆约 30 次', SUM.F_S, SUM.INK, dy=6)
    S.text('· 动图另附（第二关_圆池喷发.gif）', SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUTD / '第二关_圆池喷发.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)
    # —— 动图：平静 0.5 秒 → 12 帧 → 平静 ——
    plain = Image.open(SHOTS / 'round' / 'pool_plain.png').convert('RGB').crop(CROP)   # 和 12 帧同一个镜头
    seq = [plain] * 6 + [shot(i) for i in range(12)] + [plain] * 6
    p2 = OUTD / '第二关_圆池喷发.gif'
    seq[0].save(p2, save_all=True, append_images=seq[1:], duration=83, loop=0)
    print('→', p2.relative_to(ROOT), len(seq), '帧')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

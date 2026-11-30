"""第二关平台边铁水流进铁水湖：给 Jacky 看的一张大图 + 一个动图。

    python tools/art/forge_pour_sheet.py   → review/美术样张/锻造室/第二关_平台边铁水.png、第二关_平台边铁水.gif
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
OUTD = ROOT / 'review' / '美术样张' / '锻造室'
SH = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'edge_pour'
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'edge_pour'
BG = (36, 30, 40, 255)
# 每个地方：截图、镜头左上角（世界坐标）、锚点（世界坐标）、裁切（以锚点为准：左、上、右、下，屏幕像素）、标题
SPOTS = (
    ('new/s_{:02d}.png', (3548, 6870), (4100, 7400), (-150, -110, 150, 160), '南边：漫过边沿、顺着侧面淌进湖'),
    ('new2/e_{:02d}.png', (6718, 3840), (7600, 4100), (-140, -70, 160, 170), '东边：弯出去、在边外落进湖'),
    ('new/n_{:02d}.png', (3548, 620), (4100, 800), (-150, -150, 150, 110), '北边：卷一下翻过去、飘火星'),
)


def crop(i, k):
    fn, (sx, sy), (ax, ay), (l, t, r, b), _ = SPOTS[k]
    im = Image.open(SH / fn.format(i)).convert('RGB')
    x, y = ax - sx, ay - sy
    return im.crop((x + l, y + t, x + r, y + b))


def frames(eid):
    M = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    fw, fh = e['frameWidth'], e['frameHeight']
    return [im.crop((i * fw, 0, i * fw + fw, fh)) for i in range(im.width // fw)], e


def strip(fs, z, tile=1):
    fw, fh = fs[0].size
    out = Image.new('RGBA', (len(fs) * (fw * z + 8) + 8, fh * tile * z + 16), BG)
    for i, f in enumerate(fs):
        for t in range(tile):
            out.alpha_composite(f.resize((fw * z, fh * z), Image.NEAREST), (8 + i * (fw * z + 8), 8 + t * fh * z))
    return out.convert('RGB')


def main():
    S = SUM.Sheet()
    S.text('第二关：平台边的铁水流进铁水湖（逐帧，8 帧循环）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「在这些平台的边缘有这种不同角度的动画，并且这些铁水流到铁水湖当中的时候，也应该溅一点水花」', SUM.F_S, SUM.DIM)
    S.text('图是我在浏览器里临时摆上去的（渠里这时候还是空的；正式接进游戏时渠里有铁水流过来），代码没动', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    S.text('真游戏里（放大 2 倍）', SUM.F_H, SUM.GOLD)
    y = S.y
    x = SUM.PAD
    for k, sp in enumerate(SPOTS):
        im = crop(0, k)
        im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
        S.items.append(('t', x, y, sp[4], SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 40, im))
        x += im.width + 30
    S.y = y + 40 + 540 + 20
    S.text('西边就是东边左右翻过来', SUM.F_S, SUM.DIM, dy=2)
    S.gap(10)
    S.text('素材本身（放大 4 倍，8 帧）', SUM.F_H, SUM.GOLD)
    for eid, lab, tile in (('forge_px_pour_s', '南边：漫过边沿 + 侧面那一截（到侧面底为止）', 1),
                           ('forge_px_pour_splash', '落点水花（接在南边那张底下，或者接在下落那一节的底下）', 1),
                           ('forge_px_pour_side', '东边（西边翻）：整段，自带落点水花', 1),
                           ('forge_px_pour_n', '北边：翻过边沿那一卷 + 火星', 1),
                           ('forge_px_pour_fall', '往下落的一节：竖着能无缝接（这里每帧接了 3 节）', 3)):
        fs, e = frames(eid)
        S.text(f'{lab} —— {eid}，每帧 {e["frameWidth"]}×{e["frameHeight"]}', SUM.F_S, SUM.INK, dy=6)
        S.image(strip(fs, 4 if e['frameHeight'] < 60 else 3, tile), SUM.PAD)
    S.gap(10)
    S.text('怎么做的：真截图当底图 → PixelLab 只在那一条画铁水 → 抠出它画的格子 → 再出逐帧', SUM.F_H, SUM.GOLD)
    S.text('第一回照我画的块面草图出，南、东、北都像一截弯管子带法兰，不像流动的铁水，没用（右边小图）', SUM.F_S, SUM.INK, dy=2)
    y = S.y
    x = SUM.PAD
    for fn, lab in (('_ctx_s.png', '底图（截图缩回美术像素）'), ('inp_s_9998_0.png', 'PixelLab 在白框里画的'), ('clean_s_9998_0.png', '抠出来的铁水')):
        im = Image.open(RAW / fn).convert('RGBA')
        bg = Image.new('RGBA', im.size, BG)
        bg.alpha_composite(im)
        im = bg.convert('RGB').resize((im.width * 3, im.height * 3), Image.NEAREST)
        if fn.startswith('_ctx'):
            d = ImageDraw.Draw(im)
            for r in ((44, 30, 54, 74), (38, 74, 60, 112), (26, 112, 72, 127)):
                d.rectangle(tuple(v * 3 for v in r), outline=(255, 255, 255), width=2)
        S.items.append(('t', x, y, lab, SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 40, im))
        x += im.width + 30
    old = Image.open(RAW / 'gen_s_9991_16.png').convert('RGBA')
    bg = Image.new('RGBA', old.size, BG)
    bg.alpha_composite(old)
    S.items.append(('t', x, y, '没用的：照草图出的', SUM.F_S, SUM.DIM))
    S.items.append(('i', x, y + 40, bg.convert('RGB').resize((old.width * 4, old.height * 4), Image.NEAREST)))
    S.y = y + 40 + 128 * 3 + 20
    S.text('· 锚点、尺寸写在 manifest 和交接笔记里；锻造室接代码。PixelLab 这一轮约 150 次', SUM.F_S, SUM.INK, dy=6)
    S.text('· 动图另附（第二关_平台边铁水.gif）', SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUTD / '第二关_平台边铁水.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)
    # 动图：三个地方并排，8 帧循环转两圈
    seq = []
    for rep in range(3):
        for i in range(8):
            cs = [crop(i, k) for k in range(3)]
            fr = Image.new('RGB', (sum(c.width for c in cs) + 20, max(c.height for c in cs)), BG[:3])
            x = 0
            for c in cs:
                fr.paste(c, (x, 0))
                x += c.width + 10
            seq.append(fr.resize((fr.width * 2, fr.height * 2), Image.NEAREST))
    p2 = OUTD / '第二关_平台边铁水.gif'
    seq[0].save(p2, save_all=True, append_images=seq[1:], duration=83, loop=0)
    print('→', p2.relative_to(ROOT), len(seq), '帧')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

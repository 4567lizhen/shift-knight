"""MK II 二阶段动作进度图：爬行（已过质检）、冲刺（卡在细缝），把缝框出来放大给 Jacky 看，附两张动图。

    python tools/art/mk2_anim_sheet.py   → review/美术样张/锻造室/MKII_二阶段动作_细缝要你定.png + 爬行.gif + 冲刺.gif
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_mk2_redo as R  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'review' / '美术样张' / '锻造室'
BG = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'edge_pour' / 'new2' / 'e_00.png'
BX, BY = 10, 290                    # 平台左边一块干净的地板
CRAWL = R.OUT / 'final_crawl'
DASH = R.OUT / 'anim_dashpose_9761_4_dash_9782_loop_fixed'
F = 'C:/Windows/Fonts/msyhbd.ttc'


def font(n):
    return ImageFont.truetype(F, n)


def frames(d, n):
    return [Image.open(d / f'{i:02d}.png').convert('RGBA') for i in range(n)]


def on_floor(fr, k=2):
    """游戏里的大小（2 倍）摆在第二关平台地板上"""
    bg = Image.open(BG).convert('RGBA').crop((BX, BY, BX + 168 * k, BY + 168 * k))
    bg.alpha_composite(R._export_look(fr).resize((168 * k, 168 * k), Image.NEAREST))
    return bg


def main():
    crawl = frames(CRAWL, 8)
    dash = frames(DASH, 8)
    W, H = 2200, 1640
    s = Image.new('RGB', (W, H), (22, 22, 28))
    d = ImageDraw.Draw(s)
    d.text((30, 20), 'MK II 二阶段动作：冲刺卡在「细缝」上，要你定', fill=(245, 232, 200), font=font(52))
    d.text((30, 92), '底下的图都是游戏里的大小（2 倍），垫的是第二关平台地板；动图另附（MKII_二阶段_爬行.gif / MKII_二阶段_冲刺.gif，冲刺那张是带缝的现状）', fill=(180, 176, 168), font=font(26))

    # 第一行：爬行 4 帧
    y = 150
    d.text((30, y), '① 爬行：8 帧，质检全过（六条腿轮流迈一圈，最后一帧接回第一帧）', fill=(140, 230, 120), font=font(34))
    for i, k in enumerate((0, 2, 4, 6)):
        s.paste(on_floor(crawl[k]).convert('RGB'), (30 + i * 350, y + 56))
        d.text((36 + i * 350, y + 60), f'第 {k + 1} 帧', fill=(255, 255, 255), font=font(24))

    # 第二行：冲刺一帧，缝框出来 + 放大
    y = 560
    d.text((30, y), '② 冲刺：8 帧里 5 帧没过——腿和电缆交叉处夹着 1–3 格的透明缝，透出底下的地板', fill=(255, 140, 120), font=font(34))
    k = 5
    fr = dash[k]
    look = R._export_look(fr)
    _, marks = Q.check(look)
    holes = marks.get('hole', [])
    big = on_floor(fr, 2)
    bd = ImageDraw.Draw(big)
    for x, yy in holes:
        bd.rectangle((x * 2 - 5, yy * 2 - 5, x * 2 + 6, yy * 2 + 6), outline=(255, 40, 40), width=2)
    s.paste(big.convert('RGB'), (30, y + 56))
    d.text((36, y + 60), f'第 {k + 1} 帧（红框 = 缝）', fill=(255, 255, 255), font=font(24))
    # 放大：缝最多的那一块
    if holes:
        cx = sorted(x for x, _ in holes)[len(holes) // 2]
        cy = sorted(yy for _, yy in holes)[len(holes) // 2]
        x0, y0 = max(0, cx - 16), max(0, cy - 12)
        crop = Image.open(BG).convert('RGBA').crop((BX, BY, BX + 168 * 2, BY + 168 * 2)).resize((168, 168), Image.NEAREST)
        crop.alpha_composite(look)
        z = crop.crop((x0, y0, x0 + 32, y0 + 24)).resize((32 * 14, 24 * 14), Image.NEAREST)
        zd = ImageDraw.Draw(z)
        for x, yy in holes:
            if x0 <= x < x0 + 32 and y0 <= yy < y0 + 24:
                zd.rectangle(((x - x0) * 14, (yy - y0) * 14, (x - x0 + 1) * 14 - 1, (yy - y0 + 1) * 14 - 1), outline=(255, 40, 40), width=3)
        s.paste(z.convert('RGB'), (420, y + 56))
        d.rectangle((420, y + 56, 420 + 32 * 14, y + 56 + 24 * 14), outline=(255, 40, 40), width=3)
        d.text((426, y + 60), '放大 14 倍', fill=(255, 255, 255), font=font(24))
        bd2 = ImageDraw.Draw(s)
        bd2.rectangle((30 + x0 * 2, y + 56 + y0 * 2, 30 + (x0 + 32) * 2, y + 56 + (y0 + 24) * 2), outline=(255, 220, 60), width=2)
    # 冲刺另外三帧
    for i, kk in enumerate((0, 2, 6)):
        s.paste(on_floor(dash[kk]).convert('RGB'), (900 + i * 350, y + 56))
        d.text((906 + i * 350, y + 60), f'第 {kk + 1} 帧', fill=(255, 255, 255), font=font(24))

    # 第三段：原因和三个办法
    y = 990
    lines = [
        ('为什么：', (245, 232, 200)),
        ('· 这只怪腿细、电缆多，PixelLab 每重画一帧，交叉的地方几乎都会夹出 1–3 格的缝；质检规矩是「封闭小洞一格都不许有」。', (220, 216, 206)),
        ('· 整帧重出挑干净的：冲刺补了 7 帧花了约 48 次，只补上 2 帧（大约五次才碰上一次全干净）。只在缝周围局部重画：5 帧一起花 27 次，缝少了，没一帧清零。', (220, 216, 206)),
        ('· 爬行能过，是因为它动作小；冲刺和开火动作大，缝更多。三阶段炉心的定型图本身也有 1 格缝。', (220, 216, 206)),
        ('三个办法：', (245, 232, 200)),
        ('A. 腿和电缆之间夹出来的 1–3 格缝放行（像步行机走路那 3 帧火星一样），散点、断块、身子上的洞照查 → 剩下的再花约 30–50 次出完', (140, 230, 120)),
        ('B. 照规矩一帧帧重出到全过 → 估计还要 300 次以上，而且不保证能全补上', (220, 216, 206)),
        ('C. 改造型：腿画粗、电缆少几根，重出定型图再给你看 → 定型约 30 次，之后动作照常', (220, 216, 206)),
        ('次数：到这里花了约 250 次（之前估的整件事 100–130 次，超了）。余额约 3020。', (255, 200, 120)),
    ]
    for t, c in lines:
        d.text((30, y), t, fill=c, font=font(30 if t.endswith('：') else 26))
        y += 60 if t.endswith('：') else 50
    s.save(OUT / 'MKII_二阶段动作_细缝要你定.png')

    for name, fr in (('爬行', crawl), ('冲刺', dash)):
        g = [on_floor(f).convert('RGB') for f in fr]
        g[0].save(OUT / f'MKII_二阶段_{name}.gif', save_all=True, append_images=g[1:], duration=1000 // (14 if name == '爬行' else 18), loop=0)
    print('→', OUT / 'MKII_二阶段动作_细缝要你定.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

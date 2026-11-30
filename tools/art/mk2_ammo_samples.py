"""MK II 弹药和爆炸的样图（给 Jacky 看造型，点头再出全套）。读 raw/art/pixellab/production/mk2_ammo/ 里挑中的候选。

    python tools/art/mk2_ammo_samples.py   → review/美术样张/锻造室/MKII_弹药样图.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_scene_summary as SUM  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
RAW = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'mk2_ammo'
OUT = ROOT / 'review' / '美术样张' / '锻造室'
PICK = {'missile': 'missile_down2_9802/09.png', 'rocket': 'rocket_e_9801/00.png', 'bullet': 'bullet_9801/47.png', 'blast': 'blast_9801/03.png'}
MAN = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def frame(eid, i=0):
    e = MAN[eid]
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    w, h = e.get('frameWidth', sh.width), e.get('frameHeight', sh.height)
    im = sh.crop((i * w, 0, i * w + w, h))
    return im.crop(im.getbbox())


def pick(k):
    im = Image.open(RAW / PICK[k]).convert('RGBA')
    return im.crop(im.getbbox())


def deck(w, h):
    e = MAN['forge_px_deck']
    sh = Image.open(ASSETS / e['path']).convert('RGBA')
    fw, fh = e['frameWidth'], e['frameHeight']
    out = Image.new('RGBA', (w, h))
    k = 0
    for y in range(0, h, fh):
        for x in range(0, w + fw, fw):
            out.paste(sh.crop(((k % 6) * fw, 0, (k % 6 + 1) * fw, fh)), (x - (fw // 2 if (y // fh) % 2 else 0), y))
            k += 1
    return Image.alpha_composite(out, Image.new('RGBA', (w, h), (8, 10, 18, 90)))


def main():
    walker = frame('mk2_walker')
    knight = frame('knight_px_run_south_east')
    mis, roc, bul, bla = pick('missile'), pick('rocket'), pick('bullet'), pick('blast')
    W, H = 640, 250
    sc = deck(W, H)

    def put(im, cx, by):                     # cx = 中线，by = 脚底 / 底边
        sc.alpha_composite(im, (int(cx - im.width / 2), int(by - im.height)))
    put(walker, 95, 238)
    put(bla, 540, 225)
    put(knight, 330, 215)
    put(mis, 360, 120)
    put(mis, 430, 70)
    put(roc, 250, 85)
    for x, y in ((190, 150), (215, 160), (240, 170)):
        put(bul, x, y)
    S = SUM.Sheet()
    S.text('MK II 的弹药和爆炸：样图（颜色 = 铁水橙）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-30 · 只是挑出来的候选拼在一起看造型和大小，还没动起来、还没拆发光层。你点头我再出全套', SUM.F_S, SUM.DIM)
    S.gap(10)
    S.text('① 游戏里的大小（放大 2 倍 = 屏幕上的样子，第二关钢板地面压暗了一点）：左边是 MK II 步行机，中间是骑士', SUM.F_H, SUM.GOLD)
    S.text('从左到右：机枪子弹三发 → 天上一支火箭 → 骑士头上两支往下掉的导弹 → 右边一团导弹爆炸', SUM.F_S, SUM.DIM)
    S.image(sc.resize((W * 2, H * 2), Image.NEAREST))
    S.gap(6)
    S.text('② 放大看造型', SUM.F_H, SUM.GOLD)
    y0 = S.y
    x = SUM.PAD
    items = [(mis, 8, '导弹（往下掉）', '锈红铁管、黄铜箍、黑铁尖头朝下，尾翼和尾焰在上面'),
             (roc, 8, '火箭（朝东）', '粗短铁管、黄铜环、黑铁钝头、尾翼，尾巴喷火'),
             (bul, 12, '机枪子弹', '烧红的圆铁弹，不分方向'),
             (bla, 3, '导弹爆炸（最大那一下）', '往上翻的火球 + 黑煤烟 + 地上一圈尘土')]
    hmax = 0
    for im, z, name, desc in items:
        big = Image.new('RGBA', im.size, (200, 60, 200, 255))
        big.alpha_composite(im)
        big = big.resize((im.width * z, im.height * z), Image.NEAREST)
        S.items.append(('t', x, y0, name, SUM.F_L, SUM.INK))
        S.items.append(('i', x, y0 + 46, big))
        S.items.append(('t', x, y0 + 52 + big.height, desc, SUM.F_S, SUM.DIM))
        x += max(big.width, 560) + 40
        hmax = max(hmax, big.height)
    S.y = y0 + hmax + 110
    S.text('③ 说明', SUM.F_H, SUM.GOLD)
    for t in ('· 大小和清单不完全一样：导弹 12×31 格（清单 10×24），火箭 32×15 格（清单 16×8，大了一倍，上面① 里能看出比骑士的手臂还长），子弹 10×9 格（清单 9），爆炸 108×83 格（清单约 120 宽）。',
              '· 第一批导弹画成了胖胖的火药桶（占满 16 格宽，不像导弹），拿上面那支火箭当参考重出了一批细的，就是这张。往上飞的导弹全套时照同一个样子出（尖头朝上），不拿往下的翻过来。',
              '· 全套要做的：导弹上 / 下各 2–4 帧尾焰、火箭 8–16 个方向 + 尾焰、尾烟一朵朵散、导弹爆炸 8–10 帧、火箭爆炸小一号；发光的火另出发光层。',
              '· 这几张样图用了约 200 次（比我先报的约 50 次超了很多：长条画布一批 64 张比方图贵）。余额约 2307。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / 'MKII_弹药样图.png'
    im.save(p, optimize=True)
    print('→', p.relative_to(ROOT), im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

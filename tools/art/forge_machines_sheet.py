"""第二关定稿第 3–6 项：蒸汽陷阱、制造仓、铁人、漂尸 —— 给 Jacky 看的一张大图 + 一个动图。

    python tools/art/forge_machines_sheet.py   → review/美术样张/锻造室/第二关_机关铁人漂尸.png、第二关_机关铁人_动图.gif
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import px_scene_summary as SUM   # noqa: E402

ROOT = SUM.ROOT
ASSETS = ROOT / 'public' / 'assets'
SHOTS = ROOT / 'raw' / 'art' / 'scene' / 'shots'
OUTD = ROOT / 'review' / '美术样张' / '锻造室'
BG = (70, 74, 90, 255)
MAGENTA = (255, 61, 170)


def man():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def frames(M, eid, glow=True):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    fw, fh = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
    g = None
    if glow and eid + '_glow' in M:
        g = Image.open(ASSETS / M[eid + '_glow']['path']).convert('RGBA')
    out = []
    for i in range(im.width // fw):
        f = im.crop((i * fw, 0, i * fw + fw, fh))
        if g:
            f.alpha_composite(g.crop((i * fw, 0, i * fw + fw, fh)))
        out.append(f)
    return out


def strip(fs, z=2, bg=BG, under=None):
    fw, fh = fs[0].size
    out = Image.new('RGBA', (len(fs) * (fw * z + 6) + 6, fh * z + 12), bg)
    for i, f in enumerate(fs):
        c = Image.new('RGBA', f.size, (0, 0, 0, 0))
        if under:
            c = under(f.size)
        c.alpha_composite(f)
        out.alpha_composite(c.resize((fw * z, fh * z), Image.NEAREST), (6 + i * (fw * z + 6), 6))
    return out.convert('RGB')


def molten(size):
    mol = Image.open(ASSETS / 'art' / 'forge' / 'forge_molten.png').convert('RGBA')
    w, h = size
    c = Image.new('RGBA', size)
    for y in range(0, h, mol.height):
        for x in range(0, w, mol.width):
            c.alpha_composite(mol.crop((0, 0, min(mol.width, w - x), min(mol.height, h - y))), (x, y))
    return c


def shot_with_box(path, boxes, w):
    """截图缩到宽 w，在原图上框出要看的东西（洋红框）；返回 (缩好的图, [(放大图, 标签)])"""
    im = Image.open(path).convert('RGB')
    k = w / im.width
    small = im.resize((w, int(im.height * k)), Image.LANCZOS)
    d = ImageDraw.Draw(small)
    zooms = []
    for (x0, y0, x1, y1), lab in boxes:
        d.rectangle((x0 * k, y0 * k, x1 * k, y1 * k), outline=MAGENTA, width=4)
        zz = 3 if (x1 - x0) < 200 else 1
        zooms.append((im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * zz, (y1 - y0) * zz), Image.NEAREST), lab))
    return small, zooms


def main():
    M = man()
    S = SUM.Sheet()
    S.text('第二关：蒸汽陷阱、制造仓、铁人、漂尸', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 照「第二关完整说明」定稿第 3–6 项（Jacky 逐条「可以」过） · 上排是真游戏截图：素材正式的，摆法是我临时摆的，代码没动；'
           '圆池和机关井口还没接进代码，所以截图里没有', SUM.F_S, SUM.DIM)
    S.gap(10)
    # —— 两张截图 + 放大 ——
    w = 1280
    a, za = shot_with_box(SHOTS / 'forge_machines_1.png', [((800, 340, 900, 450), '铁人（刚从制造仓出来）'), ((480, 480, 600, 590), '铁人（双拳砸地）')], w)
    b, zb = shot_with_box(SHOTS / 'forge_floats_1.png', [((0, 250, 440, 700), '铁水海里的漂尸')], w)
    y = S.y
    S.items.append(('t', SUM.PAD, y, '1 中厅：陷阱蓄压、制造仓开门、两个铁人', SUM.F_L, SUM.GOLD))
    S.items.append(('i', SUM.PAD, y + 46, a))
    S.items.append(('t', SUM.PAD + w + 28, y, '2 平台边外：铁水海上的七种漂尸', SUM.F_L, SUM.GOLD))
    S.items.append(('i', SUM.PAD + w + 28, y + 46, b))
    S.y = y + 46 + a.height + 12
    y = S.y
    x = SUM.PAD
    hmax = 0
    for im, lab in za + zb[:1]:
        S.items.append(('t', x, y, '放大：' + lab, SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 36, im))
        x += max(im.width, (len(lab) + 3) * 28) + 40
        hmax = max(hmax, im.height)
    S.y = y + 36 + hmax + 16

    # —— 蒸汽陷阱 ——
    S.text('一、蒸汽陷阱（74×63，同画布同锚点）', SUM.F_H, SUM.GOLD)
    for lab, eid in (('站着 / 打坏', None), ('蓄压（预警时一直播）', 'forge_px_trap_charge'), ('喷（浓雾由代码从喷嘴放）', 'forge_px_trap_spray')):
        if eid is None:
            fs = frames(M, 'forge_px_trap') + frames(M, 'forge_px_trap_broken')
        else:
            fs = frames(M, eid)
        S.text(lab, SUM.F_S, SUM.INK, dy=2)
        S.image(strip(fs, 3), SUM.PAD)
    # —— 制造仓 ——
    S.text('二、制造仓（64×103）', SUM.F_H, SUM.GOLD)
    for lab, ids in (('站着 → 挨打三档裂纹', ['enemy_forge_fab', 'enemy_forge_fab_crack1', 'enemy_forge_fab_crack2', 'enemy_forge_fab_crack3']),
                     ('工作（循环）', ['enemy_forge_fab_work']), ('开门放铁人', ['enemy_forge_fab_open']), ('打爆', ['enemy_forge_fab_burst'])):
        fs = [f for i in ids for f in frames(M, i)]
        S.text(lab, SUM.F_S, SUM.INK, dy=2)
        st = strip(fs, 3)
        if st.width > SUM.W - 2 * SUM.PAD:
            k = (SUM.W - 2 * SUM.PAD) / st.width
            st = st.resize((int(st.width * k), int(st.height * k)), Image.NEAREST)
        S.image(st, SUM.PAD)
    # —— 铁人 ——
    S.text('三、铁人（新怪，每帧 60×60，放大 3 倍；左边是骑士同比例）', SUM.F_H, SUM.GOLD)
    kn = frames(M, 'knight_px_glide_east', glow=False)[0]
    for lab, eid in (('走（循环）', 'enemy_iron_man'), ('出拳（第 5–6 帧打出去）', 'enemy_iron_man_punch'),
                     ('双拳砸地（第 5 帧砸到地：铁水溅一圈、小火坑由代码做）', 'enemy_iron_man_slam'), ('倒下：碎成冷铁块', 'enemy_iron_man_death')):
        fs = frames(M, eid)
        if eid == 'enemy_iron_man':
            c = Image.new('RGBA', fs[0].size, (0, 0, 0, 0))
            c.alpha_composite(kn, ((c.width - kn.width) // 2, int(c.height * 0.9) - kn.height))
            fs = [c] + fs
        S.text(lab, SUM.F_S, SUM.INK, dy=2)
        st = strip(fs, 3)
        if st.width > SUM.W - 2 * SUM.PAD:
            k = (SUM.W - 2 * SUM.PAD) / st.width
            st = st.resize((int(st.width * k), int(st.height * k)), Image.NEAREST)
        S.image(st, SUM.PAD)
    # —— 漂尸 ——
    S.text('四、漂尸（七种，每种两帧慢慢上下浮，铺在铁水上看）', SUM.F_H, SUM.GOLD)
    fs = []
    names = (('iron_half', '半成品铁人'), ('iron_fist', '铁人断拳'), ('welder', '焊工'), ('roller', '滚轮'), ('ramcart', '翻倒的冲撞车'),
             ('mk2_leg', 'MK II 断腿'), ('mk2_plate', 'MK II 护甲片'))
    row = []
    for k, n in names:
        f = frames(M, f'forge_px_float_{k}')
        cw, ch = 80, 76
        pair = Image.new('RGBA', (cw * 2 * 2 + 18, ch * 2 + 40), (30, 30, 36, 255))
        for i, fr in enumerate(f[:2]):
            c = molten((cw, ch))
            c.alpha_composite(fr, ((cw - fr.width) // 2, (ch - fr.height) // 2))
            pair.alpha_composite(c.resize((cw * 2, ch * 2), Image.NEAREST), (6 + i * (cw * 2 + 6), 34))
        ImageDraw.Draw(pair).text((6, 4), n, fill=(255, 225, 150), font=SUM.F_S)
        row.append(pair.convert('RGB'))
    x, y = SUM.PAD, S.y
    for p in row:
        if x + p.width > SUM.W - SUM.PAD:
            x, y = SUM.PAD, y + p.height + 10
        S.items.append(('i', x, y, p))
        x += p.width + 14
    S.y = y + row[0].height + 16
    # —— 说明 ——
    S.text('五、要你看的', SUM.F_H, SUM.GOLD)
    for t in ('· 铁人和骑士一样高、宽一倍（PixelLab 出图不管画布多大都是这个个子）。要更大一圈可以原生放大重画（约 1 次 + 重出动作）。',
              '· 铁人走路中间几帧身子会侧过去一点再转回来（试了 4 次、两种接口都这样），俯角没丢。动图里看。',
              '· 制造仓比骑士高一倍，但偏瘦（铁人从门里出来会比门洞宽一点，出来那一下用闪光 / 烟遮）。',
              '· 颜色：喷气有一版汽偏青、铁人倒下的裂缝是刺眼的纯红，都锁回了本体自己的颜色（青是能量球色，红 / 橙 / 白是骑士热量色）。',
              '· 制造仓工作、开门、打爆用的是橙光和火（Jacky 定的「门缝橙光、冒火星」「炸开、铁水流出来」）。'):
        S.text(t, SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUTD / '第二关_机关铁人漂尸.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)
    gif(M)


def gif(M):
    """三格并排循环：陷阱（站 → 蓄压 → 喷）、制造仓（工作 → 开门 → 打爆）、铁人（走 ×2 → 出拳 → 走 → 砸地 → 倒下）。放大 3 倍。"""
    def seq(parts):
        out = []
        for eid, reps, hold_last in parts:
            fs = frames(M, eid)
            for _ in range(reps):
                out += fs
            out += [fs[-1]] * hold_last
        return out
    A = seq([('forge_px_trap', 6, 0), ('forge_px_trap_charge', 2, 0), ('forge_px_trap_spray', 1, 6)])
    B = seq([('enemy_forge_fab_work', 2, 0), ('enemy_forge_fab_open', 1, 6), ('enemy_forge_fab_crack3', 6, 0), ('enemy_forge_fab_burst', 1, 8)])
    C = seq([('enemy_iron_man', 2, 0), ('enemy_iron_man_punch', 1, 0), ('enemy_iron_man', 1, 0), ('enemy_iron_man_slam', 1, 4),
             ('enemy_iron_man_death', 1, 8)])
    n = max(len(A), len(B), len(C))
    z = 3
    cells = [(A, 'forge_px_trap'), (B, 'enemy_forge_fab'), (C, 'enemy_iron_man')]
    W = sum(fs[0].width * z + 20 for fs, _ in cells) + 20
    H = max(fs[0].height for fs, _ in cells) * z + 20
    out = []
    for i in range(n):
        fr = Image.new('RGB', (W, H), BG[:3])
        x = 20
        for fs, _ in cells:
            f = fs[min(i, len(fs) - 1)] if i < len(fs) else fs[-1]
            fr.paste(f.resize((f.width * z, f.height * z), Image.NEAREST), (x, H - 10 - f.height * z), f.resize((f.width * z, f.height * z), Image.NEAREST))
            x += fs[0].width * z + 20
        out.append(fr)
    p = OUTD / '第二关_机关铁人_动图.gif'
    out[0].save(p, save_all=True, append_images=out[1:], duration=100, loop=0, optimize=False)
    print('→', p.relative_to(ROOT), len(out), '帧')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

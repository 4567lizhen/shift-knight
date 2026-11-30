"""itch 封面第三版（2026-11-29 Jacky：「不要现在的构图了，把我们现在的换挡ui做成封面图，黑底，剑身缠绕火焰，像素美术」）。

主体 = 游戏里的换挡界面（hud_px_gauge 各层原样拼成 5 档：齿轮烧红、热量灯全亮、数字 5、剑脊 5 颗宝石全亮、外框烧红），
放在黑底 157×125 正中（放大 4 倍交 628×500，itch 列表正好缩一半）；剑身的火焰用 PixelLab inpaint-v3 在剑身那一片局部重绘。
先只做主体，游戏名等 Jacky 看了主体再定。

    python tools/art/px_cover3.py base                  → raw/art/cover/px3/_base.png（不花次数）
    python tools/art/px_cover3.py fire [种子] [掩码]     → raw/art/cover/px3/fire_<掩码>_<种子>_0.png
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'cover' / 'px3'
W, H = 157, 125
AT = (18, 30)          # 换挡表左上角在画布上的位置


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def base():
    g = Image.open(OUT / '_gauge5.png').convert('RGBA')
    c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    c.alpha_composite(g, AT)
    c.save(OUT / '_base.png')
    c.resize((W * 4, H * 4), Image.NEAREST).save(OUT / '_base_x4.png')
    print('→', (OUT / '_base.png').relative_to(ROOT), g.size)
    return c


MASKS = {
    # 剑身（宝石那段）上下各留一截给火苗；剑身本身也在掩码里（火要缠到剑前面）
    'wrap': lambda: (AT[0] + 72, AT[1] + 14, W - 1, AT[1] + 58),
}


def fire(seed='9861', mask='wrap'):
    import px_mach_rig as R
    c = Image.open(OUT / '_base.png').convert('RGBA') if (OUT / '_base.png').exists() else base()
    x0, y0, x1, y1 = MASKS[mask]()
    m = np.zeros((H, W), np.uint8)
    m[y0:y1 + 1, x0:x1 + 1] = 255
    mk = Image.fromarray(m).convert('RGB')
    mk.save(OUT / f'_mask_{mask}.png')
    body = {'description': ('pixel art: the ornate steampunk sword blade is wrapped in roaring flames: bright orange and yellow fire with a white-hot '
                            'core spirals around the blade from the hilt to the tip, tongues of flame licking upward and trailing behind, a few '
                            'embers; the blade with its five glowing gems stays visible through the fire; pure black background'),
            'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
            'inpainting_image': {'image': b64(c), 'size': {'width': W, 'height': H}},
            'mask_image': {'image': b64(mk), 'size': {'width': W, 'height': H}}}
    before = P.generations_left()
    r = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'seed': int(seed), 'mask': mask}, {'images': len(imgs)}, 'itch 封面换挡表剑身缠火')
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(OUT / f'fire_{mask}_{seed}_{i}.png')
    print('火焰', mask, seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)



def review():
    sys.path.insert(0, str(Path(__file__).parent))
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('itch 封面：换挡界面 + 剑身缠火（黑底，像素画，628×500）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「把我们现在的换挡ui做成封面图，黑底，剑身缠绕火焰，像素美术」→ 主体是游戏里的换挡界面原图拼成 5 档（齿轮烧红、热量灯全亮、数字 5、剑脊 5 颗宝石全亮、外框烧红）', SUM.F_S, SUM.DIM)
    S.text('剑身的火焰：PixelLab 只在剑身那一片局部重绘，表盘一格没动。还没放游戏名（上面留着黑的空地方），主体定了再定字', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    picks = [('_base', '原样（没加火）'), ('fire_wrap_9861_0', 'F1 火舌往上窜、裹住剑尖'), ('fire_wrap_9862_0', 'F2 火沿剑身打旋、剑尖露出')]
    y = S.y
    for k, (name, lab) in enumerate(picks):
        im = Image.open(OUT / f'{name}.png').convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
        if name != '_base':
            im.save(OUTD / f'封面_换挡_{lab.split()[0]}_628x500.png')
        x = SUM.PAD + k * (628 + 40)
        S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD if k else SUM.DIM))
        S.items.append(('i', x, y + 56, im))
        S.items.append(('t', x, y + 56 + 500 + 10, 'itch 列表大小：', SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 56 + 500 + 48, im.resize((315, 250), Image.LANCZOS)))
    S.y = y + 56 + 500 + 48 + 250 + 20
    out = S.render()
    p = OUTD / '封面_换挡界面_剑身缠火.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)



# ───────────────────────── 第二步（2026-11-29 Jacky：「数字去掉，剑身加长，想办法把游戏名融入进去」） ─────────────────────────
# 数字去掉；表往左挪，剑身往右续长（inpaint-v3 往右画出更长的剑身，不拉伸原图）；剑脊原来那排宝石的位置刻 SHIFT KNIGHT（m5x7，
# 7 格高 PixelLab 写不出），字像宝石一样从琥珀烧到橙红；最后火缠在剑身上下，掩码不含字，字原样保住
AT2 = (3, 30)
TIP = 153                       # 续长后的剑尖大概到这一列


def gauge_nodigit():
    import json as _j
    M = {a['id']: a for a in _j.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}

    def fr(k, i=0):
        e = M[k]
        im = Image.open(ASSETS / e['path']).convert('RGBA')
        fw, fh = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
        return im.crop((i * fw, 0, i * fw + fw, fh))
    g = M['hud_px_gauge']
    c = Image.new('RGBA', (160, 90), (0, 0, 0, 0))
    ox, oy = 4, 14
    c.alpha_composite(fr('hud_px_gauge_cog_hot', 0), (ox + g['cog'][0], oy + g['cog'][1]))
    c.alpha_composite(fr('hud_px_gauge'), (ox, oy))
    c.alpha_composite(fr('hud_px_gauge_blade', 0), (ox + g['blade'][0], oy + g['blade'][1]))
    c.alpha_composite(fr('hud_px_gauge_arc', 16), (ox + g['arc'][0], oy + g['arc'][1]))
    c.alpha_composite(fr('hud_px_gauge_glow', 0), (ox, oy))
    return c.crop(c.getbbox())


def extend(seed='9871'):
    import px_mach_rig as R
    g = gauge_nodigit()
    c = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    c.alpha_composite(g, AT2)
    c.save(OUT / '_nodigit.png')
    # 掩码：原剑尖往前 8 格起，到 TIP+3，剑身上下各多 3 格
    x0 = AT2[0] + g.width - 8
    y0, y1 = AT2[1] + 31 - 3, AT2[1] + 45 + 3
    m = np.zeros((H, W), np.uint8)
    m[y0:y1 + 1, x0:min(W, TIP + 4)] = 255
    mk = Image.fromarray(m).convert('RGB')
    mk.save(OUT / '_mask_extend.png')
    body = {'description': ('pixel art: the ornate brass-trimmed steampunk sword blade continues much longer to the right in a straight line, the '
                            'same width and the same dark steel with a brass edge and a center groove, ending in a sharp pointed tip near the right '
                            'edge; pure black background'),
            'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
            'inpainting_image': {'image': b64(c), 'size': {'width': W, 'height': H}},
            'mask_image': {'image': b64(mk), 'size': {'width': W, 'height': H}}}
    before = P.generations_left()
    r = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'itch 封面剑身续长')
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(OUT / f'long_{seed}_{i}.png')
    print('续长', seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)



LONG = 'long_9871_0'            # 续长那两版里这版最像剑（另一版剑尖张开像箭头）
# 剑身直段只有约 50 格（第 86–136 列），「SHIFT KNIGHT」一行要 72 格放不下；表盘中间去掉数字后空出约 30 格：
# SHIFT 刻在表盘中间（原来显示档位数字的地方，SHIFT 就是换挡），KNIGHT 刻在剑脊上（KNIGHT 是这把剑）
WORDS = (('SHIFT', 52, 64), ('KNIGHT', 111, 65))      # (字, 中心列, 顶行)
GLOW = ['#ffe08a', '#ffd27a', '#ffc060', '#ffae48', '#ff9a36', '#f88a2a', '#f07a24', '#ea6a20', '#e45a1c', '#de4c18', '#d84016']


def engrave():
    from PIL import ImageDraw, ImageFont
    c = Image.open(OUT / f'{LONG}.png').convert('RGBA')
    f = ImageFont.truetype(str(ASSETS / 'fonts' / 'm5x7.ttf'), 16)
    letters = np.zeros((H, W), bool)
    col = np.zeros((H, W, 3), np.uint8)
    k = 0
    for word, cx, top in WORDS:
        bb = f.getbbox(word)
        x = cx - (bb[2] - bb[0]) // 2
        for ch in word:
            im = Image.new('L', (W, H), 0)
            ImageDraw.Draw(im).text((x, top - bb[1]), ch, font=f, fill=255)
            m = np.asarray(im) >= 128
            letters |= m
            col[m] = [int(GLOW[k][i:i + 2], 16) for i in (1, 3, 5)]
            k += 1
            x += f.getbbox(ch)[2] + 1 if ch != 'I' else f.getbbox(ch)[2] + 1
    edge = np.zeros_like(letters)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
        edge |= np.roll(np.roll(letters, dy, 0), dx, 1)
    edge &= ~letters
    a = np.asarray(c).copy()
    a[edge] = (34, 16, 10, 255)
    a[letters, :3] = col[letters]
    a[letters, 3] = 255
    Image.fromarray(a).save(OUT / '_engraved.png')
    np.save(OUT / '_letters.npy', letters | edge)
    Image.fromarray(a).resize((W * 4, H * 4), Image.NEAREST).save(OUT / '_engraved_x4.png')
    print('→ _engraved.png')



def fire2(seed='9881'):
    import px_mach_rig as R
    c = Image.open(OUT / '_engraved.png').convert('RGBA')
    keep = np.load(OUT / '_letters.npy')
    halo = keep.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        halo |= np.roll(np.roll(keep, dy, 0), dx, 1)
    m = np.zeros((H, W), bool)
    m[50:88, 82:W] = True                      # 剑身（表盘右边那截）上下各留一大截给火苗
    m &= ~halo
    mk = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    mk.save(OUT / '_mask_fire2.png')
    body = {'description': ('pixel art: the long ornate steampunk sword blade is wrapped in roaring flames: bright orange and yellow fire with a '
                            'white-hot core spirals around the blade from the hilt to the tip, tongues of flame licking upward and trailing behind, '
                            'a few embers; the glowing engraved letters on the blade stay clearly visible; pure black background'),
            'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
            'inpainting_image': {'image': b64(c), 'size': {'width': W, 'height': H}},
            'mask_image': {'image': b64(mk), 'size': {'width': W, 'height': H}}}
    before = P.generations_left()
    r = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'itch 封面长剑缠火（字不动）')
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        o = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')).copy()
        o[halo] = np.asarray(c)[halo]                                     # 字和字边原样贴回
        Image.fromarray(o).save(OUT / f'fire2_{seed}_{i}.png')
    print('缠火', seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)



def review2():
    sys.path.insert(0, str(Path(__file__).parent))
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('itch 封面：换挡界面 + 长剑缠火 + 游戏名（628×500）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「数字去掉，剑身加长，想办法把游戏名融入进去」→ 数字去掉；剑身由 PixelLab 往右续长（不拉伸原图）；剑身直段只有约 50 格，「SHIFT KNIGHT」一行放不下，所以分两处：', SUM.F_S, SUM.DIM)
    S.text('SHIFT 刻在表盘中间（原来显示档位数字的地方，SHIFT 就是换挡），KNIGHT 刻在剑脊上（KNIGHT 是这把剑）；字像档位宝石一样从琥珀烧到橙红（游戏界面的 m5x7 像素字体）。火只重绘剑身一圈，字一格没动', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    picks = [('fire2_9881_0', 'K1 火往上窜'), ('fire2_9882_0', 'K2 火贴着剑身一圈'), ('fire2_9883_0', 'K3 大火甩开')]
    y = S.y
    for k, (name, lab) in enumerate(picks):
        im = Image.open(OUT / f'{name}.png').convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
        im.save(OUTD / f'封面_换挡_{lab.split()[0]}_628x500.png')
        x = SUM.PAD + k * (628 + 40)
        S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
        S.items.append(('i', x, y + 56, im))
        S.items.append(('t', x, y + 56 + 500 + 10, 'itch 列表大小：', SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 56 + 500 + 48, im.resize((315, 250), Image.LANCZOS)))
    S.y = y + 56 + 500 + 48 + 250 + 20
    out = S.render()
    p = OUTD / '封面_换挡界面_长剑缠火_带名字.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'base': base, 'fire': fire, 'review': review, 'extend': extend, 'engrave': engrave, 'fire2': fire2, 'review2': review2}[cmd](*args)

"""itch 封面重新设计（2026-11-29 Jacky 选构图「B」锅炉铭牌）。

来龙去脉：Codex 两轮（手绘、墨线平涂）「AI 味太浓」→ 像素画 P6（px_cover.py）→ 游戏名几版都不行 →「把文字融入画面，增加叙事性」→
铁招牌 →「做一个像素的封面」→ 三个意思里选「3」整张从头重新设计 → 三张构图小稿里选「B」：
骑士背影大特写占右大半，游戏名铸在他背后锅炉的铭牌上、被炉火映亮（这台锅炉就是他的力量）；左边铁水海上五个小敌人冲过来。

尺寸：原生 157×125，放大 4 倍交 628×500——itch 列表按 315×250 显示时正好缩一半，像素是方的。

    python tools/art/px_cover2.py comp            → raw/art/cover/px2/_comp.png（构图参考，不花次数）
    python tools/art/px_cover2.py gen [种子]      → raw/art/cover/px2/gen_<种子>_<i>.png（一次 4 张）
    python tools/art/px_cover2.py sheet
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'cover' / 'px2'
W, H = 157, 125
INK = (0, 0, 0, 255)


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def frame(eid):
    M = {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    f = im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))
    return f.crop(f.getbbox())


def plate_text(d_img, box, size=10):
    """铭牌上的字：Cambria 粗体两行，亮钢色 + 1 格黑边 + 底下 1 格厚度（只当草图）"""
    x0, y0, x1, y1 = box
    f = ImageFont.truetype('C:/Windows/Fonts/cambriab.ttf', size)
    txt = Image.new('RGBA', d_img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    lh = (y1 - y0) // 2
    for t, k in (('SHIFT', 0), ('KNIGHT', 1)):
        bb = f.getbbox(t)
        td.text(((x0 + x1 - bb[2]) // 2, y0 + k * lh + (lh - bb[3]) // 2 - 1), t, font=f, fill=(230, 222, 206, 255))
    a = np.asarray(txt)
    m = a[..., 3] >= 128
    o = np.zeros(m.shape, bool)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (2, 0), (1, 1)):
        o |= np.roll(np.roll(m, dy, 0), dx, 1)
    c = np.asarray(d_img).copy()
    c[o & ~m] = INK
    c[m] = (230, 222, 206, 255)
    return Image.fromarray(c)


def comp():
    OUT.mkdir(parents=True, exist_ok=True)
    c = Image.new('RGBA', (W, H), (22, 18, 24, 255))
    d = ImageDraw.Draw(c)
    # 远处：铁水海一条（左半），底下暗铁平台
    d.rectangle((0, 52, W, 60), fill=(214, 74, 24, 255))
    d.rectangle((0, 50, W, 51), fill=(255, 150, 60, 255))
    d.rectangle((0, 61, W, H), fill=(44, 38, 40, 255))
    # 五个敌人：缩小，左半边平台上往右冲（只是参考）
    for eid, x, yb, k in (('enemy_steel_bat', 34, 40, 0.5), ('enemy_mortar_beetle', 26, 70, 0.5), ('enemy_goblin_wild_armed', 2, 78, 0.55),
                          ('enemy_rivet_goblin', 44, 80, 0.55), ('enemy_iron_boar', 12, 92, 0.6)):
        f = frame(eid)
        f = f.resize((max(1, round(f.width * k)), max(1, round(f.height * k))), Image.NEAREST)
        c.alpha_composite(f, (x, yb - f.height))
    # 骑士背影：往上滑那帧放大约 2.6 倍，占右大半
    kn = frame('knight_px_glide_north')
    s = 2.6
    kn = kn.resize((round(kn.width * s), round(kn.height * s)), Image.NEAREST)
    kx, ky = W - kn.width - 4, H - kn.height + 2
    # 火箭靴的火（示意）
    for fx in (kx + 18, kx + kn.width - 26):
        d.polygon([(fx, H - 16), (fx + 10, H - 16), (fx + 5, H)], fill=(255, 176, 64, 255))
    c.alpha_composite(kn, (kx, ky))
    d = ImageDraw.Draw(c)
    # 左手的剑：从骑士左侧往左下伸向敌人
    d.line((kx + 10, ky + 76, kx - 30, ky + 108), fill=INK, width=5)
    d.line((kx + 10, ky + 76, kx - 30, ky + 108), fill=(206, 198, 186, 255), width=3)
    # 大锅炉（画大一号盖住背包）+ 两根烟囱 + 铭牌 + 炉窗
    # 锅炉从头发下面（肩膀那一截）开始，两边露出肩甲，头发和面具带露在上面
    bx0, by0 = kx + kn.width // 2 - 25, ky + 34
    bx1, by1 = bx0 + 50, by0 + 48
    for cx in (bx0 + 6, bx1 - 6):                                           # 两根烟囱在锅炉顶两角、头的两边
        d.rectangle((cx - 4, by0 - 12, cx + 4, by0 + 2), fill=INK)
        d.rectangle((cx - 3, by0 - 11, cx + 3, by0 + 1), fill=(96, 92, 92, 255))
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=8, fill=INK)
    d.rounded_rectangle((bx0 + 1, by0 + 1, bx1 - 1, by1 - 1), radius=7, fill=(124, 74, 42, 255))
    for rx in range(bx0 + 5, bx1 - 3, 8):
        d.point((rx, by0 + 3), fill=(220, 170, 90, 255))
        d.point((rx, by1 - 3), fill=(220, 170, 90, 255))
    px0, py0, px1, py1 = bx0 + 3, by0 + 6, bx1 - 3, by0 + 28
    d.rectangle((px0, py0, px1, py1), fill=INK)
    d.rectangle((px0 + 1, py0 + 1, px1 - 1, py1 - 1), fill=(176, 128, 52, 255))
    d.rectangle((px0 + 2, py0 + 2, px1 - 2, py1 - 2), fill=(58, 50, 52, 255))
    c = plate_text(c, (px0 + 2, py0 + 2, px1 - 2, py1 - 2), size=9)
    d = ImageDraw.Draw(c)
    d.rectangle((bx0 + 15, by0 + 31, bx1 - 15, by1 - 5), fill=INK)          # 炉窗
    d.rectangle((bx0 + 16, by0 + 32, bx1 - 16, by1 - 6), fill=(255, 150, 60, 255))
    for gx in range(bx0 + 19, bx1 - 16, 4):
        d.line((gx, by0 + 32, gx, by1 - 6), fill=(160, 60, 20, 255))
    c.save(OUT / '_comp.png')
    c.resize((W * 4, H * 4), Image.NEAREST).save(OUT / '_comp_x4.png')
    print('→', (OUT / '_comp.png').relative_to(ROOT))
    return c


DESC = ('pixel art game cover illustration, keep the exact composition of the reference. On the right, big in the foreground and filling '
        'most of the right half: the hero knight seen from behind in a close-up, his face is not visible, low crouch ready to launch forward '
        'to the left: wild spiky white hair, a brass mask strap, dented steel shoulder armor, and on his back a big riveted copper boiler '
        'with two short chimneys puffing steam; on the boiler a riveted iron nameplate with a brass rim bears the raised cast-iron letters '
        '"SHIFT" and "KNIGHT" (keep the exact letter shapes of the reference, readable), lit warm orange by the glowing furnace grille just '
        'below it; he holds a sword in his left hand (on the left side of the image) pointing down toward the enemies; his rocket boots blast '
        'two short bright orange jets of flame. On the left, small and far away on a dark iron platform in front of a glowing sea of molten '
        'iron, five enemies charge toward him: an armored iron boar, two green goblins with hammers, a mechanical bat, a beetle with a cannon, '
        'all with glowing toxic green eyes. Dark smoky sky above. Strong contrast, few elements, clean pixel art with black outlines like the '
        'style reference')


def gen(seed='9831'):
    c = Image.open(OUT / '_comp.png').convert('RGBA') if (OUT / '_comp.png').exists() else comp()
    st = Image.open(ROOT / 'raw' / 'art' / 'cover' / 'px' / 'gen_forge_9801_2.png').convert('RGBA')
    body = {'description': DESC, 'image_size': {'width': W, 'height': H}, 'seed': int(seed), 'no_background': False,
            'reference_images': [{'image': b64(c), 'size': {'width': W, 'height': H},
                                  'usage_description': 'the exact composition and characters (real game sprites, enlarged): the knight close-up on '
                                                       'the right with the big boiler and its nameplate SHIFT KNIGHT, the five enemies on the left, '
                                                       'the molten sea. Redraw it as one finished detailed pixel art picture, keep the letters readable'}],
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, 'itch 封面重设计 B')
    for i, img in enumerate(out.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{seed}_{i}.png')
    print(seed, len(out.get('images') or []), '张；余额', before, '→', P.generations_left(), flush=True)


def sheet():
    fs = sorted(OUT.glob('gen_*.png'))
    z = 3
    cols = 4
    rows = (len(fs) + cols - 1) // cols
    sh = Image.new('RGB', (cols * (W * z + 12) + 12, rows * (H * z + 26) + 12), (30, 28, 34))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        x, y = 12 + (i % cols) * (W * z + 12), 12 + (i // cols) * (H * z + 26)
        sh.paste(Image.open(f).convert('RGB').resize((W * z, H * z), Image.NEAREST), (x, y))
        d.text((x, y + H * z + 4), f.stem, fill=(255, 255, 255))
    sh.save(OUT / '_sheet.png')
    print('→', (OUT / '_sheet.png').relative_to(ROOT), len(fs), '张')



# ───────────────────────── 铭牌单独出（场景里 PixelLab 自己写的字全是乱码，铭牌也只有 24×12，字认不出） ─────────────────────────
SCENE = 'gen_9831_2'          # 场景挑这张：锅炉正面有铭牌、下面炉窗很亮、背景铁水上飘火星
PW, PH = 52, 28               # 出图画布（51–64 边长一次 16 张）
FONTS = {'cambria': ('C:/Windows/Fonts/cambriab.ttf', 8, (34, 20)), 'm5x7': (str(ASSETS / 'fonts' / 'm5x7.ttf'), 16, (40, 20))}


def plate_sketch(font):
    path, size, (pw, ph) = FONTS[font]
    c = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    x0, y0 = (PW - pw) // 2, (PH - ph) // 2
    x1, y1 = x0 + pw - 1, y0 + ph - 1
    d.rectangle((x0, y0, x1, y1), fill=INK)
    d.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), fill=(176, 128, 52, 255))
    d.rectangle((x0 + 2, y0 + 2, x1 - 2, y1 - 2), fill=(52, 44, 46, 255))
    for rx, ry in ((x0 + 2, y0 + 2), (x1 - 2, y0 + 2), (x0 + 2, y1 - 2), (x1 - 2, y1 - 2)):
        d.point((rx, ry), fill=(240, 200, 110, 255))
    f = ImageFont.truetype(path, size)
    txt = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    inner = (y1 - y0 - 3) / 2
    for t, k in (('SHIFT', 0), ('KNIGHT', 1)):
        bb = f.getbbox(t)
        td.text(((x0 + x1 + 1 - bb[2]) // 2, round(y0 + 2 + k * inner + (inner - (bb[3] - bb[1])) / 2 - bb[1])), t, font=f,
                fill=(236, 226, 206, 255))
    a = np.asarray(txt)
    m = a[..., 3] >= 128
    ca = np.asarray(c).copy()
    sh = np.roll(m, 1, 0) & ~m                                              # 底下 1 格暗影（铸出来的厚度）
    ca[sh & (ca[..., 3] > 0)] = (20, 14, 14, 255)
    ca[m] = (236, 226, 206, 255)
    c = Image.fromarray(ca)
    c.save(OUT / f'_plate_sketch_{font}.png')
    c.resize((PW * 8, PH * 8), Image.NEAREST).save(OUT / f'_plate_sketch_{font}_x8.png')
    return c


def gen_plate(font, seed='9841'):
    sk = plate_sketch(font)
    scene = Image.open(OUT / f'{SCENE}.png').convert('RGBA').crop((100, 30, 152, 90))
    body = {'description': ('pixel art: a small riveted cast-iron nameplate with a thin brass rim and four brass rivets, bolted on a copper boiler, '
                            'with raised pale steel letters reading "SHIFT" on the first line and "KNIGHT" on the second line, exactly the letter '
                            'shapes and positions of the reference, every letter crisp and readable, the plate lit warm orange from below by a '
                            'furnace, a 1 pixel black outline, transparent background'),
            'image_size': {'width': PW, 'height': PH}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(sk), 'size': {'width': PW, 'height': PH},
                                  'usage_description': 'the exact nameplate and the exact letters SHIFT and KNIGHT, pixel for pixel: keep every letter readable'}],
            'style_image': {'image': b64(scene), 'size': {'width': scene.width, 'height': scene.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': False, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'itch 封面铭牌 {font}')
    for i, img in enumerate(out.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'plate_{font}_{seed}_{i}.png')
    print(font, seed, len(out.get('images') or []), '张；余额', before, '→', P.generations_left(), flush=True)



# 7 格高的小字 PixelLab 保不住（36 张全是「SHOFT KNOOHT」，还把整个锅炉画进去了）：字用游戏界面在用的 m5x7 像素字体排（和游戏里所有文字一样），
# 铭牌的边框、铆钉、阴影、炉火映光交给 PixelLab 局部重绘（inpaint-v3），重绘范围不含字的像素，字原样保住
PLATE_AT = (109, 42)           # 铭牌左上角（场景原生像素），收进锅炉正面


def scene_with_plate():
    sc = Image.open(OUT / f'{SCENE}.png').convert('RGBA')
    pl = plate_sketch('m5x7')
    pl = pl.crop(pl.getbbox())
    sc.alpha_composite(pl, PLATE_AT)
    # 字的像素（亮钢色）
    a = np.zeros((H, W), bool)
    pa = np.asarray(pl)
    letters = (pa[..., 0] > 200) & (pa[..., 1] > 200) & (pa[..., 3] > 0)
    x0, y0 = PLATE_AT
    a[y0:y0 + pl.height, x0:x0 + pl.width] = letters
    return sc, a, (x0, y0, x0 + pl.width, y0 + pl.height)


def inpaint_plate(seed='9851', grow='3'):
    import px_mach_rig as R
    sc, letters, (x0, y0, x1, y1) = scene_with_plate()
    g = int(grow)
    m = np.zeros((H, W), bool)
    m[max(0, y0 - g):min(H, y1 + g), max(0, x0 - g):min(W, x1 + g)] = True
    keep = letters.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        keep |= np.roll(np.roll(letters, dy, 0), dx, 1)                    # 字和字边一圈黑都不动
    m &= ~keep
    mask = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).convert('RGB')
    sc.save(OUT / '_inpaint_in.png')
    mask.save(OUT / '_inpaint_mask.png')
    body = {'description': ('a small riveted cast-iron nameplate bolted onto the copper boiler on the back of the knight, with a worn brass rim and brass '
                            'rivets, dented and sooty, shaded to sit on the curved boiler, lit warm orange from below by the glowing furnace grille'),
            'seed': int(seed), 'crop_to_mask': True, 'no_background': False,
            'inpainting_image': {'image': b64(sc), 'size': {'width': W, 'height': H}},
            'mask_image': {'image': b64(mask), 'size': {'width': W, 'height': H}}}
    before = P.generations_left()
    r = P.call('POST', '/inpaint-v3', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or ([lr['image']] if lr.get('image') else [])
    P.log_usage('/inpaint-v3', {'seed': int(seed)}, {'images': len(imgs)}, 'itch 封面铭牌融进锅炉')
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        out = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
        # 字的像素原样贴回（局部重绘范围本来就不含字，这里保险）
        o = np.asarray(out).copy()
        o[keep] = np.asarray(sc)[keep]
        Image.fromarray(o).save(OUT / f'final_{seed}_{i}.png')
    print('局部重绘', seed, len(imgs), '张；余额', before, '→', P.generations_left(), flush=True)



def review():
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('itch 封面 B「锅炉铭牌」（像素画，628×500）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('骑士背影大特写，游戏名铸在他背后锅炉的铭牌上、被炉火映亮；左边铁水海上五个小敌人冲过来。原生 157×125，放大 4 倍：itch 列表正好缩一半，像素是方的', SUM.F_S, SUM.DIM)
    S.text('铭牌的字：PixelLab 写不出这么小的字（试了 36 张全是乱码），所以用游戏界面在用的 m5x7 像素字体排（和游戏里所有文字一样）；铭牌边框、锈色、炉火映光由 PixelLab 局部重绘融进锅炉，字一格没动', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    picks = [('_inpaint_in', '① 字直接装上（没融）'), ('final_9851_0', '② 融进锅炉（偏锈）'), ('final_9852_0', '③ 融进锅炉（黑铁边）')]
    y = S.y
    for k, (name, lab) in enumerate(picks):
        im = Image.open(OUT / f'{name}.png').convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
        im.save(OUTD / f'封面B_{lab[0]}_628x500.png')
        x = SUM.PAD + k * (628 + 40)
        S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
        S.items.append(('i', x, y + 56, im))
        S.items.append(('t', x, y + 56 + 500 + 10, 'itch 列表大小：', SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 56 + 500 + 48, im.resize((315, 250), Image.LANCZOS)))
        S.items.append(('i', x + 330, y + 56 + 500 + 48, Image.open(OUT / f'{name}.png').convert('RGB').crop((100, 34, 157, 70)).resize((57 * 5, 36 * 5), Image.NEAREST)))
    S.y = y + 56 + 500 + 48 + 250 + 20
    S.text('· 右下小图是铭牌放大 5 倍', SUM.F_S, SUM.DIM, dy=2)
    out = S.render()
    p = OUTD / '封面B_锅炉铭牌.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'comp': comp, 'gen': gen, 'sheet': sheet, 'psketch': lambda: (plate_sketch('cambria'), plate_sketch('m5x7')), 'pgen': gen_plate, 'pinpaint': inpaint_plate, 'review': review}[cmd](*args)

"""itch 封面（像素画版，2026-11-29）。

Jacky：「封面图采用粗线条手绘风格，构图为右半边前景是骑士的背影，左手持剑，半蹲，脚下的火箭靴正在蓄势待发。左侧的后景是游戏中的各种敌人正在冲向骑士的方向」
→ Codex 出了两轮（手绘、墨线平涂），Jacky：「AI 味有点太浓了」「都不好看，都太 AI 了，换画风重画」→ 选了「1」= 像素画封面（和游戏同一种画法，PixelLab 出）。

原生 160×128（正好 5:4），交图放大 4 倍 = 640×512（itch 建议 630×500，列表里按 315×250 显示）。
参考：用游戏里真的素材拼一张构图（骑士往左上滑的那帧放大 2 倍放右边，五个敌人原大摆左边）；画法参考 = 第一关实机截图缩回原像素。

    python tools/art/px_cover.py comp                 → raw/art/cover/px/_comp.png（构图参考，不花次数）
    python tools/art/px_cover.py gen <方向> [种子]     → raw/art/cover/px/gen_<方向>_<种子>_<i>.png（160×128 一次 4 张）
    python tools/art/px_cover.py sheet                 → raw/art/cover/px/_sheet.png
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'cover' / 'px'
W, H = 160, 128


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


def comp():
    """构图参考：暗底 + 一条地面，右边骑士（放大 2 倍，只当参考），左边五个敌人原大。"""
    OUT.mkdir(parents=True, exist_ok=True)
    c = Image.new('RGBA', (W, H), (22, 20, 26, 255))
    d = ImageDraw.Draw(c)
    d.rectangle((0, 74, W, H), fill=(40, 34, 36, 255))                      # 地面
    # 敌人（远、小，往右冲）
    # 只是构图参考（不交出去）：敌人缩到六成，往左边摆开、分出前后
    for eid, x, yb in (('enemy_steel_bat', 48, 42), ('enemy_mortar_beetle', 40, 80), ('enemy_goblin_wild_armed', 4, 90),
                       ('enemy_rivet_goblin', 60, 90), ('enemy_iron_boar', 22, 104)):
        f = frame(eid)
        f = f.resize((max(1, round(f.width * 0.6)), max(1, round(f.height * 0.6))), Image.NEAREST)
        c.alpha_composite(f, (x, yb - f.height))
    # 骑士：往左上滑的那帧放大 2 倍
    k = frame('knight_px_glide_north_west')
    k = k.resize((k.width * 2, k.height * 2), Image.NEAREST)
    kx, ky = W - k.width - 10, H - k.height - 6
    # 火箭靴的火（只是示意位置）
    for fx in (kx + 14, kx + 38):
        d.polygon([(fx, ky + k.height - 4), (fx + 8, ky + k.height - 4), (fx + 4, ky + k.height + 6)], fill=(255, 170, 60, 255))
    c.alpha_composite(k, (kx, ky))
    c.save(OUT / '_comp.png')
    c.resize((W * 4, H * 4), Image.NEAREST).save(OUT / '_comp_x4.png')
    print('→', (OUT / '_comp.png').relative_to(ROOT))
    return c


def style():
    """第一关实机截图（2 倍显示）隔一取一缩回原像素，取骑士附近 160×128 一块。"""
    s = Image.open(ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'world_dungeon_wall.png').convert('RGB')
    s = s.resize((s.width // 2, s.height // 2), Image.NEAREST)
    return s.crop((240, 150, 240 + W, 150 + H)).convert('RGBA')


_KNIGHT = ('on the right, big in the foreground, filling most of the right half: the hero knight seen from behind (back view, his face is not '
           'visible) in a low crouch, ready to launch himself forward to the left: wild spiky white hair, a brass mask strap across the back of '
           'his head, dented steel shoulder armor, a big brown riveted boiler backpack with two short exhaust pipes and one glowing orange '
           'furnace window, he holds a sword in his left hand (on the left side of the image) pointing toward the enemies, his rocket boots '
           'blast two short bright orange jets of flame from the heels')
_ENEMIES = ('on the left, smaller and farther away, only five enemies charge toward him: an armored iron boar with tusks in front, two '
            'green goblins with iron hammers, one mechanical bat flying, one beetle with a cannon on its back, all with glowing toxic green eyes')
JOBS = {
    'dungeon': ('pixel art game cover illustration. ' + _KNIGHT + '. ' + _ENEMIES + '. Dark stone dungeon floor, the knight lit warm orange by '
                'his flames and furnace, deep shadows around, strong contrast, very few elements, big clear silhouettes, calm dark area at the '
                'top. Clean pixel art with black outlines like the style reference, no text'),
    'forge': ('pixel art game cover illustration. ' + _KNIGHT + '. ' + _ENEMIES + '. Behind them a dark iron platform over a glowing red-orange '
              'sea of molten iron, the knight a dark silhouette rim-lit by the molten glow and his flames, strong contrast, very few elements, '
              'big clear silhouettes, calm dark area at the top. Clean pixel art with black outlines like the style reference, no text'),
}


def gen(name, seed='9801'):
    OUT.mkdir(parents=True, exist_ok=True)
    c = comp() if not (OUT / '_comp.png').exists() else Image.open(OUT / '_comp.png').convert('RGBA')
    st = style()
    body = {'description': JOBS[name], 'image_size': {'width': W, 'height': H}, 'seed': int(seed), 'no_background': False,
            'reference_images': [{'image': b64(c), 'size': {'width': W, 'height': H},
                                  'usage_description': 'composition and characters: where the knight and the enemies are and how big they are, and what '
                                                       'they look like (these are the real game sprites). Redraw everything as one finished cover picture'}],
            'style_image': {'image': b64(st), 'size': {'width': W, 'height': H}},
            'style_options': {'color_palette': True, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'itch 封面 {name}')
    for i, img in enumerate(out.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(out.get('images') or []), '张；余额', before, '→', P.generations_left(), flush=True)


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



def review():
    """给 Jacky 挑：每张放大 3 倍 + itch 列表里实际大小（放大 4 倍交图后浏览器缩到 315×252 的样子）。"""
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    picks = [('gen_dungeon_9801_0', 'P1 地牢'), ('gen_dungeon_9801_1', 'P2 地牢'), ('gen_dungeon_9801_2', 'P3 地牢'), ('gen_dungeon_9801_3', 'P4 地牢'),
             ('gen_forge_9801_1', 'P5 铁水'), ('gen_forge_9801_2', 'P6 铁水'), ('gen_forge_9801_3', 'P7 铁水')]
    S = SUM.Sheet()
    S.text('itch 封面：像素画版（第三轮）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「都不好看，都太 AI 了，换画风重画」→ 选「1」像素画：和游戏同一种画法，PixelLab 出。原生 160×128，交图放大 4 倍 = 640×512', SUM.F_S, SUM.DIM)
    S.text('参考：骑士往左上滑的那帧 + 五个敌人的游戏原图拼的构图；画法参考第一关实机截图。还没放游戏名，顶上留了暗的空地方', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    z = 3
    for row in range(2):
        y = S.y
        for col in range(4):
            k = row * 4 + col
            if k >= len(picks):
                break
            name, lab = picks[k]
            im = Image.open(OUT / f'{name}.png').convert('RGB').resize((W * z, H * z), Image.NEAREST)
            x = SUM.PAD + col * (W * z + 24)
            S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
            S.items.append(('i', x, y + 56, im))
        S.y = y + 56 + H * z + 24
    S.text('itch 游戏列表里实际显示的大小（315×252）', SUM.F_H, SUM.GOLD)
    y = S.y
    for k, (name, lab) in enumerate(picks):
        big = Image.open(OUT / f'{name}.png').convert('RGB').resize((W * 4, H * 4), Image.NEAREST)
        x = SUM.PAD + k * (315 + 50)
        S.items.append(('t', x, y, lab, SUM.F_L, SUM.INK))
        S.items.append(('i', x, y + 44, big.resize((315, 252), Image.LANCZOS)))
    S.y = y + 44 + 252 + 16
    S.text('（铁水那组第 1 张背包炉窗是黑的、剑也没了，没放上来）', SUM.F_S, SUM.DIM, dy=4)
    out = S.render()
    OUTD.mkdir(parents=True, exist_ok=True)
    p = OUTD / '封面草稿_第三轮_像素画.png'
    out.save(p, optimize=True)
    for name, lab in picks:
        Image.open(OUT / f'{name}.png').convert('RGB').resize((W * 4, H * 4), Image.NEAREST).save(OUTD / f'封面像素_{lab.replace(" ", "_")}_640x512.png')
    print('→', p.relative_to(ROOT), out.size)



PICK = 'gen_forge_9801_2'      # 2026-11-29 Jacky 挑「P6 铁水」


def final(title='none'):
    """成品 640×512：P6 放大 4 倍；title = none（不放字）/ small（主菜单标题原大放左上角暗处）。"""
    import json as _j
    cov = Image.open(OUT / f'{PICK}.png').convert('RGBA').resize((W * 4, H * 4), Image.NEAREST)
    if title == 'small':
        M = {a['id']: a for a in _j.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
        logo = Image.open(ASSETS / M['menu_logo']['path']).convert('RGBA')
        cov.alpha_composite(logo, (16, 14))
    return cov


def title_sheet():
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('封面 P6：放不放游戏名', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('标题用主菜单那块 SHIFT KNIGHT（游戏里现成的，像素画）。放大 2 倍会压到骑士头发和后面的甲虫，所以只试了原大、放左上角暗处', SUM.F_S, SUM.DIM)
    S.gap(8)
    y = S.y
    for k, (t, lab) in enumerate((('none', '① 不放字'), ('small', '② 放游戏名（原大，左上角）'))):
        im = final(t).convert('RGB')
        x = SUM.PAD + k * (640 + 40)
        S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
        S.items.append(('i', x, y + 56, im))
        S.items.append(('t', x, y + 56 + 512 + 12, 'itch 列表里的实际大小：', SUM.F_S, SUM.INK))
        S.items.append(('i', x, y + 56 + 512 + 52, im.resize((315, 252), Image.LANCZOS)))
        im.save(OUTD / f'封面_P6_{t}_640x512.png')
    S.y = y + 56 + 512 + 52 + 252 + 16
    S.text('· itch 的游戏列表在封面下面本来就会写游戏名；封面单独被转发、嵌到别处时只有图', SUM.F_S, SUM.INK, dy=4)
    out = S.render()
    p = OUTD / '封面_P6_放不放游戏名.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)



# ───────────────────────── 游戏名（2026-11-29 Jacky：「放游戏名，但是重做游戏名的美术」） ─────────────────────────
# 和封面同一种像素粗细（原生画，跟封面一起放大 4 倍），放左上角暗处。字形：项目里的 alagard（中世纪像素字体，16 号一格对一格，
# 界面已经在用）排两行当草图，PixelLab 照字形画成标题（它自己写字拼不对字母）。字体只做草图，不直接交
TW, TH = 64, 40
TITLE = {
    'iron': ('pixel art game title logo reading "SHIFT" on the first line and "KNIGHT" on the second line, exactly the letter shapes of the '
             'reference: thick dark riveted iron letters with bright brass edges and tiny brass rivets, a 1 pixel black outline, medieval '
             'blacksmith style, transparent background'),
    'hot': ('pixel art game title logo reading "SHIFT" on the first line and "KNIGHT" on the second line, exactly the letter shapes of the '
            'reference: glowing red-hot forged iron letters, bright yellow-orange core fading to dark red at the edges, a 1 pixel black '
            'outline, a few tiny sparks, medieval blacksmith style, transparent background'),
    'plate': ('pixel art game title logo: a small riveted brass nameplate with the words "SHIFT" on the first line and "KNIGHT" on the '
              'second line as raised dark iron letters, exactly the letter shapes of the reference, rivets in the corners, a 1 pixel black '
              'outline, medieval blacksmith style, transparent background'),
}


def title_sketch():
    from PIL import ImageFont
    f = ImageFont.truetype(str(ROOT / 'public' / 'assets' / 'fonts' / 'alagard.ttf'), 16)
    c = Image.new('RGBA', (TW, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    for t, y in (('SHIFT', 4), ('KNIGHT', 19)):
        w = f.getbbox(t)[2]
        x = (TW - w) // 2
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (0, 2), (1, 2)):          # 黑边 + 底下一格厚度
            d.text((x + dx, y + dy), t, font=f, fill=(0, 0, 0, 255))
        d.text((x, y), t, font=f, fill=(200, 144, 64, 255))
    # 字体有半透明边：一刀切成全透明 / 全不透明
    import numpy as _np
    a = _np.asarray(c).copy()
    a[..., 3] = _np.where(a[..., 3] >= 128, 255, 0)
    c = Image.fromarray(a)
    c.save(OUT / '_title_sketch.png')
    c.resize((TW * 6, TH * 6), Image.NEAREST).save(OUT / '_title_sketch_x6.png')
    return c


def gen_title(name, seed='9811'):
    sk = title_sketch()
    st = Image.open(OUT / f'{PICK}.png').convert('RGBA').crop((0, 0, 96, 64))
    body = {'description': TITLE[name], 'image_size': {'width': TW, 'height': TH}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(sk), 'size': {'width': TW, 'height': TH},
                                  'usage_description': 'the exact letters, their shapes, size and positions: SHIFT on top, KNIGHT below. Keep every letter readable'}],
            'style_image': {'image': b64(st), 'size': {'width': 96, 'height': 64}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'itch 封面标题 {name}')
    for i, img in enumerate(out.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'title_{name}_{seed}_{i}.png')
    print(name, seed, len(out.get('images') or []), '张；余额', before, '→', P.generations_left(), flush=True)


def title_cands(name):
    fs = sorted(OUT.glob(f'title_{name}_*.png'), key=lambda p: int(p.stem.rsplit('_', 1)[1]))
    z = 4
    cols = 4
    rows = (len(fs) + cols - 1) // cols
    sh = Image.new('RGB', (cols * (TW * z + 12) + 12, rows * (TH * z + 24) + 12), (40, 36, 44))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        x, y = 12 + (i % cols) * (TW * z + 12), 12 + (i // cols) * (TH * z + 24)
        im = Image.open(f).convert('RGBA').resize((TW * z, TH * z), Image.NEAREST)
        sh.paste(im, (x, y), im)
        d.text((x, y + TH * z + 4), f.stem, fill=(255, 255, 255))
    sh.save(OUT / f'_title_{name}.png')
    print('→', (OUT / f'_title_{name}.png').relative_to(ROOT), len(fs))



TITLE_PICKS = [('title_hot_9811_0', 'T1 烧红（带火苗）'), ('title_hot_9811_8', 'T2 烧红（黄橙）'), ('title_hot_9811_5', 'T3 烧红（金黄）'),
               ('title_hot_9811_15', 'T4 烧红（橙红）'), ('title_iron_9811_5', 'T5 铁板（偏铜）')]


def with_title(tname):
    """P6 + 标题（原生像素，贴左上角：标题外框左边对第 2 列、顶边对第 1 行），放大 4 倍 = 640×512。"""
    cov = Image.open(OUT / f'{PICK}.png').convert('RGBA')
    t = Image.open(OUT / f'{tname}.png').convert('RGBA')
    x0, y0, _, _ = t.getbbox()
    cov.alpha_composite(t, (2 - x0, 1 - y0))
    return cov.resize((W * 4, H * 4), Image.NEAREST)


def title_review():
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('封面 P6 + 重做的游戏名（挑一个）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「放游戏名，但是重做游戏名的美术」→ 标题和封面同一种像素粗细（原生画，跟封面一起放大 4 倍）', SUM.F_S, SUM.DIM)
    S.text('字形用项目里的 alagard 中世纪像素字体（界面已经在用）排草图，PixelLab 照字形画材质', SUM.F_S, SUM.DIM, dy=2)
    S.text('出了三种材质各 16 张：烧红锻铁字最亮眼；铁板字压在暗底上偏暗；黄铜铭牌字太小、N 画坏了好几张。左上那只蝙蝠的翅膀尖会被字压住两三行', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    for row in range(2):
        y = S.y
        for col in range(3):
            k = row * 3 + col
            if k >= len(TITLE_PICKS):
                break
            name, lab = TITLE_PICKS[k]
            im = with_title(name).convert('RGB')
            im.save(OUTD / f'封面_P6_{lab.split()[0]}_640x512.png')
            x = SUM.PAD + col * (640 + 40)
            S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
            S.items.append(('i', x, y + 56, im))
            S.items.append(('i', x + 640 - 315, y + 56 + 512 + 10, im.resize((315, 252), Image.LANCZOS)))
            S.items.append(('t', x, y + 56 + 512 + 14, 'itch 列表大小 →', SUM.F_S, SUM.INK))
        S.y = y + 56 + 512 + 10 + 252 + 24
    out = S.render()
    p = OUTD / '封面_P6_游戏名_挑一个.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)



# ───────────────────────── 铁招牌（2026-11-29 Jacky：「把文字融入画面，增加叙事性」→ 三个方案里选「1」铁招牌） ─────────────────────────
# 铁水海上空两根铁链吊着一块巨大的铁招牌（像工坊门头），SHIFT KNIGHT 是铸在上面的铁字，底边被铁水映红——骑士冲进疯狂改造师的锻造厂。
# 字形：Cambria 粗体（试了 7 种，这种在像素尺寸下最清楚、最像老式铸铁招牌；alagard 的 I 像 1）。块面草图只当参考
SIGN = (3, 7, 89, 37)          # 招牌在封面上的位置（原生像素，含边）
CHAINS = (16, 76)              # 两根铁链的 x


def sign_sketch(on_cover=False):
    from PIL import ImageFont
    import numpy as _np
    c = Image.open(OUT / f'{PICK}.png').convert('RGBA') if on_cover else Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    x0, y0, x1, y1 = SIGN
    ink, iron, rim, rivet, steel, glow = (0, 0, 0, 255), (58, 52, 56, 255), (176, 128, 52, 255), (228, 186, 96, 255), (206, 198, 186, 255), (200, 72, 30, 255)
    for cx in CHAINS:                                                       # 铁链：一节节竖着的小环
        for yy in range(0, y0, 3):
            d.rectangle((cx - 1, yy, cx + 1, yy + 2), fill=ink)
            d.point((cx, yy + 1), fill=(120, 116, 112, 255))
    d.rectangle((x0, y0, x1, y1), fill=ink)
    d.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), fill=rim)
    d.rectangle((x0 + 2, y0 + 2, x1 - 2, y1 - 2), fill=iron)
    d.rectangle((x0 + 2, y1 - 3, x1 - 2, y1 - 2), fill=glow)                 # 底边被铁水映红
    for rx in range(x0 + 4, x1 - 2, 12):
        d.point((rx, y0 + 3), fill=rivet)
        d.point((rx, y1 - 4), fill=rivet)
    f = ImageFont.truetype('C:/Windows/Fonts/cambriab.ttf', 15)
    txt = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    for t, ty in (('SHIFT', y0 + 1), ('KNIGHT', y0 + 14)):
        w = f.getbbox(t)[2]
        td.text(((x0 + x1 - w) // 2, ty), t, font=f, fill=steel)
    a = _np.asarray(txt).copy()
    m = a[..., 3] >= 128
    # 字：1 格黑边 + 底下 1 格暗影（铸出来的厚度）
    o = _np.zeros(m.shape, bool)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (2, 0), (1, 1)):
        o |= _np.roll(_np.roll(m, dy, 0), dx, 1)
    ca = _np.asarray(c).copy()
    ca[o & ~m] = ink
    ca[m] = steel
    c = Image.fromarray(ca)
    tag = 'cover' if on_cover else 'alone'
    c.save(OUT / f'_sign_sketch_{tag}.png')
    c.resize((W * 4, H * 4), Image.NEAREST).save(OUT / f'_sign_sketch_{tag}_x4.png')
    return c



_SIGN_DESC = ('a huge old riveted iron signboard hanging from two iron chains, with big raised cast-iron letters reading "SHIFT" on the first line '
              'and "KNIGHT" on the second line, exactly the letter shapes and positions of the reference, a thin brass rim with brass rivets, the '
              'dark iron plate is scorched and dented, its bottom edge glows red-orange from the molten iron below')


def gen_sign(mode, seed='9821'):
    """mode = alone：招牌单独出（透明底，96×44，之后摆回 P6）；cover：带招牌的整张封面当参考重出（160×128）。"""
    sk = sign_sketch(mode == 'cover')
    st = Image.open(OUT / f'{PICK}.png').convert('RGBA')
    if mode == 'alone':
        ref = sk.crop((0, 0, 96, 44))
        size = (96, 44)
        desc = 'pixel art: ' + _SIGN_DESC + '. Only the sign and its chains, transparent background, 1 pixel black outline, medieval mad machinist forge style'
        nobg = True
        use = 'the exact sign: its shape, the chains and the letters SHIFT and KNIGHT with their exact shapes and positions. Keep every letter readable'
    else:
        ref = sk
        size = (W, H)
        desc = ('pixel art game cover illustration, keep the exact composition of the reference: ' + _SIGN_DESC + ', hanging high in the dark at '
                'the top left above a sea of glowing molten iron; ' + _KNIGHT + '. ' + _ENEMIES + '. Strong contrast, clean pixel art with black '
                'outlines like the style reference, no other text')
        nobg = False
        use = 'the exact composition: the signboard with the letters SHIFT and KNIGHT (keep their exact shapes and keep them readable), the knight, the enemies, the molten sea'
    body = {'description': desc, 'image_size': {'width': size[0], 'height': size[1]}, 'seed': int(seed), 'no_background': nobg,
            'reference_images': [{'image': b64(ref), 'size': {'width': ref.width, 'height': ref.height}, 'usage_description': use}],
            'style_image': {'image': b64(st), 'size': {'width': W, 'height': H}},
            'style_options': {'color_palette': True, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'itch 封面铁招牌 {mode}')
    for i, img in enumerate(out.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'sign_{mode}_{seed}_{i}.png')
    print(mode, seed, len(out.get('images') or []), '张；余额', before, '→', P.generations_left(), flush=True)



SIGN_PICKS = [('sign_alone_9821_0', 'S1 熏黑铁板'), ('sign_alone_9821_1', 'S2 黄铜边'), ('sign_alone_9821_2', 'S3 锈铁板'), ('sign_alone_9821_3', 'S4 底下烧红')]


def with_sign(name):
    cov = Image.open(OUT / f'{PICK}.png').convert('RGBA')
    cov.alpha_composite(Image.open(OUT / f'{name}.png').convert('RGBA'), (0, 0))
    return cov.resize((W * 4, H * 4), Image.NEAREST)


def sign_review():
    import px_scene_summary as SUM
    OUTD = ROOT / 'review' / '美术样张' / 'itch封面'
    S = SUM.Sheet()
    S.text('封面 P6 + 铁招牌（挑一块）', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('Jacky：「把文字融入画面，增加叙事性」→ 选「1」铁招牌：铁水海上空两根铁链吊着一块大铁招牌，SHIFT KNIGHT 是铸在上面的铁字，底边被铁水映红', SUM.F_S, SUM.DIM)
    S.text('招牌单独出、挂回 P6（骑士和敌人一格没动）。字形用 Cambria 粗体排草图（试了 7 种，这种在像素尺寸下最清楚）。整张一起重出的两组把招牌画成平平的灰框白字，像贴的标签，没用', SUM.F_S, SUM.DIM, dy=2)
    S.gap(8)
    for row in range(2):
        y = S.y
        for col in range(2):
            name, lab = SIGN_PICKS[row * 2 + col]
            im = with_sign(name).convert('RGB')
            im.save(OUTD / f'封面_P6_{lab.split()[0]}_640x512.png')
            x = SUM.PAD + col * (640 + 315 + 80)
            S.items.append(('t', x, y, lab, SUM.F_H, SUM.GOLD))
            S.items.append(('i', x, y + 56, im))
            S.items.append(('t', x + 640 + 20, y + 56, 'itch 列表大小', SUM.F_S, SUM.INK))
            S.items.append(('i', x + 640 + 20, y + 96, im.resize((315, 252), Image.LANCZOS)))
            z = im.crop((0, 0, 400, 192)).resize((315, 151), Image.LANCZOS)
            S.items.append(('t', x + 640 + 20, y + 96 + 252 + 10, '招牌放大', SUM.F_S, SUM.INK))
            S.items.append(('i', x + 640 + 20, y + 96 + 252 + 48, im.crop((0, 0, 400, 192)).resize((315, 151), Image.NEAREST)))
        S.y = y + 56 + 512 + 24
    out = S.render()
    p = OUTD / '封面_P6_铁招牌_挑一块.png'
    out.save(p, optimize=True)
    print('→', p.relative_to(ROOT), out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'comp': comp, 'gen': gen, 'sheet': sheet, 'review': review, 'title': title_sheet, 'tsketch': title_sketch, 'tgen': gen_title, 'tcands': title_cands, 'treview': title_review, 'ssketch': lambda: (sign_sketch(False), sign_sketch(True)), 'sgen': gen_sign, 'sreview': sign_review}[cmd](*args)

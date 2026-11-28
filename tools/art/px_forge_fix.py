"""锻造室去掉黄黑警示条（2026-11-28 Jacky：「中世纪一个疯狂的机械改造师会有黄黑警示条的这种意识……不符合我们的背景故事」）
+ 落下来的铁柱 forge_px_pillar。全部重新生成，不在原图上补。

    python tools/art/px_forge_fix.py objs cap3@6401 rim2@6402 pillar@6403 ...   # map-objects，原图进 raw/art/pixellab/production/forge/img/
    python tools/art/px_forge_fix.py terrain2 [种子]                           # 第二关小地图：Codex 去警示条 → 裁 154×74 → PixelLab 按主菜单画风重画

危险感改用中世纪的东西表达：粗铸铁、大铆钉、碳渍、烧焦、干掉的血迹。
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import px_forge as F  # noqa: E402

ROOT = HERE.parents[1]
FLAT = F.FLAT
NO_MODERN = 'no stripes, no painted markings, no warning signs, '

F.OBJS.update({
    # 墙顶：一整块厚铸铁墙顶，朝场内那一边是带大铆钉的厚铸铁沿 + 碳渍（原来那里是警示条）
    'cap3': (256, 48, 'high top-down',
             'the wide flat top surface of a very thick medieval cast-iron wall seen straight from above, a long band of heavy dark riveted '
             'iron plates that fills the whole height of the image, plate seams and big round rivets at regular intervals, along the bottom '
             'edge a thick raised cast-iron lip with a row of big rivets, blackened with soot and scorch marks, ' + NO_MODERN + FLAT),
    # 会沉的地板边：一道粗铸铁接缝（两边各一条黑缝 + 一排大铆钉 + 烧焦），一眼看出这块地板是单独的
    'rim2': (256, 32, 'high top-down',
             'a long straight heavy cast-iron joint bar between two separate iron floor plates, seen from above: a thick raised riveted iron '
             'seam with a deep black gap along both of its sides, big round rivets at regular intervals, scorched and soot-blackened, '
             + NO_MODERN + FLAT),
    # 铁柱：俯视看到顶面（上 80×80）+ 正面（下约 96 高），碳渍熏黑的粗铸铁，顶面四角大铆钉，正面底部干掉的暗色血迹；起始图是块面草图
    'pillar': (80, 176, 'high top-down',
               'a massive square crushing pillar of rough medieval cast iron seen from a high three-quarter top-down view: the flat square top '
               'face on top and the tall front face below it, heavily blackened by soot and carbon stains, a big round rivet in each of the four '
               'corners of the top face, two riveted iron bands across the front face, dried dark brown blood stains splattered on the lower '
               'part of the front face, ' + NO_MODERN + 'not glowing, ' + FLAT, 'pillar_block'),
})

F.OBJS.update({
    # 第二次墙顶（cap3 一张成了砖墙、一张没有沿）：写明冷钢灰铁板 + 底边一排大铆钉压住的厚沿
    'cap4': (256, 40, 'high top-down',
             'the flat top of a thick dark iron wall seen straight from above: a long horizontal band of dark blue-grey riveted iron plates '
             'filling the whole image height, a single straight row of big round iron rivets running along its bottom edge, soot and black '
             'scorch stains along the bottom edge, ' + NO_MODERN + FLAT),
    # 铁柱第二次：不用起始图（起始图压太死，出来就是块面草图）
    'pillar2': (96, 192, 'high top-down', F.OBJS['pillar'][3]),
})
F.OBJS['pillar3'] = (80, 176, 'high top-down',
                     'a massive square crushing pillar of rough medieval cast iron, drawn like a crate in a top-down RPG, seen straight from the '
                     'front and above: the square top face is a flat rectangle at the top of the image and the tall front face is directly below '
                     'it, perfectly symmetrical left and right, NO side faces visible, not isometric. Heavily blackened by soot and carbon stains, '
                     'a big round rivet in each of the four corners of the top face, two riveted iron bands across the front face, dried dark '
                     'brown blood stains splattered on the lower part of the front face, ' + NO_MODERN + 'not glowing, ' + FLAT)
F.OBJS['pillar4'] = (80, 176, 'high top-down',
                     'a massive square crushing pillar of rough medieval cast iron floating in the air, seen from the front and above like a crate '
                     'in a top-down RPG: a flat square top face on top and a wide flat front face facing the viewer below it, heavily blackened by '
                     'soot and carbon stains, a big round rivet in each corner of the top face, a riveted iron band around the bottom, dried dark '
                     'brown blood stains on the lower part of the front face only, nothing on the ground, no puddle, no shadow, nothing around it, '
                     + NO_MODERN + 'not glowing, ' + FLAT)
F.OBJS['pillar5'] = (80, 176, 'high top-down', F.OBJS['pillar4'][3], 'pillar_block')
F.OBJS['pillar6'] = (80, 176, 'high top-down', F.OBJS['pillar4'][3] + ' ', 'pillar_block')
# 第五次：拿 generate-image-v2 出的正面机位候选当起始图（块面草图太空，模型照抄；候选图有细节，模型会按自己的画法重画）
F.OBJS['pillar7'] = (80, 168, 'high top-down', F.OBJS['pillar4'][3] + '  ', 'pillar_init_c3')
F.OBJS['pillar8'] = (80, 168, 'high top-down', F.OBJS['pillar4'][3] + '   ', 'pillar_init_g1')
# 传送带两头的滚筒、墙后冲压机：去掉黄黑警示条重出（2026-11-28 Jacky：「重出前三件」）。每件一张不带起始图、一张拿现在的图当起始图
_ROLLER_V = ('one short thick cast-iron roller drum seen from above, standing vertically from the very top of the image to the very bottom, '
             'a rounded dark iron cylinder with a heavy bolted cast-iron bracket cap at its top end and at its bottom end, big round rivets, '
             'soot-blackened, ' + NO_MODERN + 'no yellow, ' + FLAT)
_ROLLER_H = ('one short thick cast-iron roller drum seen from above, lying horizontally from the very left of the image to the very right, '
             'a rounded dark iron cylinder with a heavy bolted cast-iron bracket cap at its left end and at its right end, big round rivets, '
             'soot-blackened, ' + NO_MODERN + 'no yellow, ' + FLAT)
_PRESS = ('a huge medieval drop press machine seen from the front: two thick riveted cold blue-grey cast-iron columns, a heavy iron crosshead on '
          'top with a big iron ram raised up in the middle, a stamping die block on a heavy riveted iron base at the bottom, thick pipes, soot '
          'and scorch marks, ' + NO_MODERN + 'no yellow, ' + FLAT)
F.OBJS.update({
    'roller_v2': (32, 48, 'high top-down', _ROLLER_V), 'roller_v2i': (32, 48, 'high top-down', _ROLLER_V + ' ', 'old_roller_v'),
    'roller_h2': (64, 32, 'high top-down', _ROLLER_H), 'roller_h2i': (64, 32, 'high top-down', _ROLLER_H + ' ', 'old_roller_h'),
    'press2': (112, 144, 'high top-down', _PRESS), 'press2i': (112, 144, 'high top-down', _PRESS + ' ', 'old_press'),
})
# 横传送带两条边上的亮黄虚线（像现代警戒线，主线 2026-11-28 核对时发现）：照现在的带子重出，边改成暗色铸铁 + 一排铆钉；尺寸、板条间距不变
_BELT_H = ('a straight horizontal conveyor belt seen from above: a dark belt made of heavy iron slats running left to right, '
           'along its top edge and its bottom edge a plain dark cast-iron side rail with a single row of small round iron rivets, '
           'soot-blackened, the belt runs straight off both ends, ' + NO_MODERN + 'no yellow, no brass, ' + FLAT)
F.OBJS.update({'belt_h3': (128, 64, 'high top-down', _BELT_H, 'old_belt_h'), 'belt_h3b': (128, 64, 'high top-down', _BELT_H + ' ', 'old_belt_h')})
# 第二次：第一次导轨整条没了（只剩一片竖板条）——写明上下各一根凸起的铁导轨，起始图影响开大
_BELT_H2 = ('a straight horizontal conveyor belt seen from above, exactly like the input image but with plain iron rails: the middle is a dark '
            'belt of evenly spaced iron slats; along the top edge and along the bottom edge runs a raised dark grey cast-iron rail, each rail '
            'has one straight row of small round iron rivets; soot-blackened, the belt runs straight off both ends, ' + NO_MODERN + 'no yellow, ' + FLAT)
F.OBJS.update({'belt_h4': (128, 64, 'high top-down', _BELT_H2, 'old_belt_h'), 'belt_h4b': (128, 64, 'high top-down', _BELT_H2 + ' ', 'old_belt_h'),
               'belt_h4f': (128, 64, 'high top-down', _BELT_H2.replace('exactly like the input image but with plain iron rails', 'with plain iron rails'))})
# 第三次：不带起始图的导轨对了但带子 42 格高（要 31）：画布压矮
F.OBJS.update({'belt_h5a': (128, 40, 'high top-down', F.OBJS['belt_h4f'][3] + '  '), 'belt_h5b': (128, 48, 'high top-down', F.OBJS['belt_h4f'][3] + '   ')})
STRENGTH = {'pillar': 120, 'pillar5': 30, 'pillar6': 60, 'pillar7': 150, 'pillar8': 150, 'roller_v2i': 150, 'roller_h2i': 150, 'press2i': 150, 'belt_h3': 150, 'belt_h3b': 100, 'belt_h4': 200, 'belt_h4b': 250}
_orig_body = F._mapobj_body


def _body(desc, w, h, view, seed, init=None, strength=300):
    name = next((k for k, v in F.OBJS.items() if v[3] == desc and len(v) > 4 and v[4] == init), None)
    return _orig_body(desc, w, h, view, seed, init=init, strength=STRENGTH.get(name, strength))


F._mapobj_body = _body


def pillar_block():
    """铁柱的块面草图（只定比例：顶面 80×80 亮一档、正面 96 高暗一档、外圈黑），当 init_image 用，不进游戏。"""
    im = Image.new('RGBA', (80, 176), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 79, 79), fill=(105, 112, 127, 255), outline=(0, 0, 0, 255))
    d.rectangle((0, 80, 79, 175), fill=(61, 58, 58, 255), outline=(0, 0, 0, 255))
    for x, y in ((6, 6), (73, 6), (6, 73), (73, 73)):
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(140, 148, 162, 255), outline=(0, 0, 0, 255))
    for y in (100, 150):
        d.rectangle((0, y, 79, y + 5), fill=(87, 82, 80, 255), outline=(0, 0, 0, 255))
    F.IMG.mkdir(parents=True, exist_ok=True)
    im.save(F.IMG / 'pillar_block.png')



def bitforge(seed='6501', style='forge_wall'):
    """铁柱走 bitforge 的斜投影（oblique_projection）：顶面画成正方形、正面接在下面，没有侧面（map-objects 总是带等距透视）。
    风格参考用锻造室北墙（同一套冷钢、同一个光照方向）；锁色板用 color_image。"""
    import base64, io
    import numpy as np
    import pixellab as P
    def b64(im):
        b = io.BytesIO(); im.save(b, 'PNG')
        return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}
    st0 = Image.open(ROOT / 'public' / 'assets' / 'art' / 'forge' / f'{style}.png').convert('RGBA')
    st = Image.new('RGBA', (80, 176), (0, 0, 0, 0))            # 风格图要和画布一样大：北墙两段垫进 80×176 底部
    st.alpha_composite(st0, ((80 - st0.width) // 2, 176 - st0.height))
    pal = F.B['ink'] + F.B['iron'] + F.COLD + F.B['rust'][:2]
    sw = Image.new('RGBA', (len(pal), 1))
    for i, h in enumerate(pal):
        sw.putpixel((i, 0), tuple(int(h[k:k + 2], 16) for k in (1, 3, 5)) + (255,))
    body = {'description': ('a massive square crushing pillar of rough medieval cast iron: a flat square top face with a big round rivet in each '
                            'of its four corners, and a tall front face below it with two riveted iron bands, blackened by soot and carbon stains, '
                            'dried dark brown blood stains on the lower part of the front face, no stripes, no painted markings'),
            'negative_description': 'isometric, side faces, yellow, stripes, glowing, red hot, puddle, floor, ground',
            'image_size': {'width': 80, 'height': 176}, 'no_background': True, 'oblique_projection': True,
            'view': 'high top-down', 'direction': 'south', 'outline': 'single color black outline', 'shading': 'medium shading',
            'detail': 'highly detailed', 'text_guidance_scale': 8.0, 'seed': int(seed),
            'style_image': b64(st), 'style_strength': 30, 'color_image': b64(sw.resize((len(pal) * 4, 4), Image.NEAREST))}
    before = P.generations_left()
    r = P.call('POST', '/create-image-bitforge', body, timeout=300)
    P.log_usage('/create-image-bitforge', {k: v for k, v in body.items() if k not in ('style_image', 'color_image')}, {k: v for k, v in r.items() if k != 'image'}, f'forge_pillar_bitforge_{seed}')
    jid = r.get('background_job_id')
    if jid:
        r = (P.wait_job(jid, quiet=True).get('last_response') or {})
    img = r.get('image')
    data = img.get('base64') if isinstance(img, dict) else img
    out = F.IMG / f'forge_pillar_bf_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print(out.name, '余额差', round(before - P.generations_left(), 2), flush=True)



def pillar_v2(seed='6601', H='168', clean='0'):
    """generate-image-v2：块面草图当「形状、比例、机位」参考（正对着看，上面方顶、下面正面，没有侧面），锻造室墙后的泵当画风参考。
    80×168（最长边 86–170 一次回 4 张）。"""
    import base64, io
    import pixellab as P
    H = int(H)
    def b64(im):
        b = io.BytesIO(); im.save(b, 'PNG')
        return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}
    blk = Image.new('RGBA', (80, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(blk)
    d.rectangle((0, 0, 79, 79), fill=(117, 112, 107, 255), outline=(0, 0, 0, 255))
    d.rectangle((0, 80, 79, H - 1), fill=(61, 58, 58, 255), outline=(0, 0, 0, 255))
    for x, y in ((7, 7), (72, 7), (7, 72), (72, 72)):
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(150, 144, 138, 255), outline=(0, 0, 0, 255))
    d.rectangle((0, H - 16, 79, H - 9), fill=(87, 82, 80, 255), outline=(0, 0, 0, 255))
    blk.save(F.IMG / f'pillar_block_{H}.png')
    m = {a['id']: a for a in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    st = Image.open(ROOT / 'public' / 'assets' / m['forge_px_mach_pump' if clean == '0' else 'forge_px_wall']['path']).convert('RGBA')
    st = st.crop(st.getbbox())
    pal = F.B['ink'] + F.B['iron'] + F.COLD + F.B['rust'][:2] + ['#000000']
    body = {'description': ('a massive square crushing pillar block of rough medieval cast iron, seen straight from the front and above exactly like the '
                            'shape reference: a flat square top face with a big round rivet in each corner, and below it one wide flat front face facing '
                            'the viewer, no side faces, heavily blackened by soot and carbon stains, a riveted iron band near the bottom, dried dark '
                            'brown blood stains on the lower front face, nothing on the ground, no stripes, not glowing, 1-pixel black outline'),
            'image_size': {'width': 80, 'height': H}, 'seed': int(seed), 'no_background': True,
            'reference_images': [{'image': b64(blk), 'size': {'width': 80, 'height': H},
                                  'usage_description': 'the exact silhouette, proportions and camera angle: square top face above, flat front face below, no side faces'}],
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': pal, 'name': 'forge pillar'}}
    if clean != '0':   # 第一次满是抖点和污渍纹理：写明平涂、少色，色板限 10 色，画风参考换成干净的北墙
        body['description'] = body['description'].replace('heavily blackened by soot and carbon stains', 'dark soot-blackened iron with a few big flat carbon stains') + (
            ', clean flat shading with few colors, big simple shapes, no dithering, no noise, no grime texture, no scratches')
        body['target_palette']['max_colors'] = 10
        body['style_options']['detail'] = False
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': [80, H], 'job': jid}, {k: v for k, v in res.items() if k != 'images'}, '铁柱候选')
    for i, img in enumerate(res.get('images') or []):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(F.IMG / f'forge_pillar_v2_{seed}_{i}.png')
    print('铁柱', len(res.get('images') or []), '张', '余额差', round(before - P.generations_left(), 2), flush=True)




def anim(name='forge_press2_6903', seed='6911', frames='8', drift='0.15', pad='0'):
    """墙后冲压机逐帧动画（animate-pixminimax）：压头砸到模块上、崩几颗火星、再抬起来；机架不动。第 0 帧是原图。"""
    import base64
    import pixellab as P
    src = F.IMG / f'{name}.png'
    raw = src.read_bytes()
    if int(pad):   # 第二次整台机器还是被压扁：四周留空 + 最后一帧也是原图（一圈回到原位），模型不用为了腾地方去压机器
        import io
        im = Image.open(src).convert('RGBA')
        c = Image.new('RGBA', (im.width + 2 * int(pad), im.height + 2 * int(pad)))
        c.alpha_composite(im, (int(pad), int(pad)))
        b = io.BytesIO(); c.save(b, 'PNG'); raw = b.getvalue()
    body = {'first_frame': {'type': 'base64', 'base64': base64.b64encode(raw).decode(), 'format': 'png'},
            'description': ('only the small press head in the middle moves: it drops straight down a few pixels onto the die block, a few small '
                            'orange sparks burst out, then it rises back up to where it started. The whole machine (crosshead, columns, '
                            'base, arch) does not move, does not shrink, does not squash and keeps exactly the same size and position in every frame. '
                            'The top crossbeam with the gear stays fixed at the very top and the columns keep their full length'),
            'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': float(drift),
            'subject_description': 'a medieval cast-iron drop press machine', 'initial_pose': 'press head raised', 'view': 'high top-down',
            'direction': 'south'}
    if int(pad):
        body['last_frame'] = body['first_frame']
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    P.log_usage('/animate-pixminimax', {k: v for k, v in body.items() if k not in ('first_frame', 'last_frame')}, r, f'forge_anim_{name}_{seed}')
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = F.OUT / f'anim_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(imgs):
        b = im.get('base64') if isinstance(im, dict) else im
        (out / f'{i:02d}.png').write_bytes(base64.b64decode(b))
    print('动画', len(imgs), '帧 →', out.name, '余额差', round(before - P.generations_left(), 2), flush=True)



def pixen_belt(seed='7101'):
    """横传送带：现在的带子平铺 8 段（128 宽、周期 16）放进 128×128，用 edit-image-pixen 只改两条导轨（亮黄虚线 → 暗铸铁 + 一排铆钉），
    板条的位置和间距照旧，切回 16 宽一段还能平铺。（map-objects 起始图 ≤150 导轨整条没了、≥200 黄虚线照抄，不带起始图的板条周期 13 接不上 16 宽）"""
    import base64, io
    import pixellab as P
    src = Image.open(ROOT / 'public' / 'assets' / 'art' / 'forge' / 'forge_belt_h.png').convert('RGBA').crop((0, 0, 16, 37))
    c = Image.new('RGBA', (128, 128))
    for i in range(8):
        c.alpha_composite(src, (i * 16, 45))
    b = io.BytesIO(); c.save(b, 'PNG')
    body = {'image': {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()},
            'description': ('Repaint ONLY the two side rails of this conveyor belt: the bright yellow dashes along the top rail and along the bottom rail '
                            'become plain dark cast iron with a row of small round iron rivets (dark grey, no yellow, no stripes). Keep the belt slats, '
                            'their positions and spacing, the size and everything else exactly the same. The belt is completely solid: no holes, no see-through gaps.'),
            'seed': int(seed), 'no_background': True}
    before = P.generations_left()
    r = P.call('POST', '/edit-image-pixen', body, timeout=300)
    P.log_usage('/edit-image-pixen', {k: v for k, v in body.items() if k != 'image'}, {k: v for k, v in r.items() if k != 'image'}, f'forge_belt_h_pixen_{seed}')
    jid = r.get('background_job_id')
    res = (P.wait_job(jid, quiet=True).get('last_response') or {}) if jid else r
    img = res.get('image') or (res.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    Image.open(io.BytesIO(base64.b64decode(data))).save(F.IMG / f'forge_belt_h_pixen_{seed}.png')
    print('pixen', seed, '余额差', round(before - P.generations_left(), 2), flush=True)


# ---------------------------------------------------------------- 导出
MANIFEST = ROOT / 'public' / 'assets' / 'manifest.art.json'


def set_entry(e):
    """manifest 里同编号那一行原地换掉（没有就加在最后）；改之前重新读，只动这一行。"""
    text = MANIFEST.read_text(encoding='utf-8')
    n0 = len(json.loads(text)['assets'])
    lines = text.rstrip().split(chr(10))
    row = '    ' + json.dumps(e, ensure_ascii=False)
    hit = [i for i, ln in enumerate(lines) if f'"id": "{e["id"]}"' in ln]
    if hit:
        i = hit[0]
        lines[i] = row + (',' if lines[i].rstrip().endswith(',') else '')
    else:
        last = max(i for i, ln in enumerate(lines) if ln.strip().startswith('{'))
        if not lines[last].rstrip().endswith(','):
            lines[last] = lines[last].rstrip() + ','
        lines.insert(last + 1, row)
    out = chr(10).join(lines) + chr(10)
    n1 = len(json.loads(out)['assets'])
    MANIFEST.write_text(out, encoding='utf-8')
    print('manifest', e['id'], n0, '→', n1)


def export_strip(name, eid, fname, plo, phi, note):
    """横着平铺的条（墙顶、地板缝）：按测出来的周期切一段，锁色板，上下沿描纯黑（左右是平铺接缝，不描）。"""
    import numpy as np
    import px_forge_export as FX
    src = Image.open(F.IMG / f'{name}.png').convert('RGBA')
    a = np.asarray(src.crop(src.getbbox())).copy()
    d, per, x = FX.best_period(a, int(plo), int(phi))
    seg = a[:, x:x + per].copy()
    seg[..., 3] = np.where(seg[..., 3] > 127, 255, 0)
    seg = np.asarray(FX.snap_list(Image.fromarray(seg, 'RGBA'), FX.OBJ_PAL)).copy()
    seg[0, :, :3] = FX.BLACK
    seg[-1, :, :3] = FX.BLACK
    W, H = FX.save_sheet([Image.fromarray(seg, 'RGBA')], FX.ART / fname)
    set_entry({'id': eid, 'type': 'spritesheet', 'path': f'art/forge/{fname}', 'frameWidth': W, 'frameHeight': H, 'frames': 1,
               'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample', 'note': note.format(W=W, H=H, p=per)})
    print(eid, W, 'x', H, '周期', per, '起点', x, '差', round(d, 2))
    return seg


def export_cap(name='forge_cap4_6421'):
    export_strip(name, 'forge_px_cap', 'forge_cap.png', 14, 40,
                 '锻造室墙顶（从上往下看）{W}×{H}，横着平铺：冷钢铆钉铁板，朝场内那条边一排大铆钉 + 碳渍（2026-11-28 去掉黄黑警示条重出）。'
                 '南墙照用，东西墙代码转 90°、铆钉边朝场内。')


def export_rim(name='forge_rim2_6412'):
    export_strip(name, 'forge_px_rim', 'forge_rim.png', 12, 64,
                 '会沉的地板边 {W}×{H}（铆钉周期 {p}）：一道粗铸铁接缝，两边各一条黑缝 + 两排大铆钉，一眼看出这块地板是单独的'
                 '（2026-11-28 去掉黄黑警示条重出）。横着平铺；沿会沉的工段和中厅交界画在工段那一侧，竖边代码转 90°。')


def export_obj(name, eid, fname, origin, note):
    """单张物件：锁色板（锻造室物件色板）、外圈纯黑、裁边、过 QC，登记成 image。"""
    import px_forge_export as FX
    import px_spire_export as X
    a = X.crop(X.black_edge(X.snap(X.keyed(F.IMG / f'{name}.png'), FX.OBJ_PAL)))
    r = X.qc(a)
    if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
        raise SystemExit(f'{eid} 不过关 {r}')
    Image.fromarray(a).save(FX.ART / fname)
    h, w = a.shape[:2]
    set_entry({'id': eid, 'type': 'image', 'path': f'art/forge/{fname}', 'width': w, 'height': h, 'displayHeight': h * 2,
               'origin': list(origin), 'pixelArt': True, 'status': 'sample', 'note': note.format(w=w, h=h)})
    print(eid, w, 'x', h, r)


def export_rollers():
    export_obj('forge_roller_v2i_6901', 'forge_px_roller_v', 'forge_roller_v.png', (0.5, 0.5),
               '{w}×{h} 像素。横传送带两头的滚筒（竖着放，比带宽 37 高一点），两头是带大铆钉的铸铁支架（2026-11-28 去掉黄黑警示条，照旧图重出），锚点在中间，压在带子的尽头上')
    export_obj('forge_roller_h2i_6902', 'forge_px_roller_h', 'forge_roller_h.png', (0.5, 0.5),
               '{w}×{h} 像素。竖传送带两头的滚筒（横着放，比带宽 50 宽一点），两头是带大铆钉的铸铁支架（2026-11-28 去掉黄黑警示条，照旧图重出），锚点在中间，压在带子的尽头上')


def export_press():
    export_obj('forge_press2_6903', 'forge_px_mach_press', 'forge_mach_press.png', (0.5, 1.0),
               '{w}×{h} 像素。墙后冲压机：铸铁拱座 + 两根铆钉立柱 + 顶梁齿轮，中间螺杆压头对着模块（2026-11-28 去掉黄黑警示条重出，换成中世纪的螺旋压机）。'
               '静止一帧：逐帧动画试了 4 次，压头一砸整台机器都被压扁 8 格左右，没用。锚点底边中间')


def export_belt_h(name='forge_belt_h_pixen_7104', rail=3, rail_b=4, step=2, fps=30, pad=3, H=37):
    """横传送带：切一段 16 宽（板条周期），上下各 rail 行导轨不动，中间带面每帧往右错 step 格（周期内循环，和原来的做法一样），
    上下各垫 pad 行透明，凑回原来的 16×37、8 帧、每帧 2 格。上下沿描纯黑，左右是平铺接缝不描。"""
    import numpy as np
    import px_forge_export as FX
    import px_spire_export as X
    im = Image.open(F.IMG / f'{name}.png').convert('RGBA')
    a = np.asarray(im.crop(im.getbbox())).copy()
    a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
    d, per, x0 = FX.best_period(a, 16, 16)
    seg = np.asarray(FX.snap_list(Image.fromarray(a[:, x0:x0 + per].copy(), 'RGBA'), FX.OBJ_PAL)).copy()
    seg[0, :, :3] = FX.BLACK
    seg[-1, :, :3] = FX.BLACK
    lo, hi = rail, seg.shape[0] - rail_b
    frames = []
    for k in range(per // step):
        f = seg.copy()
        f[lo:hi] = np.roll(seg[lo:hi], k * step, axis=1)
        c = np.zeros((H, per, 4), np.uint8)              # 帧高照旧 37：上面空 pad 行，下面空剩下的
        c[pad:pad + seg.shape[0]] = f
        r = X.qc(c)
        if r['small_holes'] or r['strays'] or r['parts']:
            raise SystemExit(f'第 {k} 帧不过关 {r}')
        frames.append(Image.fromarray(c, 'RGBA'))
    W, H = FX.save_sheet(frames, FX.ART / 'forge_belt_h.png')
    set_entry({'id': 'forge_px_belt_h', 'type': 'spritesheet', 'path': 'art/forge/forge_belt_h.png', 'frameWidth': W, 'frameHeight': H,
               'frames': len(frames), 'fps': fps, 'displayHeight': H * 2, 'pixelArt': True, 'status': 'sample', 'band': [lo + pad, hi + pad],
               'note': f'锻造室传送带（横）每帧 {W}×{H}，{len(frames)} 帧一圈、每帧板条往右走 {step} 像素（{fps} 帧/秒 = 每秒 {step * fps} 美术像素 = 游戏里 '
                       f'{step * fps * 2} 像素）；上下两条暗铸铁导轨不动（2026-11-28 去掉导轨上的亮黄虚线，PixelLab 照原带子重画导轨，板条间距不变）。'
                       '顺着带子方向平铺；反方向倒着播。band = 带面占的行'})
    print('横传送带', len(frames), '帧', W, 'x', H, '周期', per, '差', round(d, 2), 'band', [lo + pad, hi + pad])


def export_terrain(src='raw/art/levelui/pixellab/terrain2_v3_9810/terrain2_v3.png'):
    pub = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px' / 'ui_lvl_terrain_2.png'
    old = Image.open(pub)
    im = Image.open(ROOT / src).convert(old.mode)
    assert im.size == old.size, (im.size, old.size)
    im.save(pub)
    m = {a['id']: a for a in json.loads(MANIFEST.read_text(encoding='utf-8'))['assets']}
    e = dict(m['ui_lvl_terrain_2'])
    e['note'] = ('第 2 关地形小图：锻造室俯视全貌，十字形五区（中厅 + 东西两翼 + 南北两条走廊，工段口是一圈粗铆钉的碳黑铸铁缝；两翼北墙熔炉口，'
                 '西翼两条传送带（素铁边），中厅一圈熔炼槽通南北，冷钢地板）。满幅长方形，放进 ui_lvl_terrain_frame 的 paint。'
                 '2026-11-28 去掉黄黑警示条：Codex 照旧图改（raw/art/levelui/codex_terrain2_v3.png）→ 裁 154×74 → PixelLab 按主菜单画风重画，tools/art/px_forge_fix.py terrain2。')
    set_entry(e)



PILLAR_NOTE = {
    'forge_pillar4_6453': ('第二关从天上砸下来的铁柱 {w}×{h}（2026-11-28 换掉固定锤子）：碳渍熏黑的粗铸铁，顶面四角铁角码 + 大铆钉，底部一圈铆钉铁箍，'
                           '正面下半截干掉的暗褐血迹；不烧红、没有警示条。一帧，锚点在底边中点。PixelLab map-objects 出的是斜 3/4 机位（看得到两个侧面）。'),
    # 2026-11-28 Jacky 定用正面机位这张：「左边那张……斜着就很奇怪，因为地下的阴影是方形的……右边那个细节更丰富，更符合我们现在的画风」
    'forge_pillar_v2_6601_1': ('第二关从天上砸下来的铁柱 {w}×{h}，正面机位（2026-11-28 Jacky 选的）：上面是顶面（第 0–{top1} 行，共 {top} 行，四角大铆钉），'
                               '下面是正面（碳渍、锈迹、划痕，底部一圈铆钉铁箍），粗铸铁，不烧红、没有警示条。一帧，锚点在底边中点。'
                               'PixelLab generate-image-v2（块面草图当形状参考）出的。'),
}


def pillar_top(a):
    """顶面有几行：顶面比正面亮得多，从上往下找第一行整行平均亮度掉到顶面的六成以下的（2026-11-28 第一次按「最暗那一行」找，落在了正面里）。"""
    op = a[..., 3] > 0
    lum = a[..., :3].astype(float) @ [0.299, 0.587, 0.114]
    rows = [lum[y, op[y]].mean() if op[y].any() else 0 for y in range(a.shape[0])]
    ref = sum(rows[5:30]) / 25
    return next(y for y in range(10, a.shape[0]) if rows[y] < ref * 0.6)


def export_pillar(name='forge_pillar_v2_6601_1'):
    """铁柱：锁色板（黑铁 + 冷钢 + 两档暗锈当干血）、外圈纯黑、裁边；一帧，锚点底边中点。不过 QC 就停下报数，不补、不换图。"""
    import px_spire_export as X
    pal = F.B['ink'] + F.B['iron'] + F.COLD + F.B['rust'][:2]
    a = X.crop(X.black_edge(X.snap(X.keyed(F.IMG / f'{name}.png'), pal)))
    r = X.qc(a)
    if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
        raise SystemExit(f'不过关 {r}')
    out = ROOT / 'public' / 'assets' / 'art' / 'forge' / 'forge_pillar.png'
    Image.fromarray(a).save(out)
    h, w = a.shape[:2]
    top = pillar_top(a)
    set_entry({'id': 'forge_px_pillar', 'type': 'image', 'path': 'art/forge/forge_pillar.png', 'width': w, 'height': h, 'displayHeight': h * 2,
               'origin': [0.5, 1.0], 'pixelArt': True, 'status': 'sample', 'note': PILLAR_NOTE[name].format(w=w, h=h, top=top, top1=top - 1)})
    print('铁柱', name, w, 'x', h, '顶面', top, '行', r)


# ---------------------------------------------------------------- 第二关小地图
LVL = ROOT / 'docs' / '调研' / '关卡选择' / '正式素材'
RAWT = ROOT / 'raw' / 'art' / 'levelui'
CODEX = Path.home() / '.claude' / 'scripts' / 'codex-image.py'
TERRAIN_PROMPT = """Attached image 1 is our current overview picture of the level THE FORGE for "Shift Knight", a 2D top-down steampunk-MEDIEVAL action game. Redraw the SAME picture: identical layout, camera, framing, pixel-art style, palette, lighting and every object in the same place.
Change ONLY this: the story is set in the middle ages (a mad medieval mechanic's castle), so there must be NO modern industrial safety markings anywhere. Remove every yellow-and-black hazard stripe:
- the borders between the central hall and the four arms become thick soot-blackened cast-iron floor seams lined with a row of big round rivets (dark iron, no yellow);
- the two conveyor belts in the west hall and the one in the south corridor keep their dark ribbed belts but get plain dark riveted iron side rails (no yellow).
Everything else stays exactly as in image 1. Full-bleed picture, no frame, no border, no text, no letters, no characters."""


def terrain2(seed='9810'):
    sys.path.insert(0, str(ROOT / 'tools'))
    import level_ui as L   # 关卡选择那套流水线（cover_fit / px），只调用不改；中间文件改放 raw/art/levelui/，不写进 docs
    L.DIR, L.INIT = RAWT, RAWT / '起始帧'
    L.INIT.mkdir(parents=True, exist_ok=True)
    RAWT.mkdir(parents=True, exist_ok=True)
    src = RAWT / 'codex_terrain2_v3.png'
    if not src.exists():
        (RAWT / 'terrain2_v3.prompt.txt').write_text(TERRAIN_PROMPT, encoding='utf-8')
        cmd = [sys.executable, str(CODEX), '--prompt', TERRAIN_PROMPT, '--out-dir', str(RAWT), '--name', 'codex_terrain2_v3',
               '--size', '1536x1024', '--model', 'gpt-6-astra', '--ref', str(LVL / 'codex_terrain2_v2.png')]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        print('Codex', r.returncode, (r.stdout + r.stderr).strip()[-200:], flush=True)
        if not src.exists():
            raise SystemExit('Codex 没出图（不改走 OpenAI API）')
    w, h = L.measure()['ui_lvl_terrain_frame']['paint'][2:]
    L.cover_fit(Image.open(src).convert('RGB'), w, h).save(L.INIT / 'terrain2_v3.png')
    L.GROUPS['terrain2_v3'] = dict(L.GROUPS['terrain2'], names=['terrain2_v3'],
                                   desc=L.GROUPS['terrain2']['desc'].replace(', yellow-and-black hazard stripes between the zones',
                                                                             ', thick riveted soot-blackened cast-iron seams between the zones'))
    assert 'hazard' not in L.GROUPS['terrain2_v3']['desc']
    L.px('terrain2_v3', int(seed))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('', [])
    if cmd == 'objs':
        pillar_block()
        print(F.do_objs(None, *args))
    elif cmd == 'export':
        for what in args:
            {'cap': export_cap, 'rim': export_rim, 'terrain': export_terrain, 'pillar': export_pillar, 'rollers': export_rollers, 'press': export_press, 'belt_h': export_belt_h}[what]()
    elif cmd == 'pixen_belt':
        for sd in args or ['7101']:
            pixen_belt(sd)
    elif cmd == 'anim':
        anim(*args)
    elif cmd == 'pillar_v2':
        pillar_v2(*args)
    elif cmd == 'bitforge':
        for sd in args or ['6501']:
            bitforge(sd)
    elif cmd == 'terrain2':
        terrain2(*args)
    else:
        raise SystemExit(__doc__)

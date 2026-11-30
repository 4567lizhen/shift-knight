"""锻造室五台机器重画成「墙的一部分」（2026-11-29 Jacky：「可以，重画」）。

起因：五台机器原来摆在墙外；搬进场地后不融（review/美术样张/俯角普查/机器融进场地_原因和办法.png）——比墙还高、斜着站、没落地、没连上。
办法：照炉口（forge_px_furnace，65×74，嵌在北墙里、正对着）的做法，把机器做成嵌在北墙里的工位：
  · 正对着画（和墙面、炉口同一个画法），机身不高过墙顶（墙面 71 + 往墙顶里探 3 = 74，和炉口一样高）；
  · 最底下可以有一截往前伸的底座（≤10 格，落在墙脚前的地板上）；
  · 冒出墙顶的烟囱、管子不画在机器里，另出一套墙顶管道件来连。

    python tools/art/px_wallmach.py ref                    # 参考图（一段墙 + 炉口）存出来看
    python tools/art/px_wallmach.py gen <名字> [种子]       # 一次 9 张候选（84×84，约 10 次）→ _rig/wallmach/gen_<名字>_<种子>_<i>.png
    python tools/art/px_wallmach.py check <名字> [种子]     # 候选一张张嵌进真墙里看（旁边是炉口和骑士）+ 质检

名字：boiler 锅炉 / pump 蒸汽泵 / press 冲压机 / crucible 坩埚 / rack 零件架。
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_mach_rig as R  # noqa: E402

ROOT = R.ROOT
ASSETS = R.ASSETS
OUT = R.RIG.OUT / 'wallmach'
FACE, CAPH, PERIOD = 71, 25, 35          # 墙面高、墙顶高、墙面一个周期（美术像素）
ABOVE = 74                               # 机身最多比墙脚高这么多（= 炉口的高度）
SIZE = 84                                # 出图画布：最长边 65–84 一次给 9 张

COMMON = (', built into a recess of a riveted steel forge wall and seen flat from the front, exactly like the furnace mouth in the reference: '
          'a wall fixture drawn as a front elevation, not turned, no side faces, framed by the same heavy blue-grey riveted steel frame with big bolts, '
          'the same height as the furnace mouth. At the very bottom a low iron plinth step sticks out toward the viewer. '
          'The fixture fills the whole image from the top edge to the bottom edge. Medieval, hand-forged, soot and rust, no stripes, no painted markings, '
          'no text, nothing outside the frame, clean flat shading with big simple shapes, 1-pixel black outline')

MODS = {
    'boiler': dict(old='forge_px_mach_tower', cn='锅炉',
                   desc='a big round riveted iron boiler tank half sunk into the wall: the bulging front of a vertical iron cylinder with three brass bands, '
                        'a small arched iron firebox door at the bottom glowing orange, a round brass pressure gauge, a brass pipe on one side, '
                        'a small pile of black coal at its foot'),
    # 9301 的写法（flywheel + fat brass cylinder + polished piston rod）被判「against policy」，没出图还扣了约 10 次；换成之前过审的词
    # 这段文字（9303）过审过；9304 换成「drum lying on its side…」又被拦，改回来
    'pump': dict(old='forge_px_mach_pump', cn='蒸汽泵',
                 desc='a medieval steam pump set into the wall: a riveted iron boiler drum with a small brass hatch on its front, '
                      'a big spoked iron flywheel beside it, a round brass pressure gauge on a pipe, small brass side pipes going up into the wall'),
    'press': dict(old='forge_px_mach_press', cn='冲压机',
                  desc='a heavy iron screw press standing in a square wall recess: two thick iron columns, a heavy top beam with a big iron screw in the middle, '
                       'a square ram block hanging under the screw, a scarred anvil block below it on the plinth'),
    'crucible': dict(old='forge_px_mach_crucible', cn='坩埚',
                     desc='a casting bay in an arched wall recess: a dark iron crucible pot hangs on two chains from a thick wooden beam and is tilted, '
                          'a thin stream of glowing orange molten metal pours from its lip into a square stone mould full of glowing molten metal at the bottom'),
    # 9301 的写法（clay jars and tools, two burlap sacks at the bottom）同样被判违规；换成之前过审的词
    'rack': dict(old='forge_px_mach_rack', cn='零件架',
                 desc='an iron shelf rack built into a wall recess: three shelves full of spare machine parts, gears and pale cream glass jars, '
                      'two brass boxes on the top shelf, a sack at each side on the floor'),
}


def wall_strip(w, floor=30):
    """一段真北墙（游戏素材原样拼）：墙顶 + 墙面 + 一条地板。返回 (图, 墙脚 y)。"""
    wall = Image.open(ASSETS / 'art/forge/forge_wall.png').convert('RGBA')
    cap = Image.open(ASSETS / 'art/forge/forge_cap.png').convert('RGBA')
    fl = Image.open(ASSETS / 'art/forge/forge_floor.png').convert('RGBA').crop((0, 0, 32, 32))
    im = Image.new('RGBA', (w, CAPH + FACE + floor), (0, 0, 0, 255))
    for x in range(0, w, 32):
        for y in range(CAPH + FACE, im.height, 32):
            im.alpha_composite(fl, (x, y))
    for i, x in enumerate(range(0, w, PERIOD)):
        im.alpha_composite(wall.crop(((i % 2) * PERIOD, 0, (i % 2) * PERIOD + PERIOD, FACE)), (x, CAPH))
    for x in range(0, w, cap.width):
        im.alpha_composite(cap, (x, 0))
    return im.crop((0, 0, w, im.height)), CAPH + FACE


def furnace():
    return Image.open(ASSETS / 'art/forge/forge_furnace.png').convert('RGBA')


def ref_image():
    """给模型看的「机位 + 材质 + 大小」参考：一段真墙，中间嵌着炉口。"""
    im, foot = wall_strip(PERIOD * 3, floor=12)
    f = furnace()
    im.alpha_composite(f, ((im.width - f.width) // 2, foot - f.height))
    return im


def gen(name, seed='9301', mode=''):
    # mode='noold'：不给旧机器的图当参考（蒸汽泵、零件架带着旧图连着两次被判 against policy；同样的文字走 map-objects 能过，所以怀疑是旧图）
    m = MODS[name]
    M = R.manifest()
    ref = ref_image()
    rc = Image.new('RGBA', (max(SIZE, ref.width), max(SIZE, ref.height)), (0, 0, 0, 0))
    rc.alpha_composite(ref, ((rc.width - ref.width) // 2, rc.height - ref.height))
    old = R.frame0(M, m['old'])
    oc = Image.new('RGBA', (max(SIZE, old.width), max(SIZE, old.height)), (0, 0, 0, 0))
    oc.alpha_composite(old, ((oc.width - old.width) // 2, oc.height - old.height))
    st = furnace()
    refs = [
        {'image': R.b64(rc), 'size': {'width': rc.width, 'height': rc.height},
         'usage_description': 'the wall of the same game with a furnace mouth built into it: match its camera exactly (a flat front elevation, no perspective, '
                              'not turned), its blue-grey riveted steel frame, its scale and its rendering. The new fixture is another bay of this same wall'},
        {'image': R.b64(oc), 'size': {'width': oc.width, 'height': oc.height},
         'usage_description': 'design only: the parts, materials and colors of this machine. It was drawn turned sideways from above: ignore its camera angle '
                              'and its tall shape, the new one is flat, frontal and no taller than the furnace mouth'},
    ]
    if mode == 'noold':
        refs = refs[:1]
    if mode == 'furn':
        # 只给炉口本身（不带墙）：带墙的参考会让它把墙顶、地板也抄进来；炉口单独一张就只剩「拱形铁框 + 里面的东西」可学
        fc = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
        fc.alpha_composite(st, ((SIZE - st.width) // 2, SIZE - st.height))
        refs = [{'image': R.b64(fc), 'size': {'width': SIZE, 'height': SIZE},
                 'usage_description': 'an existing wall fixture of the same game (a furnace mouth): the new fixture has the same arched riveted steel frame, '
                                      'the same size, the same flat front camera and the same rendering, on a transparent background. Only what is inside '
                                      'the arch is different'}]
    if mode == 'set':
        # 9303（noold）的蒸汽泵把参考图里的墙顶、地板也照抄进来了（成了「一段墙的截图」）→ 把定稿的锅炉给它看：同样的拱形铁框、同样大小，只换里面的机器
        pk = Image.fromarray(R.cut(OUT / PICKS['boiler']))
        pc = Image.new('RGBA', (max(SIZE, pk.width), max(SIZE, pk.height)), (0, 0, 0, 0))
        pc.alpha_composite(pk, ((pc.width - pk.width) // 2, pc.height - pk.height))
        refs = [refs[0], {'image': R.b64(pc), 'size': {'width': pc.width, 'height': pc.height},
                          'usage_description': 'another fixture of the same set, already finished: use the same arched riveted steel frame, the same size and the '
                                               'same rendering, with a transparent background outside the frame. Only the machine inside the arch is different'}]
    body = {'description': m['desc'] + COMMON,
            'image_size': {'width': SIZE, 'height': SIZE}, 'seed': int(seed), 'no_background': True, 'reference_images': refs,
            'style_image': {'image': R.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': R.PALETTE, 'name': 'forge wall machines'}}
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'{name} {seed} {jid}\n')
    res = R.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [SIZE, SIZE], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'嵌墙机器 {name}')
    print(name, len(imgs), '张，花了', cost, '次，余额', P.generations_left(), flush=True)


def in_wall(a, below=None, with_knight=True):
    """把一张候选嵌进一段真墙：顶对到墙面顶上 3 格（和炉口一样），多出来的部分落在墙脚前的地板上。"""
    im = Image.fromarray(a) if not isinstance(a, Image.Image) else a
    if below is None:
        below = max(0, im.height - ABOVE)
    w = im.width + 100
    strip, foot = wall_strip(w, floor=44)
    f = furnace()
    strip.alpha_composite(f, (4, foot - f.height))
    strip.alpha_composite(im, (f.width + 14, foot + below - im.height))
    if with_knight:
        k = R.frame0(R.manifest(), 'knight_px_glide_east')
        strip.alpha_composite(k, (w - k.width - 2, foot + 40 - k.height))
    return strip


def check(name, seed=None):
    import px_spire_export as X
    fs = sorted(OUT.glob(f'gen_{name}_{seed or "*"}_*.png'))
    z = 3
    cells = []
    for f in fs:
        a = R.cut(f)
        r = X.qc(a)
        bad = [k[:5] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
        lab = f.stem.replace(f'gen_{name}_', '') + f' {a.shape[1]}x{a.shape[0]}' + ('' if not bad else ' ' + ','.join(bad))
        cells.append((lab, in_wall(a)))
        print(f.name, a.shape[1], '×', a.shape[0], 'ok' if not bad else bad)
    if not cells:
        raise SystemExit('没有候选')
    cols = 3
    cw = max(c.width for _, c in cells) * z + 16
    ch = max(c.height for _, c in cells) * z + 34
    rows = (len(cells) + cols - 1) // cols
    sh = Image.new('RGBA', (cw * cols + 16, ch * rows + 16), (30, 30, 36, 255))
    d = ImageDraw.Draw(sh)
    for i, (lab, c) in enumerate(cells):
        x, y = 16 + (i % cols) * cw, 16 + (i // cols) * ch
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x, y))
        d.text((x, y + c.height * z + 6), lab, fill=(255, 225, 150))
    p = OUT / f'_check_{name}{"_" + seed if seed else ""}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size)


# ───────────────────────── 墙顶管道：一次出一整根「门」字形的管（横管 + 两头往下拐），再切成 横段 / 左拐 / 右拐，粗细自然一致 ────
# 9401 / 9402 的写法（shaped like a wide flat staple）：出来是一根直管，一头往上拐或者没有弯。换成「倒 U、像球门」的说法
PIPE = dict(size=(160, 64),
            desc='one long brass steam pipe bent into an upside-down U shape like a wide goal post, seen flat from the front: a long straight horizontal run '
                 'along the top, and at BOTH ends a round elbow bends the pipe downward into a vertical leg that reaches the bottom edge of the image. '
                 'Iron flange collars with bolts on the horizontal run and on both legs. Dull brass with soot and a little rust, medieval, hand-forged, '
                 'nothing else, flat colors, evenly lit, no cast shadow, no lighting effects')


def pipes(seed='9401'):
    """map-objects：一根「门」字形的管（约 1–2 次）。→ _rig/wallmach/pipe_<种子>.png"""
    w, h = PIPE['size']
    body = {'description': PIPE['desc'], 'image_size': {'width': w, 'height': h}, 'view': 'high top-down',
            'outline': 'single color outline', 'shading': 'medium shading', 'detail': 'high detail', 'seed': int(seed)}
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/map-objects', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'pipe {seed} {jid}\n')
    res = R.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    img = (res.get('last_response') or {}).get('image')
    if res.get('status') != 'completed' or not img:
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    data = img.get('base64') if isinstance(img, dict) else img
    Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'pipe_{seed}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/map-objects', {'name': 'pipe', 'seed': int(seed), 'size': [w, h], 'job': jid}, {'cost': cost}, '嵌墙机器 墙顶管道')
    print('pipe', seed, '花了', cost, '次，余额', P.generations_left(), flush=True)
    a = R.cut(OUT / f'pipe_{seed}.png')
    Image.fromarray(a).resize((a.shape[1] * 4, a.shape[0] * 4), Image.NEAREST).save(OUT / f'_pipe_{seed}_x4.png')
    print('→', (OUT / f'_pipe_{seed}_x4.png').relative_to(ROOT), a.shape[1], '×', a.shape[0])


# ───────────────────────── 备用路线：map-objects（当初炉口就是它出的，每张约 1–2 次）────────────────────────────────────────
# 蒸汽泵、零件架用 generate-image-v2 连着两次被判「against policy」（换了描述也一样）→ 这两台走这条路
FLAT = 'flat colors, evenly lit, no cast shadow, no lighting effects'
MO = {
    'pump': 'a medieval steam pump built into a riveted steel wall, seen from the front: a heavy arched steel frame with big bolts, inside it a riveted iron '
            'boiler drum with a small brass hatch, a big spoked iron flywheel beside it, a round brass pressure gauge, small brass pipes, '
            'nothing else, no creatures, ' + FLAT,
    'rack': 'iron storage shelves built into a riveted steel wall, seen from the front: a heavy square steel frame with big bolts, three iron shelves '
            'full of gears, spare machine parts, iron ingots and small brass boxes, nothing else, no creatures, ' + FLAT,
}


def mo(name, seed='9351', size='96', init='', strength='300'):
    w = h = int(size)
    body = {'description': MO[name], 'image_size': {'width': w, 'height': h}, 'view': 'high top-down',
            'outline': 'single color outline', 'shading': 'medium shading', 'detail': 'high detail', 'seed': int(seed)}
    if init:
        # 起始图：拿定稿的另一台（比如锅炉）垫在画布上当底，拱形铁框、画风、大小跟它走，只换框里的机器
        pk = Image.fromarray(R.cut(OUT / PICKS[init]))
        c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        c.alpha_composite(pk, ((w - pk.width) // 2, h - pk.height - 2))
        body['init_image'] = {**R.b64(c), 'format': 'png'}
        body['init_image_strength'] = int(strength)
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/map-objects', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'{name} mo{seed} {jid}\n')
    res = R.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    img = (res.get('last_response') or {}).get('image')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/map-objects', {'name': name, 'seed': int(seed), 'size': [w, h], 'job': jid}, {'cost': cost, 'ok': bool(img)}, f'嵌墙机器 {name}（map-objects）')
    if res.get('status') != 'completed' or not img:
        print('失败', name, seed, '花了', cost, json.dumps(res.get('last_response'), ensure_ascii=False)[:200])
        return
    data = img.get('base64') if isinstance(img, dict) else img
    tag = f'mo{seed}' + (f's{strength}' if init else '')
    Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{tag}_0.png')
    print(name, tag, '花了', cost, '次，余额', P.generations_left(), flush=True)



# ───────────────────────── 动画（animate-pixminimax，第 0 帧就是原图）和导出 ────────────────────────────────────────────────
# 名字 → 选中的候选。看过 _check_<名字>_<种子>.png 再填
PICKS = {
    'boiler': 'gen_boiler_9301_7.png',      # 拱形铁框里的锅炉：两块表、三道铜箍、炉门里有火、脚下一堆煤
    'press': 'gen_press_9301_5.png',        # 没有框，贴墙站：两根柱、顶梁上一个齿轮、螺杆压头对着铁砧
    'crucible': 'gen_crucible_9301_4.png',  # 拱形铁框里吊着坩埚往模子里倒铁水，底下伸出一级台阶
    'rack': 'gen_rack_9303_4.png',          # 拱形铁框里的搁板：铜盒、齿轮、罐子，脚边两个麻袋
    # 蒸汽泵：generate-image-v2 六次里四次被判 against policy（带旧图 ×2、带锅炉定稿 ×1、只带炉口 ×1），只有「只带一段墙」那次（9303）过了。
    # 那一批把墙顶、地板也画进来了：顶上一条钢罩、底下一条门槛。就用它（不裁不补），钢罩正好顶在真墙顶底下，门槛算往前伸的底座
    'pump': 'gen_pump_9303_4.png',          # 方形机位：两边铆钉钢柱，横卧的锅身 + 大飞轮 + 压力表，两根铜管往上进墙
}
# 会动的：名字 → (动画目录, 用哪几帧, 'fire' = 只换框里火色的格子、本体整个用第 0 帧)
ANIMS = {
    'crucible': ('anim_crucible_9501', [1, 2, 3, 4, 5, 6, 7, 8], 'fire'),
    # 蒸汽泵：动画把锅身重画了（第 0 帧到第 1–2 帧锅身左右挪、形状也变），第 3–8 帧之间量过只有飞轮在变（外加锅身上那块小铜盖和钢罩上一个亮点）。
    # 所以本体整个用第 5 帧，只有飞轮那一块（框，裁完以后的坐标）逐帧换——不挪、不转，轮辐是它一帧帧画出来的
    'pump': ('anim_pump_9501', [3, 4, 5, 6, 7, 8], 'box', 5, (43, 38, 72, 68)),
}
BELOW = {'crucible': 7}
# 整行裁掉的边（左, 上, 右, 下）：蒸汽泵那张最底下 7 行是模型照着参考图抄进来的一条地板（不是机器的一部分），嵌进真墙以后像一个贴上去的框，裁掉。只裁不画
TRIM = {'pump': (0, 0, 0, 7)}                     # 图最底下有几格是往前伸的底座（落在墙脚前的地板上）；没写 = 0
# 会发光的地方（图里的框 x0, y0, x1, y1）：只在框里找火色的格子。黄铜、铁锈也是暖色，不框住会被 px_kit.is_fire 算成火
GLOW = {'boiler': (38, 54, 56, 74), 'crucible': (22, 36, 58, 72)}
LIGHT = {'boiler': dict(radius=70, color='#FF9A3C', intensity=0.45), 'crucible': dict(radius=110, color='#FF9A3C', intensity=0.7)}
MOTION = {
    'crucible': 'the thin stream of molten metal keeps flowing down and flickers, small sparks jump where it lands and the glowing surface in the mould ripples; '
                'the steel arch, the wooden beam, the chains and the crucible pot stay completely still',
    'pump': 'the steam pump is running: the big spoked flywheel spins steadily; the frame, the boiler drum, the gauge and the pipes stay completely still',
}
NOTE = {
    'boiler': '嵌墙锅炉（不动）：拱形铁框里一台带三道铜箍的锅炉，两块压力表，炉门里有火，脚下一堆煤',
    'press': '嵌墙冲压机（不动）：贴墙站的螺杆压机，两根铁柱 + 顶梁，压头对着铁砧；柱子之间是透的，看得到后面的墙',
    'crucible': '嵌墙坩埚：拱形铁框里吊着坩埚往石模里倒铁水，铁水流和模子里的液面在动；底下伸出一级铁台阶',
    'rack': '嵌墙零件架（不动）：拱形铁框里三层搁板，铜盒、齿轮、罐子，脚边两个麻袋',
    'pump': '嵌墙蒸汽泵：方形机位，两边铆钉钢柱、顶上一条钢罩，里面横卧的锅身 + 大飞轮 + 压力表，两根铜管往上进墙；飞轮在转',
}


def anim(name, seed='9501', frames='8', pad='4'):
    src = OUT / PICKS[name]
    im = Image.fromarray(R.cut(src))
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': MODS[name]['desc'][:220], 'view': 'side', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {'name': name, 'seed': int(seed), 'frames': int(frames)}, {'cost': cost, 'frames': len(imgs)}, f'嵌墙机器 {name} 动画')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '花了', cost, '次' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)


def _bin(a):
    a = a.copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def _fire(a, name):
    import px_kit as K
    m = np.zeros(a.shape[:2], bool)
    if name in GLOW:
        x0, y0, x1, y1 = GLOW[name]
        m[y0:y1, x0:x1] = True
    return K.is_fire(a) & m


def frames_of(name):
    """选中的候选 → 一帧或几帧（同样大小，已经描好黑边、过了质检）。"""
    import px_spire_export as X
    import px_village as V
    base = R.cut(OUT / PICKS[name])
    if name not in ANIMS:
        fs = [base]
    else:
        folder, idx, *mode = ANIMS[name]
        first = _bin(np.asarray(Image.open(OUT / folder / '00.png').convert('RGBA')))
        ys, xs = np.where(first[..., 3] > 0)
        box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)          # 第 0 帧 = 垫了透明边的原图：按它的外框裁，每帧对得上
        f0 = first[box[1]:box[3], box[0]:box[2]]
        fs = []
        for i in idx:
            a = _bin(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')))[box[1]:box[3], box[0]:box[2]]
            if mode and mode[0] == 'fire':
                m = _fire(a, name) | (_fire(f0, name) & (a[..., 3] > 0))
                b = f0.copy()
                b[m] = a[m]
                a = b
            elif mode and mode[0] == 'box':
                bx0, by0, bx1, by1 = mode[2]
                b = _bin(np.asarray(Image.open(OUT / folder / f'{mode[1]:02d}.png').convert('RGBA')))[box[1]:box[3], box[0]:box[2]].copy()
                b[by0:by1, bx0:bx1] = a[by0:by1, bx0:bx1]
                a = b
            else:
                lab, k = V._label8(a[..., 3] > 0)
                big = max(range(1, k + 1), key=lambda q: (lab == q).sum())
                for q in range(1, k + 1):
                    if q != big:
                        a[lab == q] = 0
            a = X.black_edge(X.snap(a, R.PALETTE))
            r = X.qc(a)
            if r['small_holes'] or r['strays'] or r['parts']:
                print('  ', name, '第', i, '帧不过关，丢掉这一帧（不补）', {kk: v for kk, v in r.items() if v})
                continue
            fs.append(a)
        if len(fs) < 4:
            raise SystemExit(f'{name} 过关的帧只有 {len(fs)} 帧，换种子重出')
    if name in TRIM:
        l, t, r_, b = TRIM[name]
        fs = [X.black_edge(f[t:f.shape[0] - b, l:f.shape[1] - r_].copy()) for f in fs]
    for i, f in enumerate(fs):
        r = X.qc(f)
        if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
            raise SystemExit(f'{name} 第 {i} 帧不过关 {r}')
    return fs


def export(*names):
    """→ public/assets/art/forge/forge_wm_<名字>.png（+ _glow），manifest 加 forge_px_wm_<名字>。锚点在墙脚线中间。"""
    import px_kit as K
    art = ASSETS / 'art' / 'forge'
    entries = []
    for n in names or [k for k, v in PICKS.items() if v]:
        fs = frames_of(n)
        h, w = fs[0].shape[:2]
        below = BELOW.get(n, 0)
        Image.fromarray(np.concatenate(fs, axis=1)).save(art / f'forge_wm_{n}.png')
        e = {'id': f'forge_px_wm_{n}', 'path': f'art/forge/forge_wm_{n}.png'}
        if len(fs) > 1:
            e.update({'type': 'spritesheet', 'frameWidth': w, 'frameHeight': h, 'frames': len(fs), 'fps': 8, 'loop': True})
        else:
            e.update({'type': 'image', 'width': w, 'height': h})
        e.update({'displayHeight': h * 2, 'origin': [0.5, round((h - below) / h, 4)], 'below': below, 'pixelArt': True, 'status': 'sample'})
        note = (f'{w}×{h} 像素' + (f'，{len(fs)} 帧' if len(fs) > 1 else '') + f'。{NOTE[n]}。2026-11-29 Jacky 点头重画：嵌在北墙里、正对着（和炉口同一个画法），'
                f'不高过墙顶。锚点 = 墙脚线中间：图顶在墙脚以上 {h - below} 格' + (f'，最底下 {below} 格是往前伸的底座、落在墙脚前的地板上' if below else '') +
                '。摆法和炉口一样贴在北墙上。做法见 tools/art/px_wallmach.py')
        if n in GLOW:
            gl = []
            for f in fs:
                g = np.zeros_like(f)
                m = _fire(f, n)
                g[m] = f[m]
                gl.append(g)
            Image.fromarray(np.concatenate(gl, axis=1)).save(art / f'forge_wm_{n}_glow.png')
            ys, xs = np.where(np.any([g[..., 3] > 0 for g in gl], axis=0))
            e['light'] = {'x': int(round(xs.mean() - w / 2)), 'y': int(round(ys.mean() - (h - below))), **LIGHT[n]}
            note += '。带发光层 _glow（只有火的格子）；light 的坐标相对锚点、半径是美术像素'
            ge = {k: v for k, v in e.items() if k not in ('light', 'below')}
            ge.update({'id': e['id'] + '_glow', 'path': f'art/forge/forge_wm_{n}_glow.png',
                       'note': f'{e["id"]} 的发光层：同帧大小、帧数、帧顺序、锚点，只有火的格子，其余透明'})
        e['note'] = note
        entries.append(e)
        if n in GLOW:
            entries.append(ge)
        print(e['id'], w, '×', h, len(fs), '帧', '底座', below, 'light', e.get('light'))
    K.set_entries(entries)


# ───────────────────────── 管道件：从选中的那根「门」字形管上切三件（只切不画）────────────────────────────────────────────
PIPE_PICK = 'pipe_9411.png'            # 128×37，管身 9 格粗（含黑边），暗黄铜
PIPE_CUT = dict(x0=32, L=48, x1=97)    # 第 x0 列 = 第 x0+L 列 = 第 x1 列（量过，逐格一样）：左件 0..x0-1，横管 x0..x0+L-1（能无缝平铺），右件 x1..末尾
PIPE_ROWS = 11                         # 横管只占最上面 11 行


def pipe_parts():
    a = R.cut(OUT / PIPE_PICK)
    c = PIPE_CUT
    return {'l': a[:, :c['x0']], 'h': a[:PIPE_ROWS, c['x0']:c['x0'] + c['L']], 'r': a[:, c['x1']:]}


def pipe_run(n_tiles):
    """左件 + n 段横管 + 右件拼成一根（自查和对照图用；游戏里由代码拼）。"""
    p = pipe_parts()
    w = p['l'].shape[1] + p['h'].shape[1] * n_tiles + p['r'].shape[1]
    im = Image.new('RGBA', (w, p['l'].shape[0]), (0, 0, 0, 0))
    x = 0
    for part in [p['l']] + [p['h']] * n_tiles + [p['r']]:
        im.alpha_composite(Image.fromarray(part), (x, 0))
        x += part.shape[1]
    return im


def pipe_export():
    import px_kit as K
    art = ASSETS / 'art' / 'forge'
    p = pipe_parts()

    def leg(a):                                              # 竖腿的中线在第几列
        xs = np.where((a[PIPE_ROWS + 4:, :, 3] > 0).sum(0) > 10)[0]
        return round(float(xs.min() + xs.max() + 1) / 2, 1)
    names = {'h': '横管（能无缝平铺，左右接左件 / 右件 / 自己）', 'l': '左件：弯头 + 往下的竖腿（脚上一个法兰）', 'r': '右件：弯头 + 往下的竖腿'}
    entries = []
    for k, a in p.items():
        h, w = a.shape[:2]
        Image.fromarray(a).save(art / f'forge_pipe_{k}.png')
        note = (f'{w}×{h} 像素。墙顶管道 {names[k]}。三件同一根管上切下来的，最上面 {PIPE_ROWS} 行是横管、行对行接得上；锚点左上角。'
                '摆法：横管躺在北墙墙顶上，从一台机器（或炉口）拉到下一台，两头用左件 / 右件拐下来；竖腿要先画、机器和炉口后画，腿的下半截被铁框盖住。'
                + (f'竖腿中线在第 {leg(a)} 列，对准机器 / 炉口的中线' if k != 'h' else '') + '。做法见 tools/art/px_wallmach.py')
        entries.append({'id': f'forge_px_pipe_{k}', 'type': 'image', 'path': f'art/forge/forge_pipe_{k}.png', 'width': w, 'height': h, 'displayHeight': h * 2,
                        'origin': [0.0, 0.0], 'pixelArt': True, 'status': 'sample', 'note': note})
        print(entries[-1]['id'], w, '×', h, ('腿中线 %s' % leg(a)) if k != 'h' else '')
    K.set_entries(entries)


# ───────────────────────── 自查：一长段真墙，炉口 + 五台机器 + 管道，按游戏里的摆法拼 ────────────────────────────────────────
_FR = {}


def lineup(z=3, pipes_on=True, t=0, gap=52, save=True):
    order = ['boiler', 'furnace', 'press', 'crucible', 'furnace', 'rack', 'pump']
    ims = {}
    for n in set(order):
        if n != 'furnace' and n not in _FR:
            _FR[n] = frames_of(n)
        ims[n] = furnace() if n == 'furnace' else Image.fromarray(_FR[n][t % len(_FR[n])])
    w = sum(ims[n].width + gap for n in order) + gap
    strip, foot = wall_strip(w, floor=58)
    xs = []
    x = gap
    for n in order:
        xs.append(x + ims[n].width // 2)
        x += ims[n].width + gap
    if pipes_on:
        p = pipe_parts()
        lx, rx = 8, p['r'].shape[1] - 12                     # 竖腿中线在左件 / 右件里的列（大约）
        top = 7                                              # 管顶离墙顶上沿 7 格
        for a, b in ((0, 1), (3, 4), (5, 6)):                # 锅炉—炉口、坩埚—炉口、零件架—蒸汽泵 各拉一根
            x0, x1 = xs[a] - lx, xs[b] + (p['r'].shape[1] - rx)
            strip.alpha_composite(Image.fromarray(p['l']), (x0, top))
            xx = x0 + p['l'].shape[1]
            end = x1 - p['r'].shape[1]
            while xx < end:
                t = p['h'][:, :min(p['h'].shape[1], end - xx)]
                strip.alpha_composite(Image.fromarray(t), (xx, top))
                xx += t.shape[1]
            strip.alpha_composite(Image.fromarray(p['r']), (end, top))
    for n, cx in zip(order, xs):
        im = ims[n]
        below = BELOW.get(n, 0)
        sh = Image.new('RGBA', strip.size, (0, 0, 0, 0))     # 墙脚前一道接触影
        ImageDraw.Draw(sh).ellipse((cx - im.width // 2 - 3, foot + below - 3, cx + im.width // 2 + 3, foot + below + 5), fill=(0, 0, 0, 90))
        strip.alpha_composite(sh)
        strip.alpha_composite(im, (cx - im.width // 2, foot + below - im.height))
    k = R.frame0(R.manifest(), 'knight_px_glide_east')
    strip.alpha_composite(k, (xs[2] + 44, foot + 52 - k.height))
    out = strip.resize((strip.width * z, strip.height * z), Image.NEAREST).convert('RGB')
    if save:
        out.save(OUT / ('_lineup.png' if pipes_on else '_lineup_nopipe.png'))
        print('→', (OUT / '_lineup.png').relative_to(ROOT), out.size)
    return out, [x * z for x in xs], order


CN = {'boiler': '锅炉', 'press': '冲压机', 'crucible': '坩埚', 'rack': '零件架', 'pump': '蒸汽泵', 'furnace': '炉口（原有）'}
REVIEW = ROOT / 'review' / '美术样张' / '俯角普查'


def summary():
    """给 Jacky 的一张图：旧 / 新同一行（真游戏截图）+ 五台放大 + 说明；动图另存。"""
    import px_scene_summary as SUM
    shots = ROOT / 'raw' / 'art' / 'scene' / 'shots'
    S = SUM.Sheet()
    S.text('五台机器重画成「墙的一部分」：旧 / 新', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「可以，重画」 · 下面四张都是真游戏截图，打光、调色是游戏里真实的；新图是在浏览器里临时摆上去的，还没改代码', SUM.F_S, SUM.DIM)
    S.gap(14)
    xr = SUM.PAD + 1280 + SUM.GAP
    for la, lb, fa, fb, boxes in (
        ('旧：原来的图直接搬进场地（西翼北墙）', '新：重画后嵌在墙里（同一段墙）', 'forge_inmap_in_w.png', 'forge_wallmach_new_w.png',
         [(318, 216, 452, 372), (560, 222, 682, 372), (1000, 216, 1160, 388)]),
        ('旧：另一段（补了脚下的影子）', '新：另一段（坩埚、零件架、蒸汽泵）', 'forge_inmap_in_e.png', 'forge_wallmach_new_w3.png', None),
    ):
        y = S.y
        S.text(la, SUM.F_L, SUM.INK)
        S.y = y
        S.text(lb, SUM.F_L, SUM.GOLD, x=xr)
        a = Image.open(shots / fa).convert('RGB')
        b = Image.open(shots / fb).convert('RGB')
        if boxes:
            b = SUM.boxed(b, boxes, ['1', '2', '3'])
        S.image(a, SUM.PAD, advance=False)
        S.image(b, xr)
        if boxes:
            S.text('框出来的：1 锅炉（炉门里有火、带一盏灯）　2 冲压机（柱子之间看得到墙）　3 坩埚（铁水在流、带灯，底下伸出一级台阶）　墙顶上的铜管把机器和旁边的炉口连起来', SUM.F_S, SUM.INK)
        S.gap(8)

    S.text('五台放大（没打光的原图，放大 3 倍；和原有的炉口、骑士摆在一起比）', SUM.F_H, SUM.GOLD)
    im, xs, order = lineup(z=3, gap=40, save=False)
    y = S.y
    S.image(im, SUM.PAD)
    for n, x in zip(order, xs):
        f = SUM.F_L
        S.items.append(('t', SUM.PAD + x - int(f.getlength(CN[n])) // 2, S.y - 6, CN[n], f, SUM.DIM if n == 'furnace' else SUM.INK))
    S.y += 52
    for t, c in (
        ('· 画法：正对着，和炉口同一套铁框、砖、铆钉；高度和炉口一样，不高过墙顶。原来「比墙高、斜着站、没落地、没连上」四条都对上了。', SUM.INK),
        ('· 会动的：坩埚的铁水流和模子里的液面（8 帧）、蒸汽泵的飞轮（6 帧），都是逐帧画的，没有整块挪或转。动图另附。', SUM.INK),
        ('· 管道：一段能平铺的横管 + 左右两个带竖腿的弯头，躺在墙顶上，从一台机器拉到旁边的炉口。', SUM.INK),
        ('· 额度：这一轮我自己记的有用出图约 92 次；蒸汽泵、零件架被网站审核拦下 6 次（没出图），原因和绕法记在美术记录里。', SUM.INK),
        ('· 蒸汽泵是五台里唯一方形的机位（拱形的那几次都被拦了），顶上那条钢罩是它自带的；原图最底下抄进来的一条地板裁掉了，只裁没补。', SUM.INK),
        ('· 还要主线做：照炉口的方式把五台贴到北墙上、拉管道，旧的五张斜图停用；脚下的油渍煤堆用现成的地面零碎摆。', SUM.GOLD),
        ('· 没验证：发光层在游戏里的样子（临时摆的时候没挂上）；动画在游戏里连着播的观感（只逐帧和动图看过）。', SUM.GOLD),
    ):
        S.text(t, SUM.F_S, c, dy=4)
    out = S.render()
    REVIEW.mkdir(parents=True, exist_ok=True)
    out.save(REVIEW / '嵌墙机器_新旧对照.png', optimize=True)
    print('→', (REVIEW / '嵌墙机器_新旧对照.png').relative_to(ROOT), out.size)
    frames = [lineup(z=3, gap=40, t=t, save=False)[0] for t in range(24)]
    frames[0].save(REVIEW / '嵌墙机器_坩埚和蒸汽泵.gif', save_all=True, append_images=frames[1:], duration=125, loop=0)
    print('→', (REVIEW / '嵌墙机器_坩埚和蒸汽泵.gif').relative_to(ROOT), len(frames), '帧')


if __name__ == '__main__':
    cmd, *args = sys.argv[1:] or ['ref']
    if cmd in ('pipe_export', 'lineup', 'summary'):
        {'pipe_export': pipe_export, 'lineup': lineup, 'summary': summary}[cmd](*args)
        raise SystemExit(0)
    if cmd in ('anim', 'export'):
        {'anim': anim, 'export': export}[cmd](*args)
        raise SystemExit(0)
    if cmd == 'pipes':
        pipes(*args)
        raise SystemExit(0)
    if cmd == 'mo':
        mo(*args)
        raise SystemExit(0)
    if cmd == 'ref':
        OUT.mkdir(parents=True, exist_ok=True)
        im = ref_image()
        im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(OUT / '_ref.png')
        print('→', (OUT / '_ref.png').relative_to(ROOT), im.size)
    elif cmd == 'gen':
        gen(*args)
    elif cmd == 'check':
        check(*args)
    else:
        raise SystemExit(__doc__)

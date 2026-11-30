"""锻造室墙后的五台机器按骑士的俯角重画（2026-11-29 Jacky：「先画墙后机器」）。

原来五台都是正面立面图（看不到任何顶面），和正俯视的地板摆在一起像图纸贴在地上（俯角普查 review/美术样张/俯角普查/）。
做法照锻造室会话交过来的那套（docs/记录/美术.md「接手：按骑士俯角重画怪」）：
  45° 块面草图（管机位、剪影、比例）+ 老图（只管造型、材质）+ 正面机位铁柱（管画法）→ generate-image-v2（最长边 86–170 一次 4 张）。

    python tools/art/px_mach_rig.py sketch [名字 ...]        # 只画草图（不花次数）→ raw/art/pixellab/production/_rig/mach/<名字>_sketch.png + 总览
    python tools/art/px_mach_rig.py gen <名字> [种子]         # 出 4 张候选 → _rig/mach/gen_<名字>_<种子>_<i>.png
    python tools/art/px_mach_rig.py check <名字>              # 候选和骑士、老图同框（放大 3 倍）+ 逐张质检

名字：press 冲压机 / pump 蒸汽泵 / tower 锅炉塔 / rack 零件架 / crucible 吊车坩埚。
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
import px_camera_rig as RIG  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = RIG.OUT / 'mach'
INK = RIG.INK
B = PAL.SPEC['base']
COLD = PAL.SPEC['enemy']['cold_steel']
PALETTE = list(dict.fromkeys(['#000000'] + B['ink'] + B['iron'] + COLD + B['rust'] + B['brass'] + B['leather'][:3] + ['#b8642c', '#e09a3e', '#f0c060', '#f7e2a0']))

# 草图的颜色：正面一档、朝上的面亮一档（一眼看得出哪是顶面）
IRON, IRON_T, DARK, DARK_T = (87, 82, 80, 255), (150, 144, 138, 255), (61, 58, 58, 255), (117, 112, 107, 255)
BRASS, BRASS_T, WOOD, WOOD_T = (151, 119, 58, 255), (226, 194, 122, 255), (92, 58, 40, 255), (138, 90, 59, 255)
RUST, RUST_T, STONE, STONE_T = (92, 47, 34, 255), (158, 85, 50, 255), (78, 74, 64, 255), (127, 119, 102, 255)
MOLTEN, HOLE, CREAM = (240, 192, 96, 255), (30, 21, 23, 255), (221, 213, 200, 255)


class Rig(RIG.Rig):
    """机器用的块面：圆桶、方块可以往前排（bias，贴在别的块面上的箍、门、挡板）。"""

    def drum(self, x, y, z0, z1, rx, ry, color, top, bias=0):
        n = len(self.items)
        super().drum(x, y, z0, z1, rx, ry, color, top)
        d, f = self.items[n]
        self.items[n] = (d - bias, f)

    def box(self, x, y, z0, z1, wx, wy, color, top, bias=0):
        n = len(self.items)
        super().box(x, y, z0, z1, wx, wy, color, top)
        d, f = self.items[n]
        self.items[n] = (d - bias, f)

    def ring(self, x, y, z0, z1, rx, ry, color, body, bias=40):
        """箍在圆桶外面的一道箍：只看得到朝镜头的那半圈（上下两条边都是往下弯的弧），箍上面露出来的还是桶身（body）。"""
        bx, by = self.pt(x, y, z0)
        tx, ty = self.pt(x, y, z1)
        rv = ry * self.s

        def draw(d):
            d.chord((bx - rx - 1, by - rv - 1, bx + rx + 1, by + rv + 1), 0, 180, fill=INK)
            d.rectangle((bx - rx - 1, ty, bx + rx + 1, by), fill=INK)
            d.chord((bx - rx, by - rv, bx + rx, by + rv), 0, 180, fill=color)
            d.rectangle((bx - rx, ty, bx + rx, by), fill=color)
            d.chord((tx - rx + 1, ty - rv - 1, tx + rx - 1, ty + rv - 1), 0, 180, fill=INK)
            d.chord((tx - rx + 1, ty - rv - 2, tx + rx - 1, ty + rv - 2), 0, 180, fill=body)
        self.items.append((self.depth(x, y, (z0 + z1) / 2) - bias, draw))

    def plate(self, x, y, z0, z1, wx, color, bias=30):
        """贴在正面上的一块（门、拱洞、挡板）：只有正面，没有顶面。"""
        a, b = self.pt(x - wx / 2, y, z0), self.pt(x + wx / 2, y, z1)

        def draw(d):
            d.rectangle((a[0] - 1, b[1] - 1, b[0] + 1, a[1] + 1), fill=INK)
            d.rectangle((a[0], b[1], b[0], a[1]), fill=color)
        self.items.append((self.depth(x, y, (z0 + z1) / 2) - bias, draw))


def _rig():
    return Rig(size=240, ground=210)


def press():
    r = _rig()
    r.box(0, 0, 0, 24, 88, 36, DARK, DARK_T)                       # 铸铁拱座
    r.plate(0, -18, 0, 15, 50, HOLE)                               # 拱洞
    r.box(0, 0, 24, 37, 34, 24, IRON, IRON_T)                      # 模块
    for sx in (-32, 32):
        r.drum(sx, 0, 24, 104, 6, 6, IRON, IRON_T)                 # 两根立柱
    r.box(0, 0, 104, 118, 86, 24, DARK, DARK_T)                    # 顶梁
    for sx in (-32, 32):
        r.ball(sx, 0, 123, 5, 5, 6, IRON, IRON_T)                  # 柱头
    r.drum(0, 0, 118, 123, 11, 11, IRON, IRON_T)                   # 顶梁上的齿轮（平躺）
    r.limb((0, 0, 104), (0, 0, 70), 3, IRON)                       # 螺杆
    r.drum(0, 0, 60, 70, 13, 10, IRON, IRON_T)                     # 压头的法兰
    r.drum(0, 0, 50, 60, 6, 6, DARK, DARK_T)                       # 压头
    return r.render()


def pump():
    r = _rig()
    r.box(0, 0, 0, 3, 76, 48, RUST, RUST_T)                        # 锈铁底板
    r.drum(0, 0, 3, 40, 26, 20, IRON, IRON_T)                      # 粗底座
    r.drum(2, 0, 40, 82, 15, 13, DARK, DARK_T)                     # 锅身
    r.plate(2, -13, 52, 68, 12, BRASS)                             # 黄铜炉门
    r.drum(9, 2, 82, 126, 5, 5, IRON, IRON_T)                      # 细烟囱
    r.drum(9, 2, 126, 134, 7, 7, BRASS, BRASS_T)                   # 烟囱的黄铜帽
    r.limb((-19, 0, 40), (-19, 0, 84), 2, BRASS)                   # 表的立管
    r.ball(-19, -2, 91, 7, 3, 7, CREAM, bias=20)                   # 压力表（朝前）
    r.limb((21, 0, 40), (21, 0, 68), 2, BRASS)                     # 侧管
    return r.render()


def tower():
    r = _rig()
    r.ball(-35, -4, 5, 9, 7, 6, HOLE)                              # 左边一堆煤
    r.drum(35, -6, 0, 15, 8, 6, IRON, IRON_T)                      # 右边一只桶
    r.drum(0, 0, 0, 20, 32, 25, DARK, DARK_T)                      # 裙座
    r.drum(0, 0, 20, 34, 29, 22, DARK, DARK_T)
    r.plate(0, -25, 0, 22, 20, BRASS)                              # 拱门
    r.drum(0, 0, 34, 150, 26, 20, IRON, IRON_T)                    # 塔身
    for z in (58, 88, 118):
        r.ring(0, 0, z, z + 5, 27, 21, BRASS, IRON)                # 三道黄铜箍（只露朝前的半圈）
    r.drum(0, 0, 150, 156, 28, 21.5, DARK, DARK_T)                 # 塔顶盖
    r.drum(10, 4, 156, 184, 6, 6, IRON, IRON_T)                    # 烟囱
    r.limb((-30, 0, 60), (-30, 0, 140), 1.5, DARK)                 # 侧面的细管
    return r.render()


def rack():
    r = _rig()
    r.ball(-47, -8, 6, 6, 6, 6, WOOD, WOOD_T)                      # 两边的麻袋
    r.ball(47, -8, 6, 6, 6, 6, WOOD, WOOD_T)
    for sx in (-44, 44):
        for sy in (13, -13):
            r.limb((sx, sy, 0), (sx, sy, 92), 2, DARK)             # 四根角柱
    for i, z in enumerate((8, 34, 60, 86)):
        r.box(0, 0, z, z + 3, 88, 26, IRON, IRON_T)                # 四层搁板（每层的上面都看得到）
        for k, x in enumerate(range(-36, 40, 12)):
            if (i + k) % 4 == 3:
                continue
            if i == 0 or (i + k) % 3 == 0:
                r.drum(x, 0, z + 3, z + 17, 4.5, 4.5, CREAM, (247, 226, 160, 255))        # 罐子
            else:
                r.box(x, 0, z + 3, z + 13, 8, 8, DARK if k % 2 else BRASS, DARK_T if k % 2 else BRASS_T)   # 零件
    r.drum(18, 0, 89, 93, 11, 11, IRON, IRON_T)                    # 顶上平躺的齿轮
    r.box(36, 0, 89, 107, 12, 12, BRASS, BRASS_T)                  # 顶上的黄铜箱
    r.box(-30, 0, 89, 99, 10, 10, BRASS, BRASS_T)
    return r.render()


def crucible():
    r = _rig()
    r.box(0, 0, 0, 12, 86, 52, STONE, STONE_T)                     # 石台
    r.box(0, -8, 12, 27, 36, 24, DARK, MOLTEN)                     # 模子（顶面是铁水）
    for sx in (-35, 35):
        r.box(sx, 12, 12, 112, 7, 7, WOOD, WOOD_T)                 # 两根木柱
    r.box(0, 12, 112, 120, 88, 9, WOOD, WOOD_T)                    # 横梁
    r.limb((0, 12, 112), (0, 8, 80), 1.5, DARK)                    # 吊钩的链子
    r.drum(0, 4, 56, 76, 13, 11, DARK, MOLTEN)                     # 坩埚（口朝上，里面是铁水）
    r.limb((3, -5, 58), (2, -8, 28), 2, MOLTEN, bias=30)           # 往下倒的铁水流
    for sx in (-22, 22):
        r.limb((sx, 12, 112), (sx, 12, 72), 1, DARK)               # 两边吊着的配重
        r.ball(sx, 12, 68, 4, 4, 4, DARK)
    return r.render()


JOBS = {
    'press': dict(sketch=press, old='forge_px_mach_press', size=(96, 128), cn='冲压机',
                  desc='a medieval cast-iron screw press machine: an arched cast-iron base, two riveted columns, a heavy top beam with a flat gear lying on it, '
                       'a big screw with a flanged ram head hanging over a die block that sits on the base',
                  tops='the flat top of the base, the top of the die block, the whole top surface of the top beam and the gear lying on it'),
    'pump': dict(sketch=pump, old='forge_px_mach_pump', size=(88, 136), cn='蒸汽泵',
                 desc='a medieval steam pump: a wide riveted drum base standing on a rusty iron plate, a narrower boiler body with a small brass hatch on its front, '
                      'a thin tall smoke stack with a brass cap, a round brass pressure gauge on a pipe at the left, a small brass side pipe',
                 tops='the round top of the wide drum base as a full ellipse, the round top of the boiler body, the round top of the brass cap, the rusty floor plate'),
    'tower': dict(sketch=tower, old='forge_px_mach_tower', size=(96, 168), cn='锅炉塔',
                  desc='a tall medieval furnace tower: a tall riveted iron cylinder with three brass bands that curve downward as ellipses, a wider skirt at the '
                       'bottom with a small arched brass door, a flat round lid on top with a short chimney pipe, a thin pipe down the left side, a small '
                       'iron bucket at the right and a heap of coal at the left',
                  tops='the flat round lid on top of the tower as a full ellipse, the round top of the chimney, the open top of the bucket, the top of the skirt'),
    'rack': dict(sketch=rack, old='forge_px_mach_rack', size=(112, 104), cn='零件架',
                 desc='an iron shelf rack with four shelves full of spare machine parts and pale cream glass jars, a flat gear and two brass boxes standing on its top, '
                      'a sack at each side on the floor',
                 tops='the top surface of every shelf board with the tops of the jars and parts standing on it, the lids of the jars as small ellipses, '
                      'the top of the brass boxes'),
    'crucible': dict(sketch=crucible, old='forge_px_mach_crucible', size=(96, 128), cn='吊车坩埚',
                     desc='a medieval foundry crane: a wooden frame of two posts and a top beam standing on a stone slab, an iron crucible hanging from a chain '
                          'under the beam and pouring a thin stream of glowing amber molten iron into a mold box on the slab, two small counterweights hanging '
                          'from the beam',
                     tops='the top of the stone slab, the open mouth of the crucible with glowing molten iron inside as an ellipse, the glowing molten iron '
                          'surface inside the mold box, the top surface of the wooden beam'),
}
PRESS_PICK = 'gen_press_8801_2.png'      # 冲压机定稿（Jacky 11-29 选「甲：俯角足」；甲 1 = 这张，冷钢顶梁，过质检）
TAIL = (', the same cold blue-grey riveted steel as the design reference with a little brass, medieval, hand-forged, no stripes, no painted markings, nothing on the ground around it, '
        'clean flat shading with big simple shapes, 1-pixel black outline')


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def manifest():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def frame0(M, eid):
    e = M[eid]
    im = Image.open(ASSETS / e['path']).convert('RGBA')
    im = im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))
    return im.crop(im.getbbox())


def on_canvas(im, w, h):
    im = im.crop(im.getbbox())
    if im.width > w or im.height > h:
        raise SystemExit(f'放不下：{im.size} > {(w, h)}')
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    c.alpha_composite(im, ((w - im.width) // 2, h - im.height - 2))
    return c


def sketch(*names):
    OUT.mkdir(parents=True, exist_ok=True)
    M = manifest()
    tiles = []
    for n in names or JOBS:
        j = JOBS[n]
        s = j['sketch']()
        s = s.crop(s.getbbox())
        s.save(OUT / f'{n}_sketch.png')
        old = frame0(M, j['old'])
        print(n, '草图', s.size, '老图', old.size, '画布', j['size'])
        z = 3
        t = Image.new('RGBA', ((old.width + s.width) * z + 36, max(old.height, s.height) * z + 24), (74, 79, 96, 255))
        t.alpha_composite(old.resize((old.width * z, old.height * z), Image.NEAREST), (12, t.height - 12 - old.height * z))
        t.alpha_composite(s.resize((s.width * z, s.height * z), Image.NEAREST), (24 + old.width * z, t.height - 12 - s.height * z))
        tiles.append(t)
    W = sum(t.width + 12 for t in tiles)
    H = max(t.height for t in tiles)
    sh = Image.new('RGBA', (W, H), (24, 22, 28, 255))
    x = 0
    for t in tiles:
        sh.alpha_composite(t, (x, H - t.height))
        x += t.width + 12
    sh.convert('RGB').save(OUT / '_sketches.png')
    print('→', (OUT / '_sketches.png').relative_to(ROOT), sh.size)


def wait(jid, miss_limit=30):
    """等任务做完；网站刚恢复时查任务偶尔回 404 / 5xx，隔几秒再查，连着 miss_limit 次都查不到才算丢了。"""
    import time
    miss = 0
    while True:
        try:
            r = P.call('GET', f'/background-jobs/{jid}')
            miss = 0
            if r.get('status') in ('completed', 'failed'):
                return r
        except P.ApiError as e:
            miss += 1
            if miss >= miss_limit:
                raise SystemExit(f'任务 {jid} 查不到了（{e.code}）')
        time.sleep(6)


def gen(name, seed='8801', mode=''):
    j = JOBS[name]
    w, h = j['size']
    M = manifest()
    sk = on_canvas(j['sketch'](), w, h)
    old = on_canvas(frame0(M, j['old']), w, h)                    # 参考图都和画布一样大
    st = frame0(M, 'forge_px_pillar')
    refs = [
        {'image': b64(sk), 'size': {'width': w, 'height': h},
         'usage_description': 'the exact camera angle, silhouette and proportions. The camera looks down at 45 degrees from the front; the lighter areas are '
                              'surfaces that face up and must stay visible; round parts show their tops as ellipses'},
        {'image': b64(old), 'size': {'width': old.width, 'height': old.height},
         'usage_description': 'design only: the materials, colors, parts and details of this machine. It was drawn flat from the front: ignore its camera angle'},
    ]
    # 第一次（8801）俯角对了，但四张都把机器左右转了个角度、露出侧面（像等距视角）。Jacky 11-29 选了这种（「甲：俯角足」），默认就出这种；
    # mode='front' = 第二次（8802）的写法：写明正对着、左右对称 → 俯角掉回平视，留着只为对照，别用
    front = ('. The machine faces the viewer straight on, perfectly left-right symmetrical like the shape reference: we see only its front faces and its '
             'top faces, it is not turned sideways') if mode == 'front' else ''
    if mode == '' and name != 'press':
        # 另外四台：把定稿的冲压机也给它看，机位、转的角度、画法都跟它一样（一套机器摆在一起要像一套）
        pr = on_canvas(Image.fromarray(cut(OUT / PRESS_PICK)), max(w, 96), max(h, 128))
        refs.append({'image': b64(pr), 'size': {'width': pr.width, 'height': pr.height},
                     'usage_description': 'another machine of the same set, already finished: match its camera angle (looking down at 45 degrees), the way it '
                                          'is turned, and its rendering. Ignore what machine it is'})
        st = pr.crop(pr.getbbox())
    body = {'description': j['desc'] + ', seen from above at a 45 degree camera angle exactly like the shape reference: we look down on it, so we clearly see '
                           + j['tops'] + ', and everything that stands upright looks shorter' + front + TAIL,
            'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True, 'reference_images': refs,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': PALETTE, 'name': 'forge machines'}}
    if mode == 'oblique':
        # 第二次（8802）写了「正对着、左右对称」→ 侧面没了，但俯角也掉回了正面立面（和老图一样）。
        # 这一版：不给老图当参考（它是正面立面，会把机位拉回去），改给铁柱当「机位的例子」（上面是顶面、下面是正面、没有侧面），老图只当画风图
        pil = on_canvas(st, max(w, st.width), max(h, st.height))
        refs = [refs[0],
                {'image': b64(pil), 'size': {'width': pil.width, 'height': pil.height},
                 'usage_description': 'an existing object of the same game drawn from the exact camera we need: its flat top face is drawn above and its front '
                                      'face below it, with no side faces. Draw the machine from this same camera. Ignore what the object is'}]
        body['reference_images'] = refs
        body['description'] = (j['desc'] + ', drawn from the same high camera as the two references, looking down at 45 degrees: every part shows its top face '
                               'above its front face and no side faces, so we clearly see ' + j['tops'] + ', and everything that stands upright looks shorter' + TAIL)
        old_st = frame0(M, j['old'])
        body['style_image'] = {'image': b64(old_st), 'size': {'width': old_st.width, 'height': old_st.height}}
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:      # 任务号先记下来：网站抖的时候查任务会回 404，记了才取得回
        f.write(f'{name} {seed} {jid}\n')
    res = wait(jid) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [w, h], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'墙后机器俯角重画 {name}')
    print(name, len(imgs), '张，花了', cost, '次，余额', P.generations_left(), flush=True)


def cut(path):
    """候选 → 透明度一刀切、去掉 ≤3 格散点、裁到外框、外圈纯黑。"""
    import px_spire_export as X
    import px_village as V
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    return X.black_edge(X.crop(a))


def check(name):
    """候选和骑士、老图同框（同样放大、脚底对齐）+ 质检，自己先看俯角对不对。"""
    import px_spire_export as X
    M = manifest()
    j = JOBS[name]
    knight = frame0(M, 'knight_px_glide_east')
    old = frame0(M, j['old'])
    fs = sorted(OUT.glob(f'gen_{name}_*.png'))
    z = 3
    cells = [('骑士', knight), ('老图', old)]
    for f in fs:
        a = cut(f)
        r = X.qc(a)
        bad = [k[:5] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
        cells.append((f.stem.replace(f'gen_{name}_', '') + (' ok' if not bad else ' ' + ','.join(bad)), Image.fromarray(a)))
        print(f.name, a.shape[1], '×', a.shape[0], 'ok' if not bad else r)
    W = sum(c.width * z + 16 for _, c in cells) + 16
    H = max(c.height for _, c in cells) * z + 44
    sh = Image.new('RGBA', (W, H), (74, 79, 96, 255))
    d = ImageDraw.Draw(sh)
    x = 16
    for lab, c in cells:
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x, H - 30 - c.height * z))
        d.text((x, H - 24), lab, fill=(255, 225, 150))
        x += c.width * z + 16
    sh.convert('RGB').save(OUT / f'_check_{name}.png')
    print('→', (OUT / f'_check_{name}.png').relative_to(ROOT), sh.size)


# ───────────────────────── 会动的两台：从选中的那张直接出动作（不建角色），drift 0 把颜色锁回第 0 帧 ─────────────────────────
MOTION = {
    'pump': 'the steam pump is running: the thin smoke stack and its brass cap slide up and down a little like a piston, and a small puff of white steam '
            'bursts out of the brass cap and fades away; the wide drum base, the boiler body and the floor plate stay completely still',
    # 第一次写「往下倒、一明一暗」：坩埚真的歪过去倒了，铁水从琥珀色一路变到橙红、发白，链子那边每帧多出十来个小洞 → 只写液面的动作，不写颜色
    'crucible': 'the surface of the molten iron in the mold box ripples slowly and small bubbles rise and pop on it; the wooden frame, the hanging crucible, '
                'the chains and the stone slab stay completely still',
}


def anim(name, src, seed='8901', frames='8', pad='6'):
    """animate-pixminimax：第 0 帧就是原图，俯角保得住。四周垫 pad 格透明（蒸汽要往上冒）。→ _rig/mach/anim_<名字>_<种子>/NN.png"""
    j = JOBS[name]
    im = Image.open(src).convert('RGBA')
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[name], 'subject_description': j['desc'][:220], 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = P.wait_job(r['background_job_id'], quiet=True) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/animate-pixminimax', {'name': name, 'seed': int(seed), 'frames': int(frames)}, {'cost': cost, 'frames': len(imgs)}, f'墙后机器俯角重画 {name} 动画')
    print('动画', len(imgs), '帧 →', out.relative_to(ROOT), '花了', cost, '次', flush=True)


# ───────────────────────── 导出：换掉 public/assets/art/forge/forge_mach_<名字>.png，改 manifest 那一行 ─────────────────────────
# 名字 → 选中的候选（静止的写一张图；会动的写动画目录和要用的帧）。看过 _check_<名字>.png 再填
PICKS = {
    'press': 'gen_press_8801_2.png',                       # 甲 1（Jacky 11-29 选「甲：俯角足」）
    'pump': ('anim_pump_8901', [5, 6, 7, 8, 1, 2, 3, 4]),  # 底图 gen_pump_8811_2；第 0 帧是原图。从落稳的那帧起播，喷汽放在循环后半（2、3 两帧过不了质检会被丢掉）
    'tower': 'gen_tower_8811_2.png',
    'rack': 'gen_rack_8811_0.png',
    'crucible': ('anim_crucible_8903', [1, 2, 3, 4, 5, 6, 7, 8], 'fire'),   # 底图 gen_crucible_8811_2
}
NOTE = {
    'press': '墙后冲压机：铸铁拱座 + 两根铆钉立柱 + 顶梁，螺杆压头对着模块。静止一帧',
    'pump': '墙后蒸汽泵：粗底座 + 锅身 + 细烟囱，烟囱上下动、顶上冒一口汽',
    'tower': '墙后锅炉塔（不动）：带三道黄铜箍的高铁筒，底下拱门',
    'rack': '墙后零件架（不动）：四层搁板，罐子和机器零件',
    'crucible': '墙后吊车坩埚：木架吊着坩埚往模子里倒铁水，铁水流一闪一闪、模子里冒泡',
}


def export(*names):
    """选中的候选 → 抠图、外圈纯黑、过质检 → 换掉游戏里的图。老图先存一份到 _rig/mach/old/（对照图用）。"""
    import shutil
    import px_kit as K
    import px_spire_export as X
    M = manifest()
    art = ASSETS / 'art' / 'forge'
    (OUT / 'old').mkdir(parents=True, exist_ok=True)
    entries = []
    for n in names or PICKS:
        pk = PICKS[n]
        eid = JOBS[n]['old']
        e = dict(M[eid])
        keep = OUT / 'old' / Path(e['path']).name
        if not keep.exists():
            shutil.copy(ASSETS / e['path'], keep)
            (OUT / 'old' / (Path(e['path']).stem + '.json')).write_text(json.dumps(M[eid], ensure_ascii=False), encoding='utf-8')
        if isinstance(pk, str):
            frames = [cut(OUT / pk)]
        else:
            import px_village as V
            folder, idx = pk[0], pk[1]
            raw = []
            first = None
            for i in idx:
                a = np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA')).copy()
                a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
                a[a[..., 3] == 0] = 0
                if len(pk) > 2 and pk[2] == 'fire':
                    # 只换铁水：本体整个用第 0 帧（原图，过了质检），只有铁水颜色的格子取这一帧的。
                    # 原因：动画把细链子重画了一遍，每帧多出十来个 1 格的小洞，过不了质检；而会动的本来就只有铁水
                    if first is None:
                        first = np.asarray(Image.open(OUT / folder / '00.png').convert('RGBA')).copy()
                        first[..., 3] = np.where(first[..., 3] >= 128, 255, 0)
                        first[first[..., 3] == 0] = 0
                    m = K.is_fire(a) | (K.is_fire(first) & (a[..., 3] > 0))
                    b = first.copy()
                    b[m] = a[m]
                    a = b
                lab, k = V._label8(a[..., 3] > 0)
                big = max(range(1, k + 1), key=lambda q: (lab == q).sum())
                for q in range(1, k + 1):                      # 一帧只留一整块：飘走的蒸汽小团去掉
                    if q != big:
                        a[lab == q] = 0
                a = X.snap(a, PALETTE)                         # 锁回色板（动画帧的颜色会漂）
                r = X.qc(X.black_edge(a))
                if r['small_holes'] or r['strays'] or r['parts']:
                    print('  ', n, '第', i, '帧不过关，丢掉这一帧（不补）', {kk: v for kk, v in r.items() if v})
                    continue
                raw.append(a)
            if len(raw) < 6:
                raise SystemExit(f'{n} 过关的帧只有 {len(raw)} 帧，换种子重出')
            ys, xs = np.where(np.any([f[..., 3] > 0 for f in raw], axis=0))
            frames = [X.black_edge(f[ys.min():ys.max() + 1, xs.min():xs.max() + 1]) for f in raw]
        for i, f in enumerate(frames):
            r = X.qc(f)
            if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
                raise SystemExit(f'{n} 第 {i} 帧不过关 {r}')
        h, w = frames[0].shape[:2]
        Image.fromarray(np.concatenate(frames, axis=1)).save(art / Path(e['path']).name)
        note = (f'{w}×{h} 像素' + (f'，{len(frames)} 帧' if len(frames) > 1 else '') + f'。{NOTE[n]}。2026-11-29 按骑士的俯角重画（约 45°：看得到顶面，'
                '竖着的东西压短），原来是正面立面图；做法见 tools/art/px_mach_rig.py。锚点底边中间')
        for k in ('width', 'height', 'frameWidth', 'frameHeight', 'frames', 'fps', 'loop', 'type'):
            e.pop(k, None)
        if len(frames) > 1:
            e.update({'type': 'spritesheet', 'frameWidth': w, 'frameHeight': h, 'frames': len(frames), 'fps': 8, 'loop': True})
        else:
            e.update({'type': 'image', 'width': w, 'height': h})
        e.update({'displayHeight': h * 2, 'origin': [0.5, 1.0], 'note': note})
        e = {k: e[k] for k in ('id', 'type', 'path', 'width', 'height', 'frameWidth', 'frameHeight', 'frames', 'fps', 'loop', 'displayHeight', 'origin',
                               'pixelArt', 'status', 'note') if k in e}
        entries.append(e)
        print(eid, w, '×', h, len(frames), '帧')
    K.set_entries(entries)


def inside():
    """2026-11-29 Jacky：「不要把这些机械放到地图外面，先把这些机械放到地图里」。
    美术这边能备的：给五台机器在 manifest 里补上落脚范围 ground（接地影子、以后要挡路也用得上）和灯 light（坩埚的铁水、锅炉塔的炉门），
    再拼一张「墙外 / 墙内」的对照图。真正摆进场地要改 src/game/forgeLevel.ts 的 placeMachines，是主线的活。"""
    import px_kit as K
    import px_scene_summary as SUM
    M = manifest()
    entries = []
    for n, j in JOBS.items():
        e = dict(M[j['old']])
        im = Image.open(ASSETS / e['path']).convert('RGBA')
        w, h = e.get('frameWidth', im.width), e.get('frameHeight', im.height)
        a = np.asarray(im.crop((0, 0, w, h)))
        # 落脚范围：这几台是斜着站的，最底下几行只有靠前那只脚，所以按底部两成的左右范围量（px_village.ground_of 只看最底下 7 行，会偏到一只脚上）
        m = a[..., 3] > 0
        rows = np.where(m.any(1))[0]
        yt, yb = int(rows[0]), int(rows[-1])
        xs = np.where(m[int(yb - (yb - yt) * 0.2):yb + 1].any(0))[0]
        rx = (int(xs.max()) + 1 - int(xs.min())) / 2
        ry = min(round(rx * 0.3), 14)
        e['ground'] = [round((int(xs.min()) + int(xs.max()) + 1) / 2, 1), float(yb + 1 - ry), round(rx, 1), float(ry)]
        if n == 'crucible':
            ys, xs = np.where(K.is_fire(a))
            e['light'] = {'x': int(round(xs.mean() - w / 2)), 'y': int(round(ys.mean() - h)), 'radius': 110, 'color': '#FF9A3C', 'intensity': 0.7}
        if n == 'tower':
            e['light'] = {'x': 18, 'y': -17, 'radius': 85, 'color': '#FF9A3C', 'intensity': 0.5}      # 炉门
        if '放进场地' not in e['note']:
            e['note'] += ('。2026-11-29 Jacky：这些机器不要摆在地图外面，放进场地里——ground = 落脚的椭圆 [cx, cy, rx, ry]（图里的像素坐标，接地影子用）；'
                          '带 light 的是会发光的（坐标相对锚点、半径是美术像素，提议）')
        entries.append(e)
        print(j['old'], 'ground', e['ground'], 'light', e.get('light'))
    K.set_entries(entries)
    # 对照图：左 = 现在（北墙后面，场地外），右 = 提议（贴着北墙站在场地里）。右边是拼图：把截图里墙后的机器盖掉，再把机器贴到墙脚前的地板上
    shots = ROOT / 'raw' / 'art' / 'scene' / 'shots'
    S = SUM.Sheet()
    S.text('墙后的机器放进场地里：现在 / 提议', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · Jacky：「不要把这些机械放到地图外面，先把这些机械放到地图里」 · 右边是拼图（光照是估的），真正摆进去要主线改代码', SUM.F_S, SUM.DIM)
    S.gap(18)
    for shot, plan, title in (('world_forge_northrow_after.png', [('pump', 300), ('tower', 485), ('press', 1085)], '西翼北墙'),
                              ('world_forge_northrow2_after.png', [('rack', 150), ('crucible', 380), ('press', 960), ('tower', 1160)], '东翼北墙')):
        now = Image.open(shots / shot).convert('RGB')
        mock = now.copy()
        clean = now.crop((1090, 0, 1210, 296)) if 'row_' in shot else now.crop((250, 0, 340, 296))      # 墙后一段没有机器的暗地板
        for x in range(0, 1280, clean.width):
            mock.paste(clean, (x, 0))
        for n, x in plan:
            e = M[JOBS[n]['old']]
            im = Image.open(ASSETS / e['path']).convert('RGBA')
            f = im.crop((0, 0, e.get('frameWidth', im.width), e.get('frameHeight', im.height)))
            f = f.crop(f.getbbox())
            t = f.resize((f.width * 2, f.height * 2), Image.NEAREST)
            a = np.asarray(t).astype(float)
            d = abs(x - 640) / 640
            a[..., :3] *= (0.78 - 0.42 * min(1.0, d * 1.3)) * np.array([1.0, 0.93, 0.9]) if d < 0.5 else (0.78 - 0.42 * min(1.0, d * 1.3)) * np.array([0.82, 0.88, 1.1])
            t = Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
            foot = 548
            sh_ = Image.new('RGBA', (t.width + 20, 22), (0, 0, 0, 0))
            ImageDraw.Draw(sh_).ellipse((0, 0, t.width + 19, 21), fill=(0, 0, 0, 110))
            mock.paste(sh_, (x - t.width // 2 - 10, foot - 14), sh_)
            mock.paste(t, (x - t.width // 2, foot - t.height), t)
        S.text(title + '    左 = 现在：机器站在北墙后面，场地外｜右 = 提议：贴着北墙站在场地里（拼图）', SUM.F_L, SUM.INK)
        S.image(now, SUM.PAD, advance=False)
        S.image(mock, SUM.PAD + 1280 + SUM.GAP)
    S.text('提议的摆法（等你和主线定）', SUM.F_H, SUM.GOLD)
    for t in ('· 贴着各厅的北墙内侧站一排，东西墙内侧隔一段放一台；避开炉口、传送带、拉杆、蒸汽口和铁水槽。',
              '· 按脚底排前后（骑士走到机器北边会被它挡住），脚下带接地影子；坩埚和锅炉塔带一盏暖光。',
              '· 机器比骑士高两三倍，贴墙放不占中间打架的地方；放中间会挡视线。',
              '· 素材这边已备好：五台都在 manifest 里补了落脚范围和灯。真正摆进去是主线改 placeMachines。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = ROOT / 'review' / '美术样张' / '俯角普查' / '墙后机器_放进场地_提议.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)


def choice():
    """冲压机两种画法请 Jacky 选：甲 = 俯角足但机器斜着摆（露侧面），乙 = 正对镜头但俯角浅。一张图：单件并排 + 摆进实拍里的样子（拼图）。"""
    import px_scene_summary as SUM
    M = manifest()
    knight = frame0(M, 'knight_px_glide_east')
    old = frame0(M, 'forge_px_mach_press')
    sk = press()
    sk = sk.crop(sk.getbbox())
    A = [Image.fromarray(cut(OUT / f)) for f in ('gen_press_8801_2.png', 'gen_press_8801_1.png')]
    Bc = [Image.fromarray(cut(OUT / f)) for f in ('gen_press_8803_1.png', 'gen_press_8803_2.png')]
    Cc = [Image.fromarray(cut(OUT / 'gen_press_8802_0.png'))]
    S = SUM.Sheet()
    S.text('墙后冲压机按骑士俯角重画：两种画法，请你选一种', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 还没换进游戏、没提交 · 选定以后另外四台（泵、锅炉塔、零件架、坩埚）照同一种画', SUM.F_S, SUM.DIM)
    S.gap(18)
    S.text('① 单件对照（都放大 3 倍、脚底对齐）', SUM.F_H, SUM.GOLD)
    z = 3
    groups = [('参照：骑士、老图（正面立面）、45° 草图、游戏里现有的箱子（斜着摆）、你选过的铁柱（正对着摆）',
               [('骑士', knight), ('老图', old), ('草图', sk), ('箱子', frame0(M, 'prop_px_crate')), ('铁柱', frame0(M, 'forge_px_pillar'))], (74, 79, 96)),
              ('甲：俯角足（看得到顶梁和底座的上面），但机器斜着摆、露出侧面', [('甲 1', A[0]), ('甲 2', A[1])], (60, 86, 70)),
              ('乙：正对镜头、左右对称，但俯角浅（顶面只露一条边）', [('乙 1', Bc[0]), ('乙 2', Bc[1])], (92, 78, 56)),
              ('丙（不用）：写明「正对、对称」后俯角掉回平视，和老图一样', [('丙', Cc[0])], (86, 60, 60))]
    for title, cells, bg in groups:
        H = max(c.height for _, c in cells) * z + 60
        Wd = sum(c.width * z + 40 for _, c in cells) + 20
        row = Image.new('RGBA', (Wd, H), bg + (255,))
        x = 20
        labs = []
        for lab, c in cells:
            row.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x, H - 12 - c.height * z))
            labs.append((x, lab))
            x += c.width * z + 40
        S.text(title, SUM.F_L, SUM.INK)
        y0 = S.y
        S.image(row)
        for x, lab in labs:
            S.items.append(('t', SUM.PAD + x, y0 + 6, lab, SUM.F_S, (255, 225, 150)))
    S.gap()
    # 摆进实拍：把截图里老冲压机那块换成空地，再把候选按原来的落脚点贴上去，压到和周围一样暗
    shot = Image.open(ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'world_forge_northwall2.png').convert('RGB')
    box = (0, 520, 196, 720)
    olds = np.asarray(shot.crop((16, 560, 166, 716))).astype(float)
    ref = np.asarray(old.convert('RGB').resize((old.width * 2, old.height * 2), Image.NEAREST)).astype(float)
    k = float(np.clip(olds.mean() / max(1.0, ref.mean()), 0.15, 1.0))                 # 截图里那台比原图暗多少
    clean = shot.crop((0, 350, 196, 540))                                             # 上面一段没东西的暗地板
    S.text('② 摆进游戏实拍里看（拼图：把截图里的老冲压机换掉，压到和周围一样暗；不是真截图）。放大 2 倍', SUM.F_H, SUM.GOLD)
    tiles = []
    for lab, c in (('现在（老图）', old), ('甲 1', A[0]), ('甲 2', A[1]), ('乙 1', Bc[0]), ('乙 2', Bc[1])):
        im = shot.copy()
        if c is not None:                                  # 截图里那台下半截出了画面：老图也照同样的落脚点整台贴一遍，好比
            im.paste(clean.crop((0, 0, 196, 190)), (0, 530))
            t = c.resize((c.width * 2, c.height * 2), Image.NEAREST)
            a = np.asarray(t).astype(float)
            a[..., :3] *= k
            t = Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
            im.paste(t, (91 - t.width // 2, 716 - t.height), t)
        crop = im.crop((0, 400, 420, 720))
        tiles.append((lab, crop.resize((crop.width * 2, crop.height * 2), Image.NEAREST)))
    x = SUM.PAD
    y0 = S.y
    for lab, t in tiles:
        if x + t.width > SUM.W - SUM.PAD:
            x = SUM.PAD
            y0 += t.height + 60
        S.items.append(('t', x, y0, lab, SUM.F_L, SUM.INK))
        S.items.append(('i', x, y0 + 44, t))
        x += t.width + 20
    S.y = y0 + tiles[0][1].height + 70
    S.text('怎么选', SUM.F_H, SUM.GOLD)
    for t in ('· 甲：俯角和骑士、箱子一致（箱子本来也是斜着摆、露侧面的），但机器不和墙平行。',
              '· 乙：和墙平行、和铁柱一个摆法，但俯角比骑士浅不少，只比老图好一点。',
              '· 我试过让它「既正对、又 45°」：三批里做不到，一写正对俯角就掉（丙）。到这里冲压机花了 30 次 PixelLab。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = ROOT / 'review' / '美术样张' / '俯角普查' / '冲压机_两种画法_请选.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)


def summary():
    """一图看完：① 每台 骑士 | 老图 | 草图 | 新图 同一行 ② 游戏里实拍前后（同一位置）③ 会动的两台逐帧 ④ 没做的。"""
    import px_scene_summary as SUM
    M = manifest()
    knight = frame0(M, 'knight_px_glide_east')
    S = SUM.Sheet()
    done = [n for n in JOBS if (OUT / 'old' / Path(M[JOBS[n]['old']]['path']).name).exists()]
    S.text('第二关墙后的机器：按骑士的俯角重画，一图看完', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 没提交 · 已换进游戏的：' + '、'.join(JOBS[n]['cn'] for n in done) + '。标准：地板 90° 俯视、东西约 45°（看得到顶面，竖着的压短）',
           SUM.F_S, SUM.DIM)
    S.gap(18)
    S.text('① 新旧对照：每行一台，从左到右 = 骑士（比俯角）｜老图（正面立面）｜45° 块面草图（定机位）｜新图。都放大 3 倍、脚底对齐', SUM.F_H, SUM.GOLD)
    z = 3
    for n in done:
        j = JOBS[n]
        old = Image.open(OUT / 'old' / Path(M[j['old']]['path']).name).convert('RGBA')
        oe = json.loads((OUT / 'old' / (Path(M[j['old']]['path']).stem + '.json')).read_text(encoding='utf-8'))
        old = old.crop((0, 0, oe.get('frameWidth', old.width), oe.get('frameHeight', old.height)))
        old = old.crop(old.getbbox())
        sk = j['sketch']()
        sk = sk.crop(sk.getbbox())
        new = frame0(M, j['old'])
        cells = [('骑士', knight), ('老图', old), ('草图', sk), ('新图', new)]
        H = max(c.height for _, c in cells) * z + 24
        Wd = sum(c.width * z + 40 for _, c in cells) + 20
        row = Image.new('RGBA', (Wd, H), (74, 79, 96, 255))
        x = 20
        xs = []
        for lab, c in cells:
            row.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x, H - 12 - c.height * z))
            xs.append((x, lab))
            x += c.width * z + 40
        S.text(f'{j["cn"]}    老图 {old.width}×{old.height} → 新图 {new.width}×{new.height}', SUM.F_L, SUM.INK)
        y0 = S.y
        S.image(row)
        for x, lab in xs:
            S.items.append(('t', SUM.PAD + x, y0 + 4, lab, SUM.F_S, (255, 225, 150)))
    S.gap()
    shots = ROOT / 'raw' / 'art' / 'scene' / 'shots'
    if (shots / 'world_forge_northrow_after.png').exists():
        S.text('② 游戏里实拍（之后）：北墙后面那一排，五台都在。左 = 西翼，右 = 东翼；没画界面；黄框放大 2 倍', SUM.F_H, SUM.GOLD)
        s1, s2 = Image.open(shots / 'world_forge_northrow_after.png'), Image.open(shots / 'world_forge_northrow2_after.png')
        b1 = [(170, 56, 366, 304), (480, 50, 690, 304), (862, 16, 1064, 304)]
        b2 = [(650, 50, 870, 304), (1040, 110, 1262, 304)]
        S.image(SUM.boxed(s1, b1, 'ABC'), SUM.PAD, advance=False)
        S.image(SUM.boxed(s2, b2, 'DE'), SUM.PAD + 1280 + SUM.GAP)
        x = SUM.PAD
        hh = 0
        for im, b, lab in ((s1, b1[0], 'A 蒸汽泵'), (s1, b1[1], 'B 冲压机'), (s1, b1[2], 'C 锅炉塔'), (s2, b2[0], 'D 吊车坩埚'), (s2, b2[1], 'E 零件架')):
            zi = SUM.zoom(im, b, 2, lab)
            S.image(zi, x, advance=False)
            x += zi.width + 14
            hh = max(hh, zi.height)
        S.y += hh + 30
    if (shots / 'world_forge_west_after.png').exists():
        S.text('③ 游戏里实拍（西墙外）：左 = 之前，右 = 之后，同一位置同一帧；黄框放大 2 倍', SUM.F_H, SUM.GOLD)
        S.text('之前那张是调色接进游戏前截的，所以整体颜色也不一样；只看机器本身。B 那台下半截出了画面。', SUM.F_S, SUM.DIM)
        bf, af = Image.open(shots / 'world_forge_northwall2.png'), Image.open(shots / 'world_forge_west_after.png')
        boxes = [(0, 40, 196, 344), (0, 520, 196, 720)]
        S.image(SUM.boxed(bf, boxes, 'AB'), SUM.PAD, advance=False)
        S.image(SUM.boxed(af, boxes, 'AB'), SUM.PAD + 1280 + SUM.GAP)
        x = SUM.PAD
        hh = 0
        for b, nm in zip(boxes, 'AB'):
            for im, lab in ((bf, f'{nm} 之前'), (af, f'{nm} 之后')):
                zi = SUM.zoom(im, b, 2, lab)
                S.image(zi, x, advance=False)
                x += zi.width + 14
                hh = max(hh, zi.height)
        S.y += hh + 30
    moving = [n for n in done if M[JOBS[n]['old']].get('frames', 1) > 1]
    if moving:
        S.text('④ 会动的两台：逐帧（从左往右播，放大 2 倍）', SUM.F_H, SUM.GOLD)
        why = {'pump': '蒸汽泵：烟囱顶的黄铜帽被顶起来、喷一口汽、落回去。原来出了 8 帧，蒸汽散开的 2 帧里有小洞，过不了质检，丢掉了（没补），剩 6 帧',
               'crucible': '吊车坩埚：铁水从坩埚口流进模子。木架、链子、石台整个用原图，只有铁水的像素取动画帧（动画把细链子重画出了小洞）'}
        for n in moving:
            S.text(why.get(n, JOBS[n]['cn']), SUM.F_L, SUM.INK)
            S.image(SUM.strip(M[JOBS[n]['old']], 2, bg=(74, 79, 96)))
        S.gap()
    left = [JOBS[n]['cn'] for n in JOBS if n not in done]
    S.text('⑤ 说明、没做的', SUM.F_H, SUM.GOLD)
    for t in ((['· 还没重画：' + '、'.join(left) + '。'] if left else []) +
              ['· 五台都是你选的「甲」：俯角足，机器斜着摆、露出侧面。冲压机用的是甲 1。',
               '· 坩埚和老图不一样的地方：老图一直在往下倒；新图是坩埚吊着、铁水从口上流下去。泵的黄铜帽换成了圆顶。',
               '· 墙面和嵌在墙里的炉口还是正面立面（俯角普查里判的平视），这次没动。',
               '· 五张图都过了 sprite_qc；游戏里第二关开过，控制台没有报错。动起来的样子我只看了逐帧，没在游戏里盯着看。']):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = ROOT / 'review' / '美术样张' / '俯角普查' / '墙后机器_重画_汇总.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'sketch':
            sketch(*sys.argv[2:])
        elif cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'anim':
            anim(*sys.argv[2:])
        elif cmd == 'export':
            export(*sys.argv[2:])
        elif cmd == 'summary':
            summary()
        elif cmd == 'choice':
            choice()
        elif cmd == 'inside':
            inside()
        elif cmd == 'check':
            check(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))

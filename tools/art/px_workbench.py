"""练武场正中央的铁匠工作台 village_px_workbench（2026-11-28 主线派活；造型照 Jacky 选的概念图第 2 版 docs/调研/练武场控制台/concept_a_2.png）。

    python tools/art/px_workbench.py pixel <参考图> [宽] [强度] [种子]   # PixelLab image-to-pixelart（白底参考 → 原生像素），约 1 次
    python tools/art/px_workbench.py export <原图png>                    # 抠底 → 外圈纯黑 → 过 sprite_qc → 存图 + 登记 manifest（只动这一行）
    python tools/art/px_workbench.py preview [候选png ...]               # 和骑士、长凳、剑架、水井、木桶并排比大小 → review/美术样张/村庄教学关/样张_工作台_比例.png

比例（Jacky：概念图里「工作台看着是人的五六倍大……一个扳手都快有人高了」，正式图必须改对）：
骑士站姿约 31×48；工作台宽约 50，台面前沿离地约 24（到腰），工具板顶离地约 38–40（到肩），扳手约 8 格长。
做法和村里别的物件一样：Codex 照概念图出比例改对的单件参考（白底，raw/art/concept/village/assets/workbench_ref/）→ PixelLab image-to-pixelart → 本地抠底；
描边按全游戏的规矩用纯黑 1 格（村里早先的物件是深棕墨线，这件按新规矩）。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_village as V  # noqa: E402
import px_spire_export as X  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = V.OBJ_RAW
ART = V.ART
MAN = ROOT / 'public' / 'assets' / 'manifest.art.json'
REVIEW = ROOT / 'review' / '美术样张' / '村庄教学关'
NOTE = ('铁匠工作台（练武场正中央的改装台，2026-11-28）：粗木台面 + 铁箍黄铜铆钉、右端黄铜台钳、后沿工具板挂扳手 / 锤子 / 钳子，'
        '台面上两个黄铜齿轮、一截铜管、圆压力表、小油壶。比例按骑士（约 31×48）定：台面到腰、工具板顶到肩。'
        'Codex 照 Jacky 选的概念图（docs/调研/练武场控制台/concept_a_2.png）出比例改对的白底参考 → PixelLab image-to-pixelart 定形状和比例 → 再用 generate-image-v2 按实际大小直接画（候选 16 张里挑的）→ 外圈纯黑 1 格。'
        '锚点 = 底边中点；ground = 着地那块。')
NL = chr(10)


def ref_crop(path, margin=0.05):
    """白底参考：从四边灌掉白底，裁到物件外框，四周留一点白边。"""
    im = Image.open(path).convert('RGB')
    a = np.asarray(im)
    fg = ~V.white_bg(a)
    ys, xs = np.where(fg)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    m = int(max(y1 - y0, x1 - x0) * margin)
    c = Image.new('RGB', (x1 - x0 + 2 * m, y1 - y0 + 2 * m), (255, 255, 255))
    c.paste(im.crop((x0, y0, x1, y1)), (m, m))
    return c


def pixel(ref, width='56', strength='400', seed='31'):
    import base64
    import io
    src = ref_crop(ref)
    W = int(width)
    H = round(src.height * W / src.width)
    s = min(1.0, 768 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    body = {'image': V._b64(src), 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': W, 'height': H}, 'fixer': True, 'init_image_strength': int(strength), 'seed': int(seed)}
    before = P.generations_left()
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': int(strength), 'out': [W, H], 'ref': Path(ref).name}, {k: v for k, v in r.items() if k != 'image'},
                f'村庄工作台 原生像素（强度 {strength}）')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f'workbench_{Path(ref).stem}_w{W}_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('→', out.relative_to(ROOT), W, 'x', H, '余额差', round(before - P.generations_left(), 2), flush=True)


DESC = ("a medieval blacksmith's wooden workbench, a small game prop, seen from a 3/4 top-down view straight from the front, exactly like the shape reference: "
        'a thick wooden tabletop on four sturdy square wooden legs with one low stretcher bar and open empty space between the legs, '
        'a dark iron band with a row of brass rivets under the front edge of the tabletop, '
        'a low wooden tool board standing along the back edge with a tiny grey wrench, a tiny hammer and tiny pliers hanging on it, '
        'on the tabletop: two small brass gears, a short copper pipe, a small round pressure gauge with a white dial and a small brass oil can, '
        'a brass bench vise clamped on the right end of the table. '
        'Clean flat shading with few colors, big simple readable shapes, crisp pixel clusters, no dithering, no noise, no texture grain, 1-pixel black outline')


def gen(shape, seed='7301', cw='64', ch='48', design=''):
    """PixelLab generate-image-v2 直接按目标大小画：shape = 已经转成像素、比例对的那张（当形状 / 比例 / 机位参考，贴在画布底边中间）；
    design = Codex 的白底参考（当「台面上有什么」的参考，可不给）；画风参考用村里的剑架。回几张候选 → raw/.../objects/workbench_gen_<种子>/。"""
    import base64
    import io
    cw, ch = int(cw), int(ch)

    def b64(im):
        b = io.BytesIO()
        im.save(b, 'PNG')
        return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}
    sh = Image.fromarray(cut(shape))
    blk = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    blk.alpha_composite(sh, ((cw - sh.width) // 2, ch - sh.height - 2))
    refs = [{'image': b64(blk), 'size': {'width': cw, 'height': ch},
             'usage_description': 'the exact silhouette, size, proportions and camera angle of the workbench: tall legs, tabletop at mid height, low tool board at the back'}]
    if design:
        dz = ref_crop(design)
        k = 256 / max(dz.size)
        dz = dz.resize((round(dz.width * k), round(dz.height * k)), Image.LANCZOS)
        refs.append({'image': b64(dz), 'size': {'width': dz.width, 'height': dz.height},
                     'usage_description': 'the design: which tools hang on the board and which parts lie on the tabletop, and the colors of wood, iron and brass'})
    m = {x['id']: x for x in json.loads(MAN.read_text(encoding='utf-8'))['assets']}
    st = Image.open(ROOT / 'public' / 'assets' / m['village_px_swordrack']['path']).convert('RGBA')
    body = {'description': DESC, 'image_size': {'width': cw, 'height': ch}, 'seed': int(seed), 'no_background': True, 'reference_images': refs,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': True, 'outline': True, 'detail': False, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    j = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': [cw, ch], 'job': jid}, {k: v for k, v in res.items() if k != 'images'}, '村庄工作台候选')
    out = RAW / f'workbench_gen_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    imgs = res.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    z = 6
    cols = min(4, len(imgs)) or 1
    sheet = Image.new('RGBA', (cols * (cw * z + 8), -(-len(imgs) // cols) * (ch * z + 22)), (214, 152, 84, 255))
    d = ImageDraw.Draw(sheet)
    for i in range(len(imgs)):
        im = Image.open(out / f'{i:02d}.png').convert('RGBA')
        x, y = (i % cols) * (cw * z + 8), (i // cols) * (ch * z + 22)
        sheet.alpha_composite(im.resize((cw * z, ch * z), Image.NEAREST), (x + 4, y + 4))
        d.text((x + 4, y + ch * z + 6), f'{i:02d}', fill=(40, 20, 10))
    sheet.convert('RGB').save(out / '_contact.png')
    print(len(imgs), '张候选 →', out.relative_to(ROOT), '余额差', round(before - P.generations_left(), 2), flush=True)


def cut_alpha(path):
    """透明底的候选图 → 去掉 ≤3 格的散点、裁到外框、外圈纯黑。"""
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[a[..., 3] < 128] = 0
    a[a[..., 3] >= 128, 3] = 255
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    ys, xs = np.where(a[..., 3] > 0)
    return X.black_edge(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1])


def cut(path, hole_min=40):
    """原图 → 抠底、外圈纯黑。桌腿之间那块空当被桌腿、台面和横撑围住，从四边灌白底灌不进去：
    先把被围住的大块近白（≥ hole_min 格；压力表的白表盘只有几格，不会被吃）标成透明，再走村庄物件那套抠底。"""
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    rgb = a[..., :3].astype(int)
    white = (rgb.min(-1) > 215) & (rgb.max(-1) - rgb.min(-1) < 30) & ~V.white_bg(a[..., :3])
    lab, k = V._label8(white)
    for i in range(1, k + 1):
        if (lab == i).sum() >= hole_min:
            a[lab == i] = 0
    tmp = RAW / '_workbench_keyprep.png'
    Image.fromarray(a).save(tmp)
    out = X.black_edge(V.keyed(tmp))
    tmp.unlink()
    return out


def load(path):
    """候选图 → 抠好底的数组：透明底的（generate-image-v2 出的）走 cut_alpha，白底的（image-to-pixelart 出的）走 cut。"""
    im = Image.open(path).convert('RGBA')
    return cut_alpha(path) if np.asarray(im)[..., 3].min() < 128 else cut(path)


def set_entry(e):
    """manifest 里同编号的那一行原地换掉，没有就加在最后；改之前重新读，只动这一行。"""
    text = MAN.read_text(encoding='utf-8')
    n0 = len(json.loads(text)['assets'])
    lines = text.rstrip().split(NL)
    row = '    ' + json.dumps(e, ensure_ascii=False)
    key = '"id": "%s"' % e['id']
    hit = [i for i, ln in enumerate(lines) if key in ln]
    if hit:
        lines[hit[0]] = row + (',' if lines[hit[0]].rstrip().endswith(',') else '')
    else:
        last = max(i for i, ln in enumerate(lines) if ln.strip().startswith('{'))
        if not lines[last].rstrip().endswith(','):
            lines[last] = lines[last].rstrip() + ','
        lines.insert(last + 1, row)
    out = NL.join(lines) + NL
    n1 = len(json.loads(out)['assets'])
    MAN.write_text(out, encoding='utf-8')
    print('manifest', n0, '→', n1)


def export(path):
    a = load(path)
    r = X.qc(a)
    print('质检', r)
    if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline']:
        raise SystemExit('不过关，重出（不补）')
    ART.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a).save(ART / 'workbench.png')
    h, w = a.shape[:2]
    set_entry({'id': 'village_px_workbench', 'type': 'image', 'path': 'art/village/px/workbench.png', 'width': w, 'height': h, 'displayHeight': h * 2,
               'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample', 'ground': V.ground_of(a), 'note': NOTE})
    print('village_px_workbench', w, '×', h)


def preview(*cands):
    """比大小：沙地底色上一排——骑士、候选、骑士、长凳、剑架、木桶、水井；画出离地 24 格（腰）、39 格（肩）、48 格（头顶）三条线。放大 4 倍。"""
    m = {x['id']: x for x in json.loads(MAN.read_text(encoding='utf-8'))['assets']}

    def art(eid, frame=0):
        e = m[eid]
        im = Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
        w = e.get('frameWidth')
        if w:
            im = im.crop((frame * w, 0, (frame + 1) * w, e.get('frameHeight', im.height)))
        return im.crop(im.getbbox())
    kn = art('knight_px_glide_south')
    items = [('骑士', kn)]
    paths = [Path(c) for c in cands] or [ART / 'workbench.png']
    for p in paths:
        a = np.asarray(Image.open(p).convert('RGBA')) if p.resolve().parent == ART.resolve() else load(p)
        items += [(p.stem[-24:], Image.fromarray(a)), ('骑士', kn)]
    for eid, nm in (('village_px_bench', '长凳'), ('village_px_swordrack', '剑架'), ('village_px_barrel', '木桶'), ('village_px_well', '水井')):
        items.append((nm, art(eid)))
    gap, base = 14, 16 + 72
    W = sum(i.width for _, i in items) + gap * (len(items) + 1)
    c = Image.new('RGBA', (W, base + 8), (214, 152, 84, 255))
    d = ImageDraw.Draw(c)
    for dy, col in ((24, (60, 200, 255, 255)), (39, (255, 90, 200, 255)), (48, (255, 255, 255, 255))):
        d.line((0, base - dy, W, base - dy), fill=col)
    x = gap
    spots = []
    for nm, im in items:
        c.alpha_composite(im, (x, base - im.height))
        spots.append((nm, x, im.size))
        x += im.width + gap
    z = 4
    big = c.resize((c.width * z, c.height * z), Image.NEAREST)
    out = Image.new('RGBA', (big.width, big.height + 64), (24, 24, 26, 255))
    out.alpha_composite(big, (0, 30))
    od = ImageDraw.Draw(out)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
    od.text((8, 6), '工作台比大小（放大 4 倍）：蓝线 = 离地 24 格（骑士的腰），粉线 = 39 格（肩），白线 = 48 格（头顶）', font=font, fill=(255, 225, 150))
    for nm, x, (w, h) in spots:
        od.text((x * z, big.height + 36), f'{nm} {w}×{h}', font=font, fill=(255, 225, 150))
    REVIEW.mkdir(parents=True, exist_ok=True)
    p = REVIEW / '样张_工作台_比例.png'
    out.convert('RGB').save(p)
    print('→', p.relative_to(ROOT))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'pixel':
            pixel(*sys.argv[2:])
        elif cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'export':
            export(*sys.argv[2:])
        elif cmd == 'preview':
            preview(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as e:
        raise SystemExit(str(e))

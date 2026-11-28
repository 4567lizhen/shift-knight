"""第一关 BOSS「污泥巨蛇」SLUDGE SERPENT 的像素素材（2026-11-27 主线派活；Jacky 挑了概念图第 2 版「一半一半」）。

    python tools/art/px_serpent.py split                 # 把 Codex 素材源图（透明底一排 5 个）切开 → raw/art/serpent/src_<名>.png（不花次数）
    python tools/art/px_serpent.py pixel <名> [强度] [种子] # PixelLab image-to-pixelart → raw/art/serpent/px_<名>_s<强度>_<种子>.png
    python tools/art/px_serpent.py clean <原图> <名>       # 抠洋红、锁敌人色板、外轮廓 1 格近黑描边 → raw/art/serpent/clean_<名>.png，跑质检
    python tools/art/px_serpent.py rotate <名> [种子]       # 朝东的那张 → generate-8-rotations-v3 → raw/art/serpent/rot_<名>_<种子>/<朝向>.png
    python tools/art/px_serpent.py cost                    # 查余额

名：head（闭嘴，朝东）、head_open（张嘴，朝东）、seg（一节身体）、glow（鼓包发亮那一节）、tail（尾巴尖，朝东 = 往右游、骨刺朝左）。
源图：raw/art/serpent/source_sheet_m.png（Codex 按概念图 concept_v2 出的透明底素材源，提示词 docs/调研/BOSS巨蛇/prompt_sheet.txt）。
钥匙只从环境变量 PIXELLAB_API_KEY 读（pixellab.py）；网址不落盘。每次花次数的调用记进 raw/art/pixellab/usage.jsonl。
"""
import base64
import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import sprite_qc as Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'serpent'
SHEET = RAW / 'source_sheet_m.png'
ORDER = ['head', 'head_open', 'seg', 'glow', 'tail']
INK = (0x1e, 0x15, 0x17)            # 游戏里敌人的外轮廓色（铁甲野猪、迫击甲虫都是这个）
MAGENTA = (255, 0, 255)
# 目标宽（美术像素）。头按闭嘴那张定宽，张嘴那张用同一个缩放；发亮节、尾巴跟一节身体同一个缩放。
WIDTH = {'head': 46, 'seg': 28}
SCALE_OF = {'head': 'head', 'head_open': 'head', 'seg': 'seg', 'glow': 'seg', 'tail': 'seg'}
DESC = {
    'head': 'the head of a giant mutated sewer serpent: a horned bone-white skull with heavy riveted rusty iron plates over its jaws, six glowing toxic green eyes, olive-brown scales on a short neck stub',
    'head_open': 'the head of a giant mutated sewer serpent with its mouth wide open: a horned bone-white skull with heavy riveted rusty iron jaw plates, six glowing toxic green eyes, green glowing throat, fangs, dripping green venom',
    'tail': 'the tail tip of a giant mutated sewer serpent: a small round ball of olive-brown scales with a rusted riveted collar, ending in a short curved bone spike that trails behind',
}


def b64img(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def unb64(img):
    data = img.get('base64') if isinstance(img, dict) else img
    return Image.open(io.BytesIO(base64.b64decode(data)))


def parts():
    """源图里 5 个东西的外框（从左到右）：alpha ≥ 128 的块，缩小膨胀后连起来（张嘴头滴下来的毒液算在头里）。"""
    a = np.asarray(Image.open(SHEET).convert('RGBA'))
    m = (a[..., 3] >= 128).astype(np.uint8)
    sm = cv2.dilate(m[::4, ::4], np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(sm, connectivity=8)
    boxes = [(st[i, 0] * 4, st[i, 1] * 4, (st[i, 0] + st[i, 2]) * 4, (st[i, 1] + st[i, 3]) * 4) for i in range(1, n) if st[i, 4] > 200]
    boxes.sort(key=lambda b: b[0])
    # 横向重叠的并起来（毒液滴）
    out = []
    for b in boxes:
        if out and b[0] < out[-1][2] - 8:
            o = out[-1]
            out[-1] = (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
        else:
            out.append(b)
    return a, m, out


def split():
    a, m, boxes = parts()
    assert len(boxes) == len(ORDER), f'源图里找到 {len(boxes)} 个，应该是 {len(ORDER)} 个'
    info = {}
    for name, (x0, y0, x1, y1) in zip(ORDER, boxes):
        sub = a[y0:y1, x0:x1].copy()
        mm = m[y0:y1, x0:x1].astype(bool)
        sub[..., 3] = np.where(mm, 255, 0)
        ys, xs = np.where(mm)
        sub = sub[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        im = Image.fromarray(sub)
        im.save(RAW / f'src_{name}.png')
        info[name] = im.size
        print(name, im.size)
    (RAW / 'src_sizes.json').write_text(json.dumps(info), encoding='utf-8')


def target_size(name):
    sizes = json.loads((RAW / 'src_sizes.json').read_text(encoding='utf-8'))
    base = SCALE_OF[name]
    s = WIDTH[base] / sizes[base][0]
    w, h = sizes[name]
    return max(16, round(w * s)), max(16, round(h * s))


def pixel(name, strength=400, seed=7):
    """透明底的源图摆到洋红底上（四周留 6% 边），缩到目标的 4 倍再送去转像素。约 1 次。"""
    src = Image.open(RAW / f'src_{name}.png').convert('RGBA')
    W, H = target_size(name)
    mg = round(max(src.size) * 0.06)
    c = Image.new('RGBA', (src.width + 2 * mg, src.height + 2 * mg), MAGENTA + (255,))
    c.alpha_composite(src, (mg, mg))
    Wt = W + round(2 * mg * W / src.width)
    Ht = H + round(2 * mg * H / src.height)
    c = c.convert('RGB').resize((Wt * 4, Ht * 4), Image.LANCZOS)
    body = {'image': b64img(c), 'image_size': {'width': c.width, 'height': c.height},
            'output_size': {'width': Wt, 'height': Ht}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    before = P.generations_left()
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    spent = before - P.generations_left()
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [Wt, Ht], 'seed': seed}, {k: v for k, v in r.items() if k not in ('image', 'images')},
                f'污泥巨蛇 {name}（强度 {strength}）')
    img = r.get('image') or (r.get('images') or [None])[0]
    out = RAW / f'px_{name}_s{strength}_{seed}.png'
    unb64(img).save(out)
    print(name, '→', out.name, (Wt, Ht), '花了', spent, flush=True)
    return out


def magenta_mask(rgb):
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    return (r > 150) & (b > 120) & (g < 0.62 * np.minimum(r, b)) & (np.abs(r - b) < 90)


def clean(path, name):
    """抠掉洋红（和贴着它的洋红偏色边）、去 ≤3 格的孤岛、锁敌人色板；外轮廓（挨着透明的格子）统一成近黑描边，只 1 格。"""
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    bg = magenta_mask(a[..., :3]) | (a[..., 3] < 128)
    a[bg] = 0
    a[..., 3] = np.where(bg, 0, 255)
    # 贴着洋红的一圈偏紫的过渡色：R、B 明显高于 G 的点，挨着透明就去掉
    for _ in range(2):
        m = a[..., 3] > 0
        edge = m & (cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
        rgb = a[..., :3].astype(int)
        purple = (rgb[..., 0] > rgb[..., 1] + 40) & (rgb[..., 2] > rgb[..., 1] + 40)
        kill = edge & purple
        if not kill.any():
            break
        a[kill] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 0).astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if st[i, 4] <= 3:
            a[lab == i] = 0
    im = Image.fromarray(a)
    im = PAL.snap(im, 'enemy')
    a = np.asarray(im.convert('RGBA')).copy()
    m = a[..., 3] > 0
    edge = m & (cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8), borderValue=0) == 0)
    edge4 = m & (cv2.erode(m.astype(np.uint8), np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8), borderValue=0) == 0)
    a[edge4, :3] = INK
    ys, xs = np.where(m)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    out = RAW / f'clean_{name}.png'
    Image.fromarray(a).save(out)
    r, _ = Q.check(Image.fromarray(a))
    print(name, Image.fromarray(a).size, '质检', {k: r[k] for k in ('small_holes', 'strays', 'parts', 'outline', 'cuts') if k in r})
    return out


GEN_DESC = {
    'head': 'the head of a giant mutated sewer serpent boss facing right (east), seen from a low three-quarter top-down game camera: a horned bone-white skull, both jaws covered by heavy riveted rusty iron plates like a muzzle, mouth closed with fangs crossing, six small glowing toxic green eyes in two rows of three, a short olive-brown scaly neck stub at the left; chunky readable shapes, dark near-black 1 pixel outline, no background',
    'seg': 'one round body segment of a giant mutated sewer serpent, seen from a low three-quarter top-down game camera: a ball of dark olive and brown reptile scales over rotting flesh, one thick rusty iron flange collar with big rivets belted horizontally around its middle, thin glowing toxic green cracks between the scales; looks the same from any direction; dark near-black 1 pixel outline, no background',
    'tail': 'the tail tip of a giant mutated sewer serpent, the serpent moves to the right: a small round ball of olive-brown scales with a thin rusty riveted collar, tapering into a short curved bone-white spike pointing to the LEFT; low three-quarter top-down game camera; dark near-black 1 pixel outline, no background',
}
GEN_SIZE = {'head': 48, 'seg': 32, 'tail': 32}
STYLE_SRC = ('enemy_iron_boar', 0)


def style_image():
    m = json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))
    e = next(a for a in m['assets'] if a['id'] == STYLE_SRC[0])
    im = Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA')
    f = im.crop((STYLE_SRC[1] * e['frameWidth'], 0, (STYLE_SRC[1] + 1) * e['frameWidth'], e['frameHeight']))
    return f.crop(f.getbbox())


def gen(name, seed=21):
    """PixelLab generate-image-v2（Pro）：参考 = Codex 素材源，画风 = 游戏里的铁甲野猪，色板 = 敌人色板。一次出一整批候选。"""
    src = Image.open(RAW / f'src_{name}.png').convert('RGBA')
    s = min(1.0, 512 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    st = style_image()
    S_ = GEN_SIZE[name]
    body = {'description': GEN_DESC[name], 'image_size': {'width': S_, 'height': S_}, 'seed': seed, 'no_background': True,
            'reference_images': [{'image': b64img(src), 'size': {'width': src.width, 'height': src.height},
                                  'usage_description': 'the exact design to draw: shapes, parts, colors and proportions'}],
            'style_image': {'image': b64img(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': PAL.hexes('enemy'), 'name': 'Shift Knight enemies'}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    spent = before - P.generations_left()
    P.log_usage('/generate-image-v2', {'seed': seed, 'size': S_}, {k: v for k, v in res.items() if k not in ('images',)}, f'污泥巨蛇 {name} 候选')
    out = RAW / f'gen_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    imgs = res.get('images') or []
    for i, img in enumerate(imgs):
        unb64(img).save(out / f'{i:02d}.png')
    print(name, len(imgs), '张候选 →', out.name, '花了', spent, flush=True)
    contact(out)
    return out


def contact(folder, z=4):
    """候选拼成一张 4 倍对照图，每张下面标号和质检（洞 / 碎块 / 断块）。"""
    from PIL import ImageDraw
    fs = sorted(p for p in folder.glob('[0-9][0-9].png'))
    if not fs:
        return
    ims = [Image.open(p).convert('RGBA') for p in fs]
    W = max(i.width for i in ims) * z + 8
    H = max(i.height for i in ims) * z + 22
    cols = 8 if len(ims) > 25 else 5 if len(ims) > 16 else 4
    rows = (len(ims) + cols - 1) // cols
    o = Image.new('RGBA', (cols * W, rows * H), (70, 76, 72, 255))
    d = ImageDraw.Draw(o)
    for k, (p, im) in enumerate(zip(fs, ims)):
        x, y = (k % cols) * W, (k // cols) * H
        o.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x + 4, y + 4))
        r, _ = Q.check(im)
        d.text((x + 4, y + H - 16), f'{p.stem} h{r["small_holes"]} s{r["strays"]} p{r["parts"]}', fill=(255, 230, 160))
    o.save(folder / '_候选.png')


DIR_ORDER = ['south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west']


def rotate(name, seed=11, canvas=64):
    """朝东的干净图摆在 canvas×canvas 透明画布正中 → generate-8-rotations-v3。"""
    im = Image.open(RAW / f'clean_{name}.png').convert('RGBA')
    c = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
    c.alpha_composite(im, ((canvas - im.width) // 2, (canvas - im.height) // 2))
    body = {'first_frame': b64img(c), 'first_frame_direction': 'east', 'description': DESC.get(name), 'no_background': True, 'seed': seed}
    before = P.generations_left()
    r = P.call('POST', '/generate-8-rotations-v3', body, timeout=300)
    j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    spent = before - P.generations_left()
    P.log_usage('/generate-8-rotations-v3', {'seed': seed, 'canvas': canvas}, {k: v for k, v in res.items() if k not in ('images',)}, f'污泥巨蛇 {name} 8 朝向')
    out = RAW / f'rot_{name}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for d, img in zip(DIR_ORDER, res.get('images') or []):
        unb64(img).save(out / f'{d}.png')
    print(name, '8 朝向 →', out.name, '花了', spent, flush=True)
    return out


def pedit(src_name, desc, out_name, seed=3, size=None):
    """edit-image-pixen：在已有像素图上按一句话改（保留像素风格）。src_name = raw/art/serpent/clean_<名>.png。"""
    im = Image.open(RAW / f'clean_{src_name}.png').convert('RGBA')
    S_ = size or max(32, -(-max(im.size) // 4) * 4)
    c = Image.new('RGBA', (S_, S_), (0, 0, 0, 0))
    c.alpha_composite(im, ((S_ - im.width) // 2, (S_ - im.height) // 2))
    body = {'image': b64img(c), 'description': desc, 'seed': seed, 'no_background': True}
    before = P.generations_left()
    r = P.call('POST', '/edit-image-pixen', body, timeout=300)
    j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
    if j.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    res = j.get('last_response') or {}
    spent = before - P.generations_left()
    P.log_usage('/edit-image-pixen', {'seed': seed, 'src': src_name}, {k: v for k, v in res.items() if k not in ('image', 'images')}, f'污泥巨蛇 {out_name}')
    img = res.get('image') or (res.get('images') or [None])[0]
    out = RAW / f'pedit_{out_name}_{seed}.png'
    unb64(img).save(out)
    r2, _ = Q.check(Image.open(out))
    print(out_name, '→', out.name, '花了', spent, '质检', {k: r2[k] for k in ('small_holes', 'strays', 'parts', 'no_outline')}, flush=True)
    return out


# generate-8-rotations-v3 交回来的 8 张不是按标准朝向顺序排的（实测 2026-11-27，rot_head_11，按 DIR_ORDER 存的文件名）：
# 逐张目测真朝向 → 这张表。东南没有画出来，用西南那张水平镜像。
HEAD_FIX = {'east': 'south', 'north-east': 'east', 'north': 'north-east', 'north-west': 'north',
            'west': 'north-west', 'south-west': 'west', 'south': 'south-west', 'south-east': ('west', 'mirror')}


def fix_head(src='rot_head_11', dst='head_closed'):
    out = RAW / dst
    out.mkdir(parents=True, exist_ok=True)
    for d, s in HEAD_FIX.items():
        mirror = isinstance(s, tuple)
        im = Image.open(RAW / src / f'{s[0] if mirror else s}.png').convert('RGBA')
        if mirror:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        im.save(out / f'{d}.png')
    print('改好朝向 →', out)


def import_char(folder, desc):
    """8 个朝向全给 → create-character-v3 参考模式，不画新的，只导入（0.25 次）。返回 character_id。"""
    imgs = {d: Image.open(RAW / folder / f'{d}.png').convert('RGBA') for d in DIR_ORDER}
    body = {'description': desc, 'reference_image': b64img(imgs['south']),
            'direction_images': {d: b64img(imgs[d]) for d in DIR_ORDER if d != 'south'},
            'view': 'low top-down', 'no_background': True, 'name': f'serpent {folder}'}
    before = P.generations_left()
    r = P.call('POST', '/create-character-v3', body, timeout=300)
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    spent = before - P.generations_left()
    P.log_usage('/create-character-v3', {'mode': 'import 8 dirs', 'folder': folder}, {k: v for k, v in r.items() if k != 'images'}, f'污泥巨蛇 {folder} 导入成角色')
    cid = r.get('character_id')
    (RAW / folder / 'character.json').write_text(json.dumps({'character_id': cid}), encoding='utf-8')
    print('导入角色', cid, '花了', spent, flush=True)
    return cid


def state(folder, edit, out_folder, seed=5):
    """在导入的角色上 create-character-state：8 个朝向一起改（张嘴），下载到 out_folder/<朝向>.png。"""
    cid = json.loads((RAW / folder / 'character.json').read_text(encoding='utf-8'))['character_id']
    before = P.generations_left()
    r = P.create_state(cid, edit, note=f'污泥巨蛇 {out_folder}', seed=seed, no_background=True, use_color_palette_from_reference=True)
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
    spent = before - P.generations_left()
    nid = r.get('character_id') or r.get('state_character_id') or r.get('new_character_id')
    print('状态角色', nid, '花了', spent, json.dumps({k: v for k, v in r.items() if 'url' not in k and k != 'images'}, ensure_ascii=False)[:300], flush=True)
    tmp = RAW / f'_fetch_{out_folder}'
    P.fetch_character(nid, tmp)
    out = RAW / out_folder
    out.mkdir(parents=True, exist_ok=True)
    for d in DIR_ORDER:
        src = tmp / 'rotations' / f'{d}.png'
        if src.exists():
            Image.open(src).convert('RGBA').save(out / f'{d}.png')
    print('下载 →', out)


TAIL_FIX = {'east': 'south-west', 'north-east': 'south', 'north': 'south-east', 'north-west': 'east',
            'west': 'north-east', 'south-west': 'north', 'south': 'north-west', 'south-east': 'west'}   # rot_tail_13：按骨刺朝向（= 游动方向的反面）目测
# 导出的朝向顺序：从东开始顺时针（屏幕坐标 y 向下）→ 下标 = round(atan2(vy, vx) / 45°) mod 8
EXPORT_DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east']
OPEN_FROM_CLOSED = {'north', 'north-east'}   # 背面张嘴那版出了小洞；从背后本来就看不见嘴，张嘴帧直接用闭嘴帧
GLOW = np.array(PAL.rgb('#7cff4f'), np.uint8)
OUT = ROOT / 'public' / 'assets' / 'art' / 'enemies' / 'px'


def locked(im):
    return np.asarray(PAL.snap(im, 'enemy'))


def glow_of(a):
    m = (a[..., :3] == GLOW).all(-1) & (a[..., 3] > 0)
    g = np.zeros_like(a)
    g[m] = list(GLOW) + [255]
    return g


def shift(a, dx, dy):
    out = np.zeros_like(a)
    H, W = a.shape[:2]
    ys, xs = slice(max(0, dy), min(H, H + dy)), slice(max(0, dx), min(W, W + dx))
    yd, xd = slice(max(0, -dy), min(H, H - dy)), slice(max(0, -dx), min(W, W - dx))
    out[ys, xs] = a[yd, xd]
    return out


def centered_pair(closed, opened, cell):
    """闭嘴帧外框中心挪到格子中心；张嘴帧挪同样的量（张嘴时头不跳）。"""
    ys, xs = np.where(closed[..., 3] > 0)
    dx = round(cell / 2 - (xs.min() + xs.max() + 1) / 2)
    dy = round(cell / 2 - (ys.min() + ys.max() + 1) / 2)
    return shift(closed, dx, dy), shift(opened, dx, dy)


def seg_glow(a):
    """发亮那一节：只换颜色、不改形状——苔绿 → 毒绿两级，原来的裂缝和它四周一圈（不是描边的）→ 最亮的毒绿 / 深毒绿。"""
    g = a.copy()
    rgb = [tuple(int(v) for v in p) for p in g[..., :3].reshape(-1, 3)]
    m = {PAL.rgb(h): PAL.rgb(t) for h, t in [('#47502f', '#3d8f2a'), ('#626d3c', '#3d8f2a'), ('#828f4f', '#7cff4f'),
                                             ('#9aa45e', '#7cff4f'), ('#3d8f2a', '#7cff4f')]}
    flat = g.reshape(-1, 4)
    for i, c in enumerate(rgb):
        if flat[i, 3] and c in m:
            flat[i, :3] = m[c]
    crack = (a[..., :3] == GLOW).all(-1) | (a[..., :3] == np.array(PAL.rgb('#3d8f2a'))).all(-1)
    near = cv2.dilate(crack.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~crack
    ink = (a[..., :3] == np.array(INK)).all(-1)
    g[near & ~ink & (a[..., 3] > 0), :3] = PAL.rgb('#3d8f2a')
    g[crack & (a[..., 3] > 0), :3] = GLOW
    return g


def export():
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    # 蛇头：每个朝向 [闭嘴, 张嘴]
    cells, glows = [], []
    for d in EXPORT_DIRS:
        c = locked(Image.open(RAW / 'head_closed' / f'{d}.png').convert('RGBA'))
        o_src = RAW / ('head_closed' if d in OPEN_FROM_CLOSED else 'head_open') / f'{d}.png'
        o = locked(Image.open(o_src).convert('RGBA'))
        c, o = centered_pair(c, o, 64)
        cells += [c, o]
    sheet = np.concatenate(cells, axis=1)
    Image.fromarray(sheet).save(OUT / 'serpent_head.png')
    Image.fromarray(np.concatenate([glow_of(x) for x in cells], axis=1)).save(OUT / 'serpent_head_glow.png')
    res['serpent_head'] = cells
    # 尾巴：8 个朝向
    tails = []
    for d in EXPORT_DIRS:
        t = locked(Image.open(RAW / 'rot_tail_13' / f'{TAIL_FIX[d]}.png').convert('RGBA'))
        t, _ = centered_pair(t, t, 32)
        tails.append(t)
    Image.fromarray(np.concatenate(tails, axis=1)).save(OUT / 'serpent_tail.png')
    if any(glow_of(t)[..., 3].any() for t in tails):
        Image.fromarray(np.concatenate([glow_of(t) for t in tails], axis=1)).save(OUT / 'serpent_tail_glow.png')
    res['serpent_tail'] = tails
    # 一节身体 + 快爆那一节（主线派活时叫 serpent_seg_glow；改叫 serpent_seg_pustule，因为 <编号>_glow 在代码里是「发光层」
    # （ENEMY_GLOW.suffix），叫 _glow 会被自动叠到每一节普通身体上）。
    # 快爆那节用同一批候选里的第 63 张（同一个造型的毒绿配色，剪影和第 48 张只差 4 格），和普通那节用同一个偏移；
    # 只换颜色的 seg_glow() 试过：这节原图里绿格子太少（5 格），换完几乎看不出来，没用
    def pad36(a):                                  # 原图 32×32 撑满，四周没边：放进 36×36 留 2 格
        out = np.zeros((36, 36, 4), np.uint8)
        out[2:34, 2:34] = a
        return out
    s = pad36(locked(Image.open(RAW / 'clean_seg.png').convert('RGBA')))
    gl = pad36(locked(Image.open(RAW / 'gen_seg_23' / '63.png').convert('RGBA')))
    s, gl = centered_pair(s, gl, 36)
    Image.fromarray(s).save(OUT / 'serpent_seg.png')
    Image.fromarray(glow_of(s)).save(OUT / 'serpent_seg_glow.png')
    Image.fromarray(gl).save(OUT / 'serpent_seg_pustule.png')
    Image.fromarray(glow_of(gl)).save(OUT / 'serpent_seg_pustule_glow.png')
    res['serpent_seg'] = [s]
    res['serpent_seg_pustule'] = [gl]
    for k, frames in res.items():
        rows = []
        for i, f in enumerate(frames):
            r, _ = Q.check(Image.fromarray(f))
            rows.append(f"{i}:h{r['small_holes']}s{r['strays']}p{r['parts']}o{r['no_outline']}c{r['cuts']}")
        print(k, len(frames), '帧', ' '.join(rows))
    preview(res)


def preview(res, z=4):
    """review/美术样张/BOSS巨蛇/：每样一行，4 倍，暗地砖色底。"""
    from PIL import ImageDraw
    rows = [(k, v) for k, v in res.items()]
    W = max(sum(f.shape[1] * z + 6 for f in v) for _, v in rows) + 20
    H = sum(max(f.shape[0] for f in v) * z + 26 for _, v in rows)
    o = Image.new('RGBA', (W, H), (38, 36, 34, 255))
    d = ImageDraw.Draw(o)
    y = 0
    for k, v in rows:
        d.text((6, y + 4), k, fill=(255, 225, 150))
        x = 10
        for f in v:
            im = Image.fromarray(f)
            o.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y + 20))
            x += im.width * z + 6
        y += max(f.shape[0] for f in v) * z + 26
    out = ROOT / 'review' / '美术样张' / 'BOSS巨蛇'
    out.mkdir(parents=True, exist_ok=True)
    o.save(out / '正式素材_4倍.png')
    print('预览 →', out / '正式素材_4倍.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1]
    if cmd == 'split':
        split()
    elif cmd == 'pixel':
        pixel(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 400, int(sys.argv[4]) if len(sys.argv) > 4 else 7)
    elif cmd == 'clean':
        clean(Path(sys.argv[2]), sys.argv[3])
    elif cmd == 'rotate':
        rotate(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 11)
    elif cmd == 'gen':
        gen(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 21)
    elif cmd == 'contact':
        contact(Path(sys.argv[2]))
    elif cmd == 'pedit':                                           # pedit <源名> <描述> <出名> [种子]
        pedit(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 3)
    elif cmd == 'export':
        export()
    elif cmd == 'fixhead':
        fix_head()
    elif cmd == 'import':
        import_char(sys.argv[2], DESC['head'])
    elif cmd == 'state':
        state(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'cost':
        print(P.generations_left())

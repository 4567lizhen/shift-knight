"""村庄教学关屏幕上方的提示（2026-11-25 主线派活，编号 ui_tut_）：木牌、键帽图标（Shift / W A S D / 鼠标）、完成时盖的「勾」印章。

    python tools/art/px_tut_ui.py board [设计号=2]     # Codex 三选一的木牌样图里切出一种 → PixelLab image-to-pixelart（1 次）
    python tools/art/px_tut_ui.py build [--manifest]   # 木牌抠底、量空位；键帽、鼠标、印章按像素画；登记 + 自检图

木牌：Codex 照档位表（剑格）和连击框的样子出三种（raw/art/concept/village/ui/board.png，从上到下 1 挂链木牌 / 2 剑格护手长牌 / 3 齿边牌匾），
默认用 2（主线说要和档位表的剑格搭），另外两种在审图里给 Jacky 挑。
键帽、鼠标、印章是要一眼认出来的小图标，按像素画（字母是手排的像素字），不花次数。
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
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402
import px_village as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'raw' / 'art' / 'concept' / 'village' / 'ui'
RAW = PR.OUT / 'village' / 'ui'
ART = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '村庄教学关' / '素材'
BOARD_W = 240                    # 木牌宽（美术像素）= 480 屏幕像素
INK = '#2f271a'


def hx(h, a=255):
    return np.array(list(PAL.rgb(h)) + [a], np.uint8)


def b64(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}


def board_parts():
    """Codex 那张三选一：白底从四边灌掉；三种上下排着，按「整行都是空的」那几段把它们切开（连通块会把 1 的垂饰和 2 的王冠连成一块），
    从上到下编号 1、2、3。"""
    a = np.asarray(Image.open(SRC / 'board.png').convert('RGB'))
    fg = ~V.white_bg(a)
    rows = fg.any(1)
    runs, y = [], 0
    H = len(rows)
    while y < H:
        if rows[y]:
            y0 = y
            while y < H and rows[y]:
                y += 1
            runs.append((y0, y))
        y += 1
    runs = [r for r in runs if r[1] - r[0] > 40]
    big = []
    for (y0, y1) in runs:
        xs = np.where(fg[y0:y1].any(0))[0]
        big.append(((y1 - y0) * (xs.max() - xs.min()), xs.min(), y0, xs.max() + 1, y1))
    return a, fg, big


def board_crop(n, margin=0.03):
    a, fg, big = board_parts()
    _, x0, y0, x1, y1 = big[n - 1]
    sub = a[y0:y1, x0:x1].copy()
    sub[~fg[y0:y1, x0:x1]] = 255
    m = int(max(sub.shape[:2]) * margin)
    c = Image.new('RGB', (sub.shape[1] + 2 * m, sub.shape[0] + 2 * m), (255, 255, 255))
    c.paste(Image.fromarray(sub), (m, m))
    return c


def convert_board(n=2, strength=400, seed=51):
    src = board_crop(n)
    W = BOARD_W
    H = round(src.height * W / src.width)
    s = min(1.0, 1024 / max(src.size))
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    body = {'image': b64(src), 'image_size': {'width': src.width, 'height': src.height},
            'output_size': {'width': W, 'height': H}, 'fixer': True, 'init_image_strength': strength, 'seed': seed}
    r = P.call('POST', '/image-to-pixelart', body, timeout=300)
    P.log_usage('/image-to-pixelart', {'strength': strength, 'out': [W, H]}, {k: v for k, v in r.items() if k != 'image'}, f'教学木牌 {n}')
    if r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        if j.get('status') != 'completed':
            raise SystemExit('失败 ' + json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        r = j.get('last_response') or {}
    img = r.get('image') or (r.get('images') or [None])[0]
    data = img.get('base64') if isinstance(img, dict) else img
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f'board{n}_s{strength}_{seed}.png'
    Image.open(io.BytesIO(base64.b64decode(data))).save(out)
    print('  木牌', n, '→', out.name, W, H, flush=True)
    return {f'board{n}': out.name}


def board_slot(a):
    """空位 = 木板中间那块：从正中往四个方向走，碰到不是木头色（黄铜条、铆钉、墨线）就停；再往里收 2 格。"""
    rgb = a[..., :3].astype(int)
    al = a[..., 3] > 0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    wood = al & (r > g + 8) & (g >= b - 6) & (r < 150) & (rgb.sum(-1) < 330)
    H, W = wood.shape
    ys, xs = np.where(al)
    cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
    # 中间几行 / 几列都看，取最保守的
    lefts, rights, tops, bots = [], [], [], []
    for dy in range(-3, 4):
        row = wood[cy + dy]
        x = cx
        while x > 0 and (row[x - 1] or row[max(0, x - 2)]):
            x -= 1
        lefts.append(x)
        x = cx
        while x < W - 1 and (row[x + 1] or row[min(W - 1, x + 2)]):
            x += 1
        rights.append(x)
    for dx in range(-20, 21, 5):
        col = wood[:, cx + dx]
        y = cy
        while y > 0 and (col[y - 1] or col[max(0, y - 2)]):
            y -= 1
        tops.append(y)
        y = cy
        while y < H - 1 and (col[y + 1] or col[min(H - 1, y + 2)]):
            y += 1
        bots.append(y)
    L, R, T, B = max(lefts) + 2, min(rights) - 2, max(tops) + 3, min(bots) - 3
    return [int(L), int(T), int(R - L + 1), int(B - T + 1)]


# ───────────────────────── 键帽：象牙色键面 + 黄铜键身 + 墨线；按下 = 键面往下沉 2 格、键身变矮、键面暗一点、四周一圈暖光 ─────────────────────────
FONT5 = {
    'W': ['X...X', 'X...X', 'X...X', 'X.X.X', 'X.X.X', 'XX.XX', 'X...X'],
    'A': ['.XXX.', 'X...X', 'X...X', 'XXXXX', 'X...X', 'X...X', 'X...X'],
    'S': ['.XXXX', 'X....', 'X....', '.XXX.', '....X', '....X', 'XXXX.'],
    'D': ['XXXX.', 'X...X', 'X...X', 'X...X', 'X...X', 'X...X', 'XXXX.'],
}
FONT3 = {'S': ['.XX', 'X..', '.X.', '..X', 'XX.'], 'H': ['X.X', 'X.X', 'XXX', 'X.X', 'X.X'], 'I': ['XXX', '.X.', '.X.', '.X.', 'XXX'],
         'F': ['XXX', 'X..', 'XX.', 'X..', 'X..'], 'T': ['XXX', '.X.', '.X.', '.X.', '.X.']}
ARROW = ['..X..', '.XXX.', 'XXXXX', '.XXX.', '.XXX.']
KEY = dict(top='#efe3c8', top_hi='#fbf3dc', top_lo='#d9c59a', top_dn='#e2d0a6', glyph='#2f271a',
           side='#b07a2e', side_lo='#7a5420', side_hi='#d29353', glow='#ffd878')


def keycap(w, h, glyph_rows, pressed=False, depth=4):
    """键面 w×h（象牙色、上沿一行亮、下沿一行暗、四角缺一格），键身 depth 格黄铜（按下时 2 格），字居中。"""
    d = 2 if pressed else depth
    pad = 2
    Wc, Hc = w + 2 * pad, h + depth + 2 * pad + 1
    img = np.zeros((Hc, Wc, 4), np.uint8)
    x0 = pad
    y0 = pad + (depth - d)                                  # 按下：整块往下沉，键身变矮
    # 键身（前脸）
    for y in range(y0 + h - 1, y0 + h + d):
        for x in range(x0, x0 + w):
            img[y, x] = hx(KEY['side_lo'] if y == y0 + h + d - 1 else (KEY['side_hi'] if x == x0 else KEY['side']))
    # 键面
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            c = KEY['top_dn'] if pressed else KEY['top']
            if y == y0:
                c = KEY['top_hi'] if not pressed else KEY['top']
            elif y == y0 + h - 1:
                c = KEY['top_lo']
            img[y, x] = hx(c)
    for (x, y) in ((x0, y0), (x0 + w - 1, y0), (x0, y0 + h + d - 1), (x0 + w - 1, y0 + h + d - 1)):
        img[y, x] = 0                                        # 四角缺一格（圆角）
    # 字
    gh = len(glyph_rows)
    gw = max(len(r) for r in glyph_rows)
    gx = x0 + (w - gw) // 2
    gy = y0 + (h - 1 - gh) // 2 + (1 if h - 1 - gh > 1 else 0)
    for j, row in enumerate(glyph_rows):
        for i, ch in enumerate(row):
            if ch == 'X':
                img[gy + j, gx + i] = hx(KEY['glyph'])
    m = img[..., 3] > 0
    img[V.ring_out_(m)] = hx(INK)
    if pressed:                                              # 按下：墨线外一圈暖光（半透明）
        m2 = img[..., 3] > 0
        img[V.ring_out_(m2)] = hx(KEY['glow'], 150)
    return img


def text_rows(word, font, gap=1):
    rows = [''] * len(next(iter(font.values())))
    for k, ch in enumerate(word):
        g = font[ch]
        for j in range(len(rows)):
            rows[j] += g[j] + ('.' * gap if k < len(word) - 1 else '')
    return rows


def shift_glyph():
    t = text_rows('SHIFT', FONT3)
    a = ARROW
    rows = []
    for j in range(5):
        rows.append(a[j] + '..' + t[j])
    return rows


def key_frames(name):
    if name == 'shift':
        g = shift_glyph()
        w, h = len(g[0]) + 8, 11
    else:
        g = FONT5[name.upper()]
        w, h = 11, 11
    return [keycap(w, h, g, False), keycap(w, h, g, True)]


# 鼠标：象牙色机身、左右键中间一道缝、滚轮、往上弯的线；第 2 帧左右两边两道动线（「动鼠标」），第 3 帧左键按下（暗一档 + 暖光）
MOUSE = ['....kk.......',
         '.....k.......',
         '.....k.......',
         '...kkkkkk....',
         '..kaaakbbk...',
         '.kaaaakbbbk..',
         '.kaaaawbbbk..',
         '.kaaaakbbbk..',
         '.kkkkkkkkkk..',
         '.kccccccccck.',
         '.kccccccccck.',
         '.kccccccccck.',
         '.kccccccccck.',
         '..kccccccck..',
         '..kcccccccdk.',
         '...kcccccdk..',
         '....kkkkkk...']


def mouse_frames():
    base = {'k': hx(INK), 'a': hx(KEY['top']), 'b': hx(KEY['top']), 'c': hx(KEY['top']), 'd': hx(KEY['top_lo']), 'w': hx('#5c5048')}
    W_, H_ = 21, 19
    out = []
    for mode in ('plain', 'move', 'click'):
        cols = dict(base)
        if mode == 'click':
            cols['a'] = hx(KEY['top_dn'])
        rows = MOUSE
        img = np.zeros((H_, W_, 4), np.uint8)
        ox, oy = 4, 1
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch != '.':
                    img[oy + j, ox + i] = cols[ch]
        # 机身下半截右边一条暗（立体）
        if mode == 'move':
            for (x, y) in ((1, 9), (1, 10), (1, 11), (0, 10), (2, 8), (2, 12)):
                img[oy + y - 1, x] = hx(KEY['side'])
            for (x, y) in ((19, 9), (19, 10), (19, 11), (20, 10), (18, 8), (18, 12)):
                img[oy + y - 1, x] = hx(KEY['side'])
        if mode == 'click':
            m = np.zeros(img.shape[:2], bool)
            for j, r in enumerate(rows):
                for i, ch in enumerate(r):
                    if ch == 'a':
                        m[oy + j, ox + i] = True
            ring = V.ring_out_(V._dilate8(m)) & (img[..., 3] == 0)
            img[ring] = hx(KEY['glow'], 150)
        out.append(img)
    return out


# ───────────────────────── 「勾」印章：盖下去 5 帧（悬在空中大而淡 → 砸下压扁 + 四道冲击线 → 回弹略大 → 落定 + 墨点 → 定住） ─────────────────────────
STAMP = dict(fill='#9ad84a', edge='#1e3a12', dim='#cfe8a8', ink='#6fae2c')   # tutorial.ts hud.stamp


def stamp_img(R, sx=1.0, sy=1.0, faint=False, splat=False, lines=False, S=40, seed=0):
    rng = np.random.default_rng(seed)
    c = S / 2 - 0.5
    yy, xx = np.mgrid[:S, :S].astype(float)
    u = (xx - c) / sx
    v = (yy - c) / sy
    r = np.hypot(u, v)
    ring = np.abs(r - R) < 1.3
    # 勾：两段粗线（左下短、右上长）
    def seg(ax, ay, bx, by, w):
        dx, dy = bx - ax, by - ay
        t = np.clip(((u - ax) * dx + (v - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        return np.hypot(u - (ax + t * dx), v - (ay + t * dy)) < w
    chk = seg(-0.48 * R, 0.02 * R, -0.12 * R, 0.4 * R, 1.55) | seg(-0.12 * R, 0.4 * R, 0.52 * R, -0.42 * R, 1.55)
    m = ring | chk
    img = np.zeros((S, S, 4), np.uint8)
    col = hx(STAMP['dim'] if faint else STAMP['fill'])
    img[m] = col
    # 印泥不匀：零星缺几格、几格深一点
    if not faint:
        gaps = m & (rng.random((S, S)) < 0.06)
        img[gaps & ring] = 0
        img[m & (rng.random((S, S)) < 0.12) & (img[..., 3] > 0)] = hx(STAMP['ink'])
    else:
        img[m & ((xx + yy) % 2 == 0)] = 0                    # 悬空那帧：隔一格一个点，看着淡
    mm = img[..., 3] > 0
    if not faint:
        img[V.ring_out_(mm)] = hx(STAMP['edge'])
    if splat:                                                # 砸下去溅出几颗印泥
        for a in rng.uniform(0, 2 * np.pi, 9):
            rr = R * sx + rng.uniform(3, 6)
            X, Y = int(round(c + rr * np.cos(a))), int(round(c + rr * np.sin(a) * sy / sx))
            if 0 <= X < S and 0 <= Y < S:
                img[Y, X] = hx(STAMP['fill'])
    if lines:                                                # 冲击线：四个斜角各一道短线
        for ang in (np.pi / 4, 3 * np.pi / 4, 5 * np.pi / 4, 7 * np.pi / 4):
            for t in range(3):
                rr = R * 1.25 + 2 + t
                X, Y = int(round(c + rr * np.cos(ang) * sx)), int(round(c + rr * np.sin(ang) * sy))
                if 0 <= X < S and 0 <= Y < S:
                    img[Y, X] = hx('#fff4c8')
    return img


def stamp_frames():
    R = 10
    return [stamp_img(R * 1.45, faint=True, seed=1),
            stamp_img(R, 1.18, 0.82, lines=True, seed=2),
            stamp_img(R * 1.08, seed=3, splat=True),
            stamp_img(R, seed=4, splat=True),
            stamp_img(R, seed=4)]


def trim_board(path):
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    rgb = a[..., :3]
    bg = V.white_bg(rgb, lo=210, sat=40)
    a[bg] = 0
    for _ in range(2):
        m = a[..., 3] > 0
        P_ = np.pad(m, 1)
        H, W = m.shape
        edge = m & ~(P_[0:H, 1:W + 1] & P_[2:H + 2, 1:W + 1] & P_[1:H + 1, 0:W] & P_[1:H + 1, 2:W + 2])
        c = a[..., :3].astype(int)
        a[edge & (c.min(-1) > 170) & (np.ptp(c, -1) < 45)] = 0
    c = a[..., :3].astype(int)
    a[(c.min(-1) > 200) & (np.ptp(c, -1) < 40)] = 0           # 卷涡圈里透出来的白底（木牌本身没有白色）
    ys, xs = np.where(a[..., 3] > 0)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    if V.has_outline(a) < 0.5:
        a = np.pad(a, ((1, 1), (1, 1), (0, 0)))
        m = a[..., 3] > 0
        a[V.ring_out_(m)] = hx(INK)
    return a


def build(manifest=False, board_file='board2_s400_51.png'):
    import px_export_showroom as EX
    ART.mkdir(parents=True, exist_ok=True)
    ents = []
    bd = trim_board(RAW / board_file)
    slot = board_slot(bd)
    Image.fromarray(bd).save(ART / 'ui_tut_board.png')
    H, W = bd.shape[:2]
    ents.append({'id': 'ui_tut_board', 'type': 'image', 'path': 'art/ui/px/ui_tut_board.png', 'width': W, 'height': H, 'displayHeight': H * 2,
                 'origin': [0.5, 0], 'pixelArt': True, 'status': 'sample', 'slot': slot,
                 'note': '教学提示木牌（屏幕上方正中）：深色油橡木板，两头是剑格护手样的黄铜端头（上下卷成涡、外面一颗配重球，和档位表的剑格一套），'
                         '上下沿一条铆钉黄铜条，顶上正中一顶小王冠。Codex 三选一样图里的第 2 种 → PixelLab 转原生像素。'
                         'slot = 放图标和一行字的空位 [左, 上, 宽, 高]（美术像素，相对本图左上，左右往里收了 2 格、上下 3 格）。锚点 = 顶边中点。'})
    for nm in ('shift', 'w', 'a', 's', 'd'):
        fr = key_frames(nm)
        Image.fromarray(np.concatenate(fr, axis=1)).save(ART / f'ui_tut_key_{nm}.png')
        h, w = fr[0].shape[:2]
        ents.append({'id': f'ui_tut_key_{nm}', 'type': 'spritesheet', 'path': f'art/ui/px/ui_tut_key_{nm}.png', 'frameWidth': w, 'frameHeight': h,
                     'frames': 2, 'displayHeight': h * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                     'note': f'键帽「{nm.upper()}」：象牙色键面 + 黄铜键身 + 墨线，{"左边一个上箭头、右边 SHIFT 字样" if nm == "shift" else "字母是手排的 5×7 像素字"}。'
                             '第 0 帧 = 平时，第 1 帧 = 按下（键面沉 2 格、键身变矮、键面暗一点、外面一圈暖光）。'
                             '「按住」= 停在第 1 帧；「点按」= 0 → 1 → 0 快速一下。WASD 四个键可以排成倒 T 字，各自亮。'})
    mf = mouse_frames()
    Image.fromarray(np.concatenate(mf, axis=1)).save(ART / 'ui_tut_mouse.png')
    h, w = mf[0].shape[:2]
    ents.append({'id': 'ui_tut_mouse', 'type': 'spritesheet', 'path': 'art/ui/px/ui_tut_mouse.png', 'frameWidth': w, 'frameHeight': h, 'frames': 3,
                 'displayHeight': h * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                 'note': '鼠标图标（和键帽一套色：象牙色机身、墨线、滚轮），3 帧：0 = 平时，1 = 两边各一道动线（「动鼠标」转向用，可以和 0 来回切），2 = 左键按下（暗一档 + 暖光）。'})
    sf = stamp_frames()
    Image.fromarray(np.concatenate(sf, axis=1)).save(ART / 'ui_tut_stamp.png')
    h, w = sf[0].shape[:2]
    ents.append({'id': 'ui_tut_stamp', 'type': 'spritesheet', 'path': 'art/ui/px/ui_tut_stamp.png', 'frameWidth': w, 'frameHeight': h, 'frames': len(sf),
                 'fps': 16, 'loop': False, 'hold': [1, 1, 1, 1, 6], 'displayHeight': h * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                 'note': '完成一步时盖上去的「勾」印章（绿：tutorial.ts hud.stamp 的颜色），5 帧，每帧按这一帧的大小重新画（不是拿一张图缩放）：'
                         '悬在空中大而淡（隔格点）→ 砸下压扁 + 四个斜角冲击线 → 回弹略大 + 溅出印泥点 → 落定 + 印泥点 → 定住。'
                         '印泥不匀（零星缺格、几格深一点），墨绿描边。盖在木牌的图标上（锚点 = 中心），播完停在最后一帧。'})
    if manifest:
        EX.upsert(ents)
    print('登记', [e['id'] for e in ents], '木牌', W, H, '空位', slot)
    return bd, slot


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == 'board':
        n = int(a[1]) if len(a) > 1 else 2
        PR.step(f'tut_board_{n}', 3, lambda s_: convert_board(n))
    elif a[0] == 'build':
        build(manifest='--manifest' in a)
    else:
        raise SystemExit(__doc__)

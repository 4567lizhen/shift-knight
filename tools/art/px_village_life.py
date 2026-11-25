"""村庄教学关「会动的生气」（2026-11-25 主线派活）：蝴蝶 2 种、鸟（俯视小剪影 + 地上的影子）、橡树落叶、会晃的草丛 4 种、小花丛 4 种。

    python tools/art/px_village_life.py [--manifest]

都是十来像素的小东西，AI 转像素会糊成一团，所以每一帧都直接按像素画（像素图手绘的常规做法）：
蝴蝶、鸟、落叶用字符图一帧帧写出来；草丛、花丛每一帧按这一帧的风重新画每根草叶 / 花茎（叶尖、花头跟着摆 0–2 格，根不动），不是整张图挪。
颜色：草叶、花茎用草地第二版的 8 档草色，落叶用橡树改绿后的那几档，木色、墨线和栅栏同一套。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_palette as PAL  # noqa: E402
import px_village as V  # noqa: E402

ART = V.ART
INK = '#2f271a'


def hx(h, a=255):
    return np.array(list(PAL.rgb(h)) + [a], np.uint8)


def from_map(rows, cols, W=None, H=None, ox=0, oy=0):
    """字符图 → RGBA。cols: 字符 → 颜色（'.' 透明）。画在 W×H 画布的 (ox, oy)。"""
    h, w = len(rows), max(len(r) for r in rows)
    W, H = W or w, H or h
    img = np.zeros((H, W, 4), np.uint8)
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch != '.' and ch in cols:
                img[oy + j, ox + i] = cols[ch]
    return img


# ───────────────────────── 蝴蝶：从上往下看，翅膀张开 → 半合 → 合上（只剩一条）→ 半合，4 帧一循环 ─────────────────────────
BF_OPEN = ['.kkk.....kkk.',
           'kaaak...kaaak',
           'kabaak.kaabak',
           'kaaaakkkaaaak',
           '.kaaakckaaak.',
           '..kkkkckkkk..',
           '.kbbakckabbk.',
           '.kbak.k.kabk.',
           '..kk.....kk..']
BF_HALF = ['.............',
           '...kk...kk...',
           '..kaak.kaak..',
           '..kabakabak..',
           '..kaakckaak..',
           '...kkkckkk...',
           '...kbkckbk...',
           '....k.k.k....',
           '.............']
BF_SHUT = ['.............',
           '.............',
           '.....kkk.....',
           '.....kak.....',
           '.....kck.....',
           '.....kak.....',
           '.....kbk.....',
           '......k......',
           '.............']
BUTTERFLY = {   # 名字: (翅膀主色, 斑点色)
    'butterfly_orange': ('#e9a02e', '#f4f8ee'),     # 橙色带白点（像帝王蝶）
    'butterfly_white': ('#f4f0dc', '#c9b96a'),      # 米白带淡黄（菜粉蝶）
}


def butterfly(name):
    a, b = BUTTERFLY[name]
    cols = {'k': hx(INK), 'a': hx(a), 'b': hx(b), 'c': hx('#3a2c1e')}
    seq = [BF_OPEN, BF_HALF, BF_SHUT, BF_HALF]
    return [from_map(m, cols, 13, 10, 0, 1) for m in seq]


# ───────────────────────── 鸟：俯视看到的背（头朝右），翅膀展开 → 往上抬（变短）→ 收到最短 → 往下压，4 帧 ─────────────────────────
BIRD = [
    ['..kk.......',
     '..kak......',
     '...kak.....',
     '....kak....',
     '.k...kaak..',
     'kbkkkbbbbak',
     '.k...kaak..',
     '....kak....',
     '...kak.....',
     '..kak......',
     '..kk.......'],
    ['...........',
     '...........',
     '...kk......',
     '....kak....',
     '.k...kaak..',
     'kbkkkbbbbak',
     '.k...kaak..',
     '....kak....',
     '...kk......',
     '...........',
     '...........'],
    ['...........',
     '...........',
     '...........',
     '.....kk....',
     '.k...kak...',
     'kbkkkbbbbak',
     '.k...kak...',
     '.....kk....',
     '...........',
     '...........',
     '...........'],
    ['...........',
     '...........',
     '..kk.......',
     '...kaak....',
     '.k..kaak...',
     'kbkkkbbbbak',
     '.k..kaak...',
     '...kaak....',
     '..kk.......',
     '...........',
     '...........'],
]


def bird():
    cols = {'k': hx('#2f2a28'), 'a': hx('#5c5048'), 'b': hx('#7d6b5a')}
    fr = [from_map(m, cols, 11, 11) for m in BIRD]
    sh = []
    for f in fr:
        s = np.zeros_like(f)
        s[f[..., 3] > 0] = [0, 0, 0, 60]
        sh.append(s)
    return fr, sh


# ───────────────────────── 橡树落叶：一片叶子在空中翻（正面 → 斜 → 侧着只剩一条 → 背面 → 斜 → 侧），6 帧 ─────────────────────────
LEAF = [
    ['..k.k..',
     '.kakak.',
     'kaalaak',
     '.kalak.',
     'kaalaak',
     '.kalk..',
     '..kk...',
     '...k...'],
    ['.......',
     '..kk...',
     '.kaak..',
     '.kalak.',
     '..kalk.',
     '.kalak.',
     '..kk...',
     '...k...'],
    ['.......',
     '.......',
     '.....k.',
     '....kk.',
     '...kk..',
     '..kk...',
     '.kk....',
     '.......'],
    ['..k.k..',
     '.kbkbk.',
     'kbbdbbk',
     '.kbdbk.',
     'kbbdbbk',
     '.kbdk..',
     '..kk...',
     '...k...'],
    ['.......',
     '...kk..',
     '..kbbk.',
     '.kbdbk.',
     '.kbdk..',
     '.kbdbk.',
     '...kk..',
     '...k...'],
    ['.......',
     '.......',
     '.k.....',
     '.kk....',
     '..kk...',
     '...kk..',
     '....kk.',
     '.......'],
]
LEAF_COLS = {   # 正面主色 / 叶脉、背面主色 / 背面叶脉（橡树改绿后的那几档）
    'leaf_green': ('#7a8d40', '#526c36', '#93a452', '#7a8d40'),
    'leaf_yellow': ('#b6b927', '#93a452', '#c1ca62', '#b6b927'),
}


def leaf(name):
    a, l, b, d = LEAF_COLS[name]
    cols = {'k': hx('#405127'), 'a': hx(a), 'l': hx(l), 'b': hx(b), 'd': hx(d)}
    return [from_map(m, cols, 8, 8) for m in LEAF]


# ───────────────────────── 会晃的草丛、小花丛：每帧按风重画每根草叶 / 花茎 ─────────────────────────
G = V.GRASS_SHADES          # 0 最暗 … 7 最亮
N_SWAY = 6


def _stem(img, x0, y0, h, lean, bend, cols_by_t):
    """一根草叶 / 花茎：根在 (x0, y0) 不动，往上 h 格；第 t 格往旁边偏 round(lean*t/h + bend*(t/h)^2)。返回顶点。"""
    pts = []
    for t in range(h + 1):
        f = t / max(1, h)
        x = x0 + int(round(lean * f + bend * f * f))
        y = y0 - t
        pts.append((x, y))
    for t, (x, y) in enumerate(pts):
        if 0 <= y < img.shape[0] and 0 <= x < img.shape[1]:
            img[y, x] = cols_by_t(t, h)
    # 相邻两格横着差 1 以上时补一格，别断开
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if abs(x2 - x1) > 1:
            xm = (x1 + x2) // 2
            if 0 <= y1 < img.shape[0] and 0 <= xm < img.shape[1]:
                img[y1, xm] = img[y1, x1]
    return pts[-1]


def blade_col(t, h):
    """草丛比地上的草亮一截（不然晃起来看不出来）：根 G2、下半 G4、上半 G5、叶尖下一格 G6、叶尖 G7。"""
    if t == 0:
        return hx(G[2])
    if t == h:
        return hx(G[7])
    if t >= h - 1:
        return hx(G[6])
    return hx(G[4] if t < h * 0.4 else G[5])


def backing(img, before):
    """每根叶子背光那侧（左边）垫一格深绿，草丛和地上的草分得开；只垫下面 2/3。"""
    H, W = img.shape[:2]
    new = (img[..., 3] > 0) & ~before
    ys, xs = np.where(new)
    for y, x in zip(ys, xs):
        if x > 0 and img[y, x - 1, 3] == 0 and y > H * 0.33:
            img[y, x - 1] = hx(G[1])


def root_shadow(img, yb):
    """根底的影：只在有叶根的格子下面、隔一格点一格深色（不画整条横线）。"""
    H, W = img.shape[:2]
    xs = np.where(img[yb, :, 3] > 0)[0]
    for x in xs:
        if yb + 1 < H and img[yb + 1, x, 3] == 0 and x % 2 == 0:
            img[yb + 1, x] = hx(G[0], 200)


TUFTS = {   # 名字: 画布宽高, 根的 y, 草叶 [(根 x, 高, 歪)], 摆幅（最高那根叶尖最多偏几格）, 顶上有没有穗
    'tuft_short': (14, 10, 9, [(3, 4, -2), (5, 6, -1), (6, 5, 0), (7, 7, 0), (8, 5, 1), (9, 6, 1), (10, 4, 2), (6, 3, -1), (8, 3, 1)], 1.2, False),
    'tuft_tall': (14, 16, 15, [(4, 9, -2), (5, 12, -1), (7, 13, 0), (8, 11, 1), (9, 13, 2), (10, 8, 3)], 2.0, False),
    'tuft_seed': (14, 16, 15, [(4, 10, -2), (6, 13, 0), (8, 12, 1), (10, 9, 2), (5, 6, -1), (9, 5, 1)], 2.0, True),
    'tuft_wide': (20, 10, 9, [(2, 3, -2), (4, 5, -1), (6, 4, -1), (7, 6, 0), (9, 5, 0), (10, 7, 0), (12, 5, 1), (13, 6, 1), (15, 4, 2), (17, 3, 2), (8, 3, 0), (11, 3, 1)], 1.2, False),
}


def tuft(name):
    W, H, yb, blades, amp, seed = TUFTS[name]
    out = []
    for k in range(N_SWAY):
        t = 2 * np.pi * k / N_SWAY
        img = np.zeros((H + 1, W, 4), np.uint8)
        for i, (x0, h, lean) in enumerate(blades):
            ph = i * 0.55
            hmax = max(b[1] for b in blades)
            bend = amp * (h / hmax) * np.sin(t - ph)                 # 风一阵阵从左往右过去：相邻几根错开一点相位
            tip = _stem(img, x0, yb, h, lean, bend, blade_col)
            if seed and h >= 9:                                       # 穗：叶尖上面两格浅麦色、一格亮
                x, y = tip
                for dy, c in ((0, '#c9b96a'), (-1, '#e4d197'), (-2, '#c9b96a')):
                    if 0 <= y + dy < H:
                        img[y + dy, x] = hx(c)
                if 0 <= y - 1 < H and 0 <= x + 1 < W:
                    img[y - 1, x + 1] = hx('#b89143')
        backing(img, np.zeros(img.shape[:2], bool))
        root_shadow(img, yb)
        out.append(img)
    return out


BLOOMS = {   # 名字: 花瓣色, 花心色, 花茎 [(根 x, 高, 歪)], 叶片
    'bloom_daisy': ('#f4f8ee', '#e9b64a', [(4, 7, -2), (7, 9, 0), (10, 6, 2)]),
    'bloom_poppy': ('#d24a2c', '#2f271a', [(5, 8, -1), (8, 6, 1), (10, 9, 2)]),
    'bloom_cornflower': ('#5f8fd8', '#3a5aa0', [(4, 8, -1), (6, 6, -2), (9, 9, 1)]),
    'bloom_buttercup': ('#f2d23a', '#c08f2e', [(3, 6, -2), (6, 8, 0), (8, 7, 1), (11, 6, 2)]),
}


def bloom(name):
    pet, mid, stems = BLOOMS[name]
    W, H, yb = 15, 15, 13
    out = []
    for k in range(N_SWAY):
        t = 2 * np.pi * k / N_SWAY
        img = np.zeros((H, W, 4), np.uint8)
        # 底下一小团叶子（3–4 根短叶，跟着晃 1 格）
        for i, (x0, h, lean) in enumerate([(5, 3, -2), (7, 4, 0), (9, 3, 2), (6, 2, -1), (8, 2, 1)]):
            _stem(img, x0, yb, h, lean, 0.8 * np.sin(t - i * 0.5), lambda tt, hh: hx(G[2] if tt == 0 else (G[6] if tt == hh else G[4])))
        for i, (x0, h, lean) in enumerate(stems):
            bend = 1.6 * (h / 9) * np.sin(t - i * 0.8)
            x, y = _stem(img, x0, yb, h, lean, bend, lambda tt, hh: hx(G[2] if tt < hh * 0.5 else G[4]))
            # 花头：十字 5 格花瓣 + 花心；朝风倒的那一帧花头歪一格（花心偏）
            for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                X, Y = x + dx, y - 1 + dy
                if 0 <= X < W and 0 <= Y < H:
                    img[Y, X] = hx(pet)
            if 0 <= y - 1 < H:
                img[y - 1, x] = hx(mid)
            # 花瓣外一圈墨线（只描上和两边，花茎那面不描）
            for dx, dy in ((0, -2), (-1, -1), (1, -1), (-2, 0), (2, 0), (-1, 1), (1, 1)):
                X, Y = x + dx, y - 1 + dy
                if 0 <= X < W and 0 <= Y < H and img[Y, X, 3] == 0:
                    img[Y, X] = hx(INK)
        root_shadow(img, yb)
        out.append(img)
    return out


def sheet(frames):
    return np.concatenate(frames, axis=1)


def build(manifest=False):
    import px_export_showroom as EX
    ART.mkdir(parents=True, exist_ok=True)
    ents = []
    got = {}

    def add(iid, fn, frames, fps, note, origin=(0.5, 1.0), extra=None):
        Image.fromarray(sheet(frames)).save(ART / fn)
        h, w = frames[0].shape[:2]
        e = {'id': iid, 'type': 'spritesheet', 'path': f'art/village/px/{fn}', 'frameWidth': w, 'frameHeight': h,
             'frames': len(frames), 'fps': fps, 'loop': True, 'displayHeight': h * 2, 'origin': list(origin),
             'pixelArt': True, 'status': 'sample', 'note': note}
        if extra:
            e.update(extra)
        ents.append(e)
        got[iid] = frames
    for nm, zh in (('butterfly_orange', '橙色带白点'), ('butterfly_white', '米白带淡黄')):
        add(f'village_px_{nm}', f'{nm}.png', butterfly(nm), 12,
            f'蝴蝶（{zh}），从上往下看，扇翅 4 帧循环：张开 → 半合 → 合上（只剩一条）→ 半合。每帧按像素画的。锚点 = 中心；'
            '代码让它沿弯弯曲曲的路线慢慢飘（飞行本身是整只移动，翅膀是逐帧扇），离地高度用一个小影子表示也行。', origin=(0.5, 0.5))
    bf, bs = bird()
    add('village_px_bird', 'bird.png', bf, 10,
        '鸟（俯视看到的背，头朝右），扇翅 4 帧循环：展开 → 往上抬（翼展变短）→ 收到最短 → 往下压。往左飞就水平翻转。'
        '一群 = 代码放 5–9 只、错开起始帧、排成松散的人字，从画面一边飞到另一边。锚点 = 中心。', origin=(0.5, 0.5))
    add('village_px_bird_shadow', 'bird_shadow.png', bs, 10,
        '鸟在地上的影子（和 village_px_bird 同帧同形，半透明黑），贴在地上、往右下偏一段（鸟在高处）跟着鸟走，帧号和鸟一样。', origin=(0.5, 0.5))
    for nm, zh in (('leaf_green', '绿'), ('leaf_yellow', '黄绿')):
        add(f'village_px_{nm}', f'{nm}.png', leaf(nm), 8,
            f'橡树落叶（{zh}，和改绿后的树冠同一套色），在空中翻 6 帧循环：正面 → 斜 → 侧着只剩一条 → 背面（浅一档、叶脉深）→ 斜 → 侧。'
            '代码从树冠里随机位置放出来，往下飘、左右荡，落地后停在最后看到的那帧淡出。锚点 = 中心。', origin=(0.5, 0.5))
    for nm, zh in (('tuft_short', '矮草丛'), ('tuft_tall', '高草'), ('tuft_seed', '带穗的草'), ('tuft_wide', '宽草丛')):
        add(f'village_px_{nm}', f'{nm}.png', tuft(nm), 6,
            f'会晃的{zh}，{N_SWAY} 帧循环：每一帧按风重画每根草叶（根不动、叶尖往右摆 0–2 格再回来，相邻几根错开相位，像一阵阵风吹过）。'
            '颜色用草地第二版的草色，叶根深、叶尖亮，根底一格影。锚点 = 根底中点；种在草地上，同一种别挨着放同一帧（起始帧随机）。')
    for nm, zh in (('bloom_daisy', '白雏菊'), ('bloom_poppy', '红罂粟'), ('bloom_cornflower', '蓝矢车菊'), ('bloom_buttercup', '黄毛茛')):
        add(f'village_px_{nm}', f'{nm}.png', bloom(nm), 6,
            f'会晃的小花丛（{zh}），{N_SWAY} 帧循环：底下一小团叶子、3–4 根花茎，每帧按风重画花茎，花头跟着摆 0–2 格；花瓣带墨线。'
            '锚点 = 根底中点。比 village_px_flowers_* 那几丛（静态的大花丛）小，撒在栅栏边、路边、房前。')
    if manifest:
        EX.upsert(ents)
    print('登记', [e['id'] for e in ents])
    return got


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    build(manifest='--manifest' in sys.argv)

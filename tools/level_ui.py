"""
关卡选择界面 + 图鉴的像素素材（2026-11-27 Jacky 选了 B 版「铆钉铁板 + 铜管」，概念图在 docs/调研/关卡选择/concept_b_*.png）。
和暂停 / 结算、血条同一套流水线（tools/menu_art.py 的函数）：Codex 出干净的分块图（纯绿底）→ 抠底、切块、缩到美术尺寸 →
PixelLab edit-images-v2 按参考图重画成原生像素画 → 挑好的拼进 public/assets/art/ui/px/ui_lvl_*。

    python tools/level_ui.py prep parts|kit           Codex 图 → 起始帧/（卷轴、铜管轴、铁板、标题牌；小方块、锁、返回键、地形框、详情卡）
    python tools/level_ui.py prep covers|terrain      封面、地形小图的起始帧（尺寸按 pack 好的卷轴窗口、地形框窗口量出来，先 pack 框）
    python tools/level_ui.py px <组> [seed]            PixelLab 重画一组（组见 GROUPS），出到 pixellab/<组>_<seed>/，报扣了几次、剩几次
    python tools/level_ui.py pack <素材> <目录> ...      挑中的拼进 public（素材见 PACK），量好的留空区域写进 正式素材/measure.json
    python tools/level_ui.py sheet                    铁板 + 左右铜管轴拼成展开卷轴 ui_lvl_sheet

封面（4 张）、地形（4 张）各拼成一张图一次重画（每张都 > 128 格，PixelLab 一次只回 1 张；拼起来 4 张只扣 1 次），回来再切开。
PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import base64
import io
import json
import sys
from collections import deque
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
import menu_art as M  # noqa: E402

DIR = ROOT / 'docs' / '调研' / '关卡选择' / '正式素材'
INIT = DIR / '起始帧'
PUB = M.PUB
MEASURE = DIR / 'measure.json'
# 风格参考：暂停界面的菜单铁板（B 版就是照它的铆钉铁板 + 黄铜画的）；画面类（封面、地形）用主菜单那张图裁一块
UI_REF = PUB / 'ui_pause_panel.png'
SCENE_REF = DIR / 'ref_scene.png'

_KEEP = M._KEEP
_KEEP_SCENE = ('Keep every shape, color, light and position exactly as in the input image; only clean it up into crisp native pixel art: '
               'hard pixel edges, clear readable shapes, clean color clusters, no blur, no noise, no dithering mess. Keep it a full rectangular picture '
               'that fills the whole canvas edge to edge. No text, no frame.')
_IRON = 'steampunk-medieval: dark riveted iron with polished brass trim, brass pipes and small gears'


def measure() -> dict:
    return json.loads(MEASURE.read_text(encoding='utf-8')) if MEASURE.exists() else {}


def save_measure(key: str, val):
    m = measure()
    m[key] = val
    MEASURE.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')


# ---------------------------------------------------------------- 量图
def opaque(im: Image.Image):
    a = im.split()[3].load()
    w, h = im.size
    return [[a[x, y] >= 128 for x in range(w)] for y in range(h)]


def holes(im: Image.Image):
    """被框围住、从图边走不到的透明格子（四连通），按连通块返回 [(格数, bbox)]，大的在前"""
    w, h = im.size
    op = opaque(im)
    seen = [[False] * w for _ in range(h)]
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not op[y][x] and not seen[y][x]:
                seen[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not op[y][x] and not seen[y][x]:
                seen[y][x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and not op[ny][nx]:
                seen[ny][nx] = True
                q.append((nx, ny))
    out = []
    for y0 in range(h):
        for x0 in range(w):
            if op[y0][x0] or seen[y0][x0]:
                continue
            q = deque([(x0, y0)])
            seen[y0][x0] = True
            pts = []
            while q:
                x, y = q.popleft()
                pts.append((x, y))
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and not op[ny][nx]:
                        seen[ny][nx] = True
                        q.append((nx, ny))
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            out.append((len(pts), (min(xs), min(ys), max(xs) + 1, max(ys) + 1)))
    out.sort(key=lambda t: -t[0])
    return out


def window(im: Image.Image, min_px: int = 30):
    """框中间的透明窗口：所有够大的洞的并集 bbox（铭牌把窗口分成上下两块时也算一整块）→ [左, 上, 宽, 高]"""
    hs = [b for n, b in holes(im) if n >= min_px]
    assert hs, '没找到透明窗口'
    x0 = min(b[0] for b in hs)
    y0 = min(b[1] for b in hs)
    x1 = max(b[2] for b in hs)
    y1 = max(b[3] for b in hs)
    return [x0, y0, x1 - x0, y1 - y0]


def lum(p):
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def dark_rect(im: Image.Image, box, dark: int = 60):
    """box（[左, 上, 宽, 高]）里面从中心往外长出来的深色实心块（写字的地方）→ [左, 上, 宽, 高]"""
    px = im.load()
    x0, y0, bw, bh = box
    cx, cy = x0 + bw // 2, y0 + bh // 2
    ok = lambda x, y: px[x, y][3] >= 128 and lum(px[x, y]) < dark
    l = r = cx
    while l - 1 >= x0 and ok(l - 1, cy):
        l -= 1
    while r + 1 < x0 + bw and ok(r + 1, cy):
        r += 1
    t = b = cy
    while t - 1 >= y0 and ok(cx, t - 1):
        t -= 1
    while b + 1 < y0 + bh and ok(cx, b + 1):
        b += 1
    return [l, t, r - l + 1, b - t + 1]


def grow_dark(im: Image.Image, sx: int, sy: int, dark: int = 60):
    """从 (sx, sy) 起长出深色长方块：按这一行、这一列连续深色的范围，再收到四条边都是深色为止 → [左, 上, 宽, 高]"""
    px = im.load()
    ok = lambda x, y: px[x, y][3] >= 128 and lum(px[x, y]) < dark
    l = r = sx
    while ok(l - 1, sy):
        l -= 1
    while ok(r + 1, sy):
        r += 1
    t = b = sy
    while ok(sx, t - 1):
        t -= 1
    while ok(sx, b + 1):
        b += 1
    # 收边：哪条边上有不深的格子就往里收一格
    for _ in range(20):
        changed = False
        if not all(ok(x, t) for x in range(l, r + 1)):
            t += 1; changed = True
        if not all(ok(x, b) for x in range(l, r + 1)):
            b -= 1; changed = True
        if not all(ok(l, y) for y in range(t, b + 1)):
            l += 1; changed = True
        if not all(ok(r, y) for y in range(t, b + 1)):
            r -= 1; changed = True
        if not changed:
            break
    return [l, t, r - l + 1, b - t + 1]


def run_at(im: Image.Image, x: int, y0: int, y1: int):
    """第 x 列在 [y0, y1) 里第一段不透明格子 → (上, 下)"""
    a = im.split()[3].load()
    t = next((y for y in range(y0, y1) if a[x, y] >= 128), None)
    if t is None:
        return None
    b = t
    while b + 1 < y1 and a[x, b + 1] >= 128:
        b += 1
    return t, b + 1


# ---------------------------------------------------------------- 起始帧
def by_aspect(ps, want):
    """按宽高比把切出来的块对上名字：want = [(名字, 宽/高)]"""
    left = list(ps)
    out = {}
    for name, r in sorted(want, key=lambda t: -t[1]):
        best = min(left, key=lambda p: abs((p[0].width / p[0].height) / r - 1))
        out[name] = best
        left.remove(best)
    return out


def paintings(path: Path, rows: int, cols: int):
    """Codex 的整张画（封面 / 地形）：纯绿底上一格格满幅的长方形画，按行列切开（从原图直接裁，画里的毒绿不会被当底抠掉）"""
    im = Image.open(path).convert('RGB')
    w, h = im.size
    px = im.load()
    green = lambda p: p[1] > 170 and p[0] < 90 and p[2] < 90

    def runs(vals, n):
        out, cur = [], None
        for i, v in enumerate(vals):
            if v and cur is None:
                cur = i
            if not v and cur is not None:
                out.append((cur, i))
                cur = None
        if cur is not None:
            out.append((cur, len(vals)))
        out = sorted(out, key=lambda r: -(r[1] - r[0]))[:n]
        return sorted(out)

    colv = [sum(not green(px[x, y]) for y in range(0, h, 2)) > h // 2 // 4 for x in range(w)]
    xs = runs(colv, cols)
    assert len(xs) == cols, f'{path.name}：切出 {len(xs)} 列，要 {cols} 列'
    res = []
    for r_i in range(rows):
        pass
    cells = []
    for x0, x1 in xs:
        rowv = [sum(not green(px[x, y]) for x in range(x0, x1, 2)) > (x1 - x0) // 2 // 2 for y in range(h)]
        ys = runs(rowv, rows)
        assert len(ys) == rows, f'{path.name}：第 {x0} 列切出 {len(ys)} 行，要 {rows} 行'
        for y0, y1 in ys:
            cells.append((y0, x0, im.crop((x0 + 2, y0 + 2, x1 - 2, y1 - 2))))
    cells.sort(key=lambda c: (c[0] // 100, c[1]))  # 先行后列
    return [c[2] for c in cells]


def cover_fit(im: Image.Image, w: int, h: int) -> Image.Image:
    """裁成 w:h（居中，封面竖图上面多裁一点、下面铭牌那块保留）再按面积缩到 w×h"""
    r = w / h
    if im.width / im.height > r:
        cw = round(im.height * r)
        im = im.crop(((im.width - cw) // 2, 0, (im.width - cw) // 2 + cw, im.height))
    else:
        ch = round(im.width / r)
        im = im.crop((0, (im.height - ch) // 2, im.width, (im.height - ch) // 2 + ch))
    return M.shrink(im.convert('RGBA'), w / im.width).resize((w, h), Image.NEAREST)


# 每块缩到多宽（美术像素）。卷轴按 116 宽；铜管轴按高 300；铁板按宽 496（展开卷轴总宽 = 铁板 + 两根轴，PixelLab 单张最大 512）
PARTS = [('scroll', 116 / 264), ('roller', 1 / 9), ('plate', 1.85), ('title', 5.0)]
PART_SIZE = {'scroll': ('w', 116), 'roller': ('h', 300), 'plate': ('w', 496), 'title': ('w', 200)}
# 小部件三行：敌人方块、选中方块、BOSS 方块 / 小锁、大锁、返回键 / 地形框、详情卡。地形框按窗口宽 152 缩（地形图 150 宽，压在框下 1 格）
KIT = ['tile', 'tile_sel', 'tile_boss', 'lock', 'lock_big', 'back', 'frame', 'card']
KIT_SIZE = {'tile': ('w', 40), 'tile_sel': ('w', 40), 'tile_boss': ('w', 64), 'lock': ('h', 24), 'lock_big': ('h', 48), 'back': ('w', 28),
            'frame': ('hole_w', 152), 'card': ('w', 200)}


def stretch(im: Image.Image, target_h: int, at: float = 0.5) -> Image.Image:
    """起始帧加高（只给 PixelLab 当起始帧）：在高度 at 处，把上面一段（长度 = 左边框上铆钉的间距）循环插进去，
    插的行数取铆钉间距的整数倍，铆钉排列不乱。Codex 出的框比例和要的不一样时用（卷轴、铁板、详情卡）"""
    w, h = im.size
    if target_h <= h:
        return im
    px = im.load()
    a = im.split()[3].load()
    y_lo, y_hi = int(h * 0.25), int(h * 0.75)
    # 左边框：中间那行从左往右第一个不透明格子起 10 格宽，每行取最亮的那格（铆钉是亮点）
    x0 = next(x for x in range(w) if a[x, h // 2] >= 128)
    prof = [max(lum(px[x, y]) for x in range(x0, min(w, x0 + 10))) for y in range(y_lo, y_hi)]
    mean = sum(prof) / len(prof)
    prof = [v - mean for v in prof]

    def corr(k):
        return sum(prof[i] * prof[i + k] for i in range(len(prof) - k)) / (len(prof) - k)
    # 只在 6–24 格里找（4 格以下是铁皮纹理，2026-11-28 第一次算成 4，中段边框插出一排密虚线）
    p = max(range(6, min(25, len(prof) // 2)), key=corr)
    d = max(p, round((target_h - h) / p) * p)
    yc = int(h * at)
    band = im.crop((0, yc - p, w, yc))
    out = Image.new('RGBA', (w, h + d), (0, 0, 0, 0))
    out.alpha_composite(im.crop((0, 0, w, yc)), (0, 0))
    for k in range(0, d, p):
        out.alpha_composite(band, (0, yc + k))
    out.alpha_composite(im.crop((0, yc, w, h)), (0, yc + d))
    print(f'    加高 {h} → {h + d}（铆钉间距 {p}，在 y={yc} 插 {d} 行）')
    return out


def widen(im: Image.Image, target_w: int, at: float) -> Image.Image:
    """起始帧加宽：转 90° 用 stretch（at = 从左往右第几成处插）"""
    r = im.transpose(Image.Transpose.ROTATE_90)  # 原来的上边 → 左边（铆钉间距从上边那条铁量）
    r = stretch(r, target_w, 1 - at)
    return r.transpose(Image.Transpose.ROTATE_270)


def fix_init(im: Image.Image) -> Image.Image:
    """起始帧修两样（只改喂给 PixelLab 的起始帧，PixelLab 照着画，原样不改会原样画出来，2026-11-28 小部件两次都一样）：
    贴着透明、又不够深的边格涂成近黑描边（Codex 原图窗口内沿那条发光线、锁梁高光）；≤ 4 格的封闭小洞用旁边的颜色补上（骷髅冠的缝）"""
    im = im.copy()
    w, h = im.size
    px = im.load()
    small = [b for n, b in holes(im) if n <= 4]
    for x0, y0, x1, y1 in small:
        for y in range(y0, y1):
            for x in range(x0, x1):
                if px[x, y][3] < 128:
                    ring = [px[x + dx, y + dy] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                            if 0 <= x + dx < w and 0 <= y + dy < h and px[x + dx, y + dy][3] >= 128]
                    ring.sort(key=lum)
                    px[x, y] = ring[0][:3] + (255,)
    tr = lambda x, y: not (0 <= x < w and 0 <= y < h) or px[x, y][3] < 128
    edge = [(x, y) for y in range(h) for x in range(w)
            if px[x, y][3] >= 128 and lum(px[x, y]) > 72 and any(tr(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for x, y in edge:
        px[x, y] = (18, 10, 6, 255)
    if small or edge:
        print(f'    起始帧：补小洞 {len(small)} 个，补描边 {len(edge)} 格')
    return im


def prep_fix():
    """小部件起始帧修一遍（见 fix_init），原来的留一份 *_orig.png"""
    for n in GROUPS['small']['names']:
        f = INIT / f'{n}.png'
        o = INIT / f'{n}_orig.png'
        if not o.exists():
            Image.open(f).save(o)
        print(n)
        fix_init(Image.open(o).convert('RGBA')).save(f)


def prep_card_wide():
    """详情卡第二版起始帧（2026-11-28）：第一版按 200 宽缩再加高，左边大图框成了 47×104 的竖条，铁甲野猪、迫击甲虫（约 70 宽）放不下。
    这次先按 170 宽缩，在大图框中间插几段（按上边铁条的铆钉间距）加宽到约 210，再加高到约 150：大图框约 80 宽"""
    ps = M.pieces(DIR / 'codex_kit.png', 300, rows=3)
    if len(ps) > len(KIT):
        keep = sorted(ps, key=lambda p: -p[0].width * p[0].height)[:len(KIT)]
        ps = [p for p in ps if p in keep]
    card = dict(zip(KIT, ps))['card'][0]
    im = M.fit_w(card, 170)
    # 大图框中心在宽度的几成处：从左往右找第二段竖直的亮铜边之间（框左边、框右边）
    win = grow_dark(im, im.width // 5, im.height // 2)
    at = (win[0] + win[2] / 2) / im.width
    im = widen(im, 212, at)
    im = stretch(im, 150, 0.62)
    im.save(INIT / 'card.png')
    print('card', im.size, '大图框中心', round(at, 2))


# 加高到多少、在哪插（高度的几成处）：卷轴插在窗口中段（铭牌上面），详情卡插在名牌下面
STRETCH = {'scroll': (264, 0.45), 'plate': (268, 0.5), 'card': (150, 0.62)}


def size_to(im: Image.Image, how, n):
    if how == 'w':
        return M.fit_w(im, n)
    if how == 'h':
        return M.shrink(im, n / im.height)
    if how == 'hole_w':
        hw = window(im, 200)[2]
        return M.shrink(im, n / hw)
    raise ValueError(how)


def prep(what: str):
    INIT.mkdir(parents=True, exist_ok=True)
    if what == 'parts':
        ps = M.pieces(DIR / 'codex_parts.png', 4000)
        named = by_aspect(ps, PARTS)
        for name, (im, box) in named.items():
            small = size_to(im, *PART_SIZE[name])
            if name in STRETCH:
                small = stretch(small, *STRETCH[name])
            small.save(INIT / f'{name}.png')
            print(f'  {name:9s} {small.size}  （原图 {box}）')
    elif what == 'kit':
        ps = M.pieces(DIR / 'codex_kit.png', 300, rows=3)
        assert len(ps) >= len(KIT), f'只切出 {len(ps)} 块'
        if len(ps) > len(KIT):
            keep = sorted(ps, key=lambda p: -p[0].width * p[0].height)[:len(KIT)]
            ps = [p for p in ps if p in keep]
        for name, (im, box) in zip(KIT, ps):
            small = size_to(im, *KIT_SIZE[name])
            if name in STRETCH:
                small = stretch(small, *STRETCH[name])
            small.save(INIT / f'{name}.png')
            print(f'  {name:9s} {small.size}  （原图 {box}）')
    elif what == 'covers':
        m = measure()['ui_lvl_scroll']
        w, h = m['paint'][2], m['paint'][3]
        cells = paintings(DIR / 'codex_covers.png', 1, 4)
        ims = [cover_fit(c, w, h) for c in cells]
        strip(ims, 'covers', 4)
    elif what == 'terrain':
        m = measure()['ui_lvl_terrain_frame']
        w, h = m['paint'][2], m['paint'][3]
        cells = paintings(DIR / 'codex_terrain.png', 2, 2)
        ims = [cover_fit(c, w, h) for c in cells]
        strip(ims, 'terrain', 2)


GAP = 4  # 拼图里每张画之间留几格黑缝（PixelLab 一次重画整张，回来按格子切开）


def strip(ims, name, cols):
    """几张画拼成一张（cols 列），存起始帧；每格位置记进 measure.json 的 _strip_<名字>"""
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    W, H = cols * w + (cols - 1) * GAP, rows * h + (rows - 1) * GAP
    out = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    boxes = []
    for i, im in enumerate(ims):
        x, y = (i % cols) * (w + GAP), (i // cols) * (h + GAP)
        out.alpha_composite(im, (x, y))
        boxes.append([x, y, w, h])
        im.save(INIT / f'{name}_{i}.png')
    out.save(INIT / f'{name}.png')
    save_measure(f'_strip_{name}', boxes)
    print(f'  {name} 拼图 {out.size}，每张 {w}×{h}')


# ---------------------------------------------------------------- PixelLab
# 每组：names = 起始帧（同一画布一起送），canvas = 补成多大的透明画布（四周留边），ref = 风格参考，bg = 保留底色（满幅的画）
GROUPS = {
    'scroll': {'names': ['scroll'], 'canvas': (136, 288),
               'desc': f'Crisp native pixel art game UI frame ({_IRON}): a tall rolled-up scroll made of a slim riveted dark-iron frame between two thick horizontal '
                       'brass pipe rollers with gear-shaped end caps, a small red valve wheel on top, and a riveted brass name plate across the lower part. '
                       'The big window inside the frame stays an EMPTY transparent hole; the name plate stays flat dark and empty. ' + _KEEP},
    'roller': {'names': ['roller'], 'canvas': (64, 320),
               'desc': f'Crisp native pixel art game UI part ({_IRON}): one thick vertical brass pipe roller with dark iron bands and clamps, two small glowing amber '
                       'lamp windows, gear-shaped brass end caps with small curly ornaments. ' + _KEEP},
    'plate': {'names': ['plate'], 'canvas': (512, 300), 'matte': True,
              'desc': f'Crisp native pixel art game UI panel ({_IRON}): one wide SOLID plate of dark riveted iron with a brass trim border and a row of rivets along '
                      'each edge, a small brass gear at the middle of the bottom edge. The whole inside is ONE flat, plain dark area - SOLID, not hollow, '
                      'nothing drawn on it. ' + _KEEP},
    'title': {'names': ['title'], 'canvas': (224, 64),
              'desc': f'Crisp native pixel art game UI title plate ({_IRON}): a horizontal riveted brass title plate that is flat dark and EMPTY inside (SOLID, not '
                      'hollow), a small brass crown on a little vent at the top center, curly brass ornaments and a small gear on each side, two small glowing '
                      'amber tubes. ' + _KEEP},
    'small': {'names': ['tile', 'tile_sel', 'tile_boss', 'lock', 'lock_big', 'back'], 'canvas': (80, 80),
              'desc': f'Crisp native pixel art small game UI piece ({_IRON}): a square riveted brass tile frame whose inside stays an EMPTY transparent hole, '
                      'or a brass padlock, or a small brass back button with a cream arrow. Pure black 1-pixel outline also along the inner edge of every '
                      'window, no red or glowing edges. ' + _KEEP},
    'frame': {'names': ['frame'], 'canvas': (184, 128),
              'desc': f'Crisp native pixel art game UI picture frame ({_IRON}): a landscape riveted brass frame with dark iron corners and a small brass gear on '
                      'its top center. The window inside stays an EMPTY transparent hole. ' + _KEEP},
    'card': {'names': ['card'], 'canvas': (240, 180), 'matte': True,
             'desc': f'Crisp native pixel art game UI card ({_IRON}): a SOLID riveted dark-iron card with brass corner brackets and a thin brass rim, a square '
                     'picture well with a brass rim on the left, a horizontal brass name plate at the top right and a flat dark text area below it. All insides '
                     'are flat, plain and dark - SOLID, not hollow, nothing drawn in them. ' + _KEEP},
    'covers': {'names': ['covers'], 'ref': SCENE_REF, 'bg': True,
               'desc': 'Crisp native pixel art: four tall level cover paintings side by side, separated by thin black gaps (a medieval village by a dark '
                       'mechanical castle; a dark dungeon with glowing green acid; a fiery forge with molten metal; a tower top under a red sky with a dark '
                       'silhouette). ' + _KEEP_SCENE},
    'terrain': {'names': ['terrain'], 'ref': SCENE_REF, 'bg': True,
                'desc': 'Crisp native pixel art: four small top-down overviews of round game arenas in a 2x2 grid, separated by thin black gaps (a fenced '
                        'village training yard; a dark dungeon with green acid pools; a forge floor with molten metal channels; a tower top with '
                        'battlements under a red sky). ' + _KEEP_SCENE},
}


MATTE = (255, 0, 255)


def unmatte(im: Image.Image, tol: int = 110) -> Image.Image:
    """从图边往里灌，和洋红差不多的格子（偏紫红、绿很少）都变透明；只灌连着图边的，板子里面不动"""
    im = im.convert('RGBA')
    w, h = im.size
    px = im.load()
    # 洋红色相（红、蓝都比绿高一截且差不多）而且不是黑描边（亮度 > 40）：包括 PixelLab 把黑描边和洋红混出来的紫红过渡格
    near = lambda p: p[0] - p[1] > 60 and p[2] - p[1] > 60 and abs(p[0] - p[2]) < 70 and lum(p) > 40
    seen = bytearray(w * h)
    q = deque((x, y) for x in range(w) for y in (0, h - 1))
    q.extend((x, y) for y in range(h) for x in (0, w - 1))
    while q:
        x, y = q.popleft()
        if seen[y * w + x] or not near(px[x, y]):
            continue
        seen[y * w + x] = 1
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx]:
                q.append((nx, ny))
    # 去洋红污染（只看外圈 2 格）：PixelLab 把黑描边和洋红底混了，描边成了暗紫（30,0,25）。
    # 还明显偏洋红的过渡格（红蓝都比绿高 50 以上）去掉；暗紫的减掉洋红分量，回到和别的素材一样的近黑（5,0,0）
    tr = lambda x, y: not (0 <= x < w and 0 <= y < h) or px[x, y][3] < 128
    band = [(x, y) for y in range(h) for x in range(w)
            if px[x, y][3] >= 128 and any(tr(x + dx, y + dy) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2))]
    fixed = cut = 0
    for x, y in band:
        r, g, b, _ = px[x, y]
        m = min(r, b) - g
        if m > 8 and abs(r - b) < 40:
            if m > 50:
                px[x, y] = (0, 0, 0, 0)
                cut += 1
            else:
                px[x, y] = (r - m, g, b - m, 255)
                fixed += 1
    print(f'    抠洋红：外圈去掉 {cut} 格过渡色，{fixed} 格暗紫描边去色')
    return im


def make_scene_ref():
    """画面类的风格参考：主菜单那张图（640×360）裁中间 360×360（PixelLab 参考图不能超过 512）"""
    if not SCENE_REF.exists():
        im = Image.open(PUB.parent.parent / 'menu' / 'menu_bg.png').convert('RGBA')
        im.crop((140, 0, 500, 360)).save(SCENE_REF)


def px(group: str, seed: int = 9600):
    import pixellab as P
    G = GROUPS[group]
    ims = [Image.open(INIT / f'{n}.png').convert('RGBA') for n in G['names']]
    if 'canvas' in G:
        ims = [M.pad(im, *G['canvas']) for im in ims]
    if G.get('matte'):
        # 实心板：垫在纯洋红底上、不让 PixelLab 去背景（2026-11-28 铁板、详情卡按透明底送，里面那一大片平的深色被当成背景掏空了），回来自己抠洋红
        ims = [Image.alpha_composite(Image.new('RGBA', im.size, MATTE + (255,)), im) for im in ims]
    w, h = ims[0].size
    assert all(im.size == (w, h) for im in ims), [im.size for im in ims]
    assert w <= 512 and h <= 512, (w, h)
    if G.get('ref') == SCENE_REF:
        make_scene_ref()
    ref = Image.open(G.get('ref', UI_REF)).convert('RGBA')
    body = {
        'method': 'edit_with_reference',
        'edit_images': [{'image': {'type': 'base64', 'base64': M.b64(im), 'format': 'png'}, 'width': w, 'height': h} for im in ims],
        'image_size': {'width': w, 'height': h},
        'no_background': not (G.get('bg') or G.get('matte')),
        'seed': seed,
        'reference_image': {'image': {'type': 'base64', 'base64': M.b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height},
        'description': G['desc'].replace('Transparent background.', 'The flat magenta background around it stays flat magenta.') if G.get('matte') else G['desc'],
    }
    out = DIR / 'pixellab' / f'{group}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'level ui {group} {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    for n, it in zip(G['names'], imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        got = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
        if G.get('matte'):
            got.save(out / f'{n}_matte.png')
            got = unmatte(got)
        got.save(out / f'{n}.png')
    after = P.balance()['subscription']['generations']
    # 任务结果里带的用量（别的会话同时在用 PixelLab 时，前后余额差会混进它们的消耗）
    lr = res.get('last_response') or {}
    use = {k: v for k, v in {**res, **lr}.items() if 'usage' in k or 'cost' in k or 'generation' in k}
    print(f'{group} seed {seed}：出了 {len(imgs)} 张，余额 {before:g} → {after:g}（差 {before - after:g}），任务用量 {use} → {out}')


# ---------------------------------------------------------------- 拼进游戏
def crop_alpha(im: Image.Image) -> Image.Image:
    return im.crop(im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox())


def pack(what: str, d: str):
    src = DIR / 'pixellab' / d.split(',')[0]
    if what == 'scroll':
        im = crop_alpha(Image.open(src / 'scroll.png').convert('RGBA'))
        win = window(im)
        px_ = im.load()
        a = im.split()[3].load()
        cx = win[0] + win[2] // 2
        wb = win[1] + win[3]
        # 铭牌：坐在窗口下沿、横跨整个铁框；从窗口下沿往下找铭牌里的深色写字区（中线上第一段连续 3 格都深的）
        sy = next(y for y in range(wb, min(im.height - 3, wb + 40)) if all(a[cx, y + k] >= 128 and lum(px_[cx, y + k]) < 60 for k in range(3)))
        text = grow_dark(im, cx, sy + 1)
        # 铭牌外框：窗口下沿 → 下面那根铜管轴开始变宽的那一行；左右 = 铁框外沿
        fl = next(x for x in range(im.width) if a[x, win[1] + win[3] // 2] >= 128)
        fr = max(x for x in range(im.width) if a[x, win[1] + win[3] // 2] >= 128)
        pb = next(y for y in range(wb, im.height) if a[fl - 1, y] >= 128)
        plate = [fl, wb, fr - fl + 1, pb - wb]
        # 封面图：比窗口每边大 1 格，压在框下面不露缝（上面两个内角是斜的，也被框盖住）
        paint = [win[0] - 1, win[1] - 1, win[2] + 2, win[3] + 2]
        im.save(PUB / 'ui_lvl_scroll.png')
        save_measure('ui_lvl_scroll', {'size': list(im.size), 'window': win, 'paint': paint, 'plate': plate, 'plateText': text})
        print('ui_lvl_scroll', im.size, '窗口', win, '封面放', paint, '铭牌', plate, '写字', text)
    elif what in ('plate', 'roller', 'title', 'card'):
        im = crop_alpha(Image.open(src / f'{what}.png').convert('RGBA'))
        name = {'plate': '_sheet_plate', 'roller': 'ui_lvl_roller', 'title': 'ui_lvl_title', 'card': 'ui_lvl_card'}[what]
        if what == 'plate':
            im.save(DIR / '铁板.png')
        else:
            im.save(PUB / f'{name}.png')
        info = {'size': list(im.size)}
        if what == 'title':
            info['text'] = grow_dark(im, im.width // 2, im.height // 2 + 4)
        if what == 'card':
            # 三块深色区：左边大图框里面、右上名牌里面、名牌下面的说明文字区（从各自里面一点长出来）
            w, h = im.size
            info['picture'] = grow_dark(im, w // 4, h // 2)
            sx = w * 3 // 4 - 4
            info['text'] = t = grow_dark(im, sx, h * 2 // 3)
            # 名牌：从说明区上沿往上，先越过名牌下边的铜边（亮），再碰到的深色就是名牌里面
            y = t[1] - 1
            while y > 0 and lum(im.getpixel((sx, y))) < 60:
                y -= 1
            while y > 0 and lum(im.getpixel((sx, y))) >= 60:
                y -= 1
            info['name'] = grow_dark(im, sx, y - 1)
        save_measure(name, info)
        print(name, info)
    elif what == 'frame':
        im = crop_alpha(Image.open(src / 'frame.png').convert('RGBA'))
        win = window(im, 200)
        # 地形图比窗口每边大 1 格，压在框下面，不露缝
        paint = [win[0] - 1, win[1] - 1, win[2] + 2, win[3] + 2]
        im.save(PUB / 'ui_lvl_terrain_frame.png')
        save_measure('ui_lvl_terrain_frame', {'size': list(im.size), 'window': win, 'paint': paint})
        print('ui_lvl_terrain_frame', im.size, '窗口', win, '地形图放', paint)
    elif what == 'small':
        # d = 默认目录，后面可以跟「名字=目录」挑别的种子的那一张，例：small_9601,tile=small_9600
        dirs = dict(kv.split('=') for kv in d.split(',')[1:])
        for n, out in (('tile', 'ui_lvl_tile'), ('tile_sel', 'ui_lvl_tile_sel'), ('tile_boss', 'ui_lvl_tile_boss'),
                       ('lock', 'ui_lvl_lock'), ('lock_big', 'ui_lvl_lock_big'), ('back', 'ui_lvl_back')):
            if dirs.get(n) == '-':
                print(out, '不交（名字=- 跳过）')
                continue
            f = DIR / 'pixellab' / dirs.get(n, d.split(',')[0]) / f'{n}.png'
            im = crop_alpha(Image.open(f).convert('RGBA'))
            info = {'size': list(im.size), 'from': f.parent.name}
            if n.startswith('tile'):
                info['inner'] = window(im, 20)
            im.save(PUB / f'{out}.png')
            save_measure(out, info)
            print(out, info)
    elif what in ('covers', 'terrain'):
        sheet = Image.open(src / f'{what}.png').convert('RGBA')
        boxes = measure()[f'_strip_{what}']
        for i, (x, y, w, h) in enumerate(boxes):
            im = sheet.crop((x, y, x + w, y + h))
            im.putalpha(255)
            out = f'ui_lvl_cover_{i}' if what == 'covers' else f'ui_lvl_terrain_{i}'
            im.save(PUB / f'{out}.png')
            print(out, im.size)
    else:
        raise SystemExit(f'不认识 {what}')


def sheet(overlap: int = 0):
    """铁板（正式素材/铁板.png）+ 左边铜管轴 + 右边铜管轴（左右翻）拼成展开卷轴 ui_lvl_sheet。轴的中线压在铁板左右边上（overlap = 再往里压几格）"""
    plate = Image.open(DIR / '铁板.png').convert('RGBA')
    rl = Image.open(PUB / 'ui_lvl_roller.png').convert('RGBA')
    rr = rl.transpose(Image.FLIP_LEFT_RIGHT)
    half = rl.width // 2
    W = plate.width + 2 * (half - overlap) + (rl.width - 2 * half)
    H = max(plate.height, rl.height)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px0 = half - overlap
    py0 = (H - plate.height) // 2
    out.alpha_composite(plate, (px0, py0))
    out.alpha_composite(rl, (0, (H - rl.height) // 2))
    out.alpha_composite(rr, (W - rr.width, (H - rr.height) // 2))
    out.save(PUB / 'ui_lvl_sheet.png')
    # 能排内容的区域：铁板里面的深色实心块（从铁板中心长出来），换到整张图的坐标；左右再让开铜管轴
    inner = dark_rect(plate, [0, 0, plate.width, plate.height])
    content = [inner[0] + px0, inner[1] + py0, inner[2], inner[3]]
    l = max(content[0], rl.width)
    r = min(content[0] + content[2], W - rr.width)
    content = [l, content[1], r - l, content[3]]
    save_measure('ui_lvl_sheet', {'size': [W, H], 'plate': [px0, py0, plate.width, plate.height], 'content': content,
                                  'rollerL': [0, (H - rl.height) // 2], 'rollerR': [W - rr.width, (H - rr.height) // 2]})
    print('ui_lvl_sheet', (W, H), '内容区', content)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        {'fix': prep_fix, 'card_wide': prep_card_wide}.get(a[1], lambda: prep(a[1]))()
    elif a[0] == 'px':
        px(a[1], *(int(v) for v in a[2:3]))
    elif a[0] == 'pack':
        pack(a[1], a[2])
    elif a[0] == 'sheet':
        sheet(*(int(v) for v in a[1:2]))


# ---------------------------------------------------------------- 样图（只给人看，摆法是建议，游戏里的摆法由主线定）
def mock():
    """用 public 里的 ui_lvl_* 按 640×360 拼两屏：收起（四个卷轴，后两关上锁）、展开（地牢那关，点开铁甲野猪的卡片）。
    字用 Consolas 关抗锯齿凑合写，只为看位置；出到 docs/调研/关卡选择/样图_收起.png、样图_展开.png（×2 = 1280×720）"""
    from PIL import ImageDraw, ImageFont, ImageEnhance
    m = measure()
    U = lambda n: Image.open(PUB / f'{n}.png').convert('RGBA')
    font = ImageFont.truetype('C:/Windows/Fonts/consolab.ttf', 8)
    ink = (240, 226, 192, 255)

    def text(d, xy, s, box=None, fill=ink):
        d.fontmode = '1'
        if box:
            tw = d.textlength(s, font=font)
            xy = (box[0] + (box[2] - tw) // 2, box[1] + (box[3] - 8) // 2)
        d.text(xy, s, font=font, fill=fill)

    def enemy(eid):
        man = {a['id']: a for a in json.loads((PUB.parent.parent.parent / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
        a = man[eid]
        im = Image.open(PUB.parent.parent.parent / a['path']).convert('RGBA')
        f = im.crop((0, 0, a.get('frameWidth', im.width), a.get('frameHeight', im.height)))
        return f.crop(f.split()[3].getbbox())

    def put_in(base, im, box):
        """居中放进 box，超出的裁掉（只为样图）"""
        x, y, w, h = box
        ox, oy = x + (w - im.width) // 2, y + (h - im.height) // 2
        layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
        layer.alpha_composite(im, (ox, oy))
        clip = Image.new('L', base.size, 0)
        ImageDraw.Draw(clip).rectangle([x, y, x + w - 1, y + h - 1], fill=255)
        layer.putalpha(Image.composite(layer.split()[3], clip, clip))
        base.alpha_composite(layer)

    bg = Image.open(ROOT / 'docs' / '调研' / '关卡选择' / 'ref_地牢.png').convert('RGBA').resize((640, 360), Image.BOX)
    bg = ImageEnhance.Brightness(bg).enhance(0.35)
    names = ['THE VILLAGE', 'THE UNDERWORKS', 'THE FORGE', 'THE SPIRE']

    # 收起
    s = bg.copy()
    d = ImageDraw.Draw(s)
    t = U('ui_lvl_title')
    s.alpha_composite(t, ((640 - t.width) // 2, 4))
    text(d, None, 'SELECT LEVEL', box=[(640 - t.width) // 2 + m['ui_lvl_title']['text'][0], 4 + m['ui_lvl_title']['text'][1]] + m['ui_lvl_title']['text'][2:])
    sc, M_ = U('ui_lvl_scroll'), m['ui_lvl_scroll']
    gap = 24
    x0 = (640 - (4 * sc.width + 3 * gap)) // 2
    for i in range(4):
        x, y = x0 + i * (sc.width + gap), 52 - (4 if i == 0 else 0)
        cov = U(f'ui_lvl_cover_{i}')
        if i >= 2:
            cov = ImageEnhance.Brightness(cov).enhance(0.25)
        s.alpha_composite(cov, (x + M_['paint'][0], y + M_['paint'][1]))
        s.alpha_composite(sc, (x, y))
        if i >= 2:
            lk = U('ui_lvl_lock_big')
            w_ = M_['window']
            s.alpha_composite(lk, (x + w_[0] + (w_[2] - lk.width) // 2, y + w_[1] + (w_[3] - lk.height) // 2))
        pt = M_['plateText']
        text(d, None, names[i].replace('THE ', ''), box=[x + pt[0], y + pt[1], pt[2], pt[3]], fill=ink if i < 2 else (138, 122, 104, 255))
    b = U('ui_lvl_back')
    s.alpha_composite(b, (8, 360 - b.height - 6))

    # 展开
    e = bg.copy()
    d = ImageDraw.Draw(e)
    for i in (0, 3):  # 后面露一点别的卷轴
        x = 6 if i == 0 else 640 - sc.width - 6
        dim = Image.new('RGBA', sc.size)
        dim.alpha_composite(U(f'ui_lvl_cover_{i}'), tuple(M_['paint'][:2]))
        dim.alpha_composite(sc)
        e.alpha_composite(ImageEnhance.Brightness(dim).enhance(0.4), (x, 52))
    sh, S_ = U('ui_lvl_sheet'), m['ui_lvl_sheet']
    sx, sy = (640 - sh.width) // 2, 40
    e.alpha_composite(sh, (sx, sy))
    e.alpha_composite(t, ((640 - t.width) // 2, sy - 22))
    text(d, None, 'THE UNDERWORKS', box=[(640 - t.width) // 2 + m['ui_lvl_title']['text'][0], sy - 22 + m['ui_lvl_title']['text'][1]] + m['ui_lvl_title']['text'][2:])
    cx, cy, cw, ch = S_['content']
    cx, cy = cx + sx, cy + sy
    fr, F_ = U('ui_lvl_terrain_frame'), m['ui_lvl_terrain_frame']
    fx, fy = cx + 8, cy + 10
    e.alpha_composite(U('ui_lvl_terrain_1'), (fx + F_['paint'][0], fy + F_['paint'][1]))
    e.alpha_composite(fr, (fx, fy))
    for k, line in enumerate(['An abandoned dungeon in the', 'dark. Glowing acid pools burn', 'anyone who wades through.']):
        text(d, (fx + 4, fy + fr.height + 6 + k * 11), line)
    tile, T_ = U('ui_lvl_tile'), m['ui_lvl_tile']
    kinds = ['enemy_cog_rat', 'enemy_goblin_wild', 'enemy_rivet_goblin', 'enemy_steel_bat', 'enemy_iron_boar', 'enemy_mortar_beetle', None, None]
    gx = cx + cw - 8 - (4 * 40 + 3 * 6)
    gy = cy + 10
    for i, k in enumerate(kinds):
        x, y = gx + (i % 4) * 46, gy + (i // 4) * 46
        inner = [x + T_['inner'][0], y + T_['inner'][1], T_['inner'][2], T_['inner'][3]]
        if k:
            put_in(e, enemy(k), inner)
        else:
            lk = U('ui_lvl_lock')
            e.alpha_composite(lk, (inner[0] + (inner[2] - lk.width) // 2, inner[1] + (inner[3] - lk.height) // 2))
        e.alpha_composite(tile, (x, y))
    bt, B_ = U('ui_lvl_tile_boss'), m['ui_lvl_tile_boss']
    bx, by = gx, gy + 2 * 46 + 6
    lk = U('ui_lvl_lock_big')
    e.alpha_composite(lk, (bx + B_['inner'][0] + (B_['inner'][2] - lk.width) // 2, by + B_['inner'][1] + (B_['inner'][3] - lk.height) // 2))
    e.alpha_composite(bt, (bx, by))
    btn = U('ui_menu_button')
    bw = btn.width // 2
    e.alpha_composite(btn.crop((bw, 0, 2 * bw, btn.height)), (cx + cw - bw - 8, cy + ch - btn.height - 8))
    text(d, None, 'START', box=[cx + cw - bw - 8, cy + ch - btn.height - 8, bw, btn.height], fill=(40, 24, 10, 255))
    # 点开的铁甲野猪
    cd, C_ = U('ui_lvl_card'), m['ui_lvl_card']
    kx, ky = gx - cd.width + 40, gy + 46 + 40
    e.alpha_composite(cd, (kx, ky))
    p = C_['picture']
    put_in(e, enemy('enemy_iron_boar'), [kx + p[0], ky + p[1], p[2], p[3]])
    n_ = C_['name']
    text(d, None, 'Iron Boar', box=[kx + n_[0], ky + n_[1], n_[2], n_[3]])
    tx = C_['text']
    for k, line in enumerate(['Stops, aims,', 'then charges in', 'a straight line.', 'Step aside.', '', 'HP     180', 'SPEED  fast']):
        text(d, (kx + tx[0] + 3, ky + tx[1] + 3 + k * 11), line)
    out = ROOT / 'docs' / '调研' / '关卡选择'
    for name, im in (('样图_收起', s), ('样图_展开', e)):
        im.resize((1280, 720), Image.NEAREST).save(out / f'{name}.png')
        print(out / f'{name}.png')


if __name__ == '__main__' and sys.argv[1:2] == ['mock']:
    mock()


# ---------------------------------------------------------------- 选中方块补出（2026-11-28，PixelLab 升到 Tier 2 后）
SEL_REF = DIR / 'pixellab' / 'small_9600' / 'tile_sel.png'   # 三次里样子最好的全金框（只差底边内沿 8 格描边），当颜色参考


def px_sel(seed: int = 9700, method: str = 'edit_with_reference', n: int = 4):
    """以已交付的 ui_lvl_tile 为底（形状、铆钉位置完全一样，悬停切换不跳），改成亮金色的选中态。
    同一张送 n 份，挑过质检的那张。第一次（小部件整组重出）三个种子都在窗口内沿漏描边，见交付说明"""
    import pixellab as P
    base = M.pad(Image.open(PUB / 'ui_lvl_tile.png').convert('RGBA'), 64, 64)
    desc = ('Crisp native pixel art game UI tile frame in its SELECTED state: recolor the whole frame (rails and corner plates) to bright polished '
            'gold with warm highlights, like the reference image. Keep every shape, rivet, corner and position exactly as in the input image. '
            'Pure black 1-pixel outline around the outside AND along the inner edge of the window. The square window in the middle stays an '
            'EMPTY transparent hole. No glow outside the frame, no red edges, no text. Transparent background.')
    body = {
        'method': method,
        'edit_images': [{'image': {'type': 'base64', 'base64': M.b64(base), 'format': 'png'}, 'width': 64, 'height': 64}] * n,
        'image_size': {'width': 64, 'height': 64},
        'no_background': True,
        'seed': seed,
        'description': desc,
    }
    if method == 'edit_with_reference':
        ref = M.pad(crop_alpha(Image.open(SEL_REF).convert('RGBA')), 64, 64)
        body['reference_image'] = {'image': {'type': 'base64', 'base64': M.b64(ref), 'format': 'png'}, 'width': 64, 'height': 64}
    out = DIR / 'pixellab' / f'sel_{seed}_{method.split("_")[-1]}'
    out.mkdir(parents=True, exist_ok=True)
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'level ui tile_sel {seed} {method}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    lr = res.get('last_response') or {}
    for i, it in enumerate(lr.get('images') or []):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(out / f'tile_sel_{i}.png')
    after = P.balance()['subscription']['generations']
    use = (res.get('usage') or lr.get('usage') or {}).get('generations')
    print(f'tile_sel seed {seed} {method}：出了 {len(lr.get("images") or [])} 张，任务用量 {use}，余额 {before:g} → {after:g} → {out}')


if __name__ == '__main__' and sys.argv[1:2] == ['px_sel']:
    px_sel(*(int(v) for v in sys.argv[2:3]), *sys.argv[3:4])


# ---------------------------------------------------------------- 第二关地形重出（2026-11-28：锻造室改成十字形五区，旧图是圆场地）
GROUPS['terrain2'] = {'names': ['terrain2_v2'], 'ref': SCENE_REF, 'bg': True,
                      'desc': 'Crisp native pixel art: a small top-down overview of a cross-shaped forge arena (a central hall with a glowing molten '
                              'square channel, wide west and east halls with glowing furnace mouths on their north walls and two conveyor belts in '
                              'the west hall, narrow north and south corridors, yellow-and-black hazard stripes between the zones, cold dark '
                              'blue-grey steel floor, dark machinery outside the walls). ' + _KEEP_SCENE}


def terrain2(seed: int = 9800):
    """Codex 图 codex_terrain2_v2.png → 裁成地形框的 paint 大小（154×74）→ PixelLab 重画（按 measure.json 的 paint 尺寸）。
    作废（2026-11-29 记）：这一版画了工段口的黄黑警示条，11-28 Jacky 定了场景里不放这类现代工业元素（不符合中世纪疯狂机械改造师的背景）。
    现在游戏里的 ui_lvl_terrain_2 是美术会话去掉警示条后重出的（提交 672f029），要重出请用 tools/art/px_forge_fix.py terrain2"""
    raise SystemExit('这一版带黄黑警示条，已作废；第二关地形图请用 python tools/art/px_forge_fix.py terrain2 重出')
    w, h = measure()['ui_lvl_terrain_frame']['paint'][2:]
    im = cover_fit(Image.open(DIR / 'codex_terrain2_v2.png').convert('RGB'), w, h)
    im.save(INIT / 'terrain2_v2.png')
    print('起始帧', im.size)
    px('terrain2', seed)


if __name__ == '__main__' and sys.argv[1:2] == ['terrain2']:
    terrain2(*(int(v) for v in sys.argv[2:3]))

"""背包界面的像素素材（2026-12-01 赛后 dev 分支「背包更换」；Jacky 看了两版概念图「选 A」= 舷窗铭牌，
概念图 raw/art/concept/backpack/concept_a.png）。和关卡选择同一条流水线（tools/level_ui.py、tools/menu_art.py 的函数）：
Codex 出分块图（透明底）→ 切块、缩到美术尺寸 → PixelLab edit-images-v2 按参考图重画成原生像素 → 抠洋红 → 质检 → public/assets/art/ui/px/ui_bp_*。
钢板、铜管轴、标题牌沿用关卡选择的 ui_lvl_sheet / ui_lvl_title；EQUIP 按钮沿用 ui_menu_button。

    python tools/art/backpack_ui.py prep               Codex 分块图 → 起始帧
    python tools/art/backpack_ui.py px <组> [seed]      PixelLab 重画一组（组见 GROUPS）
    python tools/art/backpack_ui.py sheet <组> [seed]   看结果（洋红底）
"""
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
import level_ui as L  # noqa: E402
import menu_art as M  # noqa: E402

CON = ROOT / 'raw' / 'art' / 'concept' / 'backpack'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'backpack_ui'
INIT = OUT / '起始帧'
PUB = M.PUB
KIT = ['row', 'row_sel', 'row_lock', 'porthole', 'slot', 'lamp_on', 'lamp_off', 'entry', 'entry_hover', 'padlock']
PICS = ['boiler_big', 'boiler_small', 'lock_big', 'lock_small']
SIZE = {'row': ('w', 170), 'row_sel': ('w', 170), 'row_lock': ('w', 170), 'porthole': ('hole', 80), 'slot': ('w', 30), 'lamp_on': ('w', 12),
        'lamp_off': ('w', 12), 'entry': ('w', 36), 'entry_hover': ('w', 36),          # 28 宽时背包图案糊成一团（像兔子头），放大到 36
        'padlock': ('h', 16),
        'boiler_big': ('box', 70), 'boiler_small': ('box', 34), 'lock_big': ('box', 70), 'lock_small': ('box', 34)}
ROW_GAP = 8
_IRON = L._IRON
_KEEP = M._KEEP
_KEEP_PIC = ('Keep every shape, part, color and position exactly as in the input image; only clean it up into crisp native pixel art: hard pixel edges, '
             'a pure black 1-pixel outline around the whole object, clear shading, no blur, no stray pixels. Transparent background. No text.')


def hole_w(im):
    """封闭的透明窗口（被框围住、连不到图边的透明格）有多宽"""
    import numpy as np
    import cv2
    a = (np.asarray(im)[..., 3] >= 128).astype(np.uint8)
    pad = np.pad(1 - a, 1, constant_values=1)
    cv2.floodFill(pad, None, (0, 0), 2)
    hole = pad[1:-1, 1:-1] == 1
    xs = np.nonzero(hole.any(0))[0]
    return int(xs.max() - xs.min() + 1) if len(xs) else im.width


def size_to(im, how, n):
    if how == 'w':
        return M.fit_w(im, n)
    if how == 'h':
        return M.shrink(im, n / im.height)
    if how == 'box':
        return M.fit_box(im, n, n)
    if how == 'hole':
        return M.shrink(im, n / hole_w(im))
    raise ValueError(how)


def prep():
    INIT.mkdir(parents=True, exist_ok=True)
    ps = M.pieces(CON / 'codex_kit.png', 300, rows=3)
    assert len(ps) == len(KIT), f'切出 {len(ps)} 块，要 {len(KIT)}'
    pics = M.pieces(CON / 'codex_pics.png', 300)
    assert len(pics) == len(PICS), f'切出 {len(pics)} 块，要 {len(PICS)}'
    sizes = {}
    for name, (im, box) in list(zip(KIT, ps)) + list(zip(PICS, pics)):
        small = size_to(im, *SIZE[name])
        small.save(INIT / f'{name}.png')
        sizes[name] = small.size
        print(f'  {name:12s} {small.size}  （原图 {box}）')
    # 三种状态的行：叠成一张（一次重画，形状一样、只差颜色），回来按格子切
    rows = [Image.open(INIT / f'{n}.png').convert('RGBA') for n in ('row', 'row_sel', 'row_lock')]
    w = max(r.width for r in rows)
    h = max(r.height for r in rows)
    stack = Image.new('RGBA', (w, 3 * h + 2 * ROW_GAP), (0, 0, 0, 0))
    for i, r in enumerate(rows):
        stack.alpha_composite(r, ((w - r.width) // 2, i * (h + ROW_GAP)))
    stack.save(INIT / 'rows.png')
    (OUT / 'prep.json').write_text(json.dumps({'sizes': sizes, 'row_cell': [w, h]}, ensure_ascii=False), encoding='utf-8')
    print('  rows 叠图', stack.size)


GROUPS = {
    'rows': {'names': ['rows'], 'canvas': (192, 208), 'matte': True,
             'desc': f'Crisp native pixel art game UI pieces ({_IRON}): three identical wide riveted dark-iron name plates stacked one above the other with gaps, each with '
                     'a round brass porthole ring on its left end whose inside is an EMPTY round window, and the rest of each plate a flat plain dark area (SOLID, '
                     'not hollow, nothing drawn on it). The top plate has normal brass trim, the middle plate bright polished gold brass with warm highlights, the '
                     'bottom plate dull tarnished dark brass and dark iron. Pure black 1-pixel outline also along the inner edge of every porthole window. ' + _KEEP},
    # 第一次（9501）圈被画成暗铁、只剩托架是黄铜，和行框上亮黄铜的小舷窗不是一个材质 → 写明整圈是亮黄铜
    'porthole': {'names': ['porthole'], 'canvas': (112, 112),
                 'desc': f'Crisp native pixel art game UI frame ({_IRON}): a large round porthole frame whose whole thick rim is polished warm golden BRASS (not dark iron), '
                         'with big brass bolts around the rim and four small brass '
                         'brackets; the round window inside stays an EMPTY transparent hole. Nothing else around the ring: no pipes, no curls, no extra ornaments '
                         '(9502 grew pipes and curls on its right side). Pure black 1-pixel outline also along the inner edge of the window. ' + _KEEP},
    'small': {'names': ['slot', 'lamp_on', 'lamp_off', 'entry', 'entry_hover', 'padlock'], 'canvas': (48, 48),
              'desc': f'Crisp native pixel art small game UI piece ({_IRON}): a small round brass porthole socket whose window stays an EMPTY transparent hole, or a '
                      'tiny round level lamp in a brass cap (glowing amber, or switched off with dark glass), or a small riveted brass plaque button with a cream '
                      'backpack icon, or a small brass padlock. Pure black 1-pixel outline also along the inner edge of every window. ' + _KEEP},
    'entry': {'names': ['entry', 'entry_hover'], 'canvas': (48, 48),
              # 9502 锅炉图案缩到十来格像个药瓶 → 换成一眼认得出的通用背包图案
              'desc': f'Crisp native pixel art small game UI button ({_IRON}): a small rounded riveted brass plaque button with a bold, clean, cream-white BACKPACK '
                      'icon in its middle: a simple rucksack silhouette - a rounded bag with a small carry handle on top, a front pocket flap and a shoulder strap '
                      'on each side. One plaque normal brass, the other brighter polished gold. ' + _KEEP},
    'pics_big': {'names': ['boiler_big', 'lock_big'], 'canvas': (96, 96), 'ref': 'boiler',
                 'desc': 'Crisp native pixel art item picture: a round riveted copper boiler backpack with two short chimneys, small pressure gauges, a little gear '
                         'train on the left, iron cooling fins on the right and worn leather straps; or a pitch-dark silhouette of a bulky backpack with a cream '
                         'question mark and a small brass padlock. ' + _KEEP_PIC},
    # 9501 / 9502 背带和罐身之间都夹出小洞 → 小图不要背带，整团实心
    'pics_small': {'names': ['boiler_small', 'lock_small'], 'canvas': (48, 48), 'ref': 'boiler',
                   'desc': 'Crisp native pixel art small item picture, one compact solid shape with no gaps or holes inside: a round riveted copper boiler backpack with '
                           'two short chimneys, gauges, gears and cooling fins, no straps; or a pitch-dark compact silhouette of a bulky backpack with a cream question '
                           'mark and a small brass padlock. ' + _KEEP_PIC},
}


def unmatte_all(im):
    """关卡选择的 unmatte 只抠连着图边的洋红；行框的舷窗窗口是封闭的，里面也是洋红，一起抠掉，再让它把窗口内沿的暗紫描边也去色"""
    import numpy as np
    a = np.asarray(im.convert('RGBA')).copy()
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    near = (r - g > 60) & (b - g > 60) & (np.abs(r - b) < 70) & ((0.299 * r + 0.587 * g + 0.114 * b) > 40)
    a[near] = 0
    return L.unmatte(Image.fromarray(a))


def px(group, seed='9501'):
    import base64
    import io
    import pixellab as P
    G = GROUPS[group]
    ims = [M.pad(Image.open(INIT / f'{n}.png').convert('RGBA'), *G['canvas']) for n in G['names']]
    if G.get('matte'):
        ims = [Image.alpha_composite(Image.new('RGBA', im.size, L.MATTE + (255,)), im) for im in ims]
    w, h = ims[0].size
    if G.get('ref') == 'boiler':
        ref = Image.open(PUB / 'ui_card_backpack.png').convert('RGBA').crop((0, 0, 80, 80))
    else:
        ref = Image.open(L.UI_REF).convert('RGBA')
    body = {'method': 'edit_with_reference',
            'edit_images': [{'image': {'type': 'base64', 'base64': M.b64(im), 'format': 'png'}, 'width': w, 'height': h} for im in ims],
            'image_size': {'width': w, 'height': h}, 'no_background': not G.get('matte'), 'seed': int(seed),
            'reference_image': {'image': {'type': 'base64', 'base64': M.b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height},
            'description': G['desc'].replace('Transparent background.', 'The flat magenta background around it stays flat magenta.') if G.get('matte') else G['desc']}
    out = OUT / f'{group}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    before = P.generations_left()
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {'group': group, 'seed': int(seed)}, {}, f'背包界面 {group} {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('没出成：' + json.dumps(res, ensure_ascii=False)[:400])
    imgs = (res.get('last_response') or {}).get('images') or []
    for n, it in zip(G['names'], imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        got = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
        if G.get('matte'):
            got.save(out / f'{n}_matte.png')
            got = unmatte_all(got)
        got.save(out / f'{n}.png')
    print(f'{group} {seed}：{len(imgs)} 张，余额 {before:g} → {P.generations_left():g} → {out.relative_to(ROOT)}', flush=True)



# ───────────────────────── 拼进游戏 ─────────────────────────
PICK = {'rows': 'rows_9501', 'porthole': 'porthole_9503', 'small': 'small_9501', 'entry': 'entry_9503', 'pics_big': 'pics_big_9501', 'pics_small': 'pics_small_9504'}


def _bin(im):
    import numpy as np
    a = np.asarray(im.convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def _hole_box(a):
    """封闭透明窗口（连不到图边的透明格）的外框 [x, y, w, h]"""
    import numpy as np
    import cv2
    op = (a[..., 3] > 0).astype(np.uint8)
    pad = np.pad(1 - op, 1, constant_values=1)
    cv2.floodFill(pad, None, (0, 0), 2)
    hole = pad[1:-1, 1:-1] == 1
    ys, xs = np.nonzero(hole)
    return [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]


def _dark_box(a, x_from):
    """行框右边那块平的深色写字区：x_from 往右、亮度 < 60 的最大一块连通区的外框（不含描边那圈）"""
    import numpy as np
    import cv2
    lum = a[..., :3].astype(int) @ np.array([299, 587, 114]) // 1000
    m = ((a[..., 3] > 0) & (lum < 60)).astype(np.uint8)
    m[:, :x_from] = 0
    m = cv2.erode(m, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 4)
    j = 1 + int(np.argmax(st[1:, 4]))
    x, y, w, h = st[j, :4]
    return [int(x) - 1, int(y) - 1, int(w) + 2, int(h) + 2]


def _crop_same(frames):
    """几帧按同一个外框裁（帧和帧对齐）"""
    import numpy as np
    m = np.any([f[..., 3] > 0 for f in frames], axis=0)
    ys, xs = np.nonzero(m)
    return [f[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for f in frames]


def pack():
    import numpy as np
    import px_kit as K
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    src = lambda g, n: Image.open(OUT / PICK[g] / f'{n}.png').convert('RGBA')   # noqa: E731
    prep_info = json.loads((OUT / 'prep.json').read_text(encoding='utf-8'))
    cw, ch = prep_info['row_cell']
    G = GROUPS['rows']['canvas']
    ox, oy = (G[0] - cw) // 2, (G[1] - (3 * ch + 2 * ROW_GAP)) // 2
    stack = _bin(src('rows', 'rows'))
    # 每格按自己的外框切（三种状态形状一样），左上角对齐，补到同样大小
    cells = []
    for i in range(3):
        y0, y1 = max(0, oy + i * (ch + ROW_GAP) - 3), min(stack.shape[0], oy + i * (ch + ROW_GAP) + ch + 3)
        c = stack[y0:y1]
        ys, xs = np.nonzero(c[..., 3] > 0)
        cells.append(c[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    hh, ww = max(c.shape[0] for c in cells), max(c.shape[1] for c in cells)
    rows = []
    for c in cells:
        f = np.zeros((hh + 6, ww + 6, 4), np.uint8)
        f[3:3 + c.shape[0], 3:3 + c.shape[1]] = c
        rows.append(f)
    # 帧 1、2 挪到和帧 0 轮廓最贴合的位置（±3 格里找；PixelLab 重画时三块各差一两格），切换状态时不跳
    m0 = rows[0][..., 3] > 0
    for i in (1, 2):
        mi = rows[i][..., 3] > 0
        best = max(((((m0 & np.roll(np.roll(mi, dy, 0), dx, 1)).sum() / (m0 | np.roll(np.roll(mi, dy, 0), dx, 1)).sum()), dx, dy)
                    for dy in range(-3, 4) for dx in range(-3, 4)))
        rows[i] = np.roll(np.roll(rows[i], best[2], 0), best[1], 1)
        print(f'  行框第 {i} 帧挪 ({best[1]}, {best[2]})，和第 0 帧轮廓重合 {best[0]:.3f}')
    rows = _crop_same(rows)
    entry = _crop_same([_bin(src('entry', 'entry')), _bin(src('entry', 'entry_hover'))])
    lamp = _crop_same([_bin(src('small', 'lamp_off')), _bin(src('small', 'lamp_on'))])
    one = {'porthole': _bin(src('porthole', 'porthole')), 'slot': _bin(src('small', 'slot')),
           'boiler': _bin(src('pics_big', 'boiler_big')), 'boiler_s': _bin(src('pics_small', 'boiler_small')),
           'locked': _bin(src('pics_big', 'lock_big')), 'locked_s': _bin(src('pics_small', 'lock_small'))}
    one = {k: _crop_same([v])[0] for k, v in one.items()}

    def save_sheet(name, frs):
        Image.fromarray(np.concatenate(frs, axis=1)).save(PUB / f'{name}.png', optimize=True)

    def save_one(name, a):
        Image.fromarray(a).save(PUB / f'{name}.png', optimize=True)
    save_sheet('ui_bp_row', rows)
    save_sheet('ui_bp_entry', entry)
    save_sheet('ui_bp_lamp', lamp)
    for k, a in one.items():
        save_one(f'ui_bp_{k}' if k in ('porthole', 'slot') else f'ui_bp_pack_{k}', a)
    rh, rw = rows[0].shape[:2]
    icon = _hole_box(rows[0])
    text = _dark_box(rows[0], icon[0] + icon[2] + 2)
    port = _hole_box(one['porthole'])
    slot = _hole_box(one['slot'])
    base = {'pixelArt': True, 'status': 'sample', 'origin': [0, 0]}
    head = ('背包界面（2026-12-01 赛后 dev 分支「背包更换」；Jacky 看了两版概念图「选 A」= 舷窗铭牌，概念图 raw/art/concept/backpack/concept_a.png）。'
            'Codex 出分块图 → 缩小 → PixelLab edit-images-v2 重画（tools/art/backpack_ui.py）。钢板、标题牌沿用 ui_lvl_sheet / ui_lvl_title，EQUIP 按钮沿用 ui_menu_button。')
    E = [
        dict(base, id='ui_bp_row', type='spritesheet', path='art/ui/px/ui_bp_row.png', frameWidth=rw, frameHeight=rh, frames=3, icon=icon, text=text,
             note=head + f'左边列表的一行：铆钉铁铭牌，左头一个圆黄铜舷窗。0 = 平常、1 = 选中（亮金）、2 = 没解锁（暗铁、旧铜），三帧形状一样、只差颜色（同一张图一次重画）。'
                         f'icon = 舷窗里透明圆窗的外框（放小背包图 ui_bp_pack_*_s，先画图再画框）；text = 右边平的深色写字区（名字 + 状态两行字）。'),
        dict(base, id='ui_bp_porthole', type='image', path='art/ui/px/ui_bp_porthole.png', width=one['porthole'].shape[1], height=one['porthole'].shape[0], window=port,
             note=head + '右边的大黄铜舷窗（放选中背包的大图）：window = 里面透明圆窗的外框，大图放在这里（先画图再画框）。'),
        dict(base, id='ui_bp_slot', type='image', path='art/ui/px/ui_bp_slot.png', width=one['slot'].shape[1], height=one['slot'].shape[0], window=slot,
             note=head + 'PACK UPGRADES 的升级槽：小黄铜舷窗插座，window = 里面透明圆窗（以后放升级图标；空槽就让后面的钢板透出来）。等级灯用 ui_bp_lamp，代码摆在槽下面 / 旁边。'),
        dict(base, id='ui_bp_lamp', type='spritesheet', path='art/ui/px/ui_bp_lamp.png', frameWidth=lamp[0].shape[1], frameHeight=lamp[0].shape[0], frames=2,
             note=head + '升级等级灯（小黄铜帽里一颗灯）：0 = 灭（暗玻璃）、1 = 亮（琥珀）。每升一级点亮一颗，代码按等级摆几颗。'),
        dict(base, id='ui_bp_entry', type='spritesheet', path='art/ui/px/ui_bp_entry.png', frameWidth=entry[0].shape[1], frameHeight=entry[0].shape[0], frames=2,
             note=head + '关卡选择右下角的 BACKPACK 入口（和左下返回键 ui_lvl_back 一套的小铜牌，奶白背包图案）：0 = 平常、1 = 悬停（亮金）。'
                         '只有图案，鼠标停上去冒名字由代码做。比返回键（28×18）大一号：28 宽时背包图案糊成一团。'),
        dict(base, id='ui_bp_pack_boiler', type='image', path='art/ui/px/ui_bp_pack_boiler.png', width=one['boiler'].shape[1], height=one['boiler'].shape[0],
             note=head + '锅炉背包（背包一号）的大图：从外面看的样子（铜罐、两根烟囱、压力表、左边齿轮、右边散热片、皮背带、正面一扇亮着的小炉窗），和升级卡上的剖面图是同一个东西。放在 ui_bp_porthole 的 window 里，居中。'),
        dict(base, id='ui_bp_pack_boiler_s', type='image', path='art/ui/px/ui_bp_pack_boiler_s.png', width=one['boiler_s'].shape[1], height=one['boiler_s'].shape[0],
             note=head + '锅炉背包的小图（列表那一行的舷窗里用，原生小尺寸，不是大图缩的；没有背带、罐顶没有小阀门，免得夹出小洞）。放在 ui_bp_row 的 icon 里，居中。'),
        dict(base, id='ui_bp_pack_locked', type='image', path='art/ui/px/ui_bp_pack_locked.png', width=one['locked'].shape[1], height=one['locked'].shape[0],
             note=head + '没解锁的背包（大图）：一团漆黑的背包剪影 + 奶白问号 + 小黄铜锁。选中没解锁的那一行时放在大舷窗里。'),
        dict(base, id='ui_bp_pack_locked_s', type='image', path='art/ui/px/ui_bp_pack_locked_s.png', width=one['locked_s'].shape[1], height=one['locked_s'].shape[0],
             note=head + '没解锁的背包（小图，列表行的舷窗里用）。'),
    ]
    K.set_entries(E)
    for e in E:
        f = Image.open(PUB.parent.parent.parent / e['path']).convert('RGBA')
        w = e.get('frameWidth', f.width)
        n = e.get('frames', 1)
        bad = []
        for i in range(n):
            r, _ = Q.check(f.crop((i * w, 0, i * w + w, f.height)))
            if r['small_holes'] or r['strays'] or r['parts'] or r['cuts']:
                bad.append((i, {k: r[k] for k in ('small_holes', 'strays', 'parts', 'cuts') if r[k]}))
        print(f"  {e['id']:22s} {w}×{f.height} ×{n}", {k: e[k] for k in ('icon', 'text', 'window') if k in e}, '质检', bad or '全过')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'prep':
        prep()
    elif cmd == 'pack':
        pack()
    elif cmd == 'px':
        px(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)

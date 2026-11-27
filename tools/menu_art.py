"""
暂停 / 结算界面素材流水线（2026-11-27 Jacky 选了 B 版暂停「背包工作台」+ A 版结算「炉门」，概念图在 docs/调研/暂停和结算/）。
和升级卡同一套做法（tools/upgrade_cards.py）：Codex 出干净的分层图（纯绿底）→ 抠底、切块、缩到美术尺寸 → PixelLab edit-images-v2
按参考图重画成原生像素画 → 挑好的拼进游戏。

    python tools/menu_art.py prep                     四张 Codex 图 → 起始帧/（每块一张，名字见 PIECES）
    python tools/menu_art.py px <组> [seed] [参考图]    PixelLab 重画一组（组见 GROUPS），出到 pixellab/<组>_<seed>/
    python tools/menu_art.py pack <组>=<目录> ...       挑好的拼进 public/assets/art/ui/px/（见 PACK）

PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
from gauge_boiler import components, keep_main, shrink  # noqa: E402
from upgrade_cards import key_bg  # noqa: E402

DIR = ROOT / 'docs' / '调研' / '暂停和结算' / '正式素材'
INIT = DIR / '起始帧'
PUB = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
STYLE_REF = PUB / 'hud_boiler.png'
CARD_DIR = ROOT / 'docs' / '调研' / '升级界面' / '正式素材'


def pieces(path: Path, min_px: int, rows: int = 1):
    """抠底后切成一块块，按行（rows 行，按 bbox 中心的 y 分）再按 x 排好"""
    im = keep_main(key_bg(Image.open(path)), min_px)
    comps = components(im, min_px)
    out = []
    for _, mask, box in comps:
        piece = Image.new('RGBA', im.size, (0, 0, 0, 0))
        piece.paste(im, (0, 0), mask)
        out.append((piece.crop(box), box))
    if rows > 1:
        # 分行：按顶边排，中线落在当前这一行上下范围里的就算同一行
        out.sort(key=lambda p: p[1][1])
        groups = []
        for p in out:
            cy = (p[1][1] + p[1][3]) / 2
            if groups and groups[-1]['top'] <= cy <= groups[-1]['bot']:
                g = groups[-1]
                g['items'].append(p)
                g['bot'] = max(g['bot'], p[1][3])
            else:
                groups.append({'top': p[1][1], 'bot': p[1][3], 'items': [p]})
        assert len(groups) == rows, f'分出 {len(groups)} 行，要 {rows} 行'
        out = [q for g in groups for q in sorted(g['items'], key=lambda q: q[1][0])]
    else:
        out.sort(key=lambda p: p[1][0])
    return out


def fit_w(im: Image.Image, w: int) -> Image.Image:
    """按宽度缩（高按比例）"""
    return shrink(im, w / im.width)


def fit_box(im: Image.Image, w: int, h: int) -> Image.Image:
    """按比例缩进 w×h"""
    return shrink(im, min(w / im.width, h / im.height))


def pad(im: Image.Image, w: int, h: int) -> Image.Image:
    """放进 w×h 的透明画布正中"""
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    return out


def b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')


# 每张 Codex 图切出来的块（按行、再按 x 排），每块缩到多宽（美术像素）。顺序和 Codex 图里的摆法一致
SHEETS = {
    'codex_pause_frames': {'rows': 1, 'min_px': 4000, 'names': [('showcase', 360), ('panel', 150)]},
    'codex_ui_kit': {'rows': 4, 'min_px': 300, 'names': [
        ('button', 112), ('button_sel', 112),
        # 滑条 80 宽：菜单铁板下半格内宽 121，一行要放「短标签 + 滑条」（2026-11-27 量的）；旋钮按滑条同一个比例缩
        ('track', 80), ('track_full', 80), ('knob', 13),
        ('toggle_off', 32), ('toggle_on', 32), ('plate', 80),
        ('icon_gearbox', 15), ('icon_cooler', 13), ('icon_blast', 15), ('icon_core', 15)]},
    'codex_end_door': {'rows': 1, 'min_px': 4000, 'names': [('door', 320), ('glass_cracked', 0), ('glass_clean', 0)]},
    # 高窗口的计数轮（2026-11-27：原来那张窗口只占外壳高的三分之一，放不下大数字；Codex 按「细边框、高窗口」重画）
    # 72 宽：88 宽时上下两行的外角压到炉圈上（离圆心 92–94 格 > 洞半径 85）
    'codex_counter_tall': {'rows': 1, 'min_px': 4000, 'names': [('counter', 72)]},
    'codex_end_icons': {'rows': 1, 'min_px': 1500, 'names': [
        # 计数轮 84 宽（2026-11-27 Jacky：数字「太小了，整个数字挤在里面根本看不清」——64 宽时窗口只有 5×9，放大到窗口约 10×14 放 Alagard 数字）
        ('stat_time', 26), ('stat_kills', 26), ('stat_level', 26), ('stat_combo', 26), ('stat_overheat', 26), ('counter', 84)]},
}


def prep(only: str = ''):
    INIT.mkdir(parents=True, exist_ok=True)
    for sheet, spec in SHEETS.items():
        if only and only != sheet:
            continue
        ps = pieces(DIR / f'{sheet}.png', spec['min_px'], spec['rows'])
        names = spec['names']
        assert len(ps) >= len(names), f'{sheet} 只切出 {len(ps)} 块，要 {len(names)} 块：{[p[1] for p in ps]}'
        if len(ps) > len(names):
            print(f'  {sheet} 多切出 {len(ps) - len(names)} 块（小碎块），按大小丢掉')
            keep = sorted(ps, key=lambda p: -p[0].width * p[0].height)[:len(names)]
            ps = [p for p in ps if p in keep]
        for (name, w), (im, box) in zip(names, ps):
            if w == 0:
                # 炉门玻璃：比炉门圈里的洞大一圈（压在圈下面），见 door_hole()
                hx, hy, hw, hh = door_hole(Image.open(INIT / 'door.png'))
                w = hw + 4
            small = fit_w(im, w)
            small.save(INIT / f'{name}.png')
            print(f'  {name:12s} {small.size}  （原图 {box}）')


def door_hole(im: Image.Image):
    """炉门圈中间的洞（从图中心灌透明格子）：[左, 上, 宽, 高]"""
    from collections import deque
    w, h = im.size
    px = im.load()
    sx, sy = w // 2, h // 2
    # 中心可能落在标题牌上：往下找第一个透明格子
    while sy < h and px[sx, sy][3] >= 128:
        sy += 1
    seen = {(sx, sy)}
    q = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and px[nx, ny][3] < 128:
                seen.add((nx, ny))
                q.append((nx, ny))
    xs = [p[0] for p in seen]
    ys = [p[1] for p in seen]
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


BACKPACK = 128
BACKPACK_PARTS = ['dark', 'gearbox', 'cooler', 'blast', 'core']


def prep_backpack():
    """暂停界面的大背包：用升级卡那张 Codex 背包图（同一个造型），缩到 128 格见方（升级卡是 80 格）"""
    from upgrade_cards import fit
    ps = pieces(CARD_DIR / 'codex_backpack.png', 3000)
    assert len(ps) >= 5, len(ps)
    for name, (im, _) in zip(BACKPACK_PARTS, ps[:5]):
        fit(im, BACKPACK, BACKPACK).save(INIT / f'pack_{name}.png')
    print('backpack', BACKPACK)


def fill_holes(im: Image.Image) -> Image.Image:
    """起始帧里被框围住、从图边走不到的透明洞，补成框内的暗色（Codex 在框内留了半透明污迹，抠底后成了洞；只改喂给 PixelLab 的起始帧）"""
    from collections import deque
    im = im.copy()
    w, h = im.size
    px = im.load()
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if px[x, y][3] < 128 and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if px[x, y][3] < 128 and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and px[nx, ny][3] < 128:
                seen[ny * w + nx] = 1
                q.append((nx, ny))
    holes = [(x, y) for y in range(h) for x in range(w) if px[x, y][3] < 128 and not seen[y * w + x]]
    if holes:
        # 洞边上一圈不透明格子的颜色取中位数
        ring = []
        for x, y in holes:
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                    ring.append(px[nx, ny][:3])
        ring.sort(key=lambda c: sum(c))
        c = ring[len(ring) // 2] if ring else (26, 18, 22)
        for x, y in holes:
            px[x, y] = c + (255,)
    print(f'  补洞 {len(holes)} 格')
    return im


_KEEP = ('Keep every shape, part, color and position exactly as in the input image; only clean it up: hard pixel edges, a pure black 1-pixel outline around '
         'the whole piece, clear shading, no blur, no stray pixels, no holes. Transparent background. No text.')
# PixelLab 一次调用重画一组（同一张画布大小；PixelLab 每次能出几张看输出大小：≤64 格 15 张、65–80 格 8 张、81–128 格 3 张、更大 1 张）
GROUPS = {
    'showcase': {'names': ['showcase'], 'desc': 'Crisp native pixel art game UI frame (steampunk-medieval: ornate dark riveted iron frame with brass pipes, '
                 'curly brass ornaments, a brass crown and title plate on top, small gears and two glowing lanterns). The inside stays flat dark and empty. ' + _KEEP},
    'panel': {'names': ['panel'], 'desc': 'Crisp native pixel art game UI panel (dark riveted iron with brass corner brackets, a round brass pressure gauge on top '
              'with a cream face, tick marks and a red danger arc but NO needle, a riveted brass bar across the middle). The insides stay flat dark and empty. ' + _KEEP},
    # 画布四周多留边（2026-11-27 112×32 时 PixelLab 把三张上下挪歪、裁掉了下半截）
    'buttons': {'names': ['button', 'button_sel', 'plate'], 'canvas': (128, 48),
                # seed 7701 把按钮中间的深色铁板 / 金板当成背景掏空了：写明实心
                'desc': 'Crisp native pixel art game menu button: a SOLID, fully opaque plate - the inside is FILLED, never hollow or transparent: '
                        'either a dark iron plate inside a riveted brass rim, or a solid polished bright gold plate. No text. ' + _KEEP},
    'tracks': {'names': ['track', 'track_full', 'knob'], 'canvas': (112, 32), 'desc': 'Crisp native pixel art game UI piece (steampunk brass and dark iron). ' + _KEEP},
    'small': {'names': ['toggle_off', 'toggle_on', 'icon_gearbox', 'icon_cooler', 'icon_blast', 'icon_core'], 'canvas': (32, 32),
              'desc': 'Crisp native pixel art small game UI piece or icon (steampunk brass, iron, bright colored part). ' + _KEEP},
    'pack': {'names': [f'pack_{n}' for n in BACKPACK_PARTS[:3]], 'ref': CARD_DIR / 'pixellab' / 'backpack_7300' / 'backpack_dark.png',
             'desc': 'Crisp native pixel art icon: cutaway schematic of a round copper steampunk backpack tank with two exhaust stacks, drawn as a near-black '
                     'silhouette with thin dark-grey inner lines; only the brightly colored part (if any) is lit. ' + _KEEP},
    'pack2': {'names': [f'pack_{n}' for n in BACKPACK_PARTS[3:]], 'ref': CARD_DIR / 'pixellab' / 'backpack_7300' / 'backpack_dark.png',
              'desc': 'Crisp native pixel art icon: cutaway schematic of a round copper steampunk backpack tank with two exhaust stacks, drawn as a near-black '
                      'silhouette with thin dark-grey inner lines; only the brightly colored part is lit. ' + _KEEP},
    # 参考图不能超过 512 格（2026-11-27 拿 940 宽的 ref_UI画风.png 被 PixelLab 拒了）；换连击表的舷窗（seed 7700）圈被画厚、洞变小、王冠走样，
    # 改回默认的锅炉表（卡框、大框用它都稳）
    'door': {'names': ['door'],
             'desc': 'Crisp native pixel art game UI frame: a round steampunk furnace-door ring (thick riveted dark iron with a brass rim, four curly brass ornaments, '
                     'a small brass crown on a vent at the top, a title plate across the top with burnt glowing red-orange edges, a brass sword hilt on the left, a pointed '
                     'brass ornament at the bottom). The middle of the ring stays an empty transparent hole. ' + _KEEP},
    'glass_cracked': {'names': ['glass_cracked'], 'desc': 'Crisp native pixel art round dark smoky glass disc with a few jagged light-grey cracks. ' + _KEEP},
    'glass_clean': {'names': ['glass_clean'], 'desc': 'Crisp native pixel art round dark glass disc with a faint warm orange reflection highlight on its upper left. ' + _KEEP},
    'counter': {'names': ['counter'], 'canvas': (80, 32),
                # 2026-11-27 第一次 PixelLab 回「against policy」（误判，没扣额度），换成更平的描述
                'desc': 'Crisp native pixel art steampunk game UI part: a horizontal brass and dark iron frame with five small blank cream panels in a row. ' + _KEEP},
    'stats': {'names': ['stat_time', 'stat_kills', 'stat_level', 'stat_combo', 'stat_overheat', 'counter'], 'canvas': (64, 32),
              'desc': 'Crisp native pixel art small game UI piece: a riveted brass plaque with a bright icon, or a brass counter housing with empty cream digit windows. ' + _KEEP},
}


def px(group: str, seed: int = 7500, ref_name: str = ''):
    """PixelLab edit-images-v2（按参考图）：一组起始帧一起重画"""
    import pixellab as P
    G = GROUPS[group]
    ims = [Image.open(INIT / f'{n}.png').convert('RGBA') for n in G['names']]
    if 'canvas' in G:
        ims = [pad(im, *G['canvas']) for im in ims]
    w, h = ims[0].size
    assert all(im.size == (w, h) for im in ims), [im.size for im in ims]
    ref = Image.open(PUB / ref_name if ref_name else G.get('ref', STYLE_REF)).convert('RGBA')
    body = {
        'method': 'edit_with_reference',
        'edit_images': [{'image': {'type': 'base64', 'base64': b64(im), 'format': 'png'}, 'width': w, 'height': h} for im in ims],
        'image_size': {'width': w, 'height': h},
        'no_background': True,
        'seed': seed,
        'reference_image': {'image': {'type': 'base64', 'base64': b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height},
        'description': G['desc'],
    }
    out = DIR / 'pixellab' / (f'{group}_{seed}' + (f'_{Path(ref_name).stem}' if ref_name else ''))
    out.mkdir(parents=True, exist_ok=True)
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'menus {group} {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    for n, it in zip(G['names'], imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(out / f'{n}.png')
    after = P.balance()['subscription']['generations']
    print(f'{group} seed {seed}：出了 {len(imgs)} 张，扣 {before - after} 次，剩 {after} → {out}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        prep(*a[1:2])
    elif a[0] == 'prep_backpack':
        prep_backpack()
    elif a[0] == 'px':
        px(a[1], *(int(v) for v in a[2:3]), *a[3:4])


# 挑中的 PixelLab 输出 → public/assets/art/ui/px/。一组多帧的按所有帧的并集裁边（帧之间位置不变），拼成横排
PACK = {
    'ui_pause_showcase': ('showcase_7500', ['showcase']),
    'ui_pause_panel': ('panel_7501', ['panel']),
    'ui_pause_pack': (('pack_7500', 'pack2_7500'), [f'pack_{n}' for n in BACKPACK_PARTS]),
    'ui_menu_button': ('buttons_7702', ['button', 'button_sel']),
    'ui_menu_plate': ('buttons_7702', ['plate']),
    'ui_menu_track': ('tracks_7700', ['track', 'track_full']),
    'ui_menu_knob': ('tracks_7700', ['knob']),
    'ui_menu_toggle': ('small_7500', ['toggle_off', 'toggle_on']),
    'ui_menu_icons': ('small_7500', ['icon_gearbox', 'icon_cooler', 'icon_blast', 'icon_core']),
    'ui_end_door': ('door_7701', ['door']),
    'ui_end_glass': (('glass_cracked_7600', 'glass_clean_7600'), ['glass_cracked', 'glass_clean']),
    'ui_end_stats': ('stats_7600', ['stat_time', 'stat_kills', 'stat_level', 'stat_combo', 'stat_overheat']),
    'ui_end_counter': ('counter_7805', ['counter']),
}


def pack(only: str = ''):
    src = DIR / 'pixellab'
    for out, (dirs, names) in PACK.items():
        if only and only != out:
            continue
        dirs = dirs if isinstance(dirs, tuple) else (dirs,)
        ims = []
        for n in names:
            f = next((src / d / f'{n}.png' for d in dirs if (src / d / f'{n}.png').exists()), None)
            assert f, f'{out}：找不到 {n}'
            ims.append(Image.open(f).convert('RGBA'))
        if len({im.size for im in ims}) > 1:
            # 大小不一（几组拼起来的）：先各自放进最大的画布正中
            W = max(im.width for im in ims)
            H = max(im.height for im in ims)
            ims = [pad(im, W, H) for im in ims]
        box = None
        for im in ims:
            b = im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        ims = [im.crop(box) for im in ims]
        w, h = ims[0].size
        sheet = Image.new('RGBA', (w * len(ims), h), (0, 0, 0, 0))
        for i, im in enumerate(ims):
            sheet.alpha_composite(im, (i * w, 0))
        sheet.save(PUB / f'{out}.png')
        print(f'{out:20s} 每帧 {w}×{h} × {len(ims)}')


# 背包 116×124 那帧上各部件大概在哪（美术像素，[左, 上, 宽, 高]，2026-11-27 对着图量的）
PACK_PART_BOX = {'gearbox': [10, 48, 52, 62], 'cooler': [72, 40, 44, 74], 'blast': [14, 0, 90, 46], 'core': [36, 46, 46, 50]}


def pack_lit():
    """暂停界面要同时点亮好几个部件：从 PixelLab 画的「某个部件亮」那几帧里，按颜色挑出点亮的格子（又亮又饱和，再往外扩 1 格到和全暗帧不一样的边），
    做成 4 张叠加层（变速箱 / 冷却 / 爆破 / 核心），游戏里叠在全暗那帧上。只挑 PixelLab 画好的格子，不画新格子"""
    import colorsys
    W = Image.open(PUB / 'ui_pause_pack.png').convert('RGBA')
    fw = W.width // 5
    fr = [W.crop((i * fw, 0, (i + 1) * fw, W.height)) for i in range(5)]
    dark = fr[0].load()
    out = Image.new('RGBA', (fw * 4, W.height), (0, 0, 0, 0))
    for k in range(1, 5):
        px = fr[k].load()
        w, h = fr[k].size
        lit = set()
        # 只在这个部件那一块里挑（核心那帧整个背包都被照暖了，不限范围会把别的部件一起盖掉）
        bx, by, bw, bh = PACK_PART_BOX[BACKPACK_PARTS[k]]
        for y in range(by, min(h, by + bh)):
            for x in range(bx, min(w, bx + bw)):
                r, g, b, a = px[x, y]
                if a < 128:
                    continue
                _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                dr, dg, db, da = dark[x, y]
                _, ds, dv = colorsys.rgb_to_hsv(dr / 255, dg / 255, db / 255)
                if s > 0.45 and v > 0.5 and (v - dv > 0.18 or da < 128):
                    lit.add((x, y))
        grown = set(lit)
        for x, y in lit:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if bx <= nx < bx + bw and by <= ny < by + bh and 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                        d = dark[nx, ny]
                        if d[3] < 128 or sum(abs(px[nx, ny][c] - d[c]) for c in range(3)) > 40:
                            grown.add((nx, ny))
        op = out.load()
        for x, y in grown:
            op[(k - 1) * fw + x, y] = px[x, y]
        print(f'  点亮层 {k}：{len(lit)} 格亮 → 扩到 {len(grown)} 格')
    out.save(PUB / 'ui_pause_pack_lit.png')

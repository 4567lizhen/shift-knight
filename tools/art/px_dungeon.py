"""第一关地牢的场景素材（2026-11-24，Jacky 选了目标画面「地牢 A」）。

    python tools/art/px_dungeon.py <步骤> [参数]

清单：docs/记录/美术.md「定稿：地牢 A」。和量产共用一本账、一个上限（px_production.BUDGET），超过前拒绝执行。
原件存 raw/art/pixellab/production/dungeon/。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_palette as PAL  # noqa: E402
import px_production as PR  # noqa: E402

OUT = PR.OUT / 'dungeon'

# 地牢的暗石只用色板里偏冷、偏暗的那几段：墨、铁、深石、苔藓、深铜绿
DUNGEON = (PAL.SPEC['base']['ink'] + PAL.SPEC['base']['iron'][:5] + PAL.SPEC['base']['stone'][:4]
           + PAL.SPEC['base']['moss'] + PAL.SPEC['base']['patina'][:2])

FLOOR = ('square top-down floor tiles for an old damp underground dungeon, flat and evenly lit, no shadows, no lighting, '
         'each tile is a cluster of 3 to 6 old flagstones of DIFFERENT sizes and shapes, worn cool grey stone, '
         'thin dark joints between the stones, the joints run out to the tile edges: '
         '1). big flagstone with two smaller ones beside it 2). four flagstones of mixed sizes, a thin crack across one '
         '3). flagstones with a little dark moss growing in the joints 4). flagstones with faint dark grime stains '
         '5). one large cracked flagstone and two small ones 6). mixed flagstones with a few small loose pebbles '
         '7). flagstones with slightly chipped corners 8). mixed flagstones, one slightly darker and damp')


def do_floor(s, seed='4100'):
    r = P.create_tiles_pro(FLOOR, note='地牢地面', tile_type='square_topdown', tile_size=64, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': DUNGEON, 'name': 'dungeon'},
                           seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'floor_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    (d / 'tiles.json').write_text(json.dumps({k: v for k, v in t.items() if k != 'storage_urls' and 'url' not in k},
                                             ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print('  地面', len(urls), '块 →', d, flush=True)
    return {'floor': f'{seed}:{len(urls)}'}


ACID = ('square top-down tiles of a glowing toxic green corrosive liquid surface seen from above, flat, '
        'the liquid runs cleanly to every tile edge so tiles join into one pool: '
        '1). calm liquid surface with faint swirls 2). liquid with a few small bubbles 3). liquid with one big bubble and small ones '
        '4). liquid with soft concentric ripples 5). liquid with a thin floating scum film 6). liquid with tiny popping bubbles '
        '7). calm liquid with a faint brighter glow patch 8). liquid with drifting swirls')

DECALS = {  # 名字: (宽, 高, 描述)。地上零碎，平躺在地上，俯视
    'rubble':  (32, 32, 'a small scattered pile of broken grey stone rubble and pebbles lying flat on a dungeon floor'),
    'scrap':   (32, 32, 'a few rusty scrap metal pieces, bent iron plates, bolts and a small broken gear lying flat on the ground'),
    'moss':    (32, 32, 'a flat patch of dark green moss and grime growing on the ground, irregular shape, thin'),
    'drain':   (32, 32, 'a square rusty iron drain grate set flush into a stone floor, dark slots'),
}


def do_acid(s, seed='4200'):
    r = P.create_tiles_pro(ACID, note='腐蚀液', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': PAL.hexes('acid'), 'name': 'acid'},
                           seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'acid_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    print('  腐蚀液', len(urls), '块 →', d, flush=True)
    return {'acid': f'{seed}:{len(urls)}'}


def do_decals(s, *names):
    got = {}
    for i, n in enumerate(names or DECALS):
        w, h, desc = DECALS[n]
        p = PR.mapobj(f'dungeon_{n}', desc + ', flat colors, no cast shadow', w, h, seed=4300 + i, view='high top-down')
        got[n] = p.name if p else None
    return {'decals': got}


WALL = ('a long straight low dungeon wall seen from the front, dark old stone blocks with moss and grime in the cracks, '
        'identical square stone pillars at exactly regular intervals along it, a rusty iron pipe running along the top edge, '
        'no doors, no torches, no lamps, flat colors, no cast shadow')

GEARS = {  # 名字: (边长, 描述)。墙上的大齿轮，正面看，代码贴在墙前，我来转成循环帧
    'gear_big':   (96, 'a huge old rusty iron cog wheel seen straight from the front, perfectly round, 16 thick square teeth evenly spaced, '
                       'six straight spokes, a round hub with bolts, flat colors, no background, no shadow'),
    'gear_small': (64, 'a big old rusty iron cog wheel seen straight from the front, perfectly round, 12 thick square teeth evenly spaced, '
                       'a solid disc with four round holes, a round hub with a bolt, flat colors, no background, no shadow'),
}

ARCH = ('an arched stone tunnel entrance built into a dark dungeon wall, seen from the front, the inside is pitch dark with a '
        'faint toxic green glow deep inside, a rusty iron portcullis pulled up so only its spiked bottom shows at the top of the arch, '
        'moss and grime on the stones, no torches, no lamps, flat colors, no cast shadow')


def do_wall(s, seed='4400'):
    k = int(seed)
    p = PR.mapobj(f'dungeon_wall_{k}', WALL, 160, 48, seed=k, view='high top-down')
    return {'wall': p.name if p else None}


def do_gears(s, *names):
    got = {}
    for i, n in enumerate(names or GEARS):
        size, desc = GEARS[n]
        got[n] = PR.pixen(f'dungeon_{n}', desc, size, size, seed=4500 + i, outline='single color black outline',
                          view='side').name
    return {'gears': got}


def do_arch(s, seed='4600'):
    k = int(seed)
    p = PR.mapobj(f'dungeon_arch_{k}', ARCH, 96, 96, seed=k, view='high top-down')
    return {'arch': p.name if p else None}


def do_orb_big(s, n='2'):
    """大能量球（值 ≥ 5 的那种）：原来代码把小球放大 1.5 倍，像素跟着变大；改成原生画一颗大的，像素大小和全场一样。"""
    got = []
    for i in range(int(n)):
        k = PR._next('orb_big')
        got.append(PR.pixen(f'orb_big_{k}', 'a glowing cyan energy orb, round gem of pure energy with a pale cyan highlight '
                            'and a few small facets, game pickup, no white, ' + PR.FLAT, 20, 20, seed=4700 + k,
                            outline='single color black outline').name)
    return {'files': got}


# ---------------------------------------------------------------- 风格定稿 A3 之后的第一批（2026-11-24）
CONCEPT = PR.P.ROOT / 'raw' / 'art' / 'concept' / 'target'


def _b64(path, size=None):
    import base64
    import io
    from PIL import Image
    im = Image.open(path).convert('RGBA')
    if size and im.size != size:   # 起始图放进目标画布正中，四周透明
        c = Image.new('RGBA', size, (0, 0, 0, 0))
        c.alpha_composite(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
        im = c
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode(), 'format': 'png'}


def mapobj2(name, desc, w, h, seed, view='high top-down', init=None, strength=300, shading='medium shading'):
    """map-objects，可带起始图（A3 定稿里抠的那块），1 次。"""
    import base64
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'view': view,
            'outline': 'single color outline', 'shading': shading, 'detail': 'high detail', 'seed': seed}
    if init:
        body['init_image'] = _b64(init, (w, h))
        body['init_image_strength'] = strength
    r = P.call('POST', '/map-objects', body)
    P.log_usage('/map-objects', body, r, name)
    j = P.wait_job(r['background_job_id'], quiet=True)
    img = (j.get('last_response') or {}).get('image')
    if j.get('status') != 'completed' or not isinstance(img, str):
        print('失败', name, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
        return None
    p = PR.OUT / 'img' / f'{name}.png'
    p.write_bytes(base64.b64decode(img))
    print('  ', name, '→', p.name, flush=True)
    return p


A3 = {  # 名字: (宽, 高, 视角, 起始图, 描述)
    'a3_wallface': (256, 96, 'high top-down', None,
                    'a long straight tall dungeon wall seen from the front, dark old stone blocks at the bottom, big riveted rusty '
                    'iron plates above, one thick horizontal rusty pipe running along it, grime and a little moss, identical '
                    'vertical riveted iron pilasters at exactly regular intervals, very dark and gloomy, no doors, no lamps'),
    'a3_outlet':   (96, 96, 'high top-down', 'a3_crop_outlet_l.png',
                    'a big round sewer pipe outlet built into a dark dungeon wall, thick riveted rusty iron ring, broken rusty bars '
                    'hanging in the opening, pitch dark inside with a faint toxic green glow, a thin trickle of murky water '
                    'pouring out of the bottom, empty, no creatures'),
    # 第一次的出口用了 A3 抠图当起始图，出来连背景方块和里面的哥布林一起画了，不能用；这两条只用文字
    'a3_outlet_b': (96, 96, 'high top-down', None,
                    'a big round sewer pipe outlet in a wall, seen from the front: a thick round riveted rusty iron ring, a few '
                    'broken rusty bars hanging down inside the opening, pitch black inside with a faint toxic green glow, '
                    'a thin trickle of murky water spilling from the bottom lip, nothing else, empty'),
    'a3_outlet_c': (96, 96, 'high top-down', None,
                    'a round sewer tunnel mouth in a dungeon wall, seen from the front, heavy riveted iron collar, bent broken '
                    'grate bars, dark inside with a dim toxic green glow, slime dripping, empty, no creatures'),
    'a3_wallplates': (256, 64, 'high top-down', None,
                      'a long straight low dungeon wall seen from the front made of big dark riveted rusty iron plates bolted '
                      'over old stone, identical vertical iron braces at exactly regular intervals, grime streaks, very dark'),
    'a3_hole':     (80, 64, 'high top-down', None,
                    'a round sewer opening in a wet stone dungeon floor seen from above, rusty riveted iron rim, two broken grate '
                    'bars, pitch dark inside with a faint toxic green glow deep down, wet dark stones around it'),
    'a3_pipe_v':   (40, 128, 'high top-down', None,
                    'a tall vertical thick rusty iron pipe with riveted flange joints and a small valve, standing against a wall'),
    'a3_pipe_elbow': (96, 96, 'high top-down', None,
                      'a thick rusty iron pipe coming down and bending 90 degrees to run sideways, riveted flange joints'),
    'a3_piston':   (64, 128, 'high top-down', None,
                    'a big rusty iron steam piston machine standing upright, a riveted cylinder with a thick shiny rod, '
                    'bolted base plate'),
    'a3_chain':    (32, 128, 'high top-down', None, 'a heavy rusty iron chain hanging straight down, big links'),
    'a3_box':      (96, 64, 'high top-down', None,
                    'a big riveted rusty iron machine housing box with bolted plates and a small pressure gauge, dark and old'),
}

A3_GEARS = {  # Pixen 正面齿轮
    'a3_gear_huge': (160, 'a huge old rusty iron cog wheel seen straight from the front, perfectly round, 24 identical square '
                          'teeth evenly spaced, an inner ring, eight straight spokes, a big round hub with bolts, rivets on the rim, '
                          'flat colors, no background, no shadow'),
    'a3_gear_mid':  (112, 'a big old rusty iron cog wheel seen straight from the front, perfectly round, 18 identical square '
                          'teeth evenly spaced, six straight spokes, a round hub with bolts, flat colors, no background, no shadow'),
}


def do_a3(s, *names):
    got = {}
    for i, n in enumerate(names or A3):
        w, h, view, init, desc = A3[n]
        p = mapobj2(n, desc, w, h, seed=5000 + i, view=view, init=(CONCEPT / init) if init else None)
        got[n] = p.name if p else None
    return {'a3': got}


def do_a3_gears(s, *names):
    got = {}
    for i, n in enumerate(names or A3_GEARS):
        size, desc = A3_GEARS[n]
        got[n] = PR.pixen(n, desc, size, size, seed=5100 + i, outline='single color black outline', view='side').name
    return {'gears': got}


COBBLE = ('square top-down floor tiles for a dark wet underground dungeon, flat and evenly lit, no shadows, no lighting, '
          'SMALL old stone bricks and cobbles, each stone only about a quarter of the tile wide, laid in uneven courses, '
          'cool dark grey stone, thin dark joints, the stones run out to the tile edges: '
          '1). small rectangular bricks in uneven rows 2). small cobbles of mixed sizes 3). small bricks with a thin crack '
          '4). small bricks with dark wet grime in the joints 5). small cobbles with a little moss in the joints '
          '6). small bricks, one missing leaving a dark hole 7). small bricks with a faint damp stain 8). small mixed cobbles and bricks')


def do_slab32(s, seed='5300'):
    """第一版石板的写法，地砖从 64 缩到 32：石头大约 8–20 像素，接近 A3 的地面（2026-11-24；小砖那批像砖墙，不用）。"""
    r = P.create_tiles_pro(FLOOR, note='地牢石板 32', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': DUNGEON, 'name': 'dungeon'},
                           seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'slab32_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    print('  石板 32', len(urls), '块 →', d, flush=True)
    return {'slab32': f'{seed}:{len(urls)}'}


def do_cobble(s, seed='5200'):
    r = P.create_tiles_pro(COBBLE, note='地牢小碎石砖', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           outline_mode='segmentation', target_palette={'colors': DUNGEON, 'name': 'dungeon'},
                           seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'cobble_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    print('  碎石砖', len(urls), '块 →', d, flush=True)
    return {'cobble': f'{seed}:{len(urls)}'}


# ---------------------------------------------------------------- A3 第二批（2026-11-24）：后墙、高竖管、墙面变体、天花板水管、排水沟
B2 = {  # map-objects：名字: (宽, 高, 视角, 描述)
    'b2_back_1': (256, 128, 'side',
                  'a section of a dark old dungeon back wall seen straight from the front: big dark stone blocks, two vertical '
                  'rusty pipes running up, a riveted iron band across, grime streaks and dripping slime, very dark and gloomy, '
                  'no doors, no lamps, no windows'),
    'b2_back_2': (256, 128, 'side',
                  'a section of a dark old dungeon back wall seen straight from the front: rough dark stone bricks, a few '
                  'bolted rusty iron plates, thin pipes and conduits running across, moss in the cracks, very dark, no lamps'),
    'b2_face_2': (256, 96, 'high top-down',
                  'a long straight tall dungeon wall seen from the front, dark old stone blocks, a thick horizontal rusty pipe '
                  'along the top edge held by brackets at regular intervals, a second thinner pipe lower down, grime, very dark'),
    'b2_face_3': (256, 96, 'high top-down',
                  'a long straight tall dungeon wall seen from the front, dark old stone blocks with rusty riveted iron reinforcement '
                  'strips at exactly regular intervals, a thick horizontal rusty pipe along the top edge, moss and grime, very dark'),
}

B2_PIXEN = {  # Pixen：名字: (宽, 高, 描述)
    'b2_pipe_tall': (32, 256, 'one very tall straight vertical thick rusty iron pipe with riveted flange joints every so often, '
                              'standing upright, flat colors, no background'),
    'b2_ceil_long': (256, 64, 'a long thick horizontal rusty iron pipe seen from above, with two riveted flange joints, one joint '
                              'leaking and dripping toxic green slime, dark and dirty, flat colors, no background'),
    'b2_ceil_bend': (128, 128, 'a thick rusty iron pipe seen from above that runs in from the left and bends 90 degrees down, '
                               'a riveted flange joint at the bend leaking toxic green slime, dark and dirty, flat colors, no background'),
}

DRAIN = 'a narrow stone gutter channel in a dark dungeon floor, old stone edges, murky dark water with a faint green sheen flowing in it'


CEIL = {  # 天花板上的东西（Jacky 2026-11-24：加天花板细节，显出在地底下）。Pixen：名字: (宽, 高, 描述)
    'ceil_pipe_a':   (256, 48, 'a long thick straight horizontal rusty iron pipe seen from above, riveted flange joints, '
                               'one joint leaking a thin drip of toxic green slime, dark and dirty, flat colors, no background'),
    'ceil_pipe_b':   (256, 64, 'two long parallel rusty iron pipes of different thickness running side by side, seen from above, '
                               'held together by riveted iron clamps, dark and dirty, flat colors, no background'),
    'ceil_elbow':    (128, 128, 'a thick rusty iron pipe seen from above that comes in from the left and bends 90 degrees downward, '
                                'a riveted flange at the bend, dark and dirty, flat colors, no background'),
    'ceil_tee':      (128, 96, 'a thick rusty iron pipe T junction seen from above with a round iron valve wheel on top, '
                               'riveted flanges, one flange leaking a drip of toxic green slime, dark, flat colors, no background'),
    'ceil_beam':     (320, 48, 'a long heavy riveted iron I-beam girder seen from above, rusty, with bolted plates at the ends, '
                               'dark, flat colors, no background'),
    'ceil_truss':    (256, 64, 'a long rusty iron lattice truss beam seen from above, diagonal cross bracing, rivets, dark, '
                               'flat colors, no background'),
    'ceil_cables':   (256, 64, 'a bundle of old thick black cables and a thin pipe drooping in a shallow curve, held by two rusty '
                               'iron brackets at the ends, seen from above, dark, flat colors, no background'),
    'ceil_chain':    (32, 160, 'a heavy rusty iron chain hanging straight down with a big hook at the bottom, seen from the front, '
                               'dark, flat colors, no background'),
}


def do_ceil(s, *names):
    got = {}
    for i, n in enumerate(names or CEIL):
        w, h, desc = CEIL[n]
        got[n] = PR.pixen(n, desc, w, h, seed=5700 + i, outline='single color black outline').name
    return {'ceil': got}


def do_b2(s, *names):
    got = {}
    for i, n in enumerate(names or B2):
        w, h, view, desc = B2[n]
        p = mapobj2(n, desc, w, h, seed=5400 + i, view=view)
        got[n] = p.name if p else None
    return {'b2': got}


def do_b2_pixen(s, *names):
    got = {}
    for i, n in enumerate(names or B2_PIXEN):
        w, h, desc = B2_PIXEN[n]
        got[n] = PR.pixen(n, desc, w, h, seed=5500 + i, outline='single color black outline').name
    return {'b2_pixen': got}


def do_drain(s, seed='5600'):
    r = P.create_tiles_pro(DRAIN, note='排水沟套件', tile_type='square_topdown', tile_size=32, tile_view='top-down',
                           tile_feature='roads', outline_mode='segmentation',
                           target_palette={'colors': PAL.hexes('scene'), 'name': 'scene'}, seed=int(seed))
    P.wait_job(r['background_job_id'], quiet=True)
    t = P.get_tiles_pro(r['tile_id'])
    d = OUT / f'drain_{seed}'
    d.mkdir(parents=True, exist_ok=True)
    urls = t.get('storage_urls') or {}
    for k, url in urls.items():
        P.download(url, d / f'{k}.png')
    (d / 'tiles.json').write_text(json.dumps({k: v for k, v in t.items() if k != 'storage_urls'}, ensure_ascii=False,
                                             indent=2, default=str), encoding='utf-8')
    print('  排水沟', len(urls), '块 →', d, flush=True)
    return {'drain': f'{seed}:{len(urls)}'}


STEPS = {'ceil': (18, do_ceil), 'b2': (8, do_b2), 'b2_pixen': (6, do_b2_pixen), 'drain': (20, do_drain), 'slab32': (15, do_slab32), 'cobble': (15, do_cobble), 'a3': (10, do_a3), 'a3_gears': (4, do_a3_gears), 'orb_big': (2, do_orb_big), 'floor': (25, do_floor), 'acid': (15, do_acid), 'decals': (4, do_decals), 'wall': (2, do_wall),
         'gears': (2, do_gears), 'arch': (2, do_arch)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    try:
        PR.step('dungeon_' + name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))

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


STEPS = {'orb_big': (2, do_orb_big), 'floor': (25, do_floor), 'acid': (15, do_acid), 'decals': (4, do_decals), 'wall': (2, do_wall),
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

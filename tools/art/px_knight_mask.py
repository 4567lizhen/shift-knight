"""骑士换新造型：黄铜机械面具（2026-11-25 Jacky 选样图 ②，回复「2」）。

    python tools/art/px_knight_mask.py state [种子]   # 在现在游戏里那个骑士（showroom/knight_sheath：滑行姿势、剑在腰间）上一句话换头，8 个朝向一起改（约 10 次）
    python tools/art/px_knight_mask.py preview        # 新旧 8 向站姿并排（原生 ×6），出 review/美术样张/骑士面具/新造型_8向_新旧并排.png

新角色存进 showroom/state.json 的 chars.knight_mask，图下载到 raw/art/pixellab/showroom/knight_mask/（rotations = 8 向滑行姿势）。
这 8 张就是之后骨骼摆姿势出动作的母帧（和旧母帧同一个比例：身高 44–48 像素，只是画布 48，放进 80 格子时补边）。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_production as PR  # noqa: E402

SHOW = P.ROOT / 'raw' / 'art' / 'pixellab' / 'showroom'
STATE = SHOW / 'state.json'
REVIEW = P.ROOT / 'review' / '美术样张' / '骑士面具'
DIRS = ['south', 'south-east', 'east', 'north-east', 'north', 'north-west', 'west', 'south-west']
MASK_STATE = ('His face is now completely hidden behind a smooth brass-and-iron mechanical mask that covers the whole face from '
              'forehead to chin: two round dark goggle lenses with a warm orange glow behind them, a small riveted breathing grille '
              'where the mouth would be, thin leather straps around the head. No skin, no eyes, no mouth visible. His old goggles '
              'on the forehead are gone (the mask replaces them). His short spiky white hair stays completely free and clearly '
              'visible on top and at the back of the head. Keep exactly the same gliding pose, body size, armor, backpack, '
              'sheathed sword, empty hands and colors. No fire, no smoke.')


def load():
    return json.loads(STATE.read_text(encoding='utf-8'))


def save(s):
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')


def do_state(s_, seed=3100):
    s = load()
    cid = s['chars']['knight_sheath']['id']
    r = P.create_state(cid, MASK_STATE, state_name='brass mask', use_color_palette_from_reference=True, seed=seed,
                       note='骑士新造型：黄铜机械面具（状态）')
    s.setdefault('chars', {})['knight_mask'] = {'id': r['character_id'], 'seed': seed}
    save(s)
    j = P.wait_job(r['background_job_id'], quiet=True)
    if j.get('status') != 'completed':
        print('失败', json.dumps(j.get('last_response'), ensure_ascii=False)[:600])
        return {'failed': True}
    P.fetch_character(r['character_id'], SHOW / 'knight_mask')
    return {'seed': seed}


def preview():
    rows = []
    for name in ('knight_sheath', 'knight_mask'):
        tiles = []
        for d in DIRS:
            im = Image.open(SHOW / name / 'rotations' / f'{d}.png').convert('RGBA')
            bg = Image.new('RGBA', im.size, (58, 54, 50, 255))
            bg.alpha_composite(im)
            tiles.append(bg.resize((im.width * 6, im.height * 6), Image.NEAREST))
        row = Image.new('RGB', (sum(t.width + 6 for t in tiles), tiles[0].height + 16), (16, 16, 16))
        d_ = ImageDraw.Draw(row)
        x = 0
        for t, dn in zip(tiles, DIRS):
            row.paste(t.convert('RGB'), (x, 16))
            d_.text((x + 2, 2), dn, fill=(255, 220, 120))
            x += t.width + 6
        rows.append(row)
    o = Image.new('RGB', (rows[0].width, sum(r.height + 8 for r in rows)), (16, 16, 16))
    y = 0
    for r in rows:
        o.paste(r, (0, y))
        y += r.height + 8
    REVIEW.mkdir(parents=True, exist_ok=True)
    o.save(REVIEW / '新造型_8向_新旧并排.png')
    return REVIEW / '新造型_8向_新旧并排.png'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'state':
        seed = int(a[1]) if len(a) > 1 else 3100
        PR.step(f'knight_mask_state_{seed}', 12, lambda s_: do_state(s_, seed))
        print(preview())
    elif a and a[0] == 'preview':
        print(preview())
    else:
        raise SystemExit(__doc__)

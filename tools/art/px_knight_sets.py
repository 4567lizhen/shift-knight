"""把 PixelLab 角色动作的原帧（raw/…/knight_char/anim/<动作>__<组号>/<朝向>/NN.png，画布大小不一）拼成游戏用的精灵表：
68×68 一格，脚底落在第 50 行、脚的中心在第 34 列（和现在的骑士图同一个锚点）。只挪位置，不改像素。
同一个朝向的所有帧挪同样多（按这一套里脚的中位位置定），人不会在格子里左右跳。

    python tools/art/px_knight_sets.py build <动作名> [输出名]     # → raw/…/knight_char/sheets/<输出名>/knight_px_<输出名>_<朝向>.png
    python tools/art/px_knight_sets.py stats <动作名>             # 身高、宽、细节抖动（不出图）
    python tools/art/px_knight_sets.py adopt [动作名]             # 默认 skate_steady（滑行）。装成正式的移动循环 knight_px_stride_* 和零档站姿 knight_px_stand_*（见文件末尾）
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from knight_motion_study import detail  # noqa: E402

BASE = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_char'
CELL, FOOT_ROW, FOOT_X = 68, 50, 34


def folder(name):
    hits = sorted(glob.glob(str(BASE / 'anim' / f'{name}__*')))
    if not hits:
        raise SystemExit(f'没有 {name}')
    return Path(hits[-1])


def frames_of(name, d):
    return [np.asarray(Image.open(f).convert('RGBA')) for f in sorted(glob.glob(str(folder(name) / d / '[0-9][0-9].png')))]


def feet(a):
    al = a[..., 3] > 0
    bot = int(np.where(al.any(1))[0].max())
    return bot, float(np.where(al[max(0, bot - 2):bot + 1].any(0))[0].mean())


def place(frs):
    """这一套的统一挪法：脚底 = 各帧最低那一行的中位，脚中心 = 各帧的中位。"""
    f = [feet(a) for a in frs]
    bot = int(np.median([x[0] for x in f]))
    cx = float(np.median([x[1] for x in f]))
    return int(round(FOOT_X - cx)), FOOT_ROW - bot


def to_cell(a, dx, dy):
    c = np.zeros((CELL, CELL, 4), np.uint8)
    h, w = a.shape[:2]
    ys, xs = np.where(a[..., 3] > 0)
    lost = 0
    for y, x in zip(ys, xs):
        y2, x2 = y + dy, x + dx
        if 0 <= y2 < CELL and 0 <= x2 < CELL:
            c[y2, x2] = a[y, x]
        else:
            lost += 1
    return c, lost


def dirs_of(name):
    return sorted(p.name for p in folder(name).iterdir() if p.is_dir())


def stats(name):
    out = {}
    for d in dirs_of(name):
        frs = frames_of(name, d)
        dx, dy = place(frs)
        cells = [to_cell(a, dx, dy) for a in frs]
        cs = [c for c, _ in cells]
        hs = [int(np.ptp(np.where((c[..., 3] > 0).any(1))[0])) + 1 for c in cs]
        ws = [int(np.ptp(np.where((c[..., 3] > 0).any(0))[0])) + 1 for c in cs]
        det = [detail(cs[i], cs[(i + 1) % len(cs)]) for i in range(len(cs))]
        bots = [feet(c)[0] for c in cs]
        out[d] = {'帧': len(cs), '高': f'{min(hs)}–{max(hs)}', '宽': f'{min(ws)}–{max(ws)}', '细节抖动中位%': round(float(np.median(det)) * 100),
                  '细节抖动最大%': round(float(np.max(det)) * 100), '脚底跳': int(np.ptp(bots)), '出格像素': int(sum(l for _, l in cells))}
    return out


def build(name, out=None):
    out = out or name
    o = BASE / 'sheets' / out
    o.mkdir(parents=True, exist_ok=True)
    for d in dirs_of(name):
        frs = frames_of(name, d)
        dx, dy = place(frs)
        sheet = Image.new('RGBA', (CELL * len(frs), CELL), (0, 0, 0, 0))
        for i, a in enumerate(frs):
            sheet.alpha_composite(Image.fromarray(to_cell(a, dx, dy)[0]), (i * CELL, 0))
        sheet.save(o / f'knight_px_{out}_{d.replace("-", "_")}.png')
    print('已拼', out, dirs_of(name))


if __name__ == '__main__' and sys.argv[1:2] != ['adopt']:
    cmd, *rest = sys.argv[1:]
    if cmd == 'stats':
        for d, v in stats(rest[0]).items():
            print(d, json.dumps(v, ensure_ascii=False))
    else:
        build(*rest)


# ───────────────────────── 正式用的一套（2026-11-29 Jacky 先选了「跑步」，在游戏里看了说「太诡异」，改成「滑行」） ─────────────────────────
PX = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'
ROT = ROOT / 'raw' / 'art' / 'pixellab' / 'showroom' / 'knight_mask' / 'rotations'
DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east']


SETS = {
    'skate_steady': ('滑行', 10, '一句话写成的滑行动作（skate_steady），'),
    'running-8-frames': ('跑步', 12, '模板跑步（running-8-frames，步幅 1.3），'),
}


def adopt(name='skate_steady'):
    """把一套动作装成骑士正式的移动循环 knight_px_stride_<朝向>（8 帧），再用角色的八张站立基础图做零档停住的姿势
    knight_px_stand_<朝向>（1 帧）。都是 68 格、脚底第 50 行、脚中心第 34 列。打印要加进 manifest.art.json 的条目。
    name = raw/…/knight_char/anim/ 下的动作名（SETS 里登记过的才有名字和 fps）。"""
    label, fps, how = SETS[name]
    lines = []
    for d in DIRS:
        u = d.replace('-', '_')
        frs = frames_of(name, d)
        dx, dy = place(frs)
        sheet = Image.new('RGBA', (CELL * len(frs), CELL), (0, 0, 0, 0))
        for i, a in enumerate(frs):
            sheet.alpha_composite(Image.fromarray(to_cell(a, dx, dy)[0]), (i * CELL, 0))
        sheet.save(PX / f'knight_px_stride_{u}.png')
        lines.append({'id': f'knight_px_stride_{u}', 'type': 'spritesheet', 'path': f'art/characters/px/knight_px_stride_{u}.png',
                      'frameWidth': CELL, 'frameHeight': CELL, 'frames': len(frs), 'displayHeight': 136, 'origin': [0.5, 0.75], 'pixelArt': True,
                      'status': 'sample', 'fps': fps, 'loop': True,
                      'note': f'骑士的移动循环（{d}，2026-11-29 Jacky 选的「{label}」）：所有档位、直行和转弯都用这一套，档位越高播得越快。'
                              f'PixelLab 骑士角色 + {how}画在角色自己的骨架上，八个朝向照同一段动作画；'
                              '只按脚底对齐摆进 68 格，没改像素。tools/art/px_knight_char.py、px_knight_sets.py adopt。'})
        r = np.asarray(Image.open(ROT / f'{d}.png').convert('RGBA'))
        rdx, rdy = place([r])
        c, lost = to_cell(r, rdx, rdy)
        Image.fromarray(c).save(PX / f'knight_px_stand_{u}.png')
        lines.append({'id': f'knight_px_stand_{u}', 'type': 'spritesheet', 'path': f'art/characters/px/knight_px_stand_{u}.png',
                      'frameWidth': CELL, 'frameHeight': CELL, 'frames': 1, 'displayHeight': 136, 'origin': [0.5, 0.75], 'pixelArt': True,
                      'status': 'sample',
                      'note': f'骑士零档停住的站姿（{d}）：PixelLab 骑士角色的站立基础图，只按脚底对齐摆进 68 格。'})
    out = BASE / 'adopt_manifest_lines.json'
    out.write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding='utf-8')
    print('已装', len(lines), '张；清单条目在', out)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'adopt':
    adopt(*sys.argv[2:])

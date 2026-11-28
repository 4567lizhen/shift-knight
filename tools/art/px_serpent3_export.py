"""污泥巨蛇 3 倍正式素材导出（2026-11-28）：挑好的图 → public/assets/art/enemies/px/serpent_*.png，锁敌人色板、按格子对齐、抠发光层、跑质检、出预览。

    python tools/art/px_serpent3_export.py            # 导出 + 预览（review/美术样张/BOSS巨蛇/3倍正式素材.png）

朝向顺序（蛇头、尾巴一样）：东、东南、南、西南、西、西北、北、东北——从东开始顺时针（屏幕 y 向下），下标 = round(atan2(vy, vx) / 45°) mod 8。
蛇头帧 = 朝向下标 × 2 + (张嘴 ? 1 : 0)。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_serpent as S  # noqa: E402
import px_serpent3 as S3  # noqa: E402
import sprite_qc as Q  # noqa: E402

RAW = S3.RAW
OUT = S.OUT
DIRS = S.EXPORT_DIRS
# 张嘴帧从哪一次「张嘴」改出来的（create-character-state，三次种子 7 / 9 / 13）：每个朝向挑干净的那张；
# 西北三次都有小洞，张嘴帧直接用闭嘴帧（斜后方只看得到一点嘴）；13 那次正北的舌头从头顶戳出来，不用
OPEN_FROM = {'east': 'head_open_s7', 'south-east': 'head_open_s7', 'south': 'head_open_s9', 'south-west': 'head_open_s7',
             'west': 'head_open_s9', 'north-west': 'head_closed', 'north': 'head_open_s7', 'north-east': 'head_open_s7'}
# 尾巴：generate-8-rotations-v3 交回来的顺序不标准、角度也不匀，按骨角朝向（= 游动方向的反面）目测挑
TAIL_FROM = {'east': ('rot_tail_x_21', 'idx0'), 'south-east': ('rot_tail_x_21', 'idx6'), 'south': ('rot_tail_x_21', 'idx5'),
             'south-west': ('rot_tail_x_21', 'idx4'), 'west': ('rot_tail_x_21', 'idx3'), 'north-west': ('rot_tail_x_21', 'idx2'),
             'north': ('rot_tail_x_22', 'idx1'), 'north-east': ('rot_tail_x_21', 'idx1')}
SEG = {'serpent_seg': RAW / 'gen_seg_33' / '00.png', 'serpent_seg_half': RAW / 'edit_seg_half_7.png',
       'serpent_seg_dead': RAW / 'edit_seg_dead_10.png', 'serpent_seg_pustule': RAW / 'edit_seg_pustule_3.png'}
NO_GLOW = {'serpent_seg_dead'}


def qc_row(name, frames):
    rows = []
    for i, f in enumerate(frames):
        r, _ = Q.check(Image.fromarray(f))
        rows.append(f"{i}:h{r['small_holes']}s{r['strays']}p{r['parts']}")
    print(name, len(frames), '帧', ' '.join(rows), flush=True)


def save_sheet(name, frames, glow=True):
    Image.fromarray(np.concatenate(frames, axis=1)).save(OUT / f'{name}.png')
    if glow:
        g = [S.glow_of(f) for f in frames]
        if any(x[..., 3].any() for x in g):
            Image.fromarray(np.concatenate(g, axis=1)).save(OUT / f'{name}_glow.png')
            return True
    return False


def export():
    res = {}
    head = []
    for d in DIRS:
        c = Image.open(RAW / 'head_closed' / f'{d}.png')
        o = Image.open(RAW / OPEN_FROM[d] / f'{d}.png')
        head += S3.place([c, o], 192)
    save_sheet('serpent_head', head)
    res['serpent_head'] = head
    tail = []
    for d in DIRS:
        folder, idx = TAIL_FROM[d]
        tail += S3.place([Image.open(RAW / folder / f'{idx}.png')], 96)
    save_sheet('serpent_tail', tail)
    res['serpent_tail'] = tail
    segs = S3.place([Image.open(p) for p in SEG.values()], 108)
    for (name, _), f in zip(SEG.items(), segs):
        save_sheet(name, [f], glow=name not in NO_GLOW)
        res[name] = [f]
    for k, v in res.items():
        qc_row(k, v)
    preview(res)


def preview(res):
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
    z = 2
    rows = [('serpent_head 闭嘴 / 张嘴（东 东南 南 西南 西 西北 北 东北）', res['serpent_head']),
            ('serpent_tail（东 东南 南 西南 西 西北 北 东北）', res['serpent_tail']),
            ('身体：满血 / 半血 / 打废 / 鼓包', res['serpent_seg'] + res['serpent_seg_half'] + res['serpent_seg_dead'] + res['serpent_seg_pustule'])]
    W = max(sum(f.shape[1] * z + 6 for f in fr) for _, fr in rows) + 20
    H = sum(max(f.shape[0] for f in fr) * z + 34 for _, fr in rows) + 10
    o = Image.new('RGBA', (W, H), (38, 36, 34, 255))
    d = ImageDraw.Draw(o)
    y = 6
    for title, fr in rows:
        d.text((10, y), title, font=font, fill=(255, 225, 150))
        x = 10
        for f in fr:
            im = Image.fromarray(f)
            o.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y + 28))
            x += im.width * z + 6
        y += max(f.shape[0] for f in fr) * z + 34
    dst = S.ROOT / 'review' / '美术样张' / 'BOSS巨蛇' / '3倍正式素材.png'
    o.convert('RGB').save(dst)
    print('预览 →', dst)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    export()

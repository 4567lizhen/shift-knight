"""机位草图那套做法出的怪（px_rig_gen.py：不建角色、直接从一张图出动作）→ 游戏用的图 + manifest。

    python tools/art/px_rig_export.py goblins            三种哥布林：走路 + 5 种倒下（编号和老的一样，游戏代码不用改）
    python tools/art/px_rig_export.py goblins --dry      只算格子、质检，不写文件

挑哪段、哪几帧写在 PICKS 里（只能整帧挑，不改像素）。补过帧的段用 <段>_fixed 文件夹（px_rig_gen.py fixrig）。
同一只怪的所有动作出自同一张 64 画布、同一个落脚点：走路和倒下用同一个裁切窗口，倒下时不会跳位置
（px_export_showroom.strip_from 是每段各自按最低点对齐，倒下躺平的最低点和站着不一样，这里不用它）。
只读本地文件，不联网、不花次数。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import px_export_showroom as X  # noqa: E402
import px_palette as PAL  # noqa: E402
import sprite_qc as Q  # noqa: E402

RIG = X.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
ART = X.ART / 'enemies' / 'px'
SCALE = X.SCALE

DEATH_DESC = {
    1: '往后倒、仰面躺下',
    2: '往前扑、脸朝下趴着',
    3: '跪下、蜷成一团侧躺',
    4: '一屁股坐地上、再往后仰躺，膝盖弓着',
    5: '膝盖一软跪下、往前栽、脸着地撅着',
}

# 怪 → {'walk' | 1..5: (段文件夹, [帧号 | 补帧候选文件])}。走路扔第 0 帧（输入原图，循环接回去会重复一帧）。
# 倒下只能整帧挑：带小洞的帧抽掉；最后一帧（尸体）有洞补不上时，停在前面已经躺平、干净的那帧。
# 字符串 = 补帧（px_rig_gen.py fixrig）出过的候选：过了质检，但和原帧剪影差得多一点（IoU < 0.85）没被自动换上，
# 倒下动作还没人认可过，衔接自然就拿来当中间帧（2026-11-29）。
_A = 'anim_goblin_{}_base_mm_{}_d0'
PICKS = {
    'goblin_wild': {
        'walk': (_A.format('wild', 'gwalk_8003') + '_fixed_fixed', list(range(1, 9))),
        1: (_A.format('wild', 'gdeath1_8211') + '_fixed', [0, 3, 4, 6, _A.format('wild', 'gdeath1_8211') + '_fixcand/05_fwd_10002_3.png', 7,
                                                           _A.format('wild', 'gdeath1_8211') + '_fixcand/08_back_10061_1.png']),
        2: (_A.format('wild', 'gdeath2_8122'), [0, 2, 3, 4, 5, 6, 7, 8]),
        3: (_A.format('wild', 'gdeath3_8233') + '_fixed', [0, 2, 3, 4, 5, 6]),
        4: (_A.format('wild', 'gdeath4_8244'), [0, 3, 4, 5, 6, 7, 8]),
        5: (_A.format('wild', 'gdeath5_8255') + '_fixed', [0, 2, 3, 4, 6, 7]),
    },
    'goblin_wild_armed': {
        'walk': (_A.format('wild_armed', 'gwalk_8003') + '_fixed', list(range(1, 9))),
        1: (_A.format('wild_armed', 'gdeath1_8111'), [0, 1, 3, 4, 5, 6, 8]),
        2: (_A.format('wild_armed', 'gdeath2_8122'), [0, 2, 3, 4, 5, 7, 8]),
        3: (_A.format('wild_armed', 'gdeath3_8133') + '_fixed', [0, 2, 3, 4, 5, 6, 7, 8]),
        4: (_A.format('wild_armed', 'gdeath4_8244'), [0, 1, 3, 5, 7, 8]),
        5: (_A.format('wild_armed', 'gdeath5_8155') + '_fixed', [0, _A.format('wild_armed', 'gdeath5_8155') + '_fixcand/03_fwd_9962_2.png',
                                                                 4, 5, 6, 7, 8]),
    },
    'goblin_mod': {
        'walk': (_A.format('mod', 'gwalk_8001') + '_fixed', list(range(1, 9))),
        1: (_A.format('mod', 'gdeath1_8211'), [0, 2, 3, 4, 6, 7, 8]),
        2: (_A.format('mod', 'gdeath2_8322') + '_fixed', [0, 2, 3, 4, 5, 7, 8]),
        3: (_A.format('mod', 'gdeath3_8333'), list(range(0, 9))),
        4: (_A.format('mod', 'gdeath4_8144'), list(range(0, 9))),
        5: (_A.format('mod', 'gdeath5_8255'), [0, 1, 2, 4, 5, 6, 7, 8]),
    },
}

GOBLINS = {
    # 怪（px_rig_gen 的 JOBS 名） → (游戏编号, 中文名, 走路 fps)
    'goblin_wild': ('enemy_goblin_wild', '自然哥布林', 12),
    'goblin_wild_armed': ('enemy_goblin_wild_armed', '背刀的自然哥布林', 12),
    'goblin_mod': ('enemy_rivet_goblin', '改造哥布林', 12),
}


def load(folder, idx):
    d = RIG / folder
    fs = sorted(d.glob('*.png'))
    return [PAL.snap(Image.open(RIG / i if isinstance(i, str) else fs[i]).convert('RGBA'), 'enemy') for i in idx]


def bbox(im):
    a = np.asarray(im)[..., 3] > 0
    ys, xs = np.where(a)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def land_of(frames):
    """砸地那帧：身子高度第一次落到「最后一帧（尸体）高度 + 2」以内的那帧"""
    hs = [bbox(f)[3] - bbox(f)[1] for f in frames]
    end = hs[-1]
    for i, h in enumerate(hs):
        if i > 0 and h <= end + 2:
            return i
    return len(frames) - 1


def export(key, dry=False):
    eid, label, fps = GOBLINS[key]
    picks = PICKS[key]
    anims = {k: load(*v) for k, v in picks.items()}
    walk = anims['walk']
    allf = [f for fr in anims.values() for f in fr]
    boxes = [bbox(f) for f in allf]
    ux0, uy0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    ux1, uy1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    wb = [bbox(f) for f in walk]
    cx = round(sum((b[0] + b[2]) / 2 for b in wb) / len(wb))      # 走路时身子的中线 = 锚点 x
    feet = max(b[3] for b in wb)                                    # 走路时的脚底 = 锚点 y
    half = max(cx - ux0, ux1 - cx) + 1
    cell = max(2 * half, uy1 - uy0 + 2)
    cell = (cell + 3) // 4 * 4
    top = uy0 - 1                                                   # 最高的那帧顶上留 1 格；cell ≥ 总高 + 2，底下也装得下
    left = cx - cell // 2
    base = feet - top
    out = []
    report = []
    for k, frames in anims.items():
        sid = eid if k == 'walk' else (f'{eid}_death' if k == 1 else f'{eid}_death{k}')
        strip = Image.new('RGBA', (cell * len(frames), cell), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            c = f.crop((left, top, left + cell, top + cell))
            assert (np.asarray(c)[..., 3] > 0).sum() == (np.asarray(f)[..., 3] > 0).sum(), f'{sid} 第 {i} 帧被格子切到了'
            strip.paste(c, (i * cell, 0), c)
            r, _ = Q.check(c)
            bad = {n: r[n] for n in ('small_holes', 'strays', 'parts') if r[n]}
            if bad:
                report.append((sid, i, bad))
        hs = [bbox(f)[3] - bbox(f)[1] for f in frames]
        if k == 'walk':
            e = {'id': sid, 'type': 'spritesheet', 'path': f'art/enemies/px/{sid.replace("enemy_", "")}.png', 'frameWidth': cell,
                 'frameHeight': cell, 'frames': len(frames), 'fps': fps, 'displayHeight': cell * SCALE,
                 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
                 'note': f'{label}：走路，按骑士的俯角重画（2026-11-29，机位草图 → 出图 → 直接出动作），3/4 朝右前，{len(frames)} 帧，'
                         f'身体 {min(hs)}–{max(hs)} 像素高；往左时代码翻转'}
        else:
            land = land_of(frames)
            e = {'id': sid, 'type': 'spritesheet', 'path': f'art/enemies/px/{sid.replace("enemy_", "")}.png', 'frameWidth': cell,
                 'frameHeight': cell, 'frames': len(frames), 'fps': 14, 'hold': [2] + [1] * (len(frames) - 2) + [2], 'loop': False,
                 'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)], 'pixelArt': True, 'status': 'sample',
                 'note': f'{eid} 的第 {k} 种死法：{DEATH_DESC[k]}（按骑士俯角重画；最后一帧是尸体）。{len(frames)} 帧，'
                         f'高 {hs[0]}→{hs[-1]}（走路最高 {max(bbox(f)[3] - bbox(f)[1] for f in walk)}），第 {land} 帧砸地。'
                         f'帧大小、锚点和走路图一样。',
                 'land': land}
        out.append((e, strip))
    print(key, '格子', cell, '锚点', (0.5, round(base / cell, 4)), '段数', len(out), '坏帧', report or '无')
    if not dry:
        ART.mkdir(parents=True, exist_ok=True)
        for e, strip in out:
            strip.save(X.ROOT / 'public' / 'assets' / e['path'], optimize=True)
        X.upsert([e for e, _ in out])
    return out, report


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'goblins':
        for k in GOBLINS:
            if k in PICKS:
                export(k, dry='--dry' in a)
    else:
        raise SystemExit(__doc__)

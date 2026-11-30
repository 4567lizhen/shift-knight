"""骑士的滑行循环重出（2026-11-30，Jacky：「你滑行的话脚就不要乱动了……人物的头发没有任何被风吹过的那种感觉……重新出一套。」）

skeleton-v3 只动骨架：头发不在骨架里飘不起来，站姿也改不了。这里改用视频模型 /animate-pixminimax，分两步：
  1. lean：从 PixelLab 骑士角色（knight_mask）的站姿图出「迎风略前倾地滑，两脚钉住不动，头发被风往后吹」，取最后一帧当基准姿势；
  2. loop：第一帧 = 最后一帧 = 基准，只写「头发在风里飘、挂带轻轻甩，腿脚身子都不动」，出一段首尾接得上的循环。
站姿图是 48×48，先补到 64×64（脚底位置不变；朝向的身后多留空，给往后飘的头发）。64×64 8 帧每步约 1 次。

    python tools/art/px_knight_glide.py lean <朝向,朝向…> [种子]            # 第一步，→ raw/…/knight_char/glide/<朝向>/lean_<种子>/NN.png
    python tools/art/px_knight_glide.py loop <朝向,朝向…> [种子] [lean种子] [去闪]  # 第二步，→ …/<朝向>/loop_<种子>[_d去闪]/NN.png
    python tools/art/px_knight_glide.py measure <朝向,朝向…> [loop 文件夹名]       # 量脚、头发、身上的细节抖动（不花次数）
    python tools/art/px_knight_glide.py export                                  # 按 PICK 写成游戏用的 knight_px_stride_*（不花次数）

朝向写法同 PixelLab：east、south-east、north……
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

ROOT = P.ROOT
ROT = ROOT / 'raw' / 'art' / 'pixellab' / 'showroom' / 'knight_mask' / 'rotations'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_char' / 'glide'
N = 64
# 朝向的单位向量（屏幕：x 朝右、y 朝下）。身后留空 = 往朝向的反方向挪
FACE = {'east': (1, 0), 'west': (-1, 0), 'south': (0, 1), 'north': (0, -1),
        'south-east': (0.7, 0.7), 'south-west': (-0.7, 0.7), 'north-east': (0.7, -0.7), 'north-west': (-0.7, -0.7)}

SUBJECT = ('a small steampunk knight with a brass mechanical mask, short spiky white hair, brown leather armor, '
           'a steel shoulder pad, a boxy power backpack and heavy rusty iron boots')
LEAN = ('glides forward smoothly as if on ice: it keeps the same wide stance with the feet apart and the knees slightly bent, '
        'both feet stay planted on the ground and never step, lift or slide together, '
        'the legs do not move; the body tilts a little forward into a strong headwind and then holds that pose; '
        'the short white hair is blown straight back by the wind and streams out behind the head; '
        'the knight keeps facing the same direction the whole time and does not turn; no fire, smoke or exhaust appears')
LOOP = ('a strong headwind: the white hair streams back behind the head and flutters and ripples quickly, the hair tips whipping back and forth; '
        'the thin leather straps flap a little; the feet, the legs, the body and the mask stay completely still and do not move at all; '
        'the sheathed sword hangs still at the hip; the knight does not turn; no fire, smoke, exhaust, sparks or particles appear')


def pad(d):
    """站姿图补到 64×64：横向居中再往前挪 6 格（身后多空出来），上面多留空（头发往上、往后飘），脚底离下边 3 格。"""
    im = Image.open(ROT / f'{d}.png').convert('RGBA')
    fx, fy = FACE[d]
    x = (N - im.width) // 2 + round(fx * 6)
    y = N - im.height - 3
    c = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    c.alpha_composite(im, (x, y))
    return c


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def submit(d, body, note):
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    P.log_usage('/animate-pixminimax', body, r, note)
    return r['background_job_id']


def save(job, out, body=None):
    res = P.wait_job(job, quiet=True)
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or []
    if res.get('status') != 'completed' or not imgs:
        print('失败', out.relative_to(ROOT), json.dumps(lr, ensure_ascii=False)[:300])
        return 0
    out.mkdir(parents=True, exist_ok=True)
    if body:
        (out / 'request.json').write_text(json.dumps({k: v for k, v in body.items() if k not in ('first_frame', 'last_frame')},
                                                     ensure_ascii=False, indent=1), encoding='utf-8')
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(out / f'{i:02d}.png')
    return len(imgs)


def run(jobs):
    for out, job, body in jobs:
        print(out.relative_to(ROOT), save(job, out, body), '帧', flush=True)


def lean(dirs, seed='6101'):
    before = P.generations_left()
    jobs = []
    for d in dirs.split(','):
        body = {'first_frame': b64(pad(d)), 'description': LEAN, 'frame_count': 8, 'seed': int(seed), 'no_background': True,
                'subject_description': SUBJECT, 'initial_pose': 'standing upright, feet apart, fists at the sides',
                'view': 'low top-down', 'direction': d}
        jobs.append((OUT / d / f'lean_{seed}', submit(d, body, f'骑士滑行·迎风前倾 {d}'), body))
    run(jobs)
    print('余额', before, '→', P.generations_left())


def base_of(d, lean_seed):
    """第一步的最后一帧当基准姿势；lean_seed 写成「种子:帧号」就用那一帧（最后一帧有洞或者站姿变了的时候）"""
    seed, _, idx = str(lean_seed).partition(':')
    fr = sorted((OUT / d / f'lean_{seed}').glob('[0-9][0-9].png'))
    return Image.open(fr[int(idx) if idx else -1]).convert('RGBA')


def loop(dirs, seed='6201', lean_seed='6101', drift=''):
    """drift：颜色去闪（drift_threshold），0 = 每帧都往第一帧拉；不写 = 网站默认。输出夹叫 loop_<种子>[_d<值>]_l<第一步种子>（2026-11-30 中午以前出的没有 _l 后缀，见 glide/README.md）"""
    before = P.generations_left()
    jobs = []
    for d in dirs.split(','):
        b = base_of(d, lean_seed)
        body = {'first_frame': b64(b), 'last_frame': b64(b), 'description': LOOP, 'frame_count': 8, 'seed': int(seed),
                'no_background': True, 'subject_description': SUBJECT,
                'initial_pose': 'leaning slightly forward into the wind with both feet planted, hair blown back',
                'view': 'low top-down', 'direction': d}
        if drift != '':
            body['drift_threshold'] = float(drift)
        jobs.append((OUT / d / (f'loop_{seed}' + (f'_d{drift}' if drift != '' else '') + f'_l{str(lean_seed).replace(":", "f")}'), submit(d, body, f'骑士滑行·头发飘循环 {d}'), body))
    run(jobs)
    print('余额', before, '→', P.generations_left())


def frames(d, tag):
    """一段循环：第 0 帧是基准，最后一帧本来就是照基准画的，去掉（不然接缝处同一张停两拍）"""
    fr = [np.asarray(Image.open(f).convert('RGBA')) for f in sorted((OUT / d / tag).glob('[0-9][0-9].png'))]
    return fr[:-1] if tag.startswith('loop') else fr


def region_change(fs, rows):
    """相邻两帧在 rows 这几行里（按第 0 帧的人算）变了多少：不透明像素并集里颜色不一样的占比，取中位和最大"""
    out = []
    for i in range(len(fs)):
        a, b = fs[i][rows], fs[(i + 1) % len(fs)][rows]
        u = (a[..., 3] > 0) | (b[..., 3] > 0)
        out.append(float(((a != b).any(-1) & u).sum() / max(1, u.sum())))
    return round(float(np.median(out)) * 100), round(float(max(out)) * 100)


def measure(dirs, tag='loop_6201'):
    sys.path.insert(0, str(ROOT / 'tools'))
    from knight_motion_study import detail
    for d in dirs.split(','):
        fs = frames(d, tag)
        al = fs[0][..., 3] > 0
        ys = np.where(al.any(1))[0]
        top, bot = int(ys.min()), int(ys.max())
        feet = slice(bot - 9, bot + 1)
        hair = slice(max(0, top - 4), top + 14)
        body = slice(top + 14, bot - 9)
        bots = [int(np.where((f[..., 3] > 0).any(1))[0].max()) for f in fs]
        det = [detail(fs[i], fs[(i + 1) % len(fs)]) for i in range(len(fs))]
        print(d, json.dumps({'帧': len(fs), '高': bot - top + 1, '脚（下 10 行）变化% 中位/最大': region_change(fs, feet),
                             '头发（上 14 行）变化%': region_change(fs, hair), '身子变化%': region_change(fs, body),
                             '脚底跳': int(np.ptp(bots)), '细节抖动中位%': round(float(np.median(det)) * 100)}, ensure_ascii=False))


# ───────────────────────── 装进游戏 ─────────────────────────
# 每个朝向用哪一段循环（2026-11-30 挑的；为什么换种子见 raw/…/knight_char/glide/README.md）
PICK = {'east': 'loop_6206_d0_l6109f3', 'south-east': 'loop_6202_d0', 'north': 'loop_6202_d0', 'south': 'loop_6202_d0',
        'south-west': 'loop_6203_d0', 'west': 'loop_6202_d0', 'north-west': 'loop_6202_d0', 'north-east': 'loop_6205_d0'}
PX = ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'


def export():
    """八个朝向按脚底对齐摆进 68 格（脚底第 50 行、脚中心第 34 列，和其他骑士图同一个锚点），只挪位置不改像素，
    写成 knight_px_stride_<朝向>.png（游戏里的移动循环），清单条目写到 raw/…/knight_char/adopt_manifest_lines.json"""
    import px_knight_sets as KS
    lines = []
    for d, tag in PICK.items():
        u = d.replace('-', '_')
        fs = frames(d, tag)
        dx, dy = KS.place(fs)
        sheet = Image.new('RGBA', (KS.CELL * len(fs), KS.CELL), (0, 0, 0, 0))
        lost = 0
        for i, a in enumerate(fs):
            c, l = KS.to_cell(a, dx, dy)
            lost += l
            sheet.alpha_composite(Image.fromarray(c), (i * KS.CELL, 0))
        sheet.save(PX / f'knight_px_stride_{u}.png')
        print(d, tag, len(fs), '帧', '出格像素', lost)
        lines.append({'id': f'knight_px_stride_{u}', 'type': 'spritesheet', 'path': f'art/characters/px/knight_px_stride_{u}.png',
                      'frameWidth': KS.CELL, 'frameHeight': KS.CELL, 'frames': len(fs), 'displayHeight': 136, 'origin': [0.5, 0.75],
                      'pixelArt': True, 'status': 'sample', 'fps': 10, 'loop': True,
                      'note': f'骑士的移动循环（{d}，2026-11-30 重出：Jacky「滑行的话脚就不要乱动……头发没有任何被风吹过的感觉」）：'
                              '两脚钉住、略迎风前倾，只有头发被风吹着往后飘。所有档位、直行和转弯都用这一套，档位越高播得越快。'
                              f'PixelLab 视频模型（/animate-pixminimax）两步出，tools/art/px_knight_glide.py，原帧 raw/…/knight_char/glide/{d}/{tag}；'
                              '只按脚底对齐摆进 68 格，没改像素。'})
    (KS.BASE / 'adopt_manifest_lines.json').write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding='utf-8')
    print('清单条目', len(lines))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'lean': lean, 'loop': loop, 'measure': measure, 'export': export}[cmd](*args)

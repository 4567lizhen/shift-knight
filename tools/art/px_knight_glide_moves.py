"""骑士的转弯、死亡、开场起身照新滑行重出（2026-11-30，Jacky：「开场进入场地的动画、人物死亡的动画，包括急转慢转，
人物在地上擦地、手撑地转向的这种动画也要同步进来。它是我们这个人物手感很重要的一个来源。」）

都从新滑行的基准姿势（tools/art/px_knight_glide.py 的 PICK，每个朝向那段循环的第 0 帧）起步，用 PixelLab 视频模型 /animate-pixminimax，
所以人和新滑行是同一套画法，头发照样被风吹。画布补到 80×80（身子要倒、要压低）。

    python tools/art/px_knight_glide_moves.py bank  <朝向,…> <l|r> [种子]   # 缓转：往自己左 / 右手边压弯（第一步：倾过去）
    python tools/art/px_knight_glide_moves.py drift <朝向,…> <l|r> [种子] [low]  # 急转：压低、一只手撑地擦着地横滑（第一步）；low = 几乎贴地的大滑铲
    python tools/art/px_knight_glide_moves.py hold  <朝向> <动作文件夹> [种子]  # 第二步：停在第一步的最后一帧，只让头发飘（倾身 / 横滑时用）
    python tools/art/px_knight_glide_moves.py death <朝向,…> [种子]          # 倒地
    python tools/art/px_knight_glide_moves.py intro [种子]                   # 开场（朝北）：先出「趴下去」，再从趴着插值到滑行基准 = 站起来
    python tools/art/px_knight_glide_moves.py scan <朝向> <文件夹>          # 每帧有没有模型自己加的火、爆炸（不花次数）
    python tools/art/px_knight_glide_moves.py export                       # 按 TURN / DEATH / INTRO 写进游戏用的精灵表（不花次数）
输出 raw/…/knight_char/moves/<朝向>/<动作>_<种子>/NN.png，每个夹子里有 request.json。
"""
import math
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_knight_glide as G  # noqa: E402

OUT = G.ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'knight_char' / 'moves'
N = 80
# 2026-11-30 第一、二轮小样：说明里写「没有火、爆炸、烟……」反而几乎段段冒火、爆炸（提到的词模型就画），主体里写了背包也会让背包喷火。
# 现在只用正面的写法：一直朝哪边、画面里只有骑士在动；主体说明不提背包
SUBJECT = ('a small steampunk knight with a brass mechanical mask, short spiky white hair, brown leather armor, '
           'a steel shoulder pad and heavy rusty iron boots')


def stay(d):
    """「一直朝画面哪边、只有骑士在动」"""
    fx, fy = G.FACE[d]
    a = math.degrees(math.atan2(fy, fx)) % 360
    names = ['right', 'bottom-right', 'bottom', 'bottom-left', 'left', 'top-left', 'top', 'top-right']
    face = 'toward the camera' if d == 'south' else 'away from the camera' if d == 'north' else f'toward the {names[int((a + 22.5) // 45) % 8]} of the image'
    back = ' It is seen from behind and its masked face stays hidden from the camera the whole time.' if d.startswith('north') else ''
    return f'The knight keeps facing {face} the whole time.{back} Only the knight moves; nothing else appears in the image.'


def base(d):
    """新滑行这个朝向的基准姿势（循环第 0 帧，64×64），补到 80×80，脚底位置往下挪同样多"""
    im = Image.open(sorted((G.OUT / d / G.PICK[d]).glob('[0-9][0-9].png'))[0]).convert('RGBA')
    c = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    c.alpha_composite(im, ((N - im.width) // 2, (N - im.height) // 2 + 4))
    return c


def side_words(d, s):
    """骑士自己的左 / 右手边在画面上是哪个方向（屏幕 y 朝下：左 = 朝向逆时针转 90°）"""
    fx, fy = G.FACE[d]
    vx, vy = (fy, -fx) if s == 'l' else (-fy, fx)
    a = math.degrees(math.atan2(vy, vx)) % 360
    names = ['right', 'bottom-right', 'bottom', 'bottom-left', 'left', 'top-left', 'top', 'top-right']
    where = names[int((a + 22.5) // 45) % 8]
    return ('left' if s == 'l' else 'right'), f'toward the {where} of the image'


def go(d, tag, body, note):
    out = OUT / d / tag
    job = G.submit(d, body, note)
    print(out.relative_to(G.ROOT), G.save(job, out, body), '帧', flush=True)


def common(d, first, desc, frames, seed, last=None, pose=None):
    body = {'first_frame': G.b64(first), 'description': desc, 'frame_count': frames, 'seed': int(seed), 'no_background': True,
            'drift_threshold': 0.0, 'subject_description': SUBJECT, 'view': 'low top-down', 'direction': d}
    if last is not None:
        body['last_frame'] = G.b64(last)
    if pose:
        body['initial_pose'] = pose
    return body


GLIDE_POSE = 'gliding forward with both feet planted in a wide stance, leaning slightly into the wind, the white hair blown back'


def bank(dirs, s, seed='7101'):
    before = P.generations_left()
    for d in dirs.split(','):
        side, where = side_words(d, s)
        other = 'right' if side == 'left' else 'left'
        desc = (f'while gliding fast, the knight carves a gentle curve toward its own {side} side: it bends its knees a little more and '
                f'tilts its whole upper body sideways toward its {side} ({where}), and swings its {other} arm out for balance; '
                f'the feet stay planted on the ground; the white hair streams back in the wind; then it holds that tilted pose. ' + stay(d))
        go(d, f'bank_{s}_{seed}', common(d, base(d), desc, 8, seed, pose=GLIDE_POSE), f'骑士缓转 {s} {d}')
    print('余额', before, '→', P.generations_left())


def drift(dirs, s, seed='7201', low=''):
    """low 写了就用「几乎贴地的大滑铲」那版说明（2026-11-30 第三轮：原来那版只是弓身蹲低，比旧图的贴地擦地高一截）"""
    before = P.generations_left()
    for d in dirs.split(','):
        side, where = side_words(d, s)
        other = 'right' if side == 'left' else 'left'
        if low:
            desc = (f'the knight throws itself into a hard power-slide toward its own {side} side ({where}): it drops so low that its body '
                    f'is almost flat to the floor, sliding sideways on one knee with its {side} hand pressed flat on the ground and dragging '
                    f'along it, the {other} arm swept back for balance; the white hair whips back in the wind; then it holds that very low '
                    f'sliding pose. ' + stay(d))
        else:
            desc = (f'the knight whips into a hard skidding turn toward its own {side} side: it drops into a deep low crouch, leans hard '
                    f'toward its {side} ({where}) and plants its {side} hand flat on the ground on that side, dragging the hand along the floor '
                    f'while the feet skid; the white hair whips back in the wind; then it holds that low skidding pose with the {side} hand on the ground. ' + stay(d))
        go(d, f'drift_{s}_{seed}' + ('_low' if low else ''), common(d, base(d), desc, 8, seed, pose=GLIDE_POSE), f'骑士急转 {s} {d}')
    print('余额', before, '→', P.generations_left())


HOLD = {
    'bank': 'holds the leaning pose: the body stays tilted and still, only the white hair streams back and flutters quickly in the strong wind; '
            'the feet, legs, body and mask do not move; ',
    # 2026-11-30：原来写「手在地上擦」，8 段停住循环里模型自己加了擦地灰、土块（质检的散点、断块）。改成手按住不动；擦地的火星、划痕是代码画的
    'drift': 'holds the very low sliding pose with one hand pressed flat on the ground: the body shudders very slightly, '
             'the white hair flutters wildly in the strong wind; the hands and feet stay exactly where they are; ',
}


def hold(d, src, seed='7301'):
    """第二步：第一帧 = 最后一帧 = 第一步的最后一帧，出首尾接得上的循环"""
    fr = sorted((OUT / d / src).glob('[0-9][0-9].png'))
    b = Image.open(fr[-1]).convert('RGBA')
    kind = src.split('_')[0]
    before = P.generations_left()
    go(d, f'{src}_hold_{seed}', common(d, b, HOLD[kind] + stay(d), 8, seed, last=b), f'骑士{kind}停住飘发 {d}')
    print('余额', before, '→', P.generations_left())


def death(dirs, seed='7401'):
    before = P.generations_left()
    for d in dirs.split(','):
        desc = ('the knight is hit: it jolts and staggers forward, its knees buckle, it falls forward onto its hands and knees, '
                'then collapses face down onto the ground and lies still and limp, arms spread; the white hair falls loose. ' + stay(d))
        go(d, f'death_{seed}', common(d, base(d), desc, 16, seed, pose=GLIDE_POSE), f'骑士倒地 {d}')
    print('余额', before, '→', P.generations_left())


def intro(seed='7501', lie=''):
    """开场朝北。第一步从滑行基准出「慢慢趴到地上」，取最后一帧 = 趴着；第二步从趴着插值回滑行基准 = 站起来、迎风起势。
    lie 写了（第一步的种子）就跳过第一步，直接用那一次的最后一帧"""
    d = 'north'
    before = P.generations_left()
    b = base(d)
    if not lie:
        desc = ('the knight slowly sinks down, kneels, and lies flat face down on the ground with the arms forward, then stays still. ' + stay(d))
        go(d, f'lie_{seed}', common(d, b, desc, 8, seed, pose=GLIDE_POSE), '骑士开场·趴下（倒放前的）')
        lie = seed
    prone = Image.open(sorted((OUT / d / f'lie_{lie}').glob('[0-9][0-9].png'))[-1]).convert('RGBA')
    desc = ('the knight lying face down on the ground pushes itself up with both arms, pulls its knees under, rises onto one knee, '
            'stands up into a wide low stance and leans forward ready to glide, the white hair is caught by the wind and blown back. ' + stay(d))
    go(d, f'standup_{seed}_l{lie}', common(d, prone, desc, 16, seed, last=b, pose='lying flat face down on the ground'), '骑士开场·站起来')
    print('余额', before, '→', P.generations_left())


def scan(d, tag):
    """每帧里「基准姿势上没有的亮色」有几格：火、爆炸、火星（模型自己加的特效）。基准里每种颜色 ±40 以内都算有。不花次数"""
    import numpy as np
    ref = np.asarray(base(d))
    pal = np.unique(ref[ref[..., 3] > 0][:, :3].astype(int), axis=0)
    out = []
    for f in sorted((OUT / d / tag).glob('[0-9][0-9].png')):
        a = np.asarray(Image.open(f).convert('RGBA')).astype(int)
        px = a[a[..., 3] > 0][:, :3]
        bright = px[px.max(1) > 170]
        if not len(bright):
            out.append(0)
            continue
        dist = np.abs(bright[:, None, :] - pal[None, :, :]).max(-1).min(1)
        out.append(int((dist > 40).sum()))
    print(d, tag, '每帧外来亮色', out)
    return out


# ───────────────────────── 装进游戏 ─────────────────────────
# 每个朝向用哪一段（2026-11-30 挑的）。'mirror:<朝向>' = 用那个朝向反方向的同一种动作左右翻过来
# （北面往左三次都整个人转 90°，北面往右只转一点：翻过来用）
D8 = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east']
TURN = {
    'bank_l': {**{d: 'bank_l_7102' for d in D8}, 'north': 'mirror:north', 'north-east': 'bank_l_7106'},
    'bank_r': {**{d: 'bank_r_7104' for d in D8}, 'south': 'bank_r_7105', 'south-west': 'bank_r_7105'},
    'drift_l': {**{d: 'drift_l_7205_low' for d in D8}, 'north-east': 'drift_l_7208_low'},
    'drift_r': {d: 'drift_r_7205_low' for d in D8},
}
OTHER = {'bank_l': 'bank_r', 'bank_r': 'bank_l', 'drift_l': 'drift_r', 'drift_r': 'drift_l'}
HOLD_SEED = '7301'
# 起势用第一步的哪几帧（默认 1、3、5、7）。东北往左：人在画面里滑出去 20 多格，前两帧落在画框右下角、脚被裁，用后半段
INTRO_IDX = {('drift_l', 'north-east'): (4, 5, 6, 7)}
# 停住循环换了种子的（7301 那次有擦地灰、土块）
HOLD_REDO = {('drift_l', 'north-east'): '7302', ('drift_l', 'north-west'): '7302', ('drift_l', 'south'): '7302', ('drift_l', 'south-west'): '7302',
             ('drift_r', 'south-east'): '7302', ('drift_r', 'south'): '7302', ('drift_r', 'north-west'): '7302', ('drift_r', 'north-east'): '7302',
             ('drift_r', 'east'): '7302'}
DEATH = {d: 'death_7404' for d in D8}
DEATH_FRAMES = 13          # 倒下去再停一会儿就够了，后面都是一样的
INTRO = ('north', 'standup_7503_l7503')
FPS = {'bank': 14, 'drift': 12, 'death': 12, 'standup': 14}
DCELL = (80, 40, 57)      # 急转的画框：边长、脚中心列、脚底行（和死亡一样）
PX = G.ROOT / 'public' / 'assets' / 'art' / 'characters' / 'px'
CN = {'bank_l': '缓转往自己左手边压弯', 'bank_r': '缓转往自己右手边压弯', 'drift_l': '急转往自己左手边贴地滑铲、手撑地擦地',
      'drift_r': '急转往自己右手边贴地滑铲、手撑地擦地'}
WHY = '2026-11-30 照新滑行重出（Jacky：「开场、死亡、急转慢转……也要同步进来，它是人物手感很重要的一个来源」）'


def frames_in(d, tag):
    import numpy as np
    return [np.asarray(Image.open(f).convert('RGBA')) for f in sorted((OUT / d / tag).glob('[0-9][0-9].png'))]


def anchor(d, foot_row, foot_x):
    """这个朝向新滑行的基准姿势在 80 画布里的脚底，挪到格子的 (foot_x, foot_row)。同一个朝向所有动作挪一样多：
    动作里脚往哪边挪就真的看得出挪了，起势第一帧和滑行接得上"""
    import numpy as np
    import px_knight_sets as KS
    bot, cx = KS.feet(np.asarray(base(d)))
    return int(round(foot_x - cx)), foot_row - bot


def place_all(frs, dx, dy, cell):
    import numpy as np
    out, lost = [], 0
    for a in frs:
        c = np.zeros((cell, cell, 4), np.uint8)
        ys, xs = np.where(a[..., 3] > 0)
        for y, x in zip(ys, xs):
            y2, x2 = y + dy, x + dx
            if 0 <= y2 < cell and 0 <= x2 < cell:
                c[y2, x2] = a[y, x]
            else:
                lost += 1
        out.append(c)
    return out, lost


def sheet(cells, path):
    s = Image.new('RGBA', (cells[0].shape[1] * len(cells), cells[0].shape[0]), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        s.alpha_composite(Image.fromarray(c), (i * c.shape[1], 0))
    s.save(path)


def entry(i, frames, cell, fps, loop, origin, note, loop_from=None):
    e = {'id': i, 'type': 'spritesheet', 'path': f'art/characters/px/{i}.png', 'frameWidth': cell, 'frameHeight': cell, 'frames': frames,
         'displayHeight': cell * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample', 'fps': fps, 'loop': loop}
    if loop_from is not None:
        e['loopFrom'] = loop_from
    e['note'] = note
    return e


def export():
    """转弯（缓转 / 急转 × 左右）、死亡八个朝向，开场（朝北）。写进原来的编号，清单条目写到 raw/…/knight_char/adopt_manifest_lines.json"""
    import json
    import numpy as np
    import px_knight_sets as KS
    lines, report, cells_of = [], [], {}
    for kind, per in TURN.items():
        for d in D8:
            src = per[d]
            if src.startswith('mirror:'):
                continue
            step = frames_in(d, src)
            hold = frames_in(d, f'{src}_hold_{HOLD_REDO.get((kind, d), HOLD_SEED)}')
            frs = [step[k] for k in INTRO_IDX.get((kind, d), (1, 3, 5, 7))] + hold[:-1]   # 起势 4 帧（第一步的第 8 帧就是停住循环的第 0 帧）+ 停住飘发 8 帧
            if kind.startswith('bank'):
                # 缓转：按新滑行的脚底摆，起势第一帧和滑行接得上
                dx, dy = anchor(d, 50, 34)
            else:
                # 急转：人在画面里滑出去一大截（2026-11-30 按滑行脚底摆，东北往左有近 3000 格出了 68 格）。
                # 改用 80 格。低姿势下最下面几行是撑地的手和伸出去的腿，按「脚」的中心摆会偏到一边：
                # 横向按停住那 8 帧外框中心的中位、底边按它们最低一行的中位摆
                boxes = [(np.where(a[..., 3] > 0)[1], np.where(a[..., 3] > 0)[0]) for a in hold[:-1]]
                dx = int(round(DCELL[1] - np.median([(xs.min() + xs.max()) / 2 for xs, _ in boxes])))
                dy = int(DCELL[2] - np.median([ys.max() for _, ys in boxes]))
            cells, lost = place_all(frs, dx, dy, 68 if kind.startswith('bank') else DCELL[0])
            cells_of[(kind, d)] = cells
            report.append((kind, d, src, '出格像素', lost))
    for kind, per in TURN.items():
        for d in D8:
            src = per[d]
            if src.startswith('mirror:'):
                srcd = src.split(':')[1]
                cells_of[(kind, d)] = [np.ascontiguousarray(c[:, ::-1]) for c in cells_of[(OTHER[kind], srcd)]]
                report.append((kind, d, f'{OTHER[kind]} {srcd} 左右翻', '出格像素', 0))
            u = d.replace('-', '_')
            i = f'knight_px_{kind}_{u}'
            cells = cells_of[(kind, d)]
            sheet(cells, PX / f'{i}.png')
            cell = cells[0].shape[0]
            lines.append(entry(i, len(cells), cell, FPS[kind.split('_')[0]], True, [0.5, 0.75] if cell == 68 else [0.5, DCELL[2] / DCELL[0]],
                               f'骑士{CN[kind]}（{d}）：前 4 帧起势只播一遍，之后 8 帧停在这个姿势、头发被风吹着飘（loopFrom 4）。{WHY}；'
                               f'PixelLab 视频模型从新滑行的基准姿势出，tools/art/px_knight_glide_moves.py，原帧 raw/…/knight_char/moves/{d}/{src}'
                               + ('（北面往左：北面往右那段左右翻过来）' if src.startswith('mirror:') else '')
                               + ('；按新滑行的脚底摆进 68 格，没改像素。' if cell == 68 else '；画框 80（滑铲滑出去远），按停住那个姿势的外框居中、底边在第 57 行，没改像素。'), 4))
    for d in D8:
        dx, dy = anchor(d, 57, 40)
        cells, lost = place_all(frames_in(d, DEATH[d])[:DEATH_FRAMES], dx, dy, 80)
        report.append(('death', d, DEATH[d], '出格像素', lost))
        i = f'knight_px_death_{d.replace("-", "_")}'
        sheet(cells, PX / f'{i}.png')
        lines.append(entry(i, len(cells), 80, FPS['death'], False, [0.5, 0.7125],
                           f'骑士倒地（{d}）：被打中一晃 → 跪倒双手撑地 → 脸朝下扑倒不动，一次性，最后一帧停住。{WHY}；'
                           f'原帧 raw/…/knight_char/moves/{d}/{DEATH[d]}；按新滑行的脚底摆进 80 格（落地点第 57 行），没改像素。'))
    d, tag = INTRO
    dx, dy = anchor(d, 50, 34)
    cells, lost = place_all(frames_in(d, tag), dx, dy, 68)
    report.append(('standup', d, tag, '出格像素', lost))
    sheet(cells, PX / 'knight_px_standup.png')
    lines.append(entry('knight_px_standup', len(cells), 68, FPS['standup'], False, [0.5, 0.75],
                       f'开场起身（朝北）：蜷在地上 → 撑起 → 跪起 → 站起来迎风，一次性；最后一帧就是朝北新滑行的基准姿势，接得上滑行。{WHY}；'
                       f'原帧 raw/…/knight_char/moves/north/{tag}（先出「趴下去」lie_7503，再从趴着插值回滑行基准）；按新滑行的脚底摆进 68 格，没改像素。'))
    for r in report:
        print(*r)
    (KS.BASE / 'adopt_manifest_lines.json').write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding='utf-8')
    print('清单条目', len(lines))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'bank': bank, 'drift': drift, 'hold': hold, 'death': death, 'intro': intro, 'scan': scan, 'export': export}[cmd](*args)

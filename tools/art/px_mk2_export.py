"""MK II 像素图导出：raw/art/pixellab/production/mk2/ → public/assets/art/bosses/mk2/，登记 manifest。

    python tools/art/px_mk2_export.py [walker|cockpit|core ...]     导出（同一个形态的几段放进同一帧大小、同一锚点）+ 发光层
    python tools/art/px_mk2_export.py plates                         阶段二的 4 片护甲叠图（先导出 cockpit）：每段动作每片一条，
                                                                       mk2_cockpit[_动作]_plate1..4，和球体那条同格子、同锚点、同帧数

编号：mk2_<形态>（循环的那段：walker 走路、cockpit 爬、core 待机）、mk2_<形态>_<动作>，发光层再加 _glow。
锁敌人色板 + 铁水橙；循环动作扔掉第 0 帧（v3 的起始姿势）；整段过质检才发布（开火、爆、跪下放过故意的断块，只拦小洞和散点）。
只读本地文件，不联网。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab_sheet as S  # noqa: E402
import px_export_showroom as X  # noqa: E402
import px_forge_enemies_export as FX  # noqa: E402  （借它的 forge_molten 色板和质检函数）
import px_mk2 as M  # noqa: E402
import px_palette as PAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = M.OUT
OUTDIR = X.ART / 'bosses' / 'mk2'
SCALE = X.SCALE
# 形态：(循环那段, fps, [(动作, fps, 循环)])
FORMS = {
    # 踩踏 10 帧 / 秒：第 8 帧（脚落地）正好在抬脚预警 0.8 秒那一刻
    'walker': ('walk', 8, [('stomp', 10, False), ('sweep', 12, False), ('missile', 12, False), ('gun', 14, True), ('kneel', 10, False)]),
    'cockpit': ('crawl', 14, [('dash', 18, True), ('fire', 12, False)]),
    # 内核待机只有 4 帧（来回放），放慢当呼吸
    'core': ('idle', 6, [('fire', 12, False), ('death', 10, False)]),
}
LOOSE = ('stomp', 'sweep', 'missile', 'gun', 'fire', 'kneel', 'death')  # 同 px_mk2.LOOSE：故意飞出去的放过断块（踩踏：肩炮的火焰会断开）
# 2026-11-29（美术会话接手，去警示条那版步行机）：走路也放过断块。步行机走路时肩炮口一直有一团火，7 帧里有 3 帧（原始帧第 1、4、5 帧）
# 火星和炮口分开了，算「故意飞出去的碎片」（小洞、散点照查）；补帧一次约 4 次生成、补了几轮都没补上，没再花。Jacky 看过后点头：「不用，这样可以」
LOOSE += ('walk',)
GLOW = ['#7cff4f', '#f08a2a', '#ffd27a']
# 只用一段里的某几帧（挑 PixelLab 画好的帧，不改像素）：(文件夹 或 None = 选中的那份, 帧序号)
# 内核待机：五个种子（两版提示词）都是几帧后毒绿变橙 / 变黑，只有开头三帧一直是绿的；9402 的 0-1-2 笼子和小脚有轻微晃动，来回放当呼吸
# 内核开火：充能 → 闪白 → 回绿以后还有三帧发黑，接回待机会一闪；只用到回绿那帧
USE = {
    ('core', 'idle'): ('core/redo/idle_9402', [0, 1, 2, 1]),
    ('core', 'fire'): (None, [0, 1, 2, 3, 4, 5]),
    # 去警示条那版步行机（2026-11-29）：个别帧锁色板后有散点 / 小洞，补帧补不上。不改像素，坏帧不用、前一帧多停一拍（帧数不变，时间点不变）：
    # 踩踏第 3 帧 → 第 2 帧停两拍（9 帧不变，第 8 帧落地还在 0.8 秒那一刻）；导弹第 4、7 帧 → 第 3、6 帧各停两拍
    ('walker', 'stomp'): (None, [0, 1, 2, 2, 4, 5, 6, 7, 8]),
    ('walker', 'missile'): (None, [0, 1, 2, 3, 3, 5, 6, 6, 8]),
    # 机枪是循环：不要起始姿势（第 0 帧）和坏的第 7 帧，用第 1–6 帧（原来 8 帧，现在 6 帧）
    ('walker', 'gun'): (None, [1, 2, 3, 4, 5, 6]),
}


def frames_of(key, kind, loop):
    c = json.loads(M.CHOSEN.read_text(encoding='utf-8')).get(f'{key}:{kind}:{M.DIRECTION}') if M.CHOSEN.exists() else None
    use = USE.get((key, kind))
    if use and use[0]:
        c = {'folder': use[0]}
    if c:
        d = SRC / c['folder'] / M.DIRECTION
        fr = [Image.open(f).convert('RGBA') for f in sorted(d.glob('*.png'))]
    else:
        p = SRC / key / 'character.json'
        if not p.exists():
            return None
        info = json.loads(p.read_text(encoding='utf-8'))
        hits = [a for a in info['animations'] if (a.get('display_name') or '') == f'{kind} {M.DIRECTION}']
        if not hits:
            return None
        fr = S.anim_frames(SRC / key, hits[-1]['folder'].split('/', 1)[1])[M.DIRECTION]
    if use:
        fr = [fr[i] for i in use[1]]
    else:
        fr = fr[1:] if loop else fr
    # 亮的外轮廓外面补一格纯黑（同无人机：不填洞，补的格子会封出洞就不补）；所有东西都要黑边
    return [PAL.snap(FX.outline_light_edges(f), 'forge_molten') for f in fr]


def ok(kind, fr):
    test = FX.debris_ok if kind in LOOSE else FX.strict_ok
    return all(test(f) for f in fr)


def export(key):
    loop_kind, loop_fps, acts = FORMS[key]
    items = [(f'mk2_{key}', loop_kind, loop_fps, True)] + [(f'mk2_{key}_{k}', k, fps, lp) for k, fps, lp in acts]
    frames, info, skipped = {}, {}, []
    for eid, kind, fps, loop in items:
        fr = frames_of(key, kind, loop)
        if fr is None:
            continue
        if not ok(kind, fr):
            skipped.append(kind)
            continue
        frames[eid], info[eid] = fr, (kind, fps, loop)
    if skipped:
        print('  没整段过质检、不发布：', key, skipped)
    if f'mk2_{key}' not in frames:
        print('  ', key, '循环那段还没有（或没过质检），整套先不发布')
        return []
    strips, cell, base = X.strip_from(frames, list(frames), 'forge_molten')
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = []
    for eid, fr in frames.items():
        kind, fps, loop = info[eid]
        strips[eid].save(OUTDIR / f'{eid}.png', optimize=True)
        e = {'id': eid, 'type': 'spritesheet', 'path': f'art/bosses/mk2/{eid}.png', 'frameWidth': cell, 'frameHeight': cell,
             'frames': len(fr), 'fps': fps, 'displayHeight': cell * SCALE, 'origin': [0.5, round(base / cell, 4)],
             'pixelArt': True, 'status': 'sample', 'note': f'第二关 BOSS MK II {key}：{kind}，朝右下（3/4 正面），{len(fr)} 帧；往左时代码翻转'}
        if not loop:
            e['loop'] = False
        out.append(e)
        # 发光层：毒绿炉心、铁水橙
        im = np.asarray(strips[eid].convert('RGBA'))
        g = np.zeros_like(im)
        n = 0
        for h in GLOW:
            m = (im[..., :3] == np.array(PAL.rgb(h), np.uint8)).all(-1) & (im[..., 3] > 0)
            g[m] = im[m]
            n += int(m.sum())
        if n:
            Image.fromarray(g, 'RGBA').save(OUTDIR / f'{eid}_glow.png')
            ge = {k: v for k, v in e.items() if k not in ('note', 'status')}
            ge.update({'id': eid + '_glow', 'path': f'art/bosses/mk2/{eid}_glow.png', 'status': 'sample', 'note': f'{eid} 的发光件（毒绿炉心 / 铁水），叠在本体上、不受压暗'})
            out.append(ge)
    X.upsert(out)
    print(key, [(e['id'], e['frames'], e['frameWidth']) for e in out if not e['id'].endswith('_glow')])
    return out


# ———————————————————————————— 护甲叠图（2026-11-28 Jacky：「叠图」） ————————————————————————————
# 球体角色上用 create-character-state 改出「加 4 片铆钉黄铜护甲」那一版（种子 9601；9602 几乎没加），
# 和不带护甲的底图逐格比：变化大（RGB 差的和 > PLATE_DIFF）的格子连成块、补满块里的洞，最大的几块就是护甲（带它们自己的深色描边）。
# 顶盖和右边那条弧形护甲在顶盖右上角连着：顶盖上半截（顶往下 4~10 行）的最右边那条竖线往右算右边那片。
# 每段动作每一帧，在帧里找护甲底下那块球壳挪到了哪（逐个位置比颜色），护甲就贴在那；所以球体爬动、前倾、开舱时护甲跟着走。
PLATES_SEED = '9601'
PLATE_DIFF = 120
PLATE_MIN = 25          # 比这小的变化块是重画带来的杂点，不算
PLATE_NAMES = ['top', 'left', 'front', 'right']   # 顶盖、左侧、前下、右侧弧带；编号 plate1..4 按这个顺序（画的顺序也是这个）
CLIPS = ['mk2_cockpit', 'mk2_cockpit_dash', 'mk2_cockpit_fire']


def _plate_masks(base, pl):
    from collections import deque
    h, w = base.shape[:2]
    op = pl[..., 3] > 0
    d = np.abs(pl.astype(int) - base.astype(int))[..., :3].sum(-1)
    n8 = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    n4 = [(1, 0), (-1, 0), (0, 1), (0, -1)]

    def comps(m, nb):
        lab = np.zeros(m.shape, int)
        sizes = []
        for y0, x0 in zip(*np.nonzero(m)):
            if lab[y0, x0]:
                continue
            sizes.append(0)
            lab[y0, x0] = len(sizes)
            q = deque([(y0, x0)])
            while q:
                y, x = q.popleft()
                sizes[-1] += 1
                for dy, dx in nb:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = len(sizes)
                        q.append((ny, nx))
        return lab, sizes

    def shift(m, dy, dx):
        o = np.zeros_like(m)
        o[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
        return o

    def dil(m):
        o = m.copy()
        for dy, dx in n8:
            o |= shift(m, dy, dx)
        return o

    def ero(m):
        o = m.copy()
        for dy, dx in n8:
            o &= shift(m, dy, dx)
        return o

    def fill(m):
        out = np.zeros_like(m)
        q = deque()
        for y in range(h):
            for x in range(w):
                if (y in (0, h - 1) or x in (0, w - 1)) and not m[y, x]:
                    out[y, x] = True
                    q.append((y, x))
        while q:
            y, x = q.popleft()
            for dy, dx in n4:
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and not m[ny, nx] and not out[ny, nx]:
                    out[ny, nx] = True
                    q.append((ny, nx))
        return ~out

    lab, sizes = comps((d > PLATE_DIFF) & op, n8)
    big = np.isin(lab, [i + 1 for i, sz in enumerate(sizes) if sz >= PLATE_MIN])
    m = fill(ero(dil(big))) & op
    lab, sizes = comps(m, n4)
    parts = [lab == i + 1 for i in sorted(range(len(sizes)), key=lambda i: -sizes[i]) if sizes[i] >= 60]

    def ctr(p):
        ys, xs = np.nonzero(p)
        return xs.mean(), ys.mean()

    top = min(range(len(parts)), key=lambda k: ctr(parts[k])[1])
    ys, xs = np.nonzero(parts[top])
    cap_r = xs[(ys >= ys.min() + 4) & (ys <= ys.min() + 10)].max()
    xx = np.mgrid[0:h, 0:w][1]
    right = parts[top] & (xx > cap_r)
    cap = parts[top] & ~right
    others = [p for k, p in enumerate(parts) if k != top]
    if len(others) != 2:
        raise SystemExit('护甲分块不对：顶盖以外有 %d 块（要 2 块：左侧、前下）' % len(others))
    left, front = sorted(others, key=lambda p: ctr(p)[0])
    return [cap, left, front, right]


def _track(ref, frame, region, guess=None, r=None):
    """ref（底图，112 格）里 region 那块，在 frame（格子）里挪到哪最像：返回左上角 (x, y) 和差多少"""
    rh, rw = ref.shape[:2]
    fh, fw = frame.shape[:2]
    ys, xs = np.nonzero(region)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rr = ref[y0:y1, x0:x1].astype(int)
    rm = region[y0:y1, x0:x1]
    if guess is None:
        cand = [(ox, oy) for oy in range(0, fh - rh + 1) for ox in range(0, fw - rw + 1)]
    else:
        rx, up, down = r  # 左右各找几格、往上找几格、往下找几格
        cand = [(guess[0] + dx, guess[1] + dy) for dy in range(-up, down + 1) for dx in range(-rx, rx + 1)
                if 0 <= guess[0] + dx <= fw - rw and 0 <= guess[1] + dy <= fh - rh]
    best = None
    for ox, oy in cand:
        ff = frame[oy + y0:oy + y1, ox + x0:ox + x1].astype(int)
        cost = np.abs(ff[..., :3] - rr[..., :3]).sum(-1)
        cost = np.where(ff[..., 3] > 0, cost, 765)
        c = cost[rm].mean()
        if best is None or c < best[0]:
            best = (c, ox, oy)
    return best[1], best[2], best[0]


def export_plates():
    base_im = Image.open(SRC / 'cockpit' / 'rotations' / f'{M.DIRECTION}.png').convert('RGBA')
    pl_im = Image.open(SRC / 'cockpit' / f'plates_{PLATES_SEED}' / f'{M.DIRECTION}.png').convert('RGBA')
    base = np.asarray(base_im)
    pl = np.asarray(pl_im)
    masks = _plate_masks(base, pl)
    # 护甲片本身：带护甲那版在这块里的像素，锁色板；外面补一格纯黑——不只补亮边，不是深色描边的边都补
    # （顶盖的上沿就是整个球体剪影的上沿，原图那里是中间色的黄铜、没有黑边；片和片之间的黑缝也让它们看着是分开的几块）
    plates = []
    for k, m in enumerate(masks):
        a = np.zeros_like(pl)
        a[m] = pl[m]
        im = PAL.snap(FX.outline_light_edges(Image.fromarray(a, 'RGBA'), light=72), 'forge_molten')
        if not FX.strict_ok(im):
            raise SystemExit(f'护甲 {PLATE_NAMES[k]} 没过质检')
        plates.append(np.asarray(im))
    ref = np.asarray(PAL.snap(FX.outline_light_edges(base_im), 'forge_molten'))
    whole = np.zeros(base.shape[:2], bool)
    for m in masks:
        whole |= m
    solid = base[..., 3] > 0
    man = {a['id']: a for a in json.loads(X.MANIFEST.read_text(encoding='utf-8'))['assets']}
    out, report = [], {}
    for clip in CLIPS:
        e = man.get(clip)
        if not e:
            print('  没有', clip, '（先导出 cockpit）')
            continue
        c = e['frameWidth']
        strip = np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))
        strips = [np.zeros((c, c * e['frames'], 4), np.uint8) for _ in plates]
        costs = []
        for f in range(e['frames']):
            fr = strip[:, f * c:(f + 1) * c]
            # 球体是一整块：用上半截三片（顶、左、右）底下的球壳定球体挪到哪；前下那片常被前腿挡住，不单独找，跟着球体走。
            # 顶盖单独往上多找一段：开火时顶上的舱盖会掀起来，顶盖那片要跟着舱盖走
            gx, gy, _ = _track(ref, fr, (masks[0] | masks[1] | masks[3]) & solid)
            # 舱盖掀起来时会转个角度、样子变了，比颜色找不到：改量顶盖那几列最上面一行（至少 6 格实心）比平时高了多少，顶盖那片就抬多少
            ys0, xs0 = np.nonzero(masks[0])
            cols = slice(gx + xs0.min(), gx + xs0.max() + 1)
            rows_solid = (fr[:, cols, 3] > 0).sum(1) >= 6
            top_now = int(np.argmax(rows_solid)) if rows_solid.any() else gy + ys0.min()
            lift = (gy + int(np.argmax((ref[:, xs0.min():xs0.max() + 1, 3] > 0).sum(1) >= 6))) - top_now
            for k, (m, p) in enumerate(zip(masks, plates)):
                if k == 0 and lift >= 3:
                    ox, oy, cost = gx, gy - lift, 0.0
                elif k == 0:
                    ox, oy, cost = _track(ref, fr, m & solid, (gx, gy), (2, 2, 2))
                elif k == 2:
                    ox, oy, cost = gx, gy, 0.0
                else:
                    ox, oy, cost = _track(ref, fr, m & solid, (gx, gy), (1, 1, 1))
                costs.append(float(cost))
                tile = Image.fromarray(np.ascontiguousarray(strips[k][:, f * c:(f + 1) * c]), 'RGBA')
                tile.alpha_composite(Image.fromarray(p, 'RGBA'), (int(ox), int(oy)))
                strips[k][:, f * c:(f + 1) * c] = np.asarray(tile)
        report[clip] = round(max(costs), 1)
        for k, sarr in enumerate(strips):
            pid = f'{clip}_plate{k + 1}'
            Image.fromarray(sarr, 'RGBA').save(OUTDIR / f'{pid}.png', optimize=True)
            pe = {kk: v for kk, v in e.items() if kk not in ('note', 'id', 'path')}
            pe.update({'id': pid, 'path': f'art/bosses/mk2/{pid}.png', 'status': 'sample',
                       'note': f'{clip} 的第 {k + 1} 片护甲（{PLATE_NAMES[k]}），叠在球体上、同格子同锚点同帧；碎了就不画'})
            out.append(pe)
    X.upsert(out)
    # 护甲中心（世界像素，相对球体锚点，朝右时）：给游戏挑「离骑士最近的那片先碎」、碎片从哪崩出来
    e = man['mk2_cockpit']
    c = e['frameWidth']
    gx, gy, _ = _track(ref, np.asarray(Image.open(ROOT / 'public' / 'assets' / e['path']).convert('RGBA'))[:, :c], (masks[0] | masks[1] | masks[3]) & solid)
    centers = []
    for m in masks:
        ys, xs = np.nonzero(m)
        centers.append([round((gx + xs.mean() - c * e['origin'][0]) * SCALE), round((gy + ys.mean() - c * e['origin'][1]) * SCALE)])
    print('护甲', [(PLATE_NAMES[k], int(m.sum())) for k, m in enumerate(masks)], '中心（世界像素，相对锚点）', centers)
    print('贴合（越小越像，每段最差的一片一帧）', report)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for k in (sys.argv[1:] or FORMS):
        if k == 'plates':
            export_plates()
        else:
            export(k)

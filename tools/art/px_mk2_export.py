"""MK II 像素图导出：raw/art/pixellab/production/mk2/ → public/assets/art/bosses/mk2/，登记 manifest。

    python tools/art/px_mk2_export.py [walker|cockpit|core ...]     导出（同一个形态的几段放进同一帧大小、同一锚点）+ 发光层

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
GLOW = ['#7cff4f', '#f08a2a', '#ffd27a']
# 只用一段里的某几帧（挑 PixelLab 画好的帧，不改像素）：(文件夹 或 None = 选中的那份, 帧序号)
# 内核待机：五个种子（两版提示词）都是几帧后毒绿变橙 / 变黑，只有开头三帧一直是绿的；9402 的 0-1-2 笼子和小脚有轻微晃动，来回放当呼吸
# 内核开火：充能 → 闪白 → 回绿以后还有三帧发黑，接回待机会一闪；只用到回绿那帧
USE = {
    ('core', 'idle'): ('core/redo/idle_9402', [0, 1, 2, 1]),
    ('core', 'fire'): (None, [0, 1, 2, 3, 4, 5]),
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


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for k in (sys.argv[1:] or FORMS):
        export(k)

"""第二关机关的警示图标（2026-11-29 Jacky：「一定一定要给会被影响到区域一个很明显的。红色感叹号或者粉色粉粉色感叹号的一个提示……
往上放一放，反正做出来动感」；方案是美术会话提的，他回「可以」）。

铁柱砸下来、平台往下掉，两个机关共用一套：洋红的粗感叹号嵌在铆铜钉的菱形铁牌上，纯黑粗描边；不用黄黑警示条。
飘在危险区上方（代码：上下浮 + 高频抖）。逐帧三段：pop 弹出来（带一圈炸开的洋红光）、pulse 闪（循环）、out 缩回去。

    python tools/art/px_warn.py gen [种子]                 # 本体候选（56 高一批 16 张）
    python tools/art/px_warn.py sheet
    python tools/art/px_warn.py anim <候选> <pulse|out> [种子]   # out 倒着放就是 pop
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'warn'
MAGENTA = ['#4a0a2c', '#7a1448', '#b8287a', '#ff3daa', '#ff8fd0', '#ffd6ef', '#ffffff']
PAL = ['#000000', '#14151b', '#262933', '#3c4150', '#5a6170', '#8c94a2', '#6e5528', '#97773a', '#c19d52'] + MAGENTA
W, H = 48, 56
DESC = ('one big warning sign icon seen flat from the front: a diamond-shaped heavy iron plaque (a square turned 45 degrees) with a brass rivet in each '
        'corner and a thick dark iron rim, and on it one huge bold glowing magenta exclamation mark that fills most of the plaque, with a bright pinkish '
        'white core. Thick pure black outline around the whole sign. Medieval, hand-forged. No yellow, no black-and-yellow stripes, no text, no letters. '
        'Nothing else, transparent background. Pixel art, bold and simple, readable at a glance.')
MOTION = {
    'pulse': 'the magenta exclamation mark flashes brighter to almost white and back to deep magenta, and a thin magenta glow ring pulses out around the '
             'plaque and fades; the plaque itself does not move',
    'out': 'the warning sign quickly shrinks down to a tiny point and disappears in a small magenta flash',
}


def gen(seed='9951'):
    OUT.mkdir(parents=True, exist_ok=True)
    body = {'description': DESC, 'image_size': {'width': W, 'height': H}, 'seed': int(seed), 'no_background': True,
            'target_palette': {'colors': PAL, 'name': 'warn'}}
    before = P.generations_left()
    ims = E._v2(body, f'warn_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_warn_{seed}_{i}.png')
    print('warn', seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet():
    """候选放大 4 倍；另外每张缩到游戏里的大小（2 倍）贴在一张乱战截图上，看隔着一屏认不认得出来。"""
    import px_mach_rig as R
    import px_spire_export as X
    fs = sorted(OUT.glob('gen_warn_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    z = 4
    cols = 8
    cw, ch = W * z + 10, H * z + 22
    sh = Image.new('RGBA', (cols * cw + 10, ((len(fs) + cols - 1) // cols) * ch + 10), (70, 74, 90, 255))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(fs):
        im = Image.open(f).convert('RGBA')
        x, y = 10 + (i % cols) * cw, 10 + (i // cols) * ch
        sh.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x, y))
        r = X.qc(R.cut(f))
        bad = [k[:5] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
        d.text((x, y + H * z + 4), f.stem.rsplit('_', 1)[1] + (' ok' if not bad else ' ' + ','.join(bad)), fill=(255, 255, 255))
    sh.convert('RGB').save(OUT / '_sheet_warn.png')
    # 乱战截图上：每张缩到游戏大小（素材 2 倍显示）
    shot = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'forge_bgA3_sunk_s.png'
    if shot.exists():
        bg = Image.open(shot).convert('RGBA')
        for i, f in enumerate(fs[:16]):
            im = Image.open(f).convert('RGBA')
            im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
            bg.alpha_composite(im, (20 + (i % 8) * 156, 120 + (i // 8) * 280))
        bg.convert('RGB').save(OUT / '_inshot_warn.png')
    print('→', (OUT / '_sheet_warn.png').relative_to(ROOT), sh.size, len(fs), '张')


def anim(pick, action, seed='9961', frames='8', pad='10'):
    import px_mach_rig as R
    src = sorted(OUT.glob(f'gen_warn_*_{pick}.png'))[0]
    im = Image.fromarray(R.cut(src))
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[action], 'subject_description': DESC[:220], 'view': 'side', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{action}_{pick}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'pick': pick, 'action': action, 'seed': int(seed)}, {'frames': len(imgs)}, f'警示图标 {action}')
    print('动画', action, len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(),
          '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        fs = [Image.open(out / f'{i:02d}.png').convert('RGBA') for i in range(len(imgs))]
        z = 4
        sh = Image.new('RGBA', (len(fs) * (fs[0].width * z + 6) + 6, fs[0].height * z + 12), (70, 74, 90, 255))
        for i, f in enumerate(fs):
            sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (6 + i * (f.width * z + 6), 6))
        sh.convert('RGB').save(OUT / f'_{out.name}.png')
        print('→', (OUT / f'_{out.name}.png').relative_to(ROOT))


if __name__ == '__main__' and sys.argv[1] in ('gen', 'sheet', 'anim'):
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    {'gen': gen, 'sheet': sheet, 'anim': anim}[cmd](*args)


# ───────────────────────── 导出 ─────────────────────────
PICK = 13            # 深色菱形铁牌 + 里面一圈洋红边 + 发光的大感叹号；贴在乱战截图上看最醒目
SEQ = {'pulse': [('pulse', i) for i in (1, 2, 3, 4, 5, 6, 8)],           # 一下亮到发白、外面一圈光胀开、再暗回去；循环。第 7 帧的半透明光圈锁色板后变成灰圈，不用
       'pop': [('out', 8), ('out', 7), ('out', 6), ('pulse', 1)],         # 「缩回去」倒着放 + 最亮的一帧：从一个点弹出来、亮一下
       'out': [('out', 5), ('out', 6), ('out', 7), ('out', 8)]}


def export():
    import numpy as np
    import px_kit as K
    import px_spire_export as X
    art = ASSETS / 'art' / 'ui'
    art.mkdir(parents=True, exist_ok=True)
    raw = {}
    for k, seq in SEQ.items():
        fs = []
        for src, i in seq:
            p = OUT / f'anim_{src}_{PICK}_9961' / f'{i:02d}.png'
            a = np.asarray(Image.open(p).convert('RGBA')).copy()
            a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
            a[a[..., 3] == 0] = 0
            a = X.snap(a, PAL)
            fs.append(X.black_edge(a))
        raw[k] = fs
    # 三段共用一个画布大小和锚点：按所有帧的外框裁
    allf = [f for fs in raw.values() for f in fs]
    ys, xs = np.where(np.any([f[..., 3] > 0 for f in allf], axis=0))
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    w, h = x1 - x0, y1 - y0
    entries = []
    for k, fs in raw.items():
        fs = [f[y0:y1, x0:x1] for f in fs]
        for i, f in enumerate(fs):
            r = X.qc(f)
            if r['strays'] or r['parts']:
                print('  ', k, i, '质检：', {q: v for q, v in r.items() if v}, '（光圈胀开那几帧会有，算正常）')
        Image.fromarray(np.concatenate(fs, axis=1)).save(art / f'warn_{k}.png')
        note = {'pulse': '一下亮到发白、外面一圈洋红光胀开、再暗回去；循环（16 帧 / 秒左右，一秒闪两下）',
                'pop': '从一个点弹出来、最后一帧最亮：预警开始时播一遍，接着播 pulse',
                'out': '缩成一个点消失：预警结束（砸下来 / 沉下去）的那一刻播一遍'}[k]
        entries.append({'id': f'ui_px_warn_{k}', 'type': 'spritesheet', 'path': f'art/ui/warn_{k}.png', 'frameWidth': int(w), 'frameHeight': int(h),
                        'frames': len(fs), 'fps': 16 if k == 'pulse' else 20, 'loop': k == 'pulse', 'displayHeight': int(h) * 2, 'origin': [0.5, 0.5],
                        'pixelArt': True, 'status': 'sample',
                        'note': f'每帧 {w}×{h}，{len(fs)} 帧。第二关机关（铁柱砸下来、平台往下掉）的警示图标：洋红的粗感叹号嵌在铆铜钉的深色菱形铁牌上。{note}。'
                                '三段同一个画布、锚点中间。飘在危险区上方（代码：上下浮 + 高频抖），不受环境光压暗。'
                                '2026-11-29 Jacky：「一定一定要给会被影响到区域一个很明显的……感叹号的一个提示……往上放一放，反正做出来动感」。做法见 tools/art/px_warn.py'})
        print(entries[-1]['id'], w, '×', h, len(fs), '帧')
    K.set_entries(entries)


def preview():
    """动图：pop → pulse ×3 → out，缩到游戏大小（2 倍）贴在乱战截图上，代码那份上下浮 + 抖也模拟一下。"""
    import math
    import random
    shot = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'forge_bgA3_sunk_s.png'
    bg = Image.open(shot).convert('RGBA')
    sheets = {k: Image.open(ASSETS / 'art' / 'ui' / f'warn_{k}.png').convert('RGBA') for k in SEQ}
    w = sheets['pulse'].height
    fw = sheets['pulse'].width // len(SEQ['pulse'])
    seq = [('pop', i) for i in range(len(SEQ['pop']))] + [('pulse', i % len(SEQ['pulse'])) for i in range(len(SEQ['pulse']) * 3)] + \
          [('out', i) for i in range(len(SEQ['out']))] + [(None, 0)] * 6
    rnd = random.Random(1)
    frames = []
    for t, (k, i) in enumerate(seq):
        im = bg.copy()
        if k:
            f = sheets[k].crop((i * fw, 0, i * fw + fw, w))
            f = f.resize((fw * 2, w * 2), Image.NEAREST)
            bob = int(round(6 * math.sin(t * 0.5)))
            jx, jy = (rnd.randint(-3, 3), rnd.randint(-3, 3)) if k == 'pulse' else (0, 0)
            im.alpha_composite(f, (820 - f.width // 2 + jx, 250 - f.height // 2 + bob + jy))
            im.alpha_composite(f, (420 - f.width // 2 - jx, 300 - f.height // 2 - bob + jy))
        frames.append(im.convert('RGB').resize((960, 540), Image.LANCZOS))
    out = ROOT / 'review' / '美术样张' / '锻造室' / '机关警示图标.gif'
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=55, loop=0)
    print('→', out.relative_to(ROOT), len(frames), '帧')


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] in ('export', 'preview'):
    {'export': export, 'preview': preview}[sys.argv[1]]()

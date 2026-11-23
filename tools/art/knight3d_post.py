"""3 渲 2 实测的批量渲染 + 2D 后处理 + 出给人看的图和动图。

    python tools/art/knight3d_post.py render    # 写任务表，调 Blender 渲 4 档 × 16 朝向 × 8 帧 + 换挡过渡
    python tools/art/knight3d_post.py post      # 补外描边、缩到游戏尺寸、对齐，拼精灵表
    python tools/art/knight3d_post.py show      # 出 review/美术样张/3D实测/ 里的图和 GIF
    python tools/art/knight3d_post.py           # 三步全跑

渲染帧在 raw/art/3d/（不进仓库）。骑士还没定稿，所以不往 public/assets 里放。
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from make_overview import font, ground, shadow  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
R3 = ROOT / 'raw' / 'art' / '3d'
REVIEW = ROOT / 'review' / '美术样张' / '3D实测'
BLENDER = 'E:/Blender/blender.exe'
SCRIPT = ROOT / 'tools' / 'art' / 'blender' / 'knight3d.py'

RES, ORTHO, ELEV = 512, 2.9, 30.0           # 要和 knight3d.py 里的相机一致
DIRS, FRAMES, GEARS = 16, 8, (1, 2, 3, 4)
DISPLAY_H = 96                               # 骑士在游戏里的显示高度（规范）
CELL, ANCHOR = 288, (144, 250)               # 精灵表每格的大小、脚下锚点在格子里的位置（源图像素）
YELLOW, INK = (255, 210, 63), (26, 20, 32)
# 换挡演示的时间线：(档位起, 档位止, 帧数)。起止相同 = 保持
SHIFT_TIMELINE = [(1, 1, 12), (1, 2, 6), (2, 2, 12), (2, 3, 6), (3, 3, 12), (3, 4, 6), (4, 4, 16)]


def shift_frames():
    out, n = [], 0
    for g0, g1, count in SHIFT_TIMELINE:
        for i in range(count):
            gear = g0 if g0 == g1 else g0 + (g1 - g0) * (i + 1) / count
            out.append(dict(name=f's{n:03d}', gear=gear, theta=315.0, phase=(n % FRAMES) / FRAMES))
            n += 1
    return out


def render():
    R3.mkdir(parents=True, exist_ok=True)
    main = [dict(name=f'g{g}_d{d:02d}_t{t}', gear=float(g), theta=d * 360.0 / DIRS, phase=t / FRAMES)
            for g in GEARS for d in range(DIRS) for t in range(FRAMES)]
    for tag, jobs in (('main', main), ('shift', shift_frames())):
        jf = R3 / f'jobs_{tag}.json'
        jf.write_text(json.dumps(jobs), encoding='utf8')
        log = R3 / f'{tag}.log'
        with open(log, 'w', encoding='utf8', errors='replace') as lf:
            r = subprocess.run([BLENDER, '-b', '--factory-startup', '-P', str(SCRIPT), '--', '--out', str(R3 / tag),
                                '--jobs', str(jf), '--res', str(RES), '--pose', 'run'], stdout=lf, stderr=subprocess.STDOUT)
        got = len(list((R3 / tag).glob('*.png')))
        print(f'{tag}: 任务 {len(jobs)}，渲出 {got}，退出码 {r.returncode}')
        if r.returncode != 0 or got < len(jobs):
            sys.exit(f'渲染没跑完，看 {log}')


# ---------------------------------------------------------------- 后处理
def anchor_px():
    """世界原点（脚下地面）在渲染图里的像素位置。相机是正交的，所以对所有帧都一样。"""
    return RES / 2, RES / 2 + 0.88 * math.cos(math.radians(ELEV)) * RES / ORTHO


def common_scale():
    """缩放系数：让 1 档朝右那 8 帧里最高的一帧（含外描边）正好是 显示高度×2。"""
    hs = []
    for t in range(FRAMES):
        _, a = A.load_rgba(R3 / 'main' / f'g1_d00_t{t}.png')
        b = A.bbox(a, 0.5)
        hs.append(b[3] - b[1])
    target = DISPLAY_H * A.SRC_SCALE
    want = A.OUTLINE_DISPLAY_PX * A.SRC_SCALE
    s = target / max(hs)
    for _ in range(3):
        s = target / (max(hs) + 2 * want / s)
    return s


def cook(path, scale, have_outline=3.0):
    """一帧渲染图 → 补外描边 → 按统一系数缩小 → 贴到固定格子里，锚点对齐。"""
    rgb, alpha = A.load_rgba(path)
    extra = max(0.0, A.OUTLINE_DISPLAY_PX * A.SRC_SCALE / scale - have_outline)
    p = int(math.ceil(extra)) + 6
    rgb, alpha = A.pad(rgb, alpha, p)
    rgb, alpha = A.add_outline(rgb, alpha, extra)
    h, w = alpha.shape
    size = (round(w * scale), round(h * scale))
    rgb, alpha = A.resize_rgba(rgb, alpha, size=size)
    ax, ay = anchor_px()
    x = round(ANCHOR[0] - (ax + p) * scale)
    y = round(ANCHOR[1] - (ay + p) * scale)
    return A.place_on_canvas(rgb, alpha, CELL, CELL, x, y)


def post():
    scale = common_scale()
    out = R3 / 'sheets'
    out.mkdir(parents=True, exist_ok=True)
    clipped = 0
    for g in GEARS:
        sheet_rgb = np.zeros((CELL * DIRS, CELL * FRAMES, 3), np.float32)
        sheet_a = np.zeros((CELL * DIRS, CELL * FRAMES), np.float32)
        for d in range(DIRS):
            for t in range(FRAMES):
                rgb, a = cook(R3 / 'main' / f'g{g}_d{d:02d}_t{t}.png', scale)
                if a[0].max() > 0.5 or a[-1].max() > 0.5 or a[:, 0].max() > 0.5 or a[:, -1].max() > 0.5:
                    clipped += 1
                sheet_rgb[d * CELL:(d + 1) * CELL, t * CELL:(t + 1) * CELL] = rgb
                sheet_a[d * CELL:(d + 1) * CELL, t * CELL:(t + 1) * CELL] = a
        A.save_rgba(out / f'knight_g{g}.png', sheet_rgb, sheet_a)
    n_shift = sum(c for _, _, c in SHIFT_TIMELINE)
    strip_rgb = np.zeros((CELL, CELL * n_shift, 3), np.float32)
    strip_a = np.zeros((CELL, CELL * n_shift), np.float32)
    for n in range(n_shift):
        rgb, a = cook(R3 / 'shift' / f's{n:03d}.png', scale)
        strip_rgb[:, n * CELL:(n + 1) * CELL] = rgb
        strip_a[:, n * CELL:(n + 1) * CELL] = a
    A.save_rgba(out / 'knight_shift.png', strip_rgb, strip_a)
    meta = dict(scale=round(scale, 4), cell=CELL, anchor=ANCHOR, dirs=DIRS, frames=FRAMES, gears=list(GEARS),
                shift_frames=n_shift, clipped_cells=clipped)
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf8')
    print('后处理完成', meta)


def cell(sheet, d, t):
    rgb, a = sheet
    return rgb[d * CELL:(d + 1) * CELL, t * CELL:(t + 1) * CELL], a[d * CELL:(d + 1) * CELL, t * CELL:(t + 1) * CELL]


def put(canvas, spr, x, y, zoom=1.0, with_shadow=True):
    """把一格精灵画到画布上，(x, y) 是脚下锚点。zoom 是相对「游戏里实际大小」的倍数。"""
    rgb, a = spr
    s = zoom / A.SRC_SCALE
    if s != 1:
        interp = cv2.INTER_AREA if s < 1 else cv2.INTER_NEAREST
        rgb = cv2.resize(rgb * a[..., None], None, fx=s, fy=s, interpolation=interp)
        a = cv2.resize(a, None, fx=s, fy=s, interpolation=interp)
        rgb = rgb / np.maximum(a, 1e-4)[..., None]
    if with_shadow:
        shadow(canvas, x, y, 30 * zoom, 9 * zoom)
    A.over(canvas, rgb, a, int(round(x - ANCHOR[0] * s)), int(round(y - ANCHOR[1] * s)))


def text_bar(im, text, size=20, y=0):
    d = ImageDraw.Draw(im)
    d.rectangle([0, y, im.width, y + size + 16], fill=INK)
    d.text((12, y + 6), text, font=font(size, True), fill=YELLOW)


def save_gif(frames, path, fps):
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, disposal=1)


def show():
    REVIEW.mkdir(parents=True, exist_ok=True)
    sheets = {g: A.load_rgba(R3 / 'sheets' / f'knight_g{g}.png') for g in GEARS}
    shift = A.load_rgba(R3 / 'sheets' / 'knight_shift.png')

    # 1) 16 个朝向：上排实际大小，下面两排放大 2 倍
    W = 1500
    cv = ground(W, 640, 'mix', seed=31)
    for d in range(DIRS):
        put(cv, cell(sheets[1], d, 2), 60 + d * 92, 150, 1.0)
        put(cv, cell(sheets[1], d, 2), 110 + (d % 8) * 182, 400 + (d // 8) * 215, 2.0)
    im = A.to_pil(cv)
    text_bar(im, '同一个 3D 模型渲出 16 个朝向（1 档，跑步循环的同一帧）· 上排是游戏里的实际大小，下面两排放大 2 倍')
    im.save(REVIEW / '3D_十六朝向.png')

    # 2) 四个档位：正面偏右和背面偏右各一排，放大 3 倍
    cv = ground(1300, 760, 'mix', seed=32)
    for i, g in enumerate(GEARS):
        put(cv, cell(sheets[g], 14, 2), 170 + i * 320, 390, 3.0)
        put(cv, cell(sheets[g], 6, 2), 170 + i * 320, 740, 3.0)
    im = A.to_pil(cv)
    text_bar(im, '四个档位（放大 3 倍）· 上排正面，下排背面 · 1 档护目镜在额头 → 2 档戴上 → 3 档加头盔 → 4 档装甲烧红；背包烟囱的火越来越大')
    d = ImageDraw.Draw(im)
    for i, g in enumerate(GEARS):
        d.text((150 + i * 320, 48), f'{g} 档', font=font(30, True), fill=YELLOW, stroke_width=3, stroke_fill=INK)
    im.save(REVIEW / '3D_四个档位.png')

    # 3) 跑圈动图：沿地面上的圆跑一圈，朝向跟着切线走（16 个朝向依次切换）
    Z = 2
    VW, VH = 420, 300                       # 显示像素
    N = 64
    bg = ground(VW * Z, VH * Z, 'mix', seed=33, scale=0.5 * Z)
    frames = []
    for k in range(N):
        th = 360.0 * k / N
        d = int(round(th / (360.0 / DIRS))) % DIRS
        r = math.radians(th)
        x = VW / 2 + 105 * math.sin(r)
        y = VH / 2 + 62 + 0.5 * 105 * math.cos(r)
        cv = bg.copy()
        put(cv, cell(sheets[1], d, k % FRAMES), x * Z, y * Z, 1.0 * Z)
        im = A.to_pil(cv)
        text_bar(im, '跑一圈：16 个朝向 × 8 帧跑步循环（放大 2 倍）', 18)
        frames.append(im)
    save_gif(frames, REVIEW / '3D_跑圈.gif', 16)
    frames[8].save(REVIEW / '3D_跑圈_静帧.png')

    # 4) 换挡动图：原地跑，1 → 2 → 3 → 4 档，过渡帧是直接渲出来的
    Z = 3
    VW, VH = 200, 190
    bg = ground(VW * Z, VH * Z, 'mix', seed=34, scale=0.5 * Z)
    frames, n = [], 0
    for g0, g1, count in SHIFT_TIMELINE:
        for i in range(count):
            spr = (shift[0][:, n * CELL:(n + 1) * CELL], shift[1][:, n * CELL:(n + 1) * CELL])
            cv = bg.copy()
            put(cv, spr, VW * Z / 2, VH * Z - 60, 1.0 * Z)
            im = A.to_pil(cv)
            label = f'{g0} 档' if g0 == g1 else f'换挡 {g0} → {g1}'
            text_bar(im, f'换挡演示（放大 3 倍）· {label}', 18)
            frames.append(im)
            n += 1
    save_gif(frames, REVIEW / '3D_换挡.gif', 12)
    # 换挡过渡的静态连拍，方便不能播 GIF 的地方看
    picks = [0, 13, 15, 17, 20, 31, 33, 35, 40, 49, 51, 53, 60]
    cv = ground(len(picks) * 150 + 40, 250, 'mix', seed=35)
    for i, n in enumerate(picks):
        spr = (shift[0][:, n * CELL:(n + 1) * CELL], shift[1][:, n * CELL:(n + 1) * CELL])
        put(cv, spr, 95 + i * 150, 225, 1.5)
    im = A.to_pil(cv)
    text_bar(im, '换挡过渡连拍（放大 1.5 倍）：护目镜落下 → 头盔扣上 → 装甲烧红')
    im.save(REVIEW / '3D_换挡_连拍.png')
    print('出图完成 →', REVIEW)


if __name__ == '__main__':
    steps = sys.argv[1:] or ['render', 'post', 'show']
    for st in steps:
        dict(render=render, post=post, show=show)[st]()

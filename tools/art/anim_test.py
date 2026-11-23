"""动画一致性实测：一次出 6 帧精灵条（横条 / 3×2 格，各出两次） vs 一张关键姿势 + 代码补间。

    python tools/art/anim_test.py

先跑 process_samples.py run，把四张精灵条处理到 public/assets/art/_tests/。
本脚本做两件事：
1. 量帧间一致性，结果写到 raw/art/_anim_metrics.json，并打印成表。
2. 出给人看的对比图：review/美术样张/动画一致性_帧对比.png 和三个 GIF。
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from process_samples import KNIGHT_PAL, META, OUT, RAW, ROOT  # noqa: E402

REVIEW = ROOT / 'review' / '美术样张'
SHEETS = ['run_strip_v1', 'run_strip_v2', 'run_grid_v1', 'run_grid_v2']
LABEL = dict(run_strip_v1='横条 第1次', run_strip_v2='横条 第2次', run_grid_v1='3×2格 第1次', run_grid_v2='3×2格 第2次')
GREY = 96.0


def font(size, bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc', size)


def load_frames(key, meta):
    m = meta[key]
    rgb, a = A.load_rgba(ROOT / m['file'])
    fw, n = m['frameWidth'], m['frames']
    return [(rgb[:, i * fw:(i + 1) * fw], a[:, i * fw:(i + 1) * fw]) for i in range(n)]


def gray_on(rgb, a, bg=GREY):
    g = A.luminance(rgb) * a + bg * (1 - a)
    return g.astype(np.float32)


def content_box(a):
    return A.bbox(a, 0.5)


def upper_template(rgb, a, frac=0.45):
    """上半身（排气管 + 头盔 + 肩甲上半）：这部分是刚体，帧与帧之间应该几乎一样。"""
    x0, y0, x1, y1 = content_box(a)
    y1u = int(y0 + (y1 - y0) * frac)
    g = gray_on(rgb, a)
    return g[y0:y1u, x0:x1]


def best_match(template, target_gray, scales=np.arange(0.86, 1.145, 0.01)):
    """多尺度模板匹配：返回 (最高相似度, 对应的缩放)。缩放≠1 说明角色大小在帧间漂了。"""
    best = (-1.0, 1.0)
    pad = 24
    tg = cv2.copyMakeBorder(target_gray, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=GREY)
    for s in scales:
        t = cv2.resize(template, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        if t.shape[0] > tg.shape[0] or t.shape[1] > tg.shape[1]:
            continue
        r = cv2.matchTemplate(tg, t, cv2.TM_CCOEFF_NORMED)
        v = float(r.max())
        if v > best[0]:
            best = (v, float(s))
    return best


def palette_fractions(rgb, a):
    _, idx, _ = A.snap_palette(rgb, KNIGHT_PAL, 1.0, return_index=True)
    m = a > 0.5
    return [float(((idx == i) & m).sum() / max(m.sum(), 1)) for i in range(len(KNIGHT_PAL))]


def whole_similarity(f1, f2):
    g1, g2 = gray_on(*f1), gray_on(*f2)
    return float(cv2.matchTemplate(cv2.copyMakeBorder(g2, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=GREY), g1,
                                   cv2.TM_CCOEFF_NORMED).max())


def measure(meta):
    out = {}
    frames = {k: load_frames(k, meta) for k in SHEETS if k in meta}
    for k, fr in frames.items():
        sims, scl, per_frame = [], [], []
        for i, fi in enumerate(fr):
            tmpl = upper_template(*fi)
            row = []
            for j, fj in enumerate(fr):
                if i == j:
                    continue
                v, sc = best_match(tmpl, gray_on(*fj))
                sims.append(v)
                scl.append(sc)
                row.append(v)
            per_frame.append(round(float(np.mean(row)), 3))
        heights = [content_box(a)[3] - content_box(a)[1] for _, a in fr]
        fr_pal = np.array([palette_fractions(*f) for f in fr])
        raw = meta[k]['raw_frame_stats']
        raw_h = np.array([s['h'] for s in raw], np.float32)
        bottoms = np.array([s['bottom_in_cell'] for s in raw], np.float32)
        out[k] = dict(
            label=LABEL[k], cutout=meta[k]['cutout'],
            raw_frame_height=int(raw_h.mean()),
            upper_similarity_mean=round(float(np.mean(sims)), 3), upper_similarity_min=round(float(np.min(sims)), 3),
            size_drift_pct=round(float(np.max(np.abs(np.array(scl) - 1)) * 100), 1),
            per_frame_similarity=per_frame,
            height_cv_pct=round(float(np.std(heights) / np.mean(heights) * 100), 1),
            ground_line_std_pct=round(float(bottoms.std() / raw_h.mean() * 100), 1),
            gold_frac_std_pct=round(float(fr_pal[:, 1].std() * 100), 2),
            white_frac_std_pct=round(float((fr_pal[:, 3] + fr_pal[:, 4] + fr_pal[:, 5]).std() * 100), 2),
            # 前半圈和后半圈是不是同一组姿势（1↔4、2↔5、3↔6）；对照：相邻帧 1↔2、2↔3
            half_cycle_similarity=round(float(np.mean([whole_similarity(fr[i], fr[i + 3]) for i in range(3)])), 3),
            neighbour_similarity=round(float(np.mean([whole_similarity(fr[i], fr[i + 1]) for i in range(2)])), 3),
            core_found=meta[k]['core_found'],
        )
    # 跨次复现：同一种版式的两次出图，角色像不像；以及和关键姿势原图像不像
    pose_rgb, pose_a = A.load_rgba(OUT / 'characters/knight_pose_a.png')
    pose_t = upper_template(pose_rgb, pose_a)
    cross = {}
    # 和「同一条内」用同一把尺子：两条之间所有帧两两互比（6×6×2 对），取平均
    for a_key, b_key in [('run_strip_v1', 'run_strip_v2'), ('run_grid_v1', 'run_grid_v2'), ('run_strip_v1', 'run_grid_v1'),
                         ('run_strip_v2', 'run_grid_v2')]:
        if a_key in frames and b_key in frames:
            vals, scs = [], []
            for fa, fb in [(frames[a_key], frames[b_key]), (frames[b_key], frames[a_key])]:
                for f1 in fa:
                    t = upper_template(*f1)
                    for f2 in fb:
                        v, sc = best_match(t, gray_on(*f2))
                        vals.append(v)
                        scs.append(sc)
            cross[f'{a_key} vs {b_key}'] = dict(similarity=round(float(np.mean(vals)), 3), min=round(float(np.min(vals)), 3),
                                                scale=round(float(np.mean(scs)), 2))
    for k in frames:
        v, s = best_match(pose_t, gray_on(*frames[k][0]), scales=np.arange(0.7, 1.31, 0.02))
        cross[f'关键姿势 vs {k}'] = dict(similarity=round(v, 3), scale=round(s, 2))
    out['_cross'] = cross
    (RAW / '_anim_metrics.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
    return out, frames


def print_table(m):
    print(f'{"":14s}{"原图帧高":>8s}{"上半身相似":>10s}{"最低":>7s}{"大小漂移%":>9s}{"帧高波动%":>9s}{"地面线%":>8s}'
          f'{"金色占比σ":>10s}{"半圈相似":>9s}{"邻帧相似":>9s}')
    for k in SHEETS:
        if k not in m:
            continue
        r = m[k]
        print(f'{r["label"]:14s}{r["raw_frame_height"]:>10d}{r["upper_similarity_mean"]:>13.3f}{r["upper_similarity_min"]:>9.3f}'
              f'{r["size_drift_pct"]:>11.1f}{r["height_cv_pct"]:>12.1f}{r["ground_line_std_pct"]:>10.1f}'
              f'{r["gold_frac_std_pct"]:>12.2f}{r["half_cycle_similarity"]:>12.3f}{r["neighbour_similarity"]:>11.3f}')
    for k, v in m['_cross'].items():
        print(f'  {k}: 相似 {v["similarity"]}  缩放 {v["scale"]}')


# ---------------------------------------------------------------- 给人看的图
def frame_sheet(m, frames):
    """四张精灵条的帧对齐摆在一起，右边写指标；最下面一行是把 6 帧半透明叠在一起（重影越少越一致）。"""
    rows = []
    fw = max(f[0][1].shape[1] for f in frames.values())
    fh = max(f[0][1].shape[0] for f in frames.values())
    cellw, cellh = fw + 8, fh + 8
    W = 150 + cellw * 7 + 430
    canvas = np.full((60 + (cellh + 10) * len(frames) + 20, W, 3), 58, np.float32)
    y = 60
    for k in SHEETS:
        if k not in frames:
            continue
        acc = np.zeros((cellh, cellw), np.float32)
        for i, (rgb, a) in enumerate(frames[k]):
            x = 150 + i * cellw + (cellw - a.shape[1]) // 2
            A.over(canvas, rgb, a, x, y + cellh - a.shape[0] - 4)
            ox = (cellw - a.shape[1]) // 2
            acc[cellh - a.shape[0] - 4:cellh - 4, ox:ox + a.shape[1]] += (a > 0.5) / len(frames[k])
        # 重影图：白 = 6 帧都有，灰 = 只有部分帧有
        gx = 150 + 6 * cellw
        canvas[y:y + cellh, gx:gx + cellw] = np.maximum(canvas[y:y + cellh, gx:gx + cellw], (acc * 235)[..., None])
        y += cellh + 10
    im = A.to_pil(canvas)
    d = ImageDraw.Draw(im)
    d.text((16, 14), '动画一致性实测 · 骑士方案 A 跑步 6 帧（同一份提示词 + 同一张参考图，每种版式各出两次）',
           font=font(22, True), fill=(255, 210, 63))
    y = 60
    for k in SHEETS:
        if k not in frames:
            continue
        r = m[k]
        d.text((14, y + cellh // 2 - 26), r['label'], font=font(20, True), fill=(240, 240, 240))
        d.text((14, y + cellh // 2 + 2), f'原图每帧约 {r["raw_frame_height"]}px 高', font=font(13), fill=(190, 190, 190))
        tx = 150 + 7 * cellw + 14
        lines = [f'上半身相似度  平均 {r["upper_similarity_mean"]:.2f} / 最低 {r["upper_similarity_min"]:.2f}',
                 f'角色大小漂移  最大 {r["size_drift_pct"]:.0f}%',
                 f'地面线起伏    {r["ground_line_std_pct"]:.1f}% 帧高（处理时已对齐）',
                 f'金色面积波动  σ {r["gold_frac_std_pct"]:.2f}%',
                 f'帧 1/2/3 与 4/5/6 相似 {r["half_cycle_similarity"]:.2f}（邻帧 {r["neighbour_similarity"]:.2f}）']
        for i, s in enumerate(lines):
            d.text((tx, y + 20 + i * 28), s, font=font(16), fill=(235, 235, 235))
        d.text((150 + 6 * cellw + 6, y + 4), '6 帧叠影', font=font(13), fill=(255, 210, 63))
        y += cellh + 10
    REVIEW.mkdir(parents=True, exist_ok=True)
    im.save(REVIEW / '动画一致性_帧对比.png')


def affine_about(rgb, a, anchor, sx=1.0, sy=1.0, rot_deg=0.0, dx=0.0, dy=0.0):
    """绕锚点做挤压拉伸 + 旋转 + 平移（模拟代码补间）。"""
    ax, ay = anchor
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    M = np.array([[sx * c, -sy * s, 0], [sx * s, sy * c, 0]], np.float32)
    M[0, 2] = ax - (M[0, 0] * ax + M[0, 1] * ay) + dx
    M[1, 2] = ay - (M[1, 0] * ax + M[1, 1] * ay) + dy
    h, w = a.shape
    pm = cv2.warpAffine(rgb * a[..., None], M, (w, h), flags=cv2.INTER_LINEAR)
    a2 = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR)
    return pm / np.maximum(a2, 1e-4)[..., None], a2


def pad_sprite(rgb, a, p):
    return A.pad(rgb, a, p)


def shadow(canvas, cx, cy, rx, ry, strength=0.38):
    h, w, _ = canvas.shape
    ys, xs = np.mgrid[0:h, 0:w]
    d = ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2
    m = np.clip((1.0 - d) * 6, 0, 1) * strength
    canvas *= (1 - m[..., None])


def make_gifs(meta, frames, best_key):
    """三种做法摆在滚动的地面上：① 6 帧逐帧 ② 一张关键姿势 + 代码补间 ③ 6 帧 + 轻补间。
    画面是游戏里的实际大小 ×2 放大；地面按 2 档速度（约 200px/s）向后滚。"""
    tile = A.load_rgb(OUT / 'tiles/ground_stone.png')                     # 256 源图 = 128 显示
    PW, PH = 560, 440                                                      # 每格的源图像素（= 显示 280×220）
    N, FPS = 48, 24
    scroll_per = 16                                                        # 源图像素/帧 = 显示 8px/帧 = 192px/s
    run = frames[best_key]
    fm = meta[best_key]
    run_anchor = (fm['frameWidth'] / 2, fm['origin'][1] * fm['frameHeight'])
    pose_rgb, pose_a = A.load_rgba(OUT / 'characters/knight_pose_a.png')
    pm = meta['knight_pose_a']
    P = 40
    pose_rgb, pose_a = pad_sprite(pose_rgb, pose_a, P)
    pose_anchor = (pm['width'] / 2 + P, pm['origin'][1] * pm['height'] + P)
    run_p = [pad_sprite(r, a, P) for r, a in run]
    run_anchor = (run_anchor[0] + P, run_anchor[1] + P)
    labels = ['① 一次出 6 帧，逐帧播', '② 一张关键姿势 + 代码补间', '③ 6 帧 + 轻微补间（推荐）']
    out_frames = {0: [], 1: [], 2: [], 'all': []}
    T = 6                       # 一步 = 6 个 GIF 帧（0.25 秒），和 12fps × 3 帧/步 对齐
    for n in range(N):
        panels = []
        ph = (n % T) / T        # 一步里的相位 0..1，0 = 落地
        step = (n // T) % 2
        bob = abs(math.sin(math.pi * ph))            # 0 落地，1 腾空最高
        for mode in range(3):
            bg = np.tile(tile, (PH // 256 + 2, PW // 256 + 3, 1))
            off = (n * scroll_per) % 256
            canvas = bg[20:20 + PH, off:off + PW].copy()
            gx, gy = PW // 2, PH // 2 + 110
            if mode == 0:
                rgb, a = run_p[(n // 2) % 6]
                anchor = run_anchor
                shadow(canvas, gx, gy, 62, 18)
            elif mode == 1:
                sy = 1 + 0.07 * (2 * bob - 1) * 0.9          # 落地压扁，腾空拉长
                sx = 1 - 0.05 * (2 * bob - 1)
                rot = (3.5 if step == 0 else -2.0) * math.sin(math.pi * ph)
                rgb, a = affine_about(pose_rgb, pose_a, pose_anchor, sx, sy, rot, 0, -10 * bob)
                anchor = pose_anchor
                shadow(canvas, gx, gy, 62 - 10 * bob, 18 - 3 * bob)
            else:
                sy = 1 + 0.035 * (2 * bob - 1)
                sx = 1 - 0.025 * (2 * bob - 1)
                rgb, a = affine_about(*run_p[(n // 2) % 6], run_anchor, sx, sy, 0, 0, -5 * bob)
                anchor = run_anchor
                shadow(canvas, gx, gy, 62 - 6 * bob, 18 - 2 * bob)
            A.over(canvas, rgb, a, int(round(gx - anchor[0])), int(round(gy - anchor[1])))
            im = A.to_pil(canvas)
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, PW, 40], fill=(26, 20, 32))
            d.text((12, 6), labels[mode], font=font(21, True), fill=(255, 210, 63))
            panels.append(im)
            out_frames[mode].append(im)
        strip = Image.new('RGB', (PW * 3 + 16, PH), (26, 20, 32))
        for i, p in enumerate(panels):
            strip.paste(p, (i * (PW + 8), 0))
        out_frames['all'].append(strip)
    REVIEW.mkdir(parents=True, exist_ok=True)

    def save(frs, name):
        frs[0].save(REVIEW / name, save_all=True, append_images=frs[1:], duration=round(1000 / FPS), loop=0,
                    optimize=False, disposal=1)
    save(out_frames['all'], '动画对比_三种做法并排.gif')
    save(out_frames[0], '动画对比_1_六帧逐帧.gif')
    save(out_frames[1], '动画对比_2_关键姿势补间.gif')
    # 另外存一张静态的并排首帧，方便不能播 GIF 的地方看
    out_frames['all'][3].save(REVIEW / '动画对比_三种做法并排_静帧.png')


def pick_best(m):
    """量产候选：上半身相似度最高、大小漂移最小的那张。"""
    return max((k for k in SHEETS if k in m), key=lambda k: m[k]['upper_similarity_min'] - m[k]['size_drift_pct'] / 100)


if __name__ == '__main__':
    meta = json.loads(META.read_text(encoding='utf8'))
    m, frames = measure(meta)
    print_table(m)
    best = pick_best(m)
    print('选作 knight_run 样张的精灵条：', best)
    m['_best'] = best
    (RAW / '_anim_metrics.json').write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf8')
    frame_sheet(m, frames)
    make_gifs(meta, frames, best)
    # 把选中的那条导出成游戏用的 knight_run（样张），核心蒙版另存一条同样版式的
    import shutil
    b = meta[best]
    (OUT / 'characters').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / b['file'], OUT / 'characters/knight_run.png')
    shutil.copyfile(ROOT / b['core_file'], OUT / 'characters/knight_run_core.png')
    meta['knight_run'] = dict(path='art/characters/knight_run.png', core_path='art/characters/knight_run_core.png',
                              source=best, **{k: b[k] for k in ['frameWidth', 'frameHeight', 'frames', 'fps',
                                                                'displayHeight', 'origin', 'raw', 'cutout']})
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf8')
    print('已导出 knight_run ←', best)

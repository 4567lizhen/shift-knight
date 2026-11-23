"""把 raw/art/ 里的第一批样张原图处理成能进游戏的 PNG。

    python tools/art/process_samples.py            # 全部
    python tools/art/process_samples.py knight tile  # 只跑某几类：knight enemy tile slash run

每类做的事：抠透明底 → 套色板 → 补外描边到统一粗细 → 缩到「显示尺寸 ×2」→ 摆到锚点对齐的画布上。
输出：public/assets/art/…（进仓库），同时把处理参数写到 raw/art/_processed.json 供总览和 manifest 用。
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art'
OUT = ROOT / 'public' / 'assets' / 'art'
META = RAW / '_processed.json'

# ---- 色板（规范里的色值 + 本轮补的几个，补的都记在 docs/记录/美术.md 的「规范修改建议」）----
OUTLINE = '#1A1420'
KNIGHT_PAL = [OUTLINE, '#E8A93A', '#C9762E', '#F3EFE6', '#BDB7AB', '#FFFFFF']
#                       金         暗金        白钢        白钢暗部(补)  高光/核心
RAT_PAL = [OUTLINE, '#6B7280', '#9AA3AE', '#7CFF4F', '#4B4652', '#35313B', '#E8E2D0', '#FFFFFF']
#                    钢          亮钢        毒绿        毛(补)      毛暗(补)    牙(补)
GOBLIN_PAL = [OUTLINE, '#6B7280', '#9AA3AE', '#7CFF4F', '#6E7352', '#4F5540', '#E8E2D0', '#5A3E2B', '#FFFFFF']
#                                                        皮肤(补)    皮肤暗(补)  獠牙(补)    破布(补)
SLASH_PAL = [OUTLINE, '#FFFFFF', '#C9CED6']
TILE_PAL = ['#211C1E', '#5E5A48', '#4A4535', '#3B4A3A', '#3E3A2D', '#8A5A3C', '#5F3D2A', '#6E6A57']
#            缝(补)     石          石暗        苔          铁板(补)    铜(补)      铜暗(补)    铆钉亮面(补)

FOOT_INSET = 14     # 锚点在最低像素往上 14 个源图像素（= 显示 7px，大约是两只脚中间的地面）
SLASH_RADIUS = 115  # 横扫判定半径（显示像素，设计规范 2 档）
SLASH_HALF_ANGLE = 75


def load_meta():
    return json.loads(META.read_text(encoding='utf8')) if META.exists() else {}


def save_meta(m):
    META.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf8')


# ---------------------------------------------------------------- 动力核心
def find_core(rgb, alpha):
    """找骑士胸口的动力核心：最大的那块又白又圆的区域。返回 0/1 蒙版。"""
    white = ((rgb.min(-1) > 244) & (alpha > 0.9)).astype(np.uint8)
    white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(white, connectivity=4)
    best, best_area = None, 0
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 0.0004 * alpha.size:
            continue
        fill = area / (math.pi * w * h / 4)
        aspect = min(w, h) / max(w, h)
        if fill > 0.86 and aspect > 0.6 and area > best_area:
            best, best_area = i, area
    if best is None:
        return None
    return (lab == best).astype(np.float32)


# ---------------------------------------------------------------- 角色单张
def anchored_canvas(rgb, alpha, extra=None):
    """把精灵放到画布上，让锚点（身体的水平中心）正好在画布中线，这样水平翻转不会跳。"""
    H, W = alpha.shape
    ax = A.body_anchor_x(alpha)
    half = int(math.ceil(max(ax, W - ax))) + 2
    half += half % 2
    cw, ch = half * 2, H + 4
    ch += ch % 2
    x, y = half - int(round(ax)), ch - 2 - H
    c_rgb, c_a = A.place_on_canvas(rgb, alpha, cw, ch, x, y)
    c_extra = None
    if extra is not None:
        c_extra = A.place_on_canvas(np.zeros_like(rgb), extra, cw, ch, x, y)[1]
    origin = [0.5, round((y + H - FOOT_INSET) / ch, 3)]
    return c_rgb, c_a, c_extra, origin


def process_char(key, raw_name, display_h, palette, out_rel, core=False):
    rgb, alpha, how = A.cutout(RAW / raw_name)
    extra = find_core(rgb, alpha) if core else None
    rgb2, a2, info = A.fit_sprite(rgb, alpha, display_h, palette, extra=extra)
    c_rgb, c_a, c_extra, origin = anchored_canvas(rgb2, a2, info.pop('extra', None))
    A.save_rgba(OUT / out_rel, c_rgb, c_a)
    rec = dict(path=f'art/{out_rel}', raw=f'raw/art/{raw_name}', cutout=how, width=c_a.shape[1], height=c_a.shape[0],
               displayHeight=c_a.shape[0] // 2, contentDisplayHeight=display_h, origin=origin, **info)
    if core:
        if c_extra is None or c_extra.sum() < 20:
            rec['core'] = None
        else:
            core_rel = out_rel.replace('.png', '_core.png')
            A.save_rgba(OUT / core_rel, np.full_like(c_rgb, 255.0), c_extra)
            ys, xs = np.where(c_extra > 0.5)
            rec['core'] = dict(path=f'art/{core_rel}', center=[round(float(xs.mean()), 1), round(float(ys.mean()), 1)],
                               radius=round(float(math.sqrt((c_extra > 0.5).sum() / math.pi)), 1))
    print(f'{key:22s} {c_a.shape[1]}x{c_a.shape[0]}  {how}  原描边 {info["raw_outline_px"]}px 补 {info["added_outline_px"]}px'
          f' → 源图 {info["final_outline_src_px"]}px  origin {origin}  core {bool(rec.get("core"))}')
    return rec


def do_knight(meta):
    for v in 'abc':
        meta[f'knight_pose_{v}'] = process_char(f'knight_pose_{v}', f'knight_{v}.png', 96, KNIGHT_PAL,
                                                f'characters/knight_pose_{v}.png', core=True)


def do_enemy(meta):
    meta['enemy_cog_rat'] = process_char('enemy_cog_rat', 'enemy_cog_rat.png', 56, RAT_PAL, 'enemies/cog_rat.png')
    meta['enemy_rivet_goblin'] = process_char('enemy_rivet_goblin', 'enemy_rivet_goblin.png', 88, GOBLIN_PAL,
                                              'enemies/rivet_goblin.png')


# ---------------------------------------------------------------- 地面瓦片
def seam_score(img):
    """接缝检查：把图平铺后，接缝两侧相邻像素的平均色差 ÷ 图内部相邻像素的平均色差。接近 1 就看不出缝。"""
    g = img.astype(np.float32)
    inner_x = np.abs(g[:, 1:] - g[:, :-1]).mean()
    inner_y = np.abs(g[1:] - g[:-1]).mean()
    seam_x = np.abs(g[:, 0] - g[:, -1]).mean()
    seam_y = np.abs(g[0] - g[-1]).mean()
    return round(float(seam_x / inner_x), 2), round(float(seam_y / inner_y), 2)


def finish_tile(rgb, size=256, grout_px=2):
    """缩到 256，并把四边各 grout_px 像素刷成统一的缝色，保证无缝。"""
    rgb = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
    g = A.hex2rgb(TILE_PAL[0])
    rgb[:grout_px] = g
    rgb[-grout_px:] = g
    rgb[:, :grout_px] = g
    rgb[:, -grout_px:] = g
    return rgb


def do_tile(meta):
    raw = A.load_rgb(RAW / 'tile_ground_stone.png')
    h, w, _ = raw.shape
    snapped = A.snap_palette(raw, TILE_PAL, 1.0)
    before = seam_score(cv2.resize(raw, (256, 256), interpolation=cv2.INTER_AREA))
    # A：整张图当一块瓦片（一块里有 2×2 四块石板，每块显示 64px）
    tile = finish_tile(snapped)
    A.save_rgba(OUT / 'tiles/ground_stone.png', tile, np.ones(tile.shape[:2], np.float32))
    after = seam_score(tile)
    meta['tile_ground_stone'] = dict(path='art/tiles/ground_stone.png', raw='raw/art/tile_ground_stone.png', width=256,
                                     height=256, displayHeight=128, seam_before=before, seam_after=after)
    print(f'tile_ground_stone      256x256  接缝比 处理前 {before} → 处理后 {after}')
    # B：四块石板各自成一块瓦片（每块显示 128px），代码可以随机混铺
    names = ['ground_slab_a', 'ground_slab_b', 'ground_slab_c', 'ground_plate_pipe']
    quads = [(0, 0), (1, 0), (0, 1), (1, 1)]
    for name, (qx, qy) in zip(names, quads):
        q = snapped[qy * h // 2:(qy + 1) * h // 2, qx * w // 2:(qx + 1) * w // 2]
        t = finish_tile(q, grout_px=3)
        A.save_rgba(OUT / f'tiles/{name}.png', t, np.ones(t.shape[:2], np.float32))
        meta[f'tile_{name}'] = dict(path=f'art/tiles/{name}.png', raw='raw/art/tile_ground_stone.png', width=256,
                                    height=256, displayHeight=128, seam_after=seam_score(t))
    print('tile_ground_slab_a/b/c + tile_ground_plate_pipe  各 256x256（同一张原图切出来的四块）')


# ---------------------------------------------------------------- 刀光
def slash_canvas_size():
    r = SLASH_RADIUS * A.SRC_SCALE
    return int(r * 1.3) // 2 * 2, int(2 * r * math.sin(math.radians(SLASH_HALF_ANGLE)) * 1.12) // 2 * 2


def main_component(alpha):
    n, lab, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.5).astype(np.uint8), connectivity=8)
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = stats[i, :4]
    return (lab == i), (x, y, x + w, y + h)


def fit_slash(rgb, alpha, scale, ref_box):
    """按给定缩放处理一帧刀光，并按参考框（完整那一帧的主体框，原图坐标）摆到画布上：
    主体最右端落在判定半径上，上下尖端的中点落在画布中线。锚点 = 扇形圆心 = 画布左边中点。"""
    cw, ch = slash_canvas_size()
    r_src = SLASH_RADIUS * A.SRC_SCALE
    rgb = A.snap_palette(rgb, SLASH_PAL, 1.0)
    have = A.measure_outline(rgb, alpha)
    extra = max(0.0, A.OUTLINE_DISPLAY_PX * A.SRC_SCALE / scale - have)
    p = int(math.ceil(extra)) + 4
    rgb, alpha = A.pad(rgb, alpha, p)
    rgb, alpha = A.add_outline(rgb, alpha, extra)
    rx0, ry0, rx1, ry1 = [v + p for v in ref_box]
    H, W = alpha.shape
    size = (round(W * scale), round(H * scale))
    rgb, alpha = A.resize_rgba(rgb, alpha, size=size)
    x = round(r_src - rx1 * scale)
    y = round(ch / 2 - (ry0 + ry1) / 2 * scale)
    c_rgb, c_a = A.place_on_canvas(rgb, alpha, cw, ch, x, y)
    return c_rgb, c_a, dict(raw_outline_px=round(have, 1), added_outline_px=round(extra, 1), scale=round(scale, 4))


def slash_scale(box):
    chord = 2 * SLASH_RADIUS * A.SRC_SCALE * math.sin(math.radians(SLASH_HALF_ANGLE))
    return chord / (box[3] - box[1])


def do_slash(meta):
    cw, ch = slash_canvas_size()
    # 单张（关键帧）
    raw_name = 'vfx_slash_sweep_shallow.png'
    rgb, alpha, how = A.cutout(RAW / raw_name)
    _, box = main_component(alpha)
    s = slash_scale(box)
    c_rgb, c_a, info = fit_slash(rgb, alpha, s, box)
    A.save_rgba(OUT / 'vfx/slash_sweep_key.png', c_rgb, c_a)
    aspect = (box[2] - box[0]) / (box[3] - box[1])
    meta['vfx_slash_sweep_key'] = dict(path='art/vfx/slash_sweep_key.png', raw=f'raw/art/{raw_name}', cutout=how, width=cw,
                                       height=ch, displayHeight=ch // 2, origin=[0, 0.5], main_aspect=round(aspect, 2), **info)
    print(f'vfx_slash_sweep_key    {cw}x{ch}  主体宽高比 {aspect:.2f}（150° 扇形的理想值约 0.4）')

    # 4 帧精灵条
    raw_name = 'vfx_slash_sweep_shallow_strip.png'
    rgb, alpha, how = A.cutout(RAW / raw_name)
    masks, straddle = A.split_cells(alpha, 4)
    frames = [(rgb, alpha * m) for m in masks]
    boxes = [A.bbox(a) for _, a in frames]
    full = int(np.argmax([(b[3] - b[1]) * (b[2] - b[0]) for b in boxes]))
    _, fbox = main_component(frames[full][1])
    s = slash_scale(fbox)
    cell = alpha.shape[1] / 4
    sheet_rgb = np.zeros((ch, cw * 4, 3), np.float32)
    sheet_a = np.zeros((ch, cw * 4), np.float32)
    for i, (f_rgb, f_a) in enumerate(frames):
        # 各帧在自己格子里的位置照原样保留：参考框 = 完整帧的框平移到这一格
        shift = (i - full) * cell
        ref = (fbox[0] + shift, fbox[1], fbox[2] + shift, fbox[3])
        c_rgb, c_a, info = fit_slash(f_rgb, f_a, s, ref)
        sheet_rgb[:, i * cw:(i + 1) * cw] = c_rgb
        sheet_a[:, i * cw:(i + 1) * cw] = c_a
    A.save_rgba(OUT / 'vfx/slash_sweep.png', sheet_rgb, sheet_a)
    meta['vfx_slash_sweep'] = dict(path='art/vfx/slash_sweep.png', raw=f'raw/art/{raw_name}', cutout=how, frameWidth=cw,
                                   frameHeight=ch, frames=4, fps=24, displayHeight=ch // 2, origin=[0, 0.5],
                                   full_frame=full, straddling_blobs=straddle, **info)
    print(f'vfx_slash_sweep        4 帧 × {cw}x{ch}  {how}  完整帧 = 第 {full + 1} 帧  跨格的块 {straddle}')

    # 备选：第一版「深弯月」（约 240°，和 150° 扇形判定对不上）。只抠图缩放，放 review 给 Jacky 看形状
    review = ROOT / 'review' / '美术样张'
    for raw_name, name in [('vfx_slash_sweep.png', '备选_刀光_深弯月.png'), ('vfx_slash_sweep_strip.png', '备选_刀光_深弯月_4帧.png')]:
        rgb, alpha, how = A.cutout(RAW / raw_name)
        rgb = A.snap_palette(rgb, SLASH_PAL, 1.0)
        b = A.bbox(alpha)
        rgb, alpha = A.crop(rgb, alpha, b, pad=12)
        rgb, alpha = A.resize_rgba(rgb, alpha, scale=444 / (b[3] - b[1]))
        A.save_rgba(review / name, rgb, alpha)
    meta.pop('vfx_slash_deep', None)
    meta.pop('vfx_slash_deep_key', None)


# ---------------------------------------------------------------- 跑步精灵条
def upper_center_x(alpha, frac=0.45):
    ys, xs = np.where(alpha > 0.5)
    y0, y1 = ys.min(), ys.max()
    sel = ys < y0 + (y1 - y0) * frac
    return float(xs[sel].mean())


def process_run(key, raw_name, cols, rows, out_rel, display_h=96):
    rgb, alpha, how = A.cutout(RAW / raw_name)
    masks, straddle = A.split_cells(alpha, cols, rows)
    n = cols * rows
    frames, raw_stats = [], []
    cell_w, cell_h = alpha.shape[1] / cols, alpha.shape[0] / rows
    for i, m in enumerate(masks):
        a = alpha * m
        b = A.bbox(a)
        f_rgb, f_a = A.crop(rgb, a, b)
        frames.append((f_rgb, f_a))
        raw_stats.append(dict(w=int(b[2] - b[0]), h=int(b[3] - b[1]),
                              bottom_in_cell=round(float(b[3] - (i // cols) * cell_h), 1),
                              left_in_cell=round(float(b[0] - (i % cols) * cell_w), 1)))
    max_h = max(s['h'] for s in raw_stats)
    have = float(np.median([A.measure_outline(f, a) for f, a in frames]))
    target = display_h * A.SRC_SCALE
    s0 = target / max_h
    extra = max(0.0, A.OUTLINE_DISPLAY_PX * A.SRC_SCALE / s0 - have)
    scale = target / (max_h + 2 * extra)
    out = []
    for f_rgb, f_a in frames:
        core = find_core(f_rgb, f_a)
        r, a, info = A.fit_sprite(f_rgb, f_a, display_h, KNIGHT_PAL, scale_override=scale,
                                  extra=core if core is not None else np.zeros_like(f_a))
        out.append((r, a, info.pop('extra'), info))
    # 对齐：上半身（头盔 + 肩）质心对到同一条竖线，脚底对到同一条横线
    ups = [upper_center_x(a) for _, a, _, _ in out]
    feet = [A.body_anchor_x(a) for _, a, _, _ in out]
    feet_off = float(np.mean([f - u for f, u in zip(feet, ups)]))   # 身体锚点相对上半身中心的平均偏移
    left = max(u + feet_off for u in ups)                             # 锚点左边最多要多少像素
    right = max(a.shape[1] - (u + feet_off) for (_, a, _, _), u in zip(out, ups))
    half = int(math.ceil(max(left, right))) + 2
    half += half % 2
    fw = half * 2
    fh = max(a.shape[0] for _, a, _, _ in out) + 4
    fh += fh % 2
    sheet_rgb = np.zeros((fh, fw * n, 3), np.float32)
    sheet_a = np.zeros((fh, fw * n), np.float32)
    sheet_core = np.zeros((fh, fw * n), np.float32)
    for i, ((r, a, c, info), u) in enumerate(zip(out, ups)):
        x = int(round(half - (u + feet_off)))
        y = fh - 2 - a.shape[0]
        c_rgb, c_a = A.place_on_canvas(r, a, fw, fh, x, y)
        sheet_rgb[:, i * fw:(i + 1) * fw] = c_rgb
        sheet_a[:, i * fw:(i + 1) * fw] = c_a
        sheet_core[:, i * fw:(i + 1) * fw] = A.place_on_canvas(np.zeros_like(r), c, fw, fh, x, y)[1]
    A.save_rgba(RAW / out_rel, sheet_rgb, sheet_a)
    core_rel = out_rel.replace('.png', '_core.png')
    A.save_rgba(RAW / core_rel, np.full_like(sheet_rgb, 255.0), sheet_core)
    core_found = [bool(c.sum() > 20) for _, _, c, _ in out]
    rec = dict(file=f'raw/art/{out_rel}', core_file=f'raw/art/{core_rel}', raw=f'raw/art/{raw_name}', cutout=how,
               frameWidth=fw, frameHeight=fh, frames=n, fps=12, displayHeight=fh // 2,
               origin=[0.5, round((fh - 2 - FOOT_INSET) / fh, 3)], scale=round(scale, 4), layout=f'{cols}x{rows}',
               raw_frame_stats=raw_stats, straddling_blobs=straddle, core_found=core_found,
               raw_outline_px=round(have, 1), added_outline_px=round(extra, 1))
    print(f'{key:22s} {n} 帧 × {fw}x{fh}  {how}  原图帧高 {[s["h"] for s in raw_stats]}  核心识别 {core_found}')
    return rec


def do_run(meta):
    for key, raw_name, cols, rows in [('run_strip_v1', 'knight_run_strip.png', 6, 1),
                                      ('run_strip_v2', 'knight_run_strip_v2.png', 6, 1),
                                      ('run_grid_v1', 'knight_run_grid.png', 3, 2),
                                      ('run_grid_v2', 'knight_run_grid_v2.png', 3, 2)]:
        if (RAW / raw_name).exists():
            meta[key] = process_run(key, raw_name, cols, rows, f'_tests/{key}.png')


STEPS = dict(knight=do_knight, enemy=do_enemy, tile=do_tile, slash=do_slash, run=do_run)

if __name__ == '__main__':
    todo = sys.argv[1:] or list(STEPS)
    meta = load_meta()
    for t in todo:
        STEPS[t](meta)
    save_meta(meta)

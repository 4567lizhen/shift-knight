"""拼给 Jacky 看的总览图和场上示意。

    python tools/art/make_overview.py

输出到 review/美术样张/：
  总览.png                 所有样张 + 1280×720 场上示意 + 动画一致性
  场上效果_骑士A/B/C.png    三个骑士方案各一张 1280×720 示意（游戏里的实际大小）
  单张_*.png               每个样张处理好的透明底图（和 public/assets/art/ 里的是同一份）
"""
import json
import math
import random
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib as A  # noqa: E402
from process_samples import META, OUT, RAW, ROOT  # noqa: E402

REVIEW = ROOT / 'review' / '美术样张'
ASSETS = ROOT / 'public' / 'assets'
BG = (34, 30, 38)
YELLOW = (255, 210, 63)
WHITE = (240, 240, 240)
DIM = (175, 172, 180)
HEAT = [(255, 178, 56), (255, 74, 28), (255, 255, 255)]        # 规范：#FFB238 → #FF4A1C → #FFFFFF
KNIGHT_NAMES = dict(a='A · 重装活塞骑士', b='B · 竞速骑士', c='C · 变速箱骑士')
KNIGHT_DESC = dict(a='桶盔 + 大肩甲 + 背后双排气管。最敦实，剪影最大。',
                   b='流线尖盔 + 白色腰布 + 长剑。最瘦最快，剪影最小。',
                   c='锅炉身 + 圆盔 + 背后齿轮和换挡杆。最扣「换挡」主题。')


def font(size, bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc', size)


def sprite(meta_key, meta, frame=None):
    m = meta[meta_key]
    rgb, a = A.load_rgba(ASSETS / m['path'])
    if frame is not None:
        fw = m['frameWidth']
        rgb, a = rgb[:, frame * fw:(frame + 1) * fw], a[:, frame * fw:(frame + 1) * fw]
    return rgb, a, m


def scaled(rgb, a, s):
    if s == 1:
        return rgb, a
    return A.resize_rgba(rgb, a, scale=s)


def tint_core(rgb, a, core_path, color):
    """把核心蒙版乘上热量色盖回去（等于游戏里代码着色的效果）。"""
    c_rgb, c_a = A.load_rgba(ASSETS / core_path)
    out = rgb.copy()
    col = np.array(color, np.float32)
    out = out * (1 - c_a[..., None]) + col * c_a[..., None]
    return out


def shadow(canvas, cx, cy, rx, ry, strength=0.36):
    x0, x1 = int(max(0, cx - rx - 2)), int(min(canvas.shape[1], cx + rx + 2))
    y0, y1 = int(max(0, cy - ry - 2)), int(min(canvas.shape[0], cy + ry + 2))
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1]
    d = ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2
    m = np.clip((1.0 - d) * 5, 0, 1) * strength
    canvas[y0:y1, x0:x1] *= (1 - m[..., None])


def draw_at(canvas, rgb, a, m, x, y, flip=False, with_shadow=True, shadow_scale=1.0):
    """按 manifest 的锚点把精灵画到 (x, y)（画布像素）。rgb/a 已经缩到画布的比例。"""
    h, w = a.shape
    ox, oy = m['origin']
    if flip:
        rgb, a = rgb[:, ::-1], a[:, ::-1]
        ox = 1 - ox
    if with_shadow:
        shadow(canvas, x, y, w * 0.30 * shadow_scale, max(4, w * 0.085 * shadow_scale))
    A.over(canvas, rgb, a, int(round(x - ox * w)), int(round(y - oy * h)))


# ---------------------------------------------------------------- 地面
def ground(w, h, mode='mix', seed=7, scale=0.5):
    """mode='single'：一张 2×2 石板瓦片反复平铺；mode='mix'：四块单石板瓦片加权随机铺（铁板铜管少量）。"""
    t = int(256 * scale)
    out = np.zeros((h, w, 3), np.float32)
    if mode == 'single':
        tile = cv2.resize(A.load_rgb(OUT / 'tiles/ground_stone.png'), (t, t), interpolation=cv2.INTER_AREA)
        for y in range(0, h, t):
            for x in range(0, w, t):
                out[y:y + t, x:x + t] = tile[:min(t, h - y), :min(t, w - x)]
        return out
    names = ['ground_slab_a', 'ground_slab_b', 'ground_slab_c', 'ground_plate_pipe']
    tiles = [cv2.resize(A.load_rgb(OUT / f'tiles/{n}.png'), (t, t), interpolation=cv2.INTER_AREA) for n in names]
    rnd = random.Random(seed)
    for y in range(0, h, t):
        for x in range(0, w, t):
            i = rnd.choices([0, 1, 2, 3], weights=[5, 5, 5, 1])[0]
            tile = tiles[i]
            k = rnd.randrange(4) if i < 3 else 0          # 纯石板随机转 90°，重复感更弱
            tile = np.rot90(tile, k).copy()
            out[y:y + t, x:x + t] = tile[:min(t, h - y), :min(t, w - x)]
    return out


def orb(canvas, x, y, r=10):
    """能量球占位（代码画的青色菱形，不是本批样张）。"""
    pts = np.array([[x, y - r], [x + r * 0.8, y], [x, y + r], [x - r * 0.8, y]], np.int32)
    u8 = np.clip(canvas, 0, 255).astype(np.uint8)
    cv2.fillPoly(u8, [pts], (46, 242, 208), lineType=cv2.LINE_AA)
    cv2.polylines(u8, [pts], True, (26, 20, 32), 2, lineType=cv2.LINE_AA)
    canvas[:] = u8


# ---------------------------------------------------------------- 1280×720 场上示意
def mock(meta, knight='a', ground_mode='mix', seed=11, custom=None, slash=True):
    """custom=(rgb, alpha, {'origin': [x, y]})：换成任意一张源图尺寸的骑士精灵；slash=False 不画刀光。"""
    W, H = 1280, 720
    cv = ground(W, H, ground_mode)
    rnd = random.Random(seed)
    kx, ky = 610, 400
    things = []   # (y, 画的函数)
    rat_rgb, rat_a, rat_m = sprite('enemy_cog_rat', meta)
    gob_rgb, gob_a, gob_m = sprite('enemy_rivet_goblin', meta)
    rat = scaled(rat_rgb, rat_a, 0.5)
    gob = scaled(gob_rgb, gob_a, 0.5)
    # 鼠群：主要从右前方涌来，另有几只包抄
    pts = []
    for _ in range(400):
        if len(pts) >= 34:
            break
        if rnd.random() < 0.7:
            ang = rnd.uniform(-0.9, 0.9)
            dist = rnd.uniform(120, 520)
        else:
            ang = rnd.uniform(0, 2 * math.pi)
            dist = rnd.uniform(200, 560)
        x, y = kx + math.cos(ang) * dist, ky + math.sin(ang) * dist * 0.75
        if not (30 < x < W - 30 and 60 < y < H - 20):
            continue
        if any((x - px) ** 2 + ((y - py) * 1.6) ** 2 < 62 ** 2 for px, py, _ in pts):
            continue
        pts.append((x, y, 'rat'))
    gobs = [(980, 250), (1090, 470), (860, 600), (240, 220), (330, 590), (1150, 150)]
    for x, y in gobs:
        pts = [p for p in pts if (p[0] - x) ** 2 + ((p[1] - y) * 1.5) ** 2 > 80 ** 2]
        pts.append((x, y, 'gob'))
    for x, y, kind in pts:
        s, m = (rat, rat_m) if kind == 'rat' else (gob, gob_m)
        things.append((y, lambda c, s=s, m=m, x=x, y=y: draw_at(c, s[0], s[1], m, x, y, flip=x > kx)))
    # 骑士
    if custom is not None:
        k_rgb, k_a, k_m = custom
    else:
        k_rgb, k_a, k_m = sprite(f'knight_pose_{knight}', meta)
        k_rgb = tint_core(k_rgb, k_a, k_m['core']['path'], HEAT[0])
    kn = scaled(k_rgb, k_a, 0.5)
    things.append((ky, lambda c: draw_at(c, kn[0], kn[1], k_m, kx, ky)))
    for y, fn in sorted(things, key=lambda t: t[0]):
        fn(cv)
    if slash:
        # 横扫刀光：圆心在骑士身体中间（锚点往上 34px），朝右偏下一点，盖在最上层
        s_rgb, s_a, s_m = sprite('vfx_slash_sweep', meta, frame=1)
        sl = scaled(s_rgb, s_a, 0.5)
        ang = 12
        hh, ww = sl[1].shape
        M = cv2.getRotationMatrix2D((0, hh / 2), -ang, 1.0)
        big = (ww + 60, hh + 120)
        M[1, 2] += 60
        pm = cv2.warpAffine(sl[0] * sl[1][..., None], M, big, flags=cv2.INTER_LINEAR)
        ra = cv2.warpAffine(sl[1], M, big, flags=cv2.INTER_LINEAR)
        A.over(cv, pm / np.maximum(ra, 1e-4)[..., None], ra, kx, int(ky - 34 - hh / 2 - 60))
    # 几颗能量球占位
    for x, y in [(455, 470), (492, 418), (430, 388), (520, 520), (700, 250)]:
        orb(cv, x, y)
    return cv


# ---------------------------------------------------------------- 总览
class Sheet:
    def __init__(self, w, h):
        self.arr = np.zeros((h, w, 3), np.float32)
        self.arr[:] = BG
        self.texts = []

    def text(self, xy, s, size=18, color=WHITE, bold=False):
        self.texts.append((xy, s, size, color, bold))

    def paste(self, rgb, x, y):
        h, w, _ = rgb.shape
        self.arr[y:y + h, x:x + w] = rgb

    def frame(self, x, y, w, h, color=(70, 64, 78)):
        u8 = np.clip(self.arr, 0, 255).astype(np.uint8)
        cv2.rectangle(u8, (x, y), (x + w, y + h), color, 2)
        self.arr[:] = u8

    def render(self):
        im = A.to_pil(self.arr)
        d = ImageDraw.Draw(im)
        for xy, s, size, color, bold in self.texts:
            d.text(xy, s, font=font(size, bold), fill=color)
        return im


def showcase(meta_key, meta, zoom, pad=28, frame=None, core_color=None, min_w=0):
    """一块地面 + 放大的精灵，返回 RGB 图。zoom 是相对「游戏里实际大小」的倍数。"""
    rgb, a, m = sprite(meta_key, meta, frame)
    if core_color is not None and m.get('core'):
        rgb = tint_core(rgb, a, m['core']['path'], core_color)
    rgb, a = scaled(rgb, a, zoom / 2)
    h, w = a.shape
    cw, ch = max(min_w, w + pad * 2), h + pad * 2
    g = ground(cw, ch, 'mix', seed=3, scale=zoom / 2)
    draw_at(g, rgb, a, m, cw / 2 + (m['origin'][0] - 0.5) * w, pad + m['origin'][1] * h)
    return g


def build(meta):
    W = 2760
    S = Sheet(W, 4040)
    S.text((40, 26), 'SHIFT KNIGHT · 第一批风格样张', 44, YELLOW, True)
    S.text((42, 90), '2026-11-10 · 全部由 Codex 内置 image_gen 出图，脚本抠图 / 套色板 / 统一描边 / 缩到显示尺寸 ×2。'
                     '大图是放大 3 倍看细节，小图是游戏里的实际大小。', 20, DIM)

    # ---- 1. 骑士三方案 ----
    y0 = 150
    S.text((40, y0), '① 骑士：三个方案选一个', 30, YELLOW, True)
    S.text((480, y0 + 8), '都是同一套色板（金 / 暗金 / 白钢 / 近黑描边），胸口的白色动力核心由代码按热量着色（下面小图：低热 → 高热 → 过热）', 19, DIM)
    cw = 880
    for i, v in enumerate('abc'):
        x = 40 + i * (cw + 20)
        g = showcase(f'knight_pose_{v}', meta, 3, pad=40, min_w=540)
        g = g[:400] if g.shape[0] > 400 else g
        S.paste(g, x, y0 + 56)
        # 实际大小 ×3 个热量色
        gx = x + g.shape[1] + 14
        small = ground(cw - g.shape[1] - 14, 400, 'mix', seed=5 + i)
        k_rgb, k_a, k_m = sprite(f'knight_pose_{v}', meta)
        for j, col in enumerate(HEAT):
            t = tint_core(k_rgb, k_a, k_m['core']['path'], col)
            s_rgb, s_a = scaled(t, k_a, 0.5)
            draw_at(small, s_rgb, s_a, k_m, small.shape[1] / 2, 118 + j * 124)
        S.paste(small, gx, y0 + 56)
        S.text((x, y0 + 466), KNIGHT_NAMES[v], 26, WHITE, True)
        S.text((x, y0 + 504), KNIGHT_DESC[v], 18, DIM)
        S.text((gx + 8, y0 + 62), '实际大小', 15, YELLOW)

    # ---- 2. 敌人 / 瓦片 / 刀光 ----
    y1 = y0 + 580
    S.text((40, y1), '② 敌人：齿轮鼠、铆钉哥布林', 30, YELLOW, True)
    x = 40
    for key, name, desc in [('enemy_cog_rat', '齿轮鼠 cog_rat', '小怪，显示高 56px。冷灰钢 + 深灰毛 + 毒绿眼。'),
                            ('enemy_rivet_goblin', '铆钉哥布林 rivet_goblin', '中怪，显示高 88px。橄榄灰皮肤 + 铆钉钢板 + 毒绿罐。')]:
        g = showcase(key, meta, 3, pad=36)
        S.paste(g, x, y1 + 56)
        rgb, a, m = sprite(key, meta)
        sm = ground(190, g.shape[0], 'mix', seed=9)
        s_rgb, s_a = scaled(rgb, a, 0.5)
        draw_at(sm, s_rgb, s_a, m, 95, g.shape[0] / 2 + 30)
        S.paste(sm, x + g.shape[1] + 10, y1 + 56)
        S.text((x + g.shape[1] + 18, y1 + 62), '实际大小', 15, YELLOW)
        S.text((x, y1 + 66 + g.shape[0]), name, 24, WHITE, True)
        S.text((x, y1 + 100 + g.shape[0]), desc, 18, DIM)
        x += g.shape[1] + 10 + 190 + 30

    # 地面瓦片
    tx = x + 10
    S.text((tx, y1), '③ 地面瓦片（128×128 显示，可无缝平铺）', 30, YELLOW, True)
    tile = A.load_rgb(OUT / 'tiles/ground_stone.png')
    S.paste(tile, tx, y1 + 56)
    S.text((tx, y1 + 56 + 262), '瓦片本体（源图 256）', 16, DIM)
    single = ground(512, 384, 'single')
    mix = ground(512, 384, 'mix', seed=21)
    S.paste(single, tx + 280, y1 + 56)
    S.paste(mix, tx + 280 + 528, y1 + 56)
    S.text((tx + 280, y1 + 56 + 390), '铺法 1：同一张反复铺。铜管每 128px 出现一次，像墙纸。', 17, DIM)
    S.text((tx + 280 + 528, y1 + 56 + 390), '铺法 2：把四块石板拆成四张瓦片随机铺，铜管铁板偶尔出现。', 17, DIM)
    S.text((tx + 280 + 528, y1 + 56 + 416), '（下面的场上示意用的是铺法 2）', 17, YELLOW)

    # ---- 3. 刀光 ----
    y2 = y1 + 560
    S.text((40, y2), '④ 刀光：横扫（2 档，150° 扇形，半径 115）', 30, YELLOW, True)
    S.text((760, y2 + 8), '素材是白 + 浅灰，颜色由代码染；4 帧约 0.17 秒。左边圆点是骑士位置（扇形圆心）。', 19, DIM)
    s_rgb, s_a, s_m = sprite('vfx_slash_sweep', meta, frame=0)
    fw, fh = s_m['frameWidth'], s_m['frameHeight']
    panel = np.zeros((fh // 2 + 20, 5 * (fw // 2 + 16) + 2 * (fw // 2 + 16) + 60, 3), np.float32)
    panel[:] = (74, 69, 53)
    px = 10
    for f in range(4):
        rgb, a, _ = sprite('vfx_slash_sweep', meta, frame=f)
        rgb, a = scaled(rgb, a, 0.5)
        A.over(panel, rgb, a, px, 10)
        cv2.circle(panel, (px, 10 + a.shape[0] // 2), 5, (255, 210, 63), -1, lineType=cv2.LINE_AA)
        px += fw // 2 + 16
    k_rgb, k_a, _ = sprite('vfx_slash_sweep_key', meta)
    k_rgb, k_a = scaled(k_rgb, k_a, 0.5)
    px += 20
    A.over(panel, k_rgb, k_a, px, 10)
    key_x = px
    px += fw // 2 + 36
    full_rgb, full_a, _ = sprite('vfx_slash_sweep', meta, frame=1)
    full_rgb, full_a = scaled(full_rgb, full_a, 0.5)
    tint_x = px
    for col in HEAT[:2]:
        A.over(panel, full_rgb * (np.array(col, np.float32) / 255.0), full_a, px, 10)
        px += fw // 2 + 16
    S.paste(panel, 40, y2 + 56)
    S.text((48, y2 + 60 + fh // 2 + 22), '4 帧精灵条（一次出图）：起 → 满 → 散 → 收', 18, DIM)
    S.text((40 + key_x, y2 + 60 + fh // 2 + 22), '单张关键帧（带碎片）', 18, DIM)
    S.text((40 + tint_x, y2 + 60 + fh // 2 + 22), '代码染色示意：低热橙 / 高热红', 18, DIM)
    # 备选深弯月
    dx = 40 + panel.shape[1] + 40
    d_rgb, d_a = A.load_rgba(REVIEW / '备选_刀光_深弯月.png')
    d_rgb, d_a = scaled(d_rgb, d_a, 0.5)
    dp = np.zeros((fh // 2 + 20, d_a.shape[1] + 30, 3), np.float32)
    dp[:] = (74, 69, 53)
    A.over(dp, d_rgb, d_a, 15, (dp.shape[0] - d_a.shape[0]) // 2)
    S.paste(dp, dx, y2 + 56)
    S.text((dx, y2 + 60 + fh // 2 + 22), '备选：第一版「深弯月」', 18, DIM)
    S.text((dx, y2 + 60 + fh // 2 + 46), '弧度约 240°，比判定范围大，没采用', 16, DIM)
    # 描边粗细对比
    ox = dx + dp.shape[1] + 50
    S.text((ox, y2 + 56), '描边粗细：规范写「显示 4px」', 22, WHITE, True)
    S.text((ox, y2 + 88), '左：统一 4px（本批样张）    右：按体型缩（鼠 2.5px）。上排放大 3 倍，下排实际大小', 17, DIM)
    cmp_img = REVIEW / '_描边对比.png'
    if cmp_img.exists():
        c = A.load_rgb(cmp_img)
        S.paste(c, ox, y2 + 120)

    # ---- 4. 场上示意 ----
    y3 = y2 + 56 + fh // 2 + 110
    S.text((40, y3), '⑤ 场上效果示意（1280×720，实际像素）', 30, YELLOW, True)
    S.text((690, y3 + 8), '用样张拼的静态图，不是游戏截图。骑士 A 在中间出横扫，34 只齿轮鼠 + 6 只哥布林；青色菱形是能量球占位，阴影是代码画的。', 19, DIM)
    m_a = mock(meta, 'a')
    S.paste(m_a, 40, y3 + 56)
    S.frame(40, y3 + 56, 1280, 720)
    for i, v in enumerate('bc'):
        mm = mock(meta, v)
        crop = mm[400 - 215:400 + 135, 610 - 340:610 + 340]
        yy = y3 + 56 + i * 372
        S.paste(crop, 1360, yy)
        S.frame(1360, yy, crop.shape[1], crop.shape[0])
        S.text((1372, yy + 8), f'换成骑士 {v.upper()}（局部，实际像素）', 18, YELLOW, True)
    # 右侧：单瓦片铺法的同一画面
    ms = mock(meta, 'a', ground_mode='single')
    crop = ms[400 - 215:400 + 135, 610 - 340:610 + 340]
    S.paste(crop, 2060, y3 + 56)
    S.frame(2060, y3 + 56, crop.shape[1], crop.shape[0])
    S.text((2072, y3 + 64), '对照：地面用铺法 1（同一张反复铺）', 18, YELLOW, True)
    S.text((2060, y3 + 56 + 372 + 8), '要 Jacky 拍板的：', 26, YELLOW, True)
    asks = ['1. 骑士选 A / B / C 哪个（或者说哪里要改）',
            '2. 敌人这个画法行不行（鼠、哥布林）',
            '3. 地面：铺法 1 还是铺法 2；石板缝要不要再淡一点',
            '4. 刀光：白色素材 + 代码按热量染色，可以吗',
            '5. 描边：统一 4px，还是小怪细一点',
            '6. 跑步动画：按「一次出整条 + 轻微补间」量产，可以吗']
    for i, s in enumerate(asks):
        S.text((2060, y3 + 56 + 372 + 52 + i * 38), s, 21, WHITE)

    # ---- 5. 动画一致性 ----
    y4 = y3 + 56 + 720 + 50
    S.text((40, y4), '⑥ 动画一致性实测（骑士 A）', 30, YELLOW, True)
    cmp_sheet = A.load_rgb(REVIEW / '动画一致性_帧对比.png')
    S.paste(cmp_sheet, 40, y4 + 50)
    yb = y4 + 50 + cmp_sheet.shape[0] + 16
    still = A.load_rgb(REVIEW / '动画对比_三种做法并排_静帧.png')
    S.paste(still, 40, yb)
    tx = 40 + still.shape[1] + 30
    am = json.loads((RAW / '_anim_metrics.json').read_text(encoding='utf8'))
    best = am[am['_best']]
    lines = [('结论', YELLOW, True, 24),
             ('· 一次出整条：4 次出图 4 次都能用，头盔 / 排气管 / 肩甲 / 核心每帧都在。', WHITE, False, 19),
             (f'  上半身相似度 0.80–0.91，角色大小漂移 1–6%（最好的一条：{best["label"]}）。', WHITE, False, 19),
             ('· 6 帧其实只有 3 个姿势：AI 分不清左右腿，4/5/6 帧基本是 1/2/3 帧的重复。', WHITE, False, 19),
             ('· 一张关键姿势 + 补间：零走样，但腿不动，看起来像在滑。', WHITE, False, 19),
             ('· 不同次出图之间相似度只有 0.64–0.79，低于同一条内的 0.80–0.91 → 一个动画的帧必须同一次出。', WHITE, False, 19),
             ('推荐：主角和大怪「一次出整条 + 轻微补间」，多抽几次挑最好的；', YELLOW, True, 20),
             ('      小怪「一张关键姿势 + 补间」。动起来的效果看同目录的 GIF。', YELLOW, True, 20)]
    yy = yb + 46
    for s, col, bold, size in lines:
        S.text((tx, yy), s, size, col, bold)
        yy += size + 16
    end = yb + still.shape[0] + 40
    im = S.render().crop((0, 0, W, end))
    return im, m_a


def outline_compare(meta):
    """小怪描边粗细对比：统一 4px vs 按体型缩。只做图给人看，不改素材。放大 3 倍 + 实际大小各一份。"""
    import process_samples as P
    rgb, alpha, _ = A.cutout(RAW / 'enemy_cog_rat.png')
    g = ground(640, 230, 'mix', seed=2, scale=1.5)
    small = ground(640, 80, 'mix', seed=4)
    for i, px in enumerate([4, 2.5]):
        r, a, _ = A.fit_sprite(rgb, alpha, 56, P.RAT_PAL, outline_display_px=px)
        big = scaled(r, a, 1.5)
        A.over(g, big[0], big[1], 30 + i * 320, 230 - big[1].shape[0] - 24)
        sm = scaled(r, a, 0.5)
        for j in range(3):
            A.over(small, sm[0], sm[1], 20 + i * 320 + j * 92, 80 - sm[1].shape[0] - 8)
    A.to_pil(np.vstack([g, small])).save(REVIEW / '_描边对比.png')


if __name__ == '__main__':
    REVIEW.mkdir(parents=True, exist_ok=True)
    meta = json.loads(META.read_text(encoding='utf8'))
    outline_compare(meta)
    im, m_a = build(meta)
    im.save(REVIEW / '总览.png')
    for v in 'abc':
        A.to_pil(mock(meta, v)).save(REVIEW / f'场上效果_骑士{v.upper()}.png')
    # 单张透明底样张也放一份到 review，方便直接点开看
    names = {'knight_pose_a': '单张_骑士A.png', 'knight_pose_b': '单张_骑士B.png', 'knight_pose_c': '单张_骑士C.png',
             'enemy_cog_rat': '单张_齿轮鼠.png', 'enemy_rivet_goblin': '单张_铆钉哥布林.png',
             'tile_ground_stone': '单张_地面瓦片.png', 'vfx_slash_sweep': '单张_刀光横扫_4帧.png',
             'vfx_slash_sweep_key': '单张_刀光横扫_关键帧.png'}
    for k, n in names.items():
        shutil.copyfile(ASSETS / meta[k]['path'], REVIEW / n)
    print('总览', im.size)

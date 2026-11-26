"""骑士 v2：贴图按「身体部位 × 材质」重新配色，让各部位颜色分开、明暗拉开（2026-11-26 Jacky：新模型全身颜色太统一，糊成一团）。

    python tools/knight_v2_recolor.py <模型自带贴图> <knight_v2_zones.py 导出的 json> <输出 png> [块号,块号=角色 ...]

    角色：lens（护目镜片 → 深色，像旧骑士的眼洞）、rim（镜框 → 深铁灰）、accent（耳罩之类 → 橙色点缀）。
    块号用「编号贴图」认：给每个 UV 块涂一个编码色，knight_v2_render.py --flat --tex 渲一张，读画面上的颜色就知道是哪一块。
    knight_v2_tripo_rigged.glb（11-26 那版）：87,201=lens 86,202=rim 88,89,211,212=accent

1. 把每个三角面按 UV 画回贴图，得到每个贴图像素属于哪个部位、哪个 UV 块。
2. 每个像素按颜色分材质：亮（白发）/ 钢 / 黄铜（橙）/ 深色（线和暗缝）/ 皮革（其余）。
3. 按 PLAN 换成该部位该材质的颜色；贴图里烘进去的明暗只留一点起伏（REL_GAMMA），不然缩小后满身噪点。
4. 头上再细分：没有黄铜、白色占两成以上的 UV 块是头发（发丝间的深色线压成浅灰，缩小后不出黑白噪点）；
   黄铜占得多的 UV 块是面具（改棕褐，比头发深一档，缩小后脸和头发分得开）。
5. 命令行指定的块按角色上色（镜片、镜框、耳罩），每个模型的块号不一样，要重新认。
颜色是试验值（假设），Jacky 没定。
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

LIGHT, STEEL, BRASS, DARK, LEATHER = range(5)
K = None   # 保留原色
#          亮/白发   钢                黄铜              深色  皮革
PLAN = {
    0: [K, (84, 90, 106), (206, 150, 96), K, (72, 46, 38)],       # 头（不是头发、面具的那些块：耳罩、皮带）
    1: [K, (150, 156, 168), (214, 138, 40), K, (152, 62, 42)],     # 躯干：红棕皮甲 + 橙色点缀
    2: [K, (160, 166, 178), (214, 138, 40), K, (84, 90, 106)],     # 手臂：铁灰
    3: [K, (150, 156, 168), (214, 138, 40), K, (64, 40, 32)],      # 手：深棕手套
    4: [K, (150, 156, 168), (214, 138, 40), K, (52, 46, 58)],      # 腿：深炭色
    5: [K, (176, 182, 194), (242, 150, 30), K, (118, 124, 138)],   # 脚：钢靴 + 橙色轮子
}
HAIR, HAIR_SHADE = (242, 238, 232), (192, 186, 190)
MASK = [K, (84, 90, 106), (206, 150, 96), K, (72, 46, 38)]   # 面具块：钢片铁灰、黄铜 → 棕褐面具
ROLES = {'lens': (34, 34, 46), 'rim': (70, 74, 90), 'accent': (214, 138, 40)}
HAIR_LIGHT_FRAC = 0.20    # 头上的 UV 块白色占比超过这个、黄铜不到 HAIR_BRASS_MAX = 头发
HAIR_BRASS_MAX = 0.03
MASK_BRASS_FRAC = 0.25    # 头上的 UV 块黄铜占比超过这个 = 面具
REL_GAMMA = 0.35          # 原贴图明暗保留多少（0 = 全压平）
REL_CLIP = (0.8, 1.18)


def raster(js, n):
    reg = Image.new('I', (n, n), -1)
    isl = Image.new('I', (n, n), -1)
    dr, di = ImageDraw.Draw(reg), ImageDraw.Draw(isl)
    for t in js['tris']:
        r, k, uv = t[0], t[1], t[2:]
        pts = [(uv[i] * n, (1 - uv[i + 1]) * n) for i in (0, 2, 4)]
        dr.polygon(pts, fill=r)
        di.polygon(pts, fill=k)
    reg, isl = np.asarray(reg).copy(), np.asarray(isl).copy()
    for _ in range(6):   # 块边上没画到的缝往外扩几圈（贴图采样会碰到缝边）
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sr, si = np.roll(reg, (dy, dx), (0, 1)), np.roll(isl, (dy, dx), (0, 1))
            m = (reg < 0) & (sr >= 0)
            reg[m], isl[m] = sr[m], si[m]
    return reg, isl


def classify(tex):
    mx, mn = tex.max(-1), tex.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = tex[..., 0], tex[..., 1], tex[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6
    cls = np.full(mx.shape, LEATHER, np.uint8)
    cls[(s < 0.30) & (mx >= 0.30)] = STEEL
    cls[(s < 0.25) & (mx >= 0.72)] = LIGHT
    cls[(h > 0.06) & (h < 0.16) & (s > 0.55) & (mx > 0.62)] = BRASS
    cls[mx < 0.20] = DARK
    return cls


def main():
    tex_p, zones_p, out_p = sys.argv[1:4]
    src = Image.open(tex_p).convert('RGB')
    tex = np.asarray(src, dtype=np.float64)
    n = tex.shape[0]
    js = json.loads(open(zones_p, encoding='utf-8').read())
    reg, isl = raster(js, n)
    cls = classify(tex / 255)
    lum = tex @ np.array([0.299, 0.587, 0.114])
    out = tex.copy()

    def paint(m, c, tgt):
        mm = m & (cls == c)
        if tgt is None or not mm.any():
            return
        rel = np.clip((lum[mm] / max(lum[mm].mean(), 1)) ** REL_GAMMA, *REL_CLIP)
        out[mm] = np.clip(np.array(tgt)[None, :] * rel[:, None], 0, 255)

    for r, row in PLAN.items():
        for c, tgt in enumerate(row):
            paint(reg == r, c, tgt)
    # 头：按 UV 块分头发 / 面具
    n_hair = n_mask = 0
    head_isl = np.unique(isl[(reg == 0) & (isl >= 0)])
    for k in head_isl:
        m = (isl == k) & (reg == 0)
        if m.sum() < 50:
            continue
        frac = np.bincount(cls[m], minlength=5) / m.sum()
        if frac[LIGHT] > HAIR_LIGHT_FRAC and frac[BRASS] < HAIR_BRASS_MAX:
            out[m & (cls == LIGHT)] = HAIR
            out[m & (cls != LIGHT)] = HAIR_SHADE
            n_hair += 1
        elif frac[BRASS] > MASK_BRASS_FRAC:
            out[m] = tex[m]
            for c, tgt in enumerate(MASK):
                paint(m, c, tgt)
            n_mask += 1
    for arg in sys.argv[4:]:
        ids, role = arg.split('=')
        for k in ids.split(','):
            m = isl == int(k)
            dark = m & (cls == DARK)
            out[m & ~dark] = tex[m & ~dark]
            rel = np.clip((lum[m & ~dark] / max(lum[m & ~dark].mean(), 1)) ** REL_GAMMA, *REL_CLIP)
            out[m & ~dark] = np.clip(np.array(ROLES[role])[None, :] * rel[:, None], 0, 255)
    Image.fromarray(out.astype(np.uint8)).save(out_p)
    print('头发块', n_hair, '面具块', n_mask, '→', out_p)


if __name__ == '__main__':
    main()

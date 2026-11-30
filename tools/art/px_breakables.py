"""可打碎的场景物件 + 爆炸火球（2026-11-25 主线派活 ③，Jacky：「这些油罐和箱子……角色靠近的时候会攻击这些箱子，
这些箱子有他们自己的被击碎的动画……会掉一些机械齿轮这些的」）。

    python tools/art/px_breakables.py [--manifest]

- prop_px_{crate,barrel,gearbox,boiler}_break：64×64 × 6 帧 15 fps，原物件底边中点 = 帧的 (32, 48)（origin [0.5, 0.75]）。
  第 0 帧原物件发白 + 裂缝（裂缝 = 之后碎开的那几条分界线）；1–4 帧上半截切成的碎片各自往外、往上崩再落地，越飞越碎；
  最后一帧 = 底下一截参差的残座 + 几块落地的碎片（比原物件矮一半以上）。木箱带木刺，铁件带铁屑；齿轮箱肚子里弹出小齿轮
  （用灰色击杀碎片 vfx_px_debris 的图，不和能捡的零件混）；油桶、铁罐只画罐体炸裂（火球用 vfx_px_explosion），残座下一圈烧黑。
  碎片是一块块各自动、越来越小，不是整张图平移 / 旋转。
- vfx_px_explosion：80×80 × 7 帧 20 fps，锚点中心。第一帧最大最亮（白芯 → 黄 → 橙 → 红边），之后出洞、碎成几块、越碎越小、
  变暗红烟，不淡出。颜色 = 刀光那套暖色 #ffffff #ffd878 #f8882c #be481a #5e200c。
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PROPS = ROOT / 'public' / 'assets' / 'art' / 'props' / 'px'
FX = ROOT / 'public' / 'assets' / 'art' / 'fx' / 'px'
REVIEW = ROOT / 'review' / '美术样张' / '打碎'
PAL = json.loads((ROOT / 'tools' / 'art' / 'px_palette.json').read_text(encoding='utf-8'))


def hx(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)] + [255], np.uint8)


INK = hx(PAL['base']['ink'][0])
INK2 = hx(PAL['base']['ink'][1])
IRON = [hx(c) for c in PAL['base']['iron']]
LEATHER = [hx(c) for c in PAL['base']['leather']]
HAIR = hx(PAL['base']['hair'][0])
FIRE = [hx(c) for c in ('#ffffff', '#ffd878', '#f8882c', '#be481a', '#5e200c')]
F = 64
BASE = (32, 48)

CFG = {   # 残座高几行、碎片几块、碎片飞多快、往上崩多高、要不要烧黑印、木刺 / 铁屑颜色
    'crate': dict(keep=7, n=11, spd=2.6, up=3.0, fall=2.0, scorch=False, chip=[LEATHER[1], LEATHER[2]], gears=0, seed=11),
    'barrel': dict(keep=6, n=10, spd=3.0, up=2.6, fall=1.8, scorch=True, chip=[hx('#9e5532'), IRON[2]], gears=0, seed=12),
    'gearbox': dict(keep=5, n=9, spd=2.0, up=2.0, fall=2.0, scorch=False, chip=[IRON[2], IRON[3]], gears=3, seed=13),
    'boiler': dict(keep=8, n=11, spd=3.0, up=2.8, fall=1.8, scorch=True, chip=[IRON[3], hx('#b87447')], gears=0, seed=14),
}


def load_prop(name):
    a = np.asarray(Image.open(PROPS / f'{name}.png').convert('RGBA')).copy()
    ys, xs = np.where(a[..., 3] > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def outline_of(mask):
    h, w = mask.shape
    P = np.pad(mask, 1)
    near = P[0:h, 1:w + 1] | P[2:h + 2, 1:w + 1] | P[1:h + 1, 0:w] | P[1:h + 1, 2:w + 2]
    return near & ~mask


def erode(mask, k=1):
    m = mask.copy()
    for _ in range(k):
        h, w = m.shape
        P = np.pad(m, 1)
        m = m & P[0:h, 1:w + 1] & P[2:h + 2, 1:w + 1] & P[1:h + 1, 0:w] & P[1:h + 1, 2:w + 2]
    return m


def stamp(dst, src, x, y):
    """把 src（带透明）按左上 (x, y) 贴进 dst，超出裁掉。"""
    h, w = src.shape[:2]
    for yy in range(h):
        Y = y + yy
        if not (0 <= Y < dst.shape[0]):
            continue
        for xx in range(w):
            X = x + xx
            if 0 <= X < dst.shape[1] and src[yy, xx, 3]:
                dst[Y, X] = src[yy, xx]


def lighten(c, k):
    o = c.copy()
    o[:3] = (c[:3].astype(float) * (1 - k) + np.array([255, 250, 240]) * k).astype(np.uint8)
    return o


def debris_frames():
    a = np.asarray(Image.open(FX / 'debris.png').convert('RGBA'))
    return [a[:, i * 12:(i + 1) * 12] for i in range(a.shape[1] // 12)]


def break_sheet(name):
    cfg = CFG[name]
    rng = np.random.default_rng(cfg['seed'])
    obj = load_prop(name)
    h, w = obj.shape[:2]
    ox = BASE[0] - w // 2                                   # 奇数宽：物件中心在 x 32.5（差半格，见说明）
    oy = BASE[1] - h
    al = obj[..., 3] > 0
    # 残座：底下 keep 行，顶边按列参差 ±2
    cut = np.zeros(w, int)
    for x in range(w):
        cut[x] = h - cfg['keep'] + int(rng.integers(-2, 3))
    base_m = np.zeros_like(al)
    for x in range(w):
        base_m[cut[x]:, x] = al[cut[x]:, x]
    upper = al & ~base_m
    # 碎片：上半截按 Voronoi 分块
    ys, xs = np.where(upper)
    seeds = np.stack([xs, ys], 1)[rng.choice(len(xs), size=min(cfg['n'], len(xs)), replace=False)].astype(float)
    lab = -np.ones((h, w), int)
    for y, x in zip(ys, xs):
        lab[y, x] = int(np.argmin(((seeds - [x, y]) ** 2).sum(1)))
    shards = []
    cxo, cyo = w / 2, h * 0.55
    for k in range(len(seeds)):
        m = lab == k
        if m.sum() == 0:
            continue
        yy, xx = np.where(m)
        sx, sy = xx.mean(), yy.mean()
        d = np.array([sx - cxo, (sy - cyo) * 0.6])
        n = np.linalg.norm(d)
        d = d / n if n > 0.5 else np.array([rng.uniform(-1, 1), 0.3])
        spd = cfg['spd'] * rng.uniform(0.7, 1.3) * (0.7 if m.sum() > 30 else 1.0)      # 大块飞得慢（重）
        shards.append(dict(mask=m, x0=xx.min(), y0=yy.min(), dir=d, spd=spd, h0=max(0.0, h - sy - cfg['keep']), up=cfg['up'] * rng.uniform(0.7, 1.3)))
    # 裂缝 = 分块边界
    crack = np.zeros_like(al)
    for y in range(h):
        for x in range(w):
            if lab[y, x] < 0:
                continue
            for dy, dx in ((0, 1), (1, 0)):
                Y, X = y + dy, x + dx
                if Y < h and X < w and lab[Y, X] >= 0 and lab[Y, X] != lab[y, x]:
                    crack[y, x] = True
    # 残座和上半截的交界也是裂缝
    for x in range(w):
        if 0 < cut[x] < h and al[cut[x], x]:
            crack[cut[x], x] = True

    frames = []
    # 第 0 帧：发白 + 裂缝
    f0 = np.zeros((F, F, 4), np.uint8)
    o0 = obj.copy()
    for y, x in zip(*np.where(al)):
        if (obj[y, x, :3] == INK[:3]).all():
            continue
        o0[y, x] = lighten(obj[y, x], 0.62)
    o0[crack] = INK
    stamp(f0, o0, ox, oy)
    frames.append(f0)
    # 残座图（顶边一格描深）
    base_img = np.zeros_like(obj)
    base_img[base_m] = obj[base_m]
    top_edge = base_m & ~np.vstack([np.zeros((1, w), bool), base_m[:-1]])
    base_img[top_edge] = INK
    G = 1.3
    deb = debris_frames()
    gear_ids = [0, 2, 5][:cfg['gears']]
    gears = [dict(img=deb[i], dir=np.array([(-1, 0.2), (0.2, 0.5), (1, 0.3)][j]), spd=2.4, up=3.5, x=ox + w / 2 - 6, y=oy + h * 0.5 - 6)
             for j, i in enumerate(gear_ids)]
    landed = []
    for t in range(1, 6):
        f = np.zeros((F, F, 4), np.uint8)
        if cfg['scorch'] and t >= 2:                         # 烧黑印：残座底下一圈
            for y in range(F):
                for x in range(F):
                    e = ((x - 32) / (w * 0.75 + 2)) ** 2 + ((y - 47.5) / 4.2) ** 2
                    if e <= 1 and (x + y * 3 + t) % (2 if e > 0.6 else 1) == 0:
                        f[y, x] = INK2
        stamp(f, base_img, ox, oy)
        last = t == 5
        for s in shards:
            # 高度：h0 + up·t − fall·t²；落地时间 t_land 之后不再往外滑（第 5 帧之前全部落地）
            up, kf = s['up'], cfg['fall']
            t_land = (up + np.sqrt(up * up + 4 * kf * s['h0'])) / (2 * kf)
            tg = min(t, t_land + 0.3)
            gx = s['dir'][0] * s['spd'] * tg
            gy = s['dir'][1] * s['spd'] * tg
            hh = s['h0'] + up * t - kf * t * t
            lift = max(0.0, hh) - s['h0']
            m = s['mask']
            if t >= 3:
                m = erode(m, 1) if erode(m, 1).sum() >= 2 else m
            if t >= 4:
                e2 = erode(m, 1)
                m = e2 if e2.sum() >= 2 else m
            on_ground = hh <= 0
            piece = np.zeros((h, w, 4), np.uint8)
            piece[m] = obj[m]
            ol = outline_of(m)
            piece[ol & ~m] = INK
            yy, xx = np.where(piece[..., 3] > 0)
            if len(yy) == 0:
                continue
            sub = piece[yy.min():yy.max() + 1, xx.min():xx.max() + 1]
            px = int(round(ox + xx.min() + gx))
            py = int(round(oy + yy.min() + gy - lift))
            if on_ground:                                    # 落地的平躺：最多留底下 6 行，躺在地面线附近（按纵深上下错开一点）
                sub = sub[-6:]
                py = int(round(BASE[1] - sub.shape[0] + gy * 0.6))
            stamp(f, sub, px, py)
        # 木刺 / 铁屑：第 1–3 帧，从物件中心往外喷的单像素和 1×2 小条
        if t <= 3:
            r2 = np.random.default_rng(cfg['seed'] * 10 + t)
            for i in range(10 - 2 * t):
                ang = r2.uniform(-np.pi, 0.15)
                dist = 6 + 5 * t + r2.uniform(0, 4)
                x = int(32 + np.cos(ang) * dist)
                y = int(oy + h * 0.45 + np.sin(ang) * dist * 0.8 + t * 1.5)
                c = cfg['chip'][i % 2]
                if 0 <= x < F - 1 and 0 <= y < F:
                    f[y, x] = c
                    if i % 3 == 0:
                        f[y, x + 1] = c
        # 齿轮箱：肚子里弹出的小齿轮
        for gdef in gears:
            up, kf, h0 = gdef['up'], 1.8, h * 0.4
            t_land = (up + np.sqrt(up * up + 4 * kf * h0)) / (2 * kf)
            tg = min(t, t_land + 0.3)
            gx = gdef['dir'][0] * gdef['spd'] * tg
            gy = gdef['dir'][1] * gdef['spd'] * tg
            hh = h0 + up * t - kf * t * t
            img = gdef['img']
            y = BASE[1] - img.shape[0] + 1 + gy * 0.6 - max(0.0, hh)
            stamp(f, img, int(round(gdef['x'] + gx)), int(round(y)))
        frames.append(f)
    return frames, (ox, oy, w, h)


# ───────────────────────── 爆炸火球 ─────────────────────────
def noise2(n, scale, seed):
    import cv2
    r = np.random.default_rng(seed).random((max(2, n // scale), max(2, n // scale))).astype(np.float32)
    return cv2.resize(r, (n, n), interpolation=cv2.INTER_CUBIC)


def explosion():
    N = 80
    c = N / 2
    yy, xx = np.mgrid[:N, :N] + 0.5
    nz = noise2(N, 8, 5) - 0.5
    nz2 = noise2(N, 4, 6) - 0.5
    # 每帧：几团（中心、半径）+ 温度（0 白 … 4 暗红烟）+ 出洞阈值
    plan = [
        dict(blobs=[(c, c, 30)], heat=0.0, holes=-1),
        dict(blobs=[(c, c - 1, 28)], heat=0.8, holes=0.32),
        dict(blobs=[(c - 13, c - 8, 13), (c + 12, c - 10, 12), (c + 2, c + 10, 14), (c - 3, c - 2, 9)], heat=1.6, holes=0.22),
        dict(blobs=[(c - 18, c - 12, 10), (c + 17, c - 14, 9), (c + 3, c + 15, 10), (c - 6, c - 4, 6), (c + 10, c + 2, 5)], heat=2.3, holes=0.14),
        dict(blobs=[(c - 22, c - 16, 7), (c + 21, c - 18, 6), (c + 4, c + 19, 7), (c - 8, c - 7, 4), (c + 14, c + 4, 3)], heat=3.0, holes=0.08),
        dict(blobs=[(c - 25, c - 21, 4), (c + 24, c - 22, 4), (c + 4, c + 22, 4), (c - 10, c - 11, 2.5)], heat=3.6, holes=0.04),
        dict(blobs=[(c - 27, c - 25, 2.2), (c + 26, c - 26, 2.0), (c + 5, c + 24, 2.2)], heat=4.0, holes=-1),
    ]
    frames = []
    for t, p in enumerate(plan):
        f = np.zeros((N, N, 4), np.uint8)
        temp = np.full((N, N), 9.0)
        inside = np.zeros((N, N), bool)
        for (bx, by, br) in p['blobs']:
            r = np.hypot(xx - bx, yy - by) / br
            edge = 1.0 + nz * 0.55 + nz2 * 0.25                   # 边缘参差
            m = r <= edge
            inside |= m
            tl = p['heat'] + r * (1.6 if t == 0 else 1.3) + nz2 * 0.6
            temp = np.where(m, np.minimum(temp, tl), temp)
        if p['holes'] > 0:                                         # 出洞：噪声低的地方挖掉（中间先空）
            hole = (noise2(N, 3, 20 + t) < p['holes']) & inside
            inside &= ~hole
        k = np.clip(np.round(temp), 0, 4).astype(int)
        for i in range(5):
            f[inside & (k == i)] = FIRE[i]
        frames.append(f)
    return frames


# ───────────────────────── 导出 ─────────────────────────
def build(manifest=False):
    out = {}
    for name in CFG:
        fr, geo = break_sheet(name)
        Image.fromarray(np.concatenate(fr, axis=1)).save(PROPS / f'{name}_break.png')
        out[name] = (fr, geo)
    ex = explosion()
    Image.fromarray(np.concatenate(ex, axis=1)).save(FX / 'explosion.png')
    out['explosion'] = (ex, None)
    if manifest:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import px_export_showroom as EX
        notes = {
            'crate': '木箱打碎：木板和铁角崩开，木刺往外喷。',
            'barrel': '锈油桶炸裂（火球另放 vfx_px_explosion）：罐壁崩成几片飞远，残座一圈烧黑。',
            'gearbox': '齿轮箱打碎：外壳裂开、肚子里弹出三个小齿轮（灰色，和能捡的零件分得开）。',
            'boiler': '铁罐炸裂（火球另放 vfx_px_explosion）：铁皮崩成几片飞远，残座一圈烧黑。',
        }
        ent = []
        for name, (fr, (ox, oy, w, h)) in ((k, v) for k, v in out.items() if k != 'explosion'):
            ent.append({'id': f'prop_px_{name}_break', 'type': 'spritesheet', 'path': f'art/props/px/{name}_break.png', 'frameWidth': F,
                        'frameHeight': F, 'frames': len(fr), 'fps': 15, 'loop': False, 'displayHeight': F * 2, 'origin': [0.5, 0.75],
                        'pixelArt': True, 'status': 'sample',
                        'note': notes[name] + f' 一次性 6 帧 15 fps：第 0 帧原物件发白 + 裂缝，1–4 帧碎片飞开、越飞越碎，最后一帧 = 留在地上的残渣'
                                f'（停住，直到物件刷新）。原物件 {w}×{h}，底边中点 = 帧的 (32, 48)'
                                + ('；宽度是奇数，物件中心在 x 32.5（比原图差半个美术像素）' if w % 2 else '') + '。'})
        ent.append({'id': 'vfx_px_explosion', 'type': 'spritesheet', 'path': 'art/fx/px/explosion.png', 'frameWidth': 80, 'frameHeight': 80,
                    'frames': 7, 'fps': 20, 'loop': False, 'displayHeight': 160, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample',
                    'note': '爆炸火球，一次性 7 帧 20 fps：第一帧最大最亮（白芯 → 黄 → 橙 → 红边），之后出洞、碎成几块往外散、越碎越小、变暗红烟，'
                            '最后一帧几缕残烟；不淡出。颜色 = 刀光暖色 #ffffff #ffd878 #f8882c #be481a #5e200c。'})
        EX.upsert(ent)
    return out



# ───────────────────────── 第二关自己的四件（2026-11-29 Jacky：「换个样子，就是像一模一样特效」）─────────────────────────
# 新图 → art/props/px/forge_<名>.png；碎裂照上面同一套（同一个 CFG，只换种子），编号 forge_prop_px_<名> / _break
# （不用 prop_px_ 开头：那是第一关按前缀撒的，第二关的由锻造室关卡代码自己摆）。替换关系见 FORGE_OF
FORGE_OF = {'cart': 'crate', 'crucible': 'barrel', 'flask': 'gearbox', 'tank': 'boiler'}
FORGE_CN = {'cart': '独轮小推车（车斗里装着生铁锭），替第一关的木箱', 'crucible': '三条腿的小坩埚（里面一层铁水），替第一关的油桶',
            'flask': '铸模砂箱（两层铁框夹着黑砂），替第一关的齿轮箱', 'tank': '横躺的压力罐（带压力表和阀门），替第一关的小锅炉罐'}
FORGE_BREAK = {'cart': '小推车打碎：车斗散架、铁锭和木把手崩开。', 'crucible': '小坩埚炸裂（火球另放 vfx_px_explosion）：锅壁崩成几片飞远，残座一圈烧黑。',
               'flask': '砂箱打碎：铁框裂开、肚子里弹出三个小齿轮（刚铸好的；灰色，和能捡的零件分得开）。',
               'tank': '压力罐炸裂（火球另放 vfx_px_explosion）：铁皮崩成几片飞远，残座一圈烧黑。'}


def forge_build(picks, manifest=False):
    """picks = {名: 抠好的图（numpy RGBA，已过质检）}。存物件图、出碎裂动画、登记 manifest。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import px_village as V
    out = {}
    for name, a in picks.items():
        key = f'forge_{name}'
        Image.fromarray(a).save(PROPS / f'{key}.png')
        CFG[key] = dict(CFG[FORGE_OF[name]], seed=CFG[FORGE_OF[name]]['seed'] + 20)
        fr, geo = break_sheet(key)
        Image.fromarray(np.concatenate(fr, axis=1)).save(PROPS / f'{key}_break.png')
        out[name] = (a, fr, geo)
    if manifest:
        import px_export_showroom as EX
        M = {e['id']: e for e in json.loads((ROOT / 'public' / 'assets' / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
        ent = []
        for name, (a, fr, (ox, oy, w, h)) in out.items():
            old = M[f'prop_px_{FORGE_OF[name]}']
            e = {'id': f'forge_prop_px_{name}', 'type': 'image', 'path': f'art/props/px/forge_{name}.png', 'width': int(w), 'height': int(h),
                 'displayHeight': int(h) * 2, 'origin': [0.5, 1], 'pixelArt': True, 'status': 'sample', 'ground': V.ground_of(a),
                 'replaces': old['id'],
                 'note': f'第二关场景物件：{FORGE_CN[name]}。{w}×{h} 像素，锚点在底部中间。能打碎，挨几下、掉几个零件、炸不炸都照 {old["id"]}'
                         f'（BREAKABLES），碎裂图 forge_prop_px_{name}_break。2026-11-29 Jacky：「换个样子，就是像一模一样特效」。'}
            if name == 'crucible':
                e['light'] = {'x': 0, 'y': -int(h * 0.7), 'radius': 70, 'color': '#FF8A3A'}
                e['note'] += '带一盏小灯（锅里的铁水，打碎就灭；半径是假设）。'
            ent.append(e)
            ent.append({'id': f'forge_prop_px_{name}_break', 'type': 'spritesheet', 'path': f'art/props/px/forge_{name}_break.png', 'frameWidth': F,
                        'frameHeight': F, 'frames': len(fr), 'fps': 15, 'loop': False, 'displayHeight': F * 2, 'origin': [0.5, 0.75],
                        'pixelArt': True, 'status': 'sample',
                        'note': FORGE_BREAK[name] + f' 和第一关 {old["id"]}_break 同一套做法：一次性 6 帧 15 fps，第 0 帧原物件发白 + 裂缝，1–4 帧碎片飞开、'
                                f'越飞越碎，最后一帧 = 留在地上的残渣（停住，直到物件刷新）。原物件 {w}×{h}，底边中点 = 帧的 (32, 48)'
                                + ('；宽度是奇数，物件中心在 x 32.5' if w % 2 else '') + '。做法见 tools/art/px_breakables.py forge_build'})
        EX.upsert(ent)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    REVIEW.mkdir(parents=True, exist_ok=True)
    out = build('--manifest' in sys.argv)
    S = 4
    rows = []
    for name in ('crate', 'barrel', 'gearbox', 'boiler', 'explosion'):
        fr = out[name][0]
        a = np.concatenate(fr, axis=1)
        bg = Image.new('RGBA', (a.shape[1], a.shape[0]), (58, 54, 50, 255))
        if name != 'explosion':                                # 第一格前面放原物件对照
            obj = load_prop(name)
            o = np.zeros((F, F, 4), np.uint8)
            stamp(o, obj, BASE[0] - obj.shape[1] // 2, BASE[1] - obj.shape[0])
            a = np.concatenate([o, a], axis=1)
            bg = Image.new('RGBA', (a.shape[1], a.shape[0]), (58, 54, 50, 255))
        bg.alpha_composite(Image.fromarray(a))
        rows.append(bg.resize((a.shape[1] * S // (2 if name == 'explosion' else 1), a.shape[0] * S // (2 if name == 'explosion' else 1)), Image.NEAREST))
    Wd = max(r.width for r in rows)
    out_im = Image.new('RGB', (Wd, sum(r.height + 6 for r in rows)), (20, 20, 20))
    y = 0
    for r in rows:
        out_im.paste(r.convert('RGB'), (0, y))
        y += r.height + 6
    out_im.save(REVIEW / '打碎_放大.png')
    print('ok', REVIEW / '打碎_放大.png')

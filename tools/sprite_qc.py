"""
像素素材轮廓质检（2026-11-26 Jacky 肉眼查出骑士等素材「大量像素点缺失、描边缺失、中间不明所以的镂空、生硬的边角切割」，
而我们出图时的检查只看了帧间变化、重心、色板，从没查过轮廓本身）。

对 manifest 里每一张 pixelArt 图的每一帧查五样：
  holes    人物里面的透明洞：透明格子从图边上走不到（四连通）的
  strays   碎块：除了最大那块以外的不透明连通块（八连通），≤ STRAY_MAX 格的算散点，更大的算「断开的一块」
  outline  缺描边：轮廓上（挨着透明的不透明格）亮度 ≥ LIGHT 的格子——像素画的外轮廓应该是深色描边
  cuts     硬切：轮廓上一段笔直的横线或竖线（≥ CUT_MIN 格），而且这段没有深色描边——拼贴、压扁、裁切留下的刀口
  semi     半透明格子（0 < alpha < 255）
用法：
  python tools/sprite_qc.py                      全部素材，报告写到 docs/调研/素材质检/
  python tools/sprite_qc.py knight_px_ enemy_px_ 只查编号以这些开头的
  python tools/sprite_qc.py --raw <文件夹>        查一个文件夹里的 png（每张当一帧，看 PixelLab 原图有没有这些问题）
  python tools/sprite_qc.py --ref <旧图文件夹> enemy_iron_boar
                                                 重做的素材和旧图逐帧比剪影（2026-11-26 Jacky：重做的冲锋野猪「马上快要变成两条腿的人站起来跑步了」
                                                 ——过了洞的检查，动作却变了）。旧图按同名 png 找；每帧算剪影重合度（IoU）、高、宽、重心，
                                                 IoU < REF_IOU 或高 / 宽变了超过 REF_SIZE 的帧标出来，并出一张旧 / 新逐帧 4 倍对照图，收货时必须看
"""
import csv
import json
import sys
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'public' / 'assets'
OUT = ROOT / 'docs' / '调研' / '素材质检'

DARK = 72        # 亮度低于这个算深色描边
LIGHT = 110      # 轮廓上亮度高于这个算「缺描边」
STRAY_MAX = 6    # 碎块不超过几格算散点
CUT_MIN = 6      # 笔直无描边的边至少几格算硬切
ALPHA = 128
REF_IOU = 0.85   # 重做的帧和旧帧剪影重合度低于这个 = 姿势变了
REF_SIZE = 0.08  # 高或宽变了超过这个比例 = 姿势变了
REF_COLOR = 40   # 新帧里「旧帧同位置附近 ±2 格都找不到相近颜色」的格子超过这么多 = 样子变了（2026-11-26 精英野猪尾巴变成一根白骨，剪影检查没抓到）
COLOR_FAR = 70   # 颜色差多少（RGB 欧氏距离）算「找不到相近的」
SMALL_HOLE = 4   # 封闭透明区不超过几格算「缺像素的小洞」


def lum(p):
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def check(img: Image.Image):
    """一帧的质检结果和标记（给画对照图用）"""
    im = img.convert('RGBA')
    w, h = im.size
    px = im.load()
    op = [[px[x, y][3] >= ALPHA for x in range(w)] for y in range(h)]
    semi = sum(1 for y in range(h) for x in range(w) if 0 < px[x, y][3] < 255)
    n_op = sum(sum(r) for r in op)
    res = {'opaque': n_op, 'small_holes': 0, 'holes': 0, 'hole_regions': 0, 'strays': 0, 'stray_px': 0, 'parts': 0, 'part_px': 0,
           'edge': 0, 'no_outline': 0, 'cuts': 0, 'cut_px': 0, 'semi': semi}
    marks = {'hole': [], 'stray': [], 'part': [], 'outline': [], 'cut': []}
    if n_op == 0:
        return res, marks
    # 洞：从边上把能走到的透明格子标掉，剩下的透明格子就是洞
    outside = [[False] * w for _ in range(h)]
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not op[y][x] and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not op[y][x] and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not op[ny][nx] and not outside[ny][nx]:
                outside[ny][nx] = True
                q.append((nx, ny))
    seen = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if not op[y][x] and not outside[y][x] and not seen[y][x]:
                res['hole_regions'] += 1
                q.append((x, y))
                seen[y][x] = True
                region = []
                while q:
                    cx, cy = q.popleft()
                    res['holes'] += 1
                    region.append((cx, cy))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not op[ny][nx] and not outside[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            q.append((nx, ny))
                # 小洞（≤ SMALL_HOLE 格）基本都是缺像素；大的封闭空当可能是设计（手臂和身体之间、齿轮辐条之间），只记数不标红
                if len(region) <= SMALL_HOLE:
                    res['small_holes'] += len(region)
                    marks['hole'].extend(region)
    # 连通块（八连通）
    comp = [[-1] * w for _ in range(h)]
    sizes = []
    for y in range(h):
        for x in range(w):
            if op[y][x] and comp[y][x] < 0:
                cid = len(sizes)
                comp[y][x] = cid
                q.append((x, y))
                n = 0
                while q:
                    cx, cy = q.popleft()
                    n += 1
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < w and 0 <= ny < h and op[ny][nx] and comp[ny][nx] < 0:
                                comp[ny][nx] = cid
                                q.append((nx, ny))
                sizes.append(n)
    main = max(range(len(sizes)), key=lambda i: sizes[i])
    for i, n in enumerate(sizes):
        if i == main:
            continue
        if n <= STRAY_MAX:
            res['strays'] += 1
            res['stray_px'] += n
        else:
            res['parts'] += 1
            res['part_px'] += n
    for y in range(h):
        for x in range(w):
            c = comp[y][x]
            if c >= 0 and c != main:
                marks['stray' if sizes[c] <= STRAY_MAX else 'part'].append((x, y))

    def tr(x, y):
        return not (0 <= x < w and 0 <= y < h) or not op[y][x]

    # 轮廓和缺描边
    for y in range(h):
        for x in range(w):
            if op[y][x] and (tr(x - 1, y) or tr(x + 1, y) or tr(x, y - 1) or tr(x, y + 1)):
                res['edge'] += 1
                if lum(px[x, y]) >= LIGHT:
                    res['no_outline'] += 1
                    marks['outline'].append((x, y))
    # 硬切：横向——一行里连续 ≥ CUT_MIN 格不透明、正上方（或正下方）全透明、这些格子不是深色描边
    def run_cuts(get, n_lines, length, side_tr):
        for a in range(n_lines):
            b = 0
            while b < length:
                if get(a, b) and side_tr(a, b) and lum(px[get.xy(a, b)]) >= DARK:
                    s = b
                    while b < length and get(a, b) and side_tr(a, b) and lum(px[get.xy(a, b)]) >= DARK:
                        b += 1
                    if b - s >= CUT_MIN:
                        res['cuts'] += 1
                        res['cut_px'] += b - s
                        marks['cut'].extend(get.xy(a, k) for k in range(s, b))
                else:
                    b += 1

    class Row:
        def __call__(self, a, b):
            return op[a][b]

        @staticmethod
        def xy(a, b):
            return (b, a)

    class Col:
        def __call__(self, a, b):
            return op[b][a]

        @staticmethod
        def xy(a, b):
            return (a, b)

    run_cuts(Row(), h, w, lambda a, b: tr(b, a - 1))
    run_cuts(Row(), h, w, lambda a, b: tr(b, a + 1))
    run_cuts(Col(), w, h, lambda a, b: tr(a - 1, b))
    run_cuts(Col(), w, h, lambda a, b: tr(a + 1, b))
    return res, marks


def frames_of(asset):
    p = ART / asset['path']
    if not p.exists():
        return []
    im = Image.open(p).convert('RGBA')
    fw = asset.get('frameWidth') or im.width
    fh = asset.get('frameHeight') or im.height
    out = []
    cols = max(1, im.width // fw)
    n = asset.get('frames') or (cols * max(1, im.height // fh))
    for i in range(n):
        x = (i % cols) * fw
        y = (i // cols) * fh
        out.append(im.crop((x, y, x + fw, y + fh)))
    return out


COLORS = {'hole': (255, 40, 40), 'outline': (255, 0, 255), 'cut': (0, 220, 255), 'stray': (255, 230, 0), 'part': (255, 140, 0)}


def overlay(fr, marks, zoom=6):
    w, h = fr.size
    bg = Image.new('RGBA', (w * zoom, h * zoom))
    d = ImageDraw.Draw(bg)
    for y in range(h):
        for x in range(w):
            c = (205, 205, 205, 255) if (x + y) % 2 == 0 else (175, 175, 175, 255)
            d.rectangle((x * zoom, y * zoom, x * zoom + zoom - 1, y * zoom + zoom - 1), fill=c)
    bg.alpha_composite(fr.resize((w * zoom, h * zoom), Image.NEAREST))
    d = ImageDraw.Draw(bg)
    for kind, pts in marks.items():
        col = COLORS[kind]
        for x, y in pts:
            box = (x * zoom + 1, y * zoom + 1, x * zoom + zoom - 2, y * zoom + zoom - 2)
            if kind == 'hole':
                d.rectangle(box, fill=col + (255,))
            else:
                d.rectangle(box, outline=col + (255,), width=2)
    return bg


def font(size):
    for f in ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf']:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def silhouette(fr):
    a = fr.convert('RGBA').getchannel('A').point(lambda v: 1 if v >= ALPHA else 0)
    bb = a.getbbox()
    px = a.load()
    pts = [(x, y) for y in range(fr.height) for x in range(fr.width) if px[x, y]]
    return a, bb, pts


def color_drift(o, n):
    """新帧里有多少格在旧帧同位置附近（±2 格）找不到相近的颜色：新冒出来的东西、变了色的部件"""
    w, h = n.size
    op, np_ = o.load(), n.load()
    far = 0
    for y in range(h):
        for x in range(w):
            c = np_[x, y]
            if c[3] < ALPHA:
                continue
            best = 1e18
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < w and 0 <= yy < h:
                        d = op[xx, yy]
                        if d[3] >= ALPHA:
                            best = min(best, (c[0] - d[0]) ** 2 + (c[1] - d[1]) ** 2 + (c[2] - d[2]) ** 2)
            if best > COLOR_FAR ** 2:
                far += 1
    return far


def compare_ref(ref_dir, prefixes):
    """重做的素材逐帧和旧图比剪影；返回有没有姿势变了的帧"""
    man = json.loads((ART / 'manifest.art.json').read_text(encoding='utf-8'))
    assets = [a for a in man['assets'] if a.get('pixelArt') and not a['id'].endswith('_glow') and any(a['id'].startswith(p) for p in prefixes)]
    tiles = []
    drift_any = False
    f = font(14)
    for a in assets:
        old_p = Path(ref_dir) / Path(a['path']).name
        if not old_p.exists():
            continue
        new = frames_of(a)
        oim = Image.open(old_p).convert('RGBA')
        fw, fh = new[0].size
        cols = max(1, oim.width // fw)
        old = [oim.crop(((i % cols) * fw, (i // cols) * fh, (i % cols) * fw + fw, (i // cols) * fh + fh)) for i in range(len(new))]
        print(a['id'])
        row = []
        for i, (o, n) in enumerate(zip(old, new)):
            ao, bo, po = silhouette(o)
            an, bn, pn = silhouette(n)
            so, sn = set(po), set(pn)
            iou = len(so & sn) / max(1, len(so | sn))
            ho, wo = (bo[3] - bo[1], bo[2] - bo[0]) if bo else (0, 0)
            hn, wn = (bn[3] - bn[1], bn[2] - bn[0]) if bn else (0, 0)
            dh = abs(hn - ho) / max(1, ho)
            dw = abs(wn - wo) / max(1, wo)
            cd = color_drift(o.convert('RGBA'), n.convert('RGBA'))
            pose = iou < REF_IOU or dh > REF_SIZE or dw > REF_SIZE
            look = cd > REF_COLOR
            drift = pose or look
            drift_any |= drift
            why = ('   ← 姿势变了' if pose else '') + (f'   ← 样子变了（{cd} 格新颜色）' if look else '')
            print(f"  #{i} IoU {iou:.2f}  高 {ho}→{hn}  宽 {wo}→{wn}  新颜色 {cd} 格{why}")
            row.append((o, n, iou, drift))
        z = 4
        w, h = fw * z, fh * z
        t = Image.new('RGBA', (w * len(row), h * 2 + 60), (30, 30, 30, 255))
        d = ImageDraw.Draw(t)
        d.text((4, 2), f"{a['id']}   上 = 旧   下 = 新", fill=(255, 255, 255), font=f)
        for k, (o, n, iou, drift) in enumerate(row):
            for r, im in enumerate((o, n)):
                bg = Image.new('RGBA', (w, h), (190, 190, 190, 255))
                bg.alpha_composite(im.resize((w, h), Image.NEAREST))
                t.paste(bg, (k * w, 20 + r * h))
            d.text((k * w + 4, 22 + 2 * h), f'IoU {iou:.2f}', fill=(255, 90, 90) if drift else (160, 230, 160), font=f)
        tiles.append(t)
    if tiles:
        W = max(t.width for t in tiles)
        sheet = Image.new('RGBA', (W, sum(t.height for t in tiles)), (20, 20, 20, 255))
        y = 0
        for t in tiles:
            sheet.alpha_composite(t, (0, y))
            y += t.height
        OUT.mkdir(parents=True, exist_ok=True)
        out = OUT / f"旧新对照_{'_'.join(prefixes)}.png"
        sheet.convert('RGB').save(out)
        print('对照图', out)
    print('有姿势变了的帧' if drift_any else '姿势都和旧图一致')
    return drift_any


def main():
    args = [a for a in sys.argv[1:]]
    if args and args[0] == '--ref':
        sys.exit(1 if compare_ref(args[1], args[2:]) else 0)
    raw = None
    if args and args[0] == '--raw':
        raw = Path(args[1])
        args = args[2:]
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    worst = []
    if raw:
        items = [({'id': p.stem}, [Image.open(p)]) for p in sorted(raw.rglob('*.png'))]
    else:
        man = json.loads((ART / 'manifest.art.json').read_text(encoding='utf-8'))
        # 发光层（_glow）本来就是一颗颗分开的亮点，不查
        assets = [a for a in man['assets'] if a.get('pixelArt') and not a['id'].endswith('_glow') and (not args or any(a['id'].startswith(p) for p in args))]
        # 只查精灵（一帧不超过 256×256）；地面大图、远景、小溪这些整张的不算「一个有描边的物体」
        items = [(a, frs) for a, frs in ((a, frames_of(a)) for a in assets) if frs and frs[0].width <= 256 and frs[0].height <= 256]
    for a, frs in items:
        agg = {'id': a['id'], 'frames': len(frs), 'bad_frames': 0, 'small_holes': 0, 'holes': 0, 'max_holes': 0, 'strays': 0, 'parts': 0,
               'no_outline_pct_max': 0.0, 'cuts': 0, 'semi': 0}
        for i, fr in enumerate(frs):
            r, m = check(fr)
            pct = 100.0 * r['no_outline'] / r['edge'] if r['edge'] else 0.0
            agg['holes'] += r['holes']
            agg['small_holes'] += r['small_holes']
            agg['max_holes'] = max(agg['max_holes'], r['holes'])
            agg['strays'] += r['strays']
            agg['parts'] += r['parts']
            agg['cuts'] += r['cuts']
            agg['semi'] += r['semi']
            agg['no_outline_pct_max'] = max(agg['no_outline_pct_max'], round(pct, 1))
            score = r['small_holes'] * 3 + r['stray_px'] * 2 + r['part_px'] + r['cut_px']
            bad = r['small_holes'] > 0 or r['strays'] > 0 or r['parts'] > 0
            if bad:
                agg['bad_frames'] += 1
            worst.append((score, a['id'], i, fr, m, r, pct))
        rows.append(agg)
    tag = 'raw_' + raw.name if raw else ('_'.join(args) if args else 'all')
    with open(OUT / f'质检_{tag}.csv', 'w', newline='', encoding='utf-8-sig') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    # 最差的 40 帧拼一张对照图
    worst.sort(key=lambda t: -t[0])
    top = [t for t in worst if t[0] > 0][:40]
    if top:
        tiles = []
        f = font(14)
        for score, aid, i, fr, m, r, pct in top:
            ov = overlay(fr, m, zoom=5)
            cap = Image.new('RGBA', (max(ov.width, 300), ov.height + 40), (30, 30, 30, 255))
            cap.alpha_composite(ov, (0, 40))
            d = ImageDraw.Draw(cap)
            d.text((4, 2), f'{aid} #{i}', fill=(255, 255, 255), font=f)
            d.text((4, 20), f"小洞{r['small_holes']} 散点{r['strays']} 断块{r['parts']} 硬切{r['cuts']} 缺描边{pct:.0f}%", fill=(255, 210, 120), font=f)
            tiles.append(cap)
        cols = 5
        tw = max(t.width for t in tiles)
        th = max(t.height for t in tiles)
        sheet = Image.new('RGBA', (tw * cols, th * ((len(tiles) + cols - 1) // cols) + 40), (20, 20, 20, 255))
        d = ImageDraw.Draw(sheet)
        d.text((6, 8), '红=小洞（缺像素）  品红=缺描边  青=硬切  黄=散点  橙=断开的一块', fill=(255, 255, 255), font=font(18))
        for k, t in enumerate(tiles):
            sheet.alpha_composite(t, ((k % cols) * tw, 40 + (k // cols) * th))
        sheet.convert('RGB').save(OUT / f'质检_{tag}_最差40帧.png')
    tot = sum(r['frames'] for r in rows)
    bad = sum(r['bad_frames'] for r in rows)
    print(f'{len(rows)} 张图 {tot} 帧，有问题的帧 {bad}（{100 * bad / max(1, tot):.0f}%）')
    rows.sort(key=lambda r: -r['bad_frames'] / max(1, r['frames']))
    for r in rows[:25]:
        print(f"  {r['id']:<40} {r['bad_frames']:>3}/{r['frames']:<3} 小洞{r['small_holes']:<5} 散点{r['strays']:<4} 断块{r['parts']:<3} 硬切{r['cuts']:<4} 缺描边最多{r['no_outline_pct_max']}%")


if __name__ == '__main__':
    main()

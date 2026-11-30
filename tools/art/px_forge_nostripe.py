"""锻造室去掉黄黑警示条（2026-11-29 Jacky：「去掉黄黑警示条」；11-28 定的规矩：中世纪疯狂机械师的世界，不放这类现代工业元素，危险感用血迹、碳渍、锈）。

冲车、精英冲车、MK II 步行机：锻造室会话已经用 restyle 重出过不带警示条的角色和动作（raw/…/forge_enemies、raw/…/mk2），
这里不管它们，走原来的工具：px_forge_enemies_fix.py fix → px_forge_enemies_export.py；px_mk2.py fix → px_mk2_export.py。

这个文件只管没有现成候选的两件：
  落锤 forge_px_hammer（58×73，锚点在砸地那一面中间）：原来是正面的钢块 + 一道黄黑警示条
  砧板 forge_px_anvil（60×57，平贴地面，锚点在中间）：原来四边一圈黄黑警示条

    python tools/art/px_forge_nostripe.py gen hammer|anvil [种子]     # 出候选 → raw/art/pixellab/production/forge/nostripe/
    python tools/art/px_forge_nostripe.py check hammer|anvil          # 和骑士、老图同框 + 质检
    python tools/art/px_forge_nostripe.py export hammer|anvil <候选>  # 换进游戏（老图先存一份）
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402
import px_mach_rig as MR  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'public' / 'assets'
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'forge' / 'nostripe'
PALETTE = MR.PALETTE
NO = ', no stripes, no yellow, no painted markings, not glowing, clean flat shading with big simple shapes, 1-pixel black outline'


def hammer_block(w=64, h=80):
    """落锤的块面草图：上面是顶面（亮一档，中间一截活塞杆的圆顶），下面是正面（暗一档，一道铆钉铁箍），没有侧面。和铁柱一个机位。"""
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, x1 = 3, w - 4
    d.rectangle((x0, 10, x1, 30), fill=(117, 112, 107, 255), outline=(0, 0, 0, 255))        # 顶面
    d.ellipse((w // 2 - 9, 6, w // 2 + 9, 22), fill=(150, 144, 138, 255), outline=(0, 0, 0, 255))   # 活塞杆的断口
    d.rectangle((x0, 30, x1, h - 3), fill=(61, 58, 58, 255), outline=(0, 0, 0, 255))        # 正面
    d.rectangle((x0, 44, x1, 52), fill=(87, 82, 80, 255), outline=(0, 0, 0, 255))           # 铁箍
    for x in range(x0 + 6, x1 - 2, 10):
        d.ellipse((x - 2, 46, x + 2, 50), fill=(150, 144, 138, 255), outline=(0, 0, 0, 255))
    d.rectangle((x0 + 4, h - 10, x1 - 4, h - 3), fill=(40, 38, 40, 255), outline=(0, 0, 0, 255))   # 砸地的那一面的厚边
    return im


JOBS = {
    'hammer': dict(old='forge_px_hammer', size=(64, 80), block=hammer_block, style='forge_px_pillar', cn='落锤',
                   desc='the head of a massive medieval forge drop hammer hanging in the air, a heavy block of rough cold blue-grey cast steel, seen straight '
                        'from the front and above exactly like the shape reference: a flat top face with the round stump of a thick piston rod in its '
                        'middle, and below it one wide flat front face facing the viewer with a riveted dark iron band across it and a thick battered '
                        'striking edge at the bottom, no side faces, blackened by soot, a few dried dark brown blood stains near the bottom edge' + NO,
                   usage='the exact silhouette, proportions and camera angle: flat top face above, flat front face below, no side faces'),
    'anvil': dict(old='forge_px_anvil', size=(64, 64), block=None, style='forge_px_anvil', cn='砧板',
                  desc='a heavy square strike plate of dark cast iron set flush into a steel floor, seen straight from above, completely flat: a dented and '
                       'scuffed striking surface, one thick rivet in each of the four corners, a wide border band of rough rusted red-brown iron all around, '
                       'black soot burst marks radiating from the middle and a few dried dark brown blood stains' + NO,
                  usage=''),
}


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def gen(name, seed='9101'):
    j = JOBS[name]
    w, h = j['size']
    M = MR.manifest()
    st = MR.frame0(M, j['style'])
    body = {'description': j['desc'], 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True,
            'style_image': {'image': b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': PALETTE, 'name': 'forge'}}
    if j['block']:
        blk = j['block'](w, h)
        OUT.mkdir(parents=True, exist_ok=True)
        blk.save(OUT / f'{name}_block.png')
        body['reference_images'] = [{'image': b64(blk), 'size': {'width': w, 'height': h}, 'usage_description': j['usage']}]
    before = P.generations_left()
    OUT.mkdir(parents=True, exist_ok=True)
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    with open(OUT / '_jobs.txt', 'a', encoding='utf-8') as f:
        f.write(f'{name} {seed} {jid}\n')
    res = MR.wait(jid) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i:02d}.png')
    cost = round(before - P.generations_left(), 2)
    P.log_usage('/generate-image-v2', {'name': name, 'seed': int(seed), 'size': [w, h], 'job': jid}, {'cost': cost, 'images': len(imgs)}, f'去警示条 {name}')
    print(name, len(imgs), '张，花了', cost, '次，余额', P.generations_left(), flush=True)


def _cut(path):
    import px_spire_export as X
    import px_village as V
    a = np.asarray(Image.open(path).convert('RGBA')).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    return X.black_edge(X.crop(a))


def has_yellow(a):
    """还剩多少格亮黄（警示条那种）：黄铜暗色不算。"""
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    return int(((a[..., 3] > 0) & (r > 190) & (g > 150) & (b < 120)).sum())


def check(name):
    import px_spire_export as X
    M = MR.manifest()
    j = JOBS[name]
    cells = [('骑士', MR.frame0(M, 'knight_px_glide_east')), ('老图', MR.frame0(M, j['old']))]
    for f in sorted(OUT.glob(f'gen_{name}_*.png')):
        a = _cut(f)
        r = X.qc(a)
        bad = [k[:5] for k in ('small_holes', 'strays', 'parts', 'no_outline') if r[k]]
        y = has_yellow(a)
        tag = f.stem.replace(f'gen_{name}_', '') + (' ok' if not bad else ' ' + ','.join(bad)) + (f' 黄{y}' if y else '')
        cells.append((tag, Image.fromarray(a)))
        print(f.name, a.shape[1], '×', a.shape[0], 'ok' if not bad else r, '亮黄', y)
    z, cols = 3, 9
    cw = max(c.width for _, c in cells) * z + 16
    ch = max(c.height for _, c in cells) * z + 30
    sh = Image.new('RGBA', (cw * min(cols, len(cells)), ch * (-(-len(cells) // cols))), (74, 79, 96, 255))
    d = ImageDraw.Draw(sh)
    for i, (lab, c) in enumerate(cells):
        x, y = (i % cols) * cw, (i // cols) * ch
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x + 8, y + ch - 24 - c.height * z))
        d.text((x + 8, y + ch - 20), lab.encode('ascii', 'replace').decode() if False else lab, fill=(255, 225, 150))
    sh.convert('RGB').save(OUT / f'_check_{name}.png')
    print('→', (OUT / f'_check_{name}.png').relative_to(ROOT), sh.size)


def export(name, cand):
    import shutil
    import px_kit as K
    import px_spire_export as X
    M = MR.manifest()
    j = JOBS[name]
    e = dict(M[j['old']])
    keep = OUT / 'old' / Path(e['path']).name
    keep.parent.mkdir(parents=True, exist_ok=True)
    if not keep.exists():
        shutil.copy(ASSETS / e['path'], keep)
    a = _cut(OUT / cand)
    r = X.qc(a)
    if r['small_holes'] or r['strays'] or r['parts'] or r['no_outline'] or has_yellow(a):
        raise SystemExit(f'{name} 不过关 {r} 亮黄 {has_yellow(a)}')
    Image.fromarray(a).save(ASSETS / e['path'])
    h, w = a.shape[:2]
    what = {'hammer': '锻造锤锤头：冷钢块，上面是顶面（中间一截活塞杆的断口）、下面是正面，一道铆钉铁箍，底下一圈砸扁的厚边；锚点在砸地那一面中间，代码按高度往上挪',
            'anvil': '地上的砧板（锤子落点）：深色铸铁板，四角铆钉，四边一圈锈红的铁框，中间碳渍和干血；平贴地面，锚点在中间'}[name]
    e.update({'width': w, 'height': h, 'displayHeight': h * 2,
              'note': f'{w}×{h} 像素。{what}。2026-11-29 去掉黄黑警示条重出（Jacky 定：不放现代工业元素，危险感用血迹、碳渍、锈）'})
    K.set_entries([e])
    print(j['old'], w, '×', h)


def summary():
    """去警示条一图看完：冲车 / 精英冲车 / MK II 步行机 / 落锤 / 砧板 的新旧对照（同一行），MK II 实拍，MK II 各动作逐帧。"""
    import px_scene_summary as SUM
    sys.path.insert(0, str(ROOT / 'tools'))
    import sprite_qc as Q
    M = MR.manifest()
    OLD = OUT / 'old'
    om = json.loads((OLD / 'manifest_old.json').read_text(encoding='utf-8'))
    S = SUM.Sheet()
    BGC = (74, 79, 96, 255)

    def first(path, e, i=0):
        im = Image.open(path).convert('RGBA')
        w, h = e.get('frameWidth') or im.width, e.get('frameHeight') or im.height
        f = im.crop((i * w, 0, (i + 1) * w, h))
        return f.crop(f.getbbox())

    def pair(title, old, new, z, note=''):
        Hh = max(old.height, new.height) * z + 24
        row = Image.new('RGBA', ((old.width + new.width) * z + 60, Hh), BGC)
        row.alpha_composite(old.resize((old.width * z, old.height * z), Image.NEAREST), (20, Hh - 12 - old.height * z))
        row.alpha_composite(new.resize((new.width * z, new.height * z), Image.NEAREST), (40 + old.width * z, Hh - 12 - new.height * z))
        S.text(title + '    左 = 之前，右 = 之后' + note, SUM.F_L, SUM.INK)
        S.image(row)

    S.text('第二关去掉黄黑警示条，一图看完', SUM.F_TITLE, SUM.INK, dy=10)
    S.text('美术会话 · 2026-11-29 · 没提交 · 规矩（11-28）：中世纪疯狂机械师的世界，不放这类现代工业元素。冲车、精英冲车、MK II 步行机已换进游戏', SUM.F_S, SUM.DIM)
    S.gap(18)
    S.text('① 新旧对照（同一行）', SUM.F_H, SUM.GOLD)
    for eid, cn, z in (('enemy_ram_cart', '冲车', 4), ('enemy_ram_cart_elite', '精英冲车', 3), ('mk2_walker', 'MK II 步行机（腰上那条）', 2)):
        sub = 'mk2' if eid.startswith('mk2') else 'enemies'
        pair(cn, first(OLD / sub / Path(om[eid]['path']).name, om[eid]), first(ASSETS / M[eid]['path'], M[eid]), z)
    for eid, cn, fn in (('forge_px_hammer', '落锤', 'forge_hammer.png'), ('forge_px_anvil', '砧板', 'forge_anvil.png')):
        pair(cn, first(OLD / fn, {}), first(ASSETS / M[eid]['path'], M[eid]), 4, '（这张现在游戏里不显示：固定落锤 11-28 已改成铁柱）')
    S.gap()
    shot = ROOT / 'raw' / 'art' / 'scene' / 'shots' / 'world_mk2_walker_after.png'
    if shot.exists():
        S.text('② 游戏里实拍（之后，没画界面）：MK II 步行机；黄框放大 2 倍', SUM.F_H, SUM.GOLD)
        im = Image.open(shot)
        box = (470, 0, 790, 320)
        y0 = S.y
        S.image(SUM.boxed(im, [box], 'A'), SUM.PAD, advance=False)
        S.image(SUM.zoom(im, box, 2, 'A 腰上是铆钉皮带，没有黄黑条了'), SUM.PAD + 1280 + SUM.GAP, advance=False)
        S.y = y0 + 720 + 20
    S.text('③ MK II 步行机六个动作逐帧（之后；每格缩到一半）。洋红框 = 和身体分开的火星（肩炮口的火），按「故意飞出去的碎片」放行', SUM.F_H, SUM.GOLD)
    for eid, cn in (('mk2_walker', '走路（循环，7 帧）'), ('mk2_walker_stomp', '踩踏（9 帧；第 3 帧坏了没用，第 2 帧多停一拍）'),
                    ('mk2_walker_sweep', '横扫（9 帧）'), ('mk2_walker_missile', '导弹（9 帧；第 4、7 帧坏了没用，前一帧各多停一拍）'),
                    ('mk2_walker_gun', '机枪（循环，原来 8 帧，现在 6 帧）'), ('mk2_walker_kneel', '跪下（9 帧）')):
        e = M[eid]
        sh = Image.open(ASSETS / e['path']).convert('RGBA')
        w, h, n = e['frameWidth'], e['frameHeight'], e['frames']
        row = Image.new('RGBA', (n * (w // 2 + 6) + 6, h // 2 + 12), BGC)
        d = ImageDraw.Draw(row)
        for i in range(n):
            f = sh.crop((i * w, 0, (i + 1) * w, h))
            r, marks = Q.check(f)
            row.alpha_composite(f.resize((w // 2, h // 2), Image.NEAREST), (6 + i * (w // 2 + 6), 6))
            for (mx, my) in marks['part'] + marks['stray']:
                px_, py_ = 6 + i * (w // 2 + 6) + mx // 2, 6 + my // 2
                d.rectangle((px_ - 3, py_ - 3, px_ + 3, py_ + 3), outline=(255, 0, 255, 255))
        S.text(cn, SUM.F_L, SUM.INK)
        S.image(row)
    S.gap()
    S.text('④ 说明、没做好的', SUM.F_H, SUM.GOLD)
    for t in ('· 冲车、精英冲车、MK II 用的都是锻造室会话之前重出的不带警示条的角色，我补帧、挑帧、导出。没有在原图上涂掉警示条。',
              '· 冲车两种倒下各少 1 帧（9 → 8）；精英冲车只剩一种倒下（第二种没有过质检的无条纹版）。',
              '· MK II 走路有 3 帧肩炮口的火星和炮口分开了（洋红框）。走路本来按「不许有断块」查，我按「故意飞出去的碎片」放行了；你不接受我再补（一次约 4 次生成）。',
              '· MK II 踩踏、导弹里有 3 帧锁色板后有散点 / 小洞，补不上：坏帧不用，前一帧多停一拍，帧数和时间点没变。机枪循环少了 2 帧。',
              '· 落锤、砧板重出了，但现在游戏里不显示，这两张花的 30 次不值。',
              '· 实机只截了 MK II 走路的一帧；各个招式动起来的样子没在游戏里看。'):
        S.text(t, SUM.F_S, SUM.INK)
    im = S.render()
    out = ROOT / 'review' / '美术样张' / '俯角普查' / '去警示条_汇总.png'
    im.save(out, optimize=True)
    print('→', out.relative_to(ROOT), im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if cmd == 'summary':
            summary()
        elif cmd == 'gen':
            gen(*sys.argv[2:])
        elif cmd == 'check':
            check(*sys.argv[2:])
        elif cmd == 'export':
            export(*sys.argv[2:])
        else:
            raise SystemExit(__doc__)
    except P.ApiError as ex:
        raise SystemExit(str(ex))

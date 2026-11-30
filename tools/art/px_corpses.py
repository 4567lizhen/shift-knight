"""第二关铁水海里漂着的残骸（2026-11-29 Jacky：「可以」——铁人的碎块 / 没做完的半成品、焊工 / 滚轮 / 冲车的残骸、MK II 的废件；
六七种，半沉在铁水里、下沿被铁水照亮、两帧上下浮；冒烟和偶尔漂动由代码做）。

做法照铁水海里的半沉大件（px_forge_edge.py 的 BIG）：铁墩那张当材质 / 画法 / 铁水波纹圈参考；再给一张原来那只怪的图只管「它原来长什么样」。

    python tools/art/px_corpses.py gen <名字> [种子]          # 64 边长一次 16 张，84 一次 9 张
    python tools/art/px_corpses.py sheet [名字…]              # 候选铺在铁水上拼一张 + 质检
    python tools/art/px_corpses.py anim <名字> <候选号> [种子]  # 上下浮（出 4 帧，挑 2 帧）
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
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'corpses'

_FLOAT = (' It floats half sunk in molten iron, seen from above at a three-quarter top-down angle: we see its top and its front. Only its upper part '
          'sticks out of the glowing surface. Dark, dented, scorched iron, lit only from below by the molten glow: the lower edges are rim-lit orange, '
          'the upper parts stay dark. A thin bright ripple ring where it meets the molten surface, exactly like the iron pier in the reference. '
          'Medieval, no stripes, no painted markings, no text. Nothing else, transparent background, 1-pixel black outline. Pixel art, clean flat '
          'shading with big simple shapes.')
JOBS = {
    # 名字: (边长, 原来那只怪的图（manifest 编号 / 文件），描述)
    'iron_half': (64, str(ROOT / 'raw/art/pixellab/production/_rig/ironman_base.png'),
                  'a half-finished cast iron golem floating on its back: only its blocky chest, one shoulder and its small square head stick out, its '
                  'eyes dark, rough unfinished casting edges where its arms and legs should be.'),
    'iron_fist': (64, str(ROOT / 'raw/art/pixellab/production/_rig/ironman_base.png'),
                  'one huge blocky cast iron golem forearm and fist sticking up out of the molten iron, broken off at the elbow, dark and cold.'),
    'welder': (64, 'enemy_welder', 'the wrecked body of a hunched boiler-shaped worker robot lying on its side: its dented rusty boiler body and its round '
                                   'iron helmet with a dark dead visor, one thin jointed iron leg sticking up.'),
    'roller': (64, 'enemy_cog_roller', 'a broken heavy iron cogwheel robot tipped over on its side, a few of its thick teeth snapped off, its hub cracked.'),
    'ramcart': (84, 'enemy_ram_cart', 'an overturned wrecked iron battering-ram cart lying upside down: its two heavy iron wheels stick up, its iron ram '
                                      'beam points out sideways, bent riveted plates.'),
    'mk2_leg': (84, 'mk2_walker', 'one huge torn-off mechanical walker leg: a thick riveted iron thigh plate and a big three-toed iron foot sticking up '
                                  'out of the molten iron, torn cables and a broken piston at the torn end.'),
    'mk2_plate': (84, 'mk2_cockpit', 'a big curved riveted armor plate torn off a war machine cockpit, with a cracked round porthole, lying tilted and '
                                     'half sunk.'),
}


def _pier():
    import px_mach_rig as R
    return Image.fromarray(R.cut(E.OUT / E.PICK['pier']))


def _design(src, n):
    import px_mach_rig as R
    im = R.frame0(R.manifest(), src) if not str(src).endswith('.png') else Image.fromarray(R.cut(Path(src)))
    if max(im.size) > n:                                   # 参考图大过画布（MK II）：等比缩小只当参考，不进游戏
        k = n / max(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.NEAREST)
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
    return c


def gen(name, seed='9931'):
    OUT.mkdir(parents=True, exist_ok=True)
    n, src, desc = JOBS[name]
    pk = _pier()
    pc = Image.new('RGBA', (max(n, 64), max(n, 64)), (0, 0, 0, 0))
    pc.alpha_composite(pk, ((pc.width - pk.width) // 2, pc.height - pk.height - 2))
    dz = _design(src, n)
    body = {'description': desc + _FLOAT, 'image_size': {'width': n, 'height': n}, 'seed': int(seed), 'no_background': True,
            'reference_images': [
                {'image': E.b64(pc), 'size': {'width': pc.width, 'height': pc.height},
                 'usage_description': 'another object of the same set, already finished (an iron pier standing in molten iron): match its dark riveted iron, '
                                      'its glowing ripple ring at the molten surface, its camera angle and its rendering. Ignore what object it is'},
                {'image': E.b64(dz), 'size': {'width': n, 'height': n},
                 'usage_description': 'design only: this is the machine before it was destroyed (shown standing, whole). Paint its wreck: the same parts, '
                                      'shapes and materials, broken and half sunk. Ignore its pose and its colors where they differ'}],
            'style_image': {'image': E.b64(pk), 'size': {'width': pk.width, 'height': pk.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': E.PAL, 'name': 'forge_edge'}}
    before = P.generations_left()
    ims = E._v2(body, f'corpse_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def _on_molten(n):
    mol = Image.open(ASSETS / 'art' / 'forge' / 'forge_molten.png').convert('RGBA')
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    for y in range(0, n, mol.height):
        for x in range(0, n, mol.width):
            c.alpha_composite(mol.crop((0, 0, min(mol.width, n - x), min(mol.height, n - y))), (x, y))
    return c


def sheet(*names):
    import px_mach_rig as R
    import px_spire_export as X
    names = names or tuple(JOBS)
    rows = []
    for nm in names:
        fs = sorted(OUT.glob(f'gen_{nm}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
        if not fs:
            continue
        n = JOBS[nm][0]
        z = 3 if n <= 64 else 2
        cw = n * z + 8
        per = 8
        row = Image.new('RGBA', (min(len(fs), per) * cw + 8, ((len(fs) + per - 1) // per) * (n * z + 22) + 24), (30, 30, 36, 255))
        d = ImageDraw.Draw(row)
        d.text((8, 4), nm, fill=(255, 225, 150))
        for k, f in enumerate(fs):
            a = R.cut(f)
            r = X.qc(a)
            bad = [q[:5] for q in ('small_holes', 'strays', 'parts', 'no_outline') if r[q]]
            c = _on_molten(n)
            im = Image.fromarray(a)
            c.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
            x0, y0 = 8 + (k % per) * cw, 20 + (k // per) * (n * z + 22)
            row.alpha_composite(c.resize((n * z, n * z), Image.NEAREST), (x0, y0))
            d.text((x0, y0 + n * z + 2), f'{f.stem.rsplit("_", 2)[1]}_{f.stem.rsplit("_", 1)[1]} ' + ('ok' if not bad else ','.join(bad)), fill=(255, 225, 150))
        rows.append(row)
    W = max(r.width for r in rows)
    sh = Image.new('RGBA', (W, sum(r.height for r in rows)), (30, 30, 36, 255))
    y = 0
    for r in rows:
        sh.alpha_composite(r, (0, y))
        y += r.height
    p = OUT / (('_sheet_' + '_'.join(names)) if len(names) < 3 else '_sheet') .__add__('.png')
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size)


BOB = ('bobs gently in the molten iron: it sinks a little lower into the glowing surface and rises back up, the bright ripple ring around it '
       'widens and narrows; it does not turn or slide sideways')


def anim(name, pick, seed='9941', frames='4'):
    import px_mach_rig as R
    src = OUT / f'gen_{name}_{pick}.png' if '_' in pick else sorted(OUT.glob(f'gen_{name}_*_{pick}.png'))[0]
    im = Image.fromarray(R.cut(src))
    q = 6
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': BOB, 'subject_description': JOBS[name][2][:200], 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{pick}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'name': name, 'seed': int(seed)}, {'frames': len(imgs)}, f'漂尸上下浮 {name}')
    print('上下浮', name, len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(),
          '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    if cmd != 'export':
        {'gen': gen, 'sheet': sheet, 'anim': anim}[cmd](*args)


# ───────────────────────── 导出 ─────────────────────────
# 名字 → (候选号, 上下浮的动画文件夹 | None, 挑哪两帧)。两帧同画布：动画帧是「底图 + 四周各空 6 格」，第 0 帧就是底图。
PICK = {
    'welder': ('9931_0', 'anim_welder_9931_0_9941', [0, 1]),        # 第 2 帧以后波纹圈里一大片暗红，像一摊；用前两帧
    'roller': ('9931_9', 'anim_roller_9931_9_9941', [0, 2]),        # 裂成两半的齿轮
    'ramcart': ('9931_0', 'anim_ramcart_9931_0_9941', [0, 2]),      # 翻过来、轮子朝天
    'mk2_leg': ('9931_6', 'anim_mk2_leg_9931_6_9941', [0, 2]),      # 第 2 帧整条腿往下沉了一点
    'mk2_plate': ('9931_4', 'anim_mk2_plate_9931_4_9941', [0, 2]),  # 舷窗玻璃裂成星形
    'iron_half': ('9931_4', 'anim_iron_half_9931_4_9941', [0, 2]),  # 仰面漂着：头夹在两肩中间；质检报的 1 格小洞在波纹圈和胳膊之间（铁水上看不出）
    'iron_fist': ('9931_4', 'anim_iron_fist_9931_4_9941', [0, 2]),  # 方拳头、带铁箍的小臂
}
CN = {'iron_half': '半成品铁人（仰面漂着，只露胸口、一边肩膀和头）', 'iron_fist': '铁人的断胳膊和大拳头（从铁水里戳出来）',
      'welder': '焊工的残骸（锅炉身子歪倒、一条细腿翘着）', 'roller': '滚轮的残骸（裂开的齿轮）', 'ramcart': '翻过来的冲撞车（轮子朝天）',
      'mk2_leg': 'MK II 的断腿（大铁脚戳出铁水）', 'mk2_plate': 'MK II 驾驶舱的护甲片（带裂开的舷窗）'}


def export():
    import numpy as np
    import px_kit as K
    import px_mach_rig as R
    import px_spire_export as X
    import px_socket_machines as SM
    art = ASSETS / 'art' / 'forge'
    entries = []
    for name, (cand, folder, idx) in PICK.items():
        src = OUT / f'gen_{name}_{cand}.png'
        base = R.cut(src)
        if folder:
            q = 6
            fr = [(SM._clean(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA'))), (-q, -q)) for i in idx]
            fr = [(SM._lock(a, base, ['#ffffff']), o) for a, o in fr]
        else:
            fr = [(base, (0, 0))]
        cut = []
        for a, (ox, oy) in fr:
            ys, xs = np.where(a[..., 3] > 0)
            cut.append((a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (ox + int(xs.min()), oy + int(ys.min()))))
        x0 = min(o[0] for _, o in cut)
        y0 = min(o[1] for _, o in cut)
        W = max(o[0] + a.shape[1] for a, o in cut) - x0
        H = max(o[1] + a.shape[0] for a, o in cut) - y0
        cells = []
        for a, (ox, oy) in cut:
            c = np.zeros((H, W, 4), np.uint8)
            c[oy - y0:oy - y0 + a.shape[0], ox - x0:ox - x0 + a.shape[1]] = a
            cells.append(c)
        bad = [i for i, c in enumerate(cells) if any(X.qc(c)[k] for k in ('small_holes', 'strays', 'parts'))]
        fn = f'forge_float_{name}.png'
        Image.fromarray(np.concatenate(cells, axis=1)).save(art / fn)
        e = {'id': f'forge_px_float_{name}', 'path': f'art/forge/{fn}', 'displayHeight': H * 2, 'origin': [0.5, 0.5], 'pixelArt': True, 'status': 'sample'}
        if len(cells) > 1:
            e.update({'type': 'spritesheet', 'frameWidth': W, 'frameHeight': H, 'frames': len(cells), 'fps': 2, 'loop': True})
        else:
            e.update({'type': 'image', 'width': W, 'height': H})
        e['note'] = (f'{W}×{H}{"，" + str(len(cells)) + " 帧循环（慢慢上下浮，一秒换一次左右）" if len(cells) > 1 else ""}。第二关铁水海里漂着的残骸：{CN[name]}。'
                     '半沉在铁水里、下沿被铁水照亮、四周一圈亮波纹（图里自带）；放在铁水面那一层（和铁墩、半沉大件同一层）。冒烟、偶尔漂一段由代码做。'
                     + (f'质检报第 {bad} 帧（波纹圈里的小空当），是图里本来的样子。' if bad else '')
                     + '2026-11-29 Jacky：「可以」（漂尸 6–7 种）。做法见 tools/art/px_corpses.py')
        entries.append(e)
        print(e['id'], W, '×', H, len(cells), '帧', '质检', bad)
    K.set_entries(entries)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'export':
    export()

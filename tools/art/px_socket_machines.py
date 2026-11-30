"""第二关从地下井口升起来的两种机关：蒸汽陷阱、制造仓（2026-11-29 Jacky 定，方案都是美术会话提的、他回「可以」）。

井口 forge_px_socket（96×64，洞 open = [10, 6, 87, 59]，77×53）。机关从洞里升起，所以**机关的底面要塞得进洞：宽 ≤ 72**。
画法照套里已经定的：铁墩、带锅炉的小平台（暗铁、铜铆钉、四分之三俯视看得到顶面和正面）。

蒸汽陷阱 trap：矮胖的铸铁蒸汽锅，顶上一圈朝外的喷嘴；压力表、阀门。
  trap        本体（升起来立着的样子）
  trap_broken 打坏：喷嘴歪掉、裂、漏一小股气（照本体另出一张，不在原图上改）
  动画：trap 憋气（表针打红、阀门抖、缝里冒小股白气）、喷（喷嘴口发亮、锅身往下一顿）——从本体出逐帧
制造仓 pod：铸铁圆柱体，正面两扇铁门、几道窄缝透出橙红的光，顶上冒火花的出口；正面底下一个接铁水渠的口子
（锻造室关卡会话 11-29：支渠从制造仓正下方 / 南边接进来，镜头从南边看，接口画在圆柱体正面底下；井口就用现成的 96×64）。
  pod         本体（门关着）
  pod_crack1 / pod_crack2 / pod_crack3   挨打的几档裂纹（照本体另出，裂纹一档比一档多）
  动画：pod 在造（缝里一明一暗、冒火花，循环）、开门（两扇门往两边滑开、里面红光一亮）、打坏（外壳炸开塌成一堆）

    python tools/art/px_socket_machines.py gen <名字> [种子]
    python tools/art/px_socket_machines.py sheet <名字>
    python tools/art/px_socket_machines.py anim <名字> <候选> <动作> [种子]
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
import px_forge_edge as E  # noqa: E402

ROOT = E.ROOT
ASSETS = E.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'socket_machines'
PAL = E.PAL + ['#4a1206', '#e8e2d6', '#ffffff']

_CAM = (' Seen from above at a three-quarter top-down angle exactly like the reference objects: we see its round top and its front, everything upright '
        'looks a bit shorter. Its round base is at most 70 pixels wide so it fits through a floor hatch. Medieval, hand-forged dark riveted iron with brass '
        'rivets and brass gauges, the same materials and rendering as the reference objects. No stripes, no painted markings, no text. Nothing else, '
        'transparent background, 1-pixel black outline. Pixel art, clean flat shading with big simple shapes.')
TRAP = ('a squat fat cast-iron steam boiler machine standing upright: a short wide riveted drum, a domed top with a ring of six short thick steam nozzles '
        'pointing outward all around its rim, a round brass pressure gauge with a needle on its front, a small brass valve wheel on its side.')
POD = ('a tall cast-iron fabrication pod standing upright: a thick riveted iron cylinder with two heavy iron doors closed on its front, three narrow vertical '
       'slits on the doors glowing orange from the furnace light inside, a short chimney vent on its domed top with a few orange sparks, and at the bottom of '
       'its front (the side facing the viewer) a short open iron inlet spout where a channel of molten iron flows in; the bottom of the '
       'cylinder ends in a plain dark iron foot ring.')
JOBS = {
    # 名字: (宽, 高, 描述, 参考什么)
    'trap': (84, 84, TRAP + _CAM, 'set'),
    'trap_broken': (84, 84, TRAP + ' It is BROKEN: the nozzles are bent and twisted, the drum is cracked and dented, the gauge glass is smashed, one thin wisp '
                             'of steam leaks from a crack.' + _CAM, 'trap'),
    'pod': (88, 112, POD + _CAM, 'set'),
    'pod_crack1': (88, 112, POD + ' It has taken a hit: a few thin cracks on its iron shell, one rivet missing.' + _CAM, 'pod'),
    'pod_crack2': (88, 112, POD + ' It is badly damaged: many wide cracks across its iron shell with orange light glowing through them, a dent, one door '
                                 'bent.' + _CAM, 'pod'),
    'pod_crack3': (88, 112, POD + ' It is about to burst: its iron shell is split open with big glowing orange cracks everywhere, plates hanging loose, '
                                 'sparks spraying out of the cracks.' + _CAM, 'pod'),
}
PICK = {'trap': 'gen_trap_9901_0.png', 'pod': 'gen_pod_9905_1.png'}   # 本体选中的候选（文件名）。trap 0：一圈喷嘴最清楚（质检报的 1 个小洞是阀门轮辐条中间的空当，合理）；pod 9905_1：两扇门在正中、进料口在正面最下面、质检干净（第一、二批太窄 / 底下一圈铁水，见 pod_sketch）
MOTION = {
    'charge': 'the steam boiler builds up pressure: the needle of the pressure gauge swings over into the red, the valve wheel shakes, small hissing puffs '
              'of white steam leak out of the seams and nozzles; the boiler itself does not move',
    'spray': ('the steam boiler vents: all its nozzles blast short thick pale grey steam jets outward at the same moment, the whole boiler squats '
              'down a little from the recoil and then settles; the pale grey steam stays as short puffs right at the nozzle mouths'),
    # 9911 用的是旧说法（「nozzles glow and blast steam」）：第 3 帧喷嘴冒橙黄火球 → 9912 起改成上面这句
    'work': 'the fabrication pod is working: the orange light in its slits pulses brighter and darker, orange sparks fly up out of its top vent and fade; '
            'the pod itself does not move',
    'open': 'the two heavy iron doors on the front of the pod slide apart to the left and right, revealing a bright orange glow inside; the pod body does '
            'not move',
    'burst': 'the fabrication pod bursts apart: its iron shell cracks open with a bright orange flash, plates fall off and it collapses into a heap of iron '
             'scrap, a little glowing molten iron spills out at its foot and dims',
}


def pod_sketch():
    """制造仓的布局草图（88×112）。第一批（9901）只有骑士那么高；第二批（72×96 草图，9902/9903）出来 40 宽、底下一圈铁水（草图进料口那块橙色太大），
    而铁人有 53×44 → 放大：底宽 60、连烟囱高约 100；两扇门合起来 42 宽 38 高（铁人从这里出来），进料口是暗铁的、只在口子尖上露一点橙。颜色只是占位。"""
    W, H = 88, 112
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    IRON, IRON_D, IRON_L, BRASS, ORA, DARK = (61, 58, 58, 255), (38, 36, 40, 255), (92, 88, 90, 255), (151, 119, 58, 255), (255, 140, 40, 255), (20, 18, 22, 255)
    cx, r = W // 2, 30
    d.ellipse((cx - r, 94, cx + r, 110), fill=IRON_D)                   # 底边（圆柱底）
    d.rectangle((cx - r, 44, cx + r, 102), fill=IRON)                   # 圆柱正面
    d.rectangle((cx - 5, 12, cx + 5, 36), fill=IRON_D)                  # 烟囱（在圆顶后面）
    d.rectangle((cx - 7, 9, cx + 7, 14), fill=IRON)
    d.ellipse((cx - r, 36, cx + r, 52), fill=IRON_L)                    # 顶面
    d.ellipse((cx - 23, 29, cx + 23, 47), fill=IRON)                    # 圆顶
    for y in (55, 100):                                                 # 箍
        d.line((cx - r, y, cx + r, y), fill=IRON_D)
    d.rectangle((cx - 21, 58, cx - 1, 96), fill=IRON_L)                 # 两扇门
    d.rectangle((cx + 1, 58, cx + 21, 96), fill=IRON_L)
    d.line((cx, 58, cx, 96), fill=DARK)
    for x in (cx - 15, cx - 7, cx + 7, cx + 15):                        # 门上的竖缝（发光）
        d.line((x, 64, x, 84), fill=ORA)
    for x in range(cx - 28, cx + 29, 7):                                # 铜铆钉
        d.point((x, 47), fill=BRASS)
        d.point((x, 103), fill=BRASS)
    d.rectangle((cx - 7, 100, cx + 7, 110), fill=IRON_D)                # 进料口（暗铁，朝观众）
    d.rectangle((cx - 3, 107, cx + 3, 109), fill=ORA)                   # 口子尖上一点橙
    return im


def _set_ref(w, h):
    import px_mach_rig as R
    a = Image.fromarray(R.cut(E.OUT / 'gen_islet_boiler_9801_1.png'))
    b = Image.fromarray(R.cut(E.OUT / E.PICK['pier']))
    c = Image.new('RGBA', (max(w, 128), max(h, 112)), (0, 0, 0, 0))
    c.alpha_composite(a, (2, c.height - a.height - 2))
    c.alpha_composite(b, (c.width - b.width - 2, c.height - b.height - 2))
    return c, b


def gen(name, seed='9901'):
    import px_mach_rig as R
    OUT.mkdir(parents=True, exist_ok=True)
    w, h, desc, ref = JOBS[name]
    if ref == 'set':
        rc, st = _set_ref(w, h)
        refs = [{'image': E.b64(rc), 'size': {'width': rc.width, 'height': rc.height},
                 'usage_description': 'two objects of the same set, already finished (a small boiler platform, an iron pier): match their dark riveted iron, '
                                      'brass rivets, camera angle and rendering. Ignore what objects they are'}]
        if name == 'pod':
            sk = pod_sketch()
            sk.save(OUT / 'sketch_pod.png')
            refs.insert(0, {'image': E.b64(sk), 'size': {'width': w, 'height': h},
                            'usage_description': 'the exact size and layout: the pod must be exactly this big, its base exactly this wide, the chimney, the '
                                                 'two doors with their slits and the inlet spout exactly where they are. The flat colors are only placeholders: '
                                                 'paint real worn riveted cast iron in their place'})
    else:
        if not PICK.get(ref):
            raise SystemExit(f'先在 PICK 里选好 {ref} 的本体')
        base = Image.fromarray(R.cut(OUT / PICK[ref]))
        rc = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        rc.alpha_composite(base, ((w - base.width) // 2, h - base.height - 2))
        st = base
        refs = [{'image': E.b64(rc), 'size': {'width': w, 'height': h},
                 'usage_description': 'this exact machine, undamaged: keep its shape, size, camera angle, colors and every part where it is; only add the damage '
                                      'described'}]
    body = {'description': desc, 'image_size': {'width': w, 'height': h}, 'seed': int(seed), 'no_background': True, 'reference_images': refs,
            'style_image': {'image': E.b64(st), 'size': {'width': st.width, 'height': st.height}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True},
            'target_palette': {'colors': PAL, 'name': 'socket machines'}}
    before = P.generations_left()
    ims = E._v2(body, f'sm_{name}_{seed}')
    for i, im in enumerate(ims):
        im.save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, seed, len(ims), '张；余额', before, '→', P.generations_left(), '（扣次数有延迟）', flush=True)


def sheet(name):
    """候选和井口、骑士放在一起看（放大 3 倍）+ 质检 + 底宽（塞不塞得进洞）。"""
    import numpy as np
    import px_mach_rig as R
    import px_spire_export as X
    fs = sorted(OUT.glob(f'gen_{name}_*.png'), key=lambda p: (p.stem.rsplit('_', 2)[1], int(p.stem.rsplit('_', 1)[1])))
    if not fs:
        raise SystemExit('没有候选')
    so = Image.open(ASSETS / 'art' / 'forge' / 'forge_socket.png').convert('RGBA')
    sock = so.crop((8 * 96, 0, 9 * 96, 64))                  # 全开那一帧
    k = R.frame0(R.manifest(), 'knight_px_glide_east')
    z = 3
    cells = []
    for f in fs:
        a = R.cut(f)
        r = X.qc(a)
        bad = [q[:5] for q in ('small_holes', 'strays', 'parts', 'no_outline') if r[q]]
        rows = np.where(a[..., 3].any(1))[0]
        xs = np.where(a[rows.max() - 6:rows.max() + 1, :, 3].any(0))[0]
        base_w = int(xs.max() + 1 - xs.min())
        im = Image.fromarray(a)
        c = Image.new('RGBA', (96 + 70, max(64, 40) + im.height + 4), (70, 74, 90, 255))
        c.alpha_composite(sock, (0, c.height - 64))
        c.alpha_composite(im, (48 - im.width // 2, c.height - 64 + 46 - im.height))
        c.alpha_composite(k, (96 + 2, c.height - 6 - k.height))
        cells.append((f'{f.stem.rsplit("_", 1)[1]} 底宽{base_w}' + (' ok' if not bad else ' ' + ','.join(bad)) + (' 太宽' if base_w > 72 else ''), c))
    cols = min(len(cells), 5)
    cw = max(c.width for _, c in cells) * z + 10
    ch = max(c.height for _, c in cells) * z + 24
    sh = Image.new('RGBA', (cols * cw + 10, ((len(cells) + cols - 1) // cols) * ch + 10), (30, 30, 36, 255))
    d = ImageDraw.Draw(sh)
    for i, (lab, c) in enumerate(cells):
        x, y = 10 + (i % cols) * cw, 10 + (i // cols) * ch
        sh.alpha_composite(c.resize((c.width * z, c.height * z), Image.NEAREST), (x, y))
        d.text((x, y + c.height * z + 4), lab, fill=(255, 225, 150))
    p = OUT / f'_sheet_{name}.png'
    sh.convert('RGB').save(p)
    print('→', p.relative_to(ROOT), sh.size, len(cells), '张')


def anim(name, pick, action, seed='9911', frames='8', pad='10'):
    import px_mach_rig as R
    src = OUT / f'gen_{name}_{pick}.png' if '_' in pick else sorted(OUT.glob(f'gen_{name}_*_{pick}.png'))[0]
    im = Image.fromarray(R.cut(src))
    q = int(pad)
    c = Image.new('RGBA', (im.width + 2 * q, im.height + 2 * q), (0, 0, 0, 0))
    c.alpha_composite(im, (q, q))
    body = {'first_frame': R.b64(c), 'frame_count': int(frames), 'seed': int(seed), 'no_background': True, 'drift_threshold': 0.0,
            'description': MOTION[action], 'subject_description': JOBS[name][2][:220], 'view': 'high top-down', 'direction': 'south'}
    before = P.generations_left()
    r = P.call('POST', '/animate-pixminimax', body, timeout=300)
    res = R.wait(r['background_job_id']) if 'background_job_id' in r else {'last_response': r, 'status': 'completed'}
    lr = res.get('last_response') or {}
    imgs = lr.get('images') or lr.get('frames') or []
    out = OUT / f'anim_{name}_{action}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(out / f'{i:02d}.png')
    P.log_usage('/animate-pixminimax', {'name': name, 'action': action, 'seed': int(seed)}, {'frames': len(imgs)}, f'井口机关 {name} {action}')
    print('动画', action, len(imgs), '帧 →', out.relative_to(ROOT), '；余额', before, '→', P.generations_left(),
          '' if imgs else json.dumps(lr, ensure_ascii=False)[:200], flush=True)
    if imgs:
        fs = [Image.open(out / f'{i:02d}.png').convert('RGBA') for i in range(len(imgs))]
        z = 3
        sh = Image.new('RGBA', (len(fs) * (fs[0].width * z + 6) + 6, fs[0].height * z + 12), (70, 74, 90, 255))
        for i, f in enumerate(fs):
            sh.alpha_composite(f.resize((f.width * z, f.height * z), Image.NEAREST), (6 + i * (f.width * z + 6), 6))
        sh.convert('RGB').save(OUT / f'_anim_{name}_{action}_{seed}.png')
        print('→', (OUT / f'_anim_{name}_{action}_{seed}.png').relative_to(ROOT))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *args = sys.argv[1:]
    if cmd != 'export':
        {'gen': gen, 'sheet': sheet, 'anim': anim}[cmd](*args)


# ───────────────────────── 导出 ─────────────────────────
# 同一台机器的几段（站着 / 蓄压 / 喷 / 打坏）放进同一个画布大小、同一个落脚点，代码换段不会跳。
# 动画帧本来就是「底图 + 四周各空 pad 格」，底图在帧里的位置固定；打坏版是另出的图，按底边中点对齐底图。
EXPORT = {
    'trap': {'base': 'gen_trap_9901_0.png', 'pad': 10,
             'anims': {'charge': ('anim_trap_charge_9911', list(range(0, 9)), 10, True),
                       'spray': ('anim_trap_spray_9912', list(range(0, 9)), 12, False)},
             'lock': ['#e8e2d6', '#ffffff', '#c9c4ba', '#a9a49b'],     # 9912 第 4–6 帧的汽偏青绿（青是能量球的颜色）→ 锁回本体色板 + 几档中性灰
             'still': {'broken': 'gen_trap_broken_9901_8.png'},
             'what': '第二关从地上机关井里升起来的蒸汽陷阱',
             'said': '2026-11-29 Jacky：「蒸汽陷阱」定稿（矮胖铸铁蒸汽锅、一圈喷嘴；喷浓雾只挡视线）',
             'cn': {'idle': '站着不动（就是底图）', 'charge': '蓄压：喷之前的预警，压力表指针、喷嘴一点点冒白汽（循环，预警多久播多久）',
                    'spray': '喷：所有喷嘴一起往外喷一下、机身往下一蹲再回来（播一遍；浓雾由代码从喷嘴放）',
                    'broken': '打坏了：喷嘴歪断、机身开裂（之后沉回井里由代码做）'},
             'holes': '小洞是阀门轮辐条中间的空当，零散小白点是散开的汽'},
    # 编号照锻造室关卡会话代码里的（d3f17f0：制造仓 enemy_forge_fab，锚点底边中间，从 96×64 井口升起来、顶面塞进 77×53 的洞）
    'pod': {'base': 'gen_pod_9905_1.png', 'pad': 10, 'eid': 'enemy_forge_fab', 'file': 'forge_fab',
            'anims': {'work': ('anim_pod_work_9913', list(range(0, 9)), 10, True),
                      'open': ('anim_pod_open_9913', list(range(0, 9)), 10, False),
                      'burst': ('anim_pod_burst_9913', list(range(0, 9)), 10, False)},
            'still': {'crack1': 'gen_pod_crack1_9906_3.png', 'crack2': 'gen_pod_crack2_9906_1.png', 'crack3': 'gen_pod_crack3_9906_2.png'},
            'what': '第二关从地上机关井里升起来的制造仓（造铁人）',
            'said': '2026-11-29 Jacky：「制造仓」定稿（铸铁圆筒、正面最下面接铁水渠的进料口；工作时门缝发光冒火星；开门放出铁人；会裂、会炸）',
            'cn': {'idle': '站着不动（就是底图）', 'work': '工作：门缝的橙光一明一暗、烟囱冒火星（循环）',
                   'open': '开门：两扇门往外打开、里面一片橙光（播一遍，停在最后一帧；铁人从这里走出来由代码做）',
                   'burst': '打爆：裂开、冒火、塌成一堆废铁、脚下流出一摊铁水慢慢暗下去（播一遍，停在最后一帧）',
                   'crack1': '挨打第一档：几道细裂纹', 'crack2': '挨打第二档：裂缝透出橙光、一扇门歪了', 'crack3': '快炸了：裂成大口子、到处透橙光'},
            'holes': '零散小点是烟囱冒的火星 / 炸开时溅的铁水'},
}


def _clean(a):
    """透明度一刀切、去掉 ≤3 格散点、外圈纯黑（不裁，保住在帧里的位置）。"""
    import px_spire_export as X
    import px_village as V
    a = a.copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    lab, k = V._label8(a[..., 3] > 0)
    for i in range(1, k + 1):
        if (lab == i).sum() <= 3:
            a[lab == i] = 0
    return X.black_edge(a)


def _lock(a, base, extra):
    """锁色板：每个不透明格换成「底图用过的颜色 + extra 几档」里最近的那个（只换颜色，不动形状）。"""
    if not extra:
        return a
    pal = np.unique(base[base[..., 3] > 0][:, :3], axis=0).astype(int)
    pal = np.vstack([pal, np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in extra])])
    a = a.copy()
    m = a[..., 3] > 0
    px = a[m][:, :3].astype(int)
    d = ((px[:, None, :] - pal[None, :, :]) ** 2).sum(-1)
    a[..., :3][m] = pal[d.argmin(1)].astype(np.uint8)
    return a


def export(name='trap'):
    import px_kit as K
    import px_mach_rig as R
    import px_spire_export as X
    cfg = EXPORT[name]
    base = R.cut(OUT / cfg['base'])
    bh, bw = base.shape[:2]
    q = cfg['pad']
    layers = {}                                  # 段名 → [(帧数组, 帧左上角在「底图左上角 = 0,0」坐标里的位置)]
    layers['idle'] = [(base, (0, 0))]
    for k, (folder, idx, fps, loop) in cfg['anims'].items():
        if not folder:
            continue
        layers[k] = [(_lock(_clean(np.asarray(Image.open(OUT / folder / f'{i:02d}.png').convert('RGBA'))), base, cfg.get('lock')), (-q, -q)) for i in idx]
    for k, fn in cfg['still'].items():
        a = R.cut(OUT / fn)
        layers[k] = [(a, ((bw - a.shape[1]) // 2, bh - a.shape[0]))]
    # 每帧裁到自己的不透明外框（位置跟着挪），再算所有帧合起来的外框 = 公共画布
    for k, fr in layers.items():
        out = []
        for a, (ox, oy) in fr:
            ys, xs = np.where(a[..., 3] > 0)
            out.append((a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (ox + xs.min(), oy + ys.min())))
        layers[k] = out
    x0 = y0 = 10 ** 6
    x1 = y1 = -10 ** 6
    for fr in layers.values():
        for a, (ox, oy) in fr:
            ys, xs = np.where(a[..., 3] > 0)
            x0, x1 = min(x0, ox + xs.min()), max(x1, ox + xs.max() + 1)
            y0, y1 = min(y0, oy + ys.min()), max(y1, oy + ys.max() + 1)
    x0, x1, y0, y1 = int(x0), int(x1), int(y0), int(y1)
    W, H = x1 - x0, y1 - y0
    origin = [round((bw / 2 - x0) / W, 4), round((bh - y0) / H, 4)]
    art = ASSETS / 'art' / 'forge'
    entries = []
    cn = cfg['cn']
    for k, fr in layers.items():
        cells = []
        for a, (ox, oy) in fr:
            c = np.zeros((H, W, 4), np.uint8)
            c[oy - y0:oy - y0 + a.shape[0], ox - x0:ox - x0 + a.shape[1]] = a
            cells.append(c)
        bad = [i for i, c in enumerate(cells) if any(X.qc(c)[q2] for q2 in ('small_holes', 'strays', 'parts'))]
        sheet = np.concatenate(cells, axis=1)
        eid = cfg.get('eid', f'forge_px_{name}') + ('' if k == 'idle' else f'_{k}')
        fn = cfg.get('file', f'forge_{name}') + ('' if k == 'idle' else f'_{k}') + '.png'
        Image.fromarray(sheet).save(art / fn)
        e = {'id': eid, 'path': f'art/forge/{fn}', 'displayHeight': H * 2, 'origin': origin, 'pixelArt': True, 'status': 'sample'}
        if len(cells) > 1:
            fps, loop = cfg['anims'][k][2], cfg['anims'][k][3]
            e.update({'type': 'spritesheet', 'frameWidth': W, 'frameHeight': H, 'frames': len(cells), 'fps': fps, 'loop': loop})
        else:
            e.update({'type': 'image', 'width': W, 'height': H})
        e['note'] = (f'{"每帧 " if len(cells) > 1 else ""}{W}×{H}{f"，{len(cells)} 帧" if len(cells) > 1 else ""}。{cfg["what"]} —— {cn[k]}。'
                     f'同一台机器的几段同画布、同锚点（底边中点 = 机身落脚的地方），换段不会跳。'
                     + (f'质检报第 {bad} 帧：{cfg["holes"]}，都是故意的。' if bad else '')
                     + f'{cfg["said"]}。做法见 tools/art/px_socket_machines.py')
        entries.append(e)
        print(eid, W, '×', H, len(cells), '帧', '质检有问题的帧', bad)
    K.set_entries(entries)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'export':
    export(*sys.argv[2:])

"""第一关新怪「猛犬」enemy_hound（2026-12-02 主线派活）。
Jacky 定的方向：被下水道辐射变异的野狗，跟污泥巨蛇一路；不是铁件改造，也不是全铁的机械狗。
玩法：一群 8 只（无尽最多 16），从骑士身后窜出来冲刺 7 秒再跑累；每只 14 血、很快被砍死——要的是成群扑上来的压迫感。
判定半径 14（和齿轮鼠一样），画面上比齿轮鼠大一圈、一眼看出是狗，8 只挤在一起也要读得清。
朝右画一套跑步循环，骑士在左边时代码整只翻过来；跑累时代码把播放速度降到约 0.45 倍。不出精英。

    python tools/art/px_hound.py ref      → 造型讨论用的对照图：骑士、第一关的怪、巨蛇按游戏大小摆在地牢地板上，框出猛犬打算多大
    python tools/art/px_hound.py pick 甲=候选 乙=候选 …   → 候选给 Jacky 挑：单只放大 + 8 只一群追骑士（游戏大小，地牢地板）
    python tools/art/px_hound.py runbg <种子> [动作] [帧数]  → 底图垫蓝底出动作、自己按蓝色抠背景（见 run_bg）

底图走「按俯角重画怪」的流程（docs/记录/美术.md 2026-11-29 那节）：草图 px_camera_rig.py hound_east、出图 px_rig_gen.py hound / hound_wolf。
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import px_tut_bench as TB  # noqa: E402

ROOT = TB.ROOT
ASSETS = TB.ASSETS
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'hound'
REVIEW = ROOT / 'review' / '美术样张' / '猛犬'

# 猛犬打算多大（游戏里的屏幕像素，可见部分）：齿轮鼠 56×48，骑士 58×88，铁甲野猪 112×120
TARGET = (84, 58)


def _manifest():
    return {a['id']: a for a in json.loads((ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}


def _frame(eid, frame=0):
    """按游戏大小（displayHeight）取一帧，裁到可见部分"""
    a = _manifest()[eid]
    sh = Image.open(ASSETS / a['path']).convert('RGBA')
    w = a.get('frameWidth') or sh.width
    h = a.get('frameHeight') or sh.height
    cols = sh.width // w
    im = sh.crop(((frame % cols) * w, (frame // cols) * h, (frame % cols) * w + w, (frame // cols) * h + h))
    s = a['displayHeight'] / h
    im = im.resize((round(w * s), round(h * s)), Image.NEAREST)
    return im.crop(im.getbbox())


def ref():
    """对照图：地牢地板上一排（脚底对齐），猛犬的位置画一个虚线框；整张再放大 2 倍"""
    F = TB._font
    row = [('骑士', 'knight_px_glide_east', 0), ('齿轮鼠', 'enemy_cog_rat', 0), ('猛犬', None, 0),
           ('野哥布林', 'enemy_goblin_wild', 0), ('铁甲野猪', 'enemy_iron_boar', 0)]
    pics = [(lab, _frame(eid, f) if eid else None) for lab, eid, f in row]
    gap = 34
    W = sum((p.width if p else TARGET[0]) for _, p in pics) + gap * (len(pics) + 1)
    H = 170
    floor = Image.open(ASSETS / _manifest()['tile_px_dungeon_floor']['path']).convert('RGBA')
    floor = floor.resize((floor.width * 2, floor.height * 2), Image.NEAREST)
    g = Image.new('RGBA', (W, H))
    for y in range(0, H, floor.height):
        for x in range(0, W, floor.width):
            g.alpha_composite(floor, (x, y))
    base = H - 26
    x = gap
    d = ImageDraw.Draw(g)
    spots = []
    for lab, p in pics:
        w = p.width if p else TARGET[0]
        if p:
            g.alpha_composite(p, (x, base - p.height))
            spots.append((lab, x + w // 2, f'{p.width}×{p.height}'))
        else:
            for i in range(x, x + w, 6):
                d.line([(i, base - TARGET[1]), (min(i + 3, x + w), base - TARGET[1])], fill=(124, 255, 79))
                d.line([(i, base), (min(i + 3, x + w), base)], fill=(124, 255, 79))
            for j in range(base - TARGET[1], base, 6):
                d.line([(x, j), (x, min(j + 3, base))], fill=(124, 255, 79))
                d.line([(x + w, j), (x + w, min(j + 3, base))], fill=(124, 255, 79))
            spots.append((lab, x + w // 2, f'约 {TARGET[0]}×{TARGET[1]}'))
        x += w + gap
    Z = 2
    big = g.resize((W * Z, H * Z), Image.NEAREST)
    # 巨蛇头按游戏大小单独放右边，看颜色和「两排绿眼」
    head = _frame('serpent_head', 0)
    out = Image.new('RGB', (40 + W * Z + 40 + max(head.width, 330) + 40, 200 + H * Z + 110), (22, 20, 26))
    od = ImageDraw.Draw(out)
    od.text((20, 16), '猛犬：打算多大、跟谁一路', font=F(40), fill=(245, 232, 200))
    od.text((20, 76), '左：第一关地牢地板上，骑士和第一关的怪按游戏里的大小站一排（整张再放大 2 倍）；绿虚线框 = 猛犬打算占的地方。', font=F(22), fill=(180, 176, 168))
    od.text((20, 108), '右：同一窝的污泥巨蛇蛇头（游戏大小，没放大）——毒绿的眼、骨白的角、橄榄灰泥褐的身子。', font=F(22), fill=(180, 176, 168))
    out.paste(big.convert('RGB'), (40, 170))
    for lab, cx, size in spots:
        col = (124, 255, 79) if lab == '猛犬' else (255, 200, 61)
        tw = od.textlength(lab, font=F(30))
        od.text((40 + cx * Z - tw / 2, 170 + H * Z + 10), lab, font=F(30), fill=col)
        tw = od.textlength(size, font=F(20))
        od.text((40 + cx * Z - tw / 2, 170 + H * Z + 50), size, font=F(20), fill=(180, 176, 168))
    hx = 40 + W * Z + 40
    out.paste(Image.new('RGB', head.size, (60, 52, 44)), (hx, 170))
    bg = Image.new('RGBA', head.size, (60, 52, 44, 255))
    bg.alpha_composite(head)
    out.paste(bg.convert('RGB'), (hx, 170))
    od.text((hx, 170 + head.height + 10), '污泥巨蛇（第一关 BOSS）', font=F(26), fill=(255, 200, 61))
    REVIEW.mkdir(parents=True, exist_ok=True)
    dst = REVIEW / '猛犬_大小和同路的怪.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


RIG = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
PACK = [(0, 0), (-70, -46), (-64, 50), (-136, -8), (-150, 70), (-128, -80), (-210, 28), (-200, -50)]   # 一群 8 只的位置（相对领头那只脚下）


def _floor(W, H):
    floor = Image.open(ASSETS / _manifest()['tile_px_dungeon_floor']['path']).convert('RGBA')
    floor = floor.resize((floor.width * 2, floor.height * 2), Image.NEAREST)
    g = Image.new('RGBA', (W, H))
    for y in range(0, H, floor.height):
        for x in range(0, W, floor.width):
            g.alpha_composite(floor, (x, y))
    return g


def pack_scene(dog, W=620, H=300):
    """游戏大小（2 倍显示）：骑士在右边往右跑，8 只从左后方扑上来；脚底按 y 排先后"""
    g = _floor(W, H)
    dog2 = dog.resize((dog.width * 2, dog.height * 2), Image.NEAREST)
    kn = _frame('knight_px_glide_east')
    items = [(170, W - 90, kn)] + [(170 + dy, 300 + dx, dog2) for dx, dy in PACK]
    for fy, fx, im in sorted(items, key=lambda t: t[0]):
        g.alpha_composite(im, (fx - im.width // 2, fy - im.height + 8))
    return g


def pick(*picks):
    F = TB._font
    rows = []
    for pk in picks:
        lab, f = pk.split('=', 1)
        im = Image.open(RIG / f'gen_{f}.png').convert('RGBA')
        rows.append((lab, f, im.crop(im.getbbox())))
    Zs = 6
    scenes = [pack_scene(im) for _, _, im in rows]
    sw, sh = scenes[0].size
    cell = max(im.width for *_, im in rows) * Zs
    W = 40 + cell + 40 + sw * 2 + 40
    out = Image.new('RGB', (W, 170 + len(rows) * (sh * 2 + 90)), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '猛犬造型：两个候选（都是 A：一眼是狗，变异放在细节上）', font=F(40), fill=(245, 232, 200))
    d.text((20, 76), '左：单只放大 6 倍。右：游戏里的大小（2 倍显示）再放大 2 倍，8 只从后面扑向骑士，地牢地板。', font=F(22), fill=(180, 176, 168))
    d.text((20, 108), '都是斜朝右前（和齿轮鼠、铁甲野猪一样），看得到头顶和背；骑士在左边时代码整只翻过来。还没有跑步动作，这是一张定型静帧。', font=F(22), fill=(180, 176, 168))
    labels = {'甲': '甲 短嘴（像鬣狗，背刺更显眼）', '乙': '乙 狼一样的长嘴、竖着的尖耳朵（更像狗）'}
    y = 160
    for (lab, f, im), sc in zip(rows, scenes):
        d.text((20, y), f'{labels.get(lab, lab)}　{im.width}×{im.height} 美术像素 = 游戏里 {im.width * 2}×{im.height * 2}', font=F(30), fill=(255, 200, 61))
        y += 50
        bg = Image.new('RGBA', im.size, (120, 112, 100, 255))
        bg.alpha_composite(im)
        out.paste(bg.resize((im.width * Zs, im.height * Zs), Image.NEAREST).convert('RGB'), (40, y + (sh * 2 - im.height * Zs) // 2))
        out.paste(sc.resize((sw * 2, sh * 2), Image.NEAREST).convert('RGB'), (40 + cell + 40, y))
        y += sh * 2 + 40
    REVIEW.mkdir(parents=True, exist_ok=True)
    dst = REVIEW / '猛犬_造型两个候选.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)


BG = (0, 80, 255)      # 出动作时垫的纯色底：狗身上没有这么饱和的蓝


def run_bg(seed, motion='hrun', frames='8'):
    """出动作时不让网站去背景（2026-12-02：no_background 出的跑步 14 段，几乎每段都有腿、身子边上单独 1 格的透明点——网站把深色描边当背景抠了）。
    底图垫纯蓝底交上去（drift_threshold 0 把颜色锁在第 0 帧，蓝底不会变色），回来按蓝色自己抠：
    只删和蓝底几乎一样的格子（选区，不画像素）。→ _rig/anim_hound_<动作>_bg_<种子>/NN.png，原图另存 raw/"""
    import numpy as np
    import px_rig_gen as G
    src = Image.open(RIG / 'hound_base.png').convert('RGBA')
    bg = Image.new('RGBA', src.size, BG + (255,))
    bg.alpha_composite(src)
    body = {'first_frame': G.b64(bg.convert('RGB').convert('RGBA')), 'description': G.MOTION[motion], 'frame_count': int(frames),
            'seed': int(seed), 'no_background': False, 'subject_description': G.SUBJECT['hound'],
            'initial_pose': 'running in a full gallop' if motion == 'hrun' else 'running',
            'view': 'high top-down', 'direction': G.FACING['hound'], 'drift_threshold': 0.0}
    before = G.P.generations_left()
    ims = G._run('/animate-pixminimax', body, f'猛犬出动作（蓝底） {motion}')
    d = RIG / f'anim_hound_{motion}_bg_{seed}'
    (d / 'raw').mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(ims):
        im.save(d / 'raw' / f'{i:02d}.png')
        a = np.asarray(im.convert('RGBA')).copy()
        dist = np.sqrt(((a[..., :3].astype(int) - np.array(BG)) ** 2).sum(-1))
        a[dist < 90] = 0
        Image.fromarray(a).save(d / f'{i:02d}.png')
    print(d.name, len(ims), '帧，花了', round(before - G.P.generations_left(), 2), '余额', round(G.P.generations_left(), 2), flush=True)


def _strip(eid):
    a = _manifest()[eid]
    sh = Image.open(ASSETS / a['path']).convert('RGBA')
    w = a['frameWidth']
    return [sh.crop((i * w, 0, i * w + w, w)) for i in range(a['frames'])], a


DEATHS = [('enemy_hound_death', '① 绊一下、往前翻滚、侧躺'), ('enemy_hound_death2', '② 腿一软、收着腿趴下'),
          ('enemy_hound_death3', '③ 甩头哀嚎、往侧面倒下'), ('enemy_hound_death4', '④ 瘫倒侧躺'), ('enemy_hound_death5', '⑤ 翻过去四脚朝天')]


def review():
    """交给 Jacky 的汇总图（游戏用的图原样放大，不另画）+ 动图（调色板 APNG）"""
    F = TB._font
    run, ra = _strip('enemy_hound')
    Z1, Z2 = 5, 3
    cw = ra['frameWidth']
    shot = Image.open(REVIEW / '游戏实拍_狗群追上来_2倍.jpg').convert('RGB')
    W = max(40 + len(run) * (cw * Z1 + 10), 40 + 7 * (cw * Z2 + 6) + 330, 40 + shot.width) + 40
    H = 150 + 50 + cw * Z1 + 40 + len(DEATHS) * (cw * Z2 + 50) + 60 + shot.height + 80
    out = Image.new('RGB', (W, H), (22, 20, 26))
    d = ImageDraw.Draw(out)
    d.text((20, 16), '猛犬 enemy_hound：跑步循环 + 5 种倒下（已进游戏）', font=F(40), fill=(245, 232, 200))
    d.text((20, 76), '游戏里用的图原样放大（没另画）。斜朝右前，骑士在左边时代码整只翻过来；格子 60×60，游戏里 2 倍 = 120×120。', font=F(22), fill=(180, 176, 168))
    d.text((20, 108), '眼睛和脓包的毒绿单独一层发光（跑的时候一直亮，倒下时闪一下灭掉）。全部帧过了轮廓质检（没有洞、散点、断块）。', font=F(22), fill=(180, 176, 168))
    y = 150
    d.text((20, y), f'跑步循环 {len(run)} 帧（每秒 12 帧，0.42 秒跑一步；跑累了代码放慢到约 0.45 倍）　放大 {Z1} 倍', font=F(28), fill=(255, 200, 61))
    y += 50
    for i, f in enumerate(run):
        bg = Image.new('RGBA', f.size, (92, 86, 78, 255))
        bg.alpha_composite(f)
        out.paste(bg.resize((cw * Z1, cw * Z1), Image.NEAREST).convert('RGB'), (40 + i * (cw * Z1 + 10), y))
    y += cw * Z1 + 40
    for eid, lab in DEATHS:
        fr, a = _strip(eid)
        d.text((20, y), f'{lab}　{len(fr)} 帧，最后一帧是尸体　放大 {Z2} 倍', font=F(26), fill=(255, 200, 61))
        y += 42
        for i, f in enumerate(fr):
            bg = Image.new('RGBA', f.size, (92, 86, 78, 255))
            bg.alpha_composite(f)
            out.paste(bg.resize((cw * Z2, cw * Z2), Image.NEAREST).convert('RGB'), (40 + i * (cw * Z2 + 6), y))
        y += cw * Z2 + 8
    y += 20
    d.text((20, y), '游戏实拍（第一关 0:47，画面放大 2 倍）：骑士贴着北墙，8 只从下面冲上来、在他身后挤成一串', font=F(26), fill=(255, 200, 61))
    y += 44
    out.paste(shot, (40, y))
    dst = REVIEW / '猛犬_跑步和倒下_汇总.png'
    out.save(dst, optimize=True)
    print('→', dst.relative_to(ROOT), out.size)
    # 动图：左边跑步循环，右边 5 种倒下（倒完停在尸体上，一起从头播）
    Z = 3
    n = 30
    seqs = [(run, True)] + [(_strip(e)[0], False) for e, _ in DEATHS]
    fw = cw * Z
    frames = []
    for t in range(n):
        im = Image.new('RGBA', (len(seqs) * (fw + 8) + 8, fw + 16), (92, 86, 78, 255))
        for k, (fr, loop) in enumerate(seqs):
            f = fr[t % len(fr)] if loop else fr[min(t, len(fr) - 1)]
            im.alpha_composite(f.resize((fw, fw), Image.NEAREST), (8 + k * (fw + 8), 8))
        frames.append(im.convert('RGB').quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE))
    ap =REVIEW / '猛犬_跑步和倒下_动图.png'
    frames[0].save(ap, save_all=True, append_images=frames[1:], duration=83, loop=0, format='PNG')
    diffs = [sum(1 for p, q in zip(a.convert('RGB').getdata(), b.convert('RGB').getdata()) if p != q) for a, b in zip(frames, frames[1:])]
    print('→', ap.relative_to(ROOT), len(frames), '帧，相邻帧变化格数', diffs)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'ref':
        ref()
    elif cmd == 'pick':
        pick(*sys.argv[2:])
    elif cmd == 'review':
        review()
    elif cmd == 'runbg':
        run_bg(*sys.argv[2:])
    else:
        print(__doc__)

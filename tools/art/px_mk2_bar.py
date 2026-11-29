"""MK II 专属血条（2026-11-28 Jacky 看了样图 review/美术样张/锻造室/样图_MKII_血条.png：「可以，出正式图」）。
三种状态各一张框：阶段一双足（中间铜箍分成左右两半管，两头是机械爪脚，橙色铁水）；阶段二驾驶舱（四格黄铜护甲片）；
阶段三内核（一整条毒绿液，外壳烧红，左头是关着绿色内核的圆窗）。上面挂一块空白黄铜铭牌（MK II 两个字由游戏的像素字体写，
AI 出图写字会写歪）。

    python tools/art/px_mk2_bar.py gen <名字> [种子 ...]            Pixen 出图（create-image-pixen），存 raw/art/pixellab/production/mk2/bar/<名字>_<种子>.png
    python tools/art/px_mk2_bar.py edit <底图> <名字> [种子 ...]    在挑好的底图上改（edit-image-pixen），同样存 bar/<名字>_<种子>.png
    python tools/art/px_mk2_bar.py qc                              逐张查轮廓（sprite_qc：小洞、散点、断块、缺描边）

名字：walker、cockpit、core、name；cockpit_broken 是在 cockpit 上改「四块护甲都碎了」。挑定的写在 bar/picks.json，导出见 px_mk2_bar_export.py。
钥匙只从环境变量读（pixellab.py）；记账走 px_production.step，出图前后报 PixelLab 次数。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pixellab as P  # noqa: E402
import px_mk2 as M  # noqa: E402
import px_production as PR  # noqa: E402

OUT = M.OUT / 'bar'

# 宽 256：edit-image-pixen 每边最多 256。第一版（种子 9701）只画了一根实心管子、没有装液体的窗，爪脚还被下边裁掉：改成「仪表框 + 一条长窗」，爪脚写成端头
COMMON = ('pixel art game UI, a long horizontal boss health gauge frame, front view, perfectly flat, a thick frame of warm reddish-brown '
          'rusty riveted iron with polished brass corner bands, a row of tiny glowing toxic green lights on the top edge and on the bottom edge, '
          'single color black outline, no text, no letters, the whole object fits inside the image')
IMAGES = {
    'walker': (256, 40, COMMON + ', inside the frame a long rectangular window shows an empty very dark interior, the window is split into a '
               'left half and a right half by one thick vertical brass clamp in the exact center, the left end and the right end of the frame '
               'are small mechanical robot feet with three steel claws pointing outward'),
    'cockpit': (256, 40, COMMON + ', inside the frame a long rectangular window is divided into four equal slots by three thick vertical brass '
                'clamps, each slot holds one polished brass riveted armor plate, the left end and the right end of the frame are rounded domed iron caps'),
    'core': (256, 40, COMMON + ', the iron frame glows red hot orange along its edges, inside the frame one long rectangular window shows an '
             'empty very dark interior, the left end of the frame is a round porthole with a glowing toxic green orb inside a small brass cage, '
             'the right end is a rounded domed iron cap'),
    'name': (64, 32, 'pixel art game UI, a small blank rectangular polished brass name plaque with a rivet in each corner, '
             'two short bent copper pipes come down from its left and right sides, front view, perfectly flat, single color black outline, '
             'no text, no letters, the plaque face is plain and empty, the whole object fits inside the image'),
}
# 三种状态要像同一根管子：先挑定双足那张（walker_9702），驾驶舱、内核都在它上面改
EDITS = {
    'cockpit': 'the long dark window is now divided into four equal slots by three thick vertical brass clamps, each slot is filled with one '
               'polished brass riveted armor plate, the robot claw feet on the two ends are replaced by rounded domed iron caps, '
               'the frame shape, size and colors stay the same',
    'core': 'the iron frame glows red hot orange along its edges, the center brass clamp is removed so the dark window is one long empty window, '
            'the left end becomes a round porthole with a glowing toxic green orb inside a small brass cage, the right end becomes a rounded '
            'domed iron cap, the frame shape and size stay the same',
    # 9724 的铜箍偏右（左半截长）：挪到正中，左右脚两截一样长
    'walker_center': 'the single vertical brass clamp is moved to the exact horizontal center of the long dark window, so the left half '
                     'and the right half of the window are exactly the same length, everything else stays exactly the same',
    # 第一次改成了 5 格、6 格：写死「正好四块、三个铜箍、在四分之一、二分之一、四分之三处」
    'cockpit4': 'the long dark window is filled with exactly four polished brass riveted armor plates of equal width side by side, '
                'separated by exactly three thick vertical brass clamps placed at one quarter, one half and three quarters of the window, '
                'the robot claw feet on the two ends are replaced by rounded domed iron caps, the frame shape, size and colors stay the same',
    # 让模型挪铜箍、数格子都不靠谱（挪不动；四格出成 5~7 格）：改成在代码里拼——框去掉铜箍，铜箍、护甲片单独一块块摆
    'walker_noclamp': 'the vertical brass clamp in the middle of the window is removed, the window is one long empty dark window from end to end, '
                      'everything else stays exactly the same',
    'cockpit_noclamp': 'the vertical brass clamp in the middle of the window is removed so the window is one long empty dark window from end to end, '
                       'the robot claw feet on the two ends are replaced by rounded domed iron caps, everything else stays exactly the same',
    # 整张改去掉铜箍时，两头爪子中间总会封出 1~2 格小洞（6 个种子都是）：只改铜箍那一截（crop_clamp，x 128~175），两头爪子不动
    'clamp_gone': 'the vertical brass clamp is removed, the iron frame and the long dark window continue straight through from the left edge '
                  'to the right edge, the green lights continue in the same row, everything else stays exactly the same',
    # 护甲片：在框的一小截（crop_window，64×40）上改，片的高度正好是窗的高度
    'plate': 'the dark window section is completely filled from edge to edge with one polished brass riveted armor plate with a rivet in each corner, '
             'the iron frame above and below stays exactly the same',
    'plate_broken': 'the brass armor plate is smashed into cracked dark broken metal with jagged holes showing the dark inside, '
                    'the iron frame above and below stays exactly the same',
    'cockpit_broken': 'all four brass armor plates in the slots are smashed into cracked dark broken metal with jagged holes, '
                      'the pipe, the clamps, the end caps and the green lights stay exactly the same',
}


def _save(name, seed, b64):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f'{name}_{seed}.png'
    p.write_bytes(base64.b64decode(b64))
    return p


def _qc(p):
    import sprite_qc as Q
    r, _ = Q.check(Image.open(p))
    return {k: r[k] for k in ('small_holes', 'strays', 'parts', 'cuts', 'semi')} | {'no_outline%': round(100 * r['no_outline'] / max(1, r['edge']), 1)}


def do_gen(s, name, *seeds):
    w, h, desc = IMAGES[name]
    got = []
    for sd in seeds or ('9701', '9702', '9703'):
        r = P.create_image_pixen(desc, w, h, note=f'MK II 血条 {name} 种子 {sd}', no_background=True, seed=int(sd),
                                 outline='single color black outline')
        p = _save(name, sd, r['image']['base64'])
        print('  ', p.name, Image.open(p).size, _qc(p), flush=True)
        got.append(p.name)
    return {'gen': got}


def do_edit(s, src, name, *seeds):
    im = Image.open(OUT / f'{src}.png').convert('RGBA')
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    got = []
    for sd in seeds or ('9711', '9712'):
        body = {'image': {'type': 'base64', 'base64': base64.b64encode(buf.getvalue()).decode()}, 'description': EDITS[name],
                'seed': int(sd), 'no_background': True}
        r = P.call('POST', '/edit-image-pixen', body, timeout=300)
        j = P.wait_job(r['background_job_id'], quiet=True) if r.get('background_job_id') else {'status': 'completed', 'last_response': r}
        if j.get('status') != 'completed':
            print('失败', name, sd, json.dumps(j.get('last_response'), ensure_ascii=False)[:300])
            continue
        res = j.get('last_response') or {}
        P.log_usage('/edit-image-pixen', {'seed': sd, 'src': src}, {k: v for k, v in res.items() if k not in ('image', 'images')}, f'MK II 血条 {name}')
        img = res.get('image') or (res.get('images') or [None])[0]
        b64 = img['base64'] if isinstance(img, dict) else img
        p = _save(name, sd, b64)
        print('  ', p.name, Image.open(p).size, _qc(p), flush=True)
        got.append(p.name)
    return {'edit': got}


def do_qc(s):
    for p in sorted(OUT.glob('*.png')):
        print(p.name, Image.open(p).size, _qc(p))
    return {}


STEPS = {'gen': (6, do_gen), 'edit': (4, do_edit), 'qc': (0, do_qc)}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    name = sys.argv[1] if len(sys.argv) > 1 else ''
    if name not in STEPS:
        raise SystemExit(__doc__)
    cost, fn = STEPS[name]
    args = sys.argv[2:]
    try:
        PR.step('mk2_bar_' + name + ('_' + '_'.join(args) if args else ''), cost, fn, *args)
    except P.ApiError as e:
        raise SystemExit(str(e))

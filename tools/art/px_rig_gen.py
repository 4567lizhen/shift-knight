"""按机位草图出图（generate-image-v2）：草图管机位、剪影、比例、姿势；角色自己的正面图管造型和材质；骑士那一帧管像素画法和细节。

    python tools/art/px_rig_gen.py welder [种子] [边长]     → raw/art/pixellab/production/_rig/gen_welder_<种子>_<i>.png（51–64 边长一次 16 张）
    python tools/art/px_rig_gen.py goblin_wild|goblin_wild_armed|goblin_mod [种子] [边长]
    python tools/art/px_rig_gen.py anim <图> <v3|mm> <动作> [种子] [帧数] [drift]   一张图直接出动作（约 1 次）→ _rig/anim_…/NN.png
    python tools/art/px_rig_gen.py fixrig <动作文件夹> <动作> [循环 1|0] [每帧最多几次] [种子] [只补这几帧 5,8]   逐帧补（不改像素，重出坏帧）
    python tools/art/px_rig_gen.py base <候选名> <怪> [画布]
    python tools/art/px_rig_gen.py big <怪> [画布 96] [倍数 1.5]   精英：普通版底图 /resize 原生放大 → _rig/<怪>_elite_base.png    选中的候选原样放大画布 → _rig/<怪>_base.png（出动作用）

为什么这么做见 px_camera_rig.py 文件头。钥匙只从环境变量读（pixellab.py）；每次花次数记进 usage.jsonl。
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/sprite_qc.py
import pixellab as P  # noqa: E402
import px_camera_rig as RIG  # noqa: E402

OUT = RIG.OUT
MAIN_ASSETS = Path('D:/GameDev/Shift Knight/public/assets')  # 骑士的图在主仓库和本分支一样，从主仓库读（manifest 跟着读）


def b64(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return {'type': 'base64', 'base64': base64.b64encode(b.getvalue()).decode()}


def on_canvas(im, size):
    im = im.crop(im.getbbox())
    c = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c.alpha_composite(im, ((size - im.width) // 2, size - im.height - 2))
    return c


def knight_frame(dir_='east'):
    man = {a['id']: a for a in json.loads((MAIN_ASSETS / 'manifest.art.json').read_text(encoding='utf-8'))['assets']}
    e = man[f'knight_px_glide_{dir_}']
    return Image.open(MAIN_ASSETS / e['path']).convert('RGBA').crop((0, 0, e['frameWidth'], e['frameHeight']))


JOBS = {
    'welder': dict(
        sketch=lambda: RIG.welder_east(),
        design=ROOT / 'raw/art/pixellab/production/forge_enemies/welder/rotations/south.png',
        desc=('a hunched two-legged worker robot enemy walking to the right, seen from high above at the same camera angle as the shape '
              'reference: the top of its round iron helmet and the top lid of its boiler-shaped body are clearly visible from above, its head '
              'leans forward in front of the boiler lid, a round glowing toxic green visor on the right side of the helmet, small brass shoulder '
              'joints, thin jointed iron legs that look short because we look down on them, the near arm holds a welding torch forward with a '
              'tiny orange flame attached to the nozzle, two small exhaust pipes on the back of the boiler lid, warm dark iron, brass and rusty '
              'orange-brown riveted plates, single color black outline'),
    ),
}
# 哥布林三种（2026-11-29，Jacky：「可以，接着改哥布林」）：同一套做法，造型照原来的正面图（production/<怪>/rotations/south.png）
# 第一批（7701，56px）俯角对了，但读起来像背对镜头往右后方走（脸只剩一个鼻尖），而且和骑士一样高：
# 改成 48px（个子小一圈），描述里把「侧脸朝右、看得到眼睛鼻子嘴」写明，背只说「驼背」
_GOB = ('facing right in profile and seen from high above at the same camera angle as the shape reference: we see the top of its big bald '
        'head and the tops of its hunched shoulders from above, and its face in profile on the right side of its head with a heavy brow, '
        'one small eye, a big nose and a wide mouth, its head pokes forward in front of the shoulders, two long pointy ears stick out '
        'sideways and back, a big nose, long thin arms swinging, short legs that look short because we look down on them, '
        'olive green skin, bare chest, a plain ragged torn brown cloth skirt, barefoot')
_PROD = Path('D:/GameDev/Shift Knight/raw/art/pixellab/production')   # 哥布林老角色只在主仓库的 raw 里（raw 不进 git）
JOBS.update({
    'goblin_wild': dict(sketch=lambda: RIG.goblin_east('wild'), design=_PROD / 'goblin_wild/rotations/south.png',
                        desc='a hunched wild goblin enemy walking to the right, ' + _GOB + ', no weapon, single color black outline'),
    'goblin_wild_armed': dict(sketch=lambda: RIG.goblin_east('armed'), design=_PROD / 'goblin_wild_armed/rotations/south.png',
                              desc='a hunched wild goblin enemy walking to the right, ' + _GOB + ', a crude rusty cleaver strapped '
                                   'diagonally across its back with the handle sticking up behind its shoulder, single color black outline'),
    'goblin_mod': dict(sketch=lambda: RIG.goblin_east('mod'), design=_PROD / 'goblin_mod/rotations/south.png',
                       desc=('a hunched mechanically modified goblin enemy walking to the right, ' + _GOB.replace('big bald head', 'big head')
                             + ', the far half of its head is covered by a riveted iron plate with clearly visible rivets and one glowing '
                               'toxic green eye, its near arm is a riveted iron arm, crude stitched seams where metal is grafted on, '
                               'single color black outline')),
})

# 铁人（2026-11-29，Jacky 定第二关新怪：「要新做一种」「不要普通铁人」——只有制造仓造出来的这一种，算精英）：没有老图，
# 造型全靠描述；材质参考给同一关的蒸汽陷阱（同一种铸铁），只管材质，不管形状
_IRON = ('a hulking blocky humanoid golem enemy freshly cast from iron, walking to the right, seen from high above at the same camera angle as the '
         'shape reference: the broad flat tops of its massive shoulders and the top of its small square head hunched low between them are clearly '
         'visible from above, a raised casting seam ridge runs over the top of its head and along its shoulders and arms, thick dark iron bands '
         'with rivets around its waist, elbows and knees, huge heavy blocky fists, thick short legs that look short because we look down on them, '
         'rough pitted dark grey cast iron, a few thin dim dark red glowing cracks on its chest and arms, two small glowing toxic green eyes, '
         'single color black outline')
JOBS['ironman'] = dict(sketch=lambda: RIG.ironman_east(), design=None,
                       material=ROOT / 'raw/art/pixellab/production/socket_machines/gen_trap_9901_0.png', desc=_IRON)

# 猛犬（2026-12-02 主线派活，Jacky 选 A：一眼是狗，变异放在细节上；跟污泥巨蛇一路，不带铁件）：没有老图，造型全靠描述。
# 只写正面说法；口水、飞沫这种会离开身子的东西不写（散点过不了质检）
_HOUND = ('a lean mutated wild sewer dog enemy running fast in a full gallop towards the front-right (three-quarter view, like the shape reference) and seen from '
          'high above at the same camera angle as the shape reference: we see the top of its head, the top of its bony back and spine from '
          'above, and its far legs are drawn higher than its near legs; long thin legs stretched far forward and far back, a long snout with '
          'its jaws wide open showing sharp yellowed teeth, ears laid back, mangy patchy fur in clumps of muddy brown on its shoulders and hips, '
          'large bald patches of sickly grey-green skin over its ribs and belly with the ribs showing, a row of small bone-white spikes along '
          'its spine, four small glowing toxic green eyes in two rows on the side of its head, two small glowing toxic green boils on its '
          'flank, a thin ragged tail, single color black outline')
# 12001（56 画布、纯侧面草图）：像狗，但几乎纯侧面、看不到背，还比铁甲野猪长 → 草图改斜朝右前、画布 48
JOBS['hound'] = dict(sketch=lambda: RIG.hound_east(), design=None, desc=_HOUND,
                     sketch_use=('the exact camera angle, silhouette, proportions and galloping pose. The camera looks down at 45 degrees; the '
                                 'lighter areas are surfaces that face up (the top of the head, the back, the spine, the tops of the paws) and '
                                 'must stay visible'))

# 12002（48 画布、斜朝右前）：俯角对了、四只绿眼和背刺都在，但嘴短、像鬣狗 → 12003 起另出一版狼一样的长嘴、竖起的尖耳朵，给 Jacky 对比
JOBS['hound_wolf'] = dict(JOBS['hound'], desc=_HOUND.replace('a long snout with its jaws wide open', 'a long narrow wolf-like snout with its jaws wide open')
                          .replace('ears laid back', 'tall pointed wolf ears'))

def gen(name, seed='7701', size='64'):
    size = int(size)
    j = JOBS[name]
    sketch = on_canvas(j['sketch'](), size)
    sketch.save(OUT / f'{name}_sketch_sent.png')
    refs = [
        {'image': b64(sketch), 'size': {'width': size, 'height': size},
         'usage_description': j.get('sketch_use') or ('the exact camera angle, silhouette, proportions and pose. The camera looks down at 45 '
                              'degrees; the lighter areas are surfaces that face up (tops of the helmet, the boiler lid, the shoulders, the feet) '
                              'and must stay visible')},
    ]
    if j.get('design'):
        refs.append({'image': b64(on_canvas(Image.open(j['design']).convert('RGBA'), size)), 'size': {'width': size, 'height': size},
                     'usage_description': 'design only: the materials, colors, parts and details of this robot (shown from the front). Ignore its camera angle'})
    elif j.get('material'):
        refs.append({'image': b64(on_canvas(Image.open(j['material']).convert('RGBA'), size)), 'size': {'width': size, 'height': size},
                     'usage_description': 'material only: the same rough dark cast iron and rendering as this machine from the same level. Ignore '
                                          'what it is, its shape and its brass parts'})
    if j.get('side'):
        # 试过（7704）：再给一张老的侧面图管侧脸 → 出来是正侧面，但俯角也被拉回平视（看不到头顶、两脚一条线）。别用
        refs[1]['usage_description'] = refs[1]['usage_description'].replace('this robot', 'this character')
        refs.append({'image': b64(on_canvas(Image.open(j['side']).convert('RGBA'), size)), 'size': {'width': size, 'height': size},
                     'usage_description': 'design only: what this character looks like from the side when facing right (face profile, '
                                          'ears, body shape). It was drawn from a much lower camera: ignore its camera angle'})
    # 骑士那帧 44 高：画布比 48 小时整张放不下，风格图单独用 48 的画布（不跟出图尺寸走）
    ss = max(size, 48)
    st = on_canvas(knight_frame(), ss)
    body = {'description': j['desc'], 'image_size': {'width': size, 'height': size}, 'seed': int(seed), 'no_background': True,
            'reference_images': refs, 'style_image': {'image': b64(st), 'size': {'width': ss, 'height': ss}},
            'style_options': {'color_palette': False, 'outline': True, 'detail': True, 'shading': True}}
    before = P.generations_left()
    r = P.call('POST', '/generate-image-v2', body, timeout=300)
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage('/generate-image-v2', {'seed': int(seed), 'size': [size, size], 'job': jid}, {k: v for k, v in out.items() if k != 'images'}, f'机位草图出图 {name}')
    imgs = out.get('images') or []
    for i, img in enumerate(imgs):
        data = img.get('base64') if isinstance(img, dict) else img
        Image.open(io.BytesIO(base64.b64decode(data))).save(OUT / f'gen_{name}_{seed}_{i}.png')
    print(name, len(imgs), '张，花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


SUBJECT = {'welder': 'a hunched two-legged boiler-shaped worker robot holding a welding torch',
           'goblin_wild': 'a hunched skinny green goblin in a ragged cloth skirt',
           'goblin_wild_armed': 'a hunched skinny green goblin in a ragged cloth skirt with a cleaver strapped on its back',
           'goblin_mod': 'a hunched stocky green goblin with a riveted iron plate over half of its head and an iron arm'}
# 哥布林出来是 3/4 朝右前（不是正侧面）：动作里照实说朝向，免得模型把身子扭成侧面（扭成侧面俯角也跟着掉）
FACING = {'goblin_wild': 'south-east', 'goblin_wild_armed': 'south-east', 'goblin_mod': 'south-east'}
SUBJECT_OFF = {'welder': 'a hunched two-legged boiler-shaped worker robot holding a plain switched-off iron tool'}
MOTION = {
    'walk': ('walking forward to the right with short heavy steps, the body bobbing slightly, the boiler and helmet keep their shape, '
             'a smooth seamless walk loop'),
    # 下面这些照 px_forge_enemies.py 的 ACTIONS / DEATH：零件都连在身上，不飞火星、不冒烟（散点过不了质检）
    'torch': ('stops and leans forward, the welding torch ignites and one short solid bright orange flame jet bursts straight out of the '
              'torch nozzle, the flame stays attached to the nozzle as a single connected shape with no loose sparks, then the flame '
              'goes out and it settles back to the starting pose'),
    'death3': ('is destroyed: it jolts and shudders, its green visor flickers and goes dark, then it slumps and collapses onto the ground '
               'as one dented broken heap; every part stays attached, no flying pieces, no sparks, no smoke'),
    'death5': ('is destroyed: its green visor goes dark and it topples forward onto its front and lies flat face down, dented and still; '
               'every part stays attached, no flying pieces, no sparks, no smoke'),
    'death7': ('is destroyed: its legs buckle and it drops straight down, crumpling into a squashed dented heap, its green visor goes dark; '
               'every part stays attached, no flying pieces, no sparks, no smoke'),
    'death8': ('is destroyed: it shudders hard, rears back, then slumps over sideways and lies on its side, dented and still, its green '
               'visor goes dark; every part stays attached, no flying pieces, no sparks, no smoke'),
}
# 哥布林：走路 + 5 种倒下，照老的 5 种死法（manifest 里 enemy_goblin_wild_death..death5 的说明）。
# 只写正面的说法（「躺着不动」），不写「不要 xx」：否定句会把那样东西招出来（焊工 7911–7914）。
# 别写「is killed」：自然哥布林 8133 / 8144、改造 8122 因此喷了血点（游戏有自己的血迹，图里带血还是散点）→ 改「is defeated」
_KEEP = {'goblin_wild_armed': ', the cleaver stays strapped on its back', 'goblin_mod': ', the iron plate stays on its head'}
MOTION.update({
    'gwalk': ('walking forward to the right with a clumsy hunched shuffle, long arms swinging, the head bobbing slightly, '
              'a smooth seamless walk loop'),
    'gdeath1': 'is defeated: it staggers, topples over backwards onto its back and lies still on the ground{keep}',
    'gdeath2': 'is defeated: it pitches forward and falls flat on its face, arms spread, and lies still on the ground{keep}',
    'gdeath3': 'is defeated: it drops to its knees, then curls up and slumps over onto its side and lies still on the ground{keep}',
    'gdeath4': ('is defeated: it falls down hard onto its bottom in a sitting position, then flops over backwards and lies on its back '
                'with its knees bent, still{keep}'),
    'gdeath5': ('is defeated: its knees give way, it sinks to its knees and falls forward face first onto the ground with its bottom up, '
                'and stays still{keep}'),
})

# 铁人（第二关，制造仓造出来的精英）：动作照 Jacky 定的——走得慢、出拳、双拳砸地（砸地的洋红预警圈、铁水溅一圈、小火坑由代码 / 特效做）、
# 死了碎成冷铁块、裂缝的光灭掉。只写正面说法
# MK II 二、三阶段（2026-11-29 锻造室提方向、Jacky「可以，按这个方向」）：步行机被一层层拆开。造型照步行机原图（缩小了当参考，不是交的图）
_MK2_DESIGN = ROOT / 'raw/art/pixellab/production/_rig'
JOBS['mk2_torso'] = dict(sketch=lambda: RIG.mk2_torso_east(), design=_MK2_DESIGN / 'mk2_walker_design160.png',
                         desc=('the upper half of a giant steampunk walker robot boss whose legs were blown off: its round riveted rust-red barrel '
                               'torso rests low near the ground and crawls on six short jointed mechanical spider legs that come out of its torn, '
                               'smoking waist, seen from high above at the same camera angle as the shape reference: we see the round brass hatch on '
                               'top of the torso, the tops of its two big rust-red shoulder pauldrons and two short iron chimneys on its back, it faces '
                               'to the front-right, a big round glowing toxic green porthole window in a thick brass ring on its chest, brass bands and '
                               'rivets, its arms are torn off and only broken stumps hang under the shoulder pauldrons, a few broken cables dangle from '
                               'the torn waist, olive green joints, single color black outline'))
JOBS['mk2_core'] = dict(sketch=lambda: RIG.mk2_core_east(), design=_MK2_DESIGN / 'mk2_walker_design120.png',
                        desc=('the torn-out reactor core of a giant steampunk walker robot boss: a big upright glass canister full of glowing toxic '
                              'green liquid with brass bands and a brass lid, wrapped in a broken red-hot glowing iron skeleton frame like bent broken '
                              'ribs: some ribs grip the canister, some are bent outward, two are snapped short; it stands on three broken red-hot struts '
                              'on a ring of broken dark iron, a couple of broken pipes trail on the ground, seen from high above at the same camera '
                              'angle as the shape reference: the brass lid on top is clearly visible, single color black outline'))
SUBJECT['ironman'] = 'a hulking blocky cast iron golem with huge fists, a small head with two glowing green eyes and a few dim dark red cracks'
FACING['ironman'] = 'south-east'   # 9951 写 east：走路中间身子转成朝镜头、还缩小一圈 → 照哥布林的经验写实际朝向（3/4 朝右前）
MOTION.update({
    # 9951 / 9952：走到一半身子转成正侧面、变窄 → 9953 起写明一直朝第一帧的方向
    'iwalk': ('walking with slow heavy stomping steps, always facing exactly the same three-quarter front-right direction as in the first '
              'frame, its huge arms swinging, its massive body swaying a little, a smooth seamless walk loop'),
    'ipunch': ('stops, pulls its near fist back, then throws one heavy straight punch forward to the right with its whole body leaning in, '
               'and returns to the starting pose'),
    'islam': ('raises both huge fists high above its head, then slams both fists down onto the ground in front of it with its whole body, '
              'crouching low on the impact, then slowly straightens up back to the starting pose'),
    'ideath': ('is defeated: its green eyes go dark, it cracks apart and collapses into a heap of big heavy cold iron chunks lying together '
               'on the ground, the dim red glow in its cracks fades out and it stays still'),
})

# 猛犬（Jacky 看了两个候选：「用乙」= hound_wolf_12003_17）：跑步循环 + 5 种倒下。斜朝右前（3/4），照哥布林的经验写实际朝向。
# 倒下只写正面说法；写「is defeated」不写「is killed」（会喷血点）
SUBJECT['hound'] = ('a lean mutated wild sewer dog with a long wolf-like snout, tall pointed ears, mangy muddy brown fur, sickly grey-green '
                    'skin with ribs showing, small bone-white spikes along its spine and four small glowing toxic green eyes')
FACING['hound'] = 'south-east'
MOTION.update({
    'hrun': ('running fast in a full gallop, always facing exactly the same three-quarter front-right direction as in the first frame: '
             'its legs stretch far forward and far back, then gather under its body, its back flexes and stretches with each bound, '
             'its head stays low with its jaws open, a smooth seamless gallop loop'),
    # hrun 出了 14 段（pixminimax 11、v3 3），几乎每段都有腿交叉夹出的 1–3 格小缝 → 改成成对动的冲刺（前腿一起够、后腿一起蹬，像灵缇），腿少交叉
    'hbound': ('sprinting fast in a bounding gallop like a greyhound, always facing exactly the same three-quarter front-right direction as in '
               'the first frame: its two front legs reach forward together and its two hind legs push back together, then all four legs gather '
               'under its body, its back stretches and arches with each bound, its head stays low with its jaws open, a smooth seamless loop'),
    'hdeath1': 'is defeated: it stumbles mid-stride, tumbles forward and rolls over onto its side, and lies still on the ground',
    # 12602：没趴平就停了 → 写明最后下巴贴地、整只趴平。12603：后仰那几帧整只竖起来（俯角掉了）→ 改成甩头、往侧面倒
    'hdeath2': ('is defeated: its legs give way mid-stride and it slides forward flat on its belly with its legs splayed out, then lies '
                'flat and still on the ground with its chin on the ground'),
    # 12612 / 12622：趴平那几帧四条腿岔开，帧帧夹出小缝、补 8 次补不上 → 改成腿收在肚子底下趴倒（hdeath2b）
    'hdeath2b': ('is defeated: its legs fold under it mid-stride and it slumps down onto its belly with its legs tucked under its body, '
                 'its head drops forward onto the ground between its front paws, and it lies still'),
    'hdeath3': ('is defeated: it jerks its head back with a yelp, staggers, then falls over onto its side with its legs curled up, '
                'and lies still on the ground'),
    'hdeath4': 'is defeated: it collapses onto its side, its legs twitch once, then it lies still on the ground',
    'hdeath5': 'is defeated: it flips over onto its back with its legs up in the air, and lies still',
})


def anim(src, mode='v3', motion='walk', seed='7711', frames='8', drift=None):
    """一张图直接出动作（不建角色：建角色会把机位拉回 low top-down）。
    mode v3 = /animate-with-text-v3（64×64×8 帧 1 次），mm = /animate-pixminimax（64px 8 帧 1 次，第 0 帧是原图）。
    → _rig/anim_<图名>_<mode>_<motion>_<种子>/NN.png"""
    src = Path(src) if Path(src).exists() else OUT / f'{src}.png'
    stem = src.stem[4:] if src.stem.startswith('gen_') else src.stem
    name = max((k for k in JOBS if stem.startswith(k)), key=len, default=stem)
    im = Image.open(src).convert('RGBA')
    desc = MOTION.get(motion, motion).replace('{keep}', _KEEP.get(name, ''))
    # 熄火的底图：除了喷火那段，主体只说「拿着一件关着的铁工具」——说「焊枪」模型就往枪嘴加蓝电弧、火星（2026-11-28 走路 7811–7813）。
    # 描述里也别写「不要火星、不要火」：写了反而全段冒火（走路 7911–7914）
    subject = SUBJECT.get(name, name)
    if 'unlit' in src.stem and not motion.startswith('torch'):
        subject = SUBJECT_OFF.get(name, subject)
        desc = desc.replace(', no sparks, no smoke', '').replace(', no flying pieces', '')
    if mode == 'v3':
        path = '/animate-with-text-v3'
        body = {'first_frame': b64(im), 'action': desc, 'frame_count': int(frames), 'seed': int(seed), 'no_background': True}
    else:
        path = '/animate-pixminimax'
        body = {'first_frame': b64(im), 'description': desc, 'frame_count': int(frames), 'seed': int(seed), 'no_background': True,
                'subject_description': subject, 'initial_pose': 'walking to the right, mid-stride',
                'view': 'high top-down', 'direction': FACING.get(name, 'east')}
    if drift is not None:
        body['drift_threshold'] = float(drift)
    before = P.generations_left()
    imgs = _run(path, body, f'机位草图出动作 {src.stem} {motion}')
    d = OUT / (f'anim_{src.stem}_{mode}_{motion}_{seed}' + (f'_d{drift}' if drift is not None else ''))
    d.mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(imgs):
        im.save(d / f'{i:02d}.png')
    print(src.stem, mode, motion, len(imgs), '帧 →', d.name, '花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


def _run(path, body, note):
    """交一个出动作的任务、等完、记账，返回帧列表。网站同时最多 10 个任务，满了回 429（不接单、不扣次数）：等一会儿再交。"""
    import time
    for _ in range(60):
        try:
            r = P.call('POST', path, body, timeout=300)
            break
        except P.ApiError as e:
            if '429' not in str(e):
                raise
            time.sleep(20)
    else:
        raise SystemExit('429 等了 20 分钟还是满的')
    jid = r.get('background_job_id')
    res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit('失败 ' + json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
    out = res.get('last_response') or {}
    P.log_usage(path, {k: v for k, v in body.items() if k not in ('first_frame', 'last_frame')},
                {k: v for k, v in out.items() if k != 'images'}, note)
    ims = []
    for img in out.get('images') or []:
        data = img.get('base64') if isinstance(img, dict) else img
        ims.append(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA'))
    return ims


HOLD = ('stays exactly in this pose without moving: identical pose, identical size and identical position, crisp clean pixel art with a '
        'closed dark outline')
SOLID = ' Solid closed silhouette: arms, legs and everything it carries join the body fully, with no tiny see-through gaps inside the outline.'


class _RefCheck:
    """补帧挑图用的剪影对照，和 px_enemy_redo.py 里的同名函数一模一样（那个文件一 import 就去读主仓库 raw 里的老角色，分支里跑不了）。"""

    @staticmethod
    def _sim(a, b):
        import numpy as np
        A, B = np.asarray(a.convert('RGBA')), np.asarray(b.convert('RGBA'))
        ma, mb = A[..., 3] > 127, B[..., 3] > 127
        iou = (ma & mb).sum() / max(1, (ma | mb).sum())
        both = ma & mb
        cd = np.abs(A[..., :3].astype(int) - B[..., :3].astype(int))[both].mean() / 255 if both.any() else 1
        return iou - 0.3 * cd

    @staticmethod
    def ref_metrics(cand, old):
        import numpy as np
        import sprite_qc as Q
        a = np.asarray(cand.convert('RGBA'))[..., 3] >= Q.ALPHA
        b = np.asarray(old.convert('RGBA'))[..., 3] >= Q.ALPHA
        iou = (a & b).sum() / max(1, (a | b).sum())

        def hw(m):
            ys, xs = np.where(m)
            return (ys.max() - ys.min() + 1, xs.max() - xs.min() + 1) if len(ys) else (0, 0)
        (hn, wn), (ho, wo) = hw(a), hw(b)
        return float(iou), abs(hn - ho) / max(1, ho), abs(wn - wo) / max(1, wo)

    @staticmethod
    def ref_ok(cand, old):
        import sprite_qc as Q
        iou, dh, dw = _RefCheck.ref_metrics(cand, old)
        if not (iou >= Q.REF_IOU and dh <= Q.REF_SIZE and dw <= Q.REF_SIZE):
            return False
        return Q.color_drift(old.convert('RGBA'), cand.convert('RGBA')) <= Q.REF_COLOR

    @staticmethod
    def _shifted(img, dx, dy):
        out = Image.new('RGBA', img.size, (0, 0, 0, 0))
        out.paste(img, (dx, dy))
        if out.getchannel('A').histogram()[0] != img.getchannel('A').histogram()[0]:
            return None
        return out

    @staticmethod
    def align_to(cand, old, r=2):
        """整帧挪 ≤ r 格对上原帧的位置（只对齐，不改像素形状）"""
        best = (_RefCheck.ref_metrics(cand, old)[0], 0, 0, cand)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx == 0 and dy == 0:
                    continue
                sh = _RefCheck._shifted(cand, dx, dy)
                if sh is None:
                    continue
                iou = _RefCheck.ref_metrics(sh, old)[0]
                if iou > best[0] + 1e-9:
                    best = (iou, dx, dy, sh)
        return best[3], (best[1], best[2])

    @staticmethod
    def fit_canvas(c, size):
        import numpy as np
        W, H = size
        if c.size == size:
            return c
        out = Image.new('RGBA', size, (0, 0, 0, 0))
        out.paste(c, ((W - c.width) // 2, (H - c.height) // 2))
        if (np.asarray(out)[..., 3] > 0).sum() != (np.asarray(c)[..., 3] > 0).sum():
            return None
        return out


def fixrig(anim_dir, motion, loop='1', tries='6', seed0='9600', only=''):
    """逐帧补（规矩同 px_enemy_redo.fix，只是不建角色、改用 pixminimax 的起止帧）：一段里过不了质检的帧，用
    interp（前一帧→后一帧）/ hold（原帧→原帧，原姿势重画）/ fwd（原帧→后一帧）/ back（前一帧→原帧）重出 4 帧，
    挑「锁色板后过质检 + 整帧挪 ≤ 2 格对齐后和原帧剪影 IoU ≥ 0.85、高宽变化 ≤ 8%、颜色对得上」里最像原帧的一张换上。
    不在原图上改像素。循环动作（loop=1）只看第 1–8 帧（第 0 帧是输入原图，导出时扔掉），前后帧按循环接。
    → <段>_fixed/NN.png（第 0 帧原样）+ fix_log.json；候选存 <段>_fixcand/，下次先挑旧候选、不花次数。"""
    RD = _RefCheck
    import px_palette as PAL
    import sprite_qc as Q
    d = OUT / anim_dir
    fs = sorted(d.glob('*.png'))
    orig = [Image.open(p).convert('RGBA') for p in fs]
    frames = list(orig)
    seq = list(range(1, len(fs))) if loop == '1' else list(range(len(fs)))
    stem = d.name[len('anim_'):]
    name = max((k for k in JOBS if stem.startswith(k)), key=len, default=stem)
    desc = MOTION.get(motion, motion).replace('{keep}', _KEEP.get(name, ''))

    def ok(im):
        r, _ = Q.check(PAL.snap(im, 'enemy'))
        return r['small_holes'] == 0 and r['strays'] == 0 and r['parts'] == 0
    candd = OUT / (d.name + '_fixcand')
    candd.mkdir(exist_ok=True)
    log = []
    n = len(seq)
    only = [int(v) for v in only.split(',')] if only else None     # 只补这几帧（倒下这种不循环的，别的坏帧导出时整帧抽掉）
    for j, i in enumerate(seq):
        if ok(frames[i]) or (only is not None and i not in only):
            continue
        prev = frames[seq[(j - 1) % n]] if (loop == '1' or j > 0) else None
        nxt = frames[seq[(j + 1) % n]] if (loop == '1' or j < n - 1) else None

        def judge(paths):
            picks = []
            for pth in paths:
                cd = RD.fit_canvas(Image.open(pth).convert('RGBA'), orig[i].size)
                if cd is None or not ok(cd):
                    continue
                cd2, sh = RD.align_to(cd, orig[i])
                if ok(cd2) and RD.ref_ok(cd2, orig[i]):
                    picks.append((cd2, sh, pth.name))
            return max(picks, key=lambda q: RD._sim(q[0], orig[i])) if picks else None
        best = judge(sorted(candd.glob(f'{i:02d}_*.png')))
        hows = [h for h in ('interp', 'hold', 'fwd', 'back', 'interp', 'hold') if not (h in ('interp', 'fwd') and nxt is None)
                and not (h in ('interp', 'back') and prev is None)]
        spent = 0
        for t, how in enumerate(hows):
            if best is not None or spent >= int(tries):
                break
            sd = int(seed0) + i * 20 + t
            tag = f'{i:02d}_{how}_{sd}'
            if not sorted(candd.glob(f'{tag}_*.png')):
                st, en = {'hold': (orig[i], orig[i]), 'interp': (prev, nxt), 'fwd': (orig[i], nxt), 'back': (prev, orig[i])}[how]
                body = {'first_frame': b64(st), 'last_frame': b64(en), 'frame_count': 4, 'seed': sd, 'no_background': True,
                        'description': (HOLD if how == 'hold' else desc) + SOLID, 'subject_description': SUBJECT.get(name, name),
                        'initial_pose': 'mid-stride' if 'walk' in motion else 'in the middle of the motion',
                        'view': 'high top-down', 'direction': FACING.get(name, 'east'), 'drift_threshold': 0.0}
                ims = _run('/animate-pixminimax', body, f'机位草图补帧 {d.name} 第 {i} 帧 {how}')
                spent += 1
                for k, im in enumerate(ims[1:], 1):          # 第 0 帧是交上去的起始帧
                    im.save(candd / f'{tag}_{k}.png')
            best = judge(sorted(candd.glob(f'{tag}_*.png')))
        if best is not None:
            frames[i] = best[0]
            iou = RD.ref_metrics(best[0], orig[i])[0]
            log.append({'frame': i, 'ok': True, 'cand': best[2], 'shift': best[1], 'iou': round(iou, 3), 'spent': spent})
            print(f'  第 {i} 帧：补上了（{best[2]}，IoU {iou:.2f}，挪 {best[1]}）', flush=True)
        else:
            log.append({'frame': i, 'ok': False, 'spent': spent})
            print(f'  第 {i} 帧：没补上（花了 {spent} 次）', flush=True)
    outd = OUT / (d.name + '_fixed')
    outd.mkdir(exist_ok=True)
    for k, f in enumerate(frames):
        f.save(outd / f'{k:02d}.png')
    (outd / 'fix_log.json').write_text(json.dumps({'src': d.name, 'loop': loop, 'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
    bad = [i for i in seq if not ok(frames[i]) and (only is None or i in only)]
    print(d.name, '结果：', n - len(bad), '/', n, '帧过关', '坏帧', bad, '余额', P.generations_left(), flush=True)


def base(src, key, size='64'):
    """选中的候选图原样放到更大的画布上（不改像素，只加透明边：倒下时横着躺要地方）→ _rig/<怪>_base.png"""
    im = Image.open(OUT / f'gen_{src}.png' if not Path(src).exists() else src).convert('RGBA')
    im = im.crop(im.getbbox())
    n = int(size)
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c.alpha_composite(im, ((n - im.width) // 2, n - im.height - 6))
    c.save(OUT / f'{key}_base.png')
    print(key, '←', src, im.size, '画布', n)


def big(key, size='96', scale='1.5'):
    """精英（2026-11-29，Jacky：「可以，接着改精英」）：普通版底图 → PixelLab /resize 原生放大 1.5 倍（同一个造型重画，不是代码拉伸），
    放到 size 画布底部 → _rig/<怪>_elite_base.png，再照普通版一样出动作。"""
    src = Image.open(OUT / f'{key}_base.png').convert('RGBA')
    im = src.crop(src.getbbox())
    pad = Image.new('RGBA', (im.width + 2, im.height + 2), (0, 0, 0, 0))
    pad.alpha_composite(im, (1, 1))
    w, h = pad.size
    k = float(scale)
    tw, th = int(round(w * k / 4)) * 4, int(round(h * k / 4)) * 4
    body = {'description': SUBJECT.get(key, key), 'reference_image': b64(pad), 'reference_image_size': {'width': w, 'height': h},
            'target_size': {'width': tw, 'height': th}, 'view': 'high top-down', 'direction': FACING.get(key, 'east'),
            'no_background': True}
    before = P.generations_left()
    r = P.call('POST', '/resize', body, timeout=300)
    img = r.get('image') or {}
    data = img.get('base64') if isinstance(img, dict) else img
    if not data and r.get('background_job_id'):
        j = P.wait_job(r['background_job_id'], quiet=True)
        img = (j.get('last_response') or {}).get('image') or {}
        data = img.get('base64') if isinstance(img, dict) else img
    P.log_usage('/resize', {k2: v for k2, v in body.items() if k2 != 'reference_image'}, {}, f'精英放大 {key}')
    out = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA')
    out.save(OUT / f'{key}_elite_big_raw.png')
    fig = out.crop(out.getbbox())
    n = int(size)
    c = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c.alpha_composite(fig, ((n - fig.width) // 2, n - fig.height - 8))
    c.save(OUT / f'{key}_elite_base.png')
    print(key, pad.size, '→', out.size, '身子', fig.size, '花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


EDITS = {
    # 焊枪嘴那点常亮的小火苗，出动作时会跳开 1–2 格（散点）、倒下时烧成一团火星：平时熄火，喷火那段才点火（2026-11-28）
    'unlit': 'the welding torch is switched off: remove the small flame at the torch nozzle, the nozzle is plain dark metal, '
             'everything else stays exactly the same',
}


def edit(src, what='unlit', *seeds):
    """在选中的图上改一句（edit-image-pixen，64×64 一次约 1 次）→ _rig/<图名>_<what>_<种子>.png"""
    src = Path(src) if Path(src).exists() else OUT / f'{src}.png'
    im = Image.open(src).convert('RGBA')
    for sd in seeds or ('7791',):
        before = P.generations_left()
        body = {'image': b64(im), 'description': EDITS[what], 'seed': int(sd), 'no_background': True}
        r = P.call('POST', '/edit-image-pixen', body, timeout=300)
        jid = r.get('background_job_id')
        res = P.wait_job(jid, quiet=True) if jid else {'status': 'completed', 'last_response': r}
        if res.get('status') != 'completed':
            print('失败', sd, json.dumps(res.get('last_response'), ensure_ascii=False)[:300])
            continue
        out = res.get('last_response') or {}
        P.log_usage('/edit-image-pixen', {'seed': int(sd), 'src': src.name, 'what': what}, {k: v for k, v in out.items() if k not in ('image', 'images')},
                    f'机位草图改图 {src.stem} {what}')
        img = out.get('image') or (out.get('images') or [None])[0]
        data = img['base64'] if isinstance(img, dict) else img
        p = OUT / f'{src.stem}_{what}_{sd}.png'
        Image.open(io.BytesIO(base64.b64decode(data))).save(p)
        print(p.name, '花了', round(before - P.generations_left(), 2), '余额', P.generations_left(), flush=True)


def adopt(anim_dir, key, kind, frames='0-8', direction='east'):
    """选中的一段 → raw/…/forge_enemies/<怪>_rig/<动作>_<种子>/<朝向>/NN.png，并在 chosen.json 记 <怪>:<动作>:<朝向>。
    导出脚本（px_forge_enemies_export.py 的 RIG）对这种怪只认这里登记的段，不再回落到老角色上的动作。
    frames：'1-8'（循环动作扔掉第 0 帧原图）或 '0,1,2,…'"""
    import px_forge_enemies as FE
    d = OUT / anim_dir if (OUT / anim_dir).exists() else Path(anim_dir)
    src = sorted(d.glob('*.png'))
    if '-' in frames:
        a, b = (int(v) for v in frames.split('-'))
        idx = list(range(a, b + 1))
    else:
        idx = [int(v) for v in frames.split(',')]
    seed = d.name.rsplit('_', 1)[-1]
    rel = f'{key}_rig/{kind}_{seed}'
    dst = FE.OUT / rel / direction
    dst.mkdir(parents=True, exist_ok=True)
    for old in dst.glob('*.png'):
        old.unlink()
    for j, i in enumerate(idx):
        Image.open(src[i]).save(dst / f'{j:02d}.png')
    FE.edit_json(FE.OUT / 'chosen.json', lambda c: {**c, f'{key}:{kind}:{direction}': {'folder': rel, 'dropped': True, 'from': d.name, 'frames': idx}})
    print(key, kind, '←', d.name, idx)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == 'anim':
        anim(*a[1:])
    elif a and a[0] == 'adopt':
        adopt(*a[1:])
    elif a and a[0] == 'fixrig':
        fixrig(*a[1:])
    elif a and a[0] == 'big':
        big(*a[1:])
    elif a and a[0] == 'base':
        base(*a[1:])
    elif a and a[0] == 'edit':
        edit(*a[1:])
    elif a and a[0] in JOBS:
        gen(*a)
    else:
        raise SystemExit(__doc__)

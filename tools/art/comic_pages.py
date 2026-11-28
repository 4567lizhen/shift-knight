"""漫画改版：真漫画书那样的分页分镜（2026-11-28 Jacky：「故事性有点不太行……你可以多画两页……像 Comics Book 那种，就是分镜啊，
然后镜头不一样……要模仿真实的漫画书一样，分镜那种边框」）。

    python tools/art/comic_pages.py char smith                 # 老铁匠的角色参考图（C 画风）
    python tools/art/comic_pages.py gen 1_1 [A B ...]          # 出某一页的格（不写格 = 整页），到 review/美术样张/四格漫画/分页/格/<页>_<格>.png
    python tools/art/comic_pages.py page 1_1 [1_2 ...]         # 拼页：纸面、黑框、斜格 → review/美术样张/四格漫画/分页/<页>.png（+ 带格号的样张）
    python tools/art/comic_pages.py publish                    # 拼好的页 → public/assets/art/comic/page_<页>.webp（WebP 质量 90，同主线的换法）

一页 = 一屏 16:9（1920×1080），每页 3–5 格、大小不一，部分格子边是斜的。格子按 PAGES 里的顺序一格格亮（manifest 里写 panels）。
页编号：<组>_<第几页>。组 1 开场（3 页）、2 地牢后（1 页）、3 熔炉后（1 页）、4 结局（2 页）。
画面里不画字（2026-11-28 Jacky：「不加，纯画面」——不要旁白、对白，也不留字幕条的位置，剧情全靠画面讲）。
出图走 comic_gen.codex（Codex image_gen，--model gpt-6-astra），画风 C（平涂剪影），每格带画风基准 + 出场人物的角色参考图。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comic_gen as CG  # noqa: E402

ROOT = CG.ROOT
REFS = CG.REFS
OUT = ROOT / 'review' / '美术样张' / '四格漫画' / '分页'
CELLS = OUT / '格'
PUB = ROOT / 'public' / 'assets' / 'art' / 'comic'
W, H = 1920, 1080
BORDER = 6
PAPER = (232, 224, 204)

SMITH = """The village blacksmith: a stout, broad-shouldered old woman, grey hair in a thick braid tied up under a dark red headscarf, soot smudges on her kind but stern face, sleeves rolled up over thick strong forearms, a heavy scorched brown leather apron, thick leather gloves, a big hammer hanging from her belt."""
VILLAGERS = """The villagers: ordinary medieval peasants in simple brown, beige and muted blue clothes."""
HERO_BEFORE = """The hero BEFORE he was rebuilt: a knight in plain dented steel plate armor and ordinary leather boots, a battered steel helmet with a closed visor hiding his whole face, spiky white hair bursting out of the top of the helmet; NO backpack, NO boiler, NO mask, NO roller-skate wheels."""
CHARS = dict(CG.PROD_CHAR, smith=SMITH, villagers=VILLAGERS, hero_before=HERO_BEFORE)
NAMES = dict(CG.NAMES, smith='the old blacksmith woman', villagers='the villagers', hero_before='the hero (the white-haired knight, before he was rebuilt)')

COMMON = """A single wordless comic book panel for an indie action game called Shift Knight (story cutscene).
Absolutely no text: no letters, no words, no speech bubbles, no captions, no sound effects, no panel border, no frame, no signature, no watermark. One single scene, not a grid of panels.
Simple, readable staging with one clear focal point and little clutter; it is read in about three seconds.
Color code: the hero's boiler core and fire are warm orange; everything the villain made (monster implants, tubes, his machines' glow) is toxic green #7CFF4F.
"""

REF_DESC = dict(CG.REF_DESC)
REF_DESC.update({
    'sheet_smith.png': 'the model sheet of the old blacksmith woman: she must look exactly like this (red headscarf, grey braid, leather apron, hammer)',
    'comp_forge.png': 'the earlier panel of the village forge: reuse the same room, hearth, anvil and workbench',
})

# 每页：格号 → (框（四个角，顺时针，左上起），镜头 + 画面, 出场人物, 额外参考图)
# 框里 x、y 都是 1920×1080 页面上的像素；斜格只是左右边是斜的。格子按这里的顺序亮。
def R(x0, y0, x1, y1, dl=0, dr=0):
    """矩形框；dl / dr = 左边 / 右边下端比上端往右挪多少（做斜边）"""
    return [(x0, y0), (x1, y0), (x1 + dr, y1), (x0 + dl, y1)]


PAGES = {
    '1_1': [
        ('A', R(36, 36, 1884, 456), """EXTREME WIDE establishing shot at dusk: a small medieval village with thatched cottages, a windmill and golden wheat fields in front; behind it a colossal mechanical castle looms over half the sky, belching black smoke, toxic green light seeping down its walls. Tiny villagers walk home on the road.""",
         [], ['ref_castle.png']),
        ('B', R(36, 474, 620, 1044), """MEDIUM SHOT inside a dim workshop deep in the castle, lit by toxic green light: the villain Malvex bends over a workbench, his four spider-like mechanical arms bolting gears and green glowing tubes into a struggling wild boar strapped down; half-built mechanical monsters hang on chains behind him.""",
         ['malvex', 'monsters'], ['ref_boar.png']),
        ('C', R(638, 474, 1240, 1044, dr=-40), """WIDE SHOT at night: mechanical monsters (iron-plated boars, gear-studded goblins with green glowing eyes) drag screaming villagers in iron cages on wheels out of the burning village, toward the castle on the horizon.""",
         ['monsters', 'villagers'], ['ref_boar.png']),
        ('D', R(1258, 474, 1884, 1044, dl=-40), """DYNAMIC LOW-ANGLE ACTION SHOT at night in the burning village: the hero (not yet rebuilt) is smashed into the air by a charging armored iron boar, his sword spinning away, pieces of his armor flying. He loses.""",
         ['hero_before', 'monsters'], ['ref_boar.png']),
    ],
    '1_2': [
        ('A', R(36, 36, 700, 1044), """TALL MEDIUM-WIDE SHOT in the rain at night: the old blacksmith woman drags the broken, unconscious knight (battered steel helmet with closed visor, white hair, dented plain armor) by his arms through the mud toward the glowing open door of her forge.""",
         ['hero_before', 'smith'], []),
        ('B', R(718, 36, 1884, 400), """CLOSE-UP inside the forge: the blacksmith's thick gloved hands pull a glowing orange furnace core out of the gutted wreck of a dead iron boar monster, sparks and steam; the boar's tusked head lies at the side.""",
         ['smith', 'monsters'], ['ref_boar.png']),
        ('C', R(718, 418, 1290, 700), """CLOSE-UP: a hammer strikes red-hot rivets, bolting a small boiler with a round orange furnace window onto the bare armored back of the hero, who lies face-down and unconscious on a workbench (only his back and white hair are visible); sparks fly. Setting: inside the warm village forge (stone hearth fire, wooden beams, tools hanging on the wall); NO green light, NO glass tanks, NO factory, NO chimneys outside, none of the villain's machines.""",
         ['hero_before'], []),
        ('D', R(1308, 418, 1884, 700), """CLOSE-UP: on an anvil, a smooth brass-and-iron mechanical face mask with two round dark goggle lenses and a riveted breathing grille is being hammered into shape; glowing sparks. Setting: inside the warm village forge (stone hearth fire, wooden beams, tools hanging on the wall); NO green light, NO glass tanks, NO factory, NO chimneys outside, none of the villain's machines.""",
         [], []),
        ('E', R(718, 718, 1884, 1044), """WIDE SHOT inside the warm firelit forge: the rebuilt masked hero sits up on the heavy workbench, waking, one hand on his masked head; his boiler backpack glows orange with a wisp of steam, roller-skate wheels under his iron boots; the blacksmith stands at the side with her arms crossed, watching him.""",
         ['hero', 'smith'], []),
    ],
    '1_3': [
        ('A', R(36, 36, 820, 560), """CLOSE-UP INSERT: the blacksmith's gloved finger taps the round brass pressure gauge on the hero's boiler backpack; the gauge has a big red danger zone and the needle points just below it; the hero's masked head is turned toward it in the background, out of focus.""",
         ['hero', 'smith'], []),
        ('B', R(838, 36, 1884, 560), """MEDIUM-WIDE SHOT at dawn: the masked hero stands alone in the empty, ruined village street: smashed doors, an overturned cart, deep wheel tracks and claw marks leading away toward the smoking mechanical castle on the horizon.""",
         ['hero'], ['ref_castle.png']),
        ('C', R(36, 578, 1884, 1044), """PANORAMIC WIDE SHOT in the morning at the edge of the village: the blacksmith points toward a row of wooden training dummies (straw-stuffed sacks on posts) standing in a dirt yard; the masked hero rolls forward on his roller-skate boots, small flames bursting from his heels; the mechanical castle waits far away on the horizon.""",
         ['hero', 'smith'], ['ref_castle.png']),
    ],
    '2_1': [
        ('A', R(36, 36, 1100, 520), """WIDE LOW-ANGLE SHOT at the far end of a dark flooded sewer dungeon (stone arches, rusty pipes, pools of glowing green acid): the masked hero stands on top of a heap of smoking, broken mechanical monster wreckage, sword lowered, panting; his boiler glows deep red-hot and blasts steam.""",
         ['hero', 'monsters'], []),
        ('B', R(1118, 36, 1884, 520), """CLOSE-UP on the wet dungeon floor: a broken-open iron cage, a villager's straw hat and a small rag doll left behind, drag marks leading to a vertical shaft; green acid glow.""",
         [], []),
        ('C', R(36, 538, 520, 1044), """TALL SHOT looking straight up a vertical stone shaft from the bottom: far above, red-orange furnace light pours down; on a high iron railing at the top stands the small dark silhouette of Malvex with his four spider-like mechanical arms and green glowing monocle, looking down.""",
         ['malvex'], []),
        ('D', R(538, 538, 1000, 1044, dr=40), """CLOSE-UP inside the dark stone shaft: the hero's gloved hand yanks open a brass pressure-release valve on his boiler; a big jet of white steam bursts out; the furnace window cools from red back to orange. No sky.""",
         ['hero'], []),
        ('E', R(1018, 538, 1884, 1044, dl=40), """DYNAMIC DIAGONAL ACTION SHOT inside the tall vertical shaft: the masked hero launches upward onto an iron lift platform, flames jetting from his roller-skate heels, sparks and a streak of fire trailing behind him, chains and counterweights around, red light above. No sky.""",
         ['hero'], []),
    ],
    '3_1': [
        ('A', R(36, 36, 1884, 400), """PANORAMIC WIDE SHOT of a vast forge hall lit by rivers of molten metal: a long assembly line where chained, exhausted villagers are forced to pull chains and pump giant bellows, while hundreds of unfinished mechanical monsters hang from hooks on an overhead conveyor.""",
         ['monsters', 'villagers'], []),
        ('B', R(36, 418, 760, 760, dr=-40), """DYNAMIC ACTION SHOT: the masked hero charges at full speed down the middle of the assembly line, his boiler blazing white-hot, a trail of fire behind him; hanging monsters swing aside. Setting: indoors, inside the vast forge hall (iron girders overhead, channels of molten metal, hanging chains); NO sky, NO sunset, NO castle seen from outside.""",
         ['hero', 'monsters'], []),
        ('C', R(778, 418, 1884, 760, dl=-40), """WIDE SHOT: a huge white-orange explosion bursts from the assembly line; chains snap, the conveyor collapses, freed villagers run away toward an exit, shielding their faces.""",
         ['villagers', 'monsters'], []),
        ('D', R(36, 778, 760, 1044), """CLOSE SHOT among fire and wreckage inside the forge (indoors, no sky): the masked hero kneels on one knee, his armor glowing red-hot and cracked, steam hissing from his boiler; he stares at his own mechanical hand held up in front of his mask.""",
         ['hero'], []),
        ('E', R(778, 778, 1884, 1044), """WIDE LOW-ANGLE SHOT up the outside of the castle's tallest spire at night: at its top Malvex stands beside an enormous glowing toxic green core sphere in a cage of girders, a huge emitter dish on it pointing down at the tiny village far below; the masked hero, small in the lower-left foreground and seen from behind, looks up at it.""",
         ['hero', 'malvex'], []),
    ],
    '4_1': [
        ('A', R(36, 36, 1300, 560), """WIDE SHOT on the round iron platform at the top of the spire under a stormy sky: Malvex lies defeated among his own broken mechanical arms scattered across the floor, his green monocle cracked; the masked hero stands over him, seen from behind, sword lowered. The platform IS the very top of the castle: the rest of the castle is BELOW them (only the edge of the platform and the drop are visible), NOT standing in the distance behind them; stormy sky all around.""",
         ['hero', 'malvex'], []),
        ('B', R(1318, 36, 1884, 560), """CLOSE-UP: the enormous green core is out of control, cracks spreading across its glass, green light leaking out, arcs of green lightning.""",
         [], []),
        ('C', R(36, 578, 560, 1044), """EXTREME CLOSE-UP of the round furnace window and pressure gauge on the hero's boiler backpack: the fire inside burns WHITE-hot, the gauge needle is deep in the red zone, steam everywhere.""",
         ['hero'], []),
        ('D', R(578, 578, 1884, 1044, dl=-60), """BIG DYNAMIC ACTION SHOT: the masked hero shoots like a missile straight at the cracked giant green core, body almost horizontal, sword thrust forward, boiler blazing white-hot, a long trail of white and orange fire behind him; the moment before impact.""",
         ['hero'], []),
    ],
    '4_2': [
        ('A', R(36, 36, 1884, 470), """PANORAMIC WIDE SHOT from the village fields at dawn: the top of the mechanical castle's spire bursts in a huge dome of white light; the toxic green glow along the castle walls goes dark from the top down, the black smoke breaks apart, a pale dawn sky shows through. The whole dome of light is inside the frame. It must read as an EXPLOSION, not a sunrise: a blinding white blast with a shockwave ring, light rays and flying debris bursting out of the top of the spire; NO sun in the sky.""",
         [], ['ref_castle.png']),
        ('B', R(36, 488, 760, 1044), """MEDIUM SHOT at dawn among smoking rubble at the foot of the castle: the blacksmith and a few villagers dig through broken stones and twisted metal; the blacksmith pulls away a beam and finds the hero's armored arm and white hair under the debris. Behind them the castle is dark and silent: NO green glow anywhere, only thin grey smoke drifting away.""",
         ['hero', 'smith', 'villagers'], []),
        ('C', R(778, 488, 1180, 1044), """TALL EXTREME CLOSE-UP: the round furnace window on the half-buried boiler backpack, dark and cold, flickers back to life with a small warm orange glow.""",
         ['hero'], []),
        ('D', R(1198, 488, 1884, 1044), """MEDIUM SHOT in the morning in the same village forge as before: the masked hero sits up on the same workbench, armor scuffed and patched, his boiler letting out a thin calm wisp of steam; the blacksmith and freed villagers stand in the open doorway in warm golden sunlight; through the window the castle on the horizon is quiet, no smoke, no green glow.""",
         ['hero', 'smith', 'villagers'], ['comp_forge.png']),
    ],
}


def bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def gen_size(poly):
    x0, y0, x1, y1 = bbox(poly)
    a = (x1 - x0) / (y1 - y0)
    return ('1536x1024', 1536, 1024) if a > 1.25 else ('1024x1536', 1024, 1536) if a < 0.8 else ('1024x1024', 1024, 1024)


def cell_prompt(page, key):
    poly, body, cast, extra = next((p, b, c, e) for k, p, b, c, e in PAGES[page] if k == key)
    x0, y0, x1, y1 = bbox(poly)
    _, gw, gh = gen_size(poly)
    a = (x1 - x0) / (y1 - y0)
    keep_h = min(1.0, gw / a / gh)
    keep_w = min(1.0, gh * a / gw)
    crop = ''
    if keep_h < 0.95:
        crop = f'The image will be cropped to a {a:.1f}:1 strip: keep every important element inside the central horizontal band (the middle {round(keep_h * 100)}% of the height); the rest is expendable sky, floor or background. '
    elif keep_w < 0.95:
        crop = f'The image will be cropped to a narrower frame: keep every important element inside the central vertical band (the middle {round(keep_w * 100)}% of the width). '
    refs = ['style_C.png'] + [f'sheet_{c}.png' for c in ('hero', 'malvex', 'smith') if c in cast] + extra
    who = ' '.join(CHARS[c] for c in cast)
    named = [c for c in cast if c in NAMES]
    rule = ('Only these characters appear: ' + ', '.join(NAMES[c] for c in named) + '. ') if named else 'No people appear. '
    absent = [c for c in ('hero', 'malvex', 'smith') if c not in cast and not (c == 'hero' and 'hero_before' in cast)]
    rule += ''.join(f'{NAMES[c][0].upper() + NAMES[c][1:]} does NOT appear in this panel. ' for c in absent)
    if 'hero_before' in cast:
        rule += 'The masked, rebuilt version of the hero (brass mask, boiler backpack, roller-skate wheels) does NOT appear. '
    note = 'Attached images, in order: ' + ' '.join(f'{i + 1}) {REF_DESC[r]}.' for i, r in enumerate(refs))
    text = COMMON + crop + '\n' + who + '\n\n' + CG.STYLE['C'] + '\n\nPanel: ' + body + '\n\n' + rule + '\n\n' + note
    return text, [REFS / r for r in refs], gen_size(poly)[0]


def gen(page, keys=None):
    for key, *_ in PAGES[page]:
        if keys and key not in keys:
            continue
        text, files, size = cell_prompt(page, key)
        name = f'{page}_{key}'
        CELLS.mkdir(parents=True, exist_ok=True)
        (CELLS / f'{name}.prompt.txt').write_text(text, encoding='utf-8')
        cmd = [sys.executable, str(CG.CODEX), '--prompt', text, '--out-dir', str(CELLS), '--name', name, '--size', size, '--model', CG.MODEL]
        for f in files:
            cmd += ['--ref', str(f)]
        import subprocess
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        print(name, r.returncode, (r.stdout + r.stderr).strip()[-160:], flush=True)


def char(who):
    body = """A character model sheet for a wordless comic. The same character drawn three times side by side, evenly spaced, full body, standing in a neutral relaxed pose: front view, three-quarter view, back view. Plain dark warm-grey background with a soft orange back light. No text, no labels, no arrows, no color swatches."""
    text = body + '\n' + CHARS[who] + '\n\n' + CG.STYLE['C'] + '\n\nAttached image: ' + REF_DESC['style_C.png'] + '.'
    CG.codex(text, [REFS / 'style_C.png'], CG.CHAR_DIR, f'sheet_{who}')


def fit(img, poly, focus=(0.5, 0.5)):
    """图按「铺满」缩放到框的外接矩形（按 focus 对齐裁切），再用多边形抠出来"""
    x0, y0, x1, y1 = bbox(poly)
    bw, bh = x1 - x0, y1 - y0
    s = max(bw / img.width, bh / img.height)
    im = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    ox = round((im.width - bw) * focus[0])
    oy = round((im.height - bh) * focus[1])
    im = im.crop((ox, oy, ox + bw, oy + bh)).convert('RGBA')
    mask = Image.new('L', (bw, bh), 0)
    ImageDraw.Draw(mask).polygon([(x - x0, y - y0) for x, y in poly], fill=255)
    im.putalpha(mask)
    return im, (x0, y0)


FOCUS = {'4_2_A': (0.5, 0.06)}   # 某一格裁切时偏上 / 偏下（0 = 顶，1 = 底）；4_2_A 的爆炸在原图最上面，默认居中裁会切掉


def paper():
    """纯色纸（2026-11-28 改：原来带一点纸纹，主线的播放器取 (10,10) 一点的颜色去盖没亮的格子，那一点比纸面平均暗 7 个色阶，盖出来是一块块暗方块）"""
    return Image.new('RGBA', (W, H), PAPER + (255,))


def page(pid, numbered=False):
    pg = paper()
    d = ImageDraw.Draw(pg)
    for key, poly, *_ in PAGES[pid]:
        f = CELLS / f'{pid}_{key}.png'
        if f.exists():
            im, at = fit(Image.open(f).convert('RGB'), poly, FOCUS.get(f'{pid}_{key}', (0.5, 0.5)))
            pg.alpha_composite(im, at)
        else:
            d.polygon(poly, fill=(60, 60, 60))
        d.line(poly + [poly[0]], fill=(16, 14, 14), width=BORDER, joint='curve')
        if numbered:
            x0, y0, *_ = bbox(poly)
            d.rectangle([x0 + 10, y0 + 10, x0 + 56, y0 + 46], fill=(255, 255, 255))
            d.text((x0 + 22, y0 + 14), key, fill=(0, 0, 0), font_size=28)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / (f'{pid}_格号.png' if numbered else f'{pid}.png')
    pg.convert('RGB').save(out)
    return out


def publish(pids=None):
    PUB.mkdir(parents=True, exist_ok=True)
    for pid in pids or PAGES:
        src = OUT / f'{pid}.png'
        if src.exists():
            Image.open(src).convert('RGB').save(PUB / f'page_{pid}.webp', 'WEBP', quality=90, method=6)
            print('→', PUB / f'page_{pid}.webp')


GROUP_NAME = {'1': '开场（第一次开始、教学关之前）', '2': '通关第一层 THE UNDERWORKS 后', '3': '通关第二层 THE FORGE 后', '4': '通关第三层 THE SPIRE 后（结局）'}


def manifest(pids):
    """登记 / 更新 comic_page_<页>：一页一行，panels = 各格的框（页面像素，四个角）按亮起顺序。改之前重新读，只改自己的行。"""
    import json
    man = ROOT / 'public' / 'assets' / 'manifest.art.json'
    lines = man.read_text(encoding='utf-8').rstrip().split('\n')
    data = json.loads('\n'.join(lines))
    have = {a['id'] for a in data['assets']}
    for pid in pids:
        g, k = pid.split('_')
        n = sum(1 for p in PAGES if p.startswith(g + '_'))
        e = {'id': f'comic_page_{pid}', 'type': 'image', 'path': f'art/comic/page_{pid}.webp', 'width': W, 'height': H, 'status': 'sample',
             'group': int(g), 'page': int(k), 'pages': n,
             'panels': [{'key': key, 'poly': [list(pt) for pt in poly]} for key, poly, *_ in PAGES[pid]],
             'note': f'漫画第 {g} 组（{GROUP_NAME[g]}）第 {k}/{n} 页，1920×1080 一屏。panels = 各格的框（页面像素，四个角顺时针），按顺序一格格亮。'
                     '画面里没有字（要旁白由代码叠字幕条）。Codex 出图 + tools/art/comic_pages.py 拼页。'}
        row = '    ' + json.dumps(e, ensure_ascii=False)
        if e['id'] in have:
            i = next(i for i, l in enumerate(lines) if f'"id": "{e["id"]}"' in l)
            lines[i] = row + (',' if lines[i].rstrip().endswith(',') else '')
        else:
            j = max(i for i, l in enumerate(lines) if l.strip().startswith('{"id"') or l.strip().startswith('{"type"'))
            if not lines[j].rstrip().endswith(','):
                lines[j] = lines[j].rstrip() + ','
            lines.insert(j + 1, row)
            have.add(e['id'])
    text = '\n'.join(lines) + '\n'
    json.loads(text)
    man.write_text(text, encoding='utf-8')
    print('manifest', len(data['assets']), '→', len(json.loads(text)['assets']))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1]
    if cmd == 'char':
        char(sys.argv[2])
    elif cmd == 'gen':
        gen(sys.argv[2], sys.argv[3:] or None)
    elif cmd == 'page':
        for p in sys.argv[2:]:
            print(page(p), page(p, numbered=True))
    elif cmd == 'publish':
        publish(sys.argv[2:] or None)
    elif cmd == 'manifest':
        manifest(sys.argv[2:])

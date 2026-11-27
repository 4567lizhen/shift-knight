"""四格漫画出图（2026-11-27 主线派：开场 + 每层通关后各 4 格，Codex 出、不要像素风）。

    python tools/art/comic_gen.py style <画风> <格...> [--style-ref 图]   # 画风样张（开场那组），出到 review/美术样张/四格漫画/画风样张/
    python tools/art/comic_gen.py sheet <画风> [组]                       # 一组 4 格拼 2×2 总览
    python tools/art/comic_gen.py char hero|malvex                       # 角色参考图（正式画风），出到 角色参考/
    python tools/art/comic_gen.py make 2_1 2_2 ...                        # 正式出图，出到 review/美术样张/四格漫画/成品/<组>_<格>.png
    python tools/art/comic_gen.py prodsheet <组>                          # 成品一组拼 2×2 总览

画风样张：A 木刻版画 / B 绘本水彩 / C 平涂剪影；正式用 C（选的理由见 docs/记录/美术.md「四格漫画」）。
分镜见 review/美术样张/四格漫画/分镜.md（Jacky 2026-11-27 点头）。
出图走 ~/.claude/scripts/codex-image.py（Codex 内置 image_gen，扣 ChatGPT 套餐额度）；失败就报错，不改走 API。
参考图在 raw/art/comic/refs/：ref_* 从主菜单和怪物图裁的（骑士造型以主菜单为准）；style_C / comp_* 是画风样张里挑的格；
sheet_hero / sheet_malvex 是角色参考图，正式出图时有这个角色出场的格都带上同一张。
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REFS = ROOT / 'raw' / 'art' / 'comic' / 'refs'
CODEX = Path.home() / '.claude' / 'scripts' / 'codex-image.py'
MODEL = 'gpt-6-astra'   # Codex 默认的 gpt-6.1-sol 命令行调不了（2026-11-27），见 codex-image.py 文件头
SAMPLE_DIR = ROOT / 'review' / '美术样张' / '四格漫画' / '画风样张'
PROD_DIR = ROOT / 'review' / '美术样张' / '四格漫画' / '成品'
CHAR_DIR = ROOT / 'review' / '美术样张' / '四格漫画' / '角色参考'

COMMON = """A single wordless comic panel for an indie action game called Shift Knight (story cutscene).
Landscape canvas 1536x1024. It will be shown cropped to 16:9, so keep every important element inside the central horizontal band; the top 8% and bottom 8% are expendable sky or ground.
Absolutely no text: no letters, no words, no speech bubbles, no captions, no sound effects, no panel border, no frame, no signature, no watermark. One single scene, not a grid of panels.
Simple, readable staging with one clear focal point and little clutter; it is read in about three seconds.
Color code: the hero's boiler core and fire are warm orange; everything the villain made (monster implants, tubes, his machines' glow) is toxic green #7CFF4F.
"""

# 画风样张用的旧描述（照主菜单那张露脸的骑士；2026-11-27 发现不对：Jacky 11-25 定了脸一点都不能露，见 docs/记录/美术.md「骑士新造型定稿」）
HERO_OLD = """The hero: a young knight with short messy white hair swept back, brass goggles with teal lenses pushed up on his forehead, steel pauldrons over brown leather and bronze armor, a leather backpack holding a small boiler with a round glowing orange furnace window, a longsword at his hip. After he is rebuilt he has mechanical legs ending in roller-skate wheels."""
# 正式用：游戏里的定稿造型（docs/规范/骑士提示词.md 第 1 段 + 锅炉炉窗 + 脚下滑轮）
HERO = """The hero: an armored steampunk knight whose whole face is ALWAYS hidden behind a smooth brass-and-iron mechanical mask (two round dark goggle lenses with a warm orange glow behind them, a small riveted breathing grille at the mouth, leather straps around the head); his face is never shown. Spiky white hair, completely free on top and at the back, reads as white at a glance. Steel and bronze plate armor with light rust, brown leather, a brown leather-and-brass boiler backpack with two short exhaust pipes and a round furnace window glowing orange, armored gauntlets, heavy iron boots fitted with small roller-skate wheels, a one-handed sword in a brown scabbard at his left hip."""

CHAR = {
    'hero': HERO_OLD,
    # 2026-11-27 正式出图起改成秃顶灰须：样张里他也是一头白发，暗处和骑士容易认混
    'malvex': """The villain Malvex: a hunched old tinkerer with a bald crown, a wispy grey fringe and a long scraggly grey beard (never spiky white hair, so he is never confused with the hero), half of his body mechanical (one metal arm, metal plating over half his face), a single magnifying monocle glowing toxic green, four thin spider-like mechanical arms sprouting from his back, toxic green glowing tubes along his body, a dark leather apron.""",
    'monsters': """The monsters: wild animals and goblins grafted with iron plates, rivets, gears and toxic green glowing tubes and eyes.""",
}
NAMES = {'hero': 'the hero (the white-haired knight)', 'malvex': 'the villain Malvex', 'monsters': 'the monsters'}

STYLE = {
    'A': """Art style: woodcut / linocut print. Bold carved black lines and gouged textures, flat areas of color, visible paper grain. Very limited palette: ink black, warm parchment, dusty brown and rust, plus only two glowing accents: warm orange (hero's boiler, fire) and toxic green (villain's machines). Feels like a page from an old medieval chronicle that got industrial. Not pixel art, not photorealistic.""",
    'B': """Art style: hand-painted storybook illustration in gouache. Soft brush edges, large simple shapes, gentle warm lighting, muted earthy colors with glowing orange and toxic green accents, minimal detail and simple faces. Calm and clear like a picture book. Not pixel art, not photorealistic, no heavy outlines.""",
    'C': """Art style: cinematic flat silhouette art. Almost every form is a flat dark silhouette set against a glowing gradient sky or a back light; inner detail is suggested only by a few rim-light edges. The only bright colors are the accents: the hero's white hair and orange boiler glow, fire, and the villain's toxic green glow. Strong shapes, lots of negative space. Not pixel art, not photorealistic.""",
}


def cast_rule(cast):
    """只写出场的人，没出场的点名「不出现」（2026-11-27：原来每格都写两个人，Codex 就把骑士画进 Malvex 的工坊、把 Malvex 画进铁匠铺）"""
    absent = [NAMES[c] for c in ('hero', 'malvex') if c not in cast]
    rule = ('Only these characters appear: ' + ', '.join(NAMES[c] for c in cast) + '. ') if cast else 'No main characters appear. '
    return rule + ''.join(f'{a[0].upper() + a[1:]} does NOT appear anywhere in this panel. ' for a in absent)


def codex(text, files, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f'{name}.prompt.txt').write_text(text, encoding='utf-8')
    cmd = [sys.executable, str(CODEX), '--prompt', text, '--out-dir', str(out_dir), '--name', name, '--size', '1536x1024', '--model', MODEL]
    for f in files:
        cmd += ['--ref', str(f)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(name, r.returncode, (r.stdout + r.stderr).strip()[-300:], flush=True)
    return r.returncode


# ---------- 画风样张（开场那组，三种画风） ----------
SAMPLE = {
    (1, 1): ("""Panel: establishing shot at dusk. A small medieval village with thatched cottages, a windmill and wheat fields in the foreground. Behind it a colossal mechanical castle looms over half the sky: towers, chimneys and giant gears, belching black smoke, toxic green light seeping down cracks in its walls. Tiny villagers walk home on the road. The castle is the threat; the village is small and warm.""",
             ['ref_castle.png'],
             'Attached reference: the castle and village as pixel art; redraw them in the art style above, keep the layout idea (village in front, mechanical castle behind).'),
    (1, 2): ("""Panel: inside a dim workshop deep in the castle. The villain Malvex stands at a workbench, his four spider-like mechanical arms bolting gears, iron plates and toxic green tubes into a struggling wild boar strapped to the table. Behind him, a row of half-built mechanical monsters hang from chains and hooks. Lit by toxic green light. He is the one who makes the monsters.""",
             ['ref_boar.png'],
             'Attached reference: the finished iron boar monster as pixel art; redraw it in the art style above.'),
    (1, 3): ("""Panel: night, the village under attack. Cottages burn. Mechanical monsters (an armored iron boar, gear-studded goblins) charge in. The hero, BEFORE he was rebuilt (plain steel knight armor, ordinary boots, no backpack, no mechanical legs, white hair, sword), stands in front of frightened villagers and is smashed into the air by the charging iron boar, pieces of his armor flying. He loses; flesh and steel are not enough.""",
             ['ref_knight.png', 'ref_boar.png'],
             'Attached references (pixel art, redraw in the art style above): 1) the hero (here BEFORE he was rebuilt: drop the backpack and the roller-skate legs, keep the white hair and face), 2) the iron boar.'),
    (1, 4): ("""Panel: inside the village blacksmith's forge, warm firelight from the hearth, anvil and hammers. The hero wakes and sits up on a heavy workbench: his legs are now mechanical with roller-skate wheels, and a boiler is strapped to his back, its round furnace window glowing orange with a wisp of steam. On the floor lies the gutted wreck of the iron boar monster, its core taken out. He is half machine now, powered by the same thing as the monsters.""",
             ['ref_knight.png', 'ref_boar.png'],
             'Attached references (pixel art, redraw in the art style above): 1) the hero after he is rebuilt, keep this design, 2) the iron boar whose wreck lies on the floor.'),
}
SAMPLE_CAST = {(1, 1): [], (1, 2): ['malvex', 'monsters'], (1, 3): ['hero', 'monsters'], (1, 4): ['hero', 'monsters']}


def sample_prompt(style, g, p, style_ref):
    body, refs, ref_note = SAMPLE[(g, p)]
    cast = SAMPLE_CAST[(g, p)]
    text = COMMON + ' '.join(CHAR[c] for c in cast) + '\n\n' + STYLE[style] + '\n\n' + body + '\n\n' + cast_rule(cast) + '\n\n' + ref_note
    files = [REFS / r for r in refs]
    if style_ref:
        text += ' The LAST attached image is panel 1 of the same comic: match its art style, palette and line treatment exactly.'
        files.append(Path(style_ref))
    return text, files


# ---------- 正式出图（2026-11-27 主线转达 Jacky 睡前「把任务都干完」，画风由我挑：C 平涂剪影） ----------
PROD = 'C'

REF_DESC = {
    'style_C.png': 'panel 1 of this same comic: match its art style, palette, lighting and edge treatment exactly',
    'sheet_hero.png': 'the model sheet of the hero: he must look exactly like this in every panel (brass mechanical mask hiding his whole face, glowing orange goggle eyes, spiky white hair, steel plate armor, boiler backpack with two exhaust pipes and the round orange window, roller-skate wheels under his boots, sword at left hip)',
    'ref_knight_final.png': "the hero's final game design (front, three-quarter, side, back) as pixel art: keep every design detail, especially the brass mask that hides his whole face",
    'sheet_malvex.png': 'the model sheet of Malvex: he must look exactly like this (bald crown, grey beard, green monocle, metal half, four spider-like mechanical arms)',
    'ref_boar.png': "the iron boar monster as pixel art: redraw it in this comic's style",
    'ref_castle.png': "the castle and village as pixel art: redraw them in this comic's style, keep the layout idea (village in front, mechanical castle behind)",
    'ref_knight.png': "the hero's original game design as pixel art: keep these design details",
    'comp_1_4.png': 'panel 4 of the first chapter: reuse the same room, furniture and camera composition',
}

CHARSHEET = {
    'hero': ("""A character model sheet for a wordless comic. The same character drawn three times side by side, evenly spaced, full body, standing in a neutral relaxed pose: front view, three-quarter view, back view (the back view clearly shows the boiler backpack). Plain dark warm-grey background with a soft orange back light. No text, no labels, no arrows, no color swatches.""",
             ['style_C.png', 'ref_knight_final.png'], {}),
    'malvex': ("""A character model sheet for a wordless comic. The same character drawn three times side by side, evenly spaced, full body, standing hunched: front view, three-quarter view, side view, with his four spider-like mechanical arms spread so their shape reads clearly. Plain dark green-grey background with a soft toxic green back light. No text, no labels, no arrows, no color swatches.""",
               ['style_C.png', 'comp_1_2.png'],
               {'comp_1_2.png': 'a panel of this comic where Malvex already appears: keep his body, mechanical arms, monocle and apron, but give him the bald crown and grey beard described above'}),
}

H = 'the masked hero'
PROD_PANEL = {
    (1, 1): (SAMPLE[(1, 1)][0], ['ref_castle.png'], []),
    (1, 2): (SAMPLE[(1, 2)][0], ['ref_boar.png'], ['malvex', 'monsters']),
    (1, 3): ("""Panel: night, the village under attack. Cottages burn. Mechanical monsters (an armored iron boar, gear-studded goblins) charge in from the left. The hero, BEFORE he was rebuilt (plain steel knight armor, ordinary leather boots, NO backpack, NO boiler, NO mask, NO wheels; a battered steel helmet with a closed visor hides his face, his spiky white hair bursts out of the top), stood in front of villagers and is now smashed into the air by the charging iron boar, pieces of his armor flying. In the lower right, frightened villagers (a mother holding a child, an old man) cower behind where he stood. He loses; flesh and steel are not enough.""",
             ['ref_boar.png'], ['hero', 'monsters']),
    (1, 4): ("""Panel: inside the village blacksmith's forge, warm firelight from the hearth, anvil and hammers. The hero wakes and sits up on a heavy workbench, rebuilt: a boiler backpack is strapped to his back, its round furnace window glowing orange with a wisp of steam; tubes run from it up to the brass mechanical mask that now covers his whole face; roller-skate wheels are fitted under his iron boots. On the floor lies the gutted wreck of the iron boar monster, its core taken out. He is half machine now, powered by the same thing as the monsters.""",
             ['ref_boar.png'], ['hero', 'monsters']),
    (2, 1): (f"""Panel: the far end of a dark flooded dungeon: old stone sewer arches, rusty pipes, pools of glowing green acid on the floor. {H[0].upper() + H[1:]} stands on top of a heap of smoking, broken mechanical monster wreckage (gears, iron plates, a boar tusk, dented goblin helmets), sword lowered, shoulders heaving, panting. His boiler glows deep red-hot and blasts steam. Low camera looking up at him. He won, but he is overheating.""",
             [], ['hero', 'monsters']),
    (2, 2): (f"""Panel: {H}, seen from behind and below, stands at the bottom of a tall vertical stone shaft and looks up. Far above, red-orange furnace light pours down from the top of the shaft; on a high iron railing up there stands the small dark silhouette of Malvex (four spider-like mechanical arms, green glowing monocle) looking down at him. Malvex is watching him; the forge is above.""",
             [], ['hero', 'malvex']),
    (2, 3): ("""Panel: close-up on the hero's shoulder, masked head in profile and the boiler on his back. His gloved hand yanks open a brass pressure-release valve on the boiler and a big jet of white steam bursts out. The boiler's round furnace window is cooling from red back to orange. His masked head tilts back in relief. He is learning to cool himself down. Setting: still inside the dark stone shaft at the bottom of the dungeon, stone walls and rusty pipes behind him, lit by his own orange glow; NO sky, NO sunset, NO outdoor landscape.""",
             [], ['hero']),
    (2, 4): (f"""Panel: {H} launches upward onto an iron lift platform inside the tall vertical shaft, flames jetting from his roller-skate heels, sparks and a streak of fire trailing behind him, chains and counterweights around. Strong diagonal upward motion toward the red light above. On to the next level.""",
             [], ['hero']),
    (3, 1): (f"""Panel: a vast forge hall lit by rivers of molten metal. A long assembly line runs deep into the distance: hundreds of unfinished mechanical monsters (boars, goblins, rats, bats, beetles) hang from hooks on an overhead conveyor chain, their toxic green tubes not yet lit. In the foreground, small and seen from behind, {H} stands staring at the endless line. The monsters are mass-produced here.""",
             [], ['hero', 'monsters']),
    (3, 2): (f"""Panel: {H} charges at full speed straight down the middle of the assembly line. His boiler blazes white-hot and a white-orange shockwave of fire explodes outward from his body; hanging monsters and conveyor chains blast apart around him. He destroys the factory by overheating on purpose.""",
             [], ['hero', 'monsters']),
    (3, 3): ("""Panel: aftermath, among fire and scattered wreckage. The hero kneels on one knee; his armor glows red-hot and is cracked, steam hisses out of leaks in his boiler, whose window flickers weakly. He stares at his own mechanical hand held up in front of his face. His body is close to breaking; he is becoming more machine. Setting: indoors, inside the wrecked forge hall, iron girders and broken conveyor chains overhead, molten metal glowing behind; NO sky, NO sunset, NO view of the castle from outside.""",
             [], ['hero']),
    (3, 4): (f"""Panel: low angle looking up the outside of the castle's tallest spire against a dark smoky sky. At its very top Malvex stands beside an enormous glowing toxic green core sphere held in a cage of girders; a huge emitter dish on it points down at the small village far below (tiny warm windows near the bottom of the safe area). In the lower-left foreground, {H}, seen from behind, looks up at it. The final threat: Malvex will turn the whole village into machines.""",
             [], ['hero', 'malvex']),
    (4, 1): (f"""Panel: the top of the spire, a round iron platform under a stormy sky. Malvex lies defeated among his own broken mechanical arms scattered across the floor, his green monocle cracked. Behind him the enormous green core is out of control: cracks spreading over it, green light leaking out, arcs of energy. {H[0].upper() + H[1:]} stands in the foreground, seen from behind, sword lowered. The boss is beaten, but the giant core is about to blow.""",
             [], ['hero', 'malvex']),
    (4, 2): (f"""Panel: {H} shoots like a missile straight at the cracked giant green core: body almost horizontal, sword thrust forward, boiler blazing white-hot, a long trail of white and orange fire behind him. The moment just before impact. He uses his own overheating to destroy the core.""",
             [], ['hero']),
    (4, 3): ("""Panel: wide shot from the village fields at dawn. The top of the mechanical castle's spire bursts in a huge dome of white light. The toxic green glow along the castle walls is going dark from the top down, the black smoke is breaking apart and a pale dawn sky shows through. The small village sits in the foreground. All of Malvex's machines stop. Framing: the castle sits lower and smaller in the frame so the whole dome of white light, with sky above it, is clearly inside the central band of the image and not cut off by the top edge; the light is the biggest, brightest thing in the panel.""",
             ['ref_castle.png'], []),
    (4, 4): (f"""Panel: morning in the same village blacksmith's forge as panel 4 of the first chapter (same room, same camera angle). {H[0].upper() + H[1:]} sits on the same workbench, waking up; his armor is scuffed and patched, his boiler lets out only a thin wisp of white steam and its window glows a calm warm orange. The boar wreck is gone and the floor is swept. Soft golden morning sunlight streams through the window; through it the castle on the horizon stands still, with no smoke and no green glow. Calm and peaceful: he survived and is home.""",
             ['comp_1_4.png'], ['hero']),
}


PROD_CHAR = dict(CHAR, hero=HERO)


def prod_prompt(g, p):
    body, extra, cast = PROD_PANEL[(g, p)]
    before = (g, p) == (1, 3)           # 改造前的骑士：没背包没面具，带角色参考图会被画回改造后的样子
    refs = ['style_C.png'] + (['sheet_hero.png'] if 'hero' in cast and not before else []) + (['sheet_malvex.png'] if 'malvex' in cast else []) + extra
    note = 'Attached images, in order: ' + ' '.join(f'{i + 1}) {REF_DESC[r]}.' for i, r in enumerate(refs))
    text = COMMON + ' '.join(PROD_CHAR[c] for c in cast) + '\n\n' + STYLE[PROD] + '\n\n' + body + '\n\n' + cast_rule(cast) + '\n\n' + note
    return text, [REFS / r for r in refs]


def char_prompt(who):
    body, refs, override = CHARSHEET[who]
    desc = dict(REF_DESC, **override)
    note = 'Attached images, in order: ' + ' '.join(f'{i + 1}) {desc[r]}.' for i, r in enumerate(refs))
    text = body + '\n' + PROD_CHAR[who] + '\n\n' + STYLE[PROD] + '\n\n' + note
    return text, [REFS / r for r in refs]


def grid(files, out_path):
    """4 张拼成 2×2 总览；上下会被 16:9 裁掉的那条压暗，看重要东西有没有出界"""
    from PIL import Image, ImageDraw
    tiles = []
    for f in files:
        im = Image.open(f).convert('RGB').resize((768, 512)) if f.exists() else Image.new('RGB', (768, 512), (40, 40, 40))
        cut = round(512 * (1 - 9 / 16 * 1.5) / 2)           # 3:2 显示成 16:9 时上下各裁掉的高度
        d = ImageDraw.Draw(im, 'RGBA')
        d.rectangle([0, 0, 767, cut], fill=(0, 0, 0, 110))
        d.rectangle([0, 511 - cut, 767, 511], fill=(0, 0, 0, 110))
        tiles.append(im)
    out = Image.new('RGB', (768 * 2 + 12, 512 * 2 + 12), (20, 20, 20))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2) * 780, (i // 2) * 524))
    out.save(out_path)
    return out_path


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    mode = sys.argv[1]
    if mode == 'char':
        codex(*char_prompt(sys.argv[2]), CHAR_DIR, f'sheet_{sys.argv[2]}')
    elif mode == 'make':
        for k in sys.argv[2:]:
            g, p = map(int, k.split('_'))
            codex(*prod_prompt(g, p), PROD_DIR, f'{g}_{p}')
    elif mode == 'sheet':
        st, g = sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1
        print(grid([SAMPLE_DIR / f'{st}_{g}_{p}.png' for p in range(1, 5)], SAMPLE_DIR / f'总览_{st}_{g}.png'))
    elif mode == 'prodsheet':
        g = int(sys.argv[2])
        print(grid([PROD_DIR / f'{g}_{p}.png' for p in range(1, 5)], PROD_DIR / f'总览_第{g}组.png'))
    else:
        ap = argparse.ArgumentParser()
        ap.add_argument('mode')
        ap.add_argument('style')
        ap.add_argument('panels', nargs='+', type=int)
        ap.add_argument('--group', type=int, default=1)
        ap.add_argument('--style-ref')
        a = ap.parse_args()
        for p in a.panels:
            codex(*sample_prompt(a.style, a.group, p, a.style_ref), SAMPLE_DIR, f'{a.style}_{a.group}_{p}')

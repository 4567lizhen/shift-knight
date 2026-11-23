"""概念图出图脚本（定角色长相用，不是游戏素材）。

    python tools/art/gen_concept.py --list
    python tools/art/gen_concept.py knight_v1

出图走 ~/.claude/scripts/codex-image.py（桌面版 Codex 内置 image_gen）。失败就报错退出，不改走 OpenAI API。
原图落在 raw/art/concept/，同时拷一份到 review/美术样张/概念图/ 给 Jacky 看。

每个设定分两部分写：Jacky 定的要点（FIXED）和美术会话补的推敲（SUPPORTING），
这样他否掉哪条，就只改哪条。
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_samples import BG, STYLE  # noqa: E402  样张用的风格段和洋红底段

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art' / 'concept'
REVIEW = ROOT / 'review' / '美术样张' / '概念图'
CODEX_IMAGE = Path.home() / '.claude' / 'scripts' / 'codex-image.py'

COMIC_STYLE = """STYLE: bold American comic-book ink style. Confident black outlines with a thick outer contour and thinner inner lines; flat cel colours with exactly two tones per material and hard-edged shadow shapes; some solid spot blacks and a little halftone-dot shading. Western comic look. NOT anime, NOT manga, NOT chibi, NOT painterly, NOT a 3D render, NO soft gradients, NO glow effects.
"""

PROMPTS = {
    # 2026-11-10 Jacky 口述的骑士：白短发、头上护目镜、上身皮革 + 机械、下身金属轮鞋 + 鞋旁排气管散热
    'knight_v1': dict(size='1536x1024', review_name='骑士概念_v1.png', prompt="""CHARACTER CONCEPT ART SHEET for a 2D action game. One character, shown twice on one sheet:
- LEFT (about 60% of the sheet): the full-body character in 3/4 front view, in a low, ready skating stance (knees bent, one foot slightly forward, weight forward). Everything from the top of the head down to the wheels is fully visible.
- RIGHT (about 40% of the sheet): a large close-up of ONE of his boots in pure side view, showing its mechanical construction clearly.
No text, no labels, no arrows, no numbers, no logos, no frame.

CHARACTER: a medieval knight who skates instead of running. A lean, athletic adult man of about 30 with a calm, confident, slightly cocky expression. Heroic comic proportions, about 6 heads tall, with slightly oversized lower legs and boots (they are the focus of the design). Not a child.

FIXED DESIGN POINTS (all five must be clearly present):
1. Short white hair - cropped short and a little windswept. NOT long hair.
2. A pair of brass-rimmed leather goggles worn pushed up on the forehead / top of the head (not covering the eyes).
3. Upper body: medieval leather gear mixed with machine parts - a fitted brown leather jerkin (brigandine) with rivets and buckled straps over a padded off-white shirt, leather gloves, a leather sword belt, and ONE steel pauldron on the left shoulder only.
4. The lower body is the star of the design: tall, heavy, ALL-METAL mechanical boots that reach just below the knee (boot and shin armour are one single piece). Each boot rolls on exactly TWO wheels set in one line, front and back (inline): the rear wheel is clearly larger (it is the powered drive wheel), the front wheel is smaller.
5. Beside each boot, on the outer ankle, two short exhaust pipes point backward and slightly upward, like a motorcycle exhaust. They vent the heat of the boots.

SUPPORTING MECHANICAL LOGIC (believable and functional, no decorative clutter):
- A row of cooling fins on the back of each metal shin.
- A compact power pack on the lower back at belt level (a small round engine core with one pressure gauge), with two armoured hoses running down the outside of the thighs into the tops of the boots.
- A steel slide plate on the outside of each knee and shin, for sliding low through sharp turns.
- The wheels have visible hubs and an axle fork; a small chain or gear drive runs to the rear wheel.
- He holds a plain one-handed medieval arming sword in his right hand, pointing down.

COLOURS: white hair; warm dark-brown leather; bright steel and polished brass for all machinery; off-white shirt. No red, no orange, no cyan, no magenta, no green anywhere. The exhausts are cold: no flames, no smoke, no glow.

""" + COMIC_STYLE + """
BACKGROUND: one flat, plain, light warm-grey paper colour. No scenery. Only a small flat contact shadow under the wheels.
"""),

    # 2026-11-10 Jacky 看完 v1 提的 8 条：
    #   1 轮子改成暴走鞋那样，脚后跟一个小轮，去掉前轮，轮子别占鞋太多（不然像踩轮滑鞋）
    #   2 下半身动力套件做旧、锈迹斑斑（古遗迹里挖出来的）   3 排气管更夸张
    #   4 散热鳍片风格对，加更多                               5 铆钉带铜锈
    #   6 背上（或腰带上）要有动力背包，鞋的动力得有来源       7 盔甲重做：层次更复杂、更多套件和小装备，机械朋克战士
    #   8 去掉轮子上摩托车链条一样的东西
    # 用法：python tools/art/gen_concept.py knight_v2 --ref raw/art/concept/knight_v1.png
    'knight_v2': dict(size='1536x1024', review_name='骑士概念_v2.png', prompt="""CHARACTER CONCEPT ART SHEET, revision 2, for a 2D action game. The attached image is revision 1 of the same character.
KEEP from the reference: the same man (same face, short hair, goggles pushed up on the forehead), the same heroic comic proportions, the same bold comic ink style and flat colouring, and the STYLE of the cooling fins on the shins.
CHANGE everything listed under CHANGES below. Where the reference and this text disagree, this text wins.

SHEET LAYOUT - three drawings of the same character on one sheet, the two figures at the same scale:
- LEFT: full body, 3/4 FRONT view, standing ready: one foot flat on the ground, the other foot tipped back onto its heel with the toe raised.
- MIDDLE: full body, 3/4 BACK view, showing the power backpack and how its pipes run down into the boots.
- RIGHT: a large close-up of ONE boot in pure side view.
No text, no labels, no arrows, no numbers, no logos, no frame.

CHARACTER: a medieval knight turned machine-punk warrior. He dug an ancient set of power gear out of old ruins and wears it over his own medieval kit. A lean, athletic man of about 30, calm and slightly cocky. About 6 heads tall.

CHANGES (every one of these must be clearly visible):
1. WHEELS: each boot has exactly ONE small wheel, set inside the heel like early heel-wheel sneakers: only the lower third of the wheel peeks out under the heel. There is NO front wheel at all - the front of the sole is a flat armoured metal toe that rests directly on the ground. The wheel is small, less than a quarter of the length of the boot. He must NOT look like he is wearing roller skates or inline skates; at a glance these are heavy armoured boots.
2. NO chain, NO sprocket, NO bicycle or motorcycle parts anywhere. The drive is fully enclosed inside a chunky riveted iron heel housing.
3. RUST: all the lower-body power gear (boots, shin armour, knee plates, heel housings) is ancient, weathered dark iron - pitted and scratched, with patches and streaks of brown rust. It looks dug out of a ruin, not factory-new. The cooling fins and the exhaust pipes are blackened, sooty dark iron.
4. EXHAUST PIPES, bigger and more exaggerated: from each heel housing three long exhaust pipes sweep backward and upward along the outside of the calf, like hot-rod headers, ending in flared tips. They are cold: no flames, no smoke, no glow.
5. MORE COOLING FINS: keep the fin style of the reference but add many more - a tall stack of fins down the whole back of each shin, plus shorter fin blocks on the outer side of each calf and on the thigh units.
6. RIVETS and brass fittings carry a dull blue-green verdigris patina (old corroded copper), not shiny new brass.
7. POWER SOURCE: he carries a power backpack on his back - an ancient engine core in a riveted iron frame, with one round pressure gauge, a small rack of cooling fins and two short exhaust stacks - held on by leather harness straps that cross the chest. Two thick armoured pipes run from the backpack down behind the hips and legs into the heel housings. It must be obvious that the backpack is what powers the boots.
8. ARMOUR REDESIGN: much richer layering - a machine-punk warrior, not a plain leather vest. Layers from the inside out: padded off-white gambeson, then a riveted brown leather brigandine, then steel plate pieces (a gorget at the neck, a layered articulated pauldron on the LEFT shoulder, a partial chest plate, tassets at the hips, an elbow cop), then leather harness straps and belts. Plus many small kits: belt pouches, a tool roll, two glass vials, a coiled cable, a wrench, a bracer with a small dial gauge on the left forearm, and a mechanical gauntlet on the left hand. Asymmetric: the right (sword) arm stays lighter, the left side is heavier. A plain one-handed medieval arming sword in the right hand.

COLOURS: pure white hair all over, including the sides; warm dark-brown leather; off-white gambeson; upper-body plate in worn steel; lower-body gear in dark rusty iron; brass fittings with verdigris. No bright red, no orange glow, no bright cyan, no magenta, no neon green.

""" + COMIC_STYLE + """
BACKGROUND: one flat, plain, light warm-grey paper colour, fully opaque. No scenery. Only a small flat contact shadow under the boots.
"""),
}

# 2026-11-10 Jacky 看完 v2：「长相差不多是那个样子，但小怪偏卡通、这个人偏写实，对不上；
# 这样的人我没法带入到场景里去看。」→ 同一个设定，按小怪样张的卡通画法重画成游戏视角，两档头身比。
# 用法：python tools/art/gen_concept.py knight_v3_toon_a --ref raw/art/concept/knight_v2.png --ref raw/art/enemy_rivet_goblin.png
TOON_HEAD = """Two reference images are attached.
- Reference 1 is the CHARACTER DESIGN to follow (a concept sheet with a front view, a back view and a boot close-up). Keep his identity and every signature part of the design.
- Reference 2 is the ART STYLE to match exactly: it is an enemy sprite from the same game. Match its cartoon look - chunky simplified shapes, very thick near-black outline, flat two-tone cel colours, small hard white highlights, the same low level of detail, the same camera angle.
TASK: redraw the knight of reference 1 as a game sprite in the cartoon style of reference 2, so that the two would look right standing next to each other in the same game. He must look like a cartoon character, NOT like a realistic comic-book illustration.

"""
TOON_VIEW = """VIEW:
- A character sprite for a top-down 2D action game, camera tilted about 45 degrees from above (3/4 top-down), so we see the top of the head, the shoulders and part of the backpack.
- The character faces RIGHT in a 3/4 side view.
- One single character only, whole body inside the canvas with a clear magenta margin on every side.
"""
TOON_BODY = """SIGNATURE PARTS (keep all of them, but simplify and ENLARGE them so they still read when the sprite is only 96 pixels tall; drop tiny clutter):
- Short pure-white hair; brass goggles pushed up on the forehead; a confident grin.
- Layered upper body: off-white padded sleeves, a brown leather brigandine with two crossed harness straps, a steel gorget at the neck, ONE big layered steel pauldron on the left shoulder, a mechanical gauntlet on the left hand, one or two belt pouches only.
- A power backpack on his back: a riveted rusty iron box with one round gauge and two short exhaust stacks. Two thick ribbed pipes run from it down to the boots.
- Huge, heavy, ancient rusty-iron boots up to the knee - they are the star of the design, about 40% of his height. A tall stack of cooling fins down the back of each shin. Three big flared exhaust pipes sweep back and up from each heel. One small wheel hidden in each heel; NO front wheel; flat iron toe. No chain.
- A plain one-handed sword in the right hand, trailing behind him.
POSE: speeding to the right, leaning forward, gliding on his heel wheels with one leg forward, like a speed skater pushing off.
COLOURS: white hair; warm brown leather; off-white sleeves; worn light steel on the upper body; dark iron with brown rust patches on the boots and the backpack; brass with a little blue-green verdigris on rivets. No red, no orange glow, no cyan, no magenta, no neon green. No flames, no smoke.
"""
PROMPTS['knight_v3_toon_a'] = dict(size='1024x1024', review_name=None, prompt=TOON_HEAD + STYLE + TOON_VIEW + """PROPORTIONS: cartoon-heroic, about 4 heads tall - a slightly big head, big hands, oversized boots, but still a lean adult man.
""" + TOON_BODY + BG)
PROMPTS['knight_v3_toon_b'] = dict(size='1024x1024', review_name=None, prompt=TOON_HEAD + STYLE + TOON_VIEW + """PROPORTIONS: chunky cartoon, about 2.5 to 3 heads tall - the same squat proportions as the enemy in reference 2: big head, short torso, big hands, enormous boots. Still clearly an adult man, not a child.
""" + TOON_BODY + BG)

# 2026-11-10 Jacky：脚本搭的 Blender 模型「完全不行」，改用 Tripo。Tripo 要一张适合建模的图：
# 站直、A 字站姿、四肢互不遮挡、能看到背包。用概念图 A 当造型和画风参考。
# 用法：python tools/art/gen_concept.py knight_apose --ref raw/art/concept/knight_v3_toon_a.png
PROMPTS['knight_apose'] = dict(size='1024x1536', review_name=None, prompt="""The attached image is the approved design of a game character, in the approved cartoon art style.
TASK: draw the SAME character in the SAME cartoon style as a clean reference for building a 3D model.

""" + STYLE + """POSE (important - this is a modelling reference, not an action shot):
- Full body, standing upright and relaxed. NOT leaning, NOT running.
- A-POSE: both arms straight and held away from the body at about 40 degrees; legs straight, feet shoulder-width apart, both boots flat on the ground.
- Nothing overlaps: the arms do not touch the torso, the legs do not touch each other, the exhaust pipes do not cover the boots, the sword does not cross the body.
VIEW:
- 3/4 front view: the character is turned about 35 degrees to one side, so we see his front and one whole side. Camera at chest height looking very slightly down. No perspective distortion.
- The power backpack must be clearly visible: its two exhaust stacks rise above his shoulders, the body of the pack shows behind his side, and the two ribbed pipes run from it down behind the legs into the heels.
- One single character, the whole body inside the canvas with a clear margin on every side.
PROPORTIONS: exactly as in the reference - cartoon-heroic, about 4 heads tall, slightly big head, big hands, oversized boots.
KEEP EVERY SIGNATURE PART of the reference:
- Short pure-white swept-back hair; brass goggles pushed up on the forehead; confident smirk.
- Off-white padded sleeves; brown leather brigandine with two crossed harness straps and brass buckles; steel gorget; ONE layered steel pauldron on the left shoulder; mechanical gauntlet and a dial gauge on the left forearm; one belt pouch.
- Power backpack: riveted rusty iron box with a round gauge and two short exhaust stacks.
- Huge ancient rusty-iron boots up to the knee: a tall stack of cooling fins down the back of each shin; three big flared exhaust pipes sweeping back and up from each heel; one small wheel hidden in each heel; no front wheel; flat iron toe; no chain.
- A plain one-handed sword held in the right hand, pointing straight down beside the leg.
COLOURS: as in the reference. No red, no orange glow, no cyan, no magenta, no neon green. No flames, no smoke.
LIGHTING: flat and even. No cast shadow on the ground.
""" + BG)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--ref', action='append', default=[])
    a = ap.parse_args()
    if a.list or not a.names:
        for k, v in PROMPTS.items():
            print(f'{k:24s} {v["size"]}  → {v.get("review_name") or "（只留原图）"}')
        return
    for name in a.names:
        if name not in PROMPTS:
            sys.exit(f'没有这个编号：{name}')
    RAW.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    for name in a.names:
        p = PROMPTS[name]
        pf = RAW / f'{name}.prompt.txt'
        pf.write_text(p['prompt'], encoding='utf8')
        before = set(RAW.glob(f'{name}*.png'))
        cmd = [sys.executable, str(CODEX_IMAGE), '--prompt-file', str(pf), '--size', p['size'],
               '--out-dir', str(RAW), '--name', name]
        for r in a.ref:
            cmd += ['--ref', r]
        print(f'>>> {name}', flush=True)
        if subprocess.run(cmd).returncode != 0:
            sys.exit(f'{name} 出图失败。不改走 API，停下来。')
        new = sorted(set(RAW.glob(f'{name}*.png')) - before, key=lambda f: f.stat().st_mtime)
        if not new:
            sys.exit(f'{name}: 没找到新出的图')
        if not p.get('review_name'):
            continue
        out = REVIEW / p['review_name']
        k = 2
        while out.exists():
            out = REVIEW / p['review_name'].replace('.png', f'_{k}.png')
            k += 1
        # Codex 有时不按要求的底色出，给的是透明底 + 光晕：铺到浅灰纸色上再给人看
        from PIL import Image
        im = Image.open(new[-1])
        if im.mode == 'RGBA':
            paper = Image.new('RGBA', im.size, (214, 208, 200, 255))
            paper.alpha_composite(im)
            paper.convert('RGB').save(out)
        else:
            shutil.copyfile(new[-1], out)
        print(f'给 Jacky 看：{out}')


if __name__ == '__main__':
    main()

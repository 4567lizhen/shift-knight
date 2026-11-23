"""第一批风格样张的出图脚本。提示词都在这里，方便复现和改。

用法：
    python tools/art/gen_samples.py --list
    python tools/art/gen_samples.py knight_a enemy_cog_rat        # 出指定的几张
    python tools/art/gen_samples.py knight_run_strip --ref raw/art/knight_a.png

出图走 ~/.claude/scripts/codex-image.py（桌面版 Codex 内置 image_gen）。
失败就报错退出，不会改走 OpenAI API。原图落在 raw/art/（不进仓库）。
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'art'
CODEX_IMAGE = Path.home() / '.claude' / 'scripts' / 'codex-image.py'

# ---- 所有角色 / 特效共用的风格段 ----
STYLE = """STYLE (must follow exactly):
- American comic-book cartoon game sprite, bold and chunky, readable when shrunk to a tiny size.
- Very thick, bold, near-black outline (#1A1420) around the entire silhouette; inner structure lines about half as thick. Clean confident ink lines.
- Flat cel shading: exactly two flat tones per material (one light, one shadow) with hard-edged shadow shapes. Shadow areas may use comic halftone dots. NO soft gradients, NO airbrush, NO realistic textures, NO painterly rendering.
- Highlights: small hard-edged pure white blocks, only on metal.
- Single light source from the upper-left.
"""

BG = """BACKGROUND (must follow exactly):
- The entire background is one perfectly flat, solid, pure magenta colour (#FF00FF). No gradient, no vignette, no floor, no ground line, no cast shadow, no drop shadow, no glow, no text, no frame, no border.
- The subject itself contains no magenta or pink at all, and no magenta light reflected on it.
"""

CHAR_VIEW = """VIEW:
- A character sprite for a top-down 2D action game, camera tilted about 45 degrees from above (3/4 top-down), so we see a bit of the top of the head and shoulders.
- The character faces RIGHT in a 3/4 side view.
- Chunky cartoon proportions, about 2.5 heads tall, big readable shapes.
- One single character only, whole body inside the canvas with a clear magenta margin on every side.
"""

KNIGHT_COMMON = """SUBJECT: the "Shift Knight", a power-armoured medieval knight who never stops running forward, like a living engine.
POSE: mid-stride running to the right, leaning forward, one leg forward and one back, sword carried low in the rear hand trailing behind the body (not swinging).
COLOURS (use only these): armour gold #E8A93A with dark-gold shadow #C9762E; secondary plates in white steel #F3EFE6 with a light cool-grey shadow; outline #1A1420. No red, no orange glow, no blue, no cyan, no green, no magenta anywhere.
POWER CORE: one clearly visible round power core on the chest, drawn as a plain flat WHITE disc with a light-grey ring (it will be tinted by code later). No glow effect around it.
"""

PROMPTS = {
    # ---------- 骑士三方案 ----------
    'knight_a': dict(size='1024x1024', prompt=STYLE + CHAR_VIEW + KNIGHT_COMMON + """DESIGN A - "Heavy Piston Knight":
- Bulky heavy plate armour, very broad round pauldrons, thick gauntlets and boots.
- Flat-topped bucket great-helm with one single horizontal dark visor slit; no face visible.
- Two short chrome-white exhaust pipes sticking up from the back like an engine.
- Wide, short broadsword.
""" + BG),
    'knight_b': dict(size='1024x1024', prompt=STYLE + CHAR_VIEW + KNIGHT_COMMON + """DESIGN B - "Racing Knight":
- Sleek, streamlined, aerodynamic armour like a racing machine; slimmer limbs but still chunky and readable.
- Pointed aerodynamic helmet with a swept-back fin crest and a narrow T-shaped dark visor; no face visible.
- A short white-steel tabard / half-cape streaming backwards from the waist to show speed.
- Long, narrow sword with a simple crossguard.
""" + BG),
    'knight_c': dict(size='1024x1024', prompt=STYLE + CHAR_VIEW + KNIGHT_COMMON + """DESIGN C - "Gearbox Knight":
- Stout, round, boiler-shaped body armour, like a walking engine block; short sturdy legs.
- Round domed helmet with a riveted brow band and two small round dark eye-holes; no face visible.
- A big engine backpack with one large cog wheel and a gear-shift lever with a ball knob sticking up from it.
- Short heavy cleaver-like sword with a notched, gear-toothed back edge.
""" + BG),

    # ---------- 敌人 ----------
    'enemy_cog_rat': dict(size='1024x1024', prompt=STYLE + """VIEW:
- A small enemy sprite for a top-down 2D action game, camera tilted about 45 degrees from above (3/4 top-down).
- The creature faces RIGHT in a 3/4 side view, running on all fours.
- One single creature only, whole body including tail inside the canvas with a clear magenta margin on every side.
SUBJECT: "Cog Rat" - a nasty big rat that a mad engineer has rebuilt with machine parts. It attacks in swarms.
DESIGN:
- Hunched scurrying rat, big head, big front teeth, ragged ears, long segmented metal tail.
- A large steel cog wheel is embedded in its back like a circular-saw spine; riveted steel plates bolted over the shoulders and haunch.
- Eyes are two round glowing toxic-green lamps; a short toxic-green tube runs along its side.
- Very simple, big shapes: it will be shown only 56 pixels tall.
COLOURS (use only these): steel #6B7280 and light steel #9AA3AE for all metal; fur in dark desaturated slate grey-brown (#4B4652) with a darker shadow; glowing parts toxic green #7CFF4F; teeth off-white; outline #1A1420. No red, no orange, no gold, no yellow, no blue, no cyan, no magenta, no pink (tail and ears are grey, not pink).
""" + BG),
    'enemy_rivet_goblin': dict(size='1024x1024', prompt=STYLE + CHAR_VIEW + """SUBJECT: "Rivet Goblin" - a goblin that a mad engineer has rebuilt with machine parts. Medium-sized melee enemy that waddles toward the player.
POSE: walking to the right with a wide waddling stance, arms out, menacing.
DESIGN:
- Short, wide, hunched goblin with long pointed ears, a big jaw with an underbite and two tusks.
- Crude steel plates bolted onto the head, one shoulder and the belly with big round rivets.
- One arm is replaced by a chunky mechanical rivet-gun / piston hammer; the other hand is a big clawed fist.
- Eyes are glowing toxic-green lamps; a toxic-green fuel tank or tube on its back.
- Big simple shapes: it will be shown only 88 pixels tall.
COLOURS (use only these): steel #6B7280 and light steel #9AA3AE for all metal; skin in dull desaturated olive-grey (#6E7352) with a darker shadow (#4F5540); glowing parts toxic green #7CFF4F; tusks off-white; ragged dark-brown loincloth; outline #1A1420. No red, no orange, no gold, no bright yellow, no blue, no cyan, no magenta, no pink.
""" + BG),

    # ---------- 地面瓦片 ----------
    'tile_ground_stone': dict(size='1024x1024', prompt="""A square, seamlessly tileable ground texture for a top-down 2D action game, viewed from straight above (flat, no perspective).
SUBJECT: the floor of a mechanised medieval ruin - weathered flagstone paving with machine parts set into it.
LAYOUT (important, so it tiles):
- The image is divided into a 2 x 2 grid of four large square stone slabs of equal size that fill the canvas edge to edge.
- Dark grout gaps run exactly along the vertical centre line, the horizontal centre line and all four outer edges of the image, so the texture repeats perfectly when tiled.
- Three slabs are plain weathered stone with a few chunky cracks and chips.
- One slab is replaced by a riveted metal floor plate with big round rivets at its corners and a short copper pipe with two flanged joints lying across it. The pipe stays completely inside that slab and does not touch any image edge.
STYLE:
- American comic-book ink style: dark outlines (#1A1420), flat colours, two flat tones per material, a little halftone-dot shading. No gradients, no photo texture, no noise.
- Low contrast and low saturation so that characters stand out on top of it.
COLOURS (use only these): stone #5E5A48 and #4A4535; a few mossy slabs tinted #3B4A3A; grout and outlines #1A1420 / very dark brown; metal plate dull dark steel-olive; copper pipe dull muted copper (#8A5A3C) with a darker shadow. Nothing bright, no highlights brighter than mid-grey, no text, no characters, no cast shadows from outside the image.
"""),

    # ---------- 刀光 ----------
    'vfx_slash_sweep': dict(size='1024x1024', prompt=STYLE + """SUBJECT: a single sword-slash visual effect sprite for a top-down 2D action game: a wide sweeping crescent "swoosh".
SHAPE (important):
- One big crescent / arc shape, like the letter "C" mirrored so that it bulges to the RIGHT: the convex outer edge faces right, the two pointed tips are at the top-left and bottom-left.
- The arc covers about 150 degrees of a circle. It is thick in the middle and tapers to sharp points at both tips.
- The outer edge is a clean smooth curve; the inner edge is ragged with 3 or 4 sharp comic speed-streak notches cut into it.
- A few small separate sharp shards / speed dashes fly off just outside the outer edge.
- No sword, no hand, no character - only the slash shape.
COLOURS (use only these): the slash is solid opaque pure white, with a flat light-grey (#C9CED6) second tone along the inner side; outline #1A1420. No colour tint at all (it will be tinted by code). No glow, no blur, no transparency, no gradients.
The crescent is centred and fills about 80% of the canvas height, with a clear magenta margin on every side.
""" + BG),
    'vfx_slash_sweep_strip': dict(size='1536x1024', prompt=STYLE + """SUBJECT: a 4-frame animation sprite strip of a sword-slash visual effect for a top-down 2D action game: a wide sweeping crescent "swoosh".
LAYOUT (important):
- Exactly 4 frames in one single horizontal row, evenly spaced, same size, each centred in its own invisible cell, clearly separated by empty magenta space. No frame borders, no numbers, no labels.
- Every frame shows the same crescent arc at the same scale and position: it bulges to the RIGHT (convex outer edge faces right, tips at top-left and bottom-left), covering about 150 degrees of a circle.
FRAMES, left to right:
1. Start: only a thin sharp sliver of the arc near the top tip.
2. Full: the complete thick crescent, tapering to sharp points at both tips, ragged inner edge with sharp speed-streak notches.
3. Fading: the crescent gets thinner and breaks into 3 or 4 long streak pieces.
4. End: only a few thin scattered shards along the arc.
- No sword, no hand, no character.
COLOURS (use only these): solid opaque pure white with a flat light-grey (#C9CED6) second tone along the inner side; outline #1A1420. No colour tint, no glow, no blur, no transparency, no gradients.
""" + BG),
}

# ---- 动画一致性实测用：需要 --ref 传入选中的骑士原图 ----
RUN_COMMON = STYLE + """SUBJECT: a run-cycle animation of the knight shown in the attached reference image. Keep EXACTLY the same character in every frame: same helmet, same armour shapes, same proportions, same colours, same sword, same size, same outline thickness. Only the limbs move.
VIEW: same as the reference - 3/4 top-down game sprite, character faces RIGHT, runs to the right, leaning forward.
RUN CYCLE (6 frames, in this order):
1. Contact: front leg extended forward touching down, back leg stretched behind.
2. Down: body lowest, front knee bent taking the weight.
3. Passing: legs cross under the body, body rising.
4. Contact (other side): the other leg extended forward, mirrored leg positions of frame 1.
5. Down (other side): body lowest again.
6. Passing (other side): legs cross under the body again.
The sword stays carried low in the rear hand trailing behind the body in every frame. The head bobs only slightly. All frames share the same ground line (feet level).
COLOURS: exactly as the reference - gold #E8A93A, dark gold #C9762E, white steel #F3EFE6, outline #1A1420, plain white power core disc on the chest. No other colours.
"""
PROMPTS['knight_run_strip'] = dict(size='1536x1024', prompt=RUN_COMMON + """LAYOUT (important):
- Exactly 6 frames in ONE single horizontal row, left to right, evenly spaced, each frame the same size and centred in its own invisible cell, clearly separated by empty magenta space. Frames must not touch or overlap.
- No frame borders, no numbers, no labels, no text.
""" + BG)
PROMPTS['knight_run_grid'] = dict(size='1536x1024', prompt=RUN_COMMON + """LAYOUT (important):
- Exactly 6 frames arranged in a grid of 3 columns x 2 rows. Reading order: top row left to right is frames 1, 2, 3; bottom row left to right is frames 4, 5, 6.
- Each frame is the same size and centred in its own invisible cell, clearly separated by empty magenta space. Frames must not touch or overlap.
- No frame borders, no numbers, no labels, no text.
""" + BG)

# ---- 刀光第二版：第一版的弯月太深（绕到身后，约 240°），和 150° 扇形判定对不上，改成浅弧 ----
SLASH_SHAPE = """SHAPE (important - a SHALLOW arc, not a deep crescent moon):
- The shape is like a thick closing parenthesis ")" : a tall, narrow, gently curved blade of motion that bulges to the RIGHT.
- It covers only about 150 degrees of a circle, so its two pointed tips (top and bottom) sit only a little to the left of the bulge. The tips do NOT hook or curl back to the left.
- Bounding box of the arc: clearly taller than wide, width about 45% of its height.
- Thick in the middle (about one third of its width is empty on the left, hollow side), tapering to sharp points at both tips.
- The outer (right) edge is a clean smooth curve; the inner (left) edge is ragged with 3 or 4 sharp comic speed-streak notches.
- No sword, no hand, no character - only the slash shape.
COLOURS (use only these): solid opaque pure white, with a flat light-grey (#C9CED6) second tone along the inner side; outline #1A1420. No colour tint at all (it will be tinted by code). No glow, no blur, no transparency, no gradients.
"""
PROMPTS['vfx_slash_sweep_shallow'] = dict(size='1024x1536', prompt=STYLE + """SUBJECT: a single sword-slash visual effect sprite for a top-down 2D action game: a wide sweeping "swoosh" arc.
""" + SLASH_SHAPE + """- A few small separate sharp shards fly off just outside the outer (right) edge.
The arc is centred and fills about 85% of the canvas height, with a clear magenta margin on every side.
""" + BG)
PROMPTS['vfx_slash_sweep_shallow_strip'] = dict(size='1536x1024', prompt=STYLE + """SUBJECT: a 4-frame animation sprite strip of a sword-slash visual effect for a top-down 2D action game: a wide sweeping "swoosh" arc that appears and then breaks up.
LAYOUT (important):
- Exactly 4 frames in one single horizontal row. The canvas is split into 4 equal invisible columns; each frame sits in the centre of its own column, clearly separated from its neighbours by empty magenta space. No frame borders, no numbers, no labels.
- Every frame shows the SAME arc at the SAME scale and the SAME position inside its column.
""" + SLASH_SHAPE + """FRAMES, left to right:
1. Start: only the top third of the arc, a thin sharp sliver starting at the top tip.
2. Full: the complete thick arc from top tip to bottom tip.
3. Fading: the same arc but thinner, broken into 3 long streak pieces.
4. End: only a few thin scattered shards lying along the same arc.
The arc fills about 80% of the canvas height in frame 2.
""" + BG)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--ref', action='append', default=[])
    ap.add_argument('--suffix', default='', help='输出文件名后缀，例如 _v2')
    a = ap.parse_args()
    if a.list or not a.names:
        for k, v in PROMPTS.items():
            print(f'{k:28s} {v["size"]}')
        return
    for name in a.names:
        if name not in PROMPTS:
            sys.exit(f'没有这个编号：{name}')
    for name in a.names:
        p = PROMPTS[name]
        pf = RAW / '_prompts' / f'{name}{a.suffix}.txt'
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text(p['prompt'], encoding='utf8')
        cmd = [sys.executable, str(CODEX_IMAGE), '--prompt-file', str(pf), '--size', p['size'],
               '--out-dir', str(RAW), '--name', f'{name}{a.suffix}']
        for r in a.ref:
            cmd += ['--ref', r]
        print(f'>>> {name}', flush=True)
        r = subprocess.run(cmd)
        if r.returncode != 0:
            sys.exit(f'{name} 出图失败（退出码 {r.returncode}）。不改走 API，停下来。')


if __name__ == '__main__':
    main()

"""第三关塔顶 THE SPIRE 概念图（2026-11-28 Jacky 同意「三个方向各出一张概念图给他挑」；只出概念图，不拆素材）。

    python tools/art/spire_concepts.py A B C      # 出到 review/美术样张/塔顶/概念_<方向>_<名>.png（1280×720，裁成 16:9）

A 露天风暴圆台（雷击）/ B 巨型钟面机芯（齿轮转盘 + 扫过的指针）/ C 绿色炉心大厅（导管里的能量脉冲）。
参考图：地牢目标画面 A3（画风、镜头、构图、骑士和怪都照它）+ 锻造室概念图 1（第二关是怎么换环境的）。
出图走 ~/.claude/scripts/codex-image.py --model gpt-6-astra（Codex 内置 image_gen，扣 ChatGPT 套餐额度）；失败不改走 API。
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'review' / '美术样张' / '塔顶'
CODEX = Path.home() / '.claude' / 'scripts' / 'codex-image.py'
REFS = [ROOT / 'review' / '美术样张' / '目标画面' / '地牢A3_1_全像素.png',
        ROOT / 'review' / '美术样张' / '锻造室' / '概念_1_冷钢地热四周.png']

COMMON = """Concept screenshot for the third and final level, THE SPIRE, of "Shift Knight", a 2D top-down pixel-art survivor-style action game. Landscape 16:9.
Attached image 1 is our approved in-game target screenshot of level 1 (the dungeon); attached image 2 is the approved concept of level 2 (the forge), made the same way.
Keep EXACTLY their pixel-art style, camera (low three-quarter top-down view), screen layout and scale: the white-haired knight with the brass mechanical mask and the glowing orange boiler backpack slashing with a fiery blade in the middle-left, crowds of small mechanical monsters around him, a few cyan energy orbs on the floor, one or two magenta dashed telegraph circles. Replace only the ENVIRONMENT with the spire described below.
This is the very top of the villain Malvex's mechanical castle, the last level before the final boss. It must look clearly different from level 1 (dark green wet stone dungeon) and level 2 (cold blue-grey steel forge with molten metal at the edges).
Color rules of the game (very important): warm orange / red / white are reserved for the hero's heat and fire; magenta only for enemy danger telegraphs; toxic green only for the monsters' implants (eyes, tubes, cores); cyan only for energy orbs. So the environment itself must NOT have large areas of orange, red, green, magenta or cyan.
No text, no letters, no numbers, no UI, no health bars, no frame."""

VARIANT = {
    'A': ('风暴圆台', """VARIANT A - STORM-SWEPT ROOFTOP: an open-air round platform at the very top of the spire at night in a heavy storm. The floor is wet dark slate slabs and brass-trimmed iron plates with rain puddles that reflect the lightning. The arena edge is broken battlements and iron railings with a sheer drop into a sea of dark clouds below. Several tall lightning rods / tesla-coil masts stand around the rim; one cold blue-white lightning bolt (NOT magenta) strikes down into a magenta dashed telegraph circle on the floor, hitting monsters there. Slanted rain streaks over everything. Far away in the north background, behind the railing, the small distant glow of Malvex's giant green core. Palette: deep indigo night sky, cold slate blue-grey, aged brass, cold blue-white lightning."""),
    'B': ('钟面机芯', """VARIANT B - GIANT CLOCK MECHANISM: the arena floor is the face of a colossal tower clock seen from above, made of dark iron and aged brass, with big plain tick marks (bars only, absolutely no numbers or letters) around its rim glowing a soft warm cream. Several round brass gear turntables are set flush into the floor; monsters standing on them are being carried around in circles. A giant clock hand (a long iron bar with a counterweight, pivoting at the clock's center) sweeps across part of the floor, with a magenta dashed telegraph band just ahead of it. Behind the north wall huge interlocking gears turn, and far above them the clockwork crown of the spire glows a dim deep red in the dark sky. Palette: dark iron, aged brass, soft cream lamp light, deep navy shadows."""),
    'C': ('绿色炉心大厅', """VARIANT C - MALVEX'S CORE CHAMBER: a circular hall at the top of the spire built around an enormous glowing toxic green core sphere held in a cage of iron girders in the north part of the arena. Thick iron conduits radiate from the core across the dark iron floor like spokes; bright pulses of green energy run along a few of them, and a magenta dashed telegraph strip marks one conduit that is about to pulse. Walls of black iron and brass with control panels and gauges. The green core is the main light source of the room. Palette: black iron, brass, toxic green glow. (Show it honestly even if the monsters' green eyes blend into the green light - we need to judge that risk.)"""),
}


def run(v):
    name, body = VARIANT[v]
    text = COMMON + '\n\n' + body
    OUT.mkdir(parents=True, exist_ok=True)
    stem = f'概念_{v}_{name}'
    (OUT / f'{stem}.prompt.txt').write_text(text, encoding='utf-8')
    cmd = [sys.executable, str(CODEX), '--prompt', text, '--out-dir', str(OUT), '--name', f'{stem}_原图', '--size', '1536x1024', '--model', 'gpt-6-astra']
    for r in REFS:
        cmd += ['--ref', str(r)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(v, r.returncode, (r.stdout + r.stderr).strip()[-160:], flush=True)
    src = OUT / f'{stem}_原图.png'
    if src.exists():
        im = Image.open(src).convert('RGB')
        h = round(im.width * 9 / 16)
        top = (im.height - h) // 2
        im.crop((0, top, im.width, top + h)).resize((1280, 720), Image.LANCZOS).save(OUT / f'{stem}.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for v in sys.argv[1:]:
        run(v)

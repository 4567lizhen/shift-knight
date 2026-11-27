"""
升级卡素材流水线（2026-11-27 Jacky 选了 B 版：铁板铆钉框 + 顶上一只压力表当铭牌；卡中间是骑士背包的剖面图，按升级类别点亮对应部件；
核心属性那几种再叠一个小徽章）。和锅炉换挡表同一套做法（tools/gauge_boiler.py）：Codex 出干净的分层图 → 抠绿、切块、缩到美术尺寸 →
PixelLab edit-images-v2 按参考图重画成原生像素画 → 挑好的拼进游戏。

    python tools/upgrade_cards.py prep                  Codex 那三张图 → 起始帧/
    python tools/upgrade_cards.py px frame [seed] [参考图]   PixelLab 重画（frame / backpack / glyphs），出到 pixellab/<层>_<seed>[_参考图]/；参考图默认 hud_combo.png
    python tools/upgrade_cards.py pack <frame目录> <backpack目录> <glyphs目录>    拼进 public/assets/art/ui/px/
    （下面三条 2026-11-27 试过后叫停，没接进游戏：Jacky 改成代码把图标外面垫的黑边从 2 格减到 1 格。试的结果：最近邻放大的起始帧 PixelLab 照着 2×2 方块描，
      描边还是 2 格多；平滑放大的描边细了但整张发虚；再清理一遍描边又变回 2 格多。共扣 30 次）
    python tools/upgrade_cards.py prep_mods             机械改造图标 32 格原图放大成 64 格起始帧（2026-11-27 Jacky：卡上图标「描边太厚」——放大 2 倍描边也变 2 格）
    python tools/upgrade_cards.py px mods [seed]        PixelLab 按原图重画成原生 64 格、1 格纯黑描边
    python tools/upgrade_cards.py pack_mods <mods目录>   拼成 ui_card_mods.png（9 帧：rocket 1-3、zero 1-3、slash 1-3）

PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import base64
import io
import json
import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
from gauge_boiler import components, key_green, keep_main, shrink  # noqa: E402

DIR = ROOT / 'docs' / '调研' / '升级界面' / '正式素材'
INIT = DIR / '起始帧'
PUB = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px'
STYLE_REF = PUB / 'hud_combo.png'

# 美术像素尺寸：卡框宽 FRAME_W（高按原图比例）；背包剖面 BACKPACK 见方（画在里面留 2 格边）；徽章 GLYPH 见方
FRAME_W = 140
BACKPACK = 80
GLYPH = 32
# 背包五格的顺序（和 Codex 那张图从左到右一致）
BACKPACK_PARTS = ['dark', 'gearbox', 'cooler', 'blast', 'core']
GLYPHS = ['damage', 'range', 'maxhp', 'pickup', 'regen']
# 机械改造图标：卡上用原生 64 格（原图 ui_mod_<id>_<级>.png 是 32 格，美术会话的，不动）
MODS = ['rocket', 'zero', 'slash']
MOD = 64
MOD_NAMES = [f'mod_{m}_{lv}' for m in MODS for lv in (1, 2, 3)]

DESC = {
    # 2026-11-27 第一版（seed 7300）铜色发闷、铭牌的黄铜边和表盘红区都丢了：写明亮黄铜和红区；表针由代码画，起始帧已经把表针抹了
    'frame': ('Crisp native pixel art game UI card frame (steampunk: dark grey riveted iron plate, polished bright brass corner brackets, a round brass '
              'pressure gauge on top with a cream face, black tick marks and a red danger arc but NO needle, a bright brass-rimmed nameplate bar with one '
              'empty gem socket and three empty lamp sockets, a square icon window and a dark text panel). '
              'Keep every shape, part, color and position exactly as in the input image; only clean it up: hard pixel edges, pure black 1-pixel outline around '
              'the whole frame, clear shading, no blur, no stray pixels, no holes, no rust. The windows stay flat dark and empty. Transparent background. No text.'),
    'backpack': ('Crisp native pixel art icon: cutaway schematic of a round copper steampunk backpack tank with two exhaust stacks, drawn as a near-black '
                 'silhouette with thin dark-grey inner lines; only the brightly colored part is lit. Keep every shape, the lit part, its color and position '
                 'exactly as in the input image; only clean it up: hard pixel edges, pure black 1-pixel outline, no blur, no stray pixels, no holes. '
                 'Transparent background. No text.'),
    'mods': ('Crisp native pixel art 64x64 game icon. Keep the object, its pose, colors and position exactly as in the input image, but redraw it '
             'at full 64x64 resolution with finer detail: every stroke one pixel wide where the input has blocky 2x2 pixels, a THIN pure black outline '
             'exactly 1 pixel wide around the whole icon (not 2 pixels), clear shading, hard pixel edges, no blur, no stray pixels, no holes. '
             'Transparent background. No text.'),
    # 第二遍：起始帧是上一遍的输出（描边已经细了但发虚），只做清理
    'mods_clean': ('Clean up this 64x64 game icon into crisp native pixel art: remove all blur, soft gradients and anti-aliasing, merge near colors '
                   'into a small palette with clear light and shadow, hard pixel edges. Keep the thin pure black 1-pixel outline around the whole icon. '
                   'Keep every shape, part, color and position exactly as in the input image. Transparent background. No text.'),
    'glyphs': ('Crisp native pixel art small round brass badge with one bold cream-white symbol on a dark iron disc. Keep the symbol and shape exactly as in '
               'the input image; only clean it up: hard pixel edges, pure black 1-pixel outline, readable at small size, no blur, no stray pixels. '
               'Transparent background. No text.'),
}


def fit(im: Image.Image, w: int, h: int, pad: int = 2) -> Image.Image:
    """裁到实心部分，按比例缩进 w×h（留 pad 格），放在画布正中、贴底"""
    bb = im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
    im = im.crop(bb)
    f = min((w - pad * 2) / im.width, (h - pad * 2) / im.height)
    s = shrink(im, f)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.alpha_composite(s, ((w - s.width) // 2, (h - s.height) // 2))
    return out


def key_bg(im: Image.Image, lum_max: int = 52) -> Image.Image:
    """抠底：左上角是绿就按绿抠；不是（Codex 没听话，画了深色渐变底）就从四边往里灌，亮度 < lum_max 的连着的格子都算底。
    卡框里面的深色窗口被铁框围着，灌不进去"""
    im = im.convert('RGBA')
    a = im.split()[3]
    if a.getextrema()[0] == 0 and a.histogram()[0] > im.width * im.height // 10:
        # Codex 已经给了透明底：按透明度一刀切（半透明的辉光、阴影都不要）
        im.putalpha(a.point(lambda v: 255 if v >= 128 else 0))
        return im
    r, g, b, _ = im.getpixel((2, 2))
    if g > 90 and g > r + 45 and g > b + 45:
        return key_green(im)
    from collections import deque
    w, h = im.size
    px = im.load()
    dark = lambda x, y: 0.299 * px[x, y][0] + 0.587 * px[x, y][1] + 0.114 * px[x, y][2] < lum_max
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if dark(x, y):
                q.append((x, y))
                seen[y * w + x] = 1
    for y in range(h):
        for x in (0, w - 1):
            if not seen[y * w + x] and dark(x, y):
                q.append((x, y))
                seen[y * w + x] = 1
    while q:
        x, y = q.popleft()
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and dark(nx, ny):
                seen[ny * w + nx] = 1
                q.append((nx, ny))
    return im


def prep():
    INIT.mkdir(parents=True, exist_ok=True)
    # 卡框：整张只有一块
    fr = keep_main(key_bg(Image.open(DIR / 'codex_frame.png')), 4000)
    bb = fr.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox()
    fr = fr.crop(bb)
    f = FRAME_W / fr.width
    small = shrink(fr, f)
    small.save(INIT / 'frame.png')
    print('frame', small.size)
    # 背包：五块，从左到右
    bp = keep_main(key_bg(Image.open(DIR / 'codex_backpack.png')), 3000)
    parts = sorted(components(bp, 3000), key=lambda c: c[2][0])
    assert len(parts) >= 5, f'背包只认出 {len(parts)} 块'
    for name, (_, mask, box) in zip(BACKPACK_PARTS, parts[:5]):
        piece = Image.new('RGBA', bp.size, (0, 0, 0, 0))
        piece.paste(bp, (0, 0), mask)
        fit(piece.crop(box), BACKPACK, BACKPACK).save(INIT / f'backpack_{name}.png')
    print('backpack', len(parts))
    # 徽章：五块
    gl = keep_main(key_bg(Image.open(DIR / 'codex_glyphs.png')), 1500)
    parts = sorted(components(gl, 1500), key=lambda c: c[2][0])
    assert len(parts) >= 5, f'徽章只认出 {len(parts)} 块'
    for name, (_, mask, box) in zip(GLYPHS, parts[:5]):
        piece = Image.new('RGBA', gl.size, (0, 0, 0, 0))
        piece.paste(gl, (0, 0), mask)
        fit(piece.crop(box), GLYPH, GLYPH).save(INIT / f'glyph_{name}.png')
    print('glyphs', len(parts))


def prep_mods():
    """9 张 32 格改造图标 → 64 格起始帧（最近邻放大）；再把 9 张原图拼一张 3×3 当 PixelLab 的风格参考"""
    INIT.mkdir(parents=True, exist_ok=True)
    ref = Image.new('RGBA', (32 * 3, 32 * 3), (0, 0, 0, 0))
    for i, n in enumerate(MOD_NAMES):
        src = Image.open(PUB / f'ui_{n}.png').convert('RGBA')
        # 平滑放大（2026-11-27 seed 7400 用最近邻放大，PixelLab 照着 2×2 的方块描，描边还是 2 格粗；平滑的起始帧没有方块可抄，只能按 64 格重画）
        src.resize((MOD, MOD), Image.LANCZOS).save(INIT / f'{n}.png')
        ref.alpha_composite(src, ((i % 3) * 32, (i // 3) * 32))
    ref.save(INIT / 'mods_ref.png')
    print('mods', len(MOD_NAMES))


def pack_mods(mods_dir: str):
    S = Image.new('RGBA', (MOD * len(MOD_NAMES), MOD), (0, 0, 0, 0))
    for i, n in enumerate(MOD_NAMES):
        S.alpha_composite(Image.open(DIR / 'pixellab' / mods_dir / f'{n}.png').convert('RGBA'), (i * MOD, 0))
    S.save(PUB / 'ui_card_mods.png')
    print(PUB / 'ui_card_mods.png', S.size)


def b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')


def px(layer: str, seed: int = 7300, ref_name: str = ''):
    """PixelLab edit-images-v2（按参考图）：一批起始帧一起重画"""
    import pixellab as P
    names = {'frame': ['frame'], 'backpack': [f'backpack_{n}' for n in BACKPACK_PARTS], 'glyphs': [f'glyph_{n}' for n in GLYPHS],
             'mods': MOD_NAMES, 'mods_clean': MOD_NAMES}[layer]
    # mods_clean：起始帧拿上一遍 PixelLab 的输出（环境变量 FROM = pixellab/ 下的目录名）
    src_dir = DIR / 'pixellab' / os.environ['FROM'] if layer == 'mods_clean' else INIT
    ims = [Image.open(src_dir / f'{n}.png').convert('RGBA') for n in names]
    w, h = ims[0].size
    ref = Image.open(PUB / ref_name if ref_name else (INIT / 'mods_ref.png' if layer.startswith('mods') else STYLE_REF)).convert('RGBA')
    body = {
        'method': 'edit_with_reference',
        'edit_images': [{'image': {'type': 'base64', 'base64': b64(im), 'format': 'png'}, 'width': w, 'height': h} for im in ims],
        'image_size': {'width': w, 'height': h},
        'no_background': True,
        'seed': seed,
        'reference_image': {'image': {'type': 'base64', 'base64': b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height},
        'description': DESC[layer],
    }
    out = DIR / 'pixellab' / (f'{layer}_{seed}' + (f'_{Path(ref_name).stem}' if ref_name else ''))
    out.mkdir(parents=True, exist_ok=True)
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'upgrade cards {layer} {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    if res.get('status') != 'completed':
        raise SystemExit(f'没出成：{json.dumps(res, ensure_ascii=False)[:600]}')
    imgs = (res.get('last_response') or {}).get('images') or []
    for n, it in zip(names, imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA').save(out / f'{n}.png')
    after = P.balance()['subscription']['generations']
    print(f'{layer} seed {seed}：出了 {len(imgs)} 张，扣 {before - after} 次，剩 {after} → {out}')


def pack(frame_dir: str, backpack_dir: str, glyph_dir: str):
    """挑好的拼进游戏：卡框一张；背包 5 帧一条（dark、gearbox、cooler、blast、core）；徽章 5 帧一条"""
    src = DIR / 'pixellab'
    Image.open(src / frame_dir / 'frame.png').convert('RGBA').save(PUB / 'ui_card_frame.png')
    S = Image.new('RGBA', (BACKPACK * 5, BACKPACK), (0, 0, 0, 0))
    for i, n in enumerate(BACKPACK_PARTS):
        S.alpha_composite(Image.open(src / backpack_dir / f'backpack_{n}.png').convert('RGBA'), (i * BACKPACK, 0))
    S.save(PUB / 'ui_card_backpack.png')
    G = Image.new('RGBA', (GLYPH * 5, GLYPH), (0, 0, 0, 0))
    for i, n in enumerate(GLYPHS):
        G.alpha_composite(Image.open(src / glyph_dir / f'glyph_{n}.png').convert('RGBA'), (i * GLYPH, 0))
    G.save(PUB / 'ui_card_glyphs.png')
    print(PUB / 'ui_card_frame.png', Image.open(PUB / 'ui_card_frame.png').size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'prep':
        prep()
    elif a[0] == 'px':
        px(a[1], *(int(v) for v in a[2:3]), *a[3:4])
    elif a[0] == 'pack':
        pack(a[1], a[2], a[3])
    elif a[0] == 'prep_mods':
        prep_mods()
    elif a[0] == 'pack_mods':
        pack_mods(a[1])

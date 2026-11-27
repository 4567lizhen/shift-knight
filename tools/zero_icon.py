"""
零档冷却圈中间的换弹图标 ui_zero_reload（2026-11-27 Jacky：「在玩家脚下出现一圈虚线，中间画有换弹的表示」）。
冷却圈半径 13 美术像素（MODS.zero.cdRing），图标要放得进圈里：约 14 格高。

    python tools/zero_icon.py gen [seed...]     PixelLab /create-image-pixen 32×32，存 docs/调研/零档冷却/
    python tools/zero_icon.py pack <文件名>      裁到看得见的部分 → public/assets/art/ui/px/ui_zero_reload.png

PixelLab 的钥匙只从环境变量读（tools/art/pixellab.py），不打印。
"""
import base64
import io
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'art'))
DIR = ROOT / 'docs' / '调研' / '零档冷却'
OUT = ROOT / 'public' / 'assets' / 'art' / 'ui' / 'px' / 'ui_zero_reload.png'
DESC = ('A tiny game UI icon, crisp native pixel art: one small upright brass bullet cartridge with a curved circular reload arrow wrapped around it, '
        'warm brass and orange colors, pure black 1-pixel outline, simple readable silhouette, SOLID not hollow. '
        'The icon is SMALL and centered: about 14 pixels tall, with wide empty transparent margins all around. Transparent background, no text.')


def gen(seeds):
    import pixellab as P
    DIR.mkdir(parents=True, exist_ok=True)
    before = P.balance()['subscription']['generations']
    for sd in seeds:
        r = P.create_image_pixen(DESC, 32, 32, note=f'零档换弹图标 {sd}', no_background=True, seed=sd)
        data = (r.get('image') or {}).get('base64')
        if data:
            if data.startswith('data:'):
                data = data.split(',', 1)[1]
            Image.open(io.BytesIO(base64.b64decode(data))).save(DIR / f'reload_{sd}.png')
    after = P.balance()['subscription']['generations']
    print(f'出了 {len(seeds)} 张，扣 {before - after} 次，剩 {after}')


def pack(name: str):
    im = Image.open(DIR / name).convert('RGBA')
    im = im.crop(im.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox())
    im.save(OUT)
    print(OUT, im.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a[0] == 'gen':
        gen([int(v) for v in a[1:]] or [9401, 9402, 9403])
    elif a[0] == 'pack':
        pack(a[1])


def small(src: str, h: int = 15, seed: int = 9410):
    """缩小版：src（选中的那张）缩到 h 格高当起始帧，放 32×32 画布正中，PixelLab edit-images-v2 照 src 重画（一次出 3 张）"""
    import pixellab as P
    sys.path.insert(0, str(ROOT / 'tools'))
    from gauge_boiler import shrink
    ref = Image.open(DIR / src).convert('RGBA')
    ref = ref.crop(ref.split()[3].point(lambda v: 255 if v >= 128 else 0).getbbox())
    sm = shrink(ref, h / ref.height)
    c = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    c.alpha_composite(sm, ((32 - sm.width) // 2, (32 - sm.height) // 2))
    b64 = lambda im: base64.b64encode((lambda b: (im.save(b, 'PNG'), b.getvalue())[1])(io.BytesIO())).decode('ascii')
    body = {
        'method': 'edit_with_reference',
        'edit_images': [{'image': {'type': 'base64', 'base64': b64(c), 'format': 'png'}, 'width': 32, 'height': 32} for _ in range(3)],
        'image_size': {'width': 32, 'height': 32},
        'no_background': True,
        'seed': seed,
        'reference_image': {'image': {'type': 'base64', 'base64': b64(ref), 'format': 'png'}, 'width': ref.width, 'height': ref.height},
        'description': ('Tiny crisp native pixel art UI icon: the same brass bullet cartridge with a curved red reload arrow circling it, exactly like the reference but small, '
                        f'about {h} pixels tall, centered, pure black 1-pixel outline, SOLID not hollow, transparent background, no text.'),
    }
    before = P.balance()['subscription']['generations']
    r = P.call('POST', '/edit-images-v2', body, timeout=300)
    P.log_usage('/edit-images-v2', {k: v for k, v in body.items() if k not in ('edit_images', 'reference_image')}, r, f'零档换弹图标小版 {seed}')
    job = r.get('background_job_id') or r.get('job_id')
    res = P.wait_job(job, quiet=True) if job else {'status': 'completed', 'last_response': r}
    imgs = (res.get('last_response') or {}).get('images') or []
    for i, it in enumerate(imgs):
        data = it.get('base64') if isinstance(it, dict) else it
        if isinstance(data, str) and data.startswith('data:'):
            data = data.split(',', 1)[1]
        Image.open(io.BytesIO(base64.b64decode(data))).save(DIR / f'reload_s{seed}_{i}.png')
    after = P.balance()['subscription']['generations']
    print(f'小版出了 {len(imgs)} 张，扣 {before - after} 次，剩 {after}')


if __name__ == '__main__' and sys.argv[1:2] == ['small']:
    small(sys.argv[2], *(int(v) for v in sys.argv[3:5]))

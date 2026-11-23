"""把 Blender 渲出来的一批帧拼成一张检查图（纯拼图，不做别的处理）。

    python tools/art/knight3d_sheet.py raw/art/3d/check2 out.png [列数] [底色灰度]
"""
import glob
import sys

from PIL import Image


def main(src, out, cols=4, grey=118):
    files = sorted(glob.glob(f'{src}/*.png'))
    if not files:
        sys.exit(f'{src} 里没有图')
    first = Image.open(files[0])
    w, h = first.size
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new('RGB', (w * cols, h * rows), (grey, grey - 4, grey - 14))
    for i, f in enumerate(files):
        im = Image.open(f).convert('RGBA')
        sheet.paste(im, ((i % cols) * w, (i // cols) * h), im)
    sheet.save(out)
    print(out, sheet.size, len(files))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[1], int(a[2]) if len(a) > 2 else 4, int(a[3]) if len(a) > 3 else 118)

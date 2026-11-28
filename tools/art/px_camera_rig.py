"""机位草图：按游戏的俯角把一个东西画成块面，当「形状、比例、机位」参考喂给 PixelLab（generate-image-v2 的 reference_images）。

为什么要它（2026-11-28 Jacky）：地板是 90° 垂直俯视，角色大约 45°；怪和物件要和骑士同一个俯角。PixelLab 的角色机位只有
low top-down（约 20°）、high top-down（约 35°）两档，调到 35°、写文字、拿骑士当机位参考都到不了骑士的俯角（实测
review/美术样张/锻造室/视角_俯角实测_朝右.png）。他选的那张正面机位铁柱就是块面草图当形状参考出来的，这里把同一个做法做成通用的。

画法：正交投影，镜头在南边、往北往下看，俯角 PITCH（和水平面的夹角）。世界坐标 x 朝右（东）、y 朝里（北，离镜头远）、z 朝上，单位 = 美术像素。
  屏幕 x = x；屏幕 y = 地面线 − (z·cos + y·sin)   → 越高、越靠里的东西画得越靠上；竖着的东西被压短成 cos 倍，顶面露出 sin 倍。
先画远的、再画近的（按镜头方向的深度排）。每个块面平涂 + 1 格黑边；朝上的面用亮一档的颜色，一眼看得出哪是顶面。

    python tools/art/px_camera_rig.py welder            # 画焊工朝右的草图 → raw/art/pixellab/production/_rig/welder_east.png，并放大存一张预览
只画草图，不联网、不花次数。
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / '_rig'
PITCH = 45.0     # 俯角（度）。Jacky：角色「四十五度左右」
INK = (0, 0, 0, 255)


class Rig:
    def __init__(self, size=64, ground=56, cx=None, pitch=PITCH):
        self.size = size
        self.ground = ground            # 世界原点（两脚中间的地面）落在画布的哪一行
        self.cx = size // 2 if cx is None else cx
        self.s = math.sin(math.radians(pitch))
        self.c = math.cos(math.radians(pitch))
        self.items = []                 # (深度, 画的函数)

    def pt(self, x, y, z):
        return self.cx + x, self.ground - (z * self.c + y * self.s)

    def depth(self, x, y, z):
        return y * self.c - z * self.s  # 越大离镜头越远

    # —— 块面 ——
    def ball(self, x, y, z, rx, ry, rz, color, top=None):
        """椭球：投影是椭圆（横半径 rx，竖半径 = sqrt((rz·cos)² + (ry·sin)²)）；top = 朝上那一片的颜色（亮一档）"""
        px, py = self.pt(x, y, z)
        rv = math.hypot(rz * self.c, ry * self.s)

        def draw(d):
            d.ellipse((px - rx - 1, py - rv - 1, px + rx + 1, py + rv + 1), fill=INK)
            d.ellipse((px - rx, py - rv, px + rx, py + rv), fill=color)
            if top:
                # 朝上的那一片：往上挪、缩小一圈（俯角越大这片越大）
                k = 0.45 + 0.35 * self.s
                ty = py - rv * (1 - k) * 0.9
                d.ellipse((px - rx * k, ty - rv * k * 0.8, px + rx * k, ty + rv * k * 0.8), fill=top)
        self.items.append((self.depth(x, y, z), draw))

    def drum(self, x, y, z0, z1, rx, ry, color, top):
        """竖着的圆桶（锅炉身子）：底圆 + 桶身 + 顶圆（顶圆整个露出来，这是最明显的俯视线索）"""
        bx, by = self.pt(x, y, z0)
        tx, ty = self.pt(x, y, z1)
        rv = ry * self.s

        def draw(d):
            d.ellipse((bx - rx - 1, by - rv - 1, bx + rx + 1, by + rv + 1), fill=INK)
            d.rectangle((bx - rx - 1, ty, bx + rx + 1, by), fill=INK)
            d.ellipse((tx - rx - 1, ty - rv - 1, tx + rx + 1, ty + rv + 1), fill=INK)
            d.ellipse((bx - rx, by - rv, bx + rx, by + rv), fill=color)
            d.rectangle((bx - rx, ty, bx + rx, by), fill=color)
            d.ellipse((tx - rx, ty - rv, tx + rx, ty + rv), fill=top)
        self.items.append((self.depth(x, y, (z0 + z1) / 2), draw))

    def limb(self, p0, p1, r, color):
        """一根圆棍（胳膊、腿、焊枪）：两头是圆"""
        a, b = self.pt(*p0), self.pt(*p1)

        def draw(d):
            for w, col in ((2 * r + 2, INK), (2 * r, color)):
                d.line((a, b), fill=col, width=int(round(w)))
                for q in (a, b):
                    d.ellipse((q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2), fill=col)
        mid = [(u + v) / 2 for u, v in zip(p0, p1)]
        self.items.append((self.depth(*mid), draw))

    def box(self, x, y, z0, z1, wx, wy, color, top):
        """方块（物件用）：正面 + 顶面，不带侧面"""
        x0, x1 = x - wx / 2, x + wx / 2
        f0 = self.pt(x0, y - wy / 2, z0)
        f1 = self.pt(x1, y - wy / 2, z1)
        t1 = self.pt(x1, y + wy / 2, z1)

        def draw(d):
            d.rectangle((f0[0] - 1, t1[1] - 1, f1[0] + 1, f0[1] + 1), fill=INK)
            d.rectangle((f0[0], f1[1], f1[0], f0[1]), fill=color)
            d.rectangle((f0[0], t1[1], f1[0], f1[1] - 1), fill=top)
        self.items.append((self.depth(x, y, (z0 + z1) / 2), draw))

    def render(self):
        im = Image.new('RGBA', (self.size, self.size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for _, draw in sorted(self.items, key=lambda t: -t[0]):
            draw(d)
        return im


def welder_east(pitch=PITCH, size=64):
    """焊工，朝右走：锅炉桶身子、圆顶头盔 + 毒绿面罩、细铁腿、近侧手拿焊枪。驼背：头往前探，露出后面锅炉的顶盖。
    颜色照现在的焊工（锈棕桶身、暗铁头盔和腿、黄铜肩、毒绿面罩、橙色火苗）；朝上的面一律亮一大档（俯角最直接的线索）。"""
    R = Rig(size=size, ground=size - 8, cx=size // 2 - 4, pitch=pitch)
    rust, rust_top = (125, 63, 40, 255), (214, 150, 96, 255)
    iron, iron_top = (61, 58, 58, 255), (170, 163, 154, 255)
    brass, brass_top = (151, 119, 58, 255), (236, 210, 140, 255)
    green, flame = (124, 255, 79, 255), (240, 138, 42, 255)
    # 腿：近侧（y 负，靠镜头）那条往前迈，远侧那条在后；远侧的脚画得比近侧高
    for y, fx in ((5, -5), (-5, 5)):
        R.limb((fx * 0.3, y, 12), (fx, y, 2), 2, iron)
        R.ball(fx + 1.5, y, 1.5, 4, 3, 2, iron, iron_top)
    # 锅炉身子：竖着的圆桶，顶盖整个露出来
    R.drum(0, 0, 11, 25, 8, 8, rust, rust_top)
    # 远侧的胳膊往后摆
    R.limb((0, 8, 22), (-6, 9, 13), 2, iron)
    # 肩：小黄铜球，远侧的在上面
    for y in (8, -8):
        R.ball(0, y, 24, 2.5, 2.5, 2.5, brass, brass_top)
    # 头盔：往前探（x 正）、略靠镜头，坐在桶顶前沿，后面露出锅炉顶盖
    R.ball(7, -1, 26, 6, 6, 5, iron, iron_top)
    R.ball(12, -3, 25, 2, 3, 2.5, green)
    # 背上两根小烟管，从顶盖后半边伸出来
    for y in (3, -3):
        R.limb((-4, y, 25), (-5, y, 32), 1.2, iron)
    # 近侧的胳膊往前伸，拿着焊枪，枪口一点火苗
    R.limb((0, -8, 22), (8, -10, 16), 2, iron)
    R.limb((8, -10, 16), (16, -10, 14), 1.5, brass)
    R.ball(19, -10, 14, 2.5, 2, 2, flame)
    return R.render()


def preview(im, path, scale=6):
    bg = Image.new('RGBA', im.size, (92, 88, 84, 255))
    bg.alpha_composite(im)
    bg.resize((im.width * scale, im.height * scale), Image.NEAREST).convert('RGB').save(path)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'welder'
    OUT.mkdir(parents=True, exist_ok=True)
    if what == 'welder':
        im = welder_east()
        im.save(OUT / 'welder_east.png')
        preview(im, OUT / 'welder_east_preview.png')
        print(OUT / 'welder_east.png', im.getbbox())
    else:
        raise SystemExit(__doc__)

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
    def ball(self, x, y, z, rx, ry, rz, color, top=None, bias=0):
        """椭球：投影是椭圆（横半径 rx，竖半径 = sqrt((rz·cos)² + (ry·sin)²)）；top = 朝上那一片的颜色（亮一档）。
        bias > 0：贴在别的块面表面上的东西（铁皮、眼睛、鼻子），往前排、后画"""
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
        self.items.append((self.depth(x, y, z) - bias, draw))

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

    def limb(self, p0, p1, r, color, bias=0):
        """一根圆棍（胳膊、腿、焊枪）：两头是圆"""
        a, b = self.pt(*p0), self.pt(*p1)

        def draw(d):
            for w, col in ((2 * r + 2, INK), (2 * r, color)):
                d.line((a, b), fill=col, width=int(round(w)))
                for q in (a, b):
                    d.ellipse((q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2), fill=col)
        mid = [(u + v) / 2 for u, v in zip(p0, p1)]
        self.items.append((self.depth(*mid) - bias, draw))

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


def goblin_east(variant='wild', pitch=PITCH, size=64):
    """哥布林，朝右走（2026-11-29，Jacky：「可以，接着改哥布林」）：驼背、大光头 + 尖耳朵往前探，长胳膊，破布短裙，光脚。
    从上往下看：头顶一大片、背和肩、脚背都是亮面；远侧的手脚画得比近侧高。
    variant：wild（自然）/ armed（背上斜挎一把生锈砍刀）/ mod（远侧半个头是铁皮 + 毒绿眼，近侧胳膊是铁的）"""
    R = Rig(size=size, ground=size - 9, cx=size // 2 - 3, pitch=pitch)
    skin, skin_top = (96, 128, 44, 255), (176, 208, 104, 255)
    skin_dk = (70, 96, 34, 255)
    cloth, cloth_top = (101, 72, 46, 255), (170, 132, 92, 255)
    iron, iron_top = (78, 80, 84, 255), (188, 190, 192, 255)
    rust, rust_top = (128, 70, 40, 255), (206, 140, 92, 255)
    green = (124, 255, 79, 255)
    # 脚：近侧（y 负）往前迈，远侧在后；光脚，脚背朝上是亮面
    for y, fx in ((4, -5), (-4, 6)):
        R.limb((fx * 0.3, y, 11), (fx, y, 2.5), 2.2, skin_dk if y > 0 else skin)
        R.ball(fx + 1.5, y, 1.5, 3.5, 2.5, 1.5, skin, skin_top)
    # 破布短裙：一圈布，顶上被身子压住
    R.drum(0, 0, 9, 13, 6, 5, cloth, cloth_top)
    # 远侧胳膊往后摆（远的那条颜色暗一档）
    R.limb((0, 7, 20), (-6, 8, 11), 2, skin_dk)
    R.ball(-6.5, 8, 10, 2.5, 2.5, 2, skin_dk, skin)
    if variant == 'armed':
        # 背上斜挎的砍刀：刀把从肩后伸出来，刀身斜贴在背上
        R.limb((-6, 2, 13), (-2, 1, 25), 1.2, cloth, bias=-3)
        R.limb((-5, 3, 15), (-3.5, 3, 23), 2.2, rust, bias=-3)
    # 身子：驼背往前倾，背和肩是一大片亮面
    R.ball(1, 0, 18, 6.5, 6, 6, skin, skin_top)
    # 头：往前探、比肩高一点，脖子把头和身子分开；头顶一大片光头
    hx, hz = 10, 26
    R.limb((5, 0, 21), (hx - 2, 0, hz - 2), 2.5, skin_dk)
    R.ball(hx, -1, hz, 5.5, 5.5, 5, skin, skin_top if variant != 'mod' else None)
    if variant == 'mod':
        # 远侧半个头是铁皮（从上面看是头顶的远半边），近半边还是绿皮；铁皮上一只毒绿眼
        R.ball(hx - 0.5, 1.8, hz + 1.2, 4.6, 3.4, 4.2, iron, iron_top, bias=2)
        R.ball(hx + 0.5, -3.2, hz + 1.5, 3.4, 2.4, 3, skin, skin_top, bias=2)
        R.ball(hx + 4.5, 1, hz, 1.4, 1.4, 1.4, green, bias=3)
    # 尖耳朵：往两边、往后翘，从上面看两只都露出来
    for y in (5, -5):
        R.limb((hx - 1, y, hz + 1), (hx - 6, y * 1.9, hz + 3), 1.3, skin_dk if y > 0 else skin)
    # 大鼻子
    R.ball(hx + 5.5, -1.5, hz - 1.5, 2, 1.5, 1.5, skin, bias=2)
    # 近侧胳膊往前摆（改造哥布林这条是铁的）
    arm, arm_top = (iron, iron_top) if variant == 'mod' else (skin, skin_top)
    R.limb((3, -7, 20), (9, -8, 11), 2.2 if variant == 'mod' else 2, arm)
    R.ball(9.5, -8, 10, 2.5, 2.5, 2, arm, arm_top)
    return R.render()


def ironman_east(pitch=PITCH, size=64):
    """铁人，朝右走（2026-11-29 Jacky 定第二关新怪：「要新做一种」，只有制造仓造出来的这一种）：刚浇出来、还没凉透的铸铁人。
    块头大、方：宽肩厚胸，小方头缩在两肩中间，粗胳膊大拳头，粗短腿。从上往下看：肩顶、头顶、拳头背、脚背都是亮面；远侧的手脚画得比近侧高。
    颜色只是占位：铸铁灰、关节一圈暗铁箍、两只毒绿眼。"""
    R = Rig(size=size, ground=size - 5, cx=size // 2 - 2, pitch=pitch)
    iron, iron_top = (64, 62, 66, 255), (168, 162, 160, 255)
    iron_dk, band = (46, 44, 48, 255), (24, 22, 26, 255)
    green = (124, 255, 79, 255)
    # 腿：粗、分得开，近侧（y 负）往前迈，远侧在后；方脚，脚背亮面；膝盖一圈暗铁箍
    for y, fx in ((6, -6), (-6, 6)):
        col = iron_dk if y > 0 else iron
        R.limb((fx * 0.2, y, 17), (fx * 0.6, y, 9), 3.4, col)
        R.limb((fx * 0.6, y, 9), (fx, y, 3), 3.0, col)
        R.ball(fx * 0.6, y, 9, 3.6, 3.6, 2, band, bias=1)
        R.ball(fx + 1.5, y, 2, 5, 4, 2.5, col, iron_top)
    # 腰：一圈铁箍
    R.drum(0, 0, 16, 20, 8, 7, band, iron_dk)
    # 远侧胳膊往后摆，拳头在后
    R.limb((-1, 11, 33), (-7, 13, 21), 3.4, iron_dk)
    R.ball(-8, 13.5, 19, 4, 4, 3.5, iron_dk, iron)
    # 身子：宽肩厚胸，肩顶一大片亮面
    R.ball(0, 0, 29, 11, 8, 7.5, iron, iron_top)
    # 头：小方头，比肩高出一截、略往前；头顶亮面；两只毒绿眼朝右前
    R.limb((2, 0, 34), (4, -1, 41), 2.6, iron_dk)                  # 粗脖子
    R.ball(4.5, -1, 45, 4.8, 4.8, 4.2, iron, iron_top, bias=1)
    R.ball(8.8, -3, 45, 1.2, 1.2, 1.2, green, bias=3)
    R.ball(8.8, 1, 45.5, 1.2, 1.2, 1.2, green, bias=3)
    # 近侧胳膊往前摆，大拳头在前
    R.limb((2, -11, 33), (8, -13, 22), 3.4, iron)
    R.ball(1.5, -11, 34, 4.2, 4, 3.6, iron, iron_top, bias=1)    # 近侧肩头
    R.ball(9, -13.5, 20, 4.4, 4.2, 4, iron, iron_top)
    return R.render()


# MK II（第二关 BOSS）被一层层拆开（2026-11-29 锻造室提、Jacky「可以，按这个方向」）。颜色只是占位：锈红壳、亮面、黄铜、橄榄绿关节、毒绿窗
_RUST, _RUST_TOP, _RUST_DK = (150, 52, 30, 255), (206, 104, 60, 255), (104, 34, 22, 255)
_BRASS, _BRASS_TOP = (176, 128, 52, 255), (228, 186, 96, 255)
_OLIVE, _OLIVE_TOP, _OLIVE_DK = (112, 120, 62, 255), (158, 166, 96, 255), (78, 84, 44, 255)
_IRON, _IRON_TOP, _BAND = (70, 66, 70, 255), (150, 144, 140, 255), (34, 30, 34, 255)
_GREEN = (124, 255, 79, 255)


def _facing(yaw_deg):
    """机器人自己的坐标（f 朝前、s 朝它的左手、z 朝上）→ 世界坐标。yaw -45 = 朝右前（3/4，和步行机、铁人一样）"""
    a = math.radians(yaw_deg)
    fx, fy = math.cos(a), math.sin(a)
    lx, ly = -fy, fx

    def w(f, s_, z):
        return (f * fx + s_ * lx, f * fy + s_ * ly, z)
    return w


def hound_east(pitch=PITCH, size=48, yaw=-30):
    """猛犬，朝右前狂奔（2026-12-02，Jacky 选 A：一眼是狗，变异放在细节上）：瘦长、腿长、头大嘴长；四条腿前后大步伸开（腾空前一刻）。
    第一版（12001）纯侧面：只看得到一道背、比铁甲野猪还长 → 改成和齿轮鼠、野猪一样斜朝右前（yaw -30），背和头顶露出一大片，个子缩一圈。
    从上往下看：背脊、头顶、耳朵、脚背是亮面；远侧的腿画得比近侧高、暗一档。
    颜色只是占位：灰绿病皮、泥褐毛、骨白背刺、毒绿的眼睛和脓包。"""
    R = Rig(size=size, ground=size - 11, cx=size // 2 - 2, pitch=pitch)
    w = _facing(yaw)      # 狗自己的坐标：f 朝前、s 朝它的左手（远侧）、z 朝上
    skin, skin_top = (118, 124, 92, 255), (178, 182, 140, 255)
    skin_dk = (80, 84, 62, 255)
    fur, fur_top = (104, 78, 52, 255), (162, 126, 86, 255)
    bone = (226, 214, 180, 255)
    green = (124, 255, 79, 255)
    Z = 14          # 身子中线离地多高（腿长）
    # 远侧两条腿（s 正）：前腿往前够、后腿往后蹬，暗一档
    R.limb(w(5, 3, Z - 3), w(8, 3.5, Z - 8), 1.6, skin_dk)
    R.limb(w(8, 3.5, Z - 8), w(12, 3.5, 1.5), 1.2, skin_dk)
    R.limb(w(-7, 3, Z - 2), w(-10, 3.5, Z - 7), 1.8, skin_dk)
    R.limb(w(-10, 3.5, Z - 7), w(-14, 3.5, 1.5), 1.2, skin_dk)
    # 尾巴：细、往后上翘
    R.limb(w(-10, 0, Z + 2), w(-15, 0, Z + 5), 0.9, fur)
    # 身子：后胯小、腰细、胸口深；背上一大片亮面（胯和肩是泥褐毛，腰是秃的病皮）
    R.ball(*w(-6, 0, Z + 1), 5, 4.5, 4, fur, fur_top)
    R.ball(*w(0, 0, Z + 0.5), 4.5, 4, 3.4, skin, skin_top)
    R.ball(*w(5, 0, Z), 5, 5, 5, fur, fur_top)
    # 背脊一排骨白小刺
    for f in (-5, -1, 3):
        R.limb(w(f, 0, Z + 4), w(f - 1, 0, Z + 6.5), 0.6, bone, bias=2)
    # 脖子 + 头：往前伸、和肩差不多高；头顶亮面
    R.limb(w(8, 0, Z + 2), w(11, 0, Z + 4), 2.2, skin)
    R.ball(*w(13, 0, Z + 4.5), 3.6, 3.4, 3.1, skin, skin_top)
    # 耳朵往后贴
    for sd in (2.2, -2.2):
        R.limb(w(11.5, sd, Z + 7), w(9, sd * 1.4, Z + 9), 0.9, skin_dk if sd > 0 else skin)
    # 长嘴张开：上颌、下颌
    R.limb(w(15, 0, Z + 4.5), w(19.5, 0, Z + 3), 1.5, skin, bias=1)
    R.limb(w(15, 0, Z + 2), w(18.5, 0, Z + 0.3), 1.0, skin_dk, bias=1)
    # 头侧两排四只毒绿小眼（朝镜头那一侧，一格一只）
    eyes = [w(13.5, -3, Z + 6), w(15, -2.6, Z + 5.8), w(13.5, -3, Z + 4.6), w(15, -2.6, Z + 4.4)]

    def draw_eyes(d):
        for x, y, z in eyes:
            px, py = R.pt(x, y, z)
            d.point((round(px), round(py)), fill=green)
    R.items.append((-999, draw_eyes))
    # 肋旁两个毒绿脓包
    R.ball(*w(1, -3.6, Z - 1), 1.0, 1.0, 1.0, green, bias=3)
    R.ball(*w(-5, -3.6, Z - 2), 0.9, 0.9, 0.9, green, bias=3)
    # 近侧两条腿（s 负）
    R.limb(w(6, -3, Z - 3), w(9, -3.5, Z - 8), 1.8, skin)
    R.limb(w(9, -3.5, Z - 8), w(13, -3.5, 1.5), 1.3, skin)
    R.ball(*w(13.5, -3.5, 1.2), 1.6, 1.3, 1, skin, skin_top)
    R.limb(w(-6, -3, Z - 2), w(-9, -3.5, Z - 7), 1.9, fur)
    R.limb(w(-9, -3.5, Z - 7), w(-13, -3.5, 1.5), 1.3, skin)
    R.ball(*w(-13.5, -3.5, 1.2), 1.6, 1.3, 1, skin, skin_top)
    return R.render()


def mk2_torso_east(pitch=PITCH, size=176, yaw=-40):
    """二阶段：步行机的上半身。两条腿炸掉，躯干砸在地上，腰部断口拖着断管线，断口底下伸出六条短腿贴地爬，朝右前（3/4）。
    水桶躯干（顶上一圈舱盖，从上往下看整个露出来）、左右两块大肩甲（肩甲顶面亮）、背上两根烟囱、胸口朝前一扇大绿窗；胳膊没了，肩甲底下只剩断茬。"""
    R = Rig(size=size, ground=size - 58, cx=size // 2, pitch=pitch)
    w = _facing(yaw)
    # 六条短腿：每边三条（前、中、后），胯在断口下面一圈，膝往外抬，脚尖点地；离镜头远的暗一档
    for side in (1, -1):
        for fo in (1, 0, -1):
            hip = w(18 * fo, 16 * side, 16)
            knee = w(40 * fo, 40 * side, 26)
            foot = w(50 * fo, 52 * side, 0)
            far = knee[1] > 0
            R.limb(hip, knee, 4.4, _OLIVE_DK if far else _OLIVE)
            R.limb(knee, foot, 3.4, _BAND if far else _IRON)
            R.ball(*knee, 4.8, 4.8, 4, _BRASS, _BRASS_TOP, bias=1)
    # 腰部断口：一圈参差的暗铁 + 几根垂下来的断管线
    R.drum(0, 0, 12, 20, 30, 28, _BAND, _RUST_DK)
    for f, s_ in ((20, -10), (6, -26), (24, 12)):
        a, b = w(f, s_, 14), w(f + 4, s_ - 3, 1)
        R.limb(a, b, 1.6, _OLIVE_DK, bias=2)
    # 躯干：圆水桶，顶上一圈舱盖，腰上一道黄铜箍
    R.ball(0, 0, 50, 38, 34, 34, _RUST, _RUST_TOP)
    R.drum(0, 0, 33, 38, 38, 34, _BRASS, _BRASS_TOP)
    R.drum(*w(-2, 0, 0)[:2], 76, 82, 17, 15, _BRASS, _RUST_TOP)
    # 背上两根烟囱
    for f, s_ in ((-22, 8), (-20, -8)):
        x, y, _ = w(f, s_, 0)
        R.drum(x, y, 70, 98, 6, 6, _IRON, _IRON_TOP)
    # 左右两块大肩甲，底下只剩断茬
    for side in (1, -1):
        pad = w(-2, 40 * side, 62)
        stub0, stub1 = w(0, 40 * side, 52), w(6, 46 * side, 42)
        far = pad[1] > 0
        R.limb(stub0, stub1, 4, _OLIVE_DK if far else _OLIVE, bias=0 if far else 1)
        R.ball(*pad, 18, 16, 14, _RUST_DK if far else _RUST, _RUST_TOP, bias=0 if far else 2)
    # 胸口朝前一扇大绿窗（黄铜圈）
    R.ball(*w(34, 0, 50), 11, 11, 12, _BRASS, bias=4)
    R.ball(*w(36, 0, 50), 8, 8, 9, _GREEN, bias=6)
    return R.render()


def mk2_core_east(pitch=PITCH, size=128, yaw=-40):
    """三阶段：胸口绿窗后面的炉心被整个扯出来——一颗毒绿的反应堆罐（竖着的玻璃罐、几道黄铜箍、顶上黄铜盖，从上往下看露出顶面），
    裹在烧红变形的残骨架里：四五根像断肋骨的支架长短不一，有的扒在罐子上、有的往外掰开、有一根断了半截；底座一圈断铁，
    三条断支架当脚撑地，几根断管线拖在地上。约骑士两倍高。"""
    R = Rig(size=size, ground=size - 34, cx=size // 2, pitch=pitch)
    w = _facing(yaw)
    hot, hot_top, hot_dk = (196, 62, 26, 255), (255, 150, 60, 255), (120, 30, 18, 255)
    glass, glass_top = (90, 210, 70, 255), (200, 255, 150, 255)
    # 三条断支架当脚
    for ang in (100, 220, 340):
        a = math.radians(ang)
        p0, p1 = (14 * math.cos(a), 14 * math.sin(a), 14), (30 * math.cos(a), 28 * math.sin(a), 1)
        R.limb(p0, p1, 3, hot_dk if p1[1] > 0 else hot)
    R.drum(0, 0, 10, 20, 24, 22, _BAND, _IRON_TOP)                       # 底座一圈断铁
    R.limb((-16, -10, 12), (-32, -20, 1), 1.8, _OLIVE_DK, bias=2)        # 拖在地上的断管线
    R.limb((18, -6, 12), (36, -14, 1), 1.8, _OLIVE_DK, bias=2)
    # 肋骨：长短不一、弯的方向不一样（远侧的先画）
    ribs = [(70, 52, 1.35, 86), (130, 34, 1.6, 0), (200, 62, 1.25, 84), (250, 30, 1.7, 0), (300, 58, 1.3, 82), (345, 40, 1.45, 70)]
    for ang, top_z, bend, tip_z in ribs:
        a = math.radians(ang)
        x, y = 21 * math.cos(a), 21 * math.sin(a)
        far = y > 0
        col = hot_dk if far else hot
        mid = (x * bend, y * bend, top_z)
        R.limb((x, y, 18), mid, 4.2, col, bias=0 if far else 3)
        if tip_z:                                                        # 没断的那几根往回扒在罐子上
            R.limb(mid, (x * 0.75, y * 0.75, tip_z), 3.6, col, bias=0 if far else 3)
    R.drum(0, 0, 20, 78, 19, 18, glass, glass_top)                       # 反应堆罐（黄铜箍交给模型画，草图里画成圆盘会像叠盖子）
    R.drum(0, 0, 78, 84, 20, 19, _BRASS, _BRASS_TOP)                     # 顶上黄铜盖
    # 近侧的肋骨压在罐子前面
    for ang, top_z, bend, tip_z in ribs:
        a = math.radians(ang)
        x, y = 21 * math.cos(a), 21 * math.sin(a)
        if y > 0:
            continue
        mid = (x * bend, y * bend, top_z)
        R.limb((x, y, 18), mid, 4.2, hot, bias=6)
        if tip_z:
            R.limb(mid, (x * 0.75, y * 0.75, tip_z), 3.6, hot, bias=6)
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
    elif what.startswith('goblin'):      # goblin_wild / goblin_wild_armed / goblin_mod
        v = {'goblin_wild': 'wild', 'goblin_wild_armed': 'armed', 'goblin_mod': 'mod'}[what]
        im = goblin_east(v)
        im.save(OUT / f'{what}_east.png')
        preview(im, OUT / f'{what}_east_preview.png')
        print(OUT / f'{what}_east.png', im.getbbox())
    elif what == 'ironman':
        im = ironman_east()
        im.save(OUT / 'ironman_east.png')
        preview(im, OUT / 'ironman_east_preview.png')
        print(OUT / 'ironman_east.png', im.getbbox())
    elif what == 'hound':
        im = hound_east()
        im.save(OUT / 'hound_east.png')
        preview(im, OUT / 'hound_east_preview.png', scale=8)
        print(OUT / 'hound_east.png', im.getbbox())
    elif what in ('mk2_torso', 'mk2_core'):
        im = {'mk2_torso': mk2_torso_east, 'mk2_core': mk2_core_east}[what]()
        im.save(OUT / f'{what}_east.png')
        preview(im, OUT / f'{what}_east_preview.png', scale=4)
        print(OUT / f'{what}_east.png', im.getbbox())
    else:
        raise SystemExit(__doc__)

"""美术处理的公共函数：洋红底抠图、套色板、统一描边、按显示尺寸 ×2 缩放、切精灵条。

依赖：Pillow、NumPy、opencv-python（本机已装，没有新装包）。
所有颜色数组都是 float32、RGB 顺序、0–255；alpha 是 0–1。
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

OUTLINE = '#1A1420'
SRC_SCALE = 2            # 源图 = 显示尺寸 ×2
OUTLINE_DISPLAY_PX = 4   # 规范：显示尺寸下外描边约 4px


def hex2rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def load_rgb(path):
    return np.array(Image.open(path).convert('RGB')).astype(np.float32)


def save_rgba(path, rgb, alpha):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
    c = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    c[a == 0] = 0
    Image.fromarray(np.dstack([c, a]), 'RGBA').save(path, optimize=True)


def load_rgba(path):
    im = np.array(Image.open(path).convert('RGBA')).astype(np.float32)
    return im[..., :3], im[..., 3] / 255.0


# ---------------------------------------------------------------- 抠图
def key_magenta(rgb, remove_specks=True):
    """把纯洋红底抠掉。洋红度 m = min(R,B) − G：底约 250，角色颜色都 ≤ 20。
    边缘按线性混合反推 alpha；半透明边一律当作描边色（所有素材都有黑描边）。"""
    m = np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1]
    border = np.concatenate([m[:8].ravel(), m[-8:].ravel(), m[:, :8].ravel(), m[:, -8:].ravel()])
    m_bg = float(np.median(border))
    if m_bg < 150:
        raise ValueError(f'边缘不像洋红底（m={m_bg:.0f}），检查原图')
    lo, hi = 24.0, m_bg - 22.0
    alpha = 1.0 - np.clip((m - lo) / (hi - lo), 0, 1)
    out = rgb.copy()
    out[alpha < 0.98] = hex2rgb(OUTLINE)
    if remove_specks:
        binm = (alpha > 0.5).astype(np.uint8)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(binm, connectivity=8)
        min_area = 0.0002 * binm.size
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < min_area:
                alpha[lab == i] = 0
    return out, alpha.astype(np.float32)


def key_native_alpha(rgba):
    """原图自带透明通道时（Codex 带参考图出图偶尔会这样，还带一圈淡光晕）：
    直接用它的 alpha，把低透明度的光晕切掉。"""
    a = rgba[..., 3] / max(float(rgba[..., 3].max()), 1.0)
    alpha = np.clip((a - 0.35) / 0.6, 0, 1).astype(np.float32)
    rgb = rgba[..., :3].copy()
    rgb[alpha < 0.98] = hex2rgb(OUTLINE)
    return rgb, alpha


def cutout(path):
    """读原图并抠成 (rgb, alpha, 方式)。自带透明通道就用通道，否则按洋红底抠。"""
    im = Image.open(path)
    if im.mode == 'RGBA':
        arr = np.array(im).astype(np.float32)
        if (arr[..., 3] < 8).mean() > 0.05:
            rgb, alpha = key_native_alpha(arr)
            return rgb, alpha, 'native-alpha'
    rgb, alpha = key_magenta(np.array(im.convert('RGB')).astype(np.float32))
    return rgb, alpha, 'magenta-key'


def bbox(alpha, thr=0.05):
    ys, xs = np.where(alpha > thr)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def crop(rgb, alpha, box, pad=0):
    x0, y0, x1, y1 = box
    h, w = alpha.shape
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)
    return rgb[y0:y1, x0:x1].copy(), alpha[y0:y1, x0:x1].copy()


def pad(rgb, alpha, p):
    rgb2 = cv2.copyMakeBorder(rgb, p, p, p, p, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    a2 = cv2.copyMakeBorder(alpha, p, p, p, p, cv2.BORDER_CONSTANT, value=0)
    return rgb2, a2


# ---------------------------------------------------------------- 套色板
def _lab(rgb):
    return cv2.cvtColor((rgb / 255.0).astype(np.float32).reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3)


def snap_palette(rgb, palette_hex, strength=1.0, return_index=False):
    """每个像素换成色板里 Lab 距离最近的颜色。在大图上做，缩小后边缘自然抗锯齿。"""
    pal = np.stack([hex2rgb(h) for h in palette_hex])
    pal_lab = _lab(pal)
    h, w, _ = rgb.shape
    lab = _lab(rgb)
    best = np.full(lab.shape[0], np.inf, np.float32)
    idx = np.zeros(lab.shape[0], np.int32)
    for i, pl in enumerate(pal_lab):
        d = ((lab - pl) ** 2).sum(1)
        better = d < best
        best[better] = d[better]
        idx[better] = i
    snapped = pal[idx].reshape(h, w, 3)
    out = rgb * (1 - strength) + snapped * strength
    if return_index:
        return out, idx.reshape(h, w), np.sqrt(best).reshape(h, w)
    return out


# ---------------------------------------------------------------- 描边
def luminance(rgb):
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def measure_outline(rgb, alpha, dark_lum=60):
    """量外描边粗细（像素）：从轮廓外一圈像素，到最近的「非深色不透明像素」的距离，取中位数。"""
    opaque = alpha > 0.5
    dark = luminance(rgb) < dark_lum
    solid = opaque & ~dark
    if solid.sum() == 0:
        return 0.0
    dist = cv2.distanceTransform((~solid).astype(np.uint8), cv2.DIST_L2, 5)
    ring = (cv2.dilate(opaque.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & ~opaque
    if ring.sum() == 0:
        return 0.0
    return float(np.median(dist[ring]) - 1.0)


def add_outline(rgb, alpha, radius):
    """在轮廓外再加一圈 radius 像素的描边色。调用前先 pad 够。"""
    if radius < 0.5:
        return rgb, alpha
    r = int(round(radius))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    dil = cv2.dilate((alpha > 0.5).astype(np.uint8), k).astype(np.float32)
    dil = cv2.GaussianBlur(dil, (0, 0), 0.8)
    oc = hex2rgb(OUTLINE)
    a3 = alpha[..., None]
    out_rgb = rgb * a3 + oc * (1 - a3)
    out_a = np.maximum(alpha, dil)
    return out_rgb, out_a


# ---------------------------------------------------------------- 缩放
def resize_rgba(rgb, alpha, scale=None, size=None):
    h, w = alpha.shape
    if size is None:
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
    pm = rgb * alpha[..., None]
    interp = cv2.INTER_AREA if size[0] <= w else cv2.INTER_CUBIC
    pm2 = cv2.resize(pm, size, interpolation=interp)
    a2 = np.clip(cv2.resize(alpha, size, interpolation=interp), 0, 1)
    rgb2 = pm2 / np.maximum(a2, 1e-4)[..., None]
    return np.clip(rgb2, 0, 255), a2


def fit_sprite(rgb, alpha, display_h, palette=None, snap=1.0, outline_display_px=OUTLINE_DISPLAY_PX,
               scale_override=None, extra=None):
    """抠好的大图 → 套色板 → 补描边到统一粗细 → 缩到 显示高度×2。
    返回 (rgb, alpha, info)。
    scale_override：精灵条各帧共用同一个缩放时传入（原图像素→源图像素）。
    extra：跟着一起裁剪缩放的附加蒙版（例如动力核心），结果放在 info['extra']。"""
    def cut(arr, b):
        return arr[b[1]:b[3], b[0]:b[2]].copy()

    b = bbox(alpha)
    rgb, alpha = cut(rgb, b), cut(alpha, b)
    if extra is not None:
        extra = cut(extra, b)
    if palette:
        rgb = snap_palette(rgb, palette, snap)
    target_h = display_h * SRC_SCALE
    want_src = outline_display_px * SRC_SCALE          # 源图上的描边粗细
    have = measure_outline(rgb, alpha)                  # 原图上已有的描边
    s0 = scale_override or target_h / alpha.shape[0]
    extra_px = max(0.0, want_src / s0 - have)
    p = int(np.ceil(extra_px)) + 4
    rgb, alpha = pad(rgb, alpha, p)
    if extra is not None:
        extra = cv2.copyMakeBorder(extra, p, p, p, p, cv2.BORDER_CONSTANT, value=0)
    rgb, alpha = add_outline(rgb, alpha, extra_px)
    b = bbox(alpha)
    rgb, alpha = cut(rgb, b), cut(alpha, b)
    if extra is not None:
        extra = cut(extra, b)
    s = scale_override or target_h / alpha.shape[0]
    h, w = alpha.shape
    size = (max(1, round(w * s)), max(1, round(h * s)))
    rgb, alpha = resize_rgba(rgb, alpha, size=size)
    info = dict(raw_outline_px=round(have, 1), added_outline_px=round(extra_px, 1), scale=round(s, 4),
                final_outline_src_px=round((have + extra_px) * s, 1))
    if extra is not None:
        info['extra'] = np.clip(cv2.resize(extra, size, interpolation=cv2.INTER_AREA), 0, 1)
    return rgb, alpha, info


def place_on_canvas(rgb, alpha, canvas_w, canvas_h, x, y):
    """把精灵贴到透明画布上，(x, y) 是左上角。"""
    out_rgb = np.zeros((canvas_h, canvas_w, 3), np.float32)
    out_a = np.zeros((canvas_h, canvas_w), np.float32)
    h, w = alpha.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas_w, x + w), min(canvas_h, y + h)
    if x1 <= x0 or y1 <= y0:
        return out_rgb, out_a
    out_rgb[y0:y1, x0:x1] = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
    out_a[y0:y1, x0:x1] = alpha[y0 - y:y1 - y, x0 - x:x1 - x]
    return out_rgb, out_a


def body_anchor_x(alpha):
    """身体的水平中心：按「离轮廓的距离」的平方加权求质心。
    躯干、头盔这种厚实的大块权重大，剑、尾巴、四肢这种细长的东西几乎不算数，
    所以拖在身后的剑不会把锚点带偏。脚下阴影和碰撞中心都对着这条线。"""
    d = cv2.distanceTransform((alpha > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    w = (d ** 2).sum(0)
    return float((w * np.arange(w.size)).sum() / max(w.sum(), 1e-6))


def mass_center(alpha):
    ys, xs = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    t = max(alpha.sum(), 1e-6)
    return float((xs * alpha).sum() / t), float((ys * alpha).sum() / t)


# ---------------------------------------------------------------- 切精灵条
def split_cells(alpha, cols, rows=1):
    """按等分格子切帧：每个连通块按质心归到最近的格子。返回每帧的布尔蒙版（整图大小）。"""
    h, w = alpha.shape
    binm = (alpha > 0.5).astype(np.uint8)
    merged = cv2.dilate(binm, np.ones((9, 9), np.uint8))
    n, lab, stats, cents = cv2.connectedComponentsWithStats(merged, connectivity=8)
    masks = [np.zeros((h, w), bool) for _ in range(cols * rows)]
    straddle = 0
    for i in range(1, n):
        cx, cy = cents[i]
        c = min(cols - 1, int(cx / (w / cols)))
        r = min(rows - 1, int(cy / (h / rows)))
        x0, bw = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_WIDTH]
        if int(x0 / (w / cols)) != int((x0 + bw - 1) / (w / cols)) and bw > 0.5 * w / cols:
            straddle += 1
        masks[r * cols + c] |= (lab == i)
    return masks, straddle


# ---------------------------------------------------------------- 合成（总览 / 示意用）
def over(dst_rgb, src_rgb, src_a, x, y):
    """把 RGBA 精灵叠到不透明底图上（原地改 dst_rgb）。"""
    H, W, _ = dst_rgb.shape
    h, w = src_a.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = src_a[y0 - y:y1 - y, x0 - x:x1 - x, None]
    dst_rgb[y0:y1, x0:x1] = dst_rgb[y0:y1, x0:x1] * (1 - a) + src_rgb[y0 - y:y1 - y, x0 - x:x1 - x] * a


def to_pil(rgb, alpha=None):
    c = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    if alpha is None:
        return Image.fromarray(c, 'RGB')
    a = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([c, a]), 'RGBA')

"""量主菜单样图：和 A3 比亮度、像素格、颜色数；按区域给亮度。
python menu_check.py <样图 1280x720> <A3 1280x720>
"""
import sys
import numpy as np
from PIL import Image


def lum(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def grid_ok(a):
    b = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3)
    same = (b == b[:, :1, :, :1]).all(axis=(1, 3, 4))
    return same.mean()


def stats(L):
    return 'median %5.1f  p10 %5.1f  p90 %5.1f  p99 %5.1f  mean %5.1f' % (
        np.median(L), np.percentile(L, 10), np.percentile(L, 90), np.percentile(L, 99), L.mean())


def main(p, ref):
    for name, path in (('样图', p), ('A3', ref)):
        a = np.asarray(Image.open(path).convert('RGB')).astype(int)
        print(f'== {name} {a.shape[1]}x{a.shape[0]}')
        print('  2x2 一致块', '%.4f' % grid_ok(a))
        s = a[::2, ::2]
        n = len(np.unique(s.reshape(-1, 3), axis=0))
        print('  颜色数', n)
        L = lum(s.astype(float))
        print('  整张  ', stats(L))
        H, W = L.shape
        # 区域：左三分之一（按钮区，标题下面）、中间（塔）、右三分之一（骑士）、下半（近景）、上半（天）
        regions = {
            '左1/3 下半(按钮)': L[H // 2:, :W // 3],
            '左1/3 上 40%(标题)': L[:int(H * .4), :W // 3],
            '中 1/3(塔)': L[:, W // 3:2 * W // 3],
            '右 1/3(骑士)': L[:, 2 * W // 3:],
            '上半': L[:H // 2],
            '下半': L[H // 2:],
            '四周 10%': np.concatenate([L[:H // 10].ravel(), L[-H // 10:].ravel(), L[:, :W // 10].ravel(), L[:, -W // 10:].ravel()]),
        }
        for k, v in regions.items():
            print(f'  {k:<16}', stats(v), ' 起伏(std) %.1f' % v.std())


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1], sys.argv[2])

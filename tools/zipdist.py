"""把 dist/ 打成 itch 网页版 zip，路径一律用正斜杠。

原来用 Windows 自带的 PowerShell Compress-Archive，它把路径存成 assets\\index-xxx.js（反斜杠）；itch 的服务器是 Linux，
解出来是根目录下一个名字里带反斜杠的文件，结果整包只有 index.html 能打开、其余全是 404（2026-11-29 第一次传 itch 时撞上）。
而且 Python 在 Windows 上读 zip 会自动把反斜杠换成正斜杠，tools/zipcheck.py 原来一直看不出来（现在改读原始文件名）。

用法：python -I tools/zipdist.py dist builds/shift-knight-web.zip
"""
import os
import sys
import zipfile

src, out = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
if os.path.exists(out):
    os.remove(out)
n = 0
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, dirs, files in os.walk(src):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            arc = os.path.relpath(p, src).replace(os.sep, '/')
            z.write(p, arc)
            n += 1
print(f"zipped {n} files -> {out}")

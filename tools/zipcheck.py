"""检查 itch 网页版压缩包：index.html 必须在根目录，路径必须用正斜杠（itch 解压后按 / 找文件）。

用法：python -I tools/zipcheck.py builds/shift-knight-web.zip
"""
import sys
import zipfile

BACKSLASH = chr(92)

names = zipfile.ZipFile(sys.argv[1]).namelist()
bad = [n for n in names if BACKSLASH in n]
print(f"{len(names)} entries; index.html at root: {'index.html' in names}; backslash paths: {len(bad)}")
for n in bad[:5]:
    print("  ", n)
sys.exit(1 if bad or "index.html" not in names else 0)

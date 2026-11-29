"""检查 itch 网页版压缩包：index.html 必须在根目录，路径必须用正斜杠（itch 解压后按 / 找文件）。

用法：python -I tools/zipcheck.py builds/shift-knight-web.zip
"""
import sys
import zipfile

BACKSLASH = chr(92)

z = zipfile.ZipFile(sys.argv[1])
names = z.namelist()
# 看原样存着的文件名：Python 在 Windows 上读 zip 会把反斜杠自动换成正斜杠（filename），只有 orig_filename 是原样的
bad = [i.orig_filename for i in z.infolist() if BACKSLASH in i.orig_filename]
# itch 网页游戏的上限（https://itch.io/docs/creators/html5）：解压后最多 1000 个文件、路径最长 240 个字、总共 500MB、单个文件 200MB
files = [i for i in z.infolist() if not i.is_dir()]
total = sum(i.file_size for i in files)
biggest = max((i.file_size for i in files), default=0)
longest = max((len(n) for n in names), default=0)
over = len(files) > 1000 or longest > 240 or total > 500e6 or biggest > 200e6
print(f"{len(names)} entries ({len(files)} files, limit 1000); index.html at root: {'index.html' in names}; backslash paths: {len(bad)}")
print(f"unzipped {total / 1e6:.1f} MB (limit 500); biggest file {biggest / 1e6:.1f} MB (limit 200); longest path {longest} (limit 240)")
for n in bad[:5]:
    print("  ", n)
if over:
    print("OVER ITCH LIMITS")
sys.exit(1 if bad or over or "index.html" not in names else 0)

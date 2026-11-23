"""读 API 钥匙。钥匙只放在 Windows 用户环境变量里：不打印、不写盘、不进仓库。

    from keys import get_key
    key = get_key('某某_API_KEY')

检查某个变量存没存好（只报有没有和长度，不显示内容）：
    python tools/art/keys.py 某某_API_KEY

先读当前进程的环境变量；读不到再直接读注册表 HKCU\\Environment，
所以刚存好的变量不用重启软件就能读到。
"""
import os
import sys


def find_key(name):
    k = os.environ.get(name)
    if not k and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h:
                k, _ = winreg.QueryValueEx(h, name)
        except OSError:
            k = None
    return (k or '').strip() or None


def get_key(name):
    k = find_key(name)
    if not k:
        raise SystemExit(f'找不到 {name}（进程环境变量和 HKCU\\Environment 里都没有）')
    return k


if __name__ == '__main__':
    for n in sys.argv[1:]:
        k = find_key(n)
        print(f'{n}: ' + (f'存好了，长度 {len(k)}' if k else '没找到'))

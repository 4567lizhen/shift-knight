"""重做排队：一条「车道」按顺序跑几段重做；每开一段之前等到同时在跑的重做进程 < 8（PixelLab 同时最多 8 个任务）。
几条车道同时开时用一个锁目录排队检查，免得一起看到「还有空位」一起挤进去（2026-11-26 踩过：三条车道同时开，挤到 10 个，老进程撞 429 退出）。

    python tools/art/px_redo_lane.py <编号> ...           # 死亡动画（px_enemy_redo_death.py redo <编号>）
    python tools/art/px_redo_lane.py loop:<编号> ...      # 走路 / 动作循环（px_enemy_redo.py redo <编号>）
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / 'raw' / 'art' / 'pixellab' / 'production' / 'redo_lane.lock'
PS = "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'px_enemy_redo' }).Count"
MAX = 8


def running():
    out = subprocess.run(['powershell', '-NoProfile', '-Command', PS], capture_output=True, text=True).stdout.strip()
    return int(out or 0)


def take_slot():
    while True:
        try:
            LOCK.mkdir()
        except FileExistsError:
            if time.time() - LOCK.stat().st_mtime > 120:          # 上一个拿锁的进程死了：锁过期
                LOCK.rmdir()
            time.sleep(5)
            continue
        if running() < MAX:
            return                                                # 拿着锁返回：子进程起来以后再放
        LOCK.rmdir()
        time.sleep(20)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for item in sys.argv[1:]:
        take_slot()
        if item.startswith('loop:'):
            cmd = [sys.executable, str(ROOT / 'tools' / 'art' / 'px_enemy_redo.py'), 'redo', item[5:]]
        else:
            cmd = [sys.executable, str(ROOT / 'tools' / 'art' / 'px_enemy_redo_death.py'), 'redo', item]
        print('开始', item, flush=True)
        p = subprocess.Popen(cmd, cwd=ROOT)
        time.sleep(8)                                             # 等子进程出现在进程表里再放锁
        LOCK.rmdir()
        p.wait()

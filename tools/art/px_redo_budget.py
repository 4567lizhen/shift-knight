"""重做花费看门狗：每分钟查一次 PixelLab 余额（查询不花次数），余额掉到下限就停掉所有重做进程（车道 + 补帧），打印一行。

    python tools/art/px_redo_budget.py <余额下限>
"""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab as P  # noqa: E402

KILL = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'px_enemy_redo|px_redo_lane' } "
        "| ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
ALIVE = "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'px_enemy_redo|px_redo_lane' }).Count"

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    floor = float(sys.argv[1])
    while True:
        try:
            left = P.generations_left()
        except Exception:                      # 网络抖一下：下一分钟再查
            time.sleep(60)
            continue
        if left <= floor:
            subprocess.run(['powershell', '-NoProfile', '-Command', KILL])
            print(f'余额 {left} ≤ 下限 {floor}：已停掉所有重做进程', flush=True)
            break
        alive = subprocess.run(['powershell', '-NoProfile', '-Command', ALIVE], capture_output=True, text=True).stdout.strip()
        if alive in ('', '0'):
            print(f'重做进程都跑完了，余额 {left}', flush=True)
            break
        time.sleep(60)

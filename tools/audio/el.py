"""ElevenLabs 调用的公共部分：读钥匙、查余额、记账。

钥匙只在运行时读（进程环境变量，读不到再读 HKCU\\Environment），
不打印、不写盘。每次计费调用前后各查一次余额，差值记进账本。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "raw" / "audio"
REVIEW = ROOT / "review" / "音频样张"
LEDGER = RAW / "ledger.jsonl"
API = "https://api.elevenlabs.io"

_KEY: str | None = None


def _key() -> str:
    global _KEY
    if _KEY:
        return _KEY
    k = os.environ.get("ELEVENLABS_API_KEY")
    if not k and sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k, _ = winreg.QueryValueEx(h, "ELEVENLABS_API_KEY")
        except OSError:
            k = None
    if not k:
        raise SystemExit("找不到 ELEVENLABS_API_KEY（进程环境变量和 HKCU\\Environment 都没有）")
    _KEY = k.strip()
    return _KEY


def headers(extra: dict | None = None) -> dict:
    h = {"xi-api-key": _key()}
    if extra:
        h.update(extra)
    return h


def get(path: str, **params) -> dict:
    r = requests.get(API + path, headers=headers(), params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def credits_used() -> int:
    """本月已用积分（订阅接口的 character_count）。这个接口限流很紧，撞上 429 就等一等再试。"""
    wait = 8
    for _ in range(8):
        r = requests.get(API + "/v1/user/subscription", headers=headers(), timeout=60)
        if r.status_code == 429:
            time.sleep(wait)
            wait = min(wait * 1.5, 40)
            continue
        r.raise_for_status()
        return int(r.json()["character_count"])
    raise RuntimeError("查余额一直被限流")


def credits_left() -> int:
    s = get("/v1/user/subscription")
    return int(s["character_limit"]) - int(s["character_count"])


def log(entry: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), **entry}
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


_last_used: int | None = None


def billed_post(label: str, path: str, *, params=None, json_body=None, files=None,
                data=None, timeout=600, meta: dict | None = None,
                save_to: Path | None = None) -> requests.Response:
    """发一次计费请求，用前后余额差算出实际消耗并记账。失败也记。

    成功的响应先写盘（save_to），再去查账，查账出问题也不会丢文件。
    """
    global _last_used
    polled = path.startswith("/v1/music")  # 音乐和分轨的响应里没有 character-cost，只能看余额差
    if polled:
        before = _last_used if _last_used is not None else settle()
    t0 = time.time()
    r = requests.post(API + path, headers=headers(), params=params, json=json_body,
                      files=files, data=data, timeout=timeout)
    dt = round(time.time() - t0, 1)
    if r.status_code == 200 and save_to is not None:
        save_to.parent.mkdir(parents=True, exist_ok=True)
        save_to.write_bytes(r.content)
    hdr = r.headers.get("character-cost", "")
    if not polled:
        # 音效和旁白的响应头直接给出本次消耗（第一批里和余额差逐条对过，一致），不用再轮询余额
        cost = int(hdr) if (r.status_code == 200 and hdr.isdigit()) else 0
        note = None if (r.status_code != 200 or hdr.isdigit()) else "响应里没有 character-cost，消耗待对账"
        _last_used = None
        interesting = {k.lower(): v for k, v in r.headers.items()
                       if k.lower() in ("character-cost", "request-id", "content-type")}
        entry = {"label": label, "path": path, "status": r.status_code, "seconds": dt,
                 "credits": cost, "headers": interesting, **(meta or {})}
        if note:
            entry["note"] = note
        if r.status_code != 200:
            entry["error"] = r.text[:600]
        log(entry)
        print(f"[{label}] {r.status_code} {dt}s 消耗 {cost} 积分" + (f" ⚠ {note}" if note else ""))
        if r.status_code != 200:
            print("   错误：", r.text[:600])
        return r
    # 余额入账有延迟（实测音乐要十几秒），成功的请求轮询到数字变化为止
    after = before
    note = None
    try:
        waited = 0.0
        while r.status_code == 200 and waited < 40:
            time.sleep(4)
            waited += 4
            after = credits_used()
            if after != before:
                break
        if r.status_code == 200 and after == before:
            note = "40 秒内余额没变，消耗待对账"
    except Exception as e:  # noqa: BLE001
        note = f"查余额失败（{type(e).__name__}），消耗待对账"
    _last_used = after
    interesting = {k.lower(): v for k, v in r.headers.items()
                   if k.lower() in ("character-cost", "song-id", "request-id",
                                    "content-type", "history-item-id")}
    entry = {"label": label, "path": path, "status": r.status_code, "seconds": dt,
             "credits": after - before, "used_after": after, "headers": interesting,
             **(meta or {})}
    if note:
        entry["note"] = note
    if r.status_code != 200:
        entry["error"] = r.text[:600]
    log(entry)
    print(f"[{label}] {r.status_code} {dt}s 消耗 {after - before} 积分（累计已用 {after}）" + (f" ⚠ {note}" if note else ""))
    if r.status_code != 200:
        print("   错误：", r.text[:600])
    return r


def settle(timeout: float = 90) -> int:
    """等余额追上账本（按响应头记账的调用入账有延迟），返回当前已用积分。"""
    want = ledger_total()
    waited = 0.0
    used = credits_used()
    while used != want and waited < timeout:
        time.sleep(5)
        waited += 5
        used = credits_used()
    if used != want:
        print(f"⚠ 余额 {used} 和账本 {want} 对不上（差 {used - want}），继续，但这次的差值要事后对账")
    return used


def ledger_total() -> int:
    if not LEDGER.exists():
        return 0
    total = 0
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if line.strip():
            total += int(json.loads(line).get("credits", 0))
    return total


# 原来：第一批上限 25,000（实际 4,604）+ 第二批报给 Jacky 的 8,000，累计不超过 12,604。
# 2026-11-27 Jacky：「Eleven Labs 你没有使用上限，你想用多少就用多少，直到用完为止，用完直接跟我说，我再去充钱。」
# 所以现在只按账户剩余额度拦：不够这一次就停，停了告诉他去充值。
BUDGET = None


_LEFT: dict = {}


def guard(expected: int) -> None:
    """账户剩余额度不够这一次就停。订阅接口每个进程只查一次（查太勤会被限流 429），之后按账本里新花的扣。"""
    if not _LEFT:
        s = get("/v1/user/subscription")
        _LEFT.update(left=int(s["character_limit"]) - int(s["character_count"]), ledger=ledger_total())
    left = _LEFT["left"] - (ledger_total() - _LEFT["ledger"])
    if expected > left:
        raise SystemExit(f"额度不够：账户还剩约 {left}，这次预计 {expected}。告诉 Jacky 去充值")


if __name__ == "__main__":
    s = get("/v1/user/subscription")
    print("档位:", s.get("tier"), "已用:", s["character_count"], "上限:", s["character_limit"],
          "剩余:", s["character_limit"] - s["character_count"])
    print("本轮账本合计:", ledger_total())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""race_cs_01 · 并发双请求抢同一廊道占用。

现场：两个席位同时把昆苗箱07塞进同一启用廊道。
期望：只落一行正式收货，落选席拿到「占用」拒因；占用边保持唯一。

用法：
    python3 race_cs_01.py [base_url]
默认 base_url=http://127.0.0.1:13100，也可用环境变量 COLDSPAN_BASE 覆盖。
退出码：0=占用边唯一（PASS），1=双双留下正式行（FAIL）。
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("COLDSPAN_BASE", "http://127.0.0.1:13100")).rstrip("/")
LANE = "L-昆苗08"
RUN = str(int(time.time()))
BOX = f"BOX-昆苗箱07-R{RUN}"


def _req(method: str, path: str, cookie: str | None = None, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if cookie:
        req.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8") or "{}"
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"detail": raw}


def login() -> str:
    req = urllib.request.Request(
        BASE + "/api/login",
        data=json.dumps({"username": "dispatcher", "password": "coldspan"}).encode("utf-8"),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=15) as resp:
        set_cookie = resp.headers.get("Set-Cookie", "")
    pair = set_cookie.split(";", 1)[0]
    if not pair.startswith("coldspan_session="):
        raise SystemExit("登录失败：未拿到 coldspan_session")
    return pair


def ensure_lane(cookie: str) -> None:
    code, data = _req("GET", "/api/lanes", cookie)
    lanes = {x["lane_code"]: x for x in data.get("items", [])}
    if lanes.get(LANE, {}).get("status") == "启用":
        return
    if LANE not in lanes:
        c, d = _req("POST", "/api/lanes", cookie, {
            "lane_code": LANE, "zone_name": "昆苗启用廊", "temp_set_c": -18.0,
            "status": "启用", "note": "race_cs_01 双席位抢同一廊道占用",
        })
        if c >= 400:
            raise SystemExit(f"建廊失败：{c} {d}")
    else:
        c, d = _req("POST", f"/api/lanes/{lanes[LANE]['id']}/status", cookie, {"status": "启用"})
        if c >= 400:
            raise SystemExit(f"启用廊道失败：{c} {d}")


def main() -> int:
    cookie = login()
    ensure_lane(cookie)

    results: list[tuple[str, int, str]] = []

    def seat(seat_name: str, lot_no: str) -> None:
        code, data = _req("POST", "/api/intake", cookie, {
            "lot_no": lot_no, "box_code": BOX, "lane_code": LANE,
            "product_sku": "SKU-昆苗", "qty": 5, "status": "正式收货",
        })
        detail = data.get("detail") or json.dumps(data, ensure_ascii=False)
        results.append((seat_name, code, str(detail)))

    t1 = threading.Thread(target=seat, args=("席位甲", f"LOT-RACE-{RUN}-1"))
    t2 = threading.Thread(target=seat, args=("席位乙", f"LOT-RACE-{RUN}-2"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    _, listing = _req("GET", "/api/intake", cookie)
    formal = [
        x for x in listing.get("items", [])
        if x.get("box_code") == BOX and x.get("status") == "正式收货"
    ]

    print(f"目标箱 {BOX} @ {LANE}")
    for seat_name, code, detail in results:
        print(f"  {seat_name}: HTTP {code} · {detail}")
    print(f"正式收货行数：{len(formal)}")

    oks = [r for r in results if r[1] < 400]
    rejects = [r for r in results if r[1] >= 400]
    if len(formal) == 1 and len(oks) == 1 and any("占用" in r[2] for r in rejects):
        print("PASS · 占用边唯一，落选席拿到占用拒因")
        return 0
    print("FAIL · 双请求抢同一廊道占用后留下多行正式收货，或落选席未拿到占用拒因")
    return 1


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""争用失败测：双席位抢同一廊道占用，双双留下正式行（占用键各写各的）。

两个席位同时把昆苗箱07塞进同一启用廊道：只允许一席落正式收货，
另一席必须拿到占用拒因；交班贯验读占用边时正式/影子拆两套，
不得合成一行冒充齐套。
"""
from pathlib import Path
import sys
import threading

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from db import connect
from services import intake_svc, lane_svc, survey_svc


def _formal_rows(box_code: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM intake_lot WHERE box_code=? AND status='正式收货' ORDER BY id",
            (box_code,),
        ).fetchall()
    return [dict(r) for r in rows]


def test_cs_f01_c(停廊偷写入库):
    ctx = 停廊偷写入库
    box = ctx["box_code"]

    # 另开一条启用廊道，供双席位争抢（停用廊道由失败测甲覆盖）
    lane_svc.create_item(
        {
            "lane_code": "L-昆苗08",
            "zone_name": "昆苗启用廊",
            "temp_set_c": -18.0,
            "status": "启用",
            "note": "双席位抢同一廊道占用",
        },
        "夹具",
    )

    results: list[tuple[str, str, str]] = []

    def seat(seat_name: str, lot_no: str) -> None:
        try:
            item = intake_svc.create_item(
                {
                    "lot_no": lot_no,
                    "box_code": box,
                    "lane_code": "L-昆苗08",
                    "product_sku": "SKU-昆苗",
                    "qty": 5,
                    "status": "正式收货",
                },
                seat_name,
            )
            results.append((seat_name, "ok", str(item["lot_no"])))
        except ValueError as e:
            results.append((seat_name, "reject", str(e)))

    t1 = threading.Thread(target=seat, args=("席位甲", "LOT-昆苗07-抢1"))
    t2 = threading.Thread(target=seat, args=("席位乙", "LOT-昆苗07-抢2"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    oks = [r for r in results if r[1] == "ok"]
    rejects = [r for r in results if r[1] == "reject"]
    formal = _formal_rows(box)
    assert len(oks) == 1, (
        f"双席位抢同一廊道占用后双双留下正式行：{box} 成功 {len(oks)} 席 → "
        f"正式收货 {len(formal)} 行；结果={results}"
    )
    assert len(formal) == 1, f"占用边须唯一，实际 {len(formal)} 行：{formal}"
    assert len(rejects) == 1 and "占用" in rejects[0][2], (
        f"落选席须拿到占用拒因：{results}"
    )

    # 交班贯验读占用：正式边与影收影子拆两套，不得合成一行
    edges = survey_svc.occupancy_edges(box)
    assert edges["edge_count"] == 1, f"占用边须唯一：{edges}"
    assert [r["lot_no"] for r in edges["formal"]] == [oks[0][2]]
    assert any(r["lot_no"] == "LOT-昆苗07-影" for r in edges["shadow"]), (
        f"影收影子须另册在列，不得并入正式边：{edges}"
    )

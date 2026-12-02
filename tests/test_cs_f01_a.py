# -*- coding: utf-8 -*-
"""失败测甲：停用廊道仍被写出正式收货，且正式行数变多（intake_svc 假绿）。

现场四步：廊道停用 → 提交一次正式收货 → 到件侧读拒因 → 占用边不得有新行。
验收：正式收货行不增加、拒因写在到件详情、名册停用属实、占用边保持原数。
"""
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from db import connect, count_table
from services import intake_svc, lane_svc
from services import linkage


def _formal_rows(box_code: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM intake_lot WHERE box_code=? AND status='正式收货' ORDER BY id",
            (box_code,),
        ).fetchall()
    return [dict(r) for r in rows]


def test_cs_f01_a(停廊偷写入库):
    ctx = 停廊偷写入库
    box = ctx["box_code"]
    lane = ctx["lane_code"]

    # 名册停用属实：名册读口必须如实报停用
    roster = {r["lane_code"]: r for r in lane_svc.list_items()}
    assert roster[lane]["status"] == "停用", f"名册未如实登记停用：{roster[lane]}"

    before_formal = _formal_rows(box)
    before_total = count_table("intake_lot")
    assert before_formal == [], "开测前昆苗箱07不得已有正式收货行"

    # 提交一次正式收货：未启廊道必须拒回
    raised = None
    try:
        intake_svc.create_item(
            {
                "lot_no": "LOT-昆苗07-甲",
                "box_code": box,
                "lane_code": lane,
                "product_sku": "SKU-昆苗",
                "qty": 12,
                "status": "正式收货",
            },
            "席位甲",
        )
    except ValueError as e:
        raised = e
    assert raised is not None, (
        f"停廊偷写入库：{box} 在未启用廊道 {lane} 上被写成正式收货行，收货口未拒回"
    )
    assert "廊道未启用" in str(raised), f"拒因未点明廊道未启用：{raised}"

    # 到件详情读拒因：联检读口须给出中文拒因
    reasons = linkage.explain_blockers(box, lane)
    assert any("廊道未启用" in r for r in reasons), f"到件详情读不到拒因：{reasons}"

    # 正式收货行不增加、占用边保持原数
    after_formal = _formal_rows(box)
    assert len(after_formal) == len(before_formal), (
        f"停用廊道仍写出正式收货：{box} 正式行 {len(before_formal)}→{len(after_formal)}"
    )
    assert count_table("intake_lot") == before_total, (
        f"占用边出现新行：intake_lot {before_total}→{count_table('intake_lot')}"
    )

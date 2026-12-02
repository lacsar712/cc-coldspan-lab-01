# -*- coding: utf-8 -*-
"""共享夹具：停廊偷写入库现场。"""
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import pytest

from db import ensure_db
from seed import seed_data
from services import intake_svc, lane_svc

BOX_昆苗箱07 = "BOX-昆苗箱07"
LANE_停廊 = "L-昆苗07"


@pytest.fixture
def 停廊偷写入库(tmp_path, monkeypatch):
    """昆苗箱07 停在未启用廊道 L-昆苗07，影收影子已入册。

    现场：廊道停用属实，但收货口仍可能把该箱写成正式行。
    返回现场上下文字典，供三份失败测共用。
    """
    monkeypatch.setenv("COLDSPAN_DATA", str(tmp_path))
    ensure_db()
    seed_data()
    lane = lane_svc.create_item(
        {
            "lane_code": LANE_停廊,
            "zone_name": "昆苗停用廊",
            "temp_set_c": -18.0,
            "status": "停用",
            "note": "昆苗箱07停靠未启用廊道",
        },
        "夹具",
    )
    shadow = intake_svc.create_item(
        {
            "lot_no": "LOT-昆苗07-影",
            "box_code": BOX_昆苗箱07,
            "lane_code": LANE_停廊,
            "product_sku": "SKU-昆苗",
            "qty": 12,
            "status": "影收",
        },
        "夹具",
    )
    return {
        "box_code": BOX_昆苗箱07,
        "lane_code": LANE_停廊,
        "lane": lane,
        "shadow": shadow,
    }

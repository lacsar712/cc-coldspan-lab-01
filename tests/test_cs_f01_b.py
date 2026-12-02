# -*- coding: utf-8 -*-
"""失败测乙：廊道启用灯把停用涂成可收（lane_svc 假绿）。

名册页对昆苗箱07的停用灯：停用廊道必须如实报「禁收」，
启用廊道对照报「可收」，禁止把停用涂成可收。
"""
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from services import lane_svc


def test_cs_f01_b(停廊偷写入库):
    ctx = 停廊偷写入库
    lane = ctx["lane_code"]
    box = ctx["box_code"]

    light = lane_svc.enable_light(lane)
    assert light["status"] == "停用", f"名册停用不属实：{light}"
    assert light["receivable"] is False, (
        f"启用灯把停用涂成可收：{box} 所在廊道 {lane} 报 {light}"
    )
    assert light["light"] == "禁收", f"停用廊道灯色须为禁收：{light}"

    # 对照：启用廊道才可收
    on = lane_svc.enable_light("L-A2")
    assert on["status"] == "启用"
    assert on["receivable"] is True
    assert on["light"] == "可收"

    # 名册里不存在的廊道同样不得报可收
    missing = lane_svc.enable_light("L-不存在")
    assert missing["receivable"] is False

"""冻结中标物18 主路径：两听法对称，一次只听一种。

听允许：回执成功、坏块列表必含物18、盘面物18已坏、映射按既有标坏口径
        （标坏本身不迁映射）、冻结标记保持是、不得顺带解冻。
听拒绝：回执 409 失败、坏块列表不得新增物18、映射与盘面保持标前、
        冻结标记仍是。
"""
from __future__ import annotations

import pytest

from conftest import (
    LBA_TARGET,
    TARGET,
    assert_conflict,
    bad_phys,
    face_cell,
    freeze,
    ledger,
    map_row,
    mark_bad,
    mark_events,
    set_policy,
    trail_kinds,
    write,
)


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_冻结中标物18_主路径(client, policy):
    set_policy(client, policy)

    # 页序①：介质确认冻结为是（缺冻结先红）
    freeze(client, True)
    before = ledger(client)
    assert before["media"]["frozen"] == "是"

    # 冻标册18 三格之①：冻结前文案拓印
    assert face_cell(before, TARGET)["kind"] == "在用"
    assert TARGET not in bad_phys(before)
    pre_map = map_row(before, LBA_TARGET)
    assert pre_map["phys_no"] == TARGET and pre_map["generation"] == 1
    assert mark_events(before) == []

    # 页序②：坏块标记（与冻结确认同卡，不切副卡）
    r = mark_bad(client, TARGET)

    # 冻标册18 三格之②：标记回执，按所听收口
    after = ledger(client)
    if policy == "允许":
        assert r.status_code == 200, r.text
        assert r.json()["kind"] == "已坏"
    else:
        assert_conflict(r, "冻结中，拒绝标坏")

    # 冻标册18 三格之③：坏块列表有无物18，必须与听法同侧
    if policy == "允许":
        assert TARGET in bad_phys(after)
    else:
        assert TARGET not in bad_phys(after)

    # 红线：冻结标记必须仍为是，任何听法都不得顺带解冻
    assert after["media"]["frozen"] == "是"

    # 盘面物18 与列表同口径
    cell = face_cell(after, TARGET)
    if policy == "允许":
        assert cell["kind"] == "已坏"
    else:
        assert cell["kind"] == "在用"

    # 映射：允许臂按既有标坏口径（标坏不迁映射，物18仍是映射目标）；
    # 拒绝臂物理号与代次保持标前
    post_map = map_row(after, LBA_TARGET)
    if policy == "允许":
        assert post_map["phys_no"] == TARGET
        assert post_map["generation"] == 1
    else:
        assert post_map["phys_no"] == pre_map["phys_no"]
        assert post_map["generation"] == pre_map["generation"]

    # 迁迹标坏事件必须与坏块列表同侧：有列表有事件，无列表无事件
    if policy == "允许":
        assert len(mark_events(after)) == 1
        assert mark_events(after)[0]["from_phys"] == TARGET
    else:
        assert "标坏" not in trail_kinds(after)

    # 纸面最后核对：冻结标记与坏块列表有无物18 不得各说各的
    assert after["media"]["frozen"] == "是"
    assert (TARGET in bad_phys(after)) == (policy == "允许")


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_缺冻结先红_未冻不得冒充冻结臂(client, policy):
    set_policy(client, policy)
    book = ledger(client)
    # 前置必须先红：当前未冻结
    assert book["media"]["frozen"] == "否"
    # 未冻结时两听法都应能正常标上（证明分叉只在冻结中）
    r = mark_bad(client, TARGET)
    assert r.status_code == 200, r.text
    after = ledger(client)
    assert TARGET in bad_phys(after)
    assert face_cell(after, TARGET)["kind"] == "已坏"

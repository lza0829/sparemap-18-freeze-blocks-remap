"""半截水位：冻标半18同回；副卡冻结不被主卡标坏带动；仍冻试写拒迁。"""
from __future__ import annotations

import pytest

from conftest import (
    HALF,
    LBA_TARGET,
    MAIN,
    SIDE,
    TARGET,
    assert_conflict,
    bad_phys,
    current,
    face_cell,
    freeze,
    ledger,
    map_row,
    mark_bad,
    set_policy,
    side_book,
    switch,
    write,
)


def test_半截水位_冻结中同回_无落库(client):
    set_policy(client, "允许")
    freeze(client, True)
    before = ledger(client)
    pre_map = map_row(before, HALF)

    # 冻结中打到半截水位，必须先于任何落库被拒
    r = write(client, HALF, payload="半截字节", cut=True)
    assert_conflict(r, "半截拒写")

    after = ledger(client)
    # 同回：映射、盘面、在途、坏块列表、冻结标记全部保持标前
    assert map_row(after, HALF) == pre_map
    assert face_cell(after, HALF)["kind"] == "在用"
    assert after["inflight"] == []
    assert TARGET not in bad_phys(after) and HALF not in bad_phys(after)
    assert after["media"]["frozen"] == "是"
    assert all(e["kind"] != "半截" for e in after["trail"])


def test_副卡冻结旁读差记零_不被主卡标坏带动(client):
    # 主卡冻结，副卡也冻结，主卡走允许臂标物18
    set_policy(client, "允许")
    freeze(client, True)
    switch(client, SIDE)
    freeze(client, True)
    side_before = ledger(client)
    switch(client, MAIN)
    assert current(client)["name"] == MAIN

    r = mark_bad(client, TARGET)
    assert r.status_code == 200, r.text

    # 副卡旁读：冻结标记仍在，且与标前差记〇
    side_after = side_book(client)
    assert side_after["media"]["name"] == SIDE
    assert side_after["media"]["frozen"] == "是"
    assert side_after["bad"] == side_before["bad"]
    assert side_after["map"] == side_before["map"]
    assert side_after["face"] == side_before["face"]
    assert side_after["trail"] == side_before["trail"]
    # 旁读结束后主卡仍是当前卡
    assert current(client)["name"] == MAIN


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_仍冻18乙_未解冻对已坏逻辑号试写必须失败(client, policy):
    set_policy(client, policy)
    freeze(client, True)
    if policy == "允许":
        # 允许臂：物18 在冻结中被标成已坏
        r = mark_bad(client, TARGET)
        assert r.status_code == 200, r.text
    else:
        # 拒绝臂：先解冻标坏再重新冻结，保持“仍冻”且物18已坏
        freeze(client, False)
        r = mark_bad(client, TARGET)
        assert r.status_code == 200, r.text
        freeze(client, True)

    book = ledger(client)
    assert book["media"]["frozen"] == "是"
    assert face_cell(book, TARGET)["kind"] == "已坏"

    # 仍冻时对已坏逻辑号试写：必须按冻结拒绝迁写
    wr = write(client, LBA_TARGET, payload="撞坏试写")
    assert_conflict(wr, "冻结，拒迁")

    after = ledger(client)
    # 映射未迁、仍指物18，代次不增，冻结旁证仍在
    m = map_row(after, LBA_TARGET)
    assert m["phys_no"] == TARGET
    assert m["generation"] == 1
    assert after["media"]["frozen"] == "是"
    # 没有产生任何新的迁写/半截事件（仅允许标坏与种子迁写留痕）
    assert all(e["kind"] in ("标坏", "迁写") for e in after["trail"])
    assert all(e["detail"] != "半截" for e in after["trail"])

"""连续两次冻结中标坏第二轮不得翻听；进程重开后册子与口径仍按所听。"""
from __future__ import annotations

import pytest

from conftest import (
    LBA_TARGET,
    TARGET,
    assert_conflict,
    bad_phys,
    connect,
    face_cell,
    freeze,
    get_policy,
    ledger,
    map_row,
    mark_bad,
    mark_events,
    reopen_client,
    set_policy,
)


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_连续两次冻结中标坏_第二轮不得翻听(client, policy):
    set_policy(client, policy)
    freeze(client, True)

    r1 = mark_bad(client, TARGET)
    r2 = mark_bad(client, TARGET)
    book = ledger(client)

    if policy == "允许":
        # 第一轮标上；第二轮不得翻成拒绝，也不得重复产生事件
        assert r1.status_code == 200
        assert r2.status_code == 409 and "已经是坏块" in r2.json()["detail"]
        assert TARGET in bad_phys(book)
        assert len(mark_events(book)) == 1
        assert book["media"]["frozen"] == "是"
    else:
        # 两轮都必须是冻结拒绝，口径不翻
        assert_conflict(r1, "冻结中，拒绝标坏")
        assert_conflict(r2, "冻结中，拒绝标坏")
        assert TARGET not in bad_phys(book)
        assert mark_events(book) == []
        assert book["media"]["frozen"] == "是"


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_进程重开_冻标册与冻结标记仍按所听(client, policy):
    set_policy(client, policy)
    freeze(client, True)
    r = mark_bad(client, TARGET)
    if policy == "允许":
        assert r.status_code == 200
    else:
        assert_conflict(r, "冻结中，拒绝标坏")

    # 模拟进程重开：新 TestClient 复用同一磁盘库
    c2 = reopen_client()
    assert get_policy(c2) == policy
    book = ledger(c2)
    assert book["media"]["frozen"] == "是"
    assert (TARGET in bad_phys(book)) == (policy == "允许")
    assert face_cell(book, TARGET)["kind"] == ("已坏" if policy == "允许" else "在用")

    # 直接读库做独立旁证
    with connect() as conn:
        frozen = conn.execute("SELECT frozen FROM media WHERE name='主存卡'").fetchone()["frozen"]
        kinds = [
            dict(r)["kind"]
            for r in conn.execute(
                "SELECT kind FROM blocks WHERE media_id=(SELECT id FROM media WHERE name='主存卡') AND phys_no=?",
                (TARGET,),
            ).fetchall()
        ]
        saved_policy = conn.execute("SELECT freeze_mark FROM block_rules ORDER BY id LIMIT 1").fetchone()[
            "freeze_mark"
        ]
    assert frozen == "是"
    expected_kind = "已坏" if policy == "允许" else "在用"
    assert kinds == [expected_kind]
    assert saved_policy == policy


def test_允许臂_映射若离开物18_盘面物18仍须为已坏_两边同屏(client):
    set_policy(client, "允许")
    freeze(client, True)
    r = mark_bad(client, TARGET)
    assert r.status_code == 200

    # 解冻后下一次写入才迁映射（证明分叉只在冻结中，标坏当下不迁）
    freeze(client, False)
    wr = client.post("/api/读写/写入", json={"lba": LBA_TARGET, "payload": "解冻后迁"})
    assert wr.status_code == 200, wr.text
    book = ledger(client)

    m = map_row(book, LBA_TARGET)
    # 映射已离开物18，指向备用块
    assert m["phys_no"] != TARGET
    assert m["phys_no"] >= 20
    # 同屏：盘面物18 仍是已坏，坏块列表仍含物18
    assert face_cell(book, TARGET)["kind"] == "已坏"
    assert TARGET in bad_phys(book)

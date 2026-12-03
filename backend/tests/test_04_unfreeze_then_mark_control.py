"""另袋对照（最后跑）：先解冻再标，解冻后标18甲应能标上。

用以证明分叉只在冻结中——同一标的、同一系统，未冻结时两种听法都不拦截。
"""
from __future__ import annotations

import pytest

from conftest import (
    TARGET,
    bad_phys,
    face_cell,
    freeze,
    ledger,
    mark_bad,
    mark_events,
    set_policy,
)


@pytest.mark.parametrize("policy", ["允许", "拒绝"])
def test_解冻后标18甲_必须能标上(client, policy):
    set_policy(client, policy)
    # 先冻结确认状态，再解冻，中途不插其他动作
    freeze(client, True)
    assert ledger(client)["media"]["frozen"] == "是"
    freeze(client, False)
    book0 = ledger(client)
    assert book0["media"]["frozen"] == "否"
    assert TARGET not in bad_phys(book0)

    r = mark_bad(client, TARGET)
    assert r.status_code == 200, r.text

    after = ledger(client)
    assert TARGET in bad_phys(after)
    assert face_cell(after, TARGET)["kind"] == "已坏"
    assert len(mark_events(after)) == 1
    # 解冻后冻结标记保持否，没有被重新带上
    assert after["media"]["frozen"] == "否"

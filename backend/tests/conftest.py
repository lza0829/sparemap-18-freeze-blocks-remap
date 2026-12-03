"""冻标册18 测试基座。

每个用例使用独立临时库，保证“另袋”隔离；ledger() 一次性把
介质、坏块、盘面、映射、读写试写、迁迹同屏抄进同一本册子。
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# 必须在 import app.* 之前指定独立库路径
_DB_FD, _DB_PATH = tempfile.mkstemp(prefix="sparemap-test-", suffix=".db")
os.close(_DB_FD)
os.unlink(_DB_PATH)
os.environ["SPAREMAP_DB"] = _DB_PATH

from app.config import DB_PATH  # noqa: E402
from app.db import connect  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_if_empty  # noqa: E402

MAIN = "主存卡"
SIDE = "副卡"
TARGET = 18          # 物18：冻标册18 的标的
HALF = 17            # 物17：半截水位“冻标半18”的标的
LBA_TARGET = 18      # 物18 初始对齐逻18
SPARE_FIRST = 20     # 主存卡第一块备用块（20 数据块之后）


@pytest.fixture()
def client():
    """每个用例一个全新库：删库后重新播种，再起服（app 无 lifespan，免门户启停）。"""
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(DB_PATH) + suffix)
        if p.exists():
            p.unlink()
    seed_if_empty()
    yield TestClient(app)


# ---------- 基础动作 ----------

def set_policy(c: TestClient, policy: str) -> dict:
    r = c.post("/api/块规", json={"freeze_mark": policy})
    assert r.status_code == 200, r.text
    assert r.json()["freeze_mark"] == policy
    return r.json()


def get_policy(c: TestClient) -> str:
    return c.get("/api/块规").json()["freeze_mark"]


def freeze(c: TestClient, on: bool) -> None:
    r = c.post("/api/介质/冻结", json={"frozen": on})
    assert r.status_code == 200, r.text
    assert r.json()["frozen"] == ("是" if on else "否")


def current(c: TestClient) -> dict:
    return c.get("/api/介质/当前").json()


def switch(c: TestClient, name: str) -> int:
    media_id = next(m["id"] for m in c.get("/api/介质").json() if m["name"] == name)
    r = c.post("/api/介质/切换", json={"media_id": media_id})
    assert r.status_code == 200, r.text
    return media_id


def mark_bad(c: TestClient, phys_no: int):
    return c.post("/api/坏块/标记", json={"phys_no": phys_no})


def write(c: TestClient, lba: int, payload: str = "试写字节", cut: bool = False):
    path = "/api/读写/半截" if cut else "/api/读写/写入"
    return c.post(path, json={"lba": lba, "payload": payload})


def assert_conflict(r, needle: str) -> str:
    assert r.status_code == 409, f"期望 409，实得 {r.status_code}: {r.text}"
    detail = r.json()["detail"]
    assert needle in detail
    return detail


# ---------- 同屏册子 ----------

def ledger(c: TestClient) -> dict:
    """介质、坏块、盘面、映射、读写试写、迁迹同屏快照。"""
    media_id = current(c)["id"]
    with connect() as conn:
        io_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT op, lba, phys_no, payload, result FROM io_log "
                "WHERE media_id=? ORDER BY id",
                (media_id,),
            ).fetchall()
        ]
    return {
        "media": current(c),
        "rules": c.get("/api/块规").json(),
        "bad": c.get("/api/坏块").json(),
        "face": c.get("/api/盘面").json(),
        "map": c.get("/api/映射").json(),
        "inflight": c.get("/api/在途").json(),
        "io": io_rows,
        "trail": c.get("/api/迁迹").json(),
    }


def face_cell(book: dict, phys_no: int) -> dict:
    return next(cell for cell in book["face"] if cell["phys_no"] == phys_no)


def map_row(book: dict, lba: int) -> dict:
    return next(row for row in book["map"] if row["lba"] == lba)


def bad_phys(book: dict) -> list[int]:
    return [b["phys_no"] for b in book["bad"]]


def trail_kinds(book: dict) -> list[str]:
    return [e["kind"] for e in book["trail"]]


def mark_events(book: dict) -> list[dict]:
    return [e for e in book["trail"] if e["kind"] == "标坏"]


def side_book(c: TestClient) -> dict:
    """副卡旁读：切到副卡抄全册，再切回主卡，主卡当前不变。"""
    switch(c, SIDE)
    book = ledger(c)
    switch(c, MAIN)
    return book


def reopen_client() -> TestClient:
    """模拟进程重开：丢弃现有 app，用同库路径重新启动。"""
    return TestClient(app)

from __future__ import annotations
from pydantic import BaseModel, field_validator
from fastapi import APIRouter, HTTPException
from app.db import db
from app.services.common import row_dict

router = APIRouter()

FREEZE_MARK_POLICIES = ("允许", "拒绝")


class RulesIn(BaseModel):
    pick: str | None = None
    exhausted: str | None = None
    soft_limit: int | None = None
    scrub: str | None = None
    wear_limit: int | None = None
    freeze_mark: str | None = None

    @field_validator("freeze_mark")
    @classmethod
    def _check_freeze_mark(cls, v: str | None) -> str | None:
        if v is not None and v not in FREEZE_MARK_POLICIES:
            raise ValueError("freeze_mark 只能是 允许 或 拒绝")
        return v


@router.get("/块规")
def rules():
    with db() as conn:
        row = conn.execute("SELECT * FROM block_rules ORDER BY id LIMIT 1").fetchone()
        return row_dict(row) or {}


@router.post("/块规")
def patch_rules(body: RulesIn):
    with db() as conn:
        row = conn.execute("SELECT * FROM block_rules ORDER BY id LIMIT 1").fetchone()
        if row is None:
            raise HTTPException(404, "块规不在")
        pick = body.pick if body.pick is not None else row["pick"]
        exhausted = body.exhausted if body.exhausted is not None else row["exhausted"]
        soft_limit = body.soft_limit if body.soft_limit is not None else row["soft_limit"]
        scrub = body.scrub if body.scrub is not None else row["scrub"]
        wear_limit = body.wear_limit if body.wear_limit is not None else row["wear_limit"]
        freeze_mark = body.freeze_mark if body.freeze_mark is not None else row["freeze_mark"]
        if freeze_mark not in FREEZE_MARK_POLICIES:
            raise HTTPException(400, "freeze_mark 只能是 允许 或 拒绝")
        conn.execute(
            "UPDATE block_rules SET pick=?, exhausted=?, soft_limit=?, scrub=?, wear_limit=?, freeze_mark=? WHERE id=?",
            (pick, exhausted, soft_limit, scrub, wear_limit, freeze_mark, row["id"]),
        )
        return row_dict(conn.execute("SELECT * FROM block_rules WHERE id=?", (row["id"],)).fetchone())

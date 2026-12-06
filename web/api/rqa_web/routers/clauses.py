"""Clause reads (11-web.md 3 · 9 #2 · #3 · 10, 05-contracts.md 9.1 · 9.2, D-063 · D-095): user+.

- `GET /api/clauses?ver=`: the `clause{}` object of get_clause (phase 1, unchanged).
- `GET /api/clauses?key=&as_of=` (Q15): the whole get_clause output for the version of
  `clause_key` valid at `as_of` (default today) + `versions` (`rqa_web.services.documents`).
  `ver` wins when both are given; neither -> 400 INVALID `ver` (the phase-1 answer).
- `GET /api/clauses/diff?key=&from=&to=` (Q15): word diff of two versions + the change row.

Starlette decodes the query string once. Bad values -> 400 INVALID with the field name; unknown
IDs -> 404 NOT_FOUND.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.services.aurora import clause_by_ver
from rqa_web.services.documents import clause_at, clause_diff

router = APIRouter()


@router.get("/clauses")
async def clause(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    ver: str | None = None,
    key: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    deps = request.app.state.deps
    if key and not ver:
        return await run_in_threadpool(lambda: clause_at(deps.sql(), key, as_of))
    return await run_in_threadpool(lambda: clause_by_ver(deps.sql(), ver or ""))


@router.get("/clauses/diff")
async def diff(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    key: str | None = None,
    from_ver: Annotated[str | None, Query(alias="from")] = None,
    to_ver: Annotated[str | None, Query(alias="to")] = None,
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: clause_diff(deps.sql(), key, from_ver, to_ver))

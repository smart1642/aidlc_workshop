"""`GET /api/clauses?ver=` (11-web.md 3, 05-contracts.md 9.1, D-063 · D-095): user+.

Only `?ver=` in phase 1 (`?key=&as_of=` is Q15). Starlette decodes the query string once. Bad
`ver` -> 400 INVALID `ver`; unknown ID -> 404 NOT_FOUND.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.services.aurora import clause_by_ver

router = APIRouter()


@router.get("/clauses")
async def clause(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    ver: str | None = None,
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: clause_by_ver(deps.sql(), ver or ""))

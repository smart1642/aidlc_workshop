"""`GET /api/revisions?limit=&cursor=` (11-web.md 9 #5 · 10, 05-contracts.md 9.2, WB-15): user+."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.paging import Page
from rqa_web.services.revisions import revisions

router = APIRouter()


@router.get("/revisions")
async def revision_status(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    page = Page.of(limit, cursor)
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: revisions(deps.registry(), page))

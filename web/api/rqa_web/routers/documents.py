"""`GET /api/documents?agency=&limit=&cursor=` (11-web.md 9 #2 · 10, 05-contracts.md 9.2): user+.

Documents with their versions (`rqa_web.services.documents`), list rules of `rqa_web.paging`.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.paging import Page
from rqa_web.services.documents import documents

router = APIRouter()


@router.get("/documents")
async def document_list(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    agency: str | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    page = Page.of(limit, cursor)
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: documents(deps.sql(), agency, page))

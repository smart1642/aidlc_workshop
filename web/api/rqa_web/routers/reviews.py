"""Review queue (11-web.md 9 #4 · 10, 05-contracts.md 9.2, WB-12): reviewer+.

- `GET /api/reviews?kind=&state=&limit=&cursor=`: items newest first (`state` default `open`).
- `POST /api/reviews/{item_id}/decision`: `{"decision", "memo"?, "pr_url"?}` -> one
  `review.decision` row (INSERT only). Nothing else is written (D-078).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.paging import Page
from rqa_web.services.reviews import DecisionBody, decide, list_items

router = APIRouter()


@router.get("/reviews")
async def review_list(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("reviewer"))],
    kind: str | None = None,
    state: str | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    page = Page.of(limit, cursor)
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: list_items(deps.sql(), kind, state, page))


@router.post("/reviews/{item_id}/decision")
async def review_decision(
    request: Request,
    item_id: str,
    body: DecisionBody,
    principal: Annotated[Principal, Depends(require_role("reviewer"))],
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: decide(deps.sql(), item_id, body, principal.sub))

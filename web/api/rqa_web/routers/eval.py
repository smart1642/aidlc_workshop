"""Evaluation dashboard (11-web.md 9 #6 · 10, 05-contracts.md 9.2, WB-13): user+ (read only).

- `GET /api/eval/runs?kind=&limit=&cursor=`
- `GET /api/eval/runs/{run_id}?failed=&limit=&cursor=`
- `GET /api/eval/compare?a=&b=`
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.paging import Page
from rqa_web.services.eval_repo import compare, run_detail, runs

router = APIRouter()


@router.get("/eval/runs")
async def eval_runs(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    kind: str | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    page = Page.of(limit, cursor)
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: runs(deps.sql(), kind, page))


@router.get("/eval/runs/{run_id}")
async def eval_run(
    request: Request,
    run_id: str,
    principal: Annotated[Principal, Depends(require_role("user"))],
    failed: bool = False,
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    page = Page.of(limit, cursor)
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: run_detail(deps.sql(), run_id, failed, page))


@router.get("/eval/compare")
async def eval_compare(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    a: str | None = None,
    b: str | None = None,
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: compare(deps.sql(), a, b))

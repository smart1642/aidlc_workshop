"""Admin screen (11-web.md 9 #7 · 10, 05-contracts.md 9.2, WB-14): admin, view only.

- `GET /api/admin/models` · `GET /api/admin/models/{node}` (no PUT: R14, D-066)
- `GET /api/admin/sources` (admin only; the date-rules view is reviewer+, Q19, D-102)
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from rqa_web.auth import Principal, require_role
from rqa_web.services.admin import models_view, sources_view

router = APIRouter()


@router.get("/admin/models")
async def admin_models(
    request: Request, principal: Annotated[Principal, Depends(require_role("admin"))]
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: models_view(deps.models()))


@router.get("/admin/models/{node}")
async def admin_model(
    request: Request, node: str, principal: Annotated[Principal, Depends(require_role("admin"))]
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: models_view(deps.models(), node))


@router.get("/admin/sources")
async def admin_sources(
    request: Request, principal: Annotated[Principal, Depends(require_role("admin"))]
) -> dict[str, Any]:
    deps = request.app.state.deps
    return await run_in_threadpool(lambda: sources_view(deps.registry()))

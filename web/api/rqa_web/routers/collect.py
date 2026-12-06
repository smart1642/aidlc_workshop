"""`GET /api/collect/results.csv?run_id=` (11-web.md 2.4 · 3, 05-contracts.md 4 · 9.1): user+.

The latest collect run by default. No run -> 204; a run without rows -> header only. Headers
`Content-Disposition` (`collect_results_{run_id}.csv`), `X-Run-Id`, `X-Row-Count`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from rqa_common import ids
from rqa_web.auth import Principal, require_role
from rqa_web.errors import invalid
from rqa_web.services.registry import result_csv

router = APIRouter()
CSV_TYPE = "text/csv; charset=utf-8"


@router.get("/collect/results.csv")
async def results_csv(
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
    run_id: str | None = None,
) -> Response:
    if run_id is not None and not ids.is_valid("run_id", run_id):
        raise invalid("run_id")
    deps = request.app.state.deps
    out = await run_in_threadpool(lambda: result_csv(deps.registry(), run_id or None))
    if out is None:
        return Response(status_code=204)
    return Response(
        content=out.body,
        media_type=CSV_TYPE,
        headers={
            "Content-Disposition": 'attachment; filename="collect_results_' + out.run_id + '.csv"',
            "X-Run-Id": out.run_id,
            "X-Row-Count": str(out.rows),
        },
    )

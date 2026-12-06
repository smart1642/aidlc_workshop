"""`GET /api/auth/me` (11-web.md 3 · 2.6) and the local-only `GET /api/dev/token` (5, D-096).

`/api/dev/token` is registered only when `RQA_AUTH_MODE=fake` (and so `RQA_ENV=local`); it is
outside the contract and the OpenAPI document.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from rqa_web.auth import FAKE_TOKEN_TTL_S, ROLES, Principal, current_principal
from rqa_web.errors import invalid
from rqa_web.schemas import DevToken, Me

router = APIRouter()
dev_router = APIRouter()
SUB_MAX = 128


@router.get("/auth/me", response_model=Me, response_model_exclude_none=False)
def me(request: Request, principal: Annotated[Principal, Depends(current_principal)]) -> Me:
    return Me(
        sub=principal.sub,
        username=principal.username,
        groups=list(principal.groups),
        rqa_role=principal.role,
        collected_at=request.app.state.deps.collected.get(),
    )


@dev_router.get("/dev/token", response_model=DevToken, include_in_schema=False)
def dev_token(
    request: Request,
    sub: Annotated[str, Query(min_length=1, max_length=SUB_MAX)] = "local-user",
    groups: Annotated[str, Query(max_length=200)] = "user",
) -> DevToken:
    keys = request.app.state.deps.fake_keys
    if keys is None:  # pragma: no cover - the router is not mounted then
        raise invalid("mode")
    chosen = [g.strip() for g in groups.split(",") if g.strip()]
    if any(g not in ROLES for g in chosen):
        raise invalid("groups")
    return DevToken(access_token=keys.issue(sub, chosen), expires_in=FAKE_TOKEN_TTL_S)

"""FastAPI app of `rqa-web-api` (11-web.md 1 · 3 · 7): every route under `/api`, docs at
`/api/docs` and `/api/openapi.json`. Run locally:

    RQA_ENV=local RQA_AUTH_MODE=fake RQA_RUNTIME_PROFILE=fake \\
      uv run uvicorn rqa_web.main:app --port 8080

In the container, Lambda Web Adapter forwards the Function URL stream to uvicorn on port 8080
(web/api/Dockerfile). `RQA_AUTH_MODE=fake` outside `RQA_ENV=local` stops the app here.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from fastapi import APIRouter, FastAPI

from rqa_web import VERSION
from rqa_web.deps import WebDeps, build_deps
from rqa_web.errors import install_handlers
from rqa_web.routers import admin, auth, chat, clauses, collect, documents, reviews, revisions
from rqa_web.routers import eval as eval_router
from rqa_web.schemas import Health

API_PREFIX = "/api"


def create_app(environ: Mapping[str, str] | None = None, deps: WebDeps | None = None) -> FastAPI:
    env = os.environ if environ is None else environ
    web = deps or build_deps(env)
    app = FastAPI(
        title="rqa web API",
        version=VERSION,
        docs_url=API_PREFIX + "/docs",
        openapi_url=API_PREFIX + "/openapi.json",
        redoc_url=None,
    )
    app.state.deps = web
    install_handlers(app)
    api = APIRouter(prefix=API_PREFIX)

    @api.get("/health", response_model=Health)
    def health() -> Health:
        """Deploy check: no database, no AWS call."""
        return Health(ok=True, version=web.git_sha)

    api.include_router(auth.router)
    api.include_router(chat.router)
    api.include_router(clauses.router)
    api.include_router(collect.router)
    api.include_router(documents.router)
    api.include_router(reviews.router)
    api.include_router(eval_router.router)
    api.include_router(revisions.router)
    api.include_router(admin.router)
    if web.fake_keys is not None:
        api.include_router(auth.dev_router)
    app.include_router(api)
    return app


def __getattr__(name: str) -> FastAPI:
    """`rqa_web.main:app` for uvicorn, built on first access (tests call create_app instead)."""
    if name == "app":
        built = create_app()
        globals()["app"] = built
        return built
    raise AttributeError(name)

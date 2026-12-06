"""Web layer errors -> the 8 error codes (05-contracts.md 7.2 · 7.3, 11-web.md 4.3, D-054).

The one place the web API turns a situation into `{code, retryable?, detail?}`:

- HTTP errors: body `{"error": {"code", "message", "detail"?}}` (no `retryable`), status from
  the 7.2 table except "no login" = 401. `message` is a short sentence for people; raw
  exceptions, tokens and URLs never go into a body (they go to the log only).
- SSE errors after the stream started: `event: error` with `{type, code, retryable, message,
  detail}` (`runtime_error_event` for Runtime failures, `internal_event` for our own).
- `BUDGET` is never made here (the Runtime sends `abort`); `stream_closed` is made by the SPA.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from rqa_common.enums import ErrorCode
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger

LOG = get_logger("web.api")

# HTTP status per code (05-contracts.md 7.2). "No login" is 401 (see `unauthorized`).
HTTP_STATUS: dict[ErrorCode, int] = {
    ErrorCode.INVALID: 400,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.UNAVAILABLE: 503,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.BUDGET: 200,
    ErrorCode.THROTTLED: 429,
    ErrorCode.QUOTA_EXCEEDED_DAILY: 429,
    ErrorCode.CONFIG_ERROR: 500,
}
MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INVALID: "요청 형식이 올바르지 않아요.",
    ErrorCode.NOT_FOUND: "찾을 수 없어요.",
    ErrorCode.UNAVAILABLE: "잠시 후 다시 시도해 주세요.",
    ErrorCode.FORBIDDEN: "권한이 없어요.",
    ErrorCode.BUDGET: "시간·예산 한도에 닿았어요.",
    ErrorCode.THROTTLED: "요청이 많아요. 잠시 후 다시 시도해 주세요.",
    ErrorCode.QUOTA_EXCEEDED_DAILY: "오늘 요청 한도를 넘었어요.",
    ErrorCode.CONFIG_ERROR: "서버 설정을 확인해야 해요.",
}
UNAUTHORIZED_MESSAGE = "로그인이 필요해요."

# detail values of 05-contracts.md 7.3 (strings, not an enum).
DETAIL_UNAUTHORIZED = "unauthorized"
DETAIL_ROLE = "role"
DETAIL_INTERNAL = "internal"
DETAIL_RUNTIME_UNAVAILABLE = "runtime_unavailable"
DETAIL_RUNTIME_REJECTED = "runtime_rejected"
DETAIL_RUNTIME_INVALID = "runtime_invalid"
DETAIL_RUNTIME_THROTTLED = "runtime_throttled"


class WebError(Exception):
    """One HTTP error of the web API (raised before a stream starts)."""

    def __init__(
        self,
        code: ErrorCode,
        detail: str | None = None,
        *,
        status: int | None = None,
        message: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code.value + (": " + detail if detail else ""))
        self.code = code
        self.detail = detail
        self.status = status if status is not None else HTTP_STATUS[code]
        self.message = message or MESSAGES[code]
        self.headers = dict(headers or {})

    def body(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code.value, "message": self.message}
        if self.detail:
            error["detail"] = self.detail
        return {"error": error}

    def response(self) -> JSONResponse:
        return JSONResponse(self.body(), status_code=self.status, headers=self.headers)


def unauthorized() -> WebError:
    """No token, expired or failed verification: 401 FORBIDDEN `unauthorized`."""
    return WebError(
        ErrorCode.FORBIDDEN, DETAIL_UNAUTHORIZED, status=401, message=UNAUTHORIZED_MESSAGE
    )


def role_denied() -> WebError:
    return WebError(ErrorCode.FORBIDDEN, DETAIL_ROLE)


def invalid(field: str, headers: Mapping[str, str] | None = None) -> WebError:
    return WebError(ErrorCode.INVALID, field, headers=headers)


def from_rqa(e: RqaError, headers: Mapping[str, str] | None = None) -> WebError:
    """An `RqaError` from rqa_common / tools -> HTTP error. INVALID and CONFIG_ERROR keep the
    hint as `detail` (field / key name); others carry no detail."""
    detail = e.hint if e.code in (ErrorCode.INVALID, ErrorCode.CONFIG_ERROR) else None
    if e.code == ErrorCode.UNAVAILABLE:
        detail = DETAIL_INTERNAL
    return WebError(e.code, detail, headers=headers)


def sse_error(code: ErrorCode, retryable: bool, detail: str) -> dict[str, Any]:
    return {
        "type": "error",
        "code": code.value,
        "retryable": retryable,
        "message": MESSAGES[code],
        "detail": detail,
    }


def runtime_error_event(status: int | None) -> dict[str, Any]:
    """Runtime failure -> SSE `error` (7.3). `status` None = connection failure or timeout."""
    if status is None or status >= 500:
        return sse_error(ErrorCode.UNAVAILABLE, True, DETAIL_RUNTIME_UNAVAILABLE)
    if status in (401, 403):
        return sse_error(ErrorCode.FORBIDDEN, False, DETAIL_RUNTIME_REJECTED)
    if status == 429:
        return sse_error(ErrorCode.THROTTLED, True, DETAIL_RUNTIME_THROTTLED)
    return sse_error(ErrorCode.INVALID, False, DETAIL_RUNTIME_INVALID)


def internal_event() -> dict[str, Any]:
    """Any other FastAPI exception after the stream started."""
    return sse_error(ErrorCode.UNAVAILABLE, False, DETAIL_INTERNAL)


def _field(exc: RequestValidationError) -> str:
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
        if loc:
            return ".".join(loc)
    return "body"


def install_handlers(app: FastAPI) -> None:
    """Every error leaves the API in the `{"error": {...}}` shape with one of the 8 codes."""

    @app.exception_handler(WebError)
    async def _web(request: Request, exc: WebError) -> JSONResponse:
        return exc.response()

    @app.exception_handler(RqaError)
    async def _rqa(request: Request, exc: RqaError) -> JSONResponse:
        LOG.event("web.error", level="WARN", path=request.url.path, code=exc.code.value)
        return from_rqa(exc).response()

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return invalid(_field(exc)).response()

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return WebError(ErrorCode.NOT_FOUND).response()
        if exc.status_code == 405:
            return WebError(ErrorCode.INVALID, "method", status=405).response()
        return WebError(ErrorCode.UNAVAILABLE, DETAIL_INTERNAL, status=500).response()

    @app.exception_handler(Exception)
    async def _other(request: Request, exc: Exception) -> JSONResponse:
        LOG.event(
            "web.error",
            level="ERROR",
            path=request.url.path,
            error=type(exc).__name__,
        )
        return WebError(ErrorCode.UNAVAILABLE, DETAIL_INTERNAL, status=500).response()

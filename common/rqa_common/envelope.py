"""Response envelope shared by tools, Glue internal functions and handlers (05-contracts.md 7.1).

Shape: {schema_version, status, request_id, result, error{code, message, retryable, hint?}}.
Zero rows are not an error: ok(result) with result.not_confirmed = true.
"""

from __future__ import annotations

import functools
import uuid
from typing import Any, Callable, Optional, Union

from rqa_common.enums import EnvelopeStatus, ErrorCode
from rqa_common.errors import RETRYABLE, RqaError
from rqa_common.logging import get_logger, log_context

SCHEMA_VERSION = "1.0"
# Message used when an unexpected exception is turned into UNAVAILABLE. The real exception text
# stays in the log line only.
INTERNAL_MESSAGE = "internal error"
INTERNAL_HINT = "try again later"

Envelope = dict[str, Any]


def new_request_id() -> str:
    """A new request id (UUID4 hex). Tool envelopes get a new one per call (D-026)."""
    return uuid.uuid4().hex


def ok(result: Any, *, request_id: str) -> Envelope:
    return {
        "schema_version": SCHEMA_VERSION,
        "status": EnvelopeStatus.OK.value,
        "request_id": request_id,
        "result": result,
        "error": None,
    }


def err(
    code: Union[ErrorCode, str],
    message: str,
    *,
    request_id: str,
    retryable: Optional[bool] = None,
    hint: Optional[str] = None,
) -> Envelope:
    code_value = ErrorCode(code).value
    error: dict[str, Any] = {
        "code": code_value,
        "message": message,
        "retryable": RETRYABLE[code_value] if retryable is None else retryable,
    }
    if hint is not None:
        error["hint"] = hint
    return {
        "schema_version": SCHEMA_VERSION,
        "status": EnvelopeStatus.ERROR.value,
        "request_id": request_id,
        "result": None,
        "error": error,
    }


def wrap(fn: Callable[..., Any]) -> Callable[..., Envelope]:
    """Decorator: issue request_id -> run fn -> ok(); RqaError -> err(); other -> err(UNAVAILABLE).

    The request_id is bound to the log context while fn runs, so its log lines carry it next to
    the query_id / trace_id the caller bound (D-026).
    """
    log = get_logger(fn.__module__)

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Envelope:
        request_id = new_request_id()
        with log_context(request_id=request_id):
            try:
                result = fn(*args, **kwargs)
            except RqaError as e:
                log.event(
                    "error",
                    level="WARN",
                    error_code=e.code.value,
                    error=str(e),
                    function=fn.__qualname__,
                )
                return err(e.code, e.message, request_id=request_id, hint=e.hint)
            except Exception as e:
                log.event(
                    "error",
                    level="ERROR",
                    error_code=ErrorCode.UNAVAILABLE.value,
                    error_type=type(e).__name__,
                    error=str(e),
                    function=fn.__qualname__,
                )
                return err(
                    ErrorCode.UNAVAILABLE,
                    INTERNAL_MESSAGE,
                    request_id=request_id,
                    hint=INTERNAL_HINT,
                )
            return ok(result, request_id=request_id)

    return wrapper

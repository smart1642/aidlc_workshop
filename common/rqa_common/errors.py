"""Error hierarchy: one exception class per error code (05-contracts.md 7.2, received 02 4.2).

`from_boto` reads only `e.response["Error"]["Code"]` so botocore is not imported here.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Optional

from rqa_common.enums import ErrorCode

# retryable per code: the 05-contracts.md 7.2 table.
RETRYABLE: dict[str, bool] = {
    ErrorCode.INVALID.value: False,
    ErrorCode.NOT_FOUND.value: False,
    ErrorCode.UNAVAILABLE.value: True,
    ErrorCode.FORBIDDEN.value: False,
    ErrorCode.BUDGET.value: False,
    ErrorCode.THROTTLED.value: True,
    ErrorCode.QUOTA_EXCEEDED_DAILY.value: False,
    ErrorCode.CONFIG_ERROR.value: False,
}


class RqaError(Exception):
    """Base of all rqa errors. Subclasses fix `code`; `retryable` follows RETRYABLE."""

    code: ClassVar[ErrorCode] = ErrorCode.UNAVAILABLE

    def __init__(self, message: str, *, hint: Optional[str] = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint

    @property
    def retryable(self) -> bool:
        return RETRYABLE[self.code.value]


class InvalidError(RqaError):
    code = ErrorCode.INVALID


class NotFoundError(RqaError):
    code = ErrorCode.NOT_FOUND


class UnavailableError(RqaError):
    code = ErrorCode.UNAVAILABLE


class ForbiddenError(RqaError):
    code = ErrorCode.FORBIDDEN


class BudgetError(RqaError):
    code = ErrorCode.BUDGET


class ThrottledError(RqaError):
    code = ErrorCode.THROTTLED


class QuotaExceededDailyError(RqaError):
    code = ErrorCode.QUOTA_EXCEEDED_DAILY


class ConfigError(RqaError):
    code = ErrorCode.CONFIG_ERROR


ERROR_CLASSES: dict[ErrorCode, type[RqaError]] = {
    cls.code: cls
    for cls in (
        InvalidError,
        NotFoundError,
        UnavailableError,
        ForbiddenError,
        BudgetError,
        ThrottledError,
        QuotaExceededDailyError,
        ConfigError,
    )
}

# AWS error codes -> rqa error class. Anything else is UNAVAILABLE (safe to retry later).
_BOTO_CODES: tuple[tuple[type[RqaError], tuple[str, ...]], ...] = (
    (
        ThrottledError,
        (
            "Throttling",
            "ThrottlingException",
            "ThrottledException",
            "TooManyRequestsException",
            "RequestLimitExceeded",
            "ProvisionedThroughputExceededException",
            "SlowDown",
        ),
    ),
    (
        ForbiddenError,
        ("AccessDenied", "AccessDeniedException", "UnauthorizedOperation", "Forbidden"),
    ),
    (
        NotFoundError,
        ("ResourceNotFoundException", "NoSuchKey", "NoSuchBucket", "NotFound", "ParameterNotFound"),
    ),
    (
        InvalidError,
        (
            "ValidationException",
            "InvalidParameterException",
            "InvalidParameterValue",
            "BadRequestException",
        ),
    ),
)


def boto_error_code(e: BaseException) -> Optional[str]:
    """The AWS error code of a botocore ClientError-like exception, or None."""
    response: Any = getattr(e, "response", None)
    if not isinstance(response, Mapping):
        return None
    error = response.get("Error")
    if not isinstance(error, Mapping):
        return None
    code = error.get("Code")
    return str(code) if code else None


def from_boto(e: BaseException) -> RqaError:
    """Map an AWS ClientError to an RqaError. The message carries the AWS code, not the text."""
    code = boto_error_code(e)
    for cls, names in _BOTO_CODES:
        if code in names:
            return cls("AWS error " + str(code))
    return UnavailableError("AWS error " + (code or type(e).__name__), hint="try again later")

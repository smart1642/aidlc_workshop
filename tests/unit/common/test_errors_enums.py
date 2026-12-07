"""rqa_common.errors and rqa_common.enums."""

from __future__ import annotations

from typing import ClassVar

import pytest

from rqa_common import enums, errors
from rqa_common.enums import ErrorCode

pytestmark = pytest.mark.py39


class FakeClientError(Exception):
    """Shape of botocore ClientError without importing botocore."""

    def __init__(self, code: str) -> None:
        super().__init__("raw AWS text that must not leak")
        self.response = {"Error": {"Code": code, "Message": "raw"}}


def test_eight_codes_and_retryable_table() -> None:
    assert [c.value for c in ErrorCode] == [
        "INVALID",
        "NOT_FOUND",
        "UNAVAILABLE",
        "FORBIDDEN",
        "BUDGET",
        "THROTTLED",
        "QUOTA_EXCEEDED_DAILY",
        "CONFIG_ERROR",
    ]
    assert set(errors.RETRYABLE) == enums.values(ErrorCode)
    assert [c for c, r in errors.RETRYABLE.items() if r] == ["UNAVAILABLE", "THROTTLED"]


def test_one_class_per_code() -> None:
    assert set(errors.ERROR_CLASSES) == set(ErrorCode)
    for code, cls in errors.ERROR_CLASSES.items():
        e = cls("msg", hint="next step")
        assert isinstance(e, errors.RqaError)
        assert e.code is code
        assert e.retryable is errors.RETRYABLE[code.value]
        assert (e.message, e.hint, str(e)) == ("msg", "next step", "msg")


@pytest.mark.parametrize(
    ("aws_code", "cls"),
    [
        ("ThrottlingException", errors.ThrottledError),
        ("AccessDeniedException", errors.ForbiddenError),
        ("ResourceNotFoundException", errors.NotFoundError),
        ("NoSuchKey", errors.NotFoundError),
        ("ValidationException", errors.InvalidError),
        ("InternalServerError", errors.UnavailableError),
    ],
)
def test_from_boto_maps_codes(aws_code: str, cls: type) -> None:
    mapped = errors.from_boto(FakeClientError(aws_code))
    assert type(mapped) is cls
    assert "raw AWS text" not in mapped.message


def test_from_boto_without_response() -> None:
    mapped = errors.from_boto(ValueError("x"))
    assert isinstance(mapped, errors.UnavailableError)
    assert mapped.message == "AWS error ValueError"
    assert errors.boto_error_code(ValueError("x")) is None

    class Broken(Exception):
        response: ClassVar[dict[str, str]] = {"Error": "not a mapping"}

    assert errors.boto_error_code(Broken()) is None


def test_enum_values_are_unique_strings() -> None:
    for name in dir(enums):
        obj = getattr(enums, name)
        if isinstance(obj, type) and issubclass(obj, enums.Enum) and obj not in (enums.Enum,):
            if obj.__name__.startswith("_"):
                continue
            vals = [m.value for m in obj]
            assert len(vals) == len(set(vals)), name
            assert all(isinstance(v, str) and v for v in vals), name
            assert all(str(m) == m.value for m in obj), name


def test_selected_value_lists() -> None:
    assert enums.values(enums.CollectStatus) == {
        "NEW",
        "CHANGED",
        "UNCHANGED",
        "QUARANTINED",
        "BLOCKED",
        "NOT_FOUND",
        "ERROR",
    }
    assert [m.value for m in enums.StageNode] == [
        "query",
        "router",
        "evaluate",
        "compose",
        "verify",
    ]
    assert len(list(enums.CannotAnswerReason)) == 5
    assert enums.values(enums.StepChangeType) == enums.values(enums.ChangeType) | {
        "first",
        "unchanged",
    }
    assert "html" in enums.values(enums.BlockAdapter)
    assert enums.Agency("OTH-ASEAN") is enums.Agency.OTH_ASEAN
    assert enums.Agency("OTH-PICS") is enums.Agency.OTH_PICS
    with pytest.raises(ValueError, match="KFDA"):
        enums.Agency("KFDA")

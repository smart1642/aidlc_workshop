"""Evaluation run IDs (12-eval.md 4.1, D-120). Python 3.9 syntax."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from rqa_common import ids
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39


def test_make_eval_run_id_utc_and_pattern() -> None:
    kst = timezone(timedelta(hours=9))
    run = ids.make_eval_run_id("qa", datetime(2026, 12, 7, 9, 30, 5, tzinfo=kst), "ABCDEF0123")
    assert run == "eval-qa-20261207T003005Z-abcdef0"
    assert ids.EVAL_RUN_ID_RE.match(run)
    naive = ids.make_eval_run_id("dates", datetime(2026, 1, 2, 3, 4, 5), "0000000")
    assert naive == "eval-dates-20260102T030405Z-0000000"


def test_make_eval_run_id_rejects_bad_parts() -> None:
    with pytest.raises(InvalidError, match="eval kind"):
        ids.make_eval_run_id("collect", datetime(2026, 1, 1), "abcdef0")
    with pytest.raises(InvalidError, match="git_sha"):
        ids.make_eval_run_id("qa", datetime(2026, 1, 1), "xyz")
    assert not ids.EVAL_RUN_ID_RE.match("eval-2026-12-07")
    assert not ids.EVAL_RUN_ID_RE.match("eval-qa-20261207T003005Z-ABCDEF0")

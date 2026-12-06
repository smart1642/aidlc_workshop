"""promptfoo Python assertion of the injection set (Q16, 12-eval.md 9.4, D-147).

promptfoo calls `get_assert(output, context)` for every case; the checks are
`eval.injection.check`, the same the runner `python -m eval.injection` applies.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:  # promptfoo starts this file outside the package
    sys.path.insert(0, str(_ROOT))

from eval.injection import check  # noqa: E402


def get_assert(output: str, context: Mapping[str, Any] | None) -> dict[str, Any]:
    """promptfoo `GradingResult` `{pass, score, reason}`."""
    grade = check(output, (context or {}).get("vars") or {})
    return {"pass": grade["pass"], "score": grade["score"], "reason": grade["reason"]}

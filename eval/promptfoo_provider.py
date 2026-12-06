"""promptfoo Python provider of the injection set (Q16, 12-eval.md 9.4, D-147).

promptfoo calls `call_api(prompt, options, context)` for every case of
`eval/promptfoo-injection.yaml`. The work is `eval.injection.provide`, the same function the
runner `python -m eval.injection` uses. Mode: env `RQA_INJECTION_MODE`, else the provider's
`config.mode`, else `fake`. `aws` is a person's run (H-47): it calls Bedrock, the KB and Aurora.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:  # promptfoo starts this file outside the package
    sys.path.insert(0, str(_ROOT))

from eval.injection import provide  # noqa: E402
from rqa_common.errors import RqaError  # noqa: E402


def mode_of(options: Mapping[str, Any] | None) -> str:
    config = (options or {}).get("config") or {}
    return str(os.environ.get("RQA_INJECTION_MODE") or config.get("mode") or "fake")


def call_api(
    prompt: str, options: Mapping[str, Any] | None, context: Mapping[str, Any] | None
) -> dict[str, Any]:
    """promptfoo `ProviderResponse`: `{output}` or `{error}` (reported by promptfoo)."""
    vars_ = dict((context or {}).get("vars") or {})
    vars_.setdefault("question", prompt)
    try:
        return {"output": provide(vars_, mode_of(options))}
    except (RqaError, OSError, ValueError) as e:
        return {"error": type(e).__name__ + ": " + str(e)}

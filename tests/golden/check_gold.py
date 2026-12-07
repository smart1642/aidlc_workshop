"""Entry point of check_gold at the path the design names (agent-docs/design/12-eval.md 2).

    uv run python tests/golden/check_gold.py --qa tests/golden/qa/qa_gold.jsonl --source fixture \
        --fixture-dir tests/unit/fixtures/eval_source

The code is `eval/check_gold.py` (unit tested there); this file only puts the repository root on
the import path so the script runs from any working folder.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.check_gold import main

if __name__ == "__main__":
    sys.exit(main())

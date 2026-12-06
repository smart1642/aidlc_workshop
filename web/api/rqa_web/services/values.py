"""Column values of Data API rows (rqa_common.aurora, `formatRecordsAs=JSON`).

`jsonb` columns can arrive as JSON text (the Data API) or as parsed values (a local driver);
`json_value` gives the parsed value either way. Text that is not JSON stays text.
"""

from __future__ import annotations

import json
from typing import Any


def json_value(value: Any) -> Any:
    if isinstance(value, (str, bytes)):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def json_object(value: Any) -> dict[str, Any]:
    """A `jsonb` object column; anything else (null, a list, text) -> {}."""
    parsed = json_value(value)
    return parsed if isinstance(parsed, dict) else {}

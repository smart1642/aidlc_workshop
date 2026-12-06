"""Read the `ResultWriter` output of the Download Distributed Map (06-collect-dates.md 14.1, Q04).

The Map writes `{Prefix}/{map run id}/manifest.json` and result files; the state output keeps only
`ResultWriterDetails = {Bucket, Key}` (the manifest), so the result items of a 247-row run never
pass through the state machine payload. Each result file is a JSON list of child executions; a
SUCCEEDED child's `Output` is the JSON text of `{source, status, results}` (state
`SourceResults`). A FAILED or PENDING child has no output: finalize writes its rows as
`missing_result` (counts.partial) and names the source in the run summary.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from rqa_common import s3keys
from rqa_common.errors import InvalidError
from rqa_common.ports import ObjectStore


def _inside(key: str, run_id: str) -> str:
    prefix = s3keys.staging_prefix("crawl", run_id)
    if not key.startswith(prefix) or ".." in key:
        raise InvalidError("ResultWriter key outside " + prefix + ": " + key)
    return key


def _json(objects: ObjectStore, key: str) -> Any:
    return json.loads(objects.get(key).decode("utf-8"))


def _children(
    objects: ObjectStore, details: Mapping[str, Any], run_id: str, status: str
) -> list[dict[str, Any]]:
    manifest = _json(objects, _inside(str(details.get("Key") or ""), run_id))
    out: list[dict[str, Any]] = []
    for entry in (manifest.get("ResultFiles") or {}).get(status) or []:
        out += [c for c in _json(objects, _inside(str(entry["Key"]), run_id)) if c]
    return out


def _value(text: Any) -> Any:
    if not isinstance(text, str):
        return text
    try:
        return json.loads(text)
    except ValueError:
        return None


def read(objects: ObjectStore, details: Mapping[str, Any], run_id: str) -> list[dict[str, Any]]:
    """`[{source, status, results}]` of every child execution that finished with an output."""
    out: list[dict[str, Any]] = []
    for child in _children(objects, details, run_id, "SUCCEEDED"):
        value = _value(child.get("Output"))
        if isinstance(value, dict) and value.get("source"):
            out.append(value)
    return out


def failed_sources(objects: ObjectStore, details: Mapping[str, Any], run_id: str) -> list[str]:
    """Sources of the child executions that FAILED (the input of a child is one source)."""
    out: set[str] = set()
    for child in _children(objects, details, run_id, "FAILED"):
        value = _value(child.get("Input"))
        if isinstance(value, dict) and value.get("source"):
            out.add(str(value["source"]))
    return sorted(out)

"""Golden sets: loading, format checks and the fingerprint (agent-docs/design/12-eval.md 1 · 2).

- Q&A: JSONL `tests/golden/qa/qa_gold.jsonl`, one item per line, UTF-8 without BOM (D-068). A
  `.yaml` / `.yml` file is read as a YAML list instead.
- Dates: CSV `tests/golden/dates/dates_gold.csv` (UTF-8, a BOM is accepted), one row per site.
- Parse: `tests/golden/parse/{dev,holdout}/{case}/expected.yaml` (cases are Q07).

The JSON Schemas live in `tests/golden/schema/` (not in `contracts/`, D-022). `golden_sha` is the
first 12 hex characters of the sha256 of the file bytes (D-070). Paths given on the command line
must be inside the working folder (AGENTS.md 2): `inside()`.
"""

from __future__ import annotations

import csv
import functools
import hashlib
import io
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from rqa_common.errors import ForbiddenError, InvalidError

REPO = Path(__file__).resolve().parents[1]
SCHEMA_DIR = REPO / "tests" / "golden" / "schema"
QA_GOLD = REPO / "tests" / "golden" / "qa" / "qa_gold.jsonl"
DATES_GOLD = REPO / "tests" / "golden" / "dates" / "dates_gold.csv"

QA_TYPES = ("clause_search", "revision_history", "agency_compare", "impact", "no_answer")
NO_ANSWER = "no_answer"
SPLITS = ("dev", "test")
STATUSES = ("draft", "verified")
LOCATOR_CLAUSE = "clause"
LOCATOR_DOC_META = "doc_meta"
QUOTE_MAX = 300
GOLD_MAX = 3
DATE_FIELDS = ("enacted_date", "effective_date", "revised_date")
DATES_COLUMNS = (
    "site_code",
    "url",
    "kind",
    "enacted_date",
    "effective_date",
    "revised_date",
    "skip_fields",
    "expected_check_needed",
    "snippet",
    "raw_key",
    "annotator",
    "checked_at",
    "note",
)


def inside(path: str | Path, root: Path | None = None) -> Path:
    """`path` resolved against the working folder (default: the current directory); it must stay
    inside it (AGENTS.md 2). A golden file outside the repository is fine when the command runs
    from a folder that holds it (12-eval.md 4.3)."""
    base = (root or Path.cwd()).resolve()
    full = (base / path).resolve()
    if full != base and base not in full.parents:
        raise ForbiddenError("path is outside the working folder: " + str(path))
    return full


def golden_sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


@functools.lru_cache(maxsize=4)
def schema(name: str) -> dict[str, Any]:
    path = SCHEMA_DIR / (name + ".schema.json")
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def schema_errors(name: str, value: Any) -> list[str]:
    """Messages of every JSON Schema violation (path: message), sorted."""
    import jsonschema

    validator = jsonschema.Draft202012Validator(schema(name))
    out = []
    for err in validator.iter_errors(value):
        where = "/".join(str(p) for p in err.absolute_path) or "(root)"
        out.append(where + ": " + err.message[:160])
    return sorted(out)


@dataclass(frozen=True)
class GoldFile:
    """A loaded golden file: the parsed rows, the raw bytes' fingerprint and the path."""

    path: Path
    rows: list[dict[str, Any]]
    sha: str


def parse_qa(data: bytes, name: str = "qa_gold.jsonl") -> list[dict[str, Any]]:
    """Q&A items from JSONL (or a YAML list when `name` ends with .yaml / .yml)."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise InvalidError(name + ": UTF-8 without BOM expected (12-eval.md 1)")
    text = data.decode("utf-8")
    if name.endswith((".yaml", ".yml")):
        loaded = yaml.safe_load(text) or []
        if not isinstance(loaded, list):
            raise InvalidError(name + ": a YAML golden file holds a list of items")
        items = loaded
    else:
        items = []
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except ValueError as e:
                raise InvalidError(name + ":" + str(n) + ": not JSON (" + str(e) + ")") from e
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise InvalidError(name + ": item " + str(n) + " is not an object")
    return items


def load_qa(path: str | Path, root: Path | None = None) -> GoldFile:
    full = inside(path, root)
    data = full.read_bytes()
    return GoldFile(full, parse_qa(data, full.name), golden_sha(data))


def parse_dates(data: bytes) -> list[dict[str, Any]]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    missing = [c for c in DATES_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise InvalidError("date golden CSV misses columns", hint=", ".join(missing))
    return [dict(row) for row in reader]


def load_dates(path: str | Path, root: Path | None = None) -> GoldFile:
    full = inside(path, root)
    data = full.read_bytes()
    return GoldFile(full, parse_dates(data), golden_sha(data))


def skip_fields(row: Mapping[str, Any]) -> set[str]:
    return {f for f in str(row.get("skip_fields") or "").split(";") if f}


def is_calendar_date(text: str) -> bool:
    if len(text) != 10:
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def locator(g: Mapping[str, Any]) -> str:
    return str(g.get("locator") or LOCATOR_CLAUSE)


def qa_format_problems(item: Mapping[str, Any]) -> list[str]:
    """Schema plus the excerpt limits of 12-eval.md 1 (quote 300 chars, gold 3 at most) and the
    locator rule (`doc_meta` has no clause_key)."""
    problems = schema_errors("qa", item)
    for key in ("gold", "alt_gold"):
        for g in item.get(key) or []:
            if not isinstance(g, Mapping):
                continue
            if locator(g) == LOCATOR_DOC_META and g.get("clause_key"):
                problems.append(key + ": doc_meta gold has a clause_key")
    if item.get("type") == NO_ANSWER and item.get("gold"):
        problems.append("gold: a no_answer item has no gold")
    if item.get("as_of") and not is_calendar_date(str(item["as_of"])):
        problems.append("as_of: not a calendar date")
    return problems


def dates_format_problems(row: Mapping[str, Any]) -> list[str]:
    """Schema, then YYYY-MM-DD with a calendar check for every date cell not in skip_fields."""
    problems = schema_errors("dates", row)
    skipped = skip_fields(row)
    for field in DATE_FIELDS:
        value = str(row.get(field) or "")
        if field in skipped or not value:
            continue
        if not is_calendar_date(value):
            problems.append(field + ": not YYYY-MM-DD (" + value + ")")
    return problems


def duplicate_ids(items: Iterable[Mapping[str, Any]], key: str) -> set[str]:
    seen: set[str] = set()
    dup: set[str] = set()
    for item in items:
        value = str(item.get(key))
        if value in seen:
            dup.add(value)
        seen.add(value)
    return dup


def select_split(items: Sequence[Mapping[str, Any]], split: str) -> list[Mapping[str, Any]]:
    if split == "all":
        return list(items)
    if split not in SPLITS:
        raise InvalidError("split must be dev, test or all", hint="--split")
    return [i for i in items if i.get("split") == split]

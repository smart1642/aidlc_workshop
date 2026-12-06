"""Result CSV of a collect run: 18 columns (05-contracts.md 4, 06-collect-dates.md 11, P03 · CL-09).

The values live in the registry result rows `RES#{run_id}#{site_code}` (written by collect);
the CSV is made on request (`rqa-web-api`, P07) and the date evaluation reads `rows_for_run()`
values, not the CSV text (P08). Rules (05-contracts.md 4, D-035 · D-038 · D-094 · D-095):

- column order and names fixed; UTF-8 with BOM, CRLF, RFC 4180 quotes, empty = empty cell;
- `is_current` is computed here, never stored: the linked version is `doc_status = final` and
  `valid_from <= today (KST) < valid_to`; a row without a version is `false`;
- a row without a version has empty `version_name` and date cells; `effective_date` is empty
  when `date_basis = collection`; `confidence` has two decimals;
- `reason_summary` / `reason_quote` are empty in phase 1 (Q01 fills them), `ref_enfc` /
  `diff_vs_ref` are always empty (no reference list is in the repository);
- formula injection: a string cell (columns 2 · 4 · 9 · 13 · 14 · 15) starting with `=` `+` `-`
  `@` gets a leading `'` in the CSV text only.

Local check: `python -m rqa_common.collect_result --rows <json> --out <csv>`; one run of the
registry (people, stage S2): `... --run <run_id|latest> --out <csv>`.
Python 3.9 syntax (Glue).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from rqa_common import schemas
from rqa_common.enums import CheckNeeded, CollectStatus, DateBasis, DocStatus, Kind, values
from rqa_common.errors import ConfigError, ForbiddenError, InvalidError, RqaError
from rqa_common.ports import Registry, Runtime, runtime

# The 18 columns in contract order (05-contracts.md 4). Never reorder or rename (MAJOR).
COLUMNS: tuple[str, ...] = (
    "site_code",
    "url",
    "kind",
    "version_name",
    "enacted_date",
    "effective_date",
    "revised_date",
    "date_basis",
    "date_snippet",
    "confidence",
    "is_current",
    "status",
    "reason_summary",
    "reason_quote",
    "source_url",
    "check_needed",
    "ref_enfc",
    "diff_vs_ref",
)
# String columns that may hold outside text: guarded against formula injection in the CSV.
GUARDED_COLUMNS = frozenset(
    {"url", "version_name", "date_snippet", "reason_summary", "reason_quote", "source_url"}
)
FORMULA_PREFIXES = ("=", "+", "-", "@")
BOM = b"\xef\xbb\xbf"
DATE_COLUMNS = ("enacted_date", "effective_date", "revised_date")
# Rows that were fetched and judged: they carry a date or a check_needed code (D-094).
JUDGED = frozenset(
    {CollectStatus.NEW.value, CollectStatus.CHANGED.value, CollectStatus.UNCHANGED.value}
)
INDEX = "GSI2"  # res_run_id + site_code, RES# items only (04-data-model.md 3.5)
KST = timezone(timedelta(hours=9))


def today_kst(now: Optional[datetime] = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(KST).date()


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def is_current(version: Optional[Mapping[str, Any]], today: date) -> bool:
    """The linked version is final and its window holds today (KST)."""
    if not version or version.get("doc_status") != DocStatus.FINAL.value:
        return False
    day = int(today.strftime("%Y%m%d"))
    return _int(version.get("valid_from"), 99991231) <= day < _int(version.get("valid_to"), 0)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _confidence(value: Any) -> Any:
    if value is None or value == "":
        return ""
    if isinstance(value, Decimal):
        value = float(value)
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        raise InvalidError("confidence is not a number", hint=repr(value)[:80]) from None


def result_row(
    res: Mapping[str, Any], version: Optional[Mapping[str, Any]], today: date
) -> dict[str, Any]:
    """One `collect_result` row from a registry result row and its linked version (or None)."""
    has_version = bool(res.get("linked_sk")) and version is not None
    basis = _text(res.get("date_basis")) if has_version else ""
    row: dict[str, Any] = {
        "site_code": _text(res.get("site_code")),
        "url": _text(res.get("url")),
        "kind": _text(res.get("kind")),
        "version_name": _text(res.get("version_name")) if has_version else "",
        "date_basis": basis,
        "date_snippet": _text(res.get("date_snippet")) if has_version else "",
        "confidence": _confidence(res.get("confidence")) if has_version else "",
        "is_current": is_current(version, today) if has_version else False,
        "status": _text(res.get("row_status") or res.get("status")),
        "reason_summary": _text(res.get("reason_summary")),
        "reason_quote": _text(res.get("reason_quote")),
        "source_url": _text(res.get("source_url")),
        "check_needed": _text(res.get("check_needed")),
        "ref_enfc": "",
        "diff_vs_ref": "",
    }
    for col in DATE_COLUMNS:
        row[col] = _text(res.get(col)) if has_version else ""
    if basis == DateBasis.COLLECTION.value:
        row["effective_date"] = ""
    check_values(row)
    return {c: row[c] for c in COLUMNS}


_ISO_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})?$")
_ENUM_COLUMNS = (
    ("kind", values(Kind), False),
    ("status", values(CollectStatus), False),
    ("date_basis", values(DateBasis), True),
    ("check_needed", values(CheckNeeded), True),
)


def check_values(row: Mapping[str, Any]) -> None:
    """The contract model plus its value rules (enums, `YYYY-MM-DD` dates). InvalidError."""
    schemas.parse(schemas.CollectResultRow, dict(row))
    bad = [
        col
        for col, allowed, empty in _ENUM_COLUMNS
        if not (row.get(col) in allowed or (empty and row.get(col) in ("", None)))
    ]
    bad += [c for c in DATE_COLUMNS if not _ISO_DATE.match(str(row.get(c) or ""))]
    if bad:
        raise InvalidError("collect_result value out of contract", hint=", ".join(bad))


def latest_run_id(registry: Registry) -> Optional[str]:
    """`RUN` / `LATEST`: the newest collect run that did not fail (04-data-model.md 3.3)."""
    item = registry.get("RUN", "LATEST")
    return str(item["run_id"]) if item and item.get("run_id") else None


def rows_for_run(
    run_id: Optional[str] = None,
    *,
    registry: Registry,
    today: Optional[date] = None,
) -> list[dict[str, Any]]:
    """Result rows of one run (default: the latest), `site_code` ascending. One GSI2 Query,
    plus one read of each linked version for `is_current`. No run: an empty list."""
    run = run_id or latest_run_id(registry)
    if not run:
        return []
    day = today or today_kst()
    items = registry.query(run, index=INDEX)
    rows = []
    for res in sorted(items, key=lambda r: str(r.get("site_code", ""))):
        linked = str(res.get("linked_sk") or "")
        version = registry.get(str(res["PK"]), linked) if linked else None
        rows.append(result_row(res, version, day))
    return rows


def _cell(column: str, value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if column == "confidence":
        return "" if value == "" else format(float(value), ".2f")
    text = str(value)
    if column in GUARDED_COLUMNS and text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


def to_csv(rows: Iterable[Mapping[str, Any]]) -> bytes:
    """UTF-8 with BOM, CRLF, RFC 4180 quoting, the 18 columns in order. No rows: header only."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(COLUMNS)
    for row in rows:
        unknown = sorted(set(row) - set(COLUMNS) - {"schema_version", "history"})
        if unknown:
            raise InvalidError("unknown result CSV column", hint=", ".join(unknown)[:200])
        writer.writerow([_cell(c, row.get(c)) for c in COLUMNS])
    return BOM + buf.getvalue().encode("utf-8")


def check_rows(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Acceptance rules of P03 (D-094): a judged row (NEW · CHANGED · UNCHANGED) has a date or a
    check_needed code; ref_enfc and diff_vs_ref are empty. A date is a filled date column or a
    date basis other than `collection` (a row whose only date is `published_at`, which has no
    CSV column, still shows its basis and snippet, D-113). Returns the problems."""
    problems = []
    for row in rows:
        code = str(row.get("site_code"))
        basis = str(row.get("date_basis") or "")
        dated = any(row.get(c) for c in DATE_COLUMNS) or basis not in ("", "collection")
        if row.get("status") in JUDGED and not dated and not row.get("check_needed"):
            problems.append(code + ": no date and no check_needed")
        if row.get("ref_enfc") or row.get("diff_vs_ref"):
            problems.append(code + ": ref_enfc / diff_vs_ref must stay empty")
    return problems


def _inside(path: str, root: Path) -> Path:
    """`path` resolved; it must be inside the working folder (AGENTS.md 2)."""
    full = (root / path).resolve()
    if full != root and root not in full.parents:
        raise ForbiddenError("path is outside the working folder: " + path)
    return full


def _fixture_rows(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise InvalidError("--rows must hold a JSON list")
    rows = []
    for item in data:
        check_values(item)
        rows.append(schemas.parse(schemas.CollectResultRow, item).model_dump(exclude_none=True))
    return rows


def _registry_rows(
    run: str, profile: Optional[str], factory: RuntimeFactory
) -> list[dict[str, Any]]:
    registry = factory(profile).registry
    if registry is None:
        raise ConfigError("the runtime profile has no registry adapter")
    return rows_for_run(None if run == "latest" else run, registry=registry)


RuntimeFactory = Callable[[Optional[str]], Runtime]


def main(
    argv: Optional[Sequence[str]] = None,
    *,
    root: Optional[Path] = None,
    runtime_factory: Optional[RuntimeFactory] = None,
) -> int:
    """Result rows -> CSV file: fixture rows (`--rows`, local check) or one run of the registry
    (`--run`, people on WSL after `make env`, stage S2). Exit 1 when a D-094 rule is broken."""
    parser = argparse.ArgumentParser(prog="python -m rqa_common.collect_result")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--rows", help="JSON list of collect_result rows (fixture)")
    src.add_argument("--run", help="collect run_id in the registry, or `latest`")
    parser.add_argument("--profile", help="runtime profile for --run (default RQA_RUNTIME_PROFILE)")
    parser.add_argument("--out", required=True, help="CSV file to write")
    args = parser.parse_args(argv)
    base = (root or Path.cwd()).resolve()
    try:
        out = _inside(args.out, base)
        if args.rows:
            rows = _fixture_rows(_inside(args.rows, base))
        else:
            rows = _registry_rows(args.run, args.profile, runtime_factory or runtime)
        out.write_bytes(to_csv(rows))
    except RqaError as e:
        print("collect_result: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("collect_result: " + str(e), file=sys.stderr)
        return 2
    problems = check_rows(rows)
    for p in problems:
        print("collect_result: " + p, file=sys.stderr)
    print("collect_result: " + str(len(rows)) + " rows -> " + args.out)
    return 1 if problems else 0


if __name__ == "__main__":  # pragma: no cover - exercised through main()
    sys.exit(main())

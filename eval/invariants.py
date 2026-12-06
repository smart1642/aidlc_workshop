"""Invariants on the loaded data (agent-docs/design/12-eval.md 8, EV-08). Run after a load.

    uv run python -m eval.invariants --fixture FILE.json     # offline (tests, a saved dump)
    uv run python -m eval.invariants --profile aws [--parser-version V]   # a person on WSL

Checks (pure functions on rows, the same rules glue/invariants.py applies before loading):

1. per document, the windows of `final` RegulationVersion nodes do not overlap;
2. per document, the current final versions (`valid_to = 99991231`) are exactly 1, or 0 when
   the document is withdrawn (Regulation `props.lifecycle`, D-099) or has no final version;
3. the number of final versions loaded with a `parser_version` = the number of `parsed/` folders
   of that parser version in S3, and every final version's `parsed_prefix` exists (D-102).

The fixture file holds `{"versions": [...], "withdrawn": [doc_id...], "parsed_keys": [...]}`;
`versions` rows are `{doc_id, version_id, valid_from, valid_to, doc_status, parsed_prefix}`.
Exit: 0 no problem · 1 problems (printed) · 2 bad usage.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from eval.golden import inside
from rqa_common import ids, lifecycle
from rqa_common.errors import ConfigError, RqaError
from rqa_common.ports import ObjectStore, Sql

VERSIONS_SQL = (
    "SELECT props->>'doc_id' AS doc_id, props->>'version_id' AS version_id, valid_from, "
    "valid_to, doc_status, props->>'parsed_prefix' AS parsed_prefix FROM kg.node "
    "WHERE label = 'RegulationVersion' AND in_source"
)
WITHDRAWN_SQL = (
    "SELECT props->>'doc_id' AS doc_id FROM kg.node WHERE label = 'Regulation' AND in_source "
    "AND props->>'lifecycle' = 'withdrawn'"  # rqa_common.lifecycle.LIFECYCLE_WITHDRAWN
)
PARSED_ROOT = "parsed/"
# parsed/{source}/{doc_id}/{file_sha}/{parser_version}/...
_PARSER_SEGMENT = 4


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"ok": not self.problems, "problems": self.problems, "counts": self.counts}


def _finals(versions: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [v for v in versions if lifecycle.is_final(str(v.get("doc_status") or ""))]


def version_problems(
    versions: Sequence[Mapping[str, Any]], withdrawn: Iterable[str] = ()
) -> list[str]:
    """Checks 1 and 2 per document."""
    gone = set(withdrawn)
    by_doc: dict[str, list[Mapping[str, Any]]] = {}
    for v in _finals(versions):
        by_doc.setdefault(str(v["doc_id"]), []).append(v)
    problems = []
    for doc in sorted(by_doc):
        rows = sorted(by_doc[doc], key=lambda r: (int(r["valid_from"]), str(r["version_id"])))
        for prev, nxt in itertools.pairwise(rows):
            if int(prev["valid_to"]) > int(nxt["valid_from"]):
                problems.append(
                    doc
                    + ": version windows overlap: "
                    + str(prev["version_id"])
                    + " "
                    + str(nxt["version_id"])
                )
        current = [r for r in rows if int(r["valid_to"]) == ids.VALID_TO_OPEN]
        expected = 0 if doc in gone else 1
        if len(current) != expected:
            problems.append(
                doc + ": current final versions " + str(len(current)) + " != " + str(expected)
            )
    return problems


def parser_of(prefix: str) -> str | None:
    parts = prefix.strip("/").split("/")
    return parts[_PARSER_SEGMENT] if len(parts) > _PARSER_SEGMENT else None


def parsed_folders(keys: Iterable[str], parser_version: str | None = None) -> set[str]:
    """`parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` folders seen in S3 keys."""
    out = set()
    for key in keys:
        parts = key.split("/")
        if len(parts) <= _PARSER_SEGMENT + 1 or parts[0] + "/" != PARSED_ROOT:
            continue
        folder = "/".join(parts[: _PARSER_SEGMENT + 1]) + "/"
        if parser_version is None or parts[_PARSER_SEGMENT] == parser_version:
            out.add(folder)
    return out


def parsed_problems(
    versions: Sequence[Mapping[str, Any]], keys: Iterable[str], parser_version: str | None = None
) -> tuple[list[str], dict[str, int]]:
    """Check 3, per parser version (all of them when `parser_version` is None)."""
    folders = parsed_folders(keys, parser_version)
    problems: list[str] = []
    counts: dict[str, int] = {}
    finals = [v for v in _finals(versions) if v.get("parsed_prefix")]
    loaded: dict[str, set[str]] = {}
    for v in finals:
        prefix = str(v["parsed_prefix"])
        pv = parser_of(prefix)
        if pv is None:
            problems.append(str(v["doc_id"]) + "@" + str(v["version_id"]) + ": bad parsed_prefix")
            continue
        if parser_version is None or pv == parser_version:
            loaded.setdefault(pv, set()).add(prefix)
            if prefix not in folders:
                problems.append("parsed folder missing in S3: " + prefix)
    seen: dict[str, set[str]] = {}
    for f in folders:
        seen.setdefault(str(parser_of(f)), set()).add(f)
    for pv in sorted(set(loaded) | set(seen)):
        n_loaded, n_seen = len(loaded.get(pv, set())), len(seen.get(pv, set()))
        counts["final_" + pv] = n_loaded
        counts["parsed_" + pv] = n_seen
        if n_loaded != n_seen:
            problems.append(
                pv + ": final versions " + str(n_loaded) + " != parsed folders " + str(n_seen)
            )
    return problems, counts


def check(
    versions: Sequence[Mapping[str, Any]],
    withdrawn: Iterable[str],
    parsed_keys: Iterable[str],
    parser_version: str | None = None,
) -> Report:
    report = Report()
    report.problems.extend(version_problems(versions, withdrawn))
    problems, counts = parsed_problems(versions, parsed_keys, parser_version)
    report.problems.extend(problems)
    report.counts = {"versions": len(versions), "finals": len(_finals(versions)), **counts}
    return report


def load_rows(sql: Sql, store: ObjectStore) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """(versions, withdrawn doc_ids, parsed keys) from Aurora (readonly) and S3."""
    versions = sql.query(VERSIONS_SQL)
    withdrawn = [str(r["doc_id"]) for r in sql.query(WITHDRAWN_SQL)]
    return versions, withdrawn, list(store.list(PARSED_ROOT))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.invariants")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--fixture")
    src.add_argument("--profile", choices=("aws", "hybrid-kb"))
    p.add_argument("--parser-version")
    return p


def _aws_rows(profile: str) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    from rqa_common.ports import runtime  # pragma: no cover - AWS only

    rt = runtime(profile)  # pragma: no cover
    if rt.sql is None or rt.object_store is None:  # pragma: no cover
        raise ConfigError("the profile needs sql and object_store adapters")
    return load_rows(rt.sql, rt.object_store)  # pragma: no cover


def main(argv: Sequence[str] | None = None, *, root: Path | None = None, out: Any = None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        if args.fixture:
            data = json.loads(inside(args.fixture, root).read_text(encoding="utf-8"))
            rows = (data["versions"], data.get("withdrawn") or [], data.get("parsed_keys") or [])
        else:
            rows = _aws_rows(args.profile)  # pragma: no cover
        report = check(*rows, parser_version=args.parser_version)
    except RqaError as e:
        print("invariants: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("invariants: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    out.write(json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n")
    return 0 if not report.problems else 1


if __name__ == "__main__":
    sys.exit(main())

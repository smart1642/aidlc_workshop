"""Per-document table of parse reports (07-parse-ingest-kb.md 6.2, P04).

    uv run --group parse python eval/parse_report.py --parsed eval/out/parse/parsed \
        [--out eval/out/parse_report.csv]

Reads every `{source}/{doc_id}/{file_sha}/{parser_version}/report.json` under --parsed (a local
copy: `aws s3 sync s3://<bucket>/parsed/ ...` is done by a person) and its clauses.json, and
prints one row per version: method, clause count, against expected, coverage missing, length
p95, the share of `positional` keys (key_stability in clause_rules.yaml, D-048) and the verdict.
Markdown on stdout; --out also writes CSV. Paths must stay inside the working folder.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

COLUMNS = (
    "source",
    "doc_id",
    "version_id",
    "parser_version",
    "method",
    "clause_count",
    "expected_clauses",
    "vs_expected",
    "missing",
    "p95_tokens",
    "positional_ratio",
    "verdict",
    "review_kinds",
)
_H_RE = re.compile(r"^h\.\d+$")


def inside(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise SystemExit("path leaves the working folder: " + str(path))
    return resolved


def positional_ratio(clauses: Sequence[Mapping[str, Any]], stability: str) -> float:
    """Share of keys that may point to another paragraph when numbers move (D-048)."""
    if not clauses:
        return 0.0
    if stability == "positional":
        return 1.0
    loose = sum(1 for c in clauses if _H_RE.match(str(c["clause_key"]).rsplit("/", 1)[-1]))
    return round(loose / len(clauses), 3)


def rows(parsed: Path, stability: Mapping[str, str]) -> list[dict[str, Any]]:
    out = []
    for report_path in sorted(parsed.glob("*/*/*/*/report.json")):
        report = json.loads(report_path.read_text(encoding="utf-8"))
        clauses_path = report_path.with_name("clauses.json")
        clauses = (
            json.loads(clauses_path.read_text(encoding="utf-8"))["clauses"]
            if clauses_path.exists()
            else []
        )
        method = str(report.get("method") or "")
        expected = report.get("expected_clauses")
        count = int(report["clause_count"])
        out.append(
            {
                "source": report_path.parts[-5],
                "doc_id": report["doc_id"],
                "version_id": report["version_id"],
                "parser_version": report["parser_version"],
                "method": method,
                "clause_count": count,
                "expected_clauses": expected if expected is not None else "",
                "vs_expected": round(count / expected, 3) if expected else "",
                "missing": report["coverage"]["missing"],
                "p95_tokens": (report.get("length") or {}).get("p95_tokens", ""),
                "positional_ratio": positional_ratio(clauses, stability.get(method, "positional")),
                "verdict": "failed" if not clauses_path.exists() else report["verdict"],
                "review_kinds": " ".join(report.get("review_kinds") or []),
            }
        )
    return out


def markdown(table: Iterable[Mapping[str, Any]]) -> str:
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + " --- |" * len(COLUMNS)]
    for r in table:
        lines.append("| " + " | ".join(str(r[c]) for c in COLUMNS) + " |")
    return "\n".join(lines) + "\n"


def write_csv(table: Iterable[Mapping[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(table)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="per-document parse report table")
    ap.add_argument("--parsed", type=Path, default=Path("eval/out/parse/parsed"))
    ap.add_argument("--rules", type=Path, default=Path("config/clause_rules.yaml"))
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    cwd = Path.cwd()
    parsed = inside(args.parsed, cwd)
    if not parsed.is_dir():
        print("no parsed folder: " + str(args.parsed), file=sys.stderr)
        return 2
    from ingest.parse.rules import load_rules

    rules = load_rules(inside(args.rules, cwd))
    table = rows(parsed, {name: m.key_stability for name, m in rules.methods.items()})
    sys.stdout.write(markdown(table))
    if args.out is not None:
        write_csv(table, inside(args.out, cwd))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

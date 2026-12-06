"""check_gold: are the golden answers really in the source text? (agent-docs/design/12-eval.md 2)

    uv run python tests/golden/check_gold.py --qa tests/golden/qa/qa_gold.jsonl \
        [--dates tests/golden/dates/dates_gold.csv] --source fixture|aurora|parsed \
        [--fixture-dir DIR] [--run-id RUN] [--profile aws]

Q&A checks: schema and excerpt limits (`format`) · `qid` unique (`dup_qid`) · each `gold` quote is
inside its source text: `locator = clause` -> the full body of `clause_key` at `as_of` (current
without `as_of`) (`clause_not_found` · `quote_not_found`); `locator = doc_meta` -> the raw text of
`doc`. A gold document that was not collected / loaded goes to `doc_not_collected` (counted, not a
failure). `status = draft` and clause gold without `clause_key` are `skipped`. Gold found only in
an older version while `as_of` is null -> `stale[]` (warning).

Fail rate = failures / (passed + failures); over `eval.check_gold_max_fail` exits 1 (fix the items
first). Date checks (`--dates`): schema, YYYY-MM-DD outside `skip_fields`, `site_code` unique,
`snippet` inside the raw text of `raw_key` when both are filled.

Output: `eval/out/check_gold_{run_id}.json` `{passed, failed, skipped, stale, doc_not_collected,
golden_sha, fail_rate, ...}` + a summary on stdout. `fixture` reads a folder (no AWS); `aurora` and
`parsed` are for a person with credentials (profile `aws`).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from eval import golden as G
from eval import runinfo
from eval.sources import (
    AuroraSource,
    FixtureSource,
    ParsedSource,
    TextSource,
    contains,
    is_current,
    pick_version,
    text_contains,
)
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, RqaError

FAILURES = ("format", "dup_qid", "clause_not_found", "quote_not_found")
DOC_NOT_COLLECTED = "doc_not_collected"
SOURCES = ("fixture", "aurora", "parsed")


@dataclass
class QaReport:
    golden_sha: str
    passed: list[str] = field(default_factory=list)
    failed: list[dict[str, str]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)
    doc_not_collected: list[str] = field(default_factory=list)
    details: dict[str, list[str]] = field(default_factory=dict)

    @property
    def fail_rate(self) -> float:
        total = len(self.passed) + len(self.failed)
        return len(self.failed) / total if total else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "stale": self.stale,
            "doc_not_collected": self.doc_not_collected,
            "golden_sha": self.golden_sha,
            "fail_rate": round(self.fail_rate, 4),
            "details": self.details,
        }


def _gold_result(
    item: Mapping[str, Any], g: Mapping[str, Any], src: TextSource
) -> tuple[str | None, bool]:
    """(failure reason or None, stale) of one gold entry."""
    doc = g.get("doc")
    if not doc or not src.collected(str(doc)):
        return DOC_NOT_COLLECTED, False
    quote = str(g["quote"])
    if G.locator(g) == G.LOCATOR_DOC_META:
        return (None if text_contains(quote, src.doc_text(str(doc))) else "quote_not_found"), False
    versions = src.versions(str(g["clause_key"]))
    if not versions:
        return "clause_not_found", False
    as_of = item.get("as_of")
    chosen = pick_version(versions, as_of)
    if chosen is not None and contains(quote, chosen):
        return None, False
    if as_of is None:
        older = [v for v in versions if not is_current(v) and contains(quote, v)]
        if older:
            return None, True
    return "quote_not_found", False


def _needs_skip(item: Mapping[str, Any]) -> bool:
    if item.get("status") != "verified":
        return True
    return any(
        G.locator(g) == G.LOCATOR_CLAUSE and not g.get("clause_key") for g in item.get("gold") or []
    )


def check_qa(items: Sequence[Mapping[str, Any]], src: TextSource, sha: str) -> QaReport:
    report = QaReport(golden_sha=sha)
    dup = G.duplicate_ids(items, "qid")
    for item in items:
        qid = str(item.get("qid"))
        problems = G.qa_format_problems(item)
        if problems:
            report.failed.append({"qid": qid, "reason": "format"})
            report.details[qid] = problems
            continue
        if qid in dup:
            report.failed.append({"qid": qid, "reason": "dup_qid"})
            continue
        if _needs_skip(item):
            report.skipped.append(qid)
            continue
        reasons, stale = [], False
        for g in item.get("gold") or []:
            reason, old = _gold_result(item, g, src)
            stale = stale or old
            if reason:
                reasons.append(reason)
        failures = [r for r in reasons if r != DOC_NOT_COLLECTED]
        if failures:
            report.failed.append({"qid": qid, "reason": failures[0]})
        elif reasons:
            report.doc_not_collected.append(qid)
        else:
            report.passed.append(qid)
            if stale:
                report.stale.append(qid)
    return report


def check_dates(rows: Sequence[Mapping[str, Any]], src: TextSource, sha: str) -> dict[str, Any]:
    passed: list[str] = []
    failed: list[dict[str, str]] = []
    no_snippet: list[str] = []
    details: dict[str, list[str]] = {}
    dup = G.duplicate_ids(rows, "site_code")
    for row in rows:
        code = str(row.get("site_code"))
        problems = G.dates_format_problems(row)
        if problems:
            failed.append({"site_code": code, "reason": "format"})
            details[code] = problems
        elif code in dup:
            failed.append({"site_code": code, "reason": "dup_site_code"})
        elif not row.get("snippet") or not row.get("raw_key"):
            no_snippet.append(code)
            passed.append(code)
        else:
            text = src.raw_text(str(row["raw_key"]))
            if text is None:
                failed.append({"site_code": code, "reason": "raw_not_found"})
            elif not text_contains(str(row["snippet"]), text):
                failed.append({"site_code": code, "reason": "snippet_not_found"})
            else:
                passed.append(code)
    return {
        "passed": passed,
        "failed": failed,
        "no_snippet": no_snippet,
        "golden_sha": sha,
        "details": details,
    }


def build_source(kind: str, fixture_dir: Path | None, profile: str | None) -> TextSource:
    if kind == "fixture":
        if fixture_dir is None:
            raise ConfigError("--source fixture needs --fixture-dir", hint="--fixture-dir")
        return FixtureSource(fixture_dir)
    from rqa_common.ports import runtime  # pragma: no cover - a person with credentials

    rt = runtime(profile or "aws")  # pragma: no cover
    if rt.object_store is None:  # pragma: no cover
        raise ConfigError("the runtime profile has no object_store adapter")
    if kind == "parsed":  # pragma: no cover
        return ParsedSource(rt.object_store)
    if rt.sql is None:  # pragma: no cover
        raise ConfigError("the runtime profile has no sql adapter")
    return AuroraSource(rt.sql, rt.object_store)  # pragma: no cover


def _print_summary(report: QaReport, max_fail: float, out: Any) -> None:
    out.write("check_gold: golden_sha " + report.golden_sha + "\n")
    out.write("  passed (" + str(len(report.passed)) + "): " + " ".join(report.passed) + "\n")
    failed = " ".join(f["qid"] + ":" + f["reason"] for f in report.failed)
    out.write("  failed (" + str(len(report.failed)) + "): " + failed + "\n")
    out.write("  skipped (" + str(len(report.skipped)) + "): " + " ".join(report.skipped) + "\n")
    out.write("  stale (" + str(len(report.stale)) + "): " + " ".join(report.stale) + "\n")
    dnc = report.doc_not_collected
    out.write("  doc_not_collected (" + str(len(dnc)) + "): " + " ".join(dnc) + "\n")
    rate = format(report.fail_rate, ".2f")
    out.write("  fail rate " + rate + " (max " + format(max_fail, ".2f") + ")\n")


def run(
    qa_path: str,
    *,
    source: TextSource,
    dates_path: str | None = None,
    run_id: str | None = None,
    root: Path | None = None,
    out: Any = None,
) -> tuple[int, dict[str, Any]]:
    out = out or sys.stdout
    gold = G.load_qa(qa_path, root)
    report = check_qa(gold.rows, source, gold.sha)
    max_fail = thresholds().get_float("eval.check_gold_max_fail")
    result: dict[str, Any] = {"run_id": run_id or runinfo.new_run_id("qa"), **report.to_dict()}
    result["max_fail"] = max_fail
    code = 0 if report.fail_rate <= max_fail else 1
    if dates_path:
        dates = G.load_dates(dates_path, root)
        result["dates"] = check_dates(dates.rows, source, dates.sha)
        if result["dates"]["failed"]:
            code = 1
    path = runinfo.out_dir() / ("check_gold_" + result["run_id"] + ".json")
    runinfo.write_json(path, result)
    _print_summary(report, max_fail, out)
    if dates_path:
        d = result["dates"]
        failed = " ".join(f["site_code"] + ":" + f["reason"] for f in d["failed"])
        out.write("  dates passed " + str(len(d["passed"])) + " · failed: " + failed + "\n")
    out.write("  -> " + str(path) + "\n")
    return code, result


def passed_qids(result: Mapping[str, Any]) -> set[str]:
    return {str(q) for q in result.get("passed") or []}


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tests/golden/check_gold.py")
    parser.add_argument("--qa", default="tests/golden/qa/qa_gold.jsonl")
    parser.add_argument("--dates")
    parser.add_argument("--source", choices=SOURCES, required=True)
    parser.add_argument("--fixture-dir")
    parser.add_argument("--run-id")
    parser.add_argument("--profile", help="runtime profile for aurora / parsed (default aws)")
    args = parser.parse_args(argv)
    try:
        fixture = G.inside(args.fixture_dir, root) if args.fixture_dir else None
        src = build_source(args.source, fixture, args.profile)
        code, _ = run(args.qa, source=src, dates_path=args.dates, run_id=args.run_id, root=root)
    except RqaError as e:
        print("check_gold: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("check_gold: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    sys.exit(main())

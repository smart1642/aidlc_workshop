"""Parse golden set runner = parse-ci (12-eval.md 1.3 · 9.1, 07-parse-ingest-kb.md 15, Q07 · EV-10).

Runs the parser (no AWS, no kordoc process, no Textract) on every case of
`tests/golden/parse/{dev,holdout}/{case}/` and compares the clauses with `expected.yaml`
(`eval.parse_gold`). `make golden` (= `pytest tests/golden/parse`) and the `parse-ci` workflow
fail when one case misses a `parse.gold.*` value or the mean boundary F1 is below
`parse.gold.boundary_f1_min`.

A case folder:

- `source.<ext>`: the version file (synthetic text, D-101; a short excerpt only for a source whose
  `license` in sources.yaml was confirmed in H-28)
- `case.yaml`: `source`, `doc_id`, `origin` (`synthetic` or `excerpt`), `fetched_at` (ISO),
  optional `row` (the document row: `parse.method`, `expected_clauses`, ...), optional `kordoc`
  (a kordoc result JSON file standing in for the kordoc process, HWPX / HWP5) and `ocr`
  (an `_ocr/textract.json` file for the scan pages)
- `expected.yaml`: tests/golden/schema/parse.schema.json

Checks per case: `eval.parse_gold.case_problems` + empty clauses 0 + table match (`n_tables` and
`merged_cells` of every key-matched clause) + scan pages with no clause text 0.

    uv run python -m eval.parse_ci [--root tests/golden/parse]   # exit 1 when a check fails
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from eval.golden import inside
from eval.parse_gold import case_problems, compare_case, load_expected
from ingest.collect.config import SourcesConfig, load_sources
from ingest.parse.blocks import read_table
from ingest.parse.pipeline import ParseInput, parse_document
from ingest.parse.rules import Rules, load_rules
from rqa_common.config import Thresholds, thresholds
from rqa_common.errors import InvalidError

ROOT = Path("tests/golden/parse")
SPLITS = ("dev", "holdout")
ORIGINS = ("synthetic", "excerpt")
KORDOC_FIXTURE_VERSION = "fixture"
LIMIT_KEYS = ("boundary_f1_min", "count_tolerance", "body_match_min")


@dataclass
class CaseResult:
    name: str
    result: dict[str, Any]
    problems: list[str] = field(default_factory=list)


def case_dirs(root: Path) -> list[Path]:
    """Case folders (those with expected.yaml) under root/dev and root/holdout, sorted."""
    out: list[Path] = []
    for split in SPLITS:
        base = root / split
        if base.is_dir():
            out.extend(sorted(p for p in base.iterdir() if (p / "expected.yaml").is_file()))
    return out


def limits(t: Thresholds | Mapping[str, Any]) -> dict[str, float]:
    return {k: float(t["parse.gold." + k]) for k in LIMIT_KEYS}


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise InvalidError("cannot read " + str(path) + ": " + str(e)) from e
    if not isinstance(data, dict):
        raise InvalidError(str(path) + ": not a mapping")
    return data


def _file(case: Path, name: Any) -> Path:
    """A file named in case.yaml: inside the case folder only (AGENTS.md 2)."""
    return inside(str(name), case)


def load_case(case: Path) -> dict[str, Any]:
    meta = _read_yaml(case / "case.yaml")
    for key in ("source", "doc_id", "origin", "fetched_at"):
        if not meta.get(key):
            raise InvalidError(str(case) + "/case.yaml: missing " + key)
    if meta["origin"] not in ORIGINS:
        raise InvalidError(str(case) + "/case.yaml: origin must be one of " + ", ".join(ORIGINS))
    sources = [p for p in case.iterdir() if p.name.startswith("source.")]
    if len(sources) != 1:
        raise InvalidError(str(case) + ": needs exactly one source.<ext> file")
    meta["file"] = sources[0]
    return meta


def predict(
    case: Path,
    meta: Mapping[str, Any],
    *,
    rules: Rules,
    sources: SourcesConfig,
    t: Thresholds | Mapping[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """(clauses, report) of the parser for one case."""
    source, doc_id = str(meta["source"]), str(meta["doc_id"])
    row = {"doc_id": doc_id, "source": source, **(meta.get("row") or {})}
    kordoc = None
    if meta.get("kordoc"):
        result = json.loads(_file(case, meta["kordoc"]).read_text(encoding="utf-8"))

        def kordoc(_data: bytes) -> Mapping[str, Any]:
            return dict(result)

    ocr_doc = None
    if meta.get("ocr"):
        ocr_doc = json.loads(_file(case, meta["ocr"]).read_text(encoding="utf-8"))
    inp = ParseInput(
        data=Path(meta["file"]).read_bytes(),
        source=source,
        doc_id=doc_id,
        source_cfg=sources.doc_cfg(source, row),
        doc_row=row,
        fetched_at=datetime.fromisoformat(str(meta["fetched_at"])),
        file_name=Path(meta["file"]).name,
        ocr_doc=ocr_doc,
    )
    out = parse_document(
        inp,
        rules=rules,
        thresholds=t,
        kordoc_engine=kordoc,
        kordoc_version=KORDOC_FIXTURE_VERSION if kordoc else None,
    )
    clauses = list((out.clauses_doc or {}).get("clauses") or [])
    return clauses, out.report


def _shape(clause: Mapping[str, Any]) -> tuple[int, bool]:
    tables = list(clause.get("tables") or [])
    merged = False
    for t in tables:
        html = t.get("html") if isinstance(t, Mapping) else t
        rows = read_table(str(html or ""))
        merged = merged or any(c.rowspan > 1 or c.colspan > 1 for row in rows for c in row)
    return len(tables), merged


def extra_problems(
    expected: Mapping[str, Any], predicted: Sequence[Mapping[str, Any]]
) -> list[str]:
    """12-eval 9.1 lines beyond case_problems: empty clauses, table match, scan pages."""
    out = []
    empty = [
        str(p.get("clause_key"))
        for p in predicted
        if not str(p.get("text") or "").strip() and not p.get("tables")
    ]
    if empty:
        out.append("empty clauses: " + ", ".join(empty[:5]))
    by_key = {str(p.get("clause_key")): p for p in predicted}
    wrong = []
    for g in expected.get("clauses") or []:
        p = by_key.get(str(g["clause_key"]))
        if p is not None and _shape(p) != (int(g["n_tables"]), bool(g["merged_cells"])):
            wrong.append(str(g["clause_key"]))
    if wrong:
        out.append("table shape differs: " + ", ".join(wrong[:5]))
    pages = {int(p["page"]) for p in predicted if p.get("page") and str(p.get("text") or "")}
    blank = [s for s in expected.get("scan_pages") or [] if int(s) not in pages]
    if blank:
        out.append("scan pages without clause text: " + ", ".join(str(s) for s in blank))
    return out


def run_case(
    case: Path,
    *,
    rules: Rules,
    sources: SourcesConfig,
    t: Thresholds | Mapping[str, Any],
) -> CaseResult:
    name = case.parent.name + "/" + case.name
    meta = load_case(case)
    expected = load_expected("expected.yaml", case)
    predicted, report = predict(case, meta, rules=rules, sources=sources, t=t)
    result = compare_case(expected, predicted)
    result["method"] = report.get("method")
    problems = case_problems(result, limits(t)) + extra_problems(expected, predicted)
    return CaseResult(name, result, problems)


def run_all(
    root: Path = ROOT,
    *,
    rules: Rules | None = None,
    sources: SourcesConfig | None = None,
    t: Thresholds | Mapping[str, Any] | None = None,
) -> tuple[list[CaseResult], list[str]]:
    """Every case + the set-level problems (no case, mean boundary F1 below the limit)."""
    t = t if t is not None else thresholds()
    rules = rules or load_rules()
    sources = sources or load_sources()
    results = [run_case(c, rules=rules, sources=sources, t=t) for c in case_dirs(root)]
    overall = []
    if not results:
        overall.append("no parse golden case under " + str(root))
    f1s = [r.result["boundary"]["f1"] for r in results if r.result["boundary"]["f1"] is not None]
    if f1s:
        mean = round(statistics.fmean(f1s), 4)
        if mean < limits(t)["boundary_f1_min"]:
            overall.append(
                "mean boundary f1 " + str(mean) + " < " + str(limits(t)["boundary_f1_min"])
            )
    return results, overall


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(argv)
    results, overall = run_all(inside(args.root))
    for r in results:
        f1 = r.result["boundary"]["f1"]
        state = "FAIL" if r.problems else "ok"
        print(state, r.name, "f1=" + str(f1), "method=" + str(r.result["method"]))
        for p in r.problems:
            print("   ", p)
    for p in overall:
        print("FAIL", p)
    return 1 if overall or any(r.problems for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

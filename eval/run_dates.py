"""Date golden set against collect results (agent-docs/design/12-eval.md 4.3 · 4.4, EV-06).

    uv run python -m eval.run_dates --golden tests/golden/dates/dates_gold.csv \
        (--run-id <collect run_id> | --csv <result CSV>) [--ref-list FILE] \
        [--out FILE] [--save local|all] [--profile aws]

- Results: `rqa_common.collect_result.rows_for_run` (`--run-id`, registry) or a downloaded
  result CSV (`--csv`, 18 columns, the formula guard `'` is taken off guarded columns).
- Key `site_code`. A golden row with no result row: every scored field is a mismatch.
- Dates: per field (`enacted_date` · `effective_date` · `revised_date`) exact match; an empty
  golden value matches only an empty result; fields in `skip_fields` are skipped.
- `snippet_found`: the result `date_snippet` is in the raw file of the golden `raw_key` (read from
  S3). With `--csv` only no raw file is read: null.
- `check_needed`: golden `expected_check_needed` = result `check_needed` (empty = empty matches).
- `--ref-list`: `ref_enfc` · `diff_vs_ref` stay empty in this repository (4.4, D-016); the option
  is accepted for the 18-column contract and only noted in the summary.
- Output: a row table on stdout + `eval/out/{eval run_id}.json` (`--save all`: also
  `app.eval_run` / `app.eval_item` with `kind = dates` and the S3 copy).

Exit: 0 done · 2 bad usage / configuration.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from eval import golden as G
from eval import runinfo, store
from eval.sources import extract_text, text_contains
from rqa_common import collect_result as CR
from rqa_common import ids
from rqa_common.errors import ConfigError, InvalidError, RqaError

RawReader = Callable[[str], str | None]
MATCH, MISMATCH, SKIP = "match", "mismatch", "skip"


def read_result_csv(data: bytes) -> list[dict[str, str]]:
    """A result CSV (BOM, CRLF) -> rows; the leading `'` of the formula guard is removed."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    required = ("site_code", *CR.DATE_COLUMNS, "check_needed", "date_snippet")
    missing = [c for c in required if c not in (reader.fieldnames or [])]
    if missing:
        raise InvalidError("result CSV misses columns", hint=", ".join(missing))
    rows = []
    for row in reader:
        for col in CR.GUARDED_COLUMNS & set(row):
            value = row[col] or ""
            if value.startswith("'") and value[1:2] in CR.FORMULA_PREFIXES:
                row[col] = value[1:]
        rows.append(dict(row))
    return rows


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def compare_row(
    gold: Mapping[str, Any], result: Mapping[str, Any] | None, reader: RawReader | None
) -> dict[str, Any]:
    skipped = G.skip_fields(gold)
    fields = {}
    for f in G.DATE_FIELDS:
        if f in skipped:
            fields[f] = SKIP
        elif result is None:
            fields[f] = MISMATCH
        else:
            fields[f] = MATCH if _text(gold.get(f)) == _text(result.get(f)) else MISMATCH
    check = None if result is None else _text(result.get("check_needed"))
    snippet = "" if result is None else _text(result.get("date_snippet"))
    raw_key = _text(gold.get("raw_key"))
    found: bool | None = None
    if result is None:
        found = False if reader is not None else None
    elif reader is not None and snippet and raw_key:
        found = text_contains(snippet, reader(raw_key))
    scored = [v for v in fields.values() if v != SKIP]
    check_ok = check == _text(gold.get("expected_check_needed"))
    return {
        "site_code": gold["site_code"],
        "missing": result is None,
        "fields": fields,
        "expected": {f: _text(gold.get(f)) for f in G.DATE_FIELDS},
        "actual": {f: _text(result.get(f)) for f in G.DATE_FIELDS} if result else {},
        "expected_check_needed": _text(gold.get("expected_check_needed")),
        "check_needed": check,
        "check_needed_match": check_ok,
        "snippet_found": found,
        "row_exact": all(v == MATCH for v in scored),
    }


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    total = hits = 0
    for f in G.DATE_FIELDS:
        scored = [r for r in rows if r["fields"][f] != SKIP]
        n = sum(1 for r in scored if r["fields"][f] == MATCH)
        out[f + "_acc"] = _ratio(n, len(scored))
        total, hits = total + len(scored), hits + n
    snippets = [r for r in rows if r["snippet_found"] is not None]
    out.update(
        {
            "date_acc": _ratio(hits, total),
            "row_exact": _ratio(sum(1 for r in rows if r["row_exact"]), len(rows)),
            "check_needed_acc": _ratio(sum(1 for r in rows if r["check_needed_match"]), len(rows)),
            "snippet_found": _ratio(sum(1 for r in snippets if r["snippet_found"]), len(snippets)),
            "n_rows": len(rows),
            "n_missing": sum(1 for r in rows if r["missing"]),
            "denominators": {"fields": total, "rows": len(rows), "snippet": len(snippets)},
        }
    )
    return out


def evaluate(
    gold_rows: Sequence[Mapping[str, Any]],
    results: Sequence[Mapping[str, Any]],
    reader: RawReader | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    by_site: dict[str, Mapping[str, Any]] = {}
    for r in results:
        by_site.setdefault(str(r.get("site_code") or ""), r)
    rows = [compare_row(g, by_site.get(str(g["site_code"])), reader) for g in gold_rows]
    return rows, summarize(rows)


def table(rows: Sequence[Mapping[str, Any]]) -> str:
    def mark(value: Any) -> str:
        return {MATCH: "O", MISMATCH: "X", SKIP: "-", True: "O", False: "X", None: "."}[value]

    head = "site_code | enacted | effective | revised | check_needed | snippet"
    lines = [head, "-" * len(head)]
    for r in rows:
        cells = [r["site_code"]] + [mark(r["fields"][f]) for f in G.DATE_FIELDS]
        cells += [mark(r["check_needed_match"]), mark(r["snippet_found"])]
        lines.append(" | ".join(cells) + ("  (no result row)" if r["missing"] else ""))
    lines.append("O match · X mismatch · - skip_fields · . not checked")
    return "\n".join(lines) + "\n"


def result_record(
    run_id: str,
    gold: G.GoldFile,
    rows: list[dict[str, Any]],
    m: dict[str, Any],
    *,
    source: str,
    profile: str,
    ref_list: str | None,
) -> dict[str, Any]:
    items = [
        {
            "q_id": r["site_code"],
            "q_type": "dates",
            "expected": {**r["expected"], "check_needed": r["expected_check_needed"]},
            "actual": {**r["actual"], "check_needed": r["check_needed"]},
            "scores": {
                "fields": r["fields"],
                "check_needed_match": r["check_needed_match"],
                "snippet_found": r["snippet_found"],
                "missing": r["missing"],
            },
            "router_ok": None,
            "all_agencies_cited": None,
            "passed": r["row_exact"] and r["check_needed_match"],
        }
        for r in rows
    ]
    baseline = store.load_baseline(store.baseline_path("dates"))
    from eval.metrics import delta

    summary = {
        "metrics": m,
        "golden_sha": gold.sha,
        "results": source,
        "ref_list": "given; ref_enfc/diff_vs_ref stay empty (D-016)" if ref_list else None,
        "delta": delta(m, baseline, gold.sha),
        "status": "ok",
    }
    run = {
        "run_id": run_id,
        "ts": runinfo.utc_now().isoformat(),
        "git_sha": runinfo.git_sha(),
        "profile": profile,
        "models": {},
        "prompt_ver": {},
        "kind": "dates",
        "parser_version": None,
        "summary": summary,
    }
    return {"run": run, "items": items, "metrics": m}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.run_dates")
    p.add_argument("--golden", default="tests/golden/dates/dates_gold.csv")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--run-id", help="collect run_id (registry)")
    src.add_argument("--csv", help="downloaded result CSV")
    p.add_argument("--ref-list")
    p.add_argument("--out")
    p.add_argument("--save", choices=("local", "all"), default="local")
    p.add_argument("--profile", choices=("aws", "hybrid-kb"), default="aws")
    p.add_argument("--eval-run-id")
    return p


def _aws_results(run_id: str, profile: str) -> tuple[list[dict[str, Any]], RawReader, Any, Any]:
    from rqa_common.ports import runtime  # pragma: no cover - AWS only

    rt = runtime(profile)  # pragma: no cover
    if rt.registry is None or rt.object_store is None:  # pragma: no cover
        raise ConfigError("the profile needs registry and object_store adapters")
    rows = CR.rows_for_run(run_id, registry=rt.registry)  # pragma: no cover
    return rows, s3_reader(rt.object_store), rt.sql, rt.object_store  # pragma: no cover


def s3_reader(object_store: Any) -> RawReader:
    def read(key: str) -> str | None:
        try:
            return extract_text(object_store.get(key))
        except RqaError:
            return None

    return read


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path | None = None,
    out: Any = None,
    fetch: Callable[[str], tuple[list[dict[str, Any]], RawReader, Any, Any]] | None = None,
) -> int:
    """`fetch(collect_run_id) -> (rows, raw reader, logwriter Sql, object store)` replaces the
    AWS reads in tests."""
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        run_id = args.eval_run_id or runinfo.new_run_id("dates")
        if not ids.EVAL_RUN_ID_RE.match(run_id) or not run_id.startswith("eval-dates-"):
            raise InvalidError("--eval-run-id must look like eval-dates-YYYYMMDDTHHMMSSZ-<sha7>")
        gold = G.load_dates(args.golden, root)
        problems = [
            str(row.get("site_code")) + ": " + p
            for row in gold.rows
            for p in G.dates_format_problems(row)
        ]
        problems += ["duplicate site_code " + d for d in G.duplicate_ids(gold.rows, "site_code")]
        if problems:
            raise InvalidError("date golden format: " + "; ".join(problems[:5]))
        sql = s3 = None
        if args.csv:
            results: list[dict[str, Any]] = list(
                read_result_csv(G.inside(args.csv, root).read_bytes())
            )
            reader: RawReader | None = None
            source = "csv:" + Path(args.csv).name
        else:
            results, reader, sql, s3 = (fetch or (lambda r: _aws_results(r, args.profile)))(
                args.run_id
            )
            source = "run:" + args.run_id
        rows, m = evaluate(gold.rows, results, reader)
        result = result_record(
            run_id, gold, rows, m, source=source, profile=args.profile, ref_list=args.ref_list
        )
        save_all = args.save == "all"
        places = store.save(
            result, sql=sql if save_all else None, object_store=s3 if save_all else None
        )
        if args.out:
            places.append(str(runinfo.write_json(G.inside(args.out, root), result)))
    except RqaError as e:
        print("run_dates: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("run_dates: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    out.write(table(rows))
    keys = ("date_acc", "row_exact", "check_needed_acc", "snippet_found", "n_rows", "n_missing")
    out.write("run_dates: " + run_id + "  " + "  ".join(k + " " + str(m[k]) for k in keys) + "\n")
    for place in places:
        out.write("  -> " + place + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

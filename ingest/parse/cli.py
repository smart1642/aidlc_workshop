"""Local parse run (07-parse-ingest-kb.md 7.1 "로컬 파싱 CLI", P04).

    uv run --group parse python -m ingest.parse.cli FILE --source MFDS --doc-id MFDS-GMP-REG \
        [--out eval/out/parse] [--fetched-at 2026-12-01T09:00:00+09:00] [--file-name NAME] \
        [--no-kordoc] [--sources config/sources.yaml]

Writes `{out}/parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json`
and prints the version summary as JSON. No AWS and no network: the document row comes from
sources.yaml (when listed), `.rN` numbering has no other versions to compare. `--no-kordoc`
skips the Node engine (PDF falls back to pdfplumber, HWP / HWPX fail). FILE and --out must stay
inside the working folder.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rqa_common.config import parse_thresholds
from rqa_common.errors import RqaError
from rqa_common.s3keys import parsed_prefix

from .adapters.kordoc import sdk_engine
from .blocks import AdapterError
from .pipeline import ParseInput, ParseOutput, parse_document
from .rules import load_rules


def inside(path: Path, root: Path) -> Path:
    """`path` resolved; it must be inside `root` (AGENTS.md 2: input paths stay in the work dir)."""
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise SystemExit("path leaves the working folder: " + str(path))
    return resolved


def _no_kordoc(data: bytes) -> Any:
    raise AdapterError("kordoc", "disabled (--no-kordoc)")


def outputs(out: ParseOutput) -> dict[str, dict[str, Any]]:
    """File name -> document of one version (clauses.json only when the version did not fail)."""
    files: dict[str, dict[str, Any]] = {"report.json": out.report}
    if out.blocks_doc is not None:
        files["blocks.json"] = out.blocks_doc
    if out.clauses_doc is not None:
        files["clauses.json"] = out.clauses_doc
    return files


def dumps(doc: Any) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False) + "\n").encode("utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m ingest.parse.cli", description=__doc__.split("\n")[0]
    )
    ap.add_argument("file", type=Path)
    ap.add_argument("--source", required=True)
    ap.add_argument("--doc-id", required=True)
    ap.add_argument("--out", type=Path, default=Path("eval/out/parse"))
    ap.add_argument("--fetched-at", default=None, help="ISO time (default: now, UTC)")
    ap.add_argument("--file-name", default=None)
    ap.add_argument("--sources", type=Path, default=Path("config/sources.yaml"))
    ap.add_argument("--thresholds", type=Path, default=Path("config/thresholds.yaml"))
    ap.add_argument("--rules", type=Path, default=Path("config/clause_rules.yaml"))
    ap.add_argument("--no-kordoc", action="store_true")
    args = ap.parse_args(argv)

    cwd = Path.cwd()
    src = inside(args.file, cwd)
    out_dir = inside(args.out, cwd)
    try:
        from ingest.collect.config import load_sources

        sources = load_sources(inside(args.sources, cwd))
        doc_row = sources.doc(args.doc_id)
        if doc_row is not None and doc_row["source"] != args.source:
            raise SystemExit(args.doc_id + " belongs to source " + doc_row["source"])
        cfg = sources.doc_cfg(args.source, doc_row)
        thresholds = parse_thresholds(inside(args.thresholds, cwd).read_text(encoding="utf-8"))
        rules = load_rules(inside(args.rules, cwd))
        fetched = datetime.fromisoformat(args.fetched_at) if args.fetched_at else datetime.now(UTC)
        if fetched.tzinfo is None:
            raise SystemExit("--fetched-at needs a time zone offset")
        inp = ParseInput(
            data=src.read_bytes(),
            source=args.source,
            doc_id=args.doc_id,
            source_cfg=cfg,
            doc_row=doc_row,
            fetched_at=fetched,
            file_name=args.file_name or src.name,
        )
        result = parse_document(
            inp,
            rules=rules,
            thresholds=thresholds,
            kordoc_engine=_no_kordoc if args.no_kordoc else sdk_engine,
        )
        file_sha = inp.file_sha
        prefix = parsed_prefix(args.source, args.doc_id, file_sha, result.parser_version)
    except RqaError as e:
        print("error: " + e.message, file=sys.stderr)
        return 2
    target = out_dir / prefix
    target.mkdir(parents=True, exist_ok=True)
    for name, doc in outputs(result).items():
        (target / name).write_bytes(dumps(doc))
    summary = {
        "doc_id": args.doc_id,
        "source": args.source,
        "file_sha": file_sha,
        "version_id": result.version_id,
        "version_basis": result.version_basis,
        "parser_version": result.parser_version,
        "method": result.method,
        "clause_count": result.report["clause_count"],
        "status": result.status,
        "review_kinds": result.review_kinds,
        "problems": [list(p) for p in result.problems],
        "out": str(target),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 1 if result.status == "failed" else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

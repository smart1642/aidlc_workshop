"""Golden answer documents -> config/golden_docs.csv (06-collect-dates.md 2.1 · 4.4, D-031).

    python eval/golden_docs.py --golden inputs/golden/v0.1/sample_list_v0.1.csv \
        --input config/targets_public.csv --out config/golden_docs.csv

Rows of the input list whose site_code has `in_golden = Y` in the received golden sample list,
in input row order, with the 11 input columns only. Same file format as config/s1_sample.csv
(UTF-8 with BOM, LF, minimal quoting). Deterministic: no randomness, no dates.
Only the standard library.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from collections.abc import Sequence
from pathlib import Path

INPUT_COLUMNS = (
    "site_code",
    "url",
    "source",
    "stratum",
    "category",
    "title",
    "kind",
    "doc_type",
    "fetch",
    "dup_of",
    "note",
)
GOLDEN_FLAG = "Y"


class GoldenError(ValueError):
    """A golden code that is not in the input list, or a file without the needed columns."""


def _read(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"), newline=""))
    return list(reader.fieldnames or []), [dict(r) for r in reader]


def golden_codes(rows: Sequence[dict[str, str]]) -> set[str]:
    """site_code of every `in_golden = Y` row (spaces and case of the flag ignored)."""
    return {r["site_code"] for r in rows if r.get("in_golden", "").strip().upper() == GOLDEN_FLAG}


def select(targets: Sequence[dict[str, str]], codes: set[str]) -> list[dict[str, str]]:
    """Input rows of the codes, in input order. Every code must be in the input."""
    known = {r["site_code"] for r in targets}
    missing = sorted(codes - known)
    if missing:
        raise GoldenError("golden codes not in the input list: " + ", ".join(missing))
    return [r for r in targets if r["site_code"] in codes]


def to_csv(rows: Sequence[dict[str, str]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(INPUT_COLUMNS)
    for row in rows:
        writer.writerow([row.get(c, "") for c in INPUT_COLUMNS])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def build(golden: Path, targets: Path) -> bytes:
    g_cols, g_rows = _read(golden)
    if "site_code" not in g_cols or "in_golden" not in g_cols:
        raise GoldenError(golden.name + ": needs columns site_code and in_golden")
    t_cols, t_rows = _read(targets)
    missing = [c for c in INPUT_COLUMNS if c not in t_cols]
    if missing:
        raise GoldenError(targets.name + ": misses columns " + ", ".join(missing))
    return to_csv(select(t_rows, golden_codes(g_rows)))


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--golden", type=Path, default=Path("inputs/golden/v0.1/sample_list_v0.1.csv"))
    ap.add_argument(
        "--input", "--in", dest="input", type=Path, default=Path("config/targets_public.csv")
    )
    ap.add_argument("--out", type=Path, help="output CSV (default: stdout)")
    args = ap.parse_args(argv)
    try:
        data = build(args.golden, args.input)
    except (GoldenError, OSError, KeyError) as e:
        print("golden_docs: " + str(e), file=sys.stderr)
        return 2
    if args.out:
        args.out.write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
    print("golden_docs: " + str(data.count(b"\n") - 1) + " rows", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

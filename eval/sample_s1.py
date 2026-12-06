"""Stratified sample of the input list (06-collect-dates.md 4, D-031, D-033).

    python eval/sample_s1.py --input config/targets_public.csv --must config/s1_must.csv \
        --out config/s1_sample.csv

Rules (06-collect-dates.md 4.2, numbers below are the rule numbers there):

1. strata in the order they first appear in the input;
2. population = rows of the stratum with an empty `dup_of`, sorted by (site_code, url);
3. equal interval: all rows when n <= k, else i = floor(n/k/2 + j*n/k) for j = 0..k-1;
4. stratum OTHER: the first population row of each source (sources in input order);
5. must rows (per stratum, in site_code order): an already picked row only becomes `must`;
   otherwise it replaces the remaining `equal_interval` row nearest to it by index in the whole
   sorted stratum (dup rows included), ties to the smaller index; a replaced slot is not reused;
6. swap rows after rule 5;
7. errors: more must rows than picks in a stratum, empty stratum/source, unknown site_code;
8. output: strata in rule 1 order, rows in input order, the input columns + pick + pick_reason,
   UTF-8 with BOM, LF line ends, minimal quoting, LF after the last line;
9. a summary per stratum on stdout; 10. no randomness: same input and arguments, same bytes.

Only the standard library (runs as `python eval/sample_s1.py` without the workspace), except
`--sources`, which needs PyYAML.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

OTHER = "OTHER"
OTHER_REASON = "곳(출처)마다 1건"
PICK_EQUAL = "equal_interval"
PICK_MUST = "must"
PICK_SWAP = "swap"
REQUIRED_COLUMNS = ("site_code", "url", "source", "stratum", "dup_of")
DOMESTIC = "국내"


class SampleError(ValueError):
    """Input that the rules refuse (rule 7). The message names the row."""


@dataclass
class Pick:
    row_no: int  # position in the input (0-based)
    pick: str
    reason: str = ""


@dataclass
class Sample:
    columns: list[str]
    rows: list[dict[str, str]]
    picks: dict[str, list[Pick]] = field(default_factory=dict)  # stratum -> picks
    strata: list[str] = field(default_factory=list)
    sizes: dict[str, tuple[int, int]] = field(default_factory=dict)  # stratum -> (n, k)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """UTF-8 (BOM allowed). Returns the header and the rows."""
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    columns = list(reader.fieldnames or [])
    return columns, [dict(row) for row in reader]


def _sort_key(row: dict[str, str]) -> tuple[str, str]:
    return (row["site_code"], row["url"])


def equal_interval(n: int, k: int) -> list[int]:
    """Rule 3: indices of the picked rows in a sorted population of size n."""
    if k < 1:
        raise SampleError("--per-site must be at least 1")
    if n <= k:
        return list(range(n))
    return [int(n / k / 2 + j * n / k) for j in range(k)]


def _check_rows(columns: Sequence[str], rows: Sequence[dict[str, str]]) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in columns]
    if missing:
        raise SampleError("input misses columns: " + ", ".join(missing))
    seen: set[str] = set()
    for no, row in enumerate(rows, start=2):
        if not row["stratum"] or not row["source"]:
            raise SampleError("line " + str(no) + ": empty stratum or source")
        if row["site_code"] in seen:
            raise SampleError("line " + str(no) + ": duplicate site_code " + row["site_code"])
        seen.add(row["site_code"])


def _first_seen(values: Sequence[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        if value not in out:
            out.append(value)
    return out


def _base_picks(
    rows: list[dict[str, str]], stratum: str, k: int, other_per_source: int
) -> tuple[list[Pick], int]:
    members = [i for i, r in enumerate(rows) if r["stratum"] == stratum]
    population = sorted(
        (i for i in members if not rows[i]["dup_of"]), key=lambda i: _sort_key(rows[i])
    )
    if stratum != OTHER:
        return [Pick(population[i], PICK_EQUAL) for i in equal_interval(len(population), k)], len(
            population
        )
    if other_per_source != 1:
        raise SampleError("--other-per-source supports 1 only")
    picks = []
    for source in _first_seen([rows[i]["source"] for i in members]):
        firsts = [i for i in population if rows[i]["source"] == source]
        if firsts:
            picks.append(Pick(firsts[0], PICK_EQUAL, OTHER_REASON))
    return picks, len(population)


def _apply_must(
    rows: list[dict[str, str]],
    stratum: str,
    picks: list[Pick],
    must: dict[str, str],
    row_of: dict[str, int],
) -> None:
    order = sorted(
        (i for i, r in enumerate(rows) if r["stratum"] == stratum), key=lambda i: _sort_key(rows[i])
    )
    index = {row_no: pos for pos, row_no in enumerate(order)}
    codes = sorted(c for c in must if rows[row_of[c]]["stratum"] == stratum)
    if len(codes) > len(picks):
        raise SampleError(
            "stratum "
            + stratum
            + ": "
            + str(len(codes))
            + " must rows but only "
            + str(len(picks))
            + " picks (run without --must or raise --per-site)"
        )
    for code in codes:
        target = row_of[code]
        hit = next((p for p in picks if p.row_no == target), None)
        if hit is not None:
            hit.pick, hit.reason = PICK_MUST, must[code]
            continue
        # The count check above leaves at least one equal_interval slot here.
        free = [p for p in picks if p.pick == PICK_EQUAL]
        best = min(free, key=lambda p: (abs(index[p.row_no] - index[target]), index[p.row_no]))
        best.row_no, best.pick, best.reason = target, PICK_MUST, must[code]


def _apply_swaps(
    rows: list[dict[str, str]],
    picks: dict[str, list[Pick]],
    swaps: list[dict[str, str]],
    row_of: dict[str, int],
) -> None:
    for no, swap in enumerate(swaps, start=2):
        out_code, in_code = swap.get("out_site_code", ""), swap.get("in_site_code", "")
        if out_code not in row_of or in_code not in row_of:
            raise SampleError("swap line " + str(no) + ": unknown site_code")
        out_no, in_no = row_of[out_code], row_of[in_code]
        stratum = rows[out_no]["stratum"]
        if rows[in_no]["stratum"] != stratum:
            raise SampleError("swap line " + str(no) + ": in_site_code is not in the same stratum")
        slot = next((p for p in picks[stratum] if p.row_no == out_no), None)
        if slot is None:
            raise SampleError("swap line " + str(no) + ": out_site_code is not in the sample")
        if any(p.row_no == in_no for p in picks[stratum]):
            raise SampleError("swap line " + str(no) + ": in_site_code is already in the sample")
        slot.row_no, slot.pick, slot.reason = in_no, PICK_SWAP, swap.get("reason", "")


def draw(
    columns: list[str],
    rows: list[dict[str, str]],
    *,
    per_site: int = 6,
    other_per_source: int = 1,
    must: dict[str, str] | None = None,
    swaps: list[dict[str, str]] | None = None,
) -> Sample:
    """Rules 1~7 on rows already read. Pure: no file access."""
    _check_rows(columns, rows)
    must = dict(must or {})
    row_of = {r["site_code"]: i for i, r in enumerate(rows)}
    unknown = sorted(set(must) - set(row_of))
    if unknown:
        raise SampleError("must rows with unknown site_code: " + ", ".join(unknown))
    sample = Sample(columns=list(columns), rows=rows)
    sample.strata = _first_seen([r["stratum"] for r in rows])
    for stratum in sample.strata:
        picks, n = _base_picks(rows, stratum, per_site, other_per_source)
        _apply_must(rows, stratum, picks, must, row_of)
        sample.picks[stratum] = picks
        sample.sizes[stratum] = (n, per_site if stratum != OTHER else len(picks))
    _apply_swaps(rows, sample.picks, list(swaps or []), row_of)
    return sample


def to_csv(sample: Sample) -> bytes:
    """Rule 8: bytes of the output file."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([*sample.columns, "pick", "pick_reason"])
    for stratum in sample.strata:
        for p in sorted(sample.picks[stratum], key=lambda p: p.row_no):
            row = sample.rows[p.row_no]
            writer.writerow([*(row.get(c, "") for c in sample.columns), p.pick, p.reason])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def summary(sample: Sample) -> str:
    """Rule 9: n, k and picks per stratum, the total and domestic / foreign counts."""
    lines = ["stratum\tn\tk\tpicked"]
    total = domestic = 0
    for stratum in sample.strata:
        n, k = sample.sizes[stratum]
        picks = sample.picks[stratum]
        total += len(picks)
        domestic += sum(1 for p in picks if sample.rows[p.row_no].get("category") == DOMESTIC)
        lines.append(stratum + "\t" + str(n) + "\t" + str(k) + "\t" + str(len(picks)))
    lines.append(
        "total\t"
        + str(total)
        + " (국내 "
        + str(domestic)
        + " · 해외 "
        + str(total - domestic)
        + ")"
    )
    return "\n".join(lines)


def read_must(path: Path) -> dict[str, str]:
    columns, rows = read_csv(path)
    if columns[:2] != ["site_code", "reason"]:
        raise SampleError(path.name + ": columns must be site_code, reason")
    return {r["site_code"]: r["reason"] for r in rows}


def read_swaps(path: Path) -> list[dict[str, str]]:
    columns, rows = read_csv(path)
    if columns[:3] != ["out_site_code", "in_site_code", "reason"]:
        raise SampleError(path.name + ": columns must be out_site_code, in_site_code, reason")
    return rows


def check_sources(rows: Sequence[dict[str, str]], sources_yaml: Path) -> None:
    """`--sources`: every row's site_code matches its source row's site_code_pattern."""
    import yaml  # optional: only this flag needs PyYAML

    data = yaml.safe_load(sources_yaml.read_text(encoding="utf-8"))
    patterns = {s["source"]: s for s in data.get("sources", [])}
    for row in rows:
        src = patterns.get(row["source"])
        if src is None:
            raise SampleError(
                row["site_code"] + ": source " + row["source"] + " not in sources.yaml"
            )
        if "site_codes" in src:
            ok = row["site_code"] in src["site_codes"]
        else:
            ok = re.search(src["site_code_pattern"], row["site_code"]) is not None
        if not ok:
            raise SampleError(row["site_code"] + ": does not match source " + row["source"])


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--input", "--in", dest="input", required=True, type=Path)
    ap.add_argument("--per-site", type=int, default=6)
    ap.add_argument("--other-per-source", type=int, default=1)
    ap.add_argument("--must", type=Path)
    ap.add_argument("--swap", type=Path)
    ap.add_argument("--sources", type=Path)
    ap.add_argument("--out", type=Path, help="output CSV (default: stdout)")
    args = ap.parse_args(argv)
    try:
        columns, rows = read_csv(args.input)
        if args.sources:
            check_sources(rows, args.sources)
        sample = draw(
            columns,
            rows,
            per_site=args.per_site,
            other_per_source=args.other_per_source,
            must=read_must(args.must) if args.must else None,
            swaps=read_swaps(args.swap) if args.swap else None,
        )
    except (SampleError, OSError, KeyError) as e:
        print("sample_s1: " + str(e), file=sys.stderr)
        return 2
    data = to_csv(sample)
    if args.out:
        args.out.write_bytes(data)
        print(summary(sample))
    else:
        sys.stdout.buffer.write(data)
        print(summary(sample), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

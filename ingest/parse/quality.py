"""Quality checks and report.json (07-parse-ingest-kb.md 6.2 · 7, contracts/report.schema.json).

| check | rule (config/thresholds.yaml `parse.*`) | review |
| --- | --- | --- |
| clause count | outside expected ± clause_count_tolerance | parse_below (still loaded) |
| clause drop | below expected * clause_drop_ratio, or 0 | rules_mismatch, not loaded |
| baseline | the Q07 fallback split (`method: baseline`, 07 15) | rules_mismatch, loaded (D-040) |
| numbering | skipped or duplicated numbers | parse_below |
| empty clause | body without characters | parse_below |
| coverage | page word multiset of blocks vs the clauses covering that page | parse_below |
| tables | a table whose rows have different widths | table_mismatch |
| scan pages | scan pages without a Textract result (Q06: `ocr_pages` covers them) | parse_below |
| keys / schemas | invalid or duplicate key, schema failure | parse_below, the version fails |

Coverage words: NFKC, split on white space, punctuation and symbols removed. The block side
leaves out header_footer blocks, the splitter's known blocks (old 부칙) and blocks matching
`parse.known_gaps`; their words are `coverage.known`. The clause side is the body (placeholders
removed) + table text + the headings kept in section_path (title_words). `missing` is the sum of
the page differences; `moved` is the part of it found in clauses of other pages.

`length` uses the 11.3 estimate (Hangul / Han characters + ceil(other characters / 4)); `pieces`
is the estimated number of curated pieces (ceil(tokens / curated.piece_max_tokens) per clause).
"""

from __future__ import annotations

import math
import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from rqa_common.enums import ReviewKind
from rqa_common.schemas import schema_version_of

from .blocks import read_table, strip_tags, table_shape
from .split import SplitResult

REPORT_SCHEMA_VERSION = schema_version_of("report.schema.json")
_PLACEHOLDER_RE = re.compile(r"\[표 \d+\]")


@dataclass
class Quality:
    report: dict[str, Any]
    problems: list[tuple[str, str]] = field(default_factory=list)  # (review kind, reason)
    loadable: bool = True  # False: rules_mismatch (D-040) or a failed version


def words(text: str) -> list[str]:
    out = []
    for raw in unicodedata.normalize("NFKC", text).split():
        word = "".join(ch for ch in raw if unicodedata.category(ch)[0] not in "PS")
        if word:
            out.append(word)
    return out


def tokens(text: str) -> int:
    """07 11.3 estimate: Hangul / Han characters + ceil(other non-space characters / 4)."""
    cjk = other = 0
    for ch in text:
        if ch.isspace():
            continue
        name = unicodedata.name(ch, "")
        if name.startswith(("HANGUL", "CJK UNIFIED", "CJK COMPATIBILITY IDEOGRAPH")):
            cjk += 1
        else:
            other += 1
    return cjk + math.ceil(other / 4)


def _percentile(values: Sequence[int], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    k = (len(ordered) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return round(float(ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)), 1)


def _block_words(block: Mapping[str, Any]) -> list[str]:
    if block["type"] == "table" and block.get("table"):
        return words(strip_tags(block["table"]))
    return words(block["text"])


def coverage(
    blocks: Iterable[Mapping[str, Any]],
    split_result: SplitResult,
    *,
    known_gaps: Sequence[str] = (),
    page_min: float = 0.98,
) -> dict[str, Any]:
    gaps = [re.compile(p) for p in known_gaps]
    known_ids = set(split_result.known_block_ids)
    by_page: dict[int, Counter[str]] = {}
    known = 0
    for b in blocks:
        ws = _block_words(b)
        if (
            b["type"] == "header_footer"
            or b["block_id"] in known_ids
            or any(g.search(b["text"]) for g in gaps)
        ):
            known += len(ws)
            continue
        by_page.setdefault(int(b.get("page") or 1), Counter()).update(ws)
    clause_words: list[tuple[set[int], Counter[str]]] = []
    for d in split_result.drafts:
        c: Counter[str] = Counter(words(_PLACEHOLDER_RE.sub(" ", d.text)))
        for t in d.tables:
            c.update(words(strip_tags(t)))
        for t in d.title_words:
            c.update(words(t))
        clause_words.append((set(d.pages or [1]), c))
    missing = moved = 0
    pages_low: list[int] = []
    for page, want in sorted(by_page.items()):
        here: Counter[str] = Counter()
        other: Counter[str] = Counter()
        for pages, c in clause_words:
            (here if page in pages else other).update(c)
        diff = want - here
        lost = sum(diff.values())
        missing += lost
        moved += sum(min(n, other[w]) for w, n in diff.items())
        total = sum(want.values())
        if total and 1 - lost / total < page_min:
            pages_low.append(page)
    return {"pages_low": pages_low, "missing": missing, "moved": moved, "known": known}


def table_stats(split_result: SplitResult) -> dict[str, int]:
    count = merged = mismatch = 0
    for d in split_result.drafts:
        for t in d.tables:
            m, bad = table_shape(read_table(t))
            count += 1
            merged += int(m)
            mismatch += int(bad)
    return {"count": count, "merged": merged, "row_col_mismatch": mismatch}


def length_stats(split_result: SplitResult, piece_max_tokens: int) -> dict[str, Any]:
    counts = [tokens(d.text) for d in split_result.drafts]
    pieces = sum(max(1, math.ceil(n / piece_max_tokens)) for n in counts)
    return {
        "median_tokens": float(statistics.median(counts)) if counts else 0.0,
        "p95_tokens": _percentile(counts, 0.95),
        "pieces": pieces,
    }


def evaluate(
    *,
    doc_id: str,
    version_id: str,
    parser_version: str,
    blocks: Sequence[Mapping[str, Any]],
    split_result: SplitResult,
    expected_clauses: int | None,
    thresholds: Mapping[str, Any],
    scan_pages: Sequence[int] = (),
    ocr_pages: Sequence[int] = (),
    compared_table: Mapping[str, Any] | None = None,
    blocks_ok: bool = True,
    clauses_ok: bool = True,
    extra_problems: Iterable[tuple[str, str]] = (),
) -> Quality:
    """report.json + the review problems of one version. `thresholds` = the flat
    `{area}.{name}` view (rqa_common.config.Thresholds)."""

    def t(key: str, default: Any) -> Any:
        return thresholds.get(key, default)

    piece_max = int(t("curated.piece_max_tokens", 1500))
    res = split_result
    problems: list[tuple[str, str]] = [*res.problems, *extra_problems]
    loadable = True
    count = len(res.drafts)

    drop = float(t("parse.clause_drop_ratio", 0.5))
    tol = float(t("parse.clause_count_tolerance", 0.10))
    if res.method == "baseline":  # 07 15: loaded, kept in review (D-040)
        problems.append((ReviewKind.RULES_MISMATCH.value, "baseline"))
    elif count == 0 or (expected_clauses and count < expected_clauses * drop):
        problems.append((ReviewKind.RULES_MISMATCH.value, "clause_drop"))
        loadable = False
    elif expected_clauses and abs(count - expected_clauses) > expected_clauses * tol:
        problems.append((ReviewKind.PARSE_BELOW.value, "clause_count"))

    if res.skipped or res.duplicated:
        problems.append((ReviewKind.PARSE_BELOW.value, "numbering"))
    if res.duplicated:
        problems.append((ReviewKind.PARSE_BELOW.value, "duplicate_key"))
        clauses_ok = False
    if res.invalid_keys:
        problems.append((ReviewKind.PARSE_BELOW.value, "invalid_key"))
        clauses_ok = False
    empty = sum(1 for d in res.drafts if not d.text.strip() and not d.tables)
    if empty:
        problems.append((ReviewKind.PARSE_BELOW.value, "empty_clauses"))
    cov = coverage(
        blocks,
        res,
        known_gaps=t("parse.known_gaps", None) or (),
        page_min=float(t("parse.coverage_page_min", 0.98)),
    )
    if cov["missing"]:
        problems.append((ReviewKind.PARSE_BELOW.value, "coverage"))
    tables = table_stats(res)
    if tables["row_col_mismatch"]:
        problems.append((ReviewKind.TABLE_MISMATCH.value, "row_col_mismatch"))
    if set(scan_pages) - set(ocr_pages):  # scan pages Textract did not read (Q06)
        problems.append((ReviewKind.PARSE_BELOW.value, "scan_pages"))
    if not blocks_ok:
        problems.append((ReviewKind.PARSE_BELOW.value, "blocks_schema"))
    if not (blocks_ok and clauses_ok):
        loadable = False

    problems = list(dict.fromkeys(problems))
    kinds = list(dict.fromkeys(k for k, _ in problems))
    report: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "doc_id": doc_id,
        "version_id": version_id,
        "parser_version": parser_version,
        "method": res.method,
        "clause_count": count,
        "expected_clauses": expected_clauses,
        "numbering": {"skipped": res.skipped, "duplicated": res.duplicated},
        "empty_clauses": empty,
        "coverage": cov,
        "length": length_stats(res, piece_max),
        "tables": tables,
        "scan_pages": list(scan_pages),
        **({"compared_table": dict(compared_table)} if compared_table else {}),
        "schema_ok": {"blocks": blocks_ok, "clauses": clauses_ok},
        "verdict": "review" if problems else "ok",
        "review_kinds": kinds,
    }
    return Quality(report, problems, loadable)

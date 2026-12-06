"""Received golden set v0.1 -> repository format (12-eval.md 3.2 · 3.3 · 3.6, D-069).

    uv run python -m eval.convert_v01 [--src inputs/golden/v0.1]
        [--qa-out tests/golden/qa/qa_gold.jsonl] [--dates-out tests/golden/dates/dates_gold.csv]

Rules (3.6): the received files are never changed; answers, quotes and dates are copied as they
are, never made or edited; a field with no counterpart stays empty / null and every item starts
as `status: draft`; values of another scheme go through the tables of 3.2 · 3.3 and the received
value is kept in a preserved field; the output is byte-identical on a re-run (fixed field order,
`qid` / `site_code` order); an existing output file stops the run (a person may have edited it).

Lookups use the repository config only: `config/targets_public.csv` (url, kind of a site code)
and the document rows of `config/sources.yaml` (`doc_id` of a site code; a site code without a
document row is its own temporary `doc_id`, 06-collect-dates.md 4).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from eval.golden import DATE_FIELDS, DATES_COLUMNS, inside
from rqa_common.errors import ConfigError, RqaError

SRC = "inputs/golden/v0.1"
QA_FILE = "qa_gold_v0.1.jsonl"
DATES_FILE = "dates_gold_v0.1.csv"
TARGETS = "config/targets_public.csv"
SOURCES = "config/sources.yaml"

# 3.2 type table (D-069): received `type` -> repository `type`; the received value goes to subtype.
TYPE_MAP = {
    "number": "clause_search",
    "definition": "clause_search",
    "list": "clause_search",
    "compare": "agency_compare",
    "version": "revision_history",
    "refuse": "no_answer",
}
# Golden G19 asks for a version that does not exist: a false premise, not a no_answer (D-069).
FALSE_PREMISE = {"G19"}
# Quotes taken from a document that is not the one the code's target URL points to (the ICH Q1
# consolidated PDF). The list is the session tally of 12-eval.md 3.2; a person reviews it (H-36).
DOC_NOT_IN_TARGETS = {"G05", "G19"}
NOTE_DOC_NOT_IN_TARGETS = "gold_doc_not_in_targets"
# Sections that are not a clause (screen header, law header, document history ...): `doc_meta`.
DOC_META_SECTIONS = ("Document History", "Current effective version", "화면 머리글", "법령 머리글")
_CODE_RE = re.compile(r"^PUB-((?:OTH-[A-Z]{2,5})|[A-Z]+)-\d{3}$")
_YEAR_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")

QA_ORDER = (
    "qid",
    "type",
    "subtype",
    "agency",
    "as_of",
    "q_ko",
    "q_en",
    "gold",
    "alt_gold",
    "reference_answer",
    "expected_facts",
    "split",
    "status",
    "codes",
    "demo",
    "note",
    "checked_at",
    "src_verified",
)
GOLD_ORDER = ("doc", "clause_key", "page", "quote", "locator", "section", "url", "code")
# Preserved date columns (3.3): `status` is renamed src_status, `규정명` is renamed title.
DATES_KEPT = (
    "site",
    "title",
    "version",
    "src_status",
    "history",
    "basis",
    "source_url",
    "src_verified",
)
DATES_OUT_COLUMNS = DATES_COLUMNS + DATES_KEPT


def agency_of(code: str) -> str:
    m = _CODE_RE.match(code)
    if not m:
        raise ConfigError("not a PUB site code: " + repr(code))
    return m.group(1)


def read_targets(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {row["site_code"]: row for row in csv.DictReader(f)}


def read_doc_ids(path: Path) -> dict[str, str]:
    """site_code -> doc_id from the document rows (a `version_of` row maps to its parent)."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = {}
    for doc in data.get("docs") or []:
        code = doc.get("site_code")
        if code:
            out[str(code)] = str(doc.get("version_of") or doc["doc_id"])
    return out


def doc_id_for(code: str, targets: Mapping[str, Any], doc_ids: Mapping[str, str]) -> str | None:
    if code in doc_ids:
        return doc_ids[code]
    return code if code in targets else None


def _locator(section: str) -> str:
    return "doc_meta" if section.startswith(DOC_META_SECTIONS) else "clause"


def _gold(
    qid: str, g: Mapping[str, Any], targets: Mapping[str, Any], doc_ids: Mapping[str, str]
) -> dict[str, Any]:
    code = str(g.get("code") or "")
    section = str(g.get("section") or "")
    doc = None if qid in DOC_NOT_IN_TARGETS else doc_id_for(code, targets, doc_ids)
    out: dict[str, Any] = {
        "doc": doc,
        "clause_key": None,  # filled by a person after parsing (H-36); never guessed
        "page": g.get("page"),
        "quote": g["quote"],
        "locator": _locator(section),
        "section": section,
        "url": str(g.get("url") or ""),
        "code": code,
    }
    return {k: out[k] for k in GOLD_ORDER}


def _splits(items: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """1.1 draft rule: per type in qid order every 3rd item is `test`; demo items stay `dev`."""
    out: dict[str, str] = {}
    seen: dict[str, int] = {}
    for item in sorted(items, key=lambda i: str(i["qid"])):
        n = seen[item["type"]] = seen.get(item["type"], 0) + 1
        out[item["qid"]] = "test" if n % 3 == 0 and not item.get("demo") else "dev"
    return out


def convert_qa(
    lines: Sequence[Mapping[str, Any]], targets: Mapping[str, Any], doc_ids: Mapping[str, str]
) -> list[dict[str, Any]]:
    items = []
    for src in sorted(lines, key=lambda i: str(i["qid"])):
        qid = str(src["qid"])
        received = str(src["type"])
        if received not in TYPE_MAP:
            raise ConfigError(qid + ": unknown v0.1 type " + repr(received))
        if qid in FALSE_PREMISE:
            qtype, subtype = "revision_history", "false_premise"
        else:
            qtype, subtype = TYPE_MAP[received], received
        codes = [str(c) for c in src.get("codes") or []]
        agency = list(dict.fromkeys(agency_of(c) for c in codes))
        note = str(src.get("note") or "")
        if qid in DOC_NOT_IN_TARGETS:
            note = NOTE_DOC_NOT_IN_TARGETS + (" | " + note if note else "")
        item: dict[str, Any] = {
            "qid": qid,
            "type": qtype,
            "subtype": subtype,
            "agency": agency,
            "as_of": src.get("checked_at") if received == "version" else None,
            "q_ko": src["q_ko"],
            "q_en": src["q_en"],
            "gold": [_gold(qid, g, targets, doc_ids) for g in src.get("gold") or []],
            "alt_gold": [],
            "reference_answer": str(src.get("answer") or ""),
            "expected_facts": [],
            "split": "",
            "status": "draft",
            "codes": codes,
            "demo": bool(src.get("demo")),
            "note": note,
            "checked_at": str(src.get("checked_at") or ""),
            "src_verified": str(src.get("verified") or ""),
        }
        if qtype == "no_answer":
            item["gold"] = []
        items.append(item)
    splits = _splits(items)
    for item in items:
        item["split"] = splits[item["qid"]]
    return [{k: item[k] for k in QA_ORDER} for item in items]


def qa_bytes(items: Sequence[Mapping[str, Any]]) -> bytes:
    return "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items).encode("utf-8")


def convert_dates(
    rows: Sequence[Mapping[str, str]], targets: Mapping[str, Mapping[str, str]]
) -> list[dict[str, str]]:
    received = {
        "enacted_date": "enacted_or_first",
        "effective_date": "effective",
        "revised_date": "revised_or_published",
    }
    out = []
    for src in sorted(rows, key=lambda r: r["site_code"]):
        code = src["site_code"]
        target = targets.get(code) or {}
        values = {f: str(src.get(received[f]) or "") for f in DATE_FIELDS}
        if src.get("verified") == "draft":
            skip = list(DATE_FIELDS)
        else:
            skip = [f for f in DATE_FIELDS if _YEAR_MONTH_RE.match(values[f])]
        row = {
            "site_code": code,
            "url": str(target.get("url") or ""),
            "kind": str(target.get("kind") or ""),
            **values,
            "skip_fields": ";".join(skip),
            "expected_check_needed": "",
            "snippet": "",
            "raw_key": "",
            "annotator": "owner",
            "checked_at": str(src.get("checked_at") or ""),
            "note": "",
            "site": str(src.get("site") or ""),
            "title": str(src.get("규정명") or ""),
            "version": str(src.get("version") or ""),
            "src_status": str(src.get("status") or ""),
            "history": str(src.get("history") or ""),
            "basis": str(src.get("basis") or ""),
            "source_url": str(src.get("source_url") or ""),
            "src_verified": str(src.get("verified") or ""),
        }
        out.append({c: row[c] for c in DATES_OUT_COLUMNS})
    return out


def dates_bytes(rows: Sequence[Mapping[str, str]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(DATES_OUT_COLUMNS)
    for row in rows:
        writer.writerow([row[c] for c in DATES_OUT_COLUMNS])
    return buf.getvalue().encode("utf-8")


def _write_new(path: Path, data: bytes) -> None:
    if path.exists():
        raise ConfigError(
            str(path) + " already exists: a person may have edited it (12-eval.md 3.6 rule 8)",
            hint="remove it on purpose or pass another --qa-out / --dates-out",
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.convert_v01")
    parser.add_argument("--src", default=SRC, help="received golden folder (read only)")
    parser.add_argument("--qa-out", default="tests/golden/qa/qa_gold.jsonl")
    parser.add_argument("--dates-out", default="tests/golden/dates/dates_gold.csv")
    parser.add_argument("--targets", default=TARGETS)
    parser.add_argument("--sources", default=SOURCES)
    args = parser.parse_args(argv)
    try:
        src = inside(args.src, root)
        targets = read_targets(inside(args.targets, root))
        doc_ids = read_doc_ids(inside(args.sources, root))
        lines = [
            json.loads(line)
            for line in (src / QA_FILE).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        with (src / DATES_FILE).open(encoding="utf-8-sig", newline="") as f:
            date_rows = list(csv.DictReader(f))
        qa = qa_bytes(convert_qa(lines, targets, doc_ids))
        dates = dates_bytes(convert_dates(date_rows, targets))
        qa_out, dates_out = inside(args.qa_out, root), inside(args.dates_out, root)
        _write_new(qa_out, qa)
        _write_new(dates_out, dates)
    except RqaError as e:
        print("convert_v01: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as e:
        print("convert_v01: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    print("convert_v01: " + str(len(lines)) + " Q&A items -> " + args.qa_out)
    print("convert_v01: " + str(len(date_rows)) + " date rows -> " + args.dates_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

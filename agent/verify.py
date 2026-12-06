"""Citation check (09-retrieval-agent.md 5.1 · 5.3, GR-24 · GR-30, D-055 · D-062).

`verify(compose, returned, cache, ...)` runs the 7 steps and never calls a model:

1. the cited clause_ver_id is in `returned`;
2. version valid on its path: final (draft only with include_draft); search / get_clause paths
   also need `valid_from <= as_of < valid_to` for that call's as_of; revision_chain paths do not
   check the window; one passing path is enough;
3. `norm(quote)` is inside `norm(text)` (or the text of `text_html`); at least 8 characters
   without spaces;
4. numbers in the answer (`[n]`): citations not used are dropped silently; a number without a
   remaining citation asks for one recompose (`need_recompose`), after that `cannot_answer`;
5. no citation left -> `cannot_answer` (the reason is chosen by the flow, 5.2);
6. display fields from the cache (`meta.clause` values, never the model's);
7. `confidence` = the best path score of the cited clauses ([0, 1] else None).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from agent.sanitize import html_text, norm
from agent.state import ReturnedEntry
from rqa_common.codes import extract_codes

N_RE = re.compile(r"\[(\d{1,2})\]")
MIN_QUOTE_CHARS = 8
DISPLAY_FIELDS = (
    "clause_key",
    "version_id",
    "version_label",
    "valid_from",
    "valid_to",
    "published_at",
    "effective_override",
    "version_basis",
    "doc_status",
    "source_url",
    "text_sha",
    "trust",
    "agency",
    "section_path",
)
_SENTENCE_RE = re.compile(r"(?<=[.!?。다])\s+(?!\[\d)|\n+")
_NUMBER_RE = re.compile(r"\d{4}-\d{2}-\d{2}|\d+(?:\.\d+)*")


@dataclass
class VerifyResult:
    answer: str
    citations: list[dict[str, Any]]
    cannot_answer: bool
    confidence: float | None
    need_recompose: bool = False
    dropped: list[dict[str, Any]] = field(default_factory=list)
    low_edge: bool = False


def _path_ok(path: Mapping[str, Any], record: Mapping[str, Any], today: str) -> bool:
    if path.get("tool") == "revision_chain":
        return True
    as_of = str(path.get("as_of") or today)
    return str(record["valid_from"]) <= as_of < str(record["valid_to"])


def _status_ok(record: Mapping[str, Any], include_draft: bool) -> bool:
    status = record.get("doc_status")
    return status == "final" or (include_draft and status == "draft")


def quote_in_text(quote: str, record: Mapping[str, Any]) -> bool:
    q = norm(quote)
    if len(q.replace(" ", "")) < MIN_QUOTE_CHARS:
        return False
    if q in norm(str(record.get("text") or "")):
        return True
    html = record.get("text_html")
    return bool(html) and q in norm(html_text(str(html)))


def _path_score(path: Mapping[str, Any]) -> float:
    if path.get("tool") in ("get_clause", "code"):
        return 1.0
    score = path.get("score")
    return 1.0 if score is None else float(score)


def verify(
    compose: Mapping[str, Any],
    returned: Mapping[str, ReturnedEntry],
    cache: Mapping[str, Mapping[str, Any]],
    *,
    include_draft: bool,
    today: str,
    recomposed: bool = False,
    edge_low: float = 0.8,
) -> VerifyResult:
    answer = str(compose.get("answer") or "")
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for c in compose.get("citations") or []:
        cvid = str(c.get("clause_ver_id") or "")
        entry = returned.get(cvid)
        record = cache.get(cvid)
        if entry is None or record is None:
            dropped.append({**c, "why": "not_returned"})
            continue
        if not _status_ok(record, include_draft) or not any(
            _path_ok(p, record, today) for p in entry.paths
        ):
            dropped.append({**c, "why": "version"})
            continue
        if not quote_in_text(str(c.get("quote") or ""), record):
            dropped.append({**c, "why": "quote"})
            continue
        kept.append(dict(c))
    used = {int(n) for n in N_RE.findall(answer)}
    for c in [c for c in kept if int(c["n"]) not in used]:
        kept.remove(c)
        dropped.append({**c, "why": "unused"})
    left = {int(c["n"]) for c in kept}
    orphan = sorted(used - left)
    if orphan and not recomposed:
        return VerifyResult(answer, [], False, None, need_recompose=True, dropped=dropped)
    if orphan or not kept or compose.get("cannot_answer"):
        return VerifyResult("", [], True, None, dropped=dropped)
    citations: list[dict[str, Any]] = []
    scores: list[float] = []
    low_edge = False
    for c in sorted(kept, key=lambda c: int(c["n"])):
        record = cache[c["clause_ver_id"]]
        entry = returned[c["clause_ver_id"]]
        out: dict[str, Any] = {"n": int(c["n"]), "clause_ver_id": c["clause_ver_id"]}
        for name in DISPLAY_FIELDS:
            value = record.get(name)
            if value is not None:
                out[name] = value
        out.setdefault("source_url", "")
        out["quote"] = c["quote"]
        citations.append(out)
        scores.append(max(_path_score(p) for p in entry.paths))
        for p in entry.paths:
            if p.get("tool") == "revision_chain" and p.get("score") is not None:
                low_edge = low_edge or float(p["score"]) < edge_low
    best = max(scores) if scores else None
    confidence = best if best is not None and 0.0 <= best <= 1.0 else None
    return VerifyResult(answer, citations, False, confidence, dropped=dropped, low_edge=low_edge)


def _sentences(answer: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_RE.split(answer) if s and s.strip()]


def code_checks(
    answer: str,
    citations: list[dict[str, Any]],
    cache: Mapping[str, Mapping[str, Any]],
    revision_steps: list[dict[str, Any]],
) -> dict[str, Any]:
    """5.3 records: `uncited_ratio` and `numeric_mismatch` (record only while enforce is off)."""
    sentences = _sentences(answer)
    if not sentences:
        return {"uncited_ratio": 0.0, "numeric_mismatch": 0}
    uncited = sum(1 for s in sentences if not N_RE.search(s))
    by_n = {int(c["n"]): c for c in citations}
    steps_text = " ".join(str(v) for s in revision_steps for v in s.values() if v is not None)
    mismatch = 0
    for sentence in sentences:
        cited = [by_n[int(n)] for n in N_RE.findall(sentence) if int(n) in by_n]
        pool = (
            steps_text
            + " "
            + " ".join(
                str(cache.get(c["clause_ver_id"], {}).get("text") or "")
                + " "
                + " ".join(str(c.get(f) or "") for f in DISPLAY_FIELDS)
                for c in cited
            )
        )
        plain = N_RE.sub(" ", sentence)
        values = set(_NUMBER_RE.findall(plain)) | set(extract_codes(plain))
        mismatch += sum(1 for v in values if v not in pool)
    return {"uncited_ratio": round(uncited / len(sentences), 3), "numeric_mismatch": mismatch}

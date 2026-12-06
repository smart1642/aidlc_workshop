"""`rqa-compare-lambda` (Map B, 07-parse-ingest-kb.md 16, PI-12, D-127): one document per call.

Event (built by Map B of the ingest state machine):

    {"doc_id": "KGT-SHIFT", "ingest_run_id": "ingest-2026-12-10"}

Q09 (07 17.2): the group's `source` and `invalidated` version_ids come along; the document is
planned without them and the new neighbour pair (glue/invalidate.py `bridge_pairs`) is compared
too, also when no version of the document came in this run.

Steps:
1. This run's loadable versions of the document from `staging/parse/run_id={run}/results.json`
   (Map A's output) -> the document's plan from the same code as the load (glue/load.py
   `doc_input`, glue/model.py `plan_document`: registry VER items + clauses.json).
2. Adjacent final pairs with a side from this run (glue/change_load.py `wanted_pairs`), oldest
   first (inside a document, in version order).
3. Per pair: pairing (ingest/compare/pairing.py) -> the model for ambiguous pairs -> rows:
   same text and same key: no row · same text, other key: `renumbered` + `editorial` (no model) ·
   other text: `modified` · unmatched new: `added` · unmatched old: `deleted`; the last three are
   classified by the model (ingest/compare/classify.py).
4. Writes `staging/change/run_id={run}/{doc_id}.json` (format: glue/change_load.py) and the
   `change_low_conf` review lines in `staging/review/run_id={run}/{doc_id}.compare.jsonl`
   (the load inserts them with the document).
Reads raw S3 / registry only through the ports; no Aurora, no registry writes.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from glue import change_load as CH
from glue import doc_load as D
from glue import invalidate as INV
from glue import load as L
from glue.model import Plan, VersionDoc, plan_document
from rqa_common import ports, s3keys
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError
from rqa_common.models import get_model

from .classify import NODE, NONE_CHOICE, Classifier, quote_in
from .pairing import Limits, Match, pair_versions

REVIEW_KIND = "change_low_conf"


@dataclass
class Deps:
    store: ports.ObjectStore
    registry: ports.Registry
    llm: ports.LLM
    limits: Limits
    stability: Mapping[str, str]
    model_id: Callable[[], str] = field(default=lambda: get_model(NODE).model_id)


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.object_store is None or rt.registry is None or rt.llm is None:
        raise ConfigError("the runtime profile needs object_store, registry and llm adapters")
    return Deps(
        store=rt.object_store,
        registry=rt.registry,
        llm=rt.llm,
        limits=Limits.from_thresholds(thresholds()),
        stability=L.key_stability_rules(),
    )


@dataclass
class DocRun:
    """What one call collects for its document."""

    run_id: str
    doc_id: str
    classifier: Classifier
    model_id: str
    low_confidence: float
    reviews: list[dict[str, Any]] = field(default_factory=list)

    def review(self, reason: str, row: Mapping[str, Any], pair: tuple[str, str]) -> None:
        version = row["to_ver"] or row["from_ver"]
        self.reviews.append(
            D.review_line(
                kind=REVIEW_KIND,
                reason=reason,
                run_id=self.run_id,
                doc_id=self.doc_id,
                version_id=version,
                target=str(row["clause_key"]) + "@" + version,
                evidence=row.get("summary"),
                payload={
                    "from_ver": pair[0],
                    "to_ver": pair[1],
                    "change_type": row["change_type"],
                    "confidence": row.get("confidence"),
                },
            )
        )


def _row(key: str, change_type: str, pair: tuple[str, str], from_key: str | None) -> dict[str, Any]:
    return {
        "clause_key": key,
        "from_ver": "" if change_type == "added" else pair[0],
        "to_ver": "" if change_type == "deleted" else pair[1],
        "change_type": change_type,
        "match_method": None,
        "match_score": None,
        "change_class": None,
        "summary": None,
        "evidence_from": None,
        "evidence_to": None,
        "model": None,
        "prompt_version": None,
        "confidence": None,
        "from_key": from_key,
    }


def classify_row(
    run: DocRun, row: dict[str, Any], old: str | None, new: str | None, pair: tuple[str, str]
) -> None:
    """Fill change_class / summary / evidence / confidence from the model (or mark the row)."""
    if run.classifier.exhausted:
        run.review("llm_budget", row, pair)
        return
    got = run.classifier.classify(str(row["change_type"]), old, new)
    if got is None:
        run.review("llm_error", row, pair)
        return
    row.update(got, model=run.model_id)
    bad_quote = not quote_in(row["evidence_from"], old or "") or not quote_in(
        row["evidence_to"], new or ""
    )
    if not quote_in(row["evidence_from"], old or ""):
        row["evidence_from"] = None
    if not quote_in(row["evidence_to"], new or ""):
        row["evidence_to"] = None
    if bad_quote:
        run.review("quote_not_found", row, pair)
    elif float(row["confidence"]) < run.low_confidence:
        run.review("low_confidence", row, pair)


def compare_pair(
    run: DocRun,
    old_v: VersionDoc,
    new_v: VersionDoc,
    stability: Mapping[str, str],
    limits: Limits,
) -> list[dict[str, Any]]:
    """Rows of one adjacent pair (step 3 of the module docstring)."""
    pair = (old_v.version_id, new_v.version_id)
    old_by = {str(c["clause_key"]): c for c in old_v.clauses}
    new_by = {str(c["clause_key"]): c for c in new_v.clauses}
    found = pair_versions(old_v.clauses, new_v.clauses, new_v.method, stability, limits)
    matches = list(found.matches)
    added = list(found.added)
    deleted = list(found.deleted)
    taken: set[str] = set()
    for new_key, cands in found.ambiguous:
        free = [(o, s) for o, s in cands if o not in taken]
        choice = None
        if free and not run.classifier.exhausted:
            texts = [(o, str(old_by[o]["text"])) for o, _ in free]
            choice = run.classifier.choose(str(new_by[new_key]["text"]), texts)
        if choice is None or choice[0] == NONE_CHOICE or choice[1] < limits.low_confidence:
            added.append(new_key)
            continue
        matches.append(Match(new_key, choice[0], "llm", choice[1]))
        taken.add(choice[0])
    deleted = [o for o in deleted if o not in taken]
    order = {k: i for i, k in enumerate(new_by)}
    matches.sort(key=lambda m: order[m.new_key])
    rows: list[dict[str, Any]] = []
    for m in matches:
        o, n = old_by[m.old_key], new_by[m.new_key]
        unchanged = o["text_sha"] == n["text_sha"]
        if unchanged and m.new_key == m.old_key:
            continue
        kind = "renumbered" if unchanged else "modified"
        row = _row(m.new_key, kind, pair, m.old_key)
        row.update(match_method=m.method, match_score=round(m.score, 4))
        if unchanged:  # only the number changed (07 16: renumbered + editorial, no model)
            row.update(change_class="editorial", confidence=1.0)
        else:
            classify_row(run, row, str(o["text"]), str(n["text"]), pair)
        rows.append(row)
    for key in sorted(added, key=lambda k: order[k]):
        row = _row(key, "added", pair, None)
        classify_row(run, row, None, str(new_by[key]["text"]), pair)
        rows.append(row)
    old_order = {k: i for i, k in enumerate(old_by)}
    for key in sorted(deleted, key=lambda k: old_order[k]):
        row = _row(key, "deleted", pair, key)
        classify_row(run, row, str(old_by[key]["text"]), None, pair)
        rows.append(row)
    return rows


def doc_summaries(store: ports.ObjectStore, run_id: str, doc_id: str) -> list[dict[str, Any]]:
    """This run's loadable version summaries of the document (the load groups them the same)."""
    return [
        r for r in L.read_results(store, run_id) if r.get("doc_id") == doc_id and L.is_loadable(r)
    ]


def compare_document(
    deps: Deps,
    run_id: str,
    doc_id: str,
    summaries: Sequence[Mapping[str, Any]],
    *,
    source: str | None = None,
    invalid: Sequence[str] = (),
) -> tuple[Plan | None, dict[str, Any], DocRun]:
    di = L.doc_input(
        deps.store, deps.registry, summaries, None, source=source, doc_id=doc_id, exclude=invalid
    )
    plan = plan_document(di.doc, di.versions) if di.versions else None
    limits = deps.limits
    run = DocRun(
        run_id=run_id,
        doc_id=doc_id,
        classifier=Classifier(
            deps.llm, limits.max_llm_calls, limits.text_max_chars, limits.summary_max_chars
        ),
        model_id=deps.model_id(),
        low_confidence=limits.low_confidence,
    )
    by_ver = {v.version_id: v for v in plan.finals()} if plan else {}
    wanted = CH.wanted_pairs(plan, di.this_run) if plan else []
    wanted += [p for p in (INV.bridge_pairs(plan, invalid) if plan else []) if p not in wanted]
    pairs = []
    for f, t in wanted:
        rows = compare_pair(run, by_ver[f], by_ver[t], deps.stability, limits)
        pairs.append({"from_ver": f, "to_ver": t, "rows": rows})
    data = {
        "schema_version": CH.SCHEMA_VERSION,
        "run_id": run_id,
        "doc_id": doc_id,
        "source": di.doc.source,
        "pairs": pairs,
    }
    CH.parse_doc(data, run_id)  # the writer checks the reader's format
    return plan, data, run


def change_key(run_id: str, doc_id: str) -> str:
    return s3keys.staging_prefix("change", run_id) + doc_id + ".json"


def review_key(run_id: str, doc_id: str) -> str:
    return s3keys.staging_prefix("review", run_id) + doc_id + ".compare.jsonl"


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    run_id = str(event.get("ingest_run_id") or "")
    doc_id = str(event.get("doc_id") or "")
    s3keys.staging_prefix("change", run_id)  # checks the run_id
    if not doc_id or "/" in doc_id or ".." in doc_id:
        raise InvalidError("doc_id is required and has no path parts: " + repr(doc_id))
    summaries = doc_summaries(deps.store, run_id, doc_id)
    invalid = [str(v) for v in event.get("invalidated") or []]
    if not summaries and not invalid:
        return {"doc_id": doc_id, "status": "skipped", "pairs": 0, "rows": 0, "reviews": 0}
    source = str(event.get("source") or "") or None
    _, data, doc_run = compare_document(
        deps, run_id, doc_id, summaries, source=source, invalid=invalid
    )
    body = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    deps.store.put(
        change_key(run_id, doc_id), body.encode("utf-8"), content_type="application/json"
    )
    if doc_run.reviews:
        lines = "".join(
            json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in doc_run.reviews
        )
        deps.store.put(
            review_key(run_id, doc_id), lines.encode("utf-8"), content_type="application/x-ndjson"
        )
    return {
        "doc_id": doc_id,
        "status": "ok",
        "pairs": len(data["pairs"]),
        "rows": sum(len(p["rows"]) for p in data["pairs"]),
        "reviews": len(doc_run.reviews),
        "llm_calls": doc_run.classifier.calls,
    }


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

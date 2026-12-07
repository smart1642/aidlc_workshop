"""`rqa-glue-kg-propose` (08-graph.md 9 · 11, KG-11, Q10 U3, D-077 · D-081 · D-103).

Runs in the load state machine between Map B and abox-load (`--stage propose` of glue/load.py),
on the sample documents only: Glue argument `--doc_ids` (comma separated). Empty = nothing to do
(the default of the state machine, so ABOUT stays on the sample until X41, D-103).
Per document of this run (glue/load.py plans it the same way abox-load does):
1. the texts of its final clauses (`subject = {clause_key}#{text_sha}`; a new version with the
   same text needs no call — abox-load carries the verdict, `carry:` evidence);
2. the verdicts already in kg.judgement -> the work plan (`kg.about.plan_work`);
3. proposal (`kg_propose`) + verification (`kg_verify`) with a run budget `kg.about_max_calls`;
4. kg.judgement upsert (one transaction per document) and the S3 copies
   `kg/proposals/run_id={run}/about.jsonl` (every verdict with its quote) and
   `kg/judgement/run_id={run}.jsonl` (the rows written), plus
   `staging/load/run_id={run}/propose.json` (counts).
A document of `--doc_ids` that has no version in this run is reported in `not_in_run` (its
edges come when a run loads it). People run the job after deploy (08 9, H-157); the agent only
tests it with a fake LLM. Python 3.9 syntax.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Callable

from glue import about_load as AL
from glue import kg_load as KL
from glue.model import Plan
from kg import about as AB
from kg import ids as kid
from kg import tbox as T
from rqa_common import s3keys
from rqa_common.ports import LLM, ObjectStore


@dataclass(frozen=True)
class ProposeLimits:
    max_topics: int = 3
    max_calls: int = 400
    text_max_chars: int = 4000
    batch_rows: int = 200

    @classmethod
    def from_thresholds(cls, t: Mapping[str, Any]) -> ProposeLimits:
        return cls(
            max_topics=int(t["kg.about_max_topics"]),
            max_calls=int(t["kg.about_max_calls"]),
            text_max_chars=int(t["kg.about_text_max_chars"]),
            batch_rows=int(t["kg.batch_size"]),
        )


@dataclass
class ProposeDeps:
    store: ObjectStore
    sql: Any  # TxSql of glue/load.py (query / batch / transaction)
    llm: LLM
    tbox: T.TBox
    limits: ProposeLimits
    model: Callable[[str], str]  # node -> model id written into kg.judgement.model
    proposals: list[dict[str, Any]] = field(default_factory=list)
    written: list[dict[str, Any]] = field(default_factory=list)


def parse_doc_ids(value: str) -> tuple[str, ...]:
    return tuple(sorted({x.strip() for x in str(value or "").split(",") if x.strip()}))


def summary_key(run_id: str) -> str:
    return s3keys.staging_prefix("load", run_id) + "propose.json"


def _put(store: ObjectStore, key: str, body: bytes, content_type: str) -> None:
    store.put(key, body, content_type=content_type)


def run(
    run_id: str,
    doc_ids: Sequence[str],
    plans: Sequence[Plan],
    deps: ProposeDeps,
    held: Collection[str] = (),
) -> dict[str, Any]:
    """ABOUT verdicts of the plans' texts. `held` = clause_ver_ids Guardrails G3 kept out of the
    KB this run (Q09): their text never goes to a model either."""
    version = AB.prompt_version()
    judge = AB.AboutJudge(
        deps.llm,
        deps.tbox,
        deps.limits.max_topics,
        deps.limits.max_calls,
        deps.limits.text_max_chars,
    )
    summary: dict[str, Any] = {
        "run_id": run_id,
        "prompt_version": version,
        "doc_ids": list(doc_ids),
        "not_in_run": sorted(set(doc_ids) - {p.doc.doc_id for p in plans}),
        "texts": 0,
        "proposed": 0,
        "reverified": 0,
        "skipped": 0,
        "verdicts": dict.fromkeys(kid.VERDICT_VALUES, 0),
        "left_over_docs": [],
        "guard_held": 0,
    }
    model = deps.model(AB.VERIFY_NODE)
    for plan in sorted(plans, key=lambda p: p.doc.doc_id):
        texts = [t for t in AL.texts(plan) if t.clause_ver_id not in held]
        summary["guard_held"] += sum(1 for t in AL.texts(plan) if t.clause_ver_id in held)
        if judge.exhausted:
            summary["left_over_docs"].append(plan.doc.doc_id)
            continue
        work = AB.plan_work(texts, KL.judged(deps.sql, [t.subject for t in texts]), version)
        summary["texts"] += len(texts)
        summary["proposed"] += len(work.propose)
        summary["reverified"] += len(work.reverify)
        summary["skipped"] += work.skipped
        verdicts = judge.run(work, {t.subject: t for t in texts})
        rows = [AL.judgement_params(v, model, version, run_id) for v in verdicts]
        if rows:
            with deps.sql.transaction() as tx:
                tx.batch(AL.JUDGEMENT_UPSERT_SQL, rows, chunk=deps.limits.batch_rows)
        for v in verdicts:
            summary["verdicts"][v.verdict] += 1
            deps.proposals.append(
                {
                    "doc_id": plan.doc.doc_id,
                    "clause_ver_id": v.clause_ver_id,
                    "subject": v.subject,
                    "topic": v.topic,
                    "quote": v.quote,
                    "verdict": v.verdict,
                }
            )
        deps.written.extend(rows)
    summary["llm_calls"] = judge.calls
    summary["llm_errors"] = sorted(set(judge.errors))
    summary["dropped"] = judge.dropped
    summary["budget_exhausted"] = judge.exhausted
    if deps.proposals:
        _put(
            deps.store,
            s3keys.kg_proposals_key(run_id),
            KL.jsonl(deps.proposals),
            "application/x-ndjson",
        )
    if deps.written:
        _put(
            deps.store,
            s3keys.kg_judgement_key(run_id),
            KL.jsonl(deps.written),
            "application/x-ndjson",
        )
    body = json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    _put(deps.store, summary_key(run_id), body.encode("utf-8"), "application/json")
    return summary


def model_id(node: str) -> str:  # pragma: no cover - SSM through rqa_common.models (Glue)
    from rqa_common.models import get_model

    return str(get_model(node).model_id)

"""ABOUT rows from kg.judgement (08-graph.md 4.1 · 9 steps 2 · 5, KG-11, Q10 U3, D-077 · D-078).

kg-propose (glue/kg_propose.py) writes the verdicts; abox-load turns them into edges here, so the
edges follow the same reconcile / close / gate path as every other edge of the document:
- CORRECT -> confidence 0.8, `l3_status = auto_verified`; UNSURE -> `draft = true`, confidence
  0.5 and an `about_rejected` review (only for verdicts of this run, so a review is raised once);
  WRONG -> no edge (the verdict stays in kg.judgement).
- evidence `carry:{clause_ver_id}` when the nearest earlier final version of the same clause_key
  has the same text (the verdict is per text, `subject = {clause_key}#{text_sha}`), else
  `judgement:{run_id of the verdict}`.
- Topic nodes (shared, timeless) for the topics used; a topic no longer in kg/topics.yaml makes
  no edge and is reported.
Only texts with verdicts get edges: kg-propose runs on the sample documents only (D-103).
Python 3.9 syntax.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from glue.abox_load import _edge
from glue.graph_rules import timeless_node
from glue.model import Plan
from kg import about as AB
from kg import ids as kid

JUDGED_SQL = (
    "SELECT subject, object, verdict, run_id, prompt_version FROM kg.judgement"
    " WHERE kind = 'ABOUT' AND subject = ANY(:subjects::text[]) ORDER BY subject, object"
)
JUDGEMENT_UPSERT_SQL = (
    "INSERT INTO kg.judgement (subject, object, kind, verdict, model, prompt_version, run_id)"
    " VALUES (:subject, :object, 'ABOUT', :verdict, :model, :prompt_version, :run_id)"
    " ON CONFLICT (subject, object, kind) DO UPDATE SET verdict = EXCLUDED.verdict,"
    " model = EXCLUDED.model, prompt_version = EXCLUDED.prompt_version,"
    " run_id = EXCLUDED.run_id, ts = now()"
)


@dataclass
class AboutRows:
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    unsure: list[tuple[str, str]] = field(default_factory=list)  # (clause_ver_id, topic) this run
    unknown_topics: list[str] = field(default_factory=list)


def texts(plan: Plan) -> list[AB.Text]:
    """The texts of the final, non-deleted clauses (one per subject, the newest clause)."""
    out: dict[str, AB.Text] = {}
    for v in plan.finals():
        for c in v.clauses:
            if c.get("is_deleted"):
                continue
            t = AB.Text(
                str(c["clause_key"]), str(c["clause_ver_id"]), str(c["text_sha"]), str(c["text"])
            )
            out[t.subject] = t
    return list(out.values())


def topic_node(topic: Mapping[str, Any], run_id: str) -> dict[str, Any]:
    slug = str(topic["id"])
    props = {
        "slug": slug,
        "pref_ko": str(topic["prefLabel"].get("ko") or topic["prefLabel"].get("en")),
        "pref_en": str(topic["prefLabel"].get("en") or topic["prefLabel"].get("ko")),
    }
    if topic.get("broader"):
        props["broader"] = str(topic["broader"])
    return timeless_node(kid.topic_id(slug), kid.TOPIC, props, run_id)


def build(
    plan: Plan,
    judged: Sequence[Mapping[str, Any]],
    topics: Mapping[str, Mapping[str, Any]],
    run_id: str,
) -> AboutRows:
    by_subject: dict[str, list[Mapping[str, Any]]] = {}
    for r in judged:
        by_subject.setdefault(str(r["subject"]), []).append(r)
    out = AboutRows()
    used: set[str] = set()
    doc_id = plan.doc.doc_id
    last_text: dict[str, tuple[str, str]] = {}  # clause_key -> (text_sha, clause_ver_id)
    for v in plan.finals():
        for c in v.clauses:
            key, sha, cvid = str(c["clause_key"]), str(c["text_sha"]), str(c["clause_ver_id"])
            before = last_text.get(key)
            last_text[key] = (sha, cvid)
            if c.get("is_deleted"):
                continue
            carry = before[1] if before and before[0] == sha else None
            cw = plan.clause_window(c)
            for r in by_subject.get(AB.subject(key, sha), []):
                verdict = str(r["verdict"])
                if verdict == AB.WRONG:
                    continue
                slug = str(r["object"]).split(":", 1)[-1]
                if slug not in topics:
                    out.unknown_topics.append(cvid + " -> " + slug)
                    continue
                unsure = verdict == AB.UNSURE
                edge = _edge(
                    kid.ABOUT,
                    kid.clause_node_id(cvid),
                    kid.topic_id(slug),
                    {"doc_id": doc_id},
                    (cw.valid_from, cw.valid_to),
                    run_id,
                    rule=(
                        kid.HOW_LLM,
                        kid.SOURCE_LLM,
                        kid.EVIDENCE_CARRY_PREFIX + carry
                        if carry
                        else kid.EVIDENCE_JUDGEMENT_PREFIX + str(r["run_id"]),
                    ),
                    confidence=kid.ABOUT_UNSURE_CONFIDENCE
                    if unsure
                    else kid.ABOUT_CORRECT_CONFIDENCE,
                )
                edge["draft"] = unsure
                edge["l3_status"] = None if unsure else kid.L3_AUTO_VERIFIED
                out.edges.append(edge)
                used.add(slug)
                if unsure and str(r["run_id"]) == run_id:
                    out.unsure.append((cvid, slug))
    out.nodes = [topic_node(topics[s], run_id) for s in sorted(used)]
    return out


def judgement_params(v: AB.Verdict, model: str, version: str, run_id: str) -> dict[str, Any]:
    return {
        "subject": v.subject,
        "object": kid.topic_id(v.topic),
        "verdict": v.verdict,
        "model": model,
        "prompt_version": version,
        "run_id": run_id,
    }

"""`evaluate` node: type code checks, LLM sufficiency judge, re-search (09-retrieval-agent.md
9.1 · 9.2, D-053 · D-058 · D-102, Q12).

Order inside the node (code decides; the LLM only gives judgement material):

1. `code_check(state)` per question type (9.2 table). A clause search whose scores are KB scores
   (`score_source = kb`) or a rerank fallback skips the score check and goes to the LLM (D-062).
2. A failed check with missing agencies (agency_compare) is re-searched by code once per missing
   agency (re-search budget), then checked again. A check that still fails ends the request with
   its reason (`no_evidence` / `version_not_found`) without compose.
3. A passed (or skipped) check goes to the LLM judge `/rqa/models/evaluate` (`evaluate@n`):
   `{sufficient, missing[], followup_query, reason}`. Not sufficient -> re-search by code (no LLM)
   with `followup_query`; the second judge's miss is re-searched with a query that code builds
   from the first judge's `missing[]`. After the last (second) re-search there is no judge: the
   flow goes to compose (D-102). A query already used ends the loop at once.

Re-searches call `search_clauses` through `retrieve_for_plan` (same tool code, `top_k = 5`) and
are counted apart from the router's 5 tool calls (`agent.max_research`). Judge calls are capped
by `agent.max_evaluate_calls` and keep the 2 compose calls back.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent import prompts
from agent.evidence import build_evidence
from agent.nodes import _structured
from agent.retrieve import retrieve_for_plan
from agent.router import record_search_items
from agent.sanitize import answer_lang, evidence_block
from agent.state import COMPOSE_RESERVED_LLM_CALLS, RequestState, ToolCallLog
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger
from rqa_common.models import ModelCfg
from rqa_common.ports import LLM

_log = get_logger("agent.evaluate")
EXCERPT_CHARS = 600
MAX_QUERY = 300
EVALUATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["sufficient", "missing", "followup_query", "reason"],
    "additionalProperties": False,
    "properties": {
        "sufficient": {"type": "boolean"},
        "missing": {"type": "array", "maxItems": 5, "items": {"type": "string", "maxLength": 200}},
        "followup_query": {"type": ["string", "null"], "maxLength": MAX_QUERY},
        "reason": {"enum": ["no_evidence", "version_not_found", None]},
    },
}


@dataclass
class Check:
    """Result of the type code check (9.2)."""

    rule: str
    passed: bool
    reason: str | None = None
    to_llm: bool = True  # passed, or the check was skipped (KB scores / rerank fallback)
    missing_agencies: list[str] = field(default_factory=list)
    detail: dict[str, Any] = field(default_factory=dict)

    def log(self) -> dict[str, Any]:
        return {
            "by": "code",
            "rule": self.rule,
            "passed": self.passed,
            "reason": self.reason,
            "skipped": self.passed and not self.detail.get("checked", True),
            **({"missing_agencies": self.missing_agencies} if self.missing_agencies else {}),
        }


def _agency_of(cvid: str, record: dict[str, Any] | None) -> str:
    if record and record.get("agency"):
        return str(record["agency"])
    return cvid.split("/", 1)[0]


def _asked_agencies(state: RequestState) -> list[str]:
    plan = state.plan or {}
    asked = list((plan.get("filters") or {}).get("agency") or [])
    for sub in plan.get("sub_questions") or []:
        if sub.get("agency") and sub["agency"] not in asked:
            asked.append(sub["agency"])
    return asked


def _valid_at(record: dict[str, Any], as_of: str) -> bool:
    start = str(record.get("valid_from") or "")
    end = str(record.get("valid_to") or "9999-12-31")
    return record.get("doc_status") == "final" and bool(start) and start <= as_of < end


def _check_time(state: RequestState) -> Check:
    ok = any(_valid_at(e["record"], state.as_of) for e in state.evidence)
    return Check("as_of", ok, None if ok else "version_not_found", to_llm=ok)


def _check_revision(state: RequestState) -> Check:
    versions: dict[str, set[str]] = {}
    for e in state.evidence:
        record = e["record"]
        key = str(record.get("clause_key") or e["clause_ver_id"].rsplit("@", 1)[0])
        versions.setdefault(key, set()).add(str(record.get("version_id") or e["clause_ver_id"]))
    for step in state.revision_steps:
        key = str(step.get("clause_key") or str(step.get("clause_ver_id", "")).rsplit("@", 1)[0])
        versions.setdefault(key, set()).add(str(step.get("clause_ver_id")))
    ok = any(len(v) >= 2 for v in versions.values())
    return Check("revision_history", ok, None if ok else "version_not_found", to_llm=ok)


def _check_agencies(state: RequestState) -> Check:
    from tools.search.filters import expand_agencies

    asked = _asked_agencies(state)
    covered = {_agency_of(e["clause_ver_id"], e["record"]) for e in state.evidence}
    missing = [a for a in asked if not covered & set(expand_agencies([a]))]
    ok = not missing
    return Check(
        "agency_compare",
        ok,
        None if ok else "no_evidence",
        to_llm=ok,
        missing_agencies=missing,
        detail={"asked": asked},
    )


def _check_score(state: RequestState) -> Check:
    traces = state.search_trace
    sources = {s for t in traces for s in t.get("score_source") or []}
    fallback = any(t.get("rerank_fallback") for t in traces)
    if not traces or fallback or sources != {"rerank"}:
        # KB scores are not on the rerank scale: no tau check, the LLM judges (D-062)
        return Check("clause_search", True, detail={"checked": False})
    top = max(
        (
            float(p["score"])
            for entry in state.returned.values()
            for p in entry.paths
            if p["tool"] == "search_clauses" and p["score"] is not None
        ),
        default=0.0,
    )
    ok = top >= state.budget.limits.tau_rerank
    return Check("clause_search", ok, None if ok else "no_evidence", to_llm=ok, detail={"top": top})


def _check_impact(state: RequestState) -> Check:
    ok = any(t.tool == "compare_versions" and t.status == "ok" for t in state.tool_log)
    return Check("impact", ok, None if ok else "no_evidence", to_llm=ok)


def code_check(state: RequestState) -> Check:
    """The 9.2 table. A time query (`as_of_source != default`) is checked first."""
    if state.as_of_source != "default":
        timed = _check_time(state)
        if not timed.passed:
            return timed
    qtype = state.question_type
    if qtype == "revision_history":
        return _check_revision(state)
    if qtype == "agency_compare":
        return _check_agencies(state)
    if qtype == "impact":
        return _check_impact(state)
    return _check_score(state)


def _used_queries(state: RequestState) -> set[str]:
    plan = state.plan or {}
    used = {state.request.question}
    used.update(str(q) for q in (plan.get("queries") or {}).values() if q)
    used.update(str(s.get("text")) for s in plan.get("sub_questions") or [] if s.get("text"))
    used.update(str(r["query"]) for r in state.research)
    for trace in state.search_trace:
        used.update(str(q.get("query")) for q in trace.get("queries") or [])
    return {u.strip().lower() for u in used if u}


def research(state: RequestState, tools: Any, query: str, agency: str | None = None) -> bool:
    """One re-search by code (no LLM). False when it was not run (budget or a repeated query)."""
    limits = state.budget.limits
    query = " ".join(str(query or "").split())[:MAX_QUERY]
    done = [r for r in state.research if not r.get("skipped")]
    if len(done) >= limits.max_research:
        state.research.append({"query": query, "skipped": "budget"})
        return False
    if not query or (agency is None and query.lower() in _used_queries(state)):
        state.research.append({"query": query, "skipped": "same_query"})
        return False
    plan = state.plan or {}
    lang = answer_lang(query)
    sub: dict[str, Any] = {"text": query}
    if agency:
        sub["agency"] = agency
    one = {**plan, "sub_questions": [sub], "queries": {lang: query}}
    as_of = state.as_of if state.as_of_source != "default" else None
    trace: dict[str, Any] = {"by": "code"}
    items = retrieve_for_plan(
        one, trace, call=tools.call_full, rrf_k=limits.rrf_k, as_of=as_of, top_k=5
    )
    sub_trace: dict[str, Any] = next(iter((trace.get("subs") or {}).values()), {})
    sub_trace["by"] = "code"
    state.search_trace.append(sub_trace)
    status = next((q["status"] for q in sub_trace.get("queries") or []), "ok")
    new = record_search_items(state, items, as_of)
    found = [str(i["clause_ver_id"]) for i in items]
    if state.used is not None:  # what the re-search found joins the router's choice
        state.used.extend(c for c in found if c not in state.used)
    args: dict[str, Any] = {"query": query}
    if agency:
        args["filter"] = {"agency": [agency]}
    state.tool_log.append(
        ToolCallLog("search_clauses", args, "code", status, None, len(items), why="research")
    )
    state.research.append({"query": query, "agency": agency, "n_items": len(items), "new": new})
    if set(found) - {e["clause_ver_id"] for e in state.evidence}:
        state.evidence = []
        state.evidence_truncated = False
        build_evidence(state, tools)
    return True


def judge_messages(state: RequestState) -> list[dict[str, Any]]:
    head = {
        "question": state.request.question,
        "question_type": state.question_type,
        "as_of": state.as_of,
    }
    blocks = []
    for e in state.evidence:
        record = e["record"]
        path = record.get("section_path") or []
        title = path[-1] if path else state.returned[e["clause_ver_id"]].title
        blocks.append(
            evidence_block(
                state.suffix,
                e["clause_ver_id"],
                str(record.get("trust") or "web_official"),
                {"title": title},
                e["body"][:EXCERPT_CHARS],
            )
        )
    text = json.dumps(head, ensure_ascii=False) + "\n\n" + "\n\n".join(blocks)
    return [{"role": "user", "content": [{"text": text}]}]


def judge(state: RequestState, llm: LLM, cfg: ModelCfg) -> dict[str, Any] | None:
    """One LLM sufficiency judgement; None when the budget is out or the output is unusable."""
    limits = state.budget.limits
    calls = sum(1 for e in state.evaluations if e.get("by") == "llm")
    if calls >= limits.max_evaluate_calls or not state.budget.llm_left(COMPOSE_RESERVED_LLM_CALLS):
        return None
    prompt = prompts.load("evaluate")
    state.prompt_versions["evaluate"] = prompt.version
    try:
        out = _structured(
            state, llm, "evaluate", judge_messages(state), EVALUATE_SCHEMA, prompt.text, cfg
        )
    except RqaError as e:
        _log.event("llm_error", level="WARN", node="evaluate", error_code=e.code.value)
        out = None
    state.evaluations.append({"by": "llm", "verdict": out})
    return out


def _missing_query(verdict: dict[str, Any]) -> str:
    return " ".join(str(m) for m in verdict.get("missing") or [] if m)


def run_evaluate(state: RequestState, llm: LLM, cfg: ModelCfg, tools: Any) -> Check:
    """The node body. Sets `state.reason_hint`; a returned check that failed ends the request."""
    check = code_check(state)
    state.evaluations.append(check.log())
    if not check.passed and check.missing_agencies:
        for agency in check.missing_agencies:
            query = str(((state.plan or {}).get("queries") or {}).get("ko") or "")
            research(state, tools, query or state.request.question, agency=agency)
        check = code_check(state)
        state.evaluations.append(check.log())
    if not check.passed:
        state.reason_hint = check.reason
        return check
    first: dict[str, Any] | None = None
    verdict: dict[str, Any] | None = None
    for round_no in range(state.budget.limits.max_evaluate_calls):
        verdict = judge(state, llm, cfg)
        if verdict is None or verdict["sufficient"]:
            break
        first = first or verdict
        query = str(verdict.get("followup_query") or "") if round_no == 0 else _missing_query(first)
        if not research(state, tools, query):
            break
    if verdict is not None and not verdict["sufficient"] and verdict.get("reason"):
        state.reason_hint = str(verdict["reason"])
    return check

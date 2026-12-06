"""LLM nodes `query` and `compose` (09-retrieval-agent.md 1.1 steps 1 · 7, 4, 7).

Both use `LLM.structured(schema)` only (D-096): the output is checked with jsonschema and asked
again once when it breaks the schema or stops at `max_tokens`. Reserved keys that start with `_`
in a structured result are adapter metadata (`_stop_reason`, `_usage`), not model output.

- query: QueryPlan (contracts/query_plan.schema.json). Values outside the allowed agency /
  doc_type lists are dropped; `impact` becomes `clause_search` until Q12 (D-102). Failure ->
  the question alone, no filters (`plan_failed`).
- compose: the model fills `{answer, citations[{n, clause_ver_id, quote}], cannot_answer,
  cannot_answer_reason}`; code adds `question_type`, `prompt_version` and the display fields from
  the evidence cache, then checks the whole compose_output contract.
"""

from __future__ import annotations

import copy
import functools
import json
from collections.abc import Mapping
from typing import Any

from agent import prompts
from agent.evidence import display_fields
from agent.memory import previous_turn
from agent.sanitize import answer_lang, evidence_block
from agent.state import RequestState
from rqa_common.codes import extract_codes
from rqa_common.config import bundle_path
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger
from rqa_common.models import ModelCfg
from rqa_common.ports import LLM

STOP_REASON = "_stop_reason"
IMPACT_NOTE = {
    "ko": "영향도 분석은 아직 지원하지 않습니다.",
    "en": "Impact analysis is not supported yet.",
}
COMPOSE_MODEL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["answer", "citations", "cannot_answer", "cannot_answer_reason"],
    "additionalProperties": False,
    "properties": {
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "maxItems": 8,
            "items": {
                "type": "object",
                "required": ["n", "clause_ver_id", "quote"],
                "additionalProperties": False,
                "properties": {
                    "n": {"type": "integer", "minimum": 1},
                    "clause_ver_id": {"type": "string"},
                    "quote": {"type": "string", "minLength": 8, "maxLength": 200},
                },
            },
        },
        "cannot_answer": {"type": "boolean"},
        "cannot_answer_reason": {"enum": ["no_evidence", None]},
    },
}
COMPOSE_CITATION_FIELDS = (
    "clause_key",
    "version_id",
    "valid_from",
    "published_at",
    "version_basis",
    "source_url",
    "trust",
)
_log = get_logger("agent.nodes")


@functools.lru_cache(maxsize=4)
def contract(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(bundle_path("contracts/" + name).read_text(encoding="utf-8"))
    return data


def _validator(schema: Mapping[str, Any]) -> Any:
    import jsonschema

    return jsonschema.Draft202012Validator(dict(schema))


def plan_model_schema() -> dict[str, Any]:
    """query_plan.schema.json without `schema_version` (code writes it)."""
    schema = copy.deepcopy(contract("query_plan.schema.json"))
    schema["properties"].pop("schema_version", None)
    for key in ("$schema", "$id", "title", "description"):
        schema.pop(key, None)
    return schema


@functools.lru_cache(maxsize=1)
def allowed_values() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(agencies, doc_types) from config/sources.yaml (the only filter values a plan may use)."""
    import yaml

    data = yaml.safe_load(bundle_path("config/sources.yaml").read_text(encoding="utf-8")) or {}
    agencies = sorted({str(s["source"]) for s in data.get("sources") or [] if "source" in s})
    types = {"regulation", "guidance", "guideline", "annex", "webpage"}
    types |= {str(d["doc_type"]) for d in data.get("docs") or [] if d.get("doc_type")}
    return tuple(agencies), tuple(sorted(types))


def fallback_plan(question: str) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "question_type": "clause_search",
        "sub_questions": [{"text": question}],
        "queries": {"ko": question, "en": question},
        "filters": {"include_draft": False},
        "clause_refs": extract_codes(question),
        "out_of_scope": False,
    }


def clean_plan(plan: dict[str, Any]) -> dict[str, Any]:
    agencies, types = allowed_values()
    filters = plan.setdefault("filters", {"include_draft": False})
    if filters.get("agency"):
        filters["agency"] = [a for a in filters["agency"] if a in agencies] or None
    if filters.get("doc_type"):
        filters["doc_type"] = [d for d in filters["doc_type"] if d in types] or None
    for sub in plan.get("sub_questions") or []:
        if sub.get("agency") and sub["agency"] not in agencies:
            sub["agency"] = None
    if plan.get("out_of_scope"):
        plan["question_type"] = "out_of_scope"
    elif plan.get("question_type") == "out_of_scope":
        plan["out_of_scope"] = True
    plan["schema_version"] = "1.0"
    return plan


def _structured(
    state: RequestState,
    llm: LLM,
    node: str,
    messages: list[dict[str, Any]],
    schema: dict[str, Any],
    system: str,
    cfg: ModelCfg,
) -> dict[str, Any] | None:
    """One structured call (counted). None = schema violation or cut at max_tokens."""
    result = llm.structured(
        node, messages, schema, system=system, max_tokens=cfg.max_tokens or 2000
    )
    state.budget.count_llm(result.get("_usage") if isinstance(result, dict) else None, node)
    if not isinstance(result, dict):
        return None
    stop = result.get(STOP_REASON)
    if stop == "refusal":
        state.refused = True
        return None
    if stop == "max_tokens":
        return None
    out = {k: v for k, v in result.items() if not k.startswith("_")}
    errors = list(_validator(schema).iter_errors(out))
    if errors:
        _log.event("schema_violation", level="WARN", node=node, error=errors[0].message[:200])
        return None
    return out


def run_query(state: RequestState, llm: LLM, cfg: ModelCfg, attempts: int = 2) -> RequestState:
    prompt = prompts.load("query")
    state.prompt_versions["query"] = prompt.version
    agencies, types = allowed_values()
    message: dict[str, Any] = {
        "question": state.request.question,
        "today": state.today,
        "request_as_of": state.request.as_of,
        "agencies": list(agencies),
        "doc_types": list(types),
    }
    previous = previous_turn(state)
    if previous is not None:  # Q14: Memory, only with a deictic question (09 11.2)
        message["previous_turn"] = previous
    messages = [{"role": "user", "content": [{"text": json.dumps(message, ensure_ascii=False)}]}]
    schema = plan_model_schema()
    plan: dict[str, Any] | None = None
    for _ in range(attempts):
        if not state.budget.llm_left(2):
            break
        try:
            plan = _structured(state, llm, "query", messages, schema, prompt.text, cfg)
        except RqaError as e:
            _log.event("llm_error", level="WARN", node="query", error_code=e.code.value)
            plan = None
        if plan is not None or state.refused:
            break
    if plan is None:
        state.plan = fallback_plan(state.request.question)
        state.plan_failed = True
    else:
        state.plan = clean_plan(plan)
    return state


def compose_messages(state: RequestState, deleted: list[dict[str, Any]]) -> list[dict[str, Any]]:
    plan = state.plan or {}
    head = {
        "question": state.request.question,
        "question_type": plan.get("question_type"),
        "as_of": state.as_of,
        "today": state.today,
        "answer_lang": answer_lang(state.request.question),
    }
    blocks = [
        evidence_block(
            state.suffix,
            e["clause_ver_id"],
            str(e["record"].get("trust") or "web_official"),
            display_fields(e["record"]),
            e["body"],
        )
        for e in state.evidence
    ]
    text = json.dumps(head, ensure_ascii=False) + "\n\n" + "\n\n".join(blocks)
    if deleted:
        gone = [
            {"n": d.get("n"), "clause_ver_id": d.get("clause_ver_id"), "why": d.get("why")}
            for d in deleted
        ]
        text += "\n\nDeleted citations of the previous answer (do not reuse them): " + json.dumps(
            gone, ensure_ascii=False
        )
    return [{"role": "user", "content": [{"text": text}]}]


def fill_compose(state: RequestState, out: dict[str, Any], version: str) -> dict[str, Any] | None:
    """Code-filled fields + the whole compose_output contract; None if it still breaks."""
    ns = [c["n"] for c in out.get("citations") or []]
    if len(ns) != len(set(ns)):
        return None  # repeated n = schema violation (5.1)
    filled = {
        "schema_version": "1.0",
        "question_type": state.question_type,
        "answer": out["answer"],
        "citations": [],
        "cannot_answer": bool(out["cannot_answer"]),
        "cannot_answer_reason": out.get("cannot_answer_reason"),
        "prompt_version": version,
    }
    for c in out.get("citations") or []:
        record = state.evidence_cache.get(c["clause_ver_id"]) or {}
        cite = {"n": c["n"], "clause_ver_id": c["clause_ver_id"], "quote": c["quote"]}
        for name in COMPOSE_CITATION_FIELDS:
            if record.get(name) is not None:
                cite[name] = record[name]
        filled["citations"].append(cite)
    if list(_validator(contract("compose_output.schema.json")).iter_errors(filled)):
        return None
    return filled


def run_compose(
    state: RequestState, llm: LLM, cfg: ModelCfg, deleted: list[dict[str, Any]] | None = None
) -> RequestState:
    """One compose (+ one re-ask on a schema violation). Sets `state.compose` or leaves None."""
    prompt = prompts.load("compose")
    state.prompt_versions["compose"] = prompt.version
    messages = compose_messages(state, deleted or [])
    state.compose = None
    for _ in range(2):
        if state.budget.llm_calls >= state.budget.limits.max_llm_calls:
            state.budget.hit = state.budget.hit or "llm_calls"
            break
        out = _structured(state, llm, "compose", messages, COMPOSE_MODEL_SCHEMA, prompt.text, cfg)
        if state.refused:
            break
        filled = fill_compose(state, out, prompt.version) if out is not None else None
        if filled is not None:
            state.compose = filled
            break
    return state

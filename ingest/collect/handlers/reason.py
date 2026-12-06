"""`rqa-collect-reason` (06-collect-dates.md 14.5, Q01 · CL-17): reason summary of a new version.

One call per NEW / CHANGED versioned download result (the state machine's Choice after
`DownloadDocument`). Reads the stored body (`raw/...`), cuts the agency's reason text, asks the
`reason` model through the LLM port (`reason.summarize`) and, when a summary is kept, writes
`reason_summary` · `reason_quote` · `reason_verdict` (+ `unsure` in `check_codes`) to the version
item and `reason_summary` · `reason_quote` (+ `check_needed`) to the result row of this run. It
never writes Aurora or `kg.judgement` (D-102) and never touches dates.

The return value is the download result with the outcome fields added (finalize counts the quote
pass rate). A model error leaves the row as it was (`reason_outcome = model_error`); only
Lambda-level failures reach the state machine's Catch, which also passes the result on unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from rqa_common.config import Thresholds, thresholds
from rqa_common.enums import CollectStatus, check_codes, pick_check_needed
from rqa_common.errors import ConfigError, RqaError
from rqa_common.logging import RqaLogger, get_logger
from rqa_common.ports import LLM, runtime

from .. import core, prompts, reason
from ..store import Store, doc_pk, res_sk, ver_sk

MODEL_ERROR = "model_error"
UNREADABLE = "unreadable"
NEW_OR_CHANGED = (CollectStatus.NEW.value, CollectStatus.CHANGED.value)


@dataclass
class ReasonDeps:
    store: Store
    thresholds: Thresholds
    llm: LLM
    log: RqaLogger


def eligible(event: Mapping[str, Any]) -> bool:
    """NEW / CHANGED rows of a versioned kind that stored a body and a provisional version."""
    return (
        event.get("status") in NEW_OR_CHANGED
        and event.get("kind") in core.VERSIONED_KINDS
        and bool(event.get("s3_key"))
        and bool(event.get("version_id_provisional"))
        and bool(event.get("content_hash"))
        and bool(event.get("run_id"))
    )


def write(store: Store, event: Mapping[str, Any], outcome: reason.Outcome) -> str:
    """VER + RES of this run in one transaction. Returns the row's new `check_needed`."""
    pk = doc_pk(str(event["source"]), str(event["doc_id"]))
    vsk = ver_sk(str(event["version_id_provisional"]), str(event["content_hash"]))
    rsk = res_sk(str(event["run_id"]), str(event["site_code"]))
    ops: list[dict[str, Any]] = []
    new_check = str(event.get("check_needed") or "")
    for sk, extra in ((vsk, {"reason_verdict": outcome.verdict}), (rsk, {})):
        item = store.registry.get(pk, sk) or {}
        codes = check_codes([*(item.get("check_codes") or []), *outcome.check_codes])
        values: dict[str, Any] = {
            "reason_summary": outcome.summary,
            "reason_quote": outcome.quote,
            "check_codes": codes,
            "check_needed": pick_check_needed(codes),
            **extra,
        }
        if sk == rsk:
            new_check = values["check_needed"]
        ops.append(
            {
                "Update": {
                    "Key": {"PK": pk, "SK": sk},
                    "UpdateExpression": "SET " + ", ".join("#" + k + " = :" + k for k in values),
                    "ConditionExpression": "attribute_exists(SK)",
                    "ExpressionAttributeNames": {"#" + k: k for k in values},
                    "ExpressionAttributeValues": {":" + k: v for k, v in values.items()},
                }
            }
        )
    store.registry.transact(ops)
    return new_check


def run(event: Mapping[str, Any], deps: ReasonDeps) -> dict[str, Any]:
    out = dict(event)
    if not eligible(event):
        return out
    limits = reason.Limits.from_thresholds(deps.thresholds)
    try:
        text = core.text_of(deps.store.objects.get(str(event["s3_key"])))
    except Exception:  # an unreadable body was quarantined before; keep the row as it is
        text = None
    if text is None:
        out["reason_outcome"] = UNREADABLE
        return out
    source = reason.material(text, limits.material_max_chars)
    try:
        outcome = reason.summarize(
            deps.llm,
            source,
            prompts=(prompts.load("reason").text, prompts.load("reason_verify").text),
            limits=limits,
            doc_id=str(event.get("doc_id") or ""),
            title=str(event.get("title") or ""),
        )
    except RqaError as e:  # model throttled / unavailable: the row keeps empty columns
        deps.log.event(
            "collect.reason",
            run_id=event["run_id"],
            doc_id=event["doc_id"],
            outcome=MODEL_ERROR,
            code=e.code.value,
        )
        out["reason_outcome"] = MODEL_ERROR
        return out
    if outcome.status == reason.KEPT:
        out["check_needed"] = write(deps.store, event, outcome)
    out.update(outcome.result_fields())
    deps.log.event(
        "collect.reason",
        run_id=event["run_id"],
        doc_id=event["doc_id"],
        site_code=event.get("site_code"),
        outcome=outcome.status,
        verdict=outcome.verdict or None,
        attempts=outcome.attempts,
        calls=outcome.calls,
        problems=outcome.problems,
    )
    return out


def from_env() -> ReasonDeps:
    from rqa_common.adapters.bedrock import BedrockLLM

    rt = runtime()
    if rt.registry is None or rt.object_store is None:
        raise ConfigError("the runtime profile needs registry and object_store adapters")
    return ReasonDeps(
        store=Store(rt.registry, rt.object_store),
        thresholds=thresholds(),
        llm=BedrockLLM(),
        log=get_logger("collect.reason"),
    )


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

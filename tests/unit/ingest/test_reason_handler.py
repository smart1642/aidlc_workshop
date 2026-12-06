"""`rqa-collect-reason` on moto + the fake site (06-collect-dates.md 14.5, Q01).

The download writes a NEW version; the reason step reads its body, asks a scripted fake model and
writes the version item and the result row. The result CSV row then carries columns 13 · 14.
"""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.handlers import finalize
from ingest.collect.handlers import reason as handler
from ingest.collect.handlers.deps import Deps
from ingest.collect.handlers.reason import ReasonDeps
from ingest.collect.store import doc_pk, res_sk, ver_sk
from rqa_common import collect_result
from rqa_common.errors import ThrottledError
from rqa_common.logging import get_logger
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import LONG_EN, make_pdf
from tests.unit.ingest.flow import run_all
from tests.unit.ingest.test_reason import ScriptedLLM

RUN = "collect-2026-12-04"
QUOTE = "the scope now covers fake devices"
PDF_REASON = make_pdf(
    [
        [LONG_EN[:90], LONG_EN[90:180]],
        [LONG_EN[180:], "Summary of changes: the scope now covers fake devices.", "End."],
    ]
)
SUMMARY = {"summary": "The scope was widened to fake devices.", "quote": QUOTE}


def _deps(deps: Deps, llm: Any) -> ReasonDeps:
    return ReasonDeps(
        store=deps.store, thresholds=deps.thresholds, llm=llm, log=get_logger("test.reason")
    )


def _first_run(deps: Deps) -> dict[str, Any]:
    deps.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/plain.pdf", PDF_REASON, content_type="application/pdf"
    )
    _, results, _ = run_all(deps, RUN)
    row = results["PUB-FDA-001"]
    assert row["status"] == "NEW"
    assert row["run_id"] == RUN
    return row


def _items(deps: Deps, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    pk = doc_pk(row["source"], row["doc_id"])
    ver = deps.store.registry.get(pk, ver_sk(row["version_id_provisional"], row["content_hash"]))
    res = deps.store.registry.get(pk, res_sk(RUN, row["site_code"]))
    assert ver is not None
    assert res is not None
    return ver, res


def test_correct_summary_fills_version_and_result_row(deps: Deps) -> None:
    row = _first_run(deps)
    llm = ScriptedLLM(SUMMARY, {"verdict": "CORRECT"})
    out = handler.run(row, _deps(deps, llm))
    assert out["reason_outcome"] == "kept"
    assert out["reason_verdict"] == "CORRECT"
    assert llm.calls[0]["payload"]["material"].startswith("Summary of changes:")
    ver, res = _items(deps, row)
    assert (ver["reason_summary"], ver["reason_quote"], ver["reason_verdict"]) == (
        SUMMARY["summary"],
        QUOTE,
        "CORRECT",
    )
    assert (res["reason_summary"], res["reason_quote"]) == (SUMMARY["summary"], QUOTE)
    csv_row = collect_result.result_row(res, ver, collect_result.today_kst())
    assert csv_row["reason_summary"] == SUMMARY["summary"]
    assert csv_row["reason_quote"] == QUOTE
    assert "unsure" not in res["check_codes"]


def test_unsure_adds_the_check_code_to_both_items(deps: Deps) -> None:
    row = _first_run(deps)
    out = handler.run(row, _deps(deps, ScriptedLLM(SUMMARY, {"verdict": "UNSURE"})))
    ver, res = _items(deps, row)
    assert "unsure" in ver["check_codes"]
    assert "unsure" in res["check_codes"]
    assert ver["reason_verdict"] == "UNSURE"
    # unsure has the lowest priority (D-038): an earlier code of the row stays first
    assert res["check_needed"] == out["check_needed"] == (row["check_needed"] or "unsure")


def test_wrong_writes_nothing(deps: Deps) -> None:
    row = _first_run(deps)
    out = handler.run(row, _deps(deps, ScriptedLLM(SUMMARY, {"verdict": "WRONG"})))
    assert out["reason_outcome"] == "wrong"
    ver, res = _items(deps, row)
    assert (ver["reason_summary"], ver["reason_quote"]) == ("", "")
    assert "reason_verdict" not in ver
    assert res["reason_summary"] == ""


def test_no_material_and_ineligible_rows_make_no_call(deps: Deps) -> None:
    _, results, _ = run_all(deps, RUN)  # the default fake PDF has no reason heading
    llm = ScriptedLLM()
    out = handler.run(results["PUB-FDA-001"], _deps(deps, llm))
    assert out["reason_outcome"] == "no_material"
    blocked = results["PUB-FDA-004"]
    assert handler.run(blocked, _deps(deps, llm)) == blocked
    unchanged = {**results["PUB-FDA-001"], "status": "UNCHANGED"}
    assert "reason_outcome" not in handler.run(unchanged, _deps(deps, llm))
    assert llm.calls == []


class Throttled:
    def structured(self, *a: Any, **k: Any) -> dict[str, Any]:
        raise ThrottledError("AWS error ThrottlingException")


def test_model_error_keeps_the_row(deps: Deps) -> None:
    row = _first_run(deps)
    out = handler.run(row, _deps(deps, Throttled()))
    assert out["reason_outcome"] == "model_error"
    _, res = _items(deps, row)
    assert res["reason_summary"] == ""


def test_unreadable_body_keeps_the_row(deps: Deps) -> None:
    row = _first_run(deps)
    deps.store.objects.put(row["s3_key"], b"\x00\x01 not a document")
    out = handler.run(row, _deps(deps, ScriptedLLM()))
    assert out["reason_outcome"] == "unreadable"


def test_from_env_on_the_fake_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "fake")
    d = handler.from_env()
    assert d.store.registry is not None
    assert handler.run({"status": "BLOCKED"}, d) == {"status": "BLOCKED"}


def test_flow_with_the_reason_step_reports_the_pass_rate(deps: Deps) -> None:
    deps.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/plain.pdf", PDF_REASON, content_type="application/pdf"
    )
    llm = ScriptedLLM(SUMMARY, {"verdict": "CORRECT"})
    _, results, fin = run_all(deps, RUN, reason_llm=llm)
    assert results["PUB-FDA-001"]["reason_outcome"] == "kept"
    assert results["PUB-FDA-002"]["reason_outcome"] == "no_material"
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["reason"]["tried"] == 1
    assert summary["reason"]["rate"] == 1.0
    assert not any("pass rate" in w for w in summary["warnings"])
    md = deps.store.objects.get(finalize.summary_key(RUN, "md")).decode()
    assert "## 사유 요약 (Q01)" in md
    # the dup row (PUB-FDA-007) copies the result row after the reason step
    dup = deps.store.registry.get("DOC#FDA#PUB-FDA-001", res_sk(RUN, "PUB-FDA-007"))
    assert dup is not None
    assert dup["reason_quote"] == QUOTE


def test_low_pass_rate_is_warned(deps: Deps) -> None:
    deps.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/plain.pdf", PDF_REASON, content_type="application/pdf"
    )
    bad = {"summary": "s", "quote": "a quote that is not in the material"}
    _, _, fin = run_all(deps, RUN, reason_llm=ScriptedLLM(bad, bad))
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["reason"]["rate"] == 0.0
    assert any("reason.quote_pass_min" in w for w in summary["warnings"])

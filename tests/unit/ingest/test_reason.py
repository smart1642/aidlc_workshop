"""Reason summary (06-collect-dates.md 14.5, Q01): material, quote check, verify branches.

The model is a scripted fake: no Bedrock call. Pass rate over a fixture set is measured here as
the fake-model evidence; the real rate is measured by a person (H-96).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from ingest.collect import prompts, reason
from ingest.collect.reason import Limits
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError

MATERIAL_KO = (
    "부칙 생략. 【제정·개정이유】 의약품 제조 기록의 보관 기간을 3년에서 5년으로 늘려 "
    "추적성을 높이려는 것임. 【주요내용】 가. 기록 보관 기간 연장(안 제4조)."
)
LIMITS = Limits(quote_min_chars=8, summary_max_chars=300, material_max_chars=4000)
PROMPTS = ("generate", "verify")


class ScriptedLLM:
    """Answers `structured` calls from a list, keeps every call."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []

    def converse(self, *a: Any, **k: Any) -> dict[str, Any]:  # pragma: no cover - not used
        raise AssertionError("converse is not used by the reason step")

    def structured(
        self, node: str, messages: list[dict[str, Any]], schema: dict[str, Any], **kw: Any
    ) -> dict[str, Any]:
        payload = json.loads(messages[0]["content"][0]["text"])
        self.calls.append({"node": node, "payload": payload, "schema": schema, **kw})
        return self.answers.pop(0)


def _src() -> str:
    return reason.material(MATERIAL_KO, 4000)


GOOD = {
    "summary": "제조 기록 보관 기간을 3년에서 5년으로 늘렸다.",
    "quote": "보관 기간을 3년에서 5년으로 늘려",
}


# --- material -------------------------------------------------------------------------------


def test_material_starts_at_the_reason_heading_and_folds_whitespace() -> None:
    m = reason.material("Title\n\nRevision   history\nRev. 1:\tfixed the scope.", 4000)
    assert m == "Revision history Rev. 1: fixed the scope."
    assert _src().startswith("제정·개정이유】")


def test_material_is_empty_without_a_heading_and_capped() -> None:
    assert reason.material("1. Scope. Nothing about why.", 4000) == ""
    assert reason.material("", 4000) == ""
    assert len(reason.material("Summary of changes " + "x" * 100, 30)) == 30


# --- quote check and the two attempts --------------------------------------------------------


def test_correct_keeps_summary_and_quote_without_check_code() -> None:
    llm = ScriptedLLM(GOOD, {"verdict": "CORRECT"})
    out = reason.summarize(llm, _src(), prompts=PROMPTS, limits=LIMITS, doc_id="D", title="t")
    assert (out.status, out.verdict, out.summary, out.quote) == (
        "kept",
        "CORRECT",
        GOOD["summary"],
        GOOD["quote"],
    )
    assert out.check_codes == []
    assert out.quote_ok_first
    assert out.attempts == 1
    assert out.calls == 2
    # the verify call sees only the quote and the summary (06 14.5 "검증")
    assert llm.calls[1]["payload"] == {"quote": GOOD["quote"], "summary": GOOD["summary"]}
    assert llm.calls[1]["system"] == "verify"
    assert {c["node"] for c in llm.calls} == {"reason"}
    assert llm.calls[0]["payload"]["material"] == _src()


def test_unsure_keeps_both_and_adds_unsure() -> None:
    out = reason.summarize(
        ScriptedLLM(GOOD, {"verdict": "unsure"}), _src(), prompts=PROMPTS, limits=LIMITS
    )
    assert (out.status, out.verdict) == ("kept", "UNSURE")
    assert out.check_codes == ["unsure"]


def test_wrong_drops_summary_and_quote() -> None:
    out = reason.summarize(
        ScriptedLLM(GOOD, {"verdict": "WRONG"}), _src(), prompts=PROMPTS, limits=LIMITS
    )
    assert (out.status, out.summary, out.quote, out.verdict) == ("wrong", "", "", "WRONG")
    assert out.check_codes == []
    assert out.quote_ok  # the quote itself passed; the verdict dropped it


def test_unreadable_verdict_counts_as_unsure() -> None:
    out = reason.summarize(
        ScriptedLLM(GOOD, {"_stop_reason": "refusal"}), _src(), prompts=PROMPTS, limits=LIMITS
    )
    assert out.verdict == "UNSURE"
    assert "verdict_unreadable" in out.problems


@pytest.mark.parametrize(
    ("bad", "problem"),
    [
        (
            {"summary": "보관 기간 연장", "quote": "보관 기간을 3년에서 5년으로 늘린다"},
            "quote_not_in_material",
        ),
        ({"summary": "보관 기간 연장", "quote": "3년에서"}, "quote_short"),
        ({"summary": "", "quote": GOOD["quote"]}, "empty_summary"),
        ({"summary": "가" * 301, "quote": GOOD["quote"]}, "summary_too_long"),
        ({"summary": "2027년부터 5년 보관", "quote": GOOD["quote"]}, "number_not_in_material"),
    ],
)
def test_a_bad_answer_is_asked_once_more(bad: dict[str, str], problem: str) -> None:
    llm = ScriptedLLM(bad, GOOD, {"verdict": "CORRECT"})
    out = reason.summarize(llm, _src(), prompts=PROMPTS, limits=LIMITS)
    assert out.status == "kept"
    assert out.problems == [problem]
    assert (out.attempts, out.quote_ok_first, out.calls) == (2, False, 3)


def test_two_bad_answers_drop_without_verify() -> None:
    bad = {"summary": "요약", "quote": "원문에 없는 인용 문장입니다"}
    llm = ScriptedLLM(bad, bad)
    out = reason.summarize(llm, _src(), prompts=PROMPTS, limits=LIMITS)
    assert (out.status, out.summary, out.quote, out.verdict) == ("quote_failed", "", "", "")
    assert out.calls == 2
    assert not out.quote_ok


def test_no_material_makes_no_call() -> None:
    llm = ScriptedLLM()
    out = reason.summarize(llm, "  ", prompts=PROMPTS, limits=LIMITS)
    assert out.status == "no_material"
    assert llm.calls == []


def test_limits_from_thresholds() -> None:
    lim = Limits.from_thresholds(thresholds())
    assert (lim.quote_min_chars, lim.summary_max_chars) == (8, 300)
    assert thresholds().get_float("reason.quote_pass_min") == 0.7


# --- pass rate (fake-model measurement over a fixture set) -----------------------------------


def test_pass_rate_over_a_fixture_set() -> None:
    rows: list[dict[str, Any]] = []
    scripts = [
        (GOOD, {"verdict": "CORRECT"}),
        (GOOD, {"verdict": "UNSURE"}),
        ({"summary": "x", "quote": "없는 인용 문장입니다"}, GOOD, {"verdict": "CORRECT"}),
        ({"summary": "x", "quote": "없는 인용 문장입니다"}, {"summary": "x", "quote": "없다"}),
        (GOOD, {"verdict": "WRONG"}),
    ]
    for answers in scripts:
        out = reason.summarize(ScriptedLLM(*answers), _src(), prompts=PROMPTS, limits=LIMITS)
        rows.append({"status": "NEW", **out.result_fields()})
    no_mat = reason.summarize(ScriptedLLM(), "", prompts=PROMPTS, limits=LIMITS)
    rows += [{"status": "NEW", **no_mat.result_fields()}, {"status": "UNCHANGED"}]
    rate = reason.pass_rate(rows)
    assert rate == {
        "tried": 5,
        "quote_ok": 4,
        "quote_ok_first": 3,
        "rate": 0.8,
        "verdicts": {"CORRECT": 2, "WRONG": 1, "UNSURE": 1},
        "calls": 2 + 2 + 3 + 2 + 2,
    }
    assert reason.pass_rate([])["rate"] is None


# --- prompts are locked files ---------------------------------------------------------------


def test_prompts_load_with_their_versions() -> None:
    gen, ver = prompts.load("reason"), prompts.load("reason_verify")
    assert (gen.version, ver.version) == ("reason@1", "reason_verify@1")
    assert not gen.text.startswith("<!--")
    assert "date" in gen.text
    assert "quote" in gen.text
    assert "CORRECT" in ver.text
    assert "UNSURE" in ver.text


def _copy_prompts(tmp_path: Path) -> Path:
    for p in prompts.PROMPT_DIR.iterdir():
        if p.suffix in (".md", ".lock"):
            (tmp_path / p.name).write_bytes(p.read_bytes())
    return tmp_path


def test_changed_prompt_without_new_version_is_refused(tmp_path: Path) -> None:
    d = _copy_prompts(tmp_path)
    (d / "reason.md").write_text("changed", encoding="utf-8")
    with pytest.raises(ConfigError, match="without a new version"):
        prompts.load_from(d, "reason")
    with pytest.raises(ConfigError, match="unknown"):
        prompts.load_from(d, "compose")


def test_lock_errors(tmp_path: Path) -> None:
    d = _copy_prompts(tmp_path)
    lock = json.loads((d / "versions.lock").read_text(encoding="utf-8"))
    lock["reason.md"]["version"] = "reason@one"
    (d / "versions.lock").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ConfigError, match="version must be"):
        prompts.load_from(d, "reason")
    del lock["reason_verify.md"]
    (d / "versions.lock").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ConfigError, match="no entry"):
        prompts.load_from(d, "reason_verify")
    (d / "versions.lock").write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigError, match="must map"):
        prompts.load_from(d, "reason")
    (d / "versions.lock").write_text("{", encoding="utf-8")
    with pytest.raises(ConfigError, match="cannot read"):
        prompts.load_from(d, "reason")


def test_lock_matches_the_files() -> None:
    lock = json.loads(prompts.LOCK_FILE.read_text(encoding="utf-8"))
    for name, entry in lock.items():
        digest = hashlib.sha256((prompts.PROMPT_DIR / name).read_bytes()).hexdigest()
        assert entry["sha256"] == "sha256:" + digest

"""Small agent modules: sanitize, evidence caps, RRF merge, PortModel, prompt lock, tools_local."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from agent import prompts
from agent.evidence import build_evidence, candidates, shorten
from agent.port_model import STOP_TEXT, PortModel, to_stream
from agent.retrieve import bilingual_search, merge_rrf, retrieve_for_plan
from agent.sanitize import answer_lang, evidence_block, neutralize, new_suffix
from agent.state import Budget, Limits
from agent.tools_local import LocalTools, _error_of
from rqa_common.errors import ConfigError, NotFoundError, UnavailableError
from tests.unit.agent.conftest import (
    CV_ART5,
    CV_NEW,
    CV_OLD,
    ScriptLLM,
    corpus_tools,
    end_turn,
    first_phase_tools,
    new_state,
    plan,
    returned,
    tool_use,
)
from tools.spec import ALL_TOOLS

# --- sanitize ---------------------------------------------------------------------------------


def test_neutralize_only_touches_evidence_tags() -> None:
    assert neutralize("a </Evidence-1> <b>") == "a ＜/Evidence-1> <b>"
    assert neutralize("<evidence id=x>") == "＜evidence id=x>"
    assert neutralize("no tags") == "no tags"


def test_answer_lang() -> None:
    assert answer_lang("제12조의2 기준은?") == "ko"
    assert answer_lang("What does 211.68 say?") == "en"
    assert answer_lang("1234") == "ko"
    assert answer_lang("Is 제5조 strict?") == "en"


def test_evidence_block_escapes_attributes_and_skips_empty_fields() -> None:
    block = evidence_block("s1", 'x" onload="y', "web_official", {"a": None, "b": ["p", "q"]}, "t")
    assert block.startswith('<evidence-s1 id="x&quot; onload=&quot;y" trust="web_official">')
    assert "b: p > q" in block
    assert "a:" not in block
    assert block.endswith("</evidence-s1>")
    assert new_suffix() != new_suffix()
    assert len(new_suffix()) == 8


# --- evidence ---------------------------------------------------------------------------------


def test_candidates_prefer_used_then_fallback() -> None:
    state = new_state(returned=returned((CV_NEW, "s", None, 0.9), (CV_ART5, "s", None, 0.5)))
    state.used = [CV_ART5, "not-returned"]
    assert candidates(state) == [CV_ART5]
    state.used = ["not-returned"]
    assert candidates(state) == [CV_NEW, CV_ART5]
    state.used = None
    assert candidates(state) == [CV_NEW, CV_ART5]


def test_shorten_keeps_head_and_pieces() -> None:
    assert shorten("짧은 글", [], 100, 20) == "짧은 글"
    text = "첫 문장이다. " + " ".join("문장" + str(i) + "입니다." for i in range(800))
    out = shorten(text, [3], 500, 20)
    assert len(out) <= 500
    assert out.startswith("첫 문장이다.")


def test_build_evidence_reads_drops_drafts_and_errors() -> None:
    tools, sql, _ = corpus_tools()
    state = new_state(
        plan=plan("q"),
        returned=returned(
            (CV_NEW, "s", None, 0.9),
            (CV_ART5, "s", None, 0.8),
            ("MFDS/X/1@2020-01-01", "s", None, 0.7),
        ),
    )
    draft = dict(next(c for c in sql.corpus["clauses"] if c["clause_ver_id"] == CV_ART5))
    state.evidence_cache[CV_ART5] = {**draft, "doc_status": "draft"}
    build_evidence(state, tools)
    assert [e["clause_ver_id"] for e in state.evidence] == [CV_NEW]
    assert state.tool_errors[0]["code"] == "NOT_FOUND"
    assert state.budget.code_calls == 2


def test_build_evidence_caps() -> None:
    tools, _, _ = corpus_tools()
    limits = Limits.from_thresholds()
    small = Limits(**{**limits.__dict__, "max_clauses": 1, "max_code_calls": 5})
    state = new_state(returned=returned((CV_NEW, "s", None, 0.9), (CV_ART5, "s", None, 0.8)))
    state.budget = Budget(small)
    build_evidence(state, tools)
    assert len(state.evidence) == 1
    assert state.evidence_truncated
    tight = Limits(**{**limits.__dict__, "max_chars_total": 10})
    state = new_state(returned=returned((CV_NEW, "s", None, 0.9)))
    state.budget = Budget(tight)
    build_evidence(state, tools)
    assert state.evidence == []
    assert state.evidence_truncated
    none = Limits(**{**limits.__dict__, "max_code_calls": 0})
    state = new_state(returned=returned((CV_NEW, "s", None, 0.9)))
    state.budget = Budget(none)
    build_evidence(state, tools)
    assert state.evidence == []


# --- retrieve ---------------------------------------------------------------------------------


def _items(*ids: str, score: float = 0.5) -> list[dict[str, Any]]:
    return [{"clause_ver_id": i, "score": score} for i in ids]


def test_merge_rrf_order_ties_and_best_score() -> None:
    merged = merge_rrf([_items("a", "b"), [{"clause_ver_id": "b", "score": 0.9}, *_items("a")]], 60)
    assert [m["clause_ver_id"] for m in merged] == ["a", "b"]  # tie: the original language wins
    assert merged[1]["score"] == 0.9
    assert merge_rrf([], 60) == []
    assert [m["clause_ver_id"] for m in merge_rrf([_items("x"), _items("y", "x")], 60)] == [
        "x",
        "y",
    ]


def test_bilingual_search_passes_the_translated_query_once() -> None:
    calls: list[dict[str, Any]] = []

    def call(name: str, args: Any) -> dict[str, Any]:
        calls.append(dict(args))
        items = [{**i, "score_source": "rerank"} for i in _items("a", "b", "c")]
        return {
            "status": "ok",
            "result": {"items": items, "notices": [], "rerank_fallback": False},
        }

    trace: dict[str, Any] = {}
    p = plan("질문", queries={"ko": "질문", "en": "question"})
    env = bilingual_search(call, {"query": "질문", "top_k": 2, "query_translated": "x"}, p, trace)
    assert len(calls) == 1  # Q11: the tool retrieves both languages itself
    assert calls[0]["query_translated"] == "question"  # from the plan, not the model's value
    assert calls[0]["lang"] == "ko"
    assert [i["clause_ver_id"] for i in env["result"]["items"]] == ["a", "b"]
    assert [q["lang"] for q in trace["queries"]] == ["ko", "en"]
    assert trace["merged"] == ["a", "b"]
    assert trace["rerank_fallback"] is False
    assert trace["score_source"] == ["rerank"]

    # no other-language query in the plan: no query_translated
    bilingual_search(call, {"query": "질문"}, plan("질문", queries={"ko": "질문"}))
    assert "query_translated" not in calls[-1]


def test_bilingual_search_returns_an_error_envelope_unchanged() -> None:
    def down(name: str, args: Any) -> dict[str, Any]:
        return {"status": "error", "error": {"code": "THROTTLED"}}

    trace: dict[str, Any] = {}
    p = plan("질문", queries={"ko": "질문", "en": "question"})
    env = bilingual_search(down, {"query": "질문"}, p, trace)
    assert env == {"status": "error", "error": {"code": "THROTTLED"}}
    assert {q["status"] for q in trace["queries"]} == {"error"}
    assert "merged" not in trace


def test_retrieve_for_plan_runs_each_sub_question() -> None:
    tools, _, kb = corpus_tools()
    p = plan(
        "q",
        sub_questions=[{"text": "중대한 일탈 보고", "agency": "MFDS"}, {"text": "청정 구역"}],
        queries={"ko": "중대한 일탈 보고 청정 구역", "en": "deviation report"},
        filters={"agency": ["MFDS"], "include_draft": False},
    )
    trace: dict[str, Any] = {}
    items = retrieve_for_plan(p, trace, call=tools.call_full, rrf_k=60, as_of="2022-01-01")
    ids = [i["clause_ver_id"] for i in items]
    assert CV_OLD in ids
    assert CV_NEW not in ids
    assert set(trace["subs"]) == {"중대한 일탈 보고", "청정 구역"}
    # per sub-question one call (ko + en inside the tool) and, with fewer MFDS items than top_k,
    # one relaxed pass without the agency filter (09 2.1 step 10): 2 x (2 + 2)
    assert len(kb.calls) == 8
    assert all(sub.get("agency_relaxed") for sub in trace["subs"].values())


# --- port model ---------------------------------------------------------------------------------


def _collect(model: PortModel, specs: Any = None) -> list[dict[str, Any]]:
    async def go() -> list[dict[str, Any]]:
        return [e async for e in model.stream([{"role": "user", "content": []}], specs, "sys")]

    return asyncio.run(go())


def test_port_model_streams_tool_use_and_counts() -> None:
    budget = Budget(Limits.from_thresholds())
    seen: list[Any] = []
    llm = ScriptLLM(router=[tool_use("get_clause", {"clause_ver_id": "x"})])
    model = PortModel(llm, budget, max_tokens=99, on_response=seen.append)
    events = _collect(model, [{"name": "get_clause"}])
    assert events[1]["contentBlockStart"]["start"]["toolUse"]["name"] == "get_clause"
    assert json.loads(events[2]["contentBlockDelta"]["delta"]["toolUse"]["input"]) == {
        "clause_ver_id": "x"
    }
    assert events[-2] == {"messageStop": {"stopReason": "tool_use"}}
    assert budget.llm_calls == 1
    assert budget.tokens_in == 10
    assert seen
    model.update_config(max_tokens=5)
    assert model.get_config() == {"max_tokens": 5}
    with pytest.raises(NotImplementedError):
        model.structured_output(dict, [])  # type: ignore[arg-type]


def test_port_model_stops_without_a_call_when_the_deadline_passed() -> None:
    ticks = iter([0.0, 100.0, 100.0, 100.0])
    budget = Budget(Limits.from_thresholds(), clock=lambda: next(ticks))
    llm = ScriptLLM()
    model = PortModel(llm, budget)
    events = _collect(model)
    assert events[1] == {"contentBlockDelta": {"delta": {"text": STOP_TEXT}}}
    assert model.stopped_by_budget
    assert budget.hit == "router_deadline"
    assert llm.calls == []


def test_to_stream_skips_unknown_blocks() -> None:
    response = end_turn("hi")
    response["output"]["message"]["content"].append({"image": {}})
    response.pop("usage")
    events = to_stream(response)
    assert [next(iter(e)) for e in events] == [
        "messageStart",
        "contentBlockDelta",
        "contentBlockStop",
        "messageStop",
    ]


# --- prompts ------------------------------------------------------------------------------------


def test_prompts_load_with_version_and_without_the_header() -> None:
    p = prompts.load("compose")
    assert p.version == "compose@1"
    assert not p.text.startswith("<!--")
    assert prompts.versions() == {
        "query": "query@2",
        "router": "router@2",
        "evaluate": "evaluate@1",
        "compose": "compose@1",
    }


def test_prompt_changed_without_a_new_version_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "query.md").write_bytes((prompts.PROMPT_DIR / "query.md").read_bytes())
    lock = json.loads(prompts.LOCK_FILE.read_text(encoding="utf-8"))
    (tmp_path / "versions.lock").write_text(json.dumps({"query.md": lock["query.md"]}), "utf-8")
    monkeypatch.setattr(prompts, "PROMPT_DIR", tmp_path)
    monkeypatch.setattr(prompts, "LOCK_FILE", tmp_path / "versions.lock")
    prompts.load.cache_clear()
    try:
        assert prompts.load("query").version == "query@2"
        prompts.load.cache_clear()
        (tmp_path / "query.md").write_text("<!-- query@1 -->\nchanged", encoding="utf-8")
        with pytest.raises(ConfigError, match="without a new version"):
            prompts.load("query")
        with pytest.raises(ConfigError, match="unknown prompt"):
            prompts.load("grader")
        with pytest.raises(ConfigError, match="no entry"):
            prompts.load("router")
        (tmp_path / "versions.lock").write_text("[]", encoding="utf-8")
        with pytest.raises(ConfigError, match="must map"):
            prompts.load("query")
        (tmp_path / "versions.lock").write_text("{", encoding="utf-8")
        with pytest.raises(ConfigError, match="cannot read"):
            prompts.load("query")
        lock = {"query.md": {"version": "q1", "sha256": prompts.file_sha256(tmp_path / "query.md")}}
        (tmp_path / "versions.lock").write_text(json.dumps(lock), encoding="utf-8")
        with pytest.raises(ConfigError, match="version must be"):
            prompts.load("query")
    finally:
        prompts.load.cache_clear()


def test_lock_matches_the_files_in_the_repository() -> None:
    lock = json.loads(prompts.LOCK_FILE.read_text(encoding="utf-8"))
    for name, entry in lock.items():
        assert prompts.file_sha256(prompts.PROMPT_DIR / name) == entry["sha256"]
        first = (prompts.PROMPT_DIR / name).read_text("utf-8").splitlines()[0]
        assert first.startswith("<!--")
        assert entry["version"] in first


# --- tools_local --------------------------------------------------------------------------------


def test_local_tools_names_specs_read() -> None:
    tools, _, _ = corpus_tools()
    assert tools.names() == list(ALL_TOOLS)
    assert first_phase_tools().names() == ["search_clauses", "get_clause", "revision_chain"]
    assert len(first_phase_tools().model_specs()) == 3
    assert all("json" in s["inputSchema"] for s in tools.model_specs())
    assert tools.read(CV_NEW)["clause_ver_id"] == CV_NEW
    with pytest.raises(NotFoundError):
        tools.read("MFDS/X/1@2020-01-01")


def test_error_of_maps_codes() -> None:
    assert isinstance(_error_of({"code": "NOT_FOUND", "message": "m", "hint": "h"}), NotFoundError)
    assert isinstance(_error_of({"code": "WHAT"}), UnavailableError)
    assert _error_of({"code": "UNAVAILABLE"}).hint is None


def test_local_tools_read_without_a_clause() -> None:
    class Empty(LocalTools):
        def call_full(self, name: str, args: Any) -> dict[str, Any]:
            return {"status": "ok", "result": {"clause": None}}

    with pytest.raises(UnavailableError):
        Empty(corpus_tools()[0].deps).read("x")

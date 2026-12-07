"""kg/about.py: ABOUT proposal · verification · work plan with a fake LLM (08-graph.md 9)."""

from __future__ import annotations

from typing import Any

import pytest

from kg import about as AB
from kg import tbox
from rqa_common.adapters.fake import FakeLLM
from rqa_common.errors import ConfigError, InvalidError, ThrottledError

pytestmark = pytest.mark.py39

T = tbox.load()
TEXT = AB.Text(
    clause_key="MFDS/KGT-ABOUT/제5조",
    clause_ver_id="MFDS/KGT-ABOUT/제5조@2026-01-01",
    text_sha="sha256:" + "a" * 64,
    text="제조업자는 중대한 일탈이 발생하면 원인을 조사하고 시정 조치를 기록하여야 한다.",
)
VERSION = AB.prompt_version()


def judge(llm: FakeLLM, max_calls: int = 10) -> AB.AboutJudge:
    return AB.AboutJudge(llm, T, max_topics=3, max_calls=max_calls, text_max_chars=4000)


def proposal(*picks: tuple[str, str]) -> dict[str, Any]:
    return {
        "clause_ver_id": TEXT.clause_ver_id,
        "topics": [{"id": i, "quote": q} for i, q in picks],
    }


def verdicts(*pairs: tuple[str, str]) -> dict[str, Any]:
    return {"verdicts": [{"id": i, "verdict": v} for i, v in pairs]}


def test_prompts_are_locked_and_versioned() -> None:
    assert VERSION == "about_propose@1+about_verify@1"
    assert "closed list" in AB.load_prompt("about_propose").text
    assert not AB.load_prompt("about_verify").text.startswith("<!--")
    with pytest.raises(ConfigError):
        AB.load_prompt("other")


def test_propose_then_verify() -> None:
    llm = FakeLLM()
    llm.script(
        AB.PROPOSE_NODE,
        proposal(
            ("deviation_capa", "중대한 일탈"),
            ("documentation", "기록하여야"),
            ("not_a_topic", "일탈"),  # outside the closed list -> dropped
            ("training", "교육 훈련"),  # quote not in the text -> dropped
        ),
    )
    llm.script(AB.VERIFY_NODE, verdicts(("deviation_capa", "CORRECT"), ("documentation", "WRONG")))
    j = judge(llm)
    work = AB.plan_work([TEXT], [], VERSION)
    got = j.run(work, {TEXT.subject: TEXT})
    assert [(v.topic, v.verdict, v.quote) for v in got] == [
        ("deviation_capa", "CORRECT", "중대한 일탈"),
        ("documentation", "WRONG", "기록하여야"),
    ]
    assert j.calls == 2
    assert [c.args["node"] for c in llm.calls] == ["kg_propose", "kg_verify"]
    assert len(j.dropped) == 2
    assert {v.subject for v in got} == {"MFDS/KGT-ABOUT/제5조#sha256:" + "a" * 64}


def test_unanswered_link_is_unsure_and_a_failed_verify_records_nothing() -> None:
    llm = FakeLLM()
    llm.script(AB.PROPOSE_NODE, proposal(("deviation_capa", "일탈")))
    llm.script(AB.VERIFY_NODE, {"verdicts": [{"id": "other", "verdict": "CORRECT"}]})
    got = judge(llm).run(AB.plan_work([TEXT], [], VERSION), {TEXT.subject: TEXT})
    assert [v.verdict for v in got] == ["UNSURE"]
    failing = FakeLLM()
    failing.script(AB.PROPOSE_NODE, proposal(("deviation_capa", "일탈")))
    failing.script(AB.VERIFY_NODE, {"_stop_reason": "refusal"})
    assert judge(failing).run(AB.plan_work([TEXT], [], VERSION), {TEXT.subject: TEXT}) == []


class Flaky(FakeLLM):
    """Raises the scripted errors first, then answers from the script."""

    def __init__(self, errors: list[Exception]) -> None:
        super().__init__()
        self.errors = errors

    def structured(self, node: str, messages: Any, schema: Any, **kw: Any) -> dict[str, Any]:
        if self.errors:
            raise self.errors.pop(0)
        return super().structured(node, messages, schema, **kw)


def test_retryable_error_is_tried_once_more_and_others_give_up() -> None:
    llm = Flaky([ThrottledError("slow down")])
    llm.script(AB.PROPOSE_NODE, proposal(("deviation_capa", "일탈")))
    j = judge(llm)
    assert j.propose(TEXT) == [("deviation_capa", "일탈")]
    assert j.errors == ["THROTTLED"]
    hard = Flaky([InvalidError("bad request")])
    hard.script(AB.PROPOSE_NODE, proposal(("deviation_capa", "일탈")))
    assert judge(hard).propose(TEXT) == []


def test_budget_stops_before_a_verify_it_cannot_pay() -> None:
    llm = FakeLLM()
    llm.script(AB.PROPOSE_NODE, proposal(("deviation_capa", "일탈")))
    j = judge(llm, max_calls=1)
    assert j.run(AB.plan_work([TEXT], [], VERSION), {TEXT.subject: TEXT}) == []
    assert j.exhausted


def test_plan_work_skips_judged_texts_and_reverifies_old_unsure() -> None:
    other = AB.Text("MFDS/KGT-ABOUT/제6조", "MFDS/KGT-ABOUT/제6조@2026-01-01", "sha256:b", "x")
    rows = [
        {"subject": TEXT.subject, "object": "Topic:deviation_capa", "verdict": "CORRECT",
         "prompt_version": "about_propose@0+about_verify@0"},
        {"subject": TEXT.subject, "object": "Topic:documentation", "verdict": "UNSURE",
         "prompt_version": "about_propose@0+about_verify@0"},
        {"subject": other.subject, "object": "Topic:training", "verdict": "WRONG",
         "prompt_version": VERSION},
    ]  # fmt: skip
    work = AB.plan_work([TEXT, other], rows, VERSION)
    assert work.propose == []
    assert work.reverify == {TEXT.subject: ["documentation"]}
    assert work.skipped == 1
    fresh = AB.plan_work([TEXT], [], VERSION)
    assert fresh.propose == [TEXT]
    llm = FakeLLM()
    llm.script(AB.VERIFY_NODE, verdicts(("documentation", "CORRECT")))
    got = judge(llm).run(work, {TEXT.subject: TEXT, other.subject: other})
    assert [(v.topic, v.verdict, v.quote) for v in got] == [("documentation", "CORRECT", None)]


def test_schemas_close_the_lists() -> None:
    s = AB.propose_schema(["a", "b"], 3)
    assert s["properties"]["topics"]["maxItems"] == 3
    assert s["properties"]["topics"]["items"]["properties"]["id"]["enum"] == ["a", "b"]
    v = AB.verify_schema(["a"])
    assert v["properties"]["verdicts"]["items"]["properties"]["verdict"]["enum"] == [
        "CORRECT",
        "WRONG",
        "UNSURE",
    ]
    assert AB.tagged("clause", "<b>x</b>", 5) == "<clause>&lt;b&gt;x&lt;</clause>"

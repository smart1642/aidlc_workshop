"""glue/kg_load.py through glue/load.py on fakes: Q10 rows, TBox gate, reviews, presence, queue,
export and the kg-propose stage (08-graph.md 4 · 9 · 10 · 11, KG-08 ~ KG-12)."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from glue import about_load as AL
from glue import abox_load as A
from glue import kg_load as KL
from glue import kg_propose as KP
from glue import load as L
from kg import about as AB
from kg import ids as kid
from kg import tbox
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeLLM
from rqa_common.errors import ConfigError
from tests.unit.glue.test_load import MANIFEST, RUN, World

pytestmark = pytest.mark.py39

T = tbox.load()
DOCS = [
    {"doc_id": "KGT-INSERT", "source": "MFDS", "replaces": ["KGT-OLD"]},
    {"doc_id": "KGT-SAMEDAY", "source": "MFDS"},
]
KEY1 = "MFDS/KGT-INSERT/제1조"
KEY2 = "MFDS/KGT-INSERT/제2조"


def ctx(t: tbox.TBox = T, docs: Any = DOCS) -> KL.KgContext:
    return KL.KgContext.build(t, docs)


def world(*names: str) -> World:
    w = World()
    for name in names or ("insert_middle",):
        vers = {"insert_middle": ("v1", "v2", "v3"), "same_day_r2": ("v1", "v2")}[name]
        for ver in vers:
            w.version(name, ver)
    w.seal()
    return w


def run(w: World, c: KL.KgContext, **kw: Any) -> dict[str, Any]:
    deps = w.deps()
    deps.kg = c
    for k, v in kw.pop("deps", {}).items():
        setattr(deps, k, v)
    return L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, **kw), deps)


def edges(w: World, label: str) -> list[dict[str, Any]]:
    return [e for e in w.sql.rows(A.EDGE_UPSERT_SQL) if e["label"] == label]


def sha(w: World, key: str, ver: str) -> str:
    for n in w.sql.rows(A.NODE_UPSERT_SQL):
        if n["id"] == "Clause:" + key + "@" + ver:
            return str(n["props"]["text_sha"])
    raise AssertionError(key)


def test_rule_edges_presence_and_replaced_target() -> None:
    w = world()
    w.sql.reg_windows = [{"doc_id": "KGT-OLD", "valid_from": 20100101, "valid_to": 20240101}]
    s = run(w, ctx())
    assert s["failed_docs"] == []
    assert s["kg_edges"] == {"ISSUED_BY": 1, "REPLACES": 1, "REFERENCES": 0, "ABOUT": 0}
    sup = [e for e in edges(w, kid.SUPERSEDES) if e["src"].startswith("RegulationVersion:")]
    assert len(sup) == 2
    assert {e["l3_status"] for e in w.sql.rows(A.EDGE_UPSERT_SQL)} == {None}
    assert [n["id"] for n in w.sql.rows(A.NODE_UPSERT_SQL) if n["label"] == "Agency"] == [
        "Agency:MFDS"
    ]
    presence = w.json(s3keys.PRESENCE_KEY)
    assert set(presence["nodes"]) == set(kid.ALL_NODE_LABELS)
    assert set(presence["edges"]) == set(kid.ALL_EDGE_LABELS)
    for key in ("edges_draft", "edges_by_source", "degree_max", "props"):
        assert key in presence
    tbox.check_presence(presence)  # the presence schema accepts the Q10 shape


def test_missing_replaced_target_is_skipped_not_a_violation() -> None:
    w = world()
    s = run(w, ctx())
    assert s["failed_docs"] == []
    assert s["kg_skipped"] == ["REPLACES KGT-INSERT -> KGT-OLD (not loaded)"]


def test_about_edges_from_verdicts_with_carry_and_review() -> None:
    w = world()
    run(w, ctx())  # first pass: learn the text_sha values
    s1 = sha(w, KEY1, "2024-01-01")
    s2 = sha(w, KEY2, "2025-01-01")
    w2 = world()
    w2.sql.judgements = [
        {"subject": KEY1 + "#" + s1, "object": "Topic:quality_system", "verdict": "CORRECT",
         "run_id": "ingest-2026-12-01", "prompt_version": "p"},
        {"subject": KEY2 + "#" + s2, "object": "Topic:documentation", "verdict": "UNSURE",
         "run_id": RUN, "prompt_version": "p"},
        {"subject": KEY2 + "#" + s2, "object": "Topic:training", "verdict": "WRONG",
         "run_id": RUN, "prompt_version": "p"},
        {"subject": KEY2 + "#" + s2, "object": "Topic:gone_topic", "verdict": "CORRECT",
         "run_id": RUN, "prompt_version": "p"},
    ]  # fmt: skip
    s = run(w2, ctx())
    assert s["failed_docs"] == []
    about = edges(w2, kid.ABOUT)
    by_src = {(e["src"].split("/")[-1], e["dst"]): e for e in about}
    # 제1조 has the same text in v1 and v2 (v3 differs): v2 carries v1's verdict
    v1 = by_src[("제1조@2024-01-01", "Topic:quality_system")]
    v2 = by_src[("제1조@2025-01-01", "Topic:quality_system")]
    assert v1["evidence"] == "judgement:ingest-2026-12-01"
    assert v2["evidence"] == "carry:" + KEY1 + "@2024-01-01"
    assert (v1["confidence"], v1["draft"], v1["l3_status"]) == (0.8, False, "auto_verified")
    unsure = [e for e in about if e["dst"] == "Topic:documentation"]
    assert {(e["confidence"], e["draft"], e["l3_status"]) for e in unsure} == {(0.5, True, None)}
    assert not [e for e in about if e["dst"] == "Topic:training"]  # WRONG makes no edge
    assert any("gone_topic" in x for x in s["kg_skipped"])
    topics = [n["id"] for n in w2.sql.rows(A.NODE_UPSERT_SQL) if n["label"] == "Topic"]
    assert sorted(set(topics)) == ["Topic:documentation", "Topic:quality_system"]
    kinds = [r["kind"] for r in w2.sql.reviews()]
    assert kinds.count("about_rejected") == len(unsure)
    assert any(w.startswith("KGT-INSERT: clauses without a topic") for w in s["kg_warnings"])


def test_tbox_violation_holds_the_document() -> None:
    broken = copy.deepcopy(T)
    broken.kg_schema["edges"]["ISSUED_BY"]["confidence"] = {"min": 0.5, "max": 0.9}
    w = world()
    s = run(w, ctx(broken))
    assert [d["doc_id"] for d in s["failed_docs"]] == ["KGT-INSERT"]
    assert "confidence outside" in s["failed_docs"][0]["reason"]
    assert [r["kind"] for r in w.sql.reviews()] == ["tbox_violation"]
    assert w.sql.rows(A.NODE_UPSERT_SQL) == []


def test_same_day_versions_raise_a_window_conflict_review() -> None:
    w = world("same_day_r2")
    s = run(w, ctx())
    assert s["failed_docs"] == []
    lines = [r for r in w.sql.reviews() if r["kind"] == "window_conflict"]
    assert len(lines) == 1
    assert lines[0]["reason"] == "same_date_review"
    assert lines[0]["payload"]["version_ids"] == ["2026-01-01", "2026-01-01.r2"]
    states = {
        n["props"]["window_state"]
        for n in w.sql.rows(A.NODE_UPSERT_SQL)
        if n["label"] == "RegulationVersion"
    }
    assert states == {"same_date_review"}


def test_vocab_queue_is_merged_and_export_written() -> None:
    c = ctx()
    c.agencies.pop("MFDS")
    w = world()
    s = run(w, c, export=True)
    assert s["vocab_queue"][0]["value"] == "MFDS"
    first = w.store.get(s3keys.VOCAB_QUEUE_KEY)
    run(w, c)
    assert w.store.get(s3keys.VOCAB_QUEUE_KEY) == first  # same line, not twice
    assert len(first.decode("utf-8").splitlines()) == 1
    prefix = s3keys.kg_export_prefix(RUN)
    for name in ("nodes", "edges", "judgement"):
        assert w.store.get(prefix + name + ".jsonl") == b""  # MemSql has no stored rows


def test_merge_queue_keeps_old_lines() -> None:
    old = KL.jsonl([{"kind": "agency", "value": "LAW", "doc_id": "A"}])
    merged = KL.merge_queue(old, [{"kind": "agency", "value": "XX", "doc_id": "B"}])
    assert [json.loads(x)["value"] for x in merged.decode("utf-8").splitlines()] == ["LAW", "XX"]
    assert KL.merge_queue(b"", []) == b""


# --- kg-propose stage -------------------------------------------------------------------------


def test_propose_stage_writes_judgements_and_files() -> None:
    w = world()
    run(w, ctx())  # learn a text
    s1 = sha(w, KEY1, "2024-01-01")
    w2 = world()
    llm2 = FakeLLM()
    llm2.script(
        "kg_propose",
        {"clause_ver_id": "x", "topics": [{"id": "quality_system", "quote": "가상의"}]},
    )
    llm2.script("default", {"clause_ver_id": "x", "topics": []})
    llm2.script("kg_verify", {"verdicts": [{"id": "quality_system", "verdict": "CORRECT"}]})
    w2.sql.judgements = [
        {"subject": KEY1 + "#" + s1, "object": "Topic:personnel", "verdict": "CORRECT",
         "run_id": "ingest-2026-12-01", "prompt_version": AB.prompt_version()},
    ]  # fmt: skip
    out = run(
        w2,
        ctx(),
        stage="propose",
        doc_ids=("KGT-INSERT", "KGT-NOT-HERE"),
        deps={"llm": llm2, "propose_model": lambda node: "fake-" + node},
    )
    assert out["not_in_run"] == ["KGT-NOT-HERE"]
    assert out["skipped"] == 1  # the judged text is not asked again
    assert out["texts"] == 4  # four distinct texts in three versions
    assert out["verdicts"]["CORRECT"] == 1
    rows = w2.sql.rows(AL.JUDGEMENT_UPSERT_SQL)
    assert [(r["object"], r["verdict"], r["model"]) for r in rows] == [
        ("Topic:quality_system", "CORRECT", "fake-kg_verify")
    ]
    assert rows[0]["prompt_version"] == AB.prompt_version()
    assert w2.store.get(s3keys.kg_proposals_key(RUN))
    assert w2.store.get(s3keys.kg_judgement_key(RUN))
    assert json.loads(w2.store.get(KP.summary_key(RUN)))["llm_calls"] == out["llm_calls"]


def test_propose_stage_skips_clauses_guardrails_g3_held(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[AB.Text] = []
    real = AL.texts

    def spy(plan: Any) -> list[AB.Text]:
        out = real(plan)
        seen.extend(out)
        return out

    monkeypatch.setattr(AL, "texts", spy)

    def propose(w: World) -> dict[str, Any]:
        llm = FakeLLM()
        llm.script("default", {"clause_ver_id": "x", "topics": []})
        return run(w, ctx(), stage="propose", doc_ids=("KGT-INSERT",), deps={"llm": llm})

    free = propose(world())
    assert free["texts"] == 4
    assert free["guard_held"] == 0
    held = seen[0].clause_ver_id
    w = world()
    line = {"kind": "guardrails", "doc_id": "KGT-INSERT", "clause_ver_id": held}
    w.store.put(
        s3keys.staging_prefix("review", RUN) + "guard.jsonl",
        (json.dumps(line) + "\n").encode("utf-8"),
    )
    out = propose(w)
    assert out["texts"] == 3  # the held text never reaches a model
    assert out["guard_held"] == 1


def test_propose_stage_without_doc_ids_or_llm() -> None:
    w = world()
    out = run(w, ctx(), stage="propose")
    assert out["skipped"] == "no --doc_ids"
    with pytest.raises(ConfigError):
        run(w, ctx(), stage="propose", doc_ids=("KGT-INSERT",))


def test_parse_args_q10() -> None:
    args = L.parse_args(
        ["--run_id", RUN, "--manifest_key", MANIFEST, "--stage", "propose",
         "--doc_ids", " B, A,,A ", "--export", "true"]
    )  # fmt: skip
    assert args.doc_ids == ("A", "B")
    assert args.export is True
    assert L.parse_args(["--run_id", RUN, "--manifest_key", MANIFEST]).doc_ids == ()

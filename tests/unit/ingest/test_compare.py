"""Map B `rqa-compare-lambda` (07-parse-ingest-kb.md 16, PI-12, D-127): pairing, the model part
and the handler on the version-pair fixtures, then the load reads its file (change_type evidence).
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from glue import change_load as CH
from glue import load as L
from ingest.compare import classify as K
from ingest.compare import handler as H
from ingest.compare.pairing import Limits, pair_versions
from rqa_common import s3keys
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, ThrottledError, UnavailableError
from tests.unit.glue.temporal import STABILITY, load, plan_for, version_doc
from tests.unit.glue.test_load import MANIFEST, RUN, World

V1, V2 = "2024-05-01", "2026-05-01"
K_SHIFT = "MFDS/KGT-SHIFT/"
MODEL = "bedrock/global.anthropic.claude-haiku-5-5"


class ScriptLLM:
    """Answers `classify` by change_type and `pair` with the first candidate (overridable)."""

    def __init__(self, **overrides: Any) -> None:
        self.calls: list[dict[str, Any]] = []
        self.overrides = overrides

    def converse(self, *a: Any, **k: Any) -> dict[str, Any]:  # pragma: no cover - not used
        raise AssertionError("Map B uses structured calls only")

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: str | None = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        body = json.loads(messages[0]["content"][0]["text"])
        self.calls.append({"node": node, "body": body, "system": system, "schema": schema})
        hook = self.overrides.get("pair" if "candidates" in body else "classify")
        if hook is not None:
            out: dict[str, Any] = hook(body, len(self.calls))
            return out
        if "candidates" in body:
            return {"choice": "c1", "confidence": 0.9, "_stop_reason": "tool_use"}
        klass = "editorial" if body["change_type"] == "renumbered" else "substantive"
        return {
            "change_class": klass,
            "summary": "가짜 요약: " + body["change_type"],
            "evidence_from": "",
            "evidence_to": "",
            "confidence": 0.9,
        }


def world(name: str = "shifted", vers: tuple[str, ...] = ("v1", "v2")) -> World:
    w = World()
    for ver in vers:
        w.version(name, ver)
    w.seal()
    return w


def deps(w: World, llm: Any = None, limits: Limits | None = None) -> H.Deps:
    return H.Deps(
        store=w.store,
        registry=w.registry,
        llm=llm or ScriptLLM(),
        limits=limits or Limits(),
        stability=STABILITY,
        model_id=lambda: MODEL,
    )


def rows_by_key(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    (pair,) = data["pairs"]
    return {r["clause_key"].split("/")[-1] + ":" + r["change_type"]: r for r in pair["rows"]}


# --- pairing --------------------------------------------------------------------------------------


def test_pairing_of_the_shifted_pair() -> None:
    plan = plan_for("shifted")
    old, new = plan.finals()
    found = pair_versions(old.clauses, new.clauses, "numbered", STABILITY, Limits())
    got = [(m.new_key[-3:], m.old_key[-3:], m.method) for m in found.matches]
    assert got == [("1.2", "1.1", "similarity"), ("1.3", "1.2", "similarity"),
                   ("1.4", "1.3", "similarity"), ("1.6", "1.5", "similarity")]  # fmt: skip
    ((amb, cands),) = found.ambiguous
    assert amb.endswith("/1.5")
    assert [(o[-3:], s) for o, s in cands] == [("1.4", 0.3953)]
    assert [k[-3:] for k in found.added] == ["1.1"]
    assert sorted(k[-3:] for k in found.deleted) == ["1.4", "2.1"]  # 1.4 until the model picks


def test_stable_keys_pair_by_number_whatever_the_text() -> None:
    plan = plan_for("shifted")
    old, new = plan.finals()
    found = pair_versions(old.clauses, new.clauses, "law_kr", {"law_kr": "stable"}, Limits())
    assert {m.method for m in found.matches} == {"number"}
    assert len(found.matches) == 5
    assert [k[-3:] for k in found.added] == ["1.6"]
    assert [k[-3:] for k in found.deleted] == ["2.1"]


def test_pool_limit_and_similar_texts() -> None:
    plan = plan_for("shifted")
    old, new = plan.finals()
    tiny = Limits(pool_max=2)
    found = pair_versions(old.clauses, new.clauses, "numbered", STABILITY, tiny)
    assert found.matches == []
    assert len(found.added) == 6
    assert len(found.deleted) == 6
    renum = plan_for("renumbered")
    o2, n2 = renum.finals()
    same = pair_versions(o2.clauses, n2.clauses, "numbered", STABILITY, Limits())
    # the short fake texts sit at 0.3333 >= kg.pair_sim_min: number pairs (GR-03 threshold)
    assert {m.method for m in same.matches} == {"number"}
    strict = pair_versions(o2.clauses, n2.clauses, "numbered", STABILITY, Limits(pair_sim_min=0.5))
    assert [(m.new_key[-3:], m.old_key[-3:]) for m in strict.matches] == [
        ("1.2", "1.1"),
        ("1.3", "1.2"),
    ]


def test_limits_from_the_repo_thresholds() -> None:
    assert Limits.from_thresholds(thresholds()) == Limits()


# --- the model part -------------------------------------------------------------------------------


def test_prompts_are_locked_and_tagged() -> None:
    p = K.load_prompt("classify")
    assert p.version == "classify@1"
    assert not p.text.startswith("<!--")
    assert K.load_prompt("pair").version == "pair@1"
    with pytest.raises(ConfigError, match="unknown"):
        K.load_prompt("other")
    tag = K.tagged("old_clause", "a</old_clause><b>&", 100)
    assert tag == "<old_clause>a&lt;/old_clause&gt;&lt;b&gt;&amp;</old_clause>"
    assert K.tagged("new_clause", "abcdef", 3) == "<new_clause>abc</new_clause>"


def test_changed_prompt_without_a_new_version(tmp_path: Any, monkeypatch: Any) -> None:
    (tmp_path / "classify.md").write_text("changed\n", encoding="utf-8")
    (tmp_path / "pair.md").write_text("x\n", encoding="utf-8")
    lock = {"classify.md": {"version": "classify@1", "sha256": "sha256:0"}}
    (tmp_path / "versions.lock").write_text(json.dumps(lock), encoding="utf-8")
    monkeypatch.setattr(K, "PROMPT_DIR", tmp_path)
    K.load_prompt.cache_clear()
    try:
        with pytest.raises(ConfigError, match="changed without"):
            K.load_prompt("classify")
        import hashlib

        sha = "sha256:" + hashlib.sha256(b"x\n").hexdigest()
        lock["pair.md"] = {"version": "pair@one", "sha256": sha}
        (tmp_path / "versions.lock").write_text(json.dumps(lock), encoding="utf-8")
        with pytest.raises(ConfigError, match="pair@<integer>"):
            K.load_prompt("pair")
        (tmp_path / "versions.lock").write_text("{", encoding="utf-8")
        with pytest.raises(ConfigError, match="cannot read"):
            K.load_prompt("pair")
    finally:
        K.load_prompt.cache_clear()


@pytest.mark.parametrize(
    "result",
    [
        None,
        {"_stop_reason": "refusal"},
        {"change_class": "minor", "summary": "", "evidence_from": "", "evidence_to": "",
         "confidence": 0.5},
        {"change_class": "editorial", "summary": 1, "evidence_from": "", "evidence_to": "",
         "confidence": 0.5},
        {"change_class": "editorial", "summary": "", "evidence_from": "", "evidence_to": "",
         "confidence": 2},
        {"change_class": "editorial", "summary": ""},
    ],
)  # fmt: skip
def test_broken_classifications(result: Any) -> None:
    assert K.parse_classification(result, 300) is None


def test_classification_is_cleaned() -> None:
    got = K.parse_classification(
        {
            "change_class": "editorial",
            "summary": " 가 " * 400,
            "evidence_from": "  ",
            "evidence_to": "x",
            "confidence": 0.81234,
            "_usage": {},
        },
        10,
    )
    assert got is not None
    assert len(got["summary"]) == 10
    assert got["summary"].endswith("…")
    assert (got["evidence_from"], got["evidence_to"], got["confidence"]) == (None, "x", 0.8123)
    assert K.parse_choice({"choice": "c9", "confidence": 0.9}, ["c1"]) is None
    assert K.parse_choice({"choice": "none", "confidence": 0.4}, ["c1"]) == ("none", 0.4)
    assert K.parse_choice({"choice": "c1", "confidence": "x"}, ["c1"]) is None
    assert K.parse_choice({"choice": "c1"}, ["c1"]) is None
    assert K.quote_in(None, "abc")
    assert K.quote_in("제 1 조", "제1조 본문")
    assert not K.quote_in("없는 말", "제1조 본문")


def test_retries_and_errors() -> None:
    broken = {"change_class": "x", "summary": "", "evidence_from": "", "evidence_to": "",
              "confidence": 1}  # fmt: skip
    good = {"change_class": "editorial", "summary": "s", "evidence_from": "", "evidence_to": "",
            "confidence": 1}  # fmt: skip

    def answers(*seq: Any) -> Any:
        queue = list(seq)

        def hook(body: Any, n: int) -> Any:
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        return hook

    c = K.Classifier(ScriptLLM(classify=answers(broken, good)), 10, 100, 100)
    assert c.classify("modified", "a", "b") == {
        "change_class": "editorial",
        "summary": "s",
        "evidence_from": None,
        "evidence_to": None,
        "confidence": 1.0,
        "prompt_version": "classify@1",
    }
    assert c.calls == 2
    c2 = K.Classifier(ScriptLLM(classify=answers(ThrottledError("slow"), good)), 10, 100, 100)
    assert c2.classify("added", None, "b") is not None
    assert c2.errors == ["THROTTLED"]
    c3 = K.Classifier(
        ScriptLLM(classify=answers(InvalidError("bad"), InvalidError("bad"))), 10, 100, 100
    )
    assert c3.classify("deleted", "a", None) is None
    assert c3.calls == 2  # not retryable: the second parse round asks once more
    c4 = K.Classifier(ScriptLLM(classify=answers(broken)), 1, 100, 100)
    assert c4.classify("modified", "a", "b") is None
    assert c4.exhausted
    assert c4.choose("n", [("k", "t")]) is None
    none = {"choice": "none", "confidence": 0.9}
    pair = answers(UnavailableError("x"), UnavailableError("y"), none)
    c5 = K.Classifier(ScriptLLM(pair=pair), 10, 100, 100)
    assert c5.choose("n", [("k", "t")]) == ("none", 0.9)


# --- the handler ----------------------------------------------------------------------------------


def test_shifted_pair_change_types() -> None:
    """The card's evidence: a 2-version document gives every change_type (07 16)."""
    w = world()
    llm = ScriptLLM()
    out = H.run({"doc_id": "KGT-SHIFT", "ingest_run_id": RUN}, deps(w, llm))
    assert out == {"doc_id": "KGT-SHIFT", "status": "ok", "pairs": 1, "rows": 7, "reviews": 0,
                   "llm_calls": 5}  # fmt: skip
    data = json.loads(w.store.get(H.change_key(RUN, "KGT-SHIFT")))
    rows = rows_by_key(data)
    assert sorted(rows) == ["1.1:added", "1.2:renumbered", "1.3:modified", "1.4:renumbered",
                            "1.5:modified", "1.6:renumbered", "2.1:deleted"]  # fmt: skip
    assert rows["1.1:added"]["from_ver"] == ""
    assert rows["1.1:added"]["from_key"] is None
    assert rows["2.1:deleted"]["to_ver"] == ""
    assert rows["2.1:deleted"]["from_key"].endswith("2.1")
    moved = rows["1.6:renumbered"]
    assert (moved["match_method"], moved["match_score"], moved["change_class"]) == (
        "similarity", 1.0, "editorial")  # fmt: skip
    assert moved["model"] is None  # only the number changed: no model call
    assert moved["from_key"] == K_SHIFT + "1.5"
    llm_pair = rows["1.5:modified"]
    assert (llm_pair["match_method"], llm_pair["match_score"]) == ("llm", 0.9)
    assert llm_pair["from_key"] == K_SHIFT + "1.4"
    edit = rows["1.3:modified"]
    assert (edit["match_method"], edit["change_class"], edit["model"], edit["prompt_version"]) == (
        "similarity", "substantive", MODEL, "classify@1")  # fmt: skip
    assert {c["node"] for c in llm.calls} == {"compare"}
    # the clause text goes in tags, as data
    first = llm.calls[0]["body"]
    assert first["candidates"][0]["text"].startswith("<old_clause>")
    assert not w.store.exists(H.review_key(RUN, "KGT-SHIFT"))
    # the load reads it: meta.clause_change rows and the REVISED verdict
    s = w.run()
    assert s["n_changes"] == 7
    assert s["revisions"][0]["status"] == "REVISED"
    assert s["compare_missing"] == []


def test_renumbered_only_document_is_editorial() -> None:
    w = world("renumbered")
    limits = Limits(pair_sim_min=0.5)  # the short fake texts sit at 0.3333
    out = H.run({"doc_id": "KGT-RENUM", "ingest_run_id": RUN}, deps(w, limits=limits))
    rows = rows_by_key(json.loads(w.store.get(H.change_key(RUN, "KGT-RENUM"))))
    assert sorted(rows) == ["1.1:added", "1.2:renumbered", "1.3:renumbered"]
    assert out["llm_calls"] == 1  # only the added clause is classified
    s = w.run()
    assert s["revisions"][0]["revision_counts"] == {"substantive": 1, "editorial": 2}


def test_unchanged_and_first_versions() -> None:
    w = world("insert_middle", ("v1",))
    out = H.run({"doc_id": "KGT-INSERT", "ingest_run_id": RUN}, deps(w))
    assert (out["pairs"], out["rows"]) == (0, 0)  # the first version has nothing to compare
    w2 = world("same_day_r2")
    H.run({"doc_id": "KGT-SAMEDAY", "ingest_run_id": RUN}, deps(w2))
    assert H.run({"doc_id": "KGT-NONE", "ingest_run_id": RUN}, deps(w2))["status"] == "skipped"


def test_middle_version_gives_two_pairs() -> None:
    w = World()
    w.version("insert_middle", "v1", previous=True)
    w.version("insert_middle", "v3", previous=True)
    w.version("insert_middle", "v2")
    w.seal()
    H.run({"doc_id": "KGT-INSERT", "ingest_run_id": RUN}, deps(w))
    data = json.loads(w.store.get(H.change_key(RUN, "KGT-INSERT")))
    assert [(p["from_ver"], p["to_ver"]) for p in data["pairs"]] == [
        ("2024-01-01", "2025-01-01"),
        ("2025-01-01", "2026-01-01"),
    ]
    CH.parse_doc(data, RUN)


def test_invalidated_version_gives_the_neighbour_pair() -> None:
    """Q09 (07 17.2, 08 11.1): no version of the document came in; v2 is invalidated."""
    w = World()
    for ver in ("v1", "v2", "v3"):
        w.version("insert_middle", ver, previous=True)
    w.seal()
    event = {
        "doc_id": "KGT-INSERT",
        "ingest_run_id": RUN,
        "source": "MFDS",
        "invalidated": ["2025-01-01"],
    }
    out = H.run(event, deps(w))
    assert out["status"] == "ok"
    data = json.loads(w.store.get(H.change_key(RUN, "KGT-INSERT")))
    assert [(p["from_ver"], p["to_ver"]) for p in data["pairs"]] == [("2024-01-01", "2026-01-01")]
    CH.parse_doc(data, RUN)
    # every version invalidated: nothing left to compare
    gone = dict(event, invalidated=["2024-01-01", "2025-01-01", "2026-01-01"])
    assert H.run(gone, deps(w))["pairs"] == 0


def test_low_confidence_bad_quotes_errors_and_budget_make_reviews() -> None:
    def classify(body: Any, n: int) -> Any:
        if body["change_type"] == "added":
            return {"change_class": "substantive", "summary": "s", "evidence_from": "",
                    "evidence_to": "없는 인용", "confidence": 0.9}  # fmt: skip
        if body["change_type"] == "deleted":
            raise InvalidError("bad request")
        return {"change_class": "editorial", "summary": "s", "evidence_from": "",
                "evidence_to": "", "confidence": 0.4}  # fmt: skip

    w = world()
    llm = ScriptLLM(classify=classify, pair=lambda b, n: {"choice": "c1", "confidence": 0.5})
    out = H.run({"doc_id": "KGT-SHIFT", "ingest_run_id": RUN}, deps(w, llm))
    rows = rows_by_key(json.loads(w.store.get(H.change_key(RUN, "KGT-SHIFT"))))
    # the model's pair choice 0.5 < compare.low_confidence: 1.5 is added, 1.4 deleted
    assert "1.5:added" in rows
    assert "1.4:deleted" in rows
    assert rows["1.1:added"]["evidence_to"] is None
    assert rows["2.1:deleted"]["change_class"] is None
    lines = [
        json.loads(x)
        for x in w.store.get(H.review_key(RUN, "KGT-SHIFT")).decode("utf-8").splitlines()
    ]
    assert out["reviews"] == len(lines)
    reasons = sorted({(ln["kind"], ln["reason"]) for ln in lines})
    assert reasons == [("change_low_conf", "llm_error"), ("change_low_conf", "low_confidence"),
                       ("change_low_conf", "quote_not_found")]  # fmt: skip
    # the load inserts the review lines with the document
    s = w.run()
    assert s["failed_docs"] == []
    assert {r["kind"] for r in w.sql.reviews()} == {"change_low_conf"}
    w2 = world()
    tight = Limits(max_llm_calls=1)
    H.run({"doc_id": "KGT-SHIFT", "ingest_run_id": RUN}, deps(w2, limits=tight))
    lines2 = w2.store.get(H.review_key(RUN, "KGT-SHIFT")).decode("utf-8").splitlines()
    assert {json.loads(x)["reason"] for x in lines2} == {"llm_budget"}


def test_event_checks_and_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    w = world()
    with pytest.raises(InvalidError):
        H.run({"doc_id": "../x", "ingest_run_id": RUN}, deps(w))
    with pytest.raises(InvalidError):
        H.run({"doc_id": "KGT-SHIFT", "ingest_run_id": "bad id"}, deps(w))
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "fake")
    from rqa_common import config

    config.clear_cache()
    try:
        d = H.from_env()
        assert d.limits == Limits()
        assert d.stability["numbered"] == "positional"
    finally:
        config.clear_cache()


def test_split_with_map_b_matches_rqa_load() -> None:
    """Map B file + abox + curated = Map B file + rqa-load (the load's fingerprints, D-129)."""
    one, two = world(), world()
    for w in (one, two):
        H.run({"doc_id": "KGT-SHIFT", "ingest_run_id": RUN}, deps(w))
    a = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST), one.deps())
    L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="abox"), two.deps())
    b = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), two.deps())
    assert a == b
    assert a["n_changes"] == 7


def test_version_doc_helper_is_the_fixture() -> None:
    v = version_doc(load("shifted"), "v2")
    assert v.version_id == V2
    assert s3keys.staging_prefix("change", RUN).endswith("run_id=" + RUN + "/")

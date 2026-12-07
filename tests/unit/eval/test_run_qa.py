"""run_qa: fake runs, evaluator meta tests with 4 fake agents, replay, saving (12-eval.md 4 · 6,
15-test-strategy.md 4.8). No model or AWS call: scripted agents, the rule grader, fakes."""

from __future__ import annotations

import io
import json
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import metrics as M
from eval import run_qa, runinfo, store
from eval.sources import FixtureSource, contains
from rqa_common.adapters.fake import FakeObjectStore, FakeSql
from rqa_common.config import thresholds
from rqa_common.errors import UnavailableError
from tests.unit.helpers import REPO_ROOT

FIX = REPO_ROOT / "tests" / "unit" / "fixtures"
SRC = FixtureSource(FIX / "eval_source")
CVIDS = [
    "MFDS/MFDS-GMP-REG/제12조의2@2021-03-01",
    "MFDS/MFDS-GMP-REG/제12조의2@2024-08-01",
    "MFDS/MFDS-GMP-REG/제5조@2021-03-01",
    "FDA/FDA-21CFR211/211.68@2023-01-01",
]
OTHER_DOC = {"MFDS-GMP-REG": CVIDS[3], "FDA-21CFR211": CVIDS[2]}
RUN_A = "eval-qa-20260101T000000Z-abcdef1"
RUN_B = "eval-qa-20260101T000001Z-abcdef1"


def _rows() -> list[dict[str, Any]]:
    lines = (FIX / "qa_sample.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _gold_cvid(item: Mapping[str, Any]) -> str:
    for g in item["gold"]:
        for cvid in CVIDS:
            if M.doc_of(cvid) != g["doc"]:
                continue
            record = SRC.record(cvid)
            if g["locator"] == "doc_meta" or (record and contains(g["quote"], record)):
                return cvid
    raise AssertionError("no fixture clause holds the gold of " + item["qid"])


class ScriptedAgent:
    """A fake agent with one behaviour (meta test, 15-test-strategy.md 4.8):
    gold = cites the gold clause and quotes it, refuses no_answer;
    answer_all = also answers no_answer items; refuse_all = always cannot_answer;
    wrong = cites a clause of another document."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.by_q = {r["q_ko"]: r for r in _rows()}
        self.plans = 0
        self.asks = 0
        self.fail: set[str] = set()

    def _cvid(self, item: Mapping[str, Any]) -> str:
        if item["type"] == "no_answer":
            return CVIDS[2]
        cvid = _gold_cvid(item)
        return OTHER_DOC[str(M.doc_of(cvid))] if self.mode == "wrong" else cvid

    def plan(self, question: str, as_of: str | None) -> dict[str, Any]:
        self.plans += 1
        return {"sub_questions": [question], "filters": {}}

    def retrieve(
        self, plan: Mapping[str, Any], as_of: str | None, top_k: int
    ) -> tuple[list[str], dict[str, Any]]:
        return [self._cvid(self.by_q[plan["sub_questions"][0]])], {"kb": 1}

    def ask(self, question: str, as_of: str | None) -> dict[str, Any]:
        self.asks += 1
        item = self.by_q[question]
        if item["qid"] in self.fail:
            raise UnavailableError("agent down")
        refuse = self.mode == "refuse_all" or (
            item["type"] == "no_answer" and self.mode != "answer_all"
        )
        end: dict[str, Any] = {"type": "final", "cannot_answer": refuse, "citations": []}
        if refuse:
            end.update(answer="근거를 찾지 못했습니다.", cannot_answer_reason="no_evidence")
        else:
            quotes = " ".join([g["quote"] for g in item["gold"]] + item["expected_facts"])
            text = quotes if self.mode == "gold" else "지어낸 답"
            end["answer"] = text + " [1]"
            end["citations"] = [{"n": 1, "clause_ver_id": self._cvid(item), "quote": "q"}]
        return {"end": end, "n_tool_calls": 1, "n_llm_calls": 2, "tokens": {}, "latency_ms": 1}

    def clause_text(self, clause_ver_id: str) -> dict[str, Any] | None:
        return SRC.record(clause_ver_id)

    def model_ids(self) -> dict[str, str]:
        return {"compose": "fake-model"}

    def prompt_versions(self) -> dict[str, str]:
        return {"query": "query@1", "compose": "compose@1"}


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copy(FIX / "qa_sample.jsonl", tmp_path / "qa.jsonl")
    shutil.copytree(FIX / "eval_source", tmp_path / "src")
    monkeypatch.setenv("RQA_EVAL_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("RQA_GIT_SHA", "abcdef1234")
    return tmp_path


def _run(ws: Path, agent: Any, *extra: str, run_id: str = RUN_A) -> tuple[int, dict[str, Any]]:
    argv = ["--golden", "qa.jsonl", "--split", "all", "--fixture-dir", "src", "--yes"]
    argv += ["--run-id", run_id, *extra]
    code = run_qa.main(argv, root=ws, out=io.StringIO(), agent=agent)
    path = ws / "out" / (run_id + ".json")
    return code, json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _gate() -> dict[str, float]:
    t = thresholds()
    keys = ("gold_cited_min", "refusal_recall_min", "false_refusal_max", "r5_hit_drop")
    return {k: t["eval.gate." + k] for k in keys}


# --- meta tests: the evaluator must tell these agents apart -------------------------------


def test_meta_gold_agent(ws: Path) -> None:
    code, result = _run(ws, ScriptedAgent("gold"))
    m = result["metrics"]
    assert code == 0
    assert m["n_items"] == 8  # G01~G07, G11: passed check_gold and verified
    assert m["gold_cited_rate"] == 1.0
    assert m["cite_precision_strict"] == 1.0
    assert m["r5_strict"] == 1.0
    assert m["refusal_recall"] == 1.0
    assert m["false_refusal"] == 0.0
    assert m["correctness_mean"] == 2.0
    assert M.gate_check(m, _gate(), None) == []
    assert all(row["passed"] for row in result["items"])


def test_meta_always_answering_agent_fails_refusal(ws: Path) -> None:
    _, result = _run(ws, ScriptedAgent("answer_all"))
    m = result["metrics"]
    assert m["refusal_recall"] == 0.0
    assert m["cannot_answer_acc"] == 0.75
    assert "refusal_recall 0.0 < 1.0" in M.gate_check(m, _gate(), None)


def test_meta_always_refusing_agent_has_full_false_refusal(ws: Path) -> None:
    _, result = _run(ws, ScriptedAgent("refuse_all"))
    m = result["metrics"]
    assert m["false_refusal"] == 1.0
    assert m["gold_cited_rate"] == 0.0
    assert m["refusal_recall"] == 1.0
    assert m["correctness_mean"] is None  # nothing went to the grader
    out = M.gate_check(m, _gate(), None)
    assert "false_refusal 1.0 > 0.2" in out


def test_meta_wrong_clause_agent_has_zero_citation_precision(ws: Path) -> None:
    _, result = _run(ws, ScriptedAgent("wrong"))
    m = result["metrics"]
    assert m["cite_precision_strict"] == 0.0
    assert m["cite_precision_lenient"] == 0.0
    assert m["gold_cited_rate"] == 0.0
    assert m["r5_strict"] == 0.0
    assert m["doc5"] == 0.0


# --- the fake run, guards and replay -------------------------------------------------------


def test_fake_wiring_run_end_to_end(ws: Path) -> None:
    code, result = _run(ws, None, "--fake")
    assert code == 0
    run, m = result["run"], result["metrics"]
    assert run["kind"] == "qa"
    assert run["git_sha"] == "abcdef1234"
    assert run["prompt_ver"]["grader"] == "grader@1"
    assert run["summary"]["golden_sha"] == runinfo_sha(ws / "qa.jsonl")
    assert run["summary"]["check_gold"]["failed"] == [{"qid": "G08", "reason": "quote_not_found"}]
    assert m["n_items"] == 8
    assert m["refusal_recall"] == 1.0
    assert m["reference_only"] is True
    # clause texts kept for --replay
    first = result["items"][0]["actual"]
    kept = set(first["top5"]) | set(first["top10"]) | set(first["candidates"])
    assert set(first["texts"]) <= kept | {c["clause_ver_id"] for c in first["citations"]}
    # Q16: ranked lists, candidates, tool log and graph paths are stored per item
    assert first["top10"][:1] == first["top5"][:1]
    assert first["rerank_calls"] == 0
    assert {"tool", "by", "status", "n_items"} <= set(first["tool_calls"][0])
    assert set(first["cited_paths"]) == {c["clause_ver_id"] for c in first["citations"]}
    assert first["tool_chars"]["search_clauses"] > 0
    assert result["report"]["gate_keys"]["r5_hits"] == m["r5_hits"]
    assert run["summary"]["gate_keys"]["promptfoo_fail"] is None
    assert m["r10_strict"] is not None
    assert m["tool_calls_mean"] >= 1
    assert (ws / "out" / ("check_gold_" + RUN_A + ".json")).exists()


def runinfo_sha(path: Path) -> str:
    from eval.golden import golden_sha

    return golden_sha(path.read_bytes())


def test_cost_guard_stops_before_any_call(ws: Path) -> None:
    agent = ScriptedAgent("gold")
    argv = ["--golden", "qa.jsonl", "--split", "all", "--fixture-dir", "src", "--run-id", RUN_A]
    out = io.StringIO()
    assert run_qa.main(argv, root=ws, out=out, agent=agent) == 2
    assert "11 items x up to 15 model calls = 165" in out.getvalue()
    assert agent.plans == agent.asks == 0
    assert not (ws / "out" / (RUN_A + ".json")).exists()


def test_plan_cache_is_reused(ws: Path) -> None:
    first = ScriptedAgent("gold")
    _run(ws, first)
    assert first.plans == 8
    second = ScriptedAgent("gold")
    _run(ws, second, run_id=RUN_B)
    assert second.plans == 0
    assert second.asks == 8


def test_replay_gives_the_same_metrics_without_calls(ws: Path) -> None:
    _, original = _run(ws, ScriptedAgent("gold"))
    argv = ["--golden", "qa.jsonl", "--replay", RUN_A, "--run-id", RUN_B]
    assert run_qa.main(argv, root=ws, out=io.StringIO()) == 0
    replayed = json.loads((ws / "out" / (RUN_B + ".json")).read_text(encoding="utf-8"))
    assert replayed["metrics"] == original["metrics"]
    assert replayed["run"]["summary"]["replay_of"] == RUN_A
    assert replayed["run"]["summary"]["split"] == "all"


def test_replay_against_changed_golden_drops_missing_items(ws: Path) -> None:
    _run(ws, ScriptedAgent("gold"))
    rows = [r for r in _rows() if r["qid"] != "G04"]
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (ws / "qa.jsonl").write_text(text, encoding="utf-8")
    argv = ["--golden", "qa.jsonl", "--replay", RUN_A, "--run-id", RUN_B]
    assert run_qa.main(argv, root=ws, out=io.StringIO()) == 0
    replayed = json.loads((ws / "out" / (RUN_B + ".json")).read_text(encoding="utf-8"))
    assert replayed["metrics"]["n_items"] == 7
    assert replayed["metrics"]["n_no_answer"] == 1


def test_duplicate_run_id_is_refused(ws: Path) -> None:
    assert _run(ws, ScriptedAgent("gold"))[0] == 0
    code = run_qa.main(
        ["--golden", "qa.jsonl", "--fixture-dir", "src", "--yes", "--run-id", RUN_A, "--no-grade"],
        root=ws,
        out=io.StringIO(),
        agent=ScriptedAgent("gold"),
    )
    assert code == 2


@pytest.mark.parametrize(
    "extra",
    [
        ["--target", "runtime"],
        ["--search-type", "SEMANTIC"],  # the scripted agent cannot switch
        ["--fixture-dir", "/etc"],  # outside the work folder
    ],
)
def test_bad_usage_exits_2(ws: Path, extra: list[str]) -> None:
    assert _run(ws, ScriptedAgent("gold"), *extra)[0] == 2


def test_bad_run_id_exits_2(ws: Path) -> None:
    argv = ["--golden", "qa.jsonl", "--fixture-dir", "src", "--yes", "--run-id", "run-1"]
    assert run_qa.main(argv, root=ws, out=io.StringIO(), agent=ScriptedAgent("gold")) == 2


class BrokenGrader:
    def structured(self, *a: Any, **kw: Any) -> dict[str, Any]:
        return {"correctness": 5}


def test_judge_errors_over_limit_fail_the_run(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_qa, "RuleGrader", BrokenGrader)
    code, result = _run(ws, ScriptedAgent("gold"))
    assert code == 1
    assert result["run"]["summary"]["status"] == "judge_errors_over_limit"
    assert result["metrics"]["judge_errors"] == 6
    assert result["metrics"]["correctness_mean"] is None


def test_no_grade_and_agent_error_stays_in_denominators(ws: Path) -> None:
    agent = ScriptedAgent("gold")
    agent.fail = {"G01"}
    code, result = _run(ws, agent, "--no-grade")
    assert code == 0
    row = next(r for r in result["items"] if r["q_id"] == "G01")
    assert row["actual"]["error"] == "UNAVAILABLE"
    assert row["passed"] is False
    m = result["metrics"]
    assert m["n_answerable"] == 6
    assert m["gold_cited_rate"] == pytest.approx(0.8333)
    assert m["correctness_mean"] is None
    assert "grader" not in result["run"]["prompt_ver"]


def test_delta_against_baseline_only_with_same_golden(ws: Path) -> None:
    sha = runinfo_sha(ws / "qa.jsonl")
    same = ws / "base_same.json"
    same.write_text(json.dumps({"run_id": "x", "golden_sha": sha, "metrics": {"r5_strict": 0.5}}))
    other = ws / "base_other.json"
    other.write_text(json.dumps({"run_id": "x", "golden_sha": "f", "metrics": {"r5_strict": 0.5}}))
    _, r1 = _run(ws, ScriptedAgent("gold"), "--baseline", str(same))
    assert r1["run"]["summary"]["delta"] == {"r5_strict": 0.5}
    _, r2 = _run(ws, ScriptedAgent("gold"), "--baseline", str(other), run_id=RUN_B)
    assert r2["run"]["summary"]["delta"] is None


def test_bad_baseline_file_is_refused(ws: Path) -> None:
    bad = ws / "base.json"
    bad.write_text(json.dumps({"metrics": {}}))
    assert _run(ws, ScriptedAgent("gold"), "--baseline", str(bad))[0] == 2


# --- saving --------------------------------------------------------------------------------


def test_save_all_writes_the_same_values_everywhere(ws: Path) -> None:
    cfg = run_qa.RunConfig(golden="qa.jsonl", split="all", run_id=RUN_A)
    result = run_qa.evaluate(
        cfg, ScriptedAgent("gold"), FixtureSource(ws / "src"), root=ws, out=io.StringIO()
    )
    sql = FakeSql().on_execute("INSERT INTO app.eval_run", 1)
    s3 = FakeObjectStore()
    places = store.save(result, sql=sql, object_store=s3)
    assert places[1:] == ["aurora", "s3://<data-bucket>/eval/runs/" + RUN_A + "/result.json"]
    local = json.loads(Path(places[0]).read_text(encoding="utf-8"))
    assert json.loads(s3.get(store.s3_key(RUN_A))) == local
    execute, batch = sql.calls
    assert execute.args["params"]["run_id"] == RUN_A
    assert json.loads(execute.args["params"]["prompt_ver"]) == local["run"]["prompt_ver"]
    assert execute.args["params"]["summary"] == local["run"]["summary"]
    assert batch.args["n"] == len(local["items"]) == 8
    params = store.item_params(RUN_A, result["items"])
    assert set(params[0]) == set(store.ITEM_COLUMNS)
    assert params[0]["scores"] == local["items"][0]["scores"]
    with pytest.raises(Exception, match="already stored"):
        store.save(result)


def test_baseline_record_and_paths(ws: Path) -> None:
    _, result = _run(ws, ScriptedAgent("gold"))
    rec = store.baseline_record(result)
    assert rec["run_id"] == RUN_A
    assert rec["metrics"] == result["metrics"]
    assert store.baseline_path("qa", "dev").name == "qa_dev.json"
    assert store.baseline_path("dates").name == "dates.json"
    assert store.load_baseline(ws / "none.json") is None


# --- pieces --------------------------------------------------------------------------------


def test_all_agencies_cited() -> None:
    item = {"type": "agency_compare", "agency": ["MFDS", "FDA"]}
    both = {
        "citations": [
            {"clause_ver_id": CVIDS[0]},
            {"clause_ver_id": CVIDS[3]},
            {"clause_ver_id": "x"},
        ]
    }
    one = {"citations": [{"clause_ver_id": CVIDS[0]}]}
    assert run_qa.all_agencies_cited(item, both) is True
    assert run_qa.all_agencies_cited(item, one) is False
    assert run_qa.all_agencies_cited({"type": "clause_search"}, one) is None


def test_local_agent_pieces(ws: Path) -> None:
    from agent.wiring import fake_wiring

    agent = run_qa.LocalAgent(fake_wiring()[0])
    plan = agent.plan("제조업자는 중대한 일탈을 언제 품질책임자에게 보고해야 하나요?", None)
    assert plan["sub_questions"]
    top, _ = agent.retrieve(plan, None, 5)
    assert CVIDS[1] in top
    two = {**plan, "sub_questions": plan["sub_questions"] * 2}
    union, _ = agent.retrieve(two, None, 5)
    assert union == list(dict.fromkeys(union))
    assert agent.clause_text("MFDS/MFDS-GMP-REG/제99조@2024-01-01") is None
    assert set(agent.model_ids()) == {"query", "router", "compose", "grader"}
    assert "query" in agent.prompt_versions()


class _Kb:
    search_type = "HYBRID"


def test_local_agent_search_type() -> None:
    from types import SimpleNamespace

    kb = _Kb()
    wiring = SimpleNamespace(
        deps=SimpleNamespace(tools=SimpleNamespace(deps=SimpleNamespace(kb=kb)))
    )
    run_qa.LocalAgent(wiring).set_search_type("SEMANTIC")
    assert kb.search_type == "SEMANTIC"
    plain = SimpleNamespace(
        deps=SimpleNamespace(tools=SimpleNamespace(deps=SimpleNamespace(kb=object())))
    )
    run_qa.LocalAgent(plain).set_search_type("HYBRID")
    with pytest.raises(Exception, match="cannot switch"):
        run_qa.LocalAgent(plain).set_search_type("SEMANTIC")


def test_git_sha(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_GIT_SHA", "1234567")
    assert runinfo.git_sha() == "1234567"
    monkeypatch.delenv("RQA_GIT_SHA")
    sha = runinfo.git_sha()
    assert len(sha) >= 7
    assert runinfo.new_run_id("dates").startswith("eval-dates-")


def test_ablation_compares_two_runs_per_language_cell(ws: Path) -> None:
    from eval import ablation

    _run(ws, ScriptedAgent("gold"), "--top30", "--no-grade")
    _run(ws, ScriptedAgent("wrong"), "--top30", "--no-grade", run_id=RUN_B)
    out = io.StringIO()
    assert ablation.main([RUN_A, RUN_B], out=out) == 0
    cells = json.loads(out.getvalue())["cells"]
    assert cells["ko->ko"] == {
        "n": 4,
        "r5_a": 1.0,
        "r5_b": 0.0,
        "r5_b_minus_a": -1.0,
        "top30_overlap": 0.0,
    }
    assert cells["ko->en"]["n"] == 1
    assert ablation.main([RUN_A, "../x"], out=io.StringIO()) == 2
    assert ablation.main([RUN_A, "eval-qa-20990101T000000Z-abcdef1"], out=io.StringIO()) == 2
    a = json.loads((ws / "out" / (RUN_A + ".json")).read_text(encoding="utf-8"))
    b = {**a, "run": {**a["run"], "summary": {**a["run"]["summary"], "golden_sha": "x"}}}
    with pytest.raises(Exception, match="different golden"):
        ablation.compare(a, b)
    assert ablation.doc_lang({"expected": {"gold": []}, "actual": {}}) == "unknown"


def test_replay_id_must_be_a_run_id(ws: Path) -> None:
    argv = ["--golden", "qa.jsonl", "--replay", "../../etc/passwd"]
    assert run_qa.main(argv, root=ws, out=io.StringIO()) == 2


# --- router recall (Q12, 12-eval.md 6.1 router_ok) ------------------------------------------


def test_fake_run_measures_router_recall(ws: Path) -> None:
    code, result = _run(ws, None, "--fake")
    assert code == 0
    m = result["metrics"]
    assert m["router_n"] >= 2  # the items with expected_tools that passed check_gold
    assert m["router_recall"] is not None
    assert 0.0 <= m["router_recall"] <= 1.0
    rows = {row["q_id"]: row for row in result["items"]}
    g01 = rows["G01"]
    assert g01["actual"]["tools"][0] == "search_clauses"
    assert g01["router_ok"] is True
    assert g01["scores"]["router_recall"] == 1.0
    no_expectation = [r for r in result["items"] if r["q_id"] not in ("G01", "G02", "G03")]
    assert all(r["router_ok"] is None for r in no_expectation)


def test_agent_without_a_tool_trace_scores_zero_router_recall(ws: Path) -> None:
    _, result = _run(ws, ScriptedAgent("gold"))  # gives no `tools`: nothing was called
    m = result["metrics"]
    assert m["router_n"] >= 2
    assert (m["router_recall"], m["router_ok_rate"]) == (0.0, 0.0)

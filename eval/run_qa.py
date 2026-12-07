"""Q&A evaluation run (agent-docs/design/12-eval.md 4.1 · 4.2 · 6, EV-02 · EV-03 · EV-05).

    uv run python -m eval.run_qa --golden tests/golden/qa/qa_gold.jsonl --split dev|test|all \
        [--target local|runtime] [--run-id RUN] [--lang ko|en] [--no-grade] [--profile aws] \
        [--save local|all] [--baseline FILE] [--replay RUN] [--fake] [--yes] \
        [--fixture-dir DIR] [--top30] [--search-type HYBRID|SEMANTIC]

Steps: ① check_gold (only passed, `verified` items of the split are scored) -> ② retrieval: the
query node once per item (plan cached in `eval/out/plans/{qid}.{lang}.{prompt_version}.json`),
then `agent.retrieve.retrieve_for_plan(plan, top_k=5)` (agency_compare: per sub-question, union of
the top 5s) -> ③ the agent once per item (in-process, `agent.service.answer`, end event) -> ④ code
scores (facts) -> ⑤ LLM grading (`eval.judge`, skipped by `--no-grade`) -> ⑥ metrics -> ⑦ save.

- `--fake`: fake corpus + rule model (`agent.wiring.fake_wiring`), rule grader, check_gold on
  `--fixture-dir` (default tests/unit/fixtures/eval_source), `--save local` only. No AWS call.
- Without `--fake` (a person on WSL, H-37): `aws_wiring()` (developer credentials), check_gold on
  Aurora, grader through Bedrock. A cost guard prints the call estimate and stops without `--yes`.
- `--replay RUN`: recompute ④ and ⑥ from `eval/out/RUN.json` (stored top5, citations, answers,
  clause texts and grades) against the current golden file: no model or AWS call; the result is
  a new run with `replay_of`.
- `--top30` also stores the top 30 per item; `--search-type SEMANTIC` switches the KB adapter
  (GR-17: compare two runs with `python -m eval.ablation`).
- `--target runtime` (Q17, a person or `eval.yml`): answers from the deployed Runtime with the CI
  client's Cognito M2M token (`eval.runtime_target`); retrieval, clause texts and grading stay in
  this process as with `--target local`. Not with `--fake`.

Exit: 0 done · 1 the run failed (judge errors over `eval.judge_error_max`, check_gold over its
limit) · 2 bad usage / configuration.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from agent.tools_local import LocalTools
from eval import check_gold, metrics, report, runinfo, store
from eval import golden as G
from eval.judge import Judge, RuleGrader, error_rate_ok, load_prompt, needs_model
from eval.sources import FixtureSource, TextSource
from rqa_common import ids
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, RqaError

DEFAULT_FIXTURE = "tests/unit/fixtures/eval_source"
TOP_K = 5
TOP10 = 10  # Q16: r@10 and MRR@10 (the tool's top_k maximum, 05-contracts.md 8.1)
TOP30 = 30
SEARCH_TYPES = ("HYBRID", "SEMANTIC")
# Calls per item for the cost guard: query node + router / compose (agent) + grader with retry.
CALLS_PER_ITEM = {"plan": 1, "agent_max": 12, "grader_max": 2}


class QaAgent(Protocol):
    """The agent behind a port (12-eval.md 4.1 "포트 뒤로"): plan, retrieve, ask."""

    def plan(self, question: str, as_of: str | None) -> dict[str, Any]: ...

    def retrieve(
        self, plan: Mapping[str, Any], as_of: str | None, top_k: int
    ) -> tuple[list[str], dict[str, Any]]: ...

    def ask(self, question: str, as_of: str | None) -> dict[str, Any]:
        """`{end: <final|abort|error event>, n_tool_calls, n_llm_calls, tokens, latency_ms}`"""
        ...

    def clause_text(self, clause_ver_id: str) -> dict[str, Any] | None: ...

    def model_ids(self) -> dict[str, str]: ...

    def prompt_versions(self) -> dict[str, str]: ...


class MeteredTools(LocalTools):
    """The agent's tools with the output size (JSON characters) summed per tool name. The ratio
    of graph tool output to all tool output stands in for the token ratio (D-145)."""

    def __init__(self, inner: LocalTools) -> None:
        super().__init__(inner.deps)
        self.inner = inner
        self.chars: dict[str, int] = {}

    def _count(self, name: str, env: dict[str, Any]) -> dict[str, Any]:
        size = len(json.dumps(env, ensure_ascii=False, default=str))
        self.chars[name] = self.chars.get(name, 0) + size
        return env

    def call(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        return self._count(name, self.inner.call(name, args))

    def call_full(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        return self._count(name, self.inner.call_full(name, args))


class LocalAgent:
    """`--target local`: the agent code in this process with a `Wiring` (fake or AWS)."""

    def __init__(self, wiring: Any) -> None:
        self.wiring = wiring

    def plan(self, question: str, as_of: str | None) -> dict[str, Any]:
        from agent.nodes import run_query
        from agent.state import Budget, Limits, Request, RequestState

        deps = self.wiring.deps
        request = Request(question=question, session_id="eval", query_id="eval", user_sub="eval")
        state = RequestState(
            request=request, emit=lambda e: None, budget=Budget(Limits.from_thresholds())
        )
        state.today = deps.today().isoformat()
        run_query(state, deps.llm, deps.models.get("query"))
        return dict(state.plan or {})

    def retrieve(
        self,
        plan: Mapping[str, Any],
        as_of: str | None,
        top_k: int,
        *,
        call: Callable[[str, Mapping[str, Any]], dict[str, Any]] | None = None,
    ) -> tuple[list[str], dict[str, Any]]:
        """Top k for the plan. `call` replaces the tool call (eval.rerank_compare records the
        search passes through it); default the uncut in-process tools."""
        from agent.retrieve import retrieve_for_plan

        tools = self.wiring.deps.tools
        call_tool = call or tools.call_full
        trace: dict[str, Any] = {}
        rrf_k = thresholds().get_int("search.rrf_k")
        plan_as_of = as_of or ((plan.get("filters") or {}).get("as_of"))
        subs = plan.get("sub_questions") or []
        if len(subs) > 1:  # agency_compare: per sub-question top k, union (4.2 step 4)
            out: list[str] = []
            for sub in subs:
                one = {**plan, "sub_questions": [sub]}
                items = retrieve_for_plan(
                    one, trace, call=call_tool, rrf_k=rrf_k, as_of=plan_as_of, top_k=top_k
                )
                out.extend(i["clause_ver_id"] for i in items[:top_k])
            return list(dict.fromkeys(out)), trace
        items = retrieve_for_plan(
            plan, trace, call=call_tool, rrf_k=rrf_k, as_of=plan_as_of, top_k=top_k
        )
        return [str(i["clause_ver_id"]) for i in items[:top_k]], trace

    def retrieve_ranked(
        self, plan: Mapping[str, Any], as_of: str | None, top_k: int
    ) -> tuple[list[str], dict[str, Any]]:
        """Top k (Q16: r@10 · MRR@10) with every search pass recorded: the unique candidates
        after the re-check and before rerank (candidate recall) and the rerank fallbacks."""
        from eval.rerank_compare import passes, recording_call
        from tools.search.impl import SearchRun

        sink: list[SearchRun] = []
        top, _ = self.retrieve(
            plan, as_of, top_k, call=recording_call(self.wiring.deps.tools.deps, sink)
        )
        runs = passes(sink)
        reranked = [p for p in runs if p.reranked]
        return top, {
            "candidates": list(dict.fromkeys(c for p in runs for c in p.candidates)),
            "rerank_calls": len(reranked),
            "rerank_fallbacks": sum(1 for p in reranked if p.fallback),
        }

    def ask(self, question: str, as_of: str | None) -> dict[str, Any]:
        from agent.service import answer, new_ids, parse_request

        session_id, query_id = new_ids()
        body: dict[str, Any] = {"question": question, "session_id": session_id}
        body["query_id"] = query_id
        if as_of:
            body["as_of"] = as_of
        request = parse_request(body, "eval")
        deps = self.wiring.deps
        inner = deps.tools
        metered = MeteredTools(inner)
        deps.tools = metered  # tool output sizes for the exploration token ratio (Q16)
        started = time.monotonic()
        try:
            state = answer(request, self.wiring, lambda e: None)
        finally:
            deps.tools = inner
        end = dict(state.end_event or {})
        cited = [str(c.get("clause_ver_id")) for c in end.get("citations") or []]
        return {
            "end": end,
            "n_tool_calls": state.budget.tool_calls,
            "n_llm_calls": state.budget.llm_calls,
            "tools": [t.tool for t in state.tool_log if t.by == "llm"],  # router_ok (Q12)
            "tool_calls": [
                {"tool": t.tool, "by": t.by, "status": t.status, "n_items": t.n_items}
                for t in state.tool_log
            ],
            "cited_paths": {
                c: [{"tool": p["tool"]} for p in state.returned[c].paths]
                for c in cited
                if c in state.returned
            },
            "tool_chars": dict(metered.chars),
            "tokens": {"in": state.budget.tokens_in, "out": state.budget.tokens_out},
            "latency_ms": int((time.monotonic() - started) * 1000),
        }

    def clause_text(self, clause_ver_id: str) -> dict[str, Any] | None:
        try:
            return dict(self.wiring.deps.tools.read(clause_ver_id))
        except RqaError:
            return None

    def model_ids(self) -> dict[str, str]:
        models = self.wiring.deps.models
        return {n: models.get(n).model_id for n in ("query", "router", "compose", "grader")}

    def prompt_versions(self) -> dict[str, str]:
        from agent import prompts

        return {k: str(v) for k, v in prompts.versions().items()}

    def set_search_type(self, search_type: str) -> None:
        kb = self.wiring.deps.tools.deps.kb
        if hasattr(kb, "search_type"):
            kb.search_type = search_type
        elif search_type != "HYBRID":
            raise ConfigError("this KB adapter cannot switch the search type", hint="--search-type")


@dataclass
class TextCache:
    """Clause records read during a run; stored in `actual.texts` so `--replay` needs no AWS."""

    read: Callable[[str], Mapping[str, Any] | None]
    seen: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __call__(self, cvid: str) -> Mapping[str, Any] | None:
        if cvid not in self.seen:
            rec = self.read(cvid)
            if rec is None:
                return None
            self.seen[cvid] = {
                "text": rec.get("text") or "",
                "text_html": rec.get("text_html"),
                "lang": rec.get("lang"),
            }
        return self.seen[cvid]


def plan_cached(agent: QaAgent, item: Mapping[str, Any], lang: str, question: str) -> Any:
    version = agent.prompt_versions().get("query", "query@0")
    path = runinfo.out_dir() / "plans" / (str(item["qid"]) + "." + lang + "." + version + ".json")
    if path.exists():
        return runinfo.read_json(path)
    plan = agent.plan(question, item.get("as_of"))
    runinfo.write_json(path, plan)
    return plan


def _actual(
    agent: QaAgent, item: Mapping[str, Any], lang: str, top30: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """(actual, plan) of one item; an exception of the agent becomes `actual.error`."""
    from tools.search.filters import expand_agencies

    question = str(item["q_en"] if lang == "en" else item["q_ko"])
    as_of = item.get("as_of")
    actual: dict[str, Any] = {"top5": [], "citations": [], "answer": "", "cannot_answer": False}
    plan: dict[str, Any] = {}
    try:
        plan = plan_cached(agent, item, lang, question)
        agencies = (plan.get("filters") or {}).get("agency") or []
        actual["applied_agencies"] = expand_agencies(agencies) if agencies else []
        actual["top5"], actual["trace"] = agent.retrieve(plan, as_of, TOP_K)
        ranked = getattr(agent, "retrieve_ranked", None)
        if ranked is not None:  # Q16: top 10 + candidates (scripted test agents may lack it)
            actual["top10"], extra = ranked(plan, as_of, TOP10)
            actual.update(extra)
        if top30:
            actual["top30"], _ = agent.retrieve(plan, as_of, TOP30)
        run = agent.ask(question, as_of)
    except RqaError as e:
        actual["error"] = e.code.value
        return actual, plan
    end = run["end"]
    if end.get("type") != "final":
        actual["error"] = end.get("reason") or end.get("code") or "no_final"
    else:
        actual["citations"] = [
            {"n": c.get("n"), "clause_ver_id": c.get("clause_ver_id"), "quote": c.get("quote")}
            for c in end.get("citations") or []
        ]
        actual["answer"] = end.get("answer") or ""
        actual["cannot_answer"] = bool(end.get("cannot_answer"))
        actual["cannot_answer_reason"] = end.get("cannot_answer_reason")
    for key in ("n_tool_calls", "n_llm_calls", "tokens", "latency_ms"):
        actual[key] = run.get(key)
    if run.get("tools") is not None:
        actual["tools"] = list(run["tools"])
    for key in ("tool_calls", "cited_paths", "tool_chars"):  # Q16 log and graph metrics
        if run.get(key) is not None:
            actual[key] = run[key]
    return actual, plan


def all_agencies_cited(item: Mapping[str, Any], actual: Mapping[str, Any]) -> bool | None:
    if item.get("type") != "agency_compare":
        return None
    cited = set()
    for c in actual.get("citations") or []:
        try:
            cited.add(ids.split_clause_key(ids.split_clause_ver_id(str(c["clause_ver_id"]))[0])[0])
        except InvalidError:
            continue
    return set(item.get("agency") or []) <= cited


@dataclass
class RunConfig:
    golden: str
    split: str
    lang: str = "ko"
    grade: bool = True
    fake: bool = False
    top30: bool = False
    profile: str = "aws"
    target: str = "local"
    run_id: str | None = None
    baseline: str | None = None
    search_type: str = "HYBRID"


def _cost_line(n: int, grade: bool) -> str:
    per = CALLS_PER_ITEM["plan"] + CALLS_PER_ITEM["agent_max"]
    if grade:
        per += CALLS_PER_ITEM["grader_max"]
    return "run_qa: " + str(n) + " items x up to " + str(per) + " model calls = " + str(n * per)


def _grade_item(
    judge: Judge | None,
    item: Mapping[str, Any],
    actual: Mapping[str, Any],
    cache: TextCache,
    lang: str,
) -> tuple[dict[str, Any] | None, bool]:
    """(grade, judge_error)."""
    if judge is None or not needs_model(item, actual):
        return None, False
    texts = []
    for c in actual.get("citations") or []:
        rec = cache(str(c["clause_ver_id"]))
        if rec is not None:
            texts.append(str(rec.get("text") or ""))
    result = judge.grade(item, actual, texts, lang)
    return result.scores, result.scores is None


def score_items(
    items: Sequence[Mapping[str, Any]],
    actuals: Mapping[str, dict[str, Any]],
    grades: Mapping[str, Mapping[str, Any] | None],
    lookup: Callable[[str], Mapping[str, Any] | None],
) -> tuple[list[dict[str, Any]], list[metrics.ItemScores]]:
    rows, scores = [], []
    for item in items:
        qid = str(item["qid"])
        actual = actuals[qid]
        s = metrics.score_item(item, actual, lookup, grades.get(qid))
        scores.append(s)
        grade = grades.get(qid)
        recall = metrics.router_recall(item.get("expected_tools"), actual.get("tools"))
        rows.append(
            {
                "q_id": qid,
                "q_type": item["type"],
                "expected": {
                    "gold": item.get("gold") or [],
                    "alt_gold": item.get("alt_gold") or [],
                },
                "actual": actual,
                "scores": {
                    **s.to_dict(),
                    "router_recall": recall,
                    **({"grade": dict(grade)} if grade else {}),
                },
                "router_ok": None if recall is None else recall == 1.0,
                "all_agencies_cited": all_agencies_cited(item, actual),
                "passed": metrics.passed(s),
            }
        )
    return rows, scores


def _finish(
    cfg: RunConfig,
    run_id: str,
    gold: G.GoldFile,
    rows: list[dict[str, Any]],
    scores: list[metrics.ItemScores],
    *,
    judge_errors: int,
    graded: int,
    models: dict[str, str],
    prompt_ver: dict[str, str],
    extra: Mapping[str, Any],
) -> dict[str, Any]:
    t = thresholds()
    m = metrics.summarize(scores, min_denominator=t.get_int("eval.min_denominator"))
    m.update(metrics.router_summary(rows))
    m["judge_errors"] = judge_errors
    head = {"run_id": run_id, "summary": {"golden_sha": gold.sha, "split": cfg.split,
                                          "lang": cfg.lang}}  # fmt: skip
    full = report.build([{"run": head, "items": rows}], gold.rows)  # Q16 report (9.1)
    m.update(report.flat_keys(full))
    ok = error_rate_ok(judge_errors, graded, t.get_float("eval.judge_error_max"))
    baseline_file = Path(cfg.baseline) if cfg.baseline else store.baseline_path("qa", cfg.split)
    baseline = store.load_baseline(baseline_file)
    summary = {
        "metrics": m,
        "golden_sha": gold.sha,
        "split": cfg.split,
        "lang": cfg.lang,
        "target": cfg.target,
        "fake": cfg.fake,
        "search_type": cfg.search_type,
        "reference_only": m["reference_only"],
        "delta": metrics.delta(m, baseline, gold.sha),
        "replay_of": None,
        "status": "ok" if ok else "judge_errors_over_limit",
        "gate_keys": full["gate_keys"],  # Q17 reads these (Q16)
        "intervals": full["intervals"],
        "by_type": full["by_type"],
        **extra,
    }
    run = {
        "run_id": run_id,
        "ts": runinfo.utc_now().isoformat(),
        "git_sha": runinfo.git_sha(),
        "profile": cfg.profile,
        "models": models,
        "prompt_ver": prompt_ver,
        "kind": "qa",
        "parser_version": None,
        "summary": summary,
    }
    return {"run": run, "items": rows, "metrics": m, "report": full}


def evaluate(
    cfg: RunConfig,
    agent: QaAgent,
    source: TextSource,
    *,
    llm: Any = None,
    root: Path | None = None,
    out: Any = None,
) -> dict[str, Any]:
    """Steps ①~⑥; returns `{run, items, metrics}` (not saved)."""
    out = out or sys.stdout
    run_id = cfg.run_id or runinfo.new_run_id("qa")
    gold = G.load_qa(cfg.golden, root)
    code, cg = check_gold.run(cfg.golden, source=source, run_id=run_id, root=root, out=out)
    if code:
        raise ConfigError("check_gold fail rate over eval.check_gold_max_fail: fix items first")
    passed = check_gold.passed_qids(cg)
    items = [
        i
        for i in G.select_split(gold.rows, cfg.split)
        if str(i["qid"]) in passed and i.get("status") == "verified"
    ]
    judge = None
    if cfg.grade:
        prompt = load_prompt()
        judge = Judge(llm if llm is not None else RuleGrader(), prompt=prompt)
    cache = TextCache(agent.clause_text)
    actuals: dict[str, dict[str, Any]] = {}
    grades: dict[str, dict[str, Any] | None] = {}
    judge_errors = graded = 0
    for item in items:
        qid = str(item["qid"])
        actual, _ = _actual(agent, item, cfg.lang, cfg.top30)
        grade, failed = _grade_item(judge, item, actual, cache, cfg.lang)
        if judge is not None and needs_model(item, actual):
            graded += 1
            judge_errors += int(failed)
        grades[qid] = grade
        actuals[qid] = actual
    rows, scores = score_items(items, actuals, grades, cache)
    for row in rows:  # clause texts used for hits, so --replay needs no AWS
        a = row["actual"]
        keys = (
            set(a.get("top5") or [])
            | set(a.get("top10") or [])
            | set(a.get("candidates") or [])
            | {str(c["clause_ver_id"]) for c in a.get("citations") or []}
        )
        a["texts"] = {k: cache.seen[k] for k in sorted(keys) if k in cache.seen}
    prompt_ver = agent.prompt_versions()
    if judge is not None:
        prompt_ver["grader"] = judge.prompt.version
    extra = {
        "check_gold": {k: cg[k] for k in ("passed", "failed", "skipped", "stale")},
        "doc_not_collected": cg["doc_not_collected"],
        "n_scored": len(items),
    }
    return _finish(
        cfg,
        run_id,
        gold,
        rows,
        scores,
        judge_errors=judge_errors,
        graded=graded,
        models=agent.model_ids(),
        prompt_ver=prompt_ver,
        extra=extra,
    )


def replay(cfg: RunConfig, replay_of: str, *, root: Path | None = None) -> dict[str, Any]:
    """④ and ⑥ again from a stored run (no model, no AWS)."""
    stored = runinfo.read_json(store.local_path(replay_of))
    gold = G.load_qa(cfg.golden, root)
    by_qid = {str(i["qid"]): i for i in gold.rows}
    texts: dict[str, dict[str, Any]] = {}
    actuals: dict[str, dict[str, Any]] = {}
    grades: dict[str, dict[str, Any] | None] = {}
    items = []
    for row in stored["items"]:
        qid = str(row["q_id"])
        if qid not in by_qid:
            continue
        items.append(by_qid[qid])
        actuals[qid] = row["actual"]
        texts.update(row["actual"].get("texts") or {})
        grades[qid] = (row.get("scores") or {}).get("grade")
    rows, scores = score_items(items, actuals, grades, texts.get)
    old = stored["run"]
    graded = sum(1 for i in items if needs_model(i, actuals[str(i["qid"])]))
    errors = int((stored.get("metrics") or {}).get("judge_errors") or 0)
    cfg.split, cfg.lang = old["summary"]["split"], old["summary"]["lang"]
    result = _finish(
        cfg,
        cfg.run_id or runinfo.new_run_id("qa"),
        gold,
        rows,
        scores,
        judge_errors=errors,
        graded=graded,
        models=old.get("models") or {},
        prompt_ver=old.get("prompt_ver") or {},
        extra={"n_scored": len(items)},
    )
    result["run"]["summary"]["replay_of"] = replay_of
    return result


def _print(result: Mapping[str, Any], places: Sequence[str], out: Any) -> None:
    m = result["metrics"]
    d = m["denominators"]
    keys = (
        "r5_strict",
        "r5_lenient",
        "doc5",
        "cite_precision_strict",
        "cite_precision_lenient",
        "gold_cited_rate",
        "refusal_recall",
        "false_refusal",
        "fact_match",
        "correctness_mean",
        "groundedness_mean",
        "r10_strict",
        "mrr10_strict",
        "cand_recall_strict",
        "clause_key_acc",
        "tool_calls_mean",
        "zero_result_rate",
        "graph_cite_rate",
        "explore_token_ratio",
    )
    out.write("run_qa: " + result["run"]["run_id"] + " (" + str(m["n_items"]) + " items)\n")
    for key in keys:
        out.write("  " + key + ": " + str(m[key]) + "\n")
    out.write("  denominators: r5 " + str(d["r5"]) + " · answerable " + str(d["answerable"]))
    out.write(" · no_answer " + str(d["no_answer"]))
    out.write(" · reference_only " + str(m["reference_only"]) + "\n")
    for place in places:
        out.write("  -> " + place + "\n")


def _aws_parts(cfg: RunConfig, save_all: bool) -> tuple[QaAgent, TextSource, Any, Any, Any]:
    """(agent, check_gold source, grader LLM, logwriter Sql, object store) for a person's run."""
    from agent.wiring import aws_wiring  # pragma: no cover - AWS only
    from eval.sources import AuroraSource  # pragma: no cover
    from rqa_common.ports import runtime  # pragma: no cover

    wiring = aws_wiring()  # pragma: no cover
    rt = runtime(cfg.profile)  # pragma: no cover
    if rt.object_store is None:  # pragma: no cover
        raise ConfigError("the runtime profile has no object_store adapter")
    source = AuroraSource(wiring.deps.tools.deps.sql, rt.object_store)  # pragma: no cover
    agent: QaAgent = LocalAgent(wiring)  # pragma: no cover
    if cfg.target == "runtime":  # pragma: no cover - Q17: answers from the deployed Runtime
        from eval.runtime_target import RuntimeAgent, runtime_parts

        agent = RuntimeAgent(wiring, runtime_parts(_secret_reader()))
    sql = wiring.log_sql if save_all else None  # pragma: no cover
    s3 = rt.object_store if save_all else None  # pragma: no cover
    return agent, source, rt.llm, sql, s3  # pragma: no cover


def _secret_reader() -> Callable[[str], str]:  # pragma: no cover - AWS only
    import boto3

    from rqa_common.config import settings

    client = boto3.client("secretsmanager", region_name=settings().get("region"))

    def read(secret_id: str) -> str:
        return str(client.get_secret_value(SecretId=secret_id)["SecretString"])

    return read


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.run_qa")
    p.add_argument("--golden", default="tests/golden/qa/qa_gold.jsonl")
    p.add_argument("--split", choices=("dev", "test", "all"), default="dev")
    p.add_argument("--target", choices=("local", "runtime"), default="local")
    p.add_argument("--run-id")
    p.add_argument("--lang", choices=("ko", "en"), default="ko")
    p.add_argument("--no-grade", action="store_true")
    p.add_argument("--profile", choices=("aws", "hybrid-kb", "local"), default="aws")
    p.add_argument("--save", choices=("local", "all"), default="local")
    p.add_argument("--baseline")
    p.add_argument("--replay")
    p.add_argument("--fake", action="store_true")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--fixture-dir", default=DEFAULT_FIXTURE)
    p.add_argument("--top30", action="store_true")
    p.add_argument("--search-type", choices=SEARCH_TYPES, default="HYBRID")
    return p


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path | None = None,
    out: Any = None,
    agent: QaAgent | None = None,
) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    cfg = RunConfig(
        golden=args.golden,
        split=args.split,
        lang=args.lang,
        grade=not args.no_grade,
        fake=args.fake,
        top30=args.top30,
        profile=args.profile,
        target=args.target,
        run_id=args.run_id,
        baseline=args.baseline,
        search_type=args.search_type,
    )
    try:
        if cfg.run_id and not ids.EVAL_RUN_ID_RE.match(cfg.run_id):
            raise InvalidError("--run-id must look like eval-qa-YYYYMMDDTHHMMSSZ-<sha7>")
        if args.target == "runtime" and (args.fake or agent is not None):
            raise ConfigError("--target runtime calls the deployed Runtime: no --fake")
        if args.replay and not ids.EVAL_RUN_ID_RE.match(args.replay):
            raise InvalidError("--replay takes an eval run_id")
        if args.replay:
            result = replay(cfg, args.replay, root=root)
            places = store.save(result)
        else:
            if agent is not None or args.fake:
                from agent.wiring import fake_wiring

                agent = agent or LocalAgent(fake_wiring()[0])
                source: TextSource = FixtureSource(G.inside(args.fixture_dir, root))
                llm, sql, s3 = None, None, None
            else:
                agent, source, llm, sql, s3 = _aws_parts(cfg, args.save == "all")
            n = len(G.select_split(G.load_qa(cfg.golden, root).rows, cfg.split))
            out.write(_cost_line(n, cfg.grade) + "\n")
            if not args.yes:
                out.write("run_qa: stopped before any call; add --yes to run\n")
                return 2
            if hasattr(agent, "set_search_type"):
                agent.set_search_type(cfg.search_type)
            elif cfg.search_type != "HYBRID":
                raise ConfigError("this agent cannot switch the search type", hint="--search-type")
            result = evaluate(cfg, agent, source, llm=llm, root=root, out=out)
            places = store.save(result, sql=sql, object_store=s3)
    except RqaError as e:
        print("run_qa: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("run_qa: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    _print(result, places, out)
    return 0 if result["run"]["summary"]["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())

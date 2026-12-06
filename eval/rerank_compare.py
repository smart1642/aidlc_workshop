"""r@5 before and after rerank, and the `rerank_fallback` ratio (Q11, 09-retrieval-agent.md 2.1,
12-eval.md 4.2 · 6.1, D-132).

    uv run python -m eval.rerank_compare --golden FILE [--split dev|test|all] [--lang ko|en]
        (--fake [--fail-every N] | --aws --yes) [--out FILE]

Per scored item (verified, answerable, with a `locator = clause` gold): the query node once
(rule model with --fake), then `retrieve_for_plan(plan, top_k = 5)` twice through the same tool
code — once without a rerank port (KB / RRF order) and once with it. Every `search_clauses` pass
is recorded (`tools.search.impl.run_search`), so the output also holds the candidate recall
before rerank (the r@30 place: any gold among the unique re-checked clauses) and the fallback
count of the rerank passes.

- `--fake`: fake corpus + `OverlapRerank` (word overlap between the question and the candidate
  text, a stand-in for the model) — no network. `--fail-every N` makes the rerank of every N-th
  distinct query fail (retry included), which exercises the `rerank_fallback` path and its ratio.
- `--aws --yes` (a person on WSL, H-21 · H-115): `aws_wiring()`; the rerank port is the Bedrock
  Rerank adapter. Copy r5 before / after and the fallback ratio to `docs/worklog.md`.

Exit: 0 done · 2 bad usage / configuration.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from eval import golden as G
from eval import metrics
from eval.golden import NO_ANSWER
from rqa_common.envelope import wrap
from rqa_common.errors import ConfigError, RqaError, UnavailableError
from rqa_common.ports import Rerank
from tools.common import ToolDeps
from tools.run import call_tool, prepare_args
from tools.search.impl import Ranked, SearchRun, run_search

TOP_K = 5
CallTool = Callable[[str, Mapping[str, Any]], dict[str, Any]]
_WORD_RE = re.compile(r"[0-9A-Za-z가-힣]{2,}")


def _words(text: str) -> set[str]:
    return {w.lower() for w in _WORD_RE.findall(text)}


class OverlapRerank:
    """Fake reranker: the share of the query's words found in the candidate text (0..1).

    `fail_every = N` (0 = never): every N-th distinct query always fails with UNAVAILABLE, its
    retry too, so the search falls back (`rerank_fallback`) — deterministic for the ratio."""

    def __init__(self, fail_every: int = 0) -> None:
        self.fail_every = fail_every
        self.n_calls = 0
        self._seen: dict[str, int] = {}

    def top(self, query: str, candidates: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        self.n_calls += 1
        index = self._seen.setdefault(query, len(self._seen) + 1)
        if self.fail_every and index % self.fail_every == 0:
            raise UnavailableError("fake rerank failure")
        q = _words(query)
        out = []
        for c in candidates:
            score = len(q & _words(str(c.get("text") or ""))) / len(q) if q else 0.0
            out.append({**c, "score": round(score, 6)})
        out.sort(key=lambda c: -float(c["score"]))
        return out[:k]


def recording_call(deps: ToolDeps, sink: list[SearchRun]) -> CallTool:
    """A tool call like `call_tool(..., for_llm=False)` that also keeps every search run."""

    @wrap
    def search(args: Mapping[str, Any]) -> dict[str, Any]:
        run = run_search(deps, prepare_args("search_clauses", args))
        sink.append(run)
        return run.result

    def call(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        if name != "search_clauses":
            return call_tool(name, args, deps, for_llm=False)
        return search(args)

    return call


def passes(runs: Sequence[SearchRun]) -> list[Ranked]:
    """Every rerank-capable pass of the runs (the relaxed pass of step 10 included)."""
    out: list[Ranked] = []
    for run in runs:
        out.append(run.before)
        if run.relaxed is not None:
            out.append(run.relaxed)
    return out


@dataclass
class ItemRow:
    qid: str
    before: list[str]
    after: list[str]
    hit_before: bool
    hit_after: bool
    candidate_hit: bool
    n_candidates: int
    rerank_calls: int
    fallbacks: int
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class Comparison:
    rows: list[ItemRow] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        rows = [r for r in self.rows if r.error is None]
        n = len(rows)
        calls = sum(r.rerank_calls for r in rows)
        falls = sum(r.fallbacks for r in rows)

        def ratio(num: int, den: int) -> float | None:
            return round(num / den, 4) if den else None

        hits_b = sum(r.hit_before for r in rows)
        hits_a = sum(r.hit_after for r in rows)
        r5_b, r5_a = ratio(hits_b, n), ratio(hits_a, n)
        return {
            "n_items": n,
            "n_errors": len(self.rows) - n,
            "top_k": TOP_K,
            "r5_before": r5_b,
            "r5_after": r5_a,
            "r5_delta": None if r5_b is None or r5_a is None else round(r5_a - r5_b, 4),
            "hits_before": hits_b,
            "hits_after": hits_a,
            "candidate_recall": ratio(sum(r.candidate_hit for r in rows), n),
            "candidates_mean": round(sum(r.n_candidates for r in rows) / n, 2) if n else None,
            "rerank_calls": calls,
            "rerank_fallbacks": falls,
            "rerank_fallback_ratio": ratio(falls, calls),
        }


def scored_items(rows: Sequence[Mapping[str, Any]], split: str) -> list[Mapping[str, Any]]:
    return [
        i
        for i in G.select_split(rows, split)
        if i.get("status") == "verified" and i.get("type") != NO_ANSWER and metrics.clause_golds(i)
    ]


def compare(
    agent: Any,
    items: Sequence[Mapping[str, Any]],
    rerank: Rerank,
    *,
    lang: str = "ko",
) -> Comparison:
    """`agent` is an `eval.run_qa.LocalAgent`; its tool deps get the rerank port only for the
    second pass of each item."""
    deps: ToolDeps = agent.wiring.deps.tools.deps
    saved = deps.rerank
    lookup = metrics_lookup(agent)
    result = Comparison()
    try:
        for item in items:
            qid = str(item["qid"])
            question = str(item["q_en"] if lang == "en" else item["q_ko"])
            as_of = item.get("as_of")
            golds = metrics.clause_golds(item)
            try:
                plan = agent.plan(question, as_of)
                deps.rerank = None
                before, _ = agent.retrieve(plan, as_of, TOP_K)
                deps.rerank = rerank
                sink: list[SearchRun] = []
                after, _ = agent.retrieve(plan, as_of, TOP_K, call=recording_call(deps, sink))
            except RqaError as e:
                result.rows.append(ItemRow(qid, [], [], False, False, False, 0, 0, 0, e.code.value))
                continue
            all_passes = passes(sink)
            cands = list(dict.fromkeys(c for p in all_passes for c in p.candidates))
            reranked = [p for p in all_passes if p.reranked]
            result.rows.append(
                ItemRow(
                    qid=qid,
                    before=before,
                    after=after,
                    hit_before=metrics.any_hit(before, golds, lookup),
                    hit_after=metrics.any_hit(after, golds, lookup),
                    candidate_hit=metrics.any_hit(cands, golds, lookup),
                    n_candidates=len(cands),
                    rerank_calls=len(reranked),
                    fallbacks=sum(p.fallback for p in reranked),
                )
            )
    finally:
        deps.rerank = saved
    return result


def metrics_lookup(agent: Any) -> metrics.Lookup:
    cache: dict[str, Mapping[str, Any] | None] = {}

    def lookup(cvid: str) -> Mapping[str, Any] | None:
        if cvid not in cache:
            cache[cvid] = agent.clause_text(cvid)
        return cache[cvid]

    return lookup


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.rerank_compare")
    p.add_argument("--golden", default="tests/golden/qa/qa_gold.jsonl")
    p.add_argument("--split", choices=("dev", "test", "all"), default="all")
    p.add_argument("--lang", choices=("ko", "en"), default="ko")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fake", action="store_true")
    mode.add_argument("--aws", action="store_true")
    p.add_argument("--fail-every", type=int, default=0)
    p.add_argument("--yes", action="store_true")
    p.add_argument("--out")
    return p


def _parts(args: argparse.Namespace) -> tuple[Any, Rerank]:
    from eval.run_qa import LocalAgent

    if args.fake:
        from agent.wiring import fake_wiring

        return LocalAgent(fake_wiring()[0]), OverlapRerank(args.fail_every)
    if not args.yes:  # pragma: no cover - a person's run
        raise ConfigError("--aws calls Bedrock (query node, KB, Rerank): add --yes")
    from agent.wiring import aws_wiring  # pragma: no cover - AWS only

    wiring = aws_wiring()  # pragma: no cover
    rerank = wiring.deps.tools.deps.rerank  # pragma: no cover
    if rerank is None:  # pragma: no cover
        raise ConfigError("runtime.aws.yaml has no rerank adapter", hint="config/runtime.aws.yaml")
    return LocalAgent(wiring), rerank  # pragma: no cover


def main(argv: Sequence[str] | None = None, *, out: Any = None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        if args.fail_every < 0:
            raise ConfigError("--fail-every must be 0 or more")
        agent, rerank = _parts(args)
        items = scored_items(G.load_qa(args.golden).rows, args.split)
        result = compare(agent, items, rerank, lang=args.lang)
    except RqaError as e:
        print("rerank_compare: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("rerank_compare: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    s = result.summary()
    data = {"summary": s, "items": [r.to_dict() for r in result.rows]}
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        path = G.inside(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    out.write(
        "rerank_compare: items {n_items} · r@5 before {r5_before} -> after {r5_after} "
        "(delta {r5_delta}) · candidate recall {candidate_recall} · rerank_fallback "
        "{rerank_fallbacks}/{rerank_calls} = {rerank_fallback_ratio}\n".format(**s)
    )
    if not args.out:
        out.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

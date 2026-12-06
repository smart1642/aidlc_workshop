"""The full Q&A metric report of Q16 (agent-docs/design/12-eval.md 9.1, EV-09, D-145 · D-146).

    uv run python -m eval.report RUN [RUN ...] [--golden FILE] [--injection FILE] [--out FILE]
        [--md FILE]

One report over one or more stored runs (`eval/out/{run_id}.json`, usually the `ko` and the `en`
run of the same golden file and split):

- overall metrics (the 6.1 keys + Q16 keys: r@10 · MRR@10 · candidate recall · clause key
  accuracy · strict / lenient) with a Wilson interval on every proportion (`eval.wilson_z`);
- the same per query language (each run's `--lang`) and per golden `type`;
- the 4-cell table (query language x gold document language) only from
  `eval.lang_cells_min_items` distinct items (D-103), otherwise a reason;
- agent log metrics: mean tool calls, zero-result tool call share (per tool), router recall,
  `all_agencies_cited` rate, refusal metrics, `rerank_fallback` share, version accuracy on the
  `as_of` items;
- graph metrics (12-eval.md 9.1 is the definition): graph citation rate, relation use per edge
  label, exploration token ratio (by output characters, D-145), graph tool zero-result share per
  tool and label;
- `not_measured`: the 9.1 rows that need inputs this run does not have, with the reason;
- `gate_keys`: the values Q17's gate reads (and the injection failure count when given).

Pure functions on stored rows: no model, no AWS. `run_qa` puts the single-run report in its
result.

Exit: 0 done · 2 bad usage / configuration.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from eval import golden as G
from eval import metrics, runinfo, stats, store
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, RqaError
from rqa_common.ids import EVAL_RUN_ID_RE

# Tools of `rqa-tools-graph` (05-contracts.md 8, 09-retrieval-agent.md 3): a clause brought in
# first by one of them counts for the graph citation rate. `revision_chain` walks SUPERSEDES.
GRAPH_TOOLS = ("revision_chain", "graph_neighbors", "find_anchor")
TOOL_LABEL = {"revision_chain": "SUPERSEDES"}
# The keys shown per language and per type (the full set stays in `overall`).
SLICE_KEYS = (
    "r5_strict",
    "r5_lenient",
    "r10_strict",
    "r10_lenient",
    "mrr10_strict",
    "mrr10_lenient",
    "cand_recall_strict",
    "cand_recall_lenient",
    "doc5",
    "gold_cited_rate",
    "cite_precision_strict",
    "cite_precision_lenient",
    "refusal_recall",
    "false_refusal",
    "cannot_answer_acc",
    "fact_match",
    "correctness_mean",
    "groundedness_mean",
    "n_items",
)
NOT_MEASURED = {
    "revision_pr": "개정 P/R: 식약처 신구조문 대비표 정답(change_class)이 골든셋에 없다(사람 몫)",
    "term_layers": "용어 3층 시험: 도구 층은 find_anchor(Q13)가 있어야 한다",
    "translation_blocked": "번역 차단 수: 가드레일 차단 기록(Q14)이 평가 실행 기록에 없다",
    "robots_exceptions": "robots 예외 건수: 수집 실행 기록의 값이라 Q&A 실행 밖이다",
    "as_of_leak": "시점 누수율·시점 부분집합 자동 생성: 실험 X44(D-103)",
}


def label_of(path: Mapping[str, Any]) -> str | None:
    """Edge label of one path (`{tool, label?}`): the stored label, else the tool's fixed one."""
    label = path.get("label")
    return str(label) if label else TOOL_LABEL.get(str(path.get("tool")))


def _ratio(num: float, den: float) -> float | None:
    return round(num / den, 4) if den else None


def _ok_rows(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Answerable rows without an error (the graph and log metrics look at real runs only)."""
    return [r for r in rows if r.get("q_type") != G.NO_ANSWER and not r["actual"].get("error")]


def graph_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """12-eval.md 9.1 graph row (GR-36) over rows that stored `cited_paths` / `tool_calls`."""
    ok = _ok_rows(rows)
    with_paths = [r for r in ok if "cited_paths" in r["actual"]]
    cited = graph_first = 0
    label_items: dict[str, int] = {}
    for r in with_paths:
        labels: set[str] = set()
        for paths in r["actual"]["cited_paths"].values():
            cited += 1
            if paths and str(paths[0].get("tool")) in GRAPH_TOOLS:
                graph_first += 1
            labels |= {lb for lb in (label_of(p) for p in paths) if lb}
        for lb in labels:
            label_items[lb] = label_items.get(lb, 0) + 1
    ratios = []
    for r in ok:
        chars = r["actual"].get("tool_chars") or {}
        total = sum(int(v) for v in chars.values())
        if total:
            graph = sum(int(v) for k, v in chars.items() if k in GRAPH_TOOLS)
            ratios.append(graph / total)
    zero: dict[str, list[int]] = {}
    for r in ok:
        for call in r["actual"].get("tool_calls") or []:
            tool = str(call.get("tool"))
            if tool not in GRAPH_TOOLS:
                continue
            for key in {"tool:" + tool, "label:" + str(label_of(call) or "-")}:
                cell = zero.setdefault(key, [0, 0])
                cell[0] += int(_zero(call))
                cell[1] += 1
    return {
        "graph_cite_rate": _ratio(graph_first, cited),
        "relation_use": {lb: _ratio(n, len(with_paths)) for lb, n in sorted(label_items.items())},
        "explore_token_ratio": round(sum(ratios) / len(ratios), 4) if ratios else None,
        "graph_zero_rate": {k: _ratio(v[0], v[1]) for k, v in sorted(zero.items())},
        "denominators": {
            "citations": cited,
            "items_with_paths": len(with_paths),
            "items_with_tool_chars": len(ratios),
        },
    }


def _zero(call: Mapping[str, Any]) -> bool:
    """A zero-result call: the tool answered ok with no item."""
    return call.get("status") == "ok" and not int(call.get("n_items") or 0)


def log_metrics(
    rows: Sequence[Mapping[str, Any]], gold: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """Agent log row of 12-eval.md 9.1 + router, agency compare, rerank and version accuracy."""
    ok = _ok_rows(rows)
    calls = [c for r in ok for c in r["actual"].get("tool_calls") or []]
    per_tool: dict[str, list[int]] = {}
    for c in calls:
        cell = per_tool.setdefault(str(c.get("tool")), [0, 0])
        cell[0] += int(_zero(c))
        cell[1] += 1
    counted = [int(r["actual"]["n_tool_calls"]) for r in ok if r["actual"].get("n_tool_calls")
               is not None]  # fmt: skip
    compare = [r for r in rows if r.get("all_agencies_cited") is not None]
    rr_calls = sum(int(r["actual"].get("rerank_calls") or 0) for r in rows)
    rr_falls = sum(int(r["actual"].get("rerank_fallbacks") or 0) for r in rows)
    timed = [
        r for r in rows
        if r.get("q_type") != G.NO_ANSWER and (gold.get(str(r["q_id"])) or {}).get("as_of")
    ]  # fmt: skip
    timed_ok = sum(1 for r in timed if (r.get("scores") or {}).get("gold_cited"))
    return {
        "tool_calls_mean": round(sum(counted) / len(counted), 2) if counted else None,
        "zero_result_rate": _ratio(sum(v[0] for v in per_tool.values()), len(calls)),
        "zero_result_by_tool": {k: _ratio(v[0], v[1]) for k, v in sorted(per_tool.items())},
        "all_agencies_cited_rate": _ratio(
            sum(1 for r in compare if r["all_agencies_cited"]), len(compare)
        ),
        "rerank_fallback_rate": _ratio(rr_falls, rr_calls),
        "as_of_acc": _ratio(timed_ok, len(timed)),
        "denominators": {
            "tool_calls": len(calls),
            "items_logged": len(counted),
            "agency_compare": len(compare),
            "rerank_calls": rr_calls,
            "as_of": len(timed),
        },
        "counts": {
            "all_agencies_cited_rate": [
                sum(1 for r in compare if r["all_agencies_cited"]),
                len(compare),
            ],
            "as_of_acc": [timed_ok, len(timed)],
        },
    }


def with_intervals(counts: Mapping[str, Sequence[int]], z: float) -> dict[str, Any]:
    """Wilson interval of every proportion with a denominator (null otherwise)."""
    out: dict[str, Any] = {}
    for key, (num, den) in sorted(counts.items()):
        interval = stats.wilson(int(num), int(den), z)
        out[key] = {"k": int(num), "n": int(den), "wilson": list(interval) if interval else None}
    return out


def _summarize(rows: Sequence[Mapping[str, Any]], min_den: int) -> dict[str, Any]:
    scores = [metrics.ItemScores.from_dict(r["scores"]) for r in rows]
    m = metrics.summarize(scores, min_denominator=min_den)
    m.update(metrics.router_summary(rows))
    return m


def _slice(m: Mapping[str, Any]) -> dict[str, Any]:
    return {k: m.get(k) for k in SLICE_KEYS}


def gold_doc_lang(row: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Language of the strict gold document, read from the clause texts stored for the item
    (`actual.texts`); `unknown` when no stored clause belongs to a gold document."""
    docs = {str(g["doc"]) for g in item.get("gold") or [] if g.get("doc")}
    for cvid, text in sorted((row["actual"].get("texts") or {}).items()):
        if metrics.doc_of(cvid) in docs and text.get("lang"):
            return str(text["lang"])
    return "unknown"


def build(
    results: Sequence[Mapping[str, Any]],
    gold_items: Iterable[Mapping[str, Any]] = (),
    *,
    injection: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The report over stored results (`{run, items}` each). Runs must share `golden_sha`."""
    if not results:
        raise ConfigError("no run to report")
    shas = {r["run"]["summary"].get("golden_sha") for r in results}
    if len(shas) > 1:
        raise ConfigError("runs of different golden files (golden_sha) cannot share a report")
    t = thresholds()
    min_den, z = t.get_int("eval.min_denominator"), t.get_float("eval.wilson_z")
    gold = {str(i["qid"]): i for i in gold_items}
    tagged = [(str(r["run"]["summary"].get("lang") or "ko"), row) for r in results
              for row in r["items"]]  # fmt: skip
    rows = [row for _, row in tagged]
    overall = _summarize(rows, min_den)
    by_lang = {
        lang: _slice(_summarize([row for lg, row in tagged if lg == lang], min_den))
        for lang in sorted({lg for lg, _ in tagged})
    }
    by_type = {
        q: _slice(_summarize([row for row in rows if row["q_type"] == q], min_den))
        for q in sorted({str(row["q_type"]) for row in rows})
    }
    n_distinct = len({str(row["q_id"]) for row in rows})
    need = t.get_int("eval.lang_cells_min_items")
    if n_distinct >= need:
        cells: dict[str, list[Mapping[str, Any]]] = {}
        for lang, row in tagged:
            doc_lang = gold_doc_lang(row, gold.get(str(row["q_id"])) or {})
            cells.setdefault(lang + "x" + doc_lang, []).append(row)
        lang_cells: dict[str, Any] = {k: _slice(_summarize(v, min_den)) for k, v in cells.items()}
    else:
        lang_cells = {"skipped": "items " + str(n_distinct) + " < " + str(need) + " (D-103)"}
    log = log_metrics(rows, gold)
    graph = graph_metrics(rows)
    counts = {**overall["counts"], **log["counts"]}
    promptfoo_fail = None if injection is None else int(injection.get("failed") or 0)
    return {
        "runs": [r["run"]["run_id"] for r in results],
        "golden_sha": shas.pop(),
        "splits": sorted({str(r["run"]["summary"].get("split")) for r in results}),
        "overall": overall,
        "intervals": with_intervals(counts, z),
        "by_lang": by_lang,
        "by_type": by_type,
        "lang_cells": lang_cells,
        "agent_log": log,
        "graph": graph,
        "injection": dict(injection) if injection is not None else None,
        "not_measured": dict(NOT_MEASURED),
        "gate_keys": {
            "r5_hits": overall["r5_hits"],
            "gold_cited_rate": overall["gold_cited_rate"],
            "refusal_recall": overall["refusal_recall"],
            "false_refusal": overall["false_refusal"],
            "reference_only": overall["reference_only"],
            "promptfoo_fail": promptfoo_fail,
        },
    }


def flat_keys(report: Mapping[str, Any]) -> dict[str, Any]:
    """The Q16 scalar keys added to `summary.metrics` (12-eval.md 6.3 "지표만 더한다")."""
    log, graph = report["agent_log"], report["graph"]
    return {
        "tool_calls_mean": log["tool_calls_mean"],
        "zero_result_rate": log["zero_result_rate"],
        "all_agencies_cited_rate": log["all_agencies_cited_rate"],
        "rerank_fallback_rate": log["rerank_fallback_rate"],
        "as_of_acc": log["as_of_acc"],
        "graph_cite_rate": graph["graph_cite_rate"],
        "explore_token_ratio": graph["explore_token_ratio"],
    }


def _fmt(value: Any) -> str:
    return "-" if value is None else str(value)


def to_markdown(report: Mapping[str, Any]) -> str:
    """A human table of the report (for `docs/worklog.md` notes)."""
    o, iv = report["overall"], report["intervals"]
    lines = ["# 평가 보고서 " + " · ".join(report["runs"]), ""]
    lines += ["- golden_sha: " + _fmt(report["golden_sha"]),
              "- split: " + ", ".join(report["splits"]),
              "- reference_only(r@5 분모 < eval.min_denominator): " + _fmt(o["reference_only"]),
              ""]  # fmt: skip
    lines += ["| 지표 | 값 | k/n | Wilson 95% |", "| --- | --- | --- | --- |"]
    for key in [*SLICE_KEYS[:-1], "r5_all", "clause_key_acc", "reason_match", "filter_loss"]:
        cell = iv.get(key)
        kn = (str(cell["k"]) + "/" + str(cell["n"])) if cell else "-"
        w = cell["wilson"] if cell else None
        lines.append("| " + key + " | " + _fmt(o.get(key)) + " | " + kn + " | " + _fmt(w) + " |")
    lines.append("")
    for title, table in (("질의 언어별", report["by_lang"]), ("유형별", report["by_type"])):
        lines += ["## " + title, "", "| 나눔 | r5 엄격 | r5 관대 | r10 엄격 | MRR@10 | 후보 재현율 "
                  "| 정답 인용률 | 거절 재현율 | 거짓 거절률 | 문항 |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
        for name, m in table.items():
            vals = [m["r5_strict"], m["r5_lenient"], m["r10_strict"], m["mrr10_strict"],
                    m["cand_recall_strict"], m["gold_cited_rate"], m["refusal_recall"],
                    m["false_refusal"], m["n_items"]]  # fmt: skip
            lines.append("| " + name + " | " + " | ".join(_fmt(v) for v in vals) + " |")
        lines.append("")
    lines += ["## 언어 4칸", "", "```json", json.dumps(report["lang_cells"], ensure_ascii=False),
              "```", ""]  # fmt: skip
    for title, key in (("에이전트 로그", "agent_log"), ("그래프", "graph")):
        block = {k: v for k, v in report[key].items() if k not in ("counts",)}
        lines += ["## " + title, "", "```json", json.dumps(block, ensure_ascii=False, indent=1),
                  "```", ""]  # fmt: skip
    lines += ["## 인젝션 세트", "", _fmt(report["injection"] and {
        k: report["injection"][k] for k in ("total", "passed", "failed", "skipped")
    }), ""]  # fmt: skip
    lines += ["## 재지 않은 것", ""]
    lines += ["- `" + k + "`: " + v for k, v in report["not_measured"].items()]
    return "\n".join(lines) + "\n"


def _load(run_id: str) -> dict[str, Any]:
    if not EVAL_RUN_ID_RE.match(run_id):
        raise InvalidError("not an eval run_id: " + run_id)
    path = store.local_path(run_id)
    if not path.exists():
        raise ConfigError("no stored run " + str(path))
    data: dict[str, Any] = runinfo.read_json(path)
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.report")
    p.add_argument("runs", nargs="+")
    p.add_argument("--golden", default="tests/golden/qa/qa_gold.jsonl")
    p.add_argument("--injection", help="JSON output of python -m eval.injection --out")
    p.add_argument("--out", help="report JSON (default: printed)")
    p.add_argument("--md", help="report Markdown")
    return p


def main(argv: Sequence[str] | None = None, *, out: Any = None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        results = [_load(r) for r in args.runs]
        gold = G.load_qa(args.golden).rows
        injection = None
        if args.injection:
            injection = json.loads(G.inside(args.injection).read_text(encoding="utf-8"))["summary"]
        report = build(results, gold, injection=injection)
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            path = G.inside(args.out)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        else:
            out.write(text)
        if args.md:
            md = G.inside(args.md)
            md.parent.mkdir(parents=True, exist_ok=True)
            md.write_text(to_markdown(report), encoding="utf-8")
    except RqaError as e:
        print("report: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as e:
        print("report: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

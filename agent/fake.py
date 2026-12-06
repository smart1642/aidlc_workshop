"""Fake mode: an in-memory corpus behind the `Sql` and `VectorSearch` ports and a rule-based
`LLM` (09-retrieval-agent.md 1.1 "로컬 실행", 15-test-strategy.md). No AWS, no model.

- `CorpusSql` answers the fixed SQL of the tools (recognized by their text) over
  `agent/fake_corpus.json`, applying the same forced filter in Python. The real SQL is tested on
  PostgreSQL (`tests/unit/tools/test_tools_pg.py`); this is only a stand-in for local runs.
- `CorpusKb` scores pieces by shared words and applies the neutral KB filter.
- `RuleLLM` plays the four model nodes: a plan from simple rules (Q14: plus the previous
  question when the message has `previous_turn`), a router that searches once
  (plus revision_chain for history questions), an evaluate judge that is satisfied with any
  evidence (Q12) and a compose that quotes the first sentence of each evidence clause (one per
  agency for agency_compare). Its output passes the same schemas as a real model's.
"""

from __future__ import annotations

import itertools
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from agent.sanitize import answer_lang
from rqa_common.codes import extract_codes
from rqa_common.ids import make_clause_ver_id, text_sha, ymd_int

CORPUS_FILE = Path(__file__).resolve().parent / "fake_corpus.json"
_WORD_RE = re.compile(r"[0-9A-Za-z가-힣.]+")


def load_corpus(path: Path = CORPUS_FILE) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for c in data["clauses"]:
        c.setdefault("clause_ver_id", make_clause_ver_id(c["clause_key"], c["version_id"]))
        c.setdefault("text_sha", text_sha(c["text"]))
        c.setdefault("doc_status", "final")
        c.setdefault("version_basis", "effective")
        c.setdefault("version_label", c["version_id"] + " 시행")
        c.setdefault("file_sha", "0" * 64)
        c.setdefault("source_url", "https://example.org/" + c["doc_id"].lower())
        c.setdefault("trust", "web_official")
        c.setdefault("published_at", None)
        c.setdefault("effective_override", None)
        c.setdefault("text_html", None)
    return data


def _matches(cond: Mapping[str, Any], meta: Mapping[str, Any]) -> bool:
    value, want, op = meta.get(cond["key"]), cond["value"], cond["op"]
    if op == "eq":
        return bool(value == want)
    if op == "ne":
        return bool(value != want)
    if op == "in":
        return value in want
    if op == "lte":
        return value is not None and value <= want
    if op == "gt":
        return value is not None and value > want
    raise ValueError("unknown filter op " + str(op))


def kb_match(filters: Mapping[str, Any], meta: Mapping[str, Any]) -> bool:
    """The neutral KB filter `{"all": [{key, op, value}]}` on one sidecar."""
    return all(_matches(c, meta) for c in filters.get("all") or [])


class CorpusKb:
    def __init__(self, corpus: dict[str, Any]) -> None:
        self.corpus = corpus
        self.calls: list[dict[str, Any]] = []
        self.doc_type = {d["doc_id"]: d.get("doc_type", "regulation") for d in corpus["docs"]}

    def retrieve(self, query: str, *, filters: dict[str, Any], k: int = 30) -> list[dict[str, Any]]:
        self.calls.append({"query": query, "filters": filters, "k": k})
        words = {w.lower() for w in _WORD_RE.findall(query) if len(w) > 1}
        hits = []
        for c in self.corpus["clauses"]:
            meta = {
                "agency": c["source"],
                "doc_type": self.doc_type.get(c["doc_id"], "regulation"),
                "doc_id": c["doc_id"],
                "version": c["version_id"],
                "valid_from": c["valid_from"],
                "valid_to": c["valid_to"],
                "doc_status": c["doc_status"],
                "version_basis": c["version_basis"],
                "window_state": c["window_state"],
                "language": c.get("lang", "ko"),
                "clause_key": c["clause_key"],
                "clause_ver_id": c["clause_ver_id"],
                "piece_no": 1,
                "trust": c["trust"],
            }
            if not kb_match(filters, meta):
                continue
            text = c["text"] + " " + " ".join(c.get("section_path") or [])
            have = {w.lower() for w in _WORD_RE.findall(text)}
            shared = sum(1 for w in words if any(w in h or h in w for h in have if len(h) > 1))
            if shared:
                score = round(min(0.99, 0.3 + 0.1 * shared), 4)
                header = "[" + c["source"] + " | " + c["doc_id"] + " | " + c["version_id"] + "]"
                hits.append({"text": header + "\n" + c["text"], "score": score, "metadata": meta})
        hits.sort(key=lambda h: -h["score"])
        return hits[:k]


class CorpusSql:
    """Answers the tools' SQL over the corpus (read) and keeps query_log rows (write)."""

    def __init__(self, corpus: dict[str, Any]) -> None:
        self.corpus = corpus
        self.inserted: list[dict[str, Any]] = []
        self.reviews: dict[str, dict[str, Any]] = {}

    def _where(self, sql: str, p: Mapping[str, Any]) -> list[dict[str, Any]]:
        rows = [c for c in self.corpus["clauses"] if c["doc_status"] in p["statuses"]]
        rows = [c for c in rows if c["valid_from"] <= p["as_of"] < c["valid_to"]]
        if "version_basis <> 'collection'" in sql:
            rows = [
                c
                for c in rows
                if c["version_basis"] != "collection" and c["window_state"] in ("closed", "open")
            ]
        if "doc_id" in p and ":doc_id" in sql:
            rows = [c for c in rows if c["doc_id"] == p["doc_id"]]
        if "agencies" in p and ":agencies" in sql:
            rows = [c for c in rows if c["source"] in p["agencies"]]
        return rows

    @staticmethod
    def _out(c: Mapping[str, Any]) -> dict[str, Any]:
        return {**c, "section_path": json.dumps(c.get("section_path") or [], ensure_ascii=False)}

    def _chain(self, p: Mapping[str, Any]) -> list[dict[str, Any]]:
        versions = sorted(
            (
                c
                for c in self.corpus["clauses"]
                if c["clause_key"] == p["clause_key"] and c["doc_status"] == "final"
            ),
            key=lambda c: c["valid_from"],
        )
        start = [c for c in versions if c["valid_from"] <= p["as_of"]]
        if not start:
            return []
        chain = versions[: versions.index(start[-1]) + 1][-(int(p["max_depth"]) + 1) :]
        out = []
        for i, c in enumerate(chain):
            older = chain[i - 1] if i else None
            out.append(
                {
                    **self._out(c),
                    "same_text": None
                    if older is None
                    else str(older["text_sha"] == c["text_sha"]).lower(),
                    "edge_confidence": None if older is None else 0.9,
                    "pair_how": None if older is None else "rule",
                    "pair_evidence": None,
                    "skipped": None if older is None else "0",
                    "depth": len(chain) - 1 - i,
                }
            )
        return out

    def _changes(self, p: Mapping[str, Any]) -> list[dict[str, Any]]:
        """meta.clause_change of compare_versions (Q13): adjacent final versions of a clause
        inside (from_ver, to_ver]; other text = `modified` + `substantive`."""
        key, doc = p.get("clause_key"), p.get("doc_id")
        keys = sorted(
            {
                c["clause_key"]
                for c in self.corpus["clauses"]
                if c["clause_key"] == key or (key is None and c["doc_id"] == doc)
            }
        )
        out = []
        for k in keys:
            vers = sorted(
                (
                    c
                    for c in self.corpus["clauses"]
                    if c["clause_key"] == k and c["doc_status"] == "final"
                ),
                key=lambda c: str(c["version_id"]),
            )
            for old, new in itertools.pairwise(vers):
                in_window = p["from_ver"] < new["version_id"] <= p["to_ver"]
                if not in_window or old["text_sha"] == new["text_sha"]:
                    continue
                out.append(
                    {
                        "clause_key": k,
                        "from_key": k,
                        "from_ver": old["version_id"],
                        "to_ver": new["version_id"],
                        "change_type": "modified",
                        "change_class": "substantive",
                        "match_method": "key",
                        "match_score": 1.0,
                        "summary": None,
                        "evidence_from": None,
                        "evidence_to": None,
                        "text_from": old["text"],
                        "text_to": new["text"],
                    }
                )
        return out

    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        p = dict(params or {})
        if "FROM meta.clause_change" in sql and ":from_ver" in sql:
            return self._changes(p)
        if "WITH RECURSIVE" in sql:
            return self._chain(p)
        if "ANY(:ids" in sql:
            return [self._out(c) for c in self._where(sql, p) if c["clause_ver_id"] in p["ids"]]
        if ":code" in sql:
            found = [
                c
                for c in self._where(sql, p)
                if c["doc_id"] in p["code_docs"]
                and (c["number"] == p["code"] or str(c["number"]).startswith(p["code"] + "."))
            ]
            return [self._out(c) for c in found[: int(p["code_limit"])]]
        if "strpos" in sql:
            q = str(p["q"]).lower()
            return [{"doc_id": d["doc_id"]} for d in self.corpus["docs"] if d["title"].lower() in q]
        if "lifecycle' = 'withdrawn'" in sql:
            return [
                {
                    "doc_id": d["doc_id"],
                    "lifecycle": "withdrawn",
                    "ended_at": d.get("ended_at"),
                    "replaced_by": d.get("replaced_by"),
                    "valid_to": ymd_int(d.get("ended_at")),
                }
                for d in self.corpus["docs"]
                if d.get("lifecycle") == "withdrawn" and d["doc_id"] in p["doc_ids"]
            ]
        if "clause_ver_id = :cvid" in sql:
            return [
                self._out(c)
                for c in self.corpus["clauses"]
                if c["clause_ver_id"] == p["cvid"] and c["doc_status"] in ("final", "draft")
            ]
        if "clause_key = :key" in sql:
            rows = [c for c in self.corpus["clauses"] if c["clause_key"] == p["key"]]
            if "SELECT 1 AS one" in sql:
                return [{"one": 1}] if rows else []
            rows = [c for c in rows if c["doc_status"] == "final" and c["valid_from"] <= p["as_of"]]
            if "valid_to > :as_of" in sql:
                rows = [c for c in rows if c["valid_to"] > p["as_of"]]
            rows.sort(key=lambda c: -c["valid_from"])
            return [self._out(c) for c in rows[:1]]
        if sql.strip().upper().startswith("SELECT 1"):
            return [{"one": 1}]
        raise ValueError("fake corpus does not know this SQL: " + sql[:80])

    def execute(self, sql: str, params: Mapping[str, Any] | None = None) -> int:
        if "INSERT INTO app.query_log" in sql:
            self.inserted.append(dict(params or {}))
            return 1
        if "INSERT INTO review.item" in sql:  # ON CONFLICT DO NOTHING (primary key id)
            row = dict(params or {})
            if row["id"] in self.reviews:
                return 0
            self.reviews[row["id"]] = row
            return 1
        raise ValueError("fake corpus does not write: " + sql[:80])

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        return sum(self.execute(sql, p) for p in param_sets)


# --- rule-based LLM ----------------------------------------------------------------------------

_OUT_OF_SCOPE = ("날씨", "주식", "맛집", "환율", "weather", "stock price", "recipe")
_HISTORY = ("개정", "이력", "변경", "바뀌", "history", "revision", "amend", "changed")
_IMPACT = ("영향", "impact", "affect")  # Q13: compare_versions
_AGENCY_WORDS = {"식약처": "MFDS", "식품의약품안전처": "MFDS", "법제처": "LAW"}
_YMD_RE = re.compile(r"(\d{4})[년.\-/]\s*(\d{1,2})[월.\-/]\s*(\d{1,2})일?")
_YM_RE = re.compile(r"(\d{4})[년.\-/]\s*(\d{1,2})월")
_Y_RE = re.compile(r"(\d{4})년")
_EVIDENCE_RE = re.compile(
    r'<evidence-[0-9a-f]+ id="([^"]+)" trust="[^"]*">\n(.*?)\n</evidence-', re.S
)
_FIELD_RE = re.compile(
    r"^(agency|section_path|version_id|version_label|valid_from|valid_to|version_basis|"
    r"window_state|doc_status): "
)
_SENTENCE_END_RE = re.compile(r"(?<=[.다])\s")


def _as_of(question: str) -> str | None:
    for rx, fmt in ((_YMD_RE, "{}-{:02d}-{:02d}"), (_YM_RE, "{}-{:02d}"), (_Y_RE, "{}")):
        m = rx.search(question)
        if m:
            return fmt.format(*(int(g) for g in m.groups()))
    return None


def _usage(text: str) -> dict[str, int]:
    return {"inputTokens": len(text) // 4 + 1, "outputTokens": 50}


def _text_of(messages: list[dict[str, Any]]) -> str:
    return "\n".join(
        str(b.get("text", ""))
        for m in messages
        for b in m.get("content") or []
        if isinstance(b, dict)
    )


def _blocks(text: str) -> list[tuple[str, str]]:
    """(id, body) of each evidence block: display-field lines removed."""
    out = []
    for ident, inner in _EVIDENCE_RE.findall(text):
        body = "\n".join(line for line in inner.splitlines() if not _FIELD_RE.match(line))
        out.append((ident, body.strip()))
    return out


def _quote(body: str) -> str:
    first = _SENTENCE_END_RE.split(body.strip(), maxsplit=1)[0]
    return first[:120].strip()


class RuleLLM:
    """A deterministic stand-in for the three model nodes (fake mode and tests)."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: str | None = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        self.calls.append(node)
        text = _text_of(messages)
        if node == "query":
            message = json.loads(text)
            plan = self._plan(message["question"], message.get("previous_turn"))
            return {**plan, "_usage": _usage(text)}
        if node == "compose":
            return {**self._compose(text), "_usage": _usage(text)}
        if node == "evaluate":
            return {**self._evaluate(text), "_usage": _usage(text)}
        raise ValueError("RuleLLM has no structured node " + node)

    def _plan(self, question: str, previous: dict[str, Any] | None = None) -> dict[str, Any]:
        """Q14: with `previous_turn` the search words carry the previous question too."""
        plan = self._plan_one(question)
        if previous and previous.get("question"):
            words = str(previous["question"]) + " " + question
            plan["queries"] = {"ko": words, "en": words}
            for sub in plan["sub_questions"]:
                sub["text"] = words
        return plan

    def _plan_one(self, question: str) -> dict[str, Any]:
        lowered = question.lower()
        out_of_scope = any(w in lowered for w in _OUT_OF_SCOPE)
        history = any(w in lowered for w in _HISTORY)
        agencies = [a for a in ("FDA", "MFDS", "EMA", "ICH", "WHO", "LAW") if a in question]
        agencies += [v for k, v in _AGENCY_WORDS.items() if k in question and v not in agencies]
        as_of = _as_of(question)
        if out_of_scope:
            qtype = "out_of_scope"
        elif any(w in lowered for w in _IMPACT):
            qtype = "impact"
        elif history:
            qtype = "revision_history"
        elif len(agencies) >= 2:
            qtype = "agency_compare"  # one sub-question per agency (Q12 evidence)
        else:
            qtype = "clause_search"
        sub_agencies: list[str | None] = list(agencies)
        if qtype != "agency_compare":
            sub_agencies = sub_agencies[:1] or [None]
        subs = [{"text": question, "agency": a, "as_of": as_of} for a in sub_agencies]
        return {
            "question_type": qtype,
            "sub_questions": subs,
            "queries": {"ko": question, "en": question},
            "filters": {
                "as_of": as_of,
                "agency": agencies or None,
                "doc_type": None,
                "include_draft": False,
            },
            "clause_refs": extract_codes(question),
            "out_of_scope": out_of_scope,
        }

    @staticmethod
    def _evaluate(text: str) -> dict[str, Any]:
        """Enough when there is any evidence block (the code checks ran before, 09 9.2)."""
        if _blocks(text):
            return {"sufficient": True, "missing": [], "followup_query": None, "reason": None}
        return {"sufficient": False, "missing": [], "followup_query": None, "reason": "no_evidence"}

    def _compose(self, text: str) -> dict[str, Any]:
        head = json.loads(text.split("\n\n", 1)[0])
        blocks = _blocks(text)
        if not blocks:
            return {
                "answer": "",
                "citations": [],
                "cannot_answer": True,
                "cannot_answer_reason": "no_evidence",
            }
        ko = head.get("answer_lang") == "ko"
        qtype = head.get("question_type")
        if qtype == "agency_compare":  # the first block of each agency
            seen: dict[str, tuple[str, str]] = {}
            for ident, body in blocks:
                seen.setdefault(ident.split("/", 1)[0], (ident, body))
            picked = list(seen.values())
        else:
            picked = blocks[:2] if qtype == "revision_history" else blocks[:1]
        parts, citations = [], []
        for n, (ident, body) in enumerate(picked, start=1):
            quote = _quote(body)
            if ko:
                parts.append("수집한 문서에 따르면 “" + quote + "”입니다 [" + str(n) + "].")
            else:
                parts.append("The collected text says: “" + quote + "” [" + str(n) + "].")
            citations.append({"n": n, "clause_ver_id": ident, "quote": quote})
        return {
            "answer": " ".join(parts),
            "citations": citations,
            "cannot_answer": False,
            "cannot_answer_reason": None,
        }

    def converse(
        self,
        node: str,
        messages: list[dict[str, Any]],
        *,
        system: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        response_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        self.calls.append(node)
        first = json.loads(messages[0]["content"][0]["text"])
        plan = first.get("plan") or {}
        results = [
            (b["toolResult"], b)
            for m in messages
            for b in m.get("content") or []
            if isinstance(b, dict) and "toolResult" in b
        ]
        names = [
            b["toolUse"]["name"]
            for m in messages
            for b in m.get("content") or []
            if isinstance(b, dict) and "toolUse" in b
        ]
        found: list[dict[str, Any]] = []
        chain: list[dict[str, Any]] = []
        for result, _ in results:
            for content in result.get("content") or []:
                for _, body in _blocks(content.get("text", "")):
                    env = json.loads(body)
                    res = env.get("result") or {}
                    found.extend(res.get("items") or [])
                    found.extend(res.get("steps") or [])
                    chain.extend(res.get("steps") or [])
        if not names:
            query = str((plan.get("queries") or {}).get("ko") or "")
            args: dict[str, Any] = {"query": query, "lang": answer_lang(query)}
            agencies = (plan.get("filters") or {}).get("agency")
            if agencies:
                args["filter"] = {"agency": agencies}
            return self._tool_use("search_clauses", args, len(messages))
        qtype = plan.get("question_type")
        if qtype in ("revision_history", "impact") and "revision_chain" not in names and found:
            return self._tool_use(
                "revision_chain", {"clause_key": found[0]["clause_key"]}, len(messages)
            )
        steps = sorted(chain, key=lambda st: str(st["version_id"]))
        if qtype == "impact" and "compare_versions" not in names and len(steps) >= 2:
            args = {  # oldest and newest version the chain returned (values from the tool)
                "clause_key": found[0]["clause_key"],
                "from_ver": steps[0]["version_id"],
                "to_ver": steps[-1]["version_id"],
            }
            return self._tool_use("compare_versions", args, len(messages))
        used = list(dict.fromkeys(i["clause_ver_id"] for i in found))
        text = json.dumps({"used": used, "notes": "fake router"})
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "stopReason": "end_turn",
            "usage": _usage(text),
        }

    @staticmethod
    def _tool_use(name: str, args: dict[str, Any], n: int) -> dict[str, Any]:
        block = {"toolUse": {"toolUseId": "fake-" + str(n), "name": name, "input": args}}
        return {
            "output": {"message": {"role": "assistant", "content": [block]}},
            "stopReason": "tool_use",
            "usage": {"inputTokens": 100, "outputTokens": 20},
        }

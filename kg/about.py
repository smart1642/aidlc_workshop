"""ABOUT proposal and verification (08-graph.md 9 steps 3~4 · 7, KG-11, Q10 U3, D-077 · D-081).

- Models: nodes `kg_propose` (proposal) and `kg_verify` (verification, a different model) of
  config/models.yaml / SSM `/rqa/models/{node}` through the `LLM` port. No model ID here.
- Prompts: kg/prompts/about_{propose,verify}.md under versions.lock (read as package data, so it
  works from the Glue zip); a file changed without a new version is refused.
  `prompt_version` = "about_propose@N+about_verify@M" is stored with every judgement.
- Proposal: one call per clause text with the whole closed topic list; at most
  `kg.about_max_topics` picks; a topic outside the list or a quote not in the text is dropped.
- Verification: one call with the text and the kept links only -> CORRECT / WRONG / UNSURE per
  link; a link the answer leaves out counts as UNSURE, a failed call records nothing.
- Work plan (D-081): a text never judged is proposed; a judged text is not asked again, except
  that its UNSURE / WRONG pairs judged under another prompt_version are verified again.
- Retryable LLM errors are tried once more; the run stops calling at `kg.about_max_calls`.
Judgement rows: subject `{clause_key}#{text_sha}`, object `Topic:{slug}`, kind `ABOUT`.
Python 3.9 syntax.
"""

from __future__ import annotations

import hashlib
import json
import pkgutil
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from kg import ids as kid
from kg import tbox as T
from rqa_common.errors import ConfigError, RqaError
from rqa_common.ports import LLM

PROPOSE_NODE = "kg_propose"
VERIFY_NODE = "kg_verify"
PROMPTS = ("about_propose", "about_verify")
KIND = kid.ABOUT
UNSURE, WRONG, CORRECT = "UNSURE", "WRONG", "CORRECT"


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str


def load_prompt(name: str) -> Prompt:
    if name not in PROMPTS:
        raise ConfigError("unknown kg prompt: " + repr(name))
    try:
        lock = json.loads(pkgutil.get_data("kg", "prompts/versions.lock") or b"{}")
        data = pkgutil.get_data("kg", "prompts/" + name + ".md") or b""
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read kg/prompts: " + str(e)) from e
    entry = lock.get(name + ".md") or {}
    if "sha256:" + hashlib.sha256(data).hexdigest() != entry.get("sha256"):
        raise ConfigError(name + ".md changed without a new version", hint="versions.lock")
    version = str(entry.get("version") or "")
    if not version.startswith(name + "@") or not version[len(name) + 1 :].isdigit():
        raise ConfigError(name + ".md: version must be " + name + "@<integer>")
    lines = data.decode("utf-8").splitlines()
    if lines and lines[0].startswith("<!--"):
        lines = lines[1:]
    return Prompt(name, version, "\n".join(lines).strip() + "\n")


def prompt_version() -> str:
    return "+".join(load_prompt(n).version for n in PROMPTS)


def subject(clause_key: str, text_sha: str) -> str:
    return clause_key + "#" + text_sha


def tagged(tag: str, text: str, max_chars: int) -> str:
    body = text[:max_chars].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "<" + tag + ">" + body + "</" + tag + ">"


def _norm(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text or "").split())


def propose_schema(topic_ids: Sequence[str], max_topics: int) -> dict[str, Any]:
    return {
        "type": "object",
        "required": ["clause_ver_id", "topics"],
        "additionalProperties": False,
        "properties": {
            "clause_ver_id": {"type": "string"},
            "topics": {
                "type": "array",
                "maxItems": max_topics,
                "items": {
                    "type": "object",
                    "required": ["id", "quote"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "enum": list(topic_ids)},
                        "quote": {"type": "string"},
                    },
                },
            },
        },
    }


def verify_schema(topic_ids: Sequence[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "required": ["verdicts"],
        "additionalProperties": False,
        "properties": {
            "verdicts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "verdict"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "enum": list(topic_ids)},
                        "verdict": {"type": "string", "enum": list(kid.VERDICT_VALUES)},
                    },
                },
            }
        },
    }


@dataclass(frozen=True)
class Text:
    """One clause text to judge (the newest clause_ver_id that carries it)."""

    clause_key: str
    clause_ver_id: str
    text_sha: str
    text: str

    @property
    def subject(self) -> str:
        return subject(self.clause_key, self.text_sha)


@dataclass
class Work:
    propose: list[Text] = field(default_factory=list)
    reverify: dict[str, list[str]] = field(default_factory=dict)  # subject -> topic slugs
    skipped: int = 0


def plan_work(texts: Sequence[Text], judged: Sequence[Mapping[str, Any]], version: str) -> Work:
    """`judged` = kg.judgement rows (subject, object, verdict, prompt_version) of these texts."""
    by_subject: dict[str, list[Mapping[str, Any]]] = {}
    for r in judged:
        if r.get("kind", KIND) == KIND:
            by_subject.setdefault(str(r["subject"]), []).append(r)
    out = Work()
    for t in texts:
        rows = by_subject.get(t.subject)
        if not rows:
            out.propose.append(t)
            continue
        again = [
            str(r["object"]).split(":", 1)[1]
            for r in rows
            if r["verdict"] in (UNSURE, WRONG) and r.get("prompt_version") != version
        ]
        if again:
            out.reverify[t.subject] = sorted(again)
        else:
            out.skipped += 1
    return out


@dataclass(frozen=True)
class Verdict:
    subject: str
    topic: str  # slug
    verdict: str
    quote: Optional[str]
    clause_ver_id: str


class AboutJudge:
    """Proposal + verification with a call budget shared by the whole run."""

    def __init__(
        self, llm: LLM, t: T.TBox, max_topics: int, max_calls: int, text_max_chars: int
    ) -> None:
        self.llm = llm
        self.topics = {str(x["id"]): x for x in t.topics}
        self.max_topics = max_topics
        self.max_calls = max_calls
        self.text_max_chars = text_max_chars
        self.calls = 0
        self.errors: list[str] = []
        self.dropped: list[str] = []  # proposals outside the list or with a quote not in the text

    @property
    def exhausted(self) -> bool:
        return self.calls >= self.max_calls

    def _card(self, slug: str) -> dict[str, Any]:
        x = self.topics[slug]
        card = {"id": slug, "label": x["prefLabel"].get("ko") or x["prefLabel"].get("en")}
        if x.get("scopeNote"):
            card["scope"] = x["scopeNote"]
        return card

    def _ask(self, node: str, prompt: Prompt, body: Mapping[str, Any], schema: Any) -> Any:
        message = [{"role": "user", "content": [{"text": json.dumps(body, ensure_ascii=False)}]}]
        for attempt in range(2):
            if self.exhausted:
                return None
            self.calls += 1
            try:
                return self.llm.structured(node, message, schema, system=prompt.text)
            except RqaError as e:
                self.errors.append(e.code.value)
                if not e.retryable or attempt:
                    return None
        return None  # pragma: no cover - the loop always returns

    def propose(self, t: Text) -> list[tuple[str, str]]:
        """[(slug, quote)] kept from one proposal call (empty on failure)."""
        body = {
            "clause_ver_id": t.clause_ver_id,
            "clause": tagged("clause", t.text, self.text_max_chars),
            "topics": [self._card(s) for s in self.topics],
            "max_topics": self.max_topics,
        }
        got = self._ask(
            PROPOSE_NODE,
            load_prompt("about_propose"),
            body,
            propose_schema(list(self.topics), self.max_topics),
        )
        if not isinstance(got, Mapping) or not isinstance(got.get("topics"), list):
            return []
        out: list[tuple[str, str]] = []
        for item in got["topics"]:
            slug = item.get("id") if isinstance(item, Mapping) else None
            quote = item.get("quote") if isinstance(item, Mapping) else None
            if slug not in self.topics or not isinstance(quote, str) or not quote.strip():
                self.dropped.append(t.clause_ver_id + " " + str(slug) + ": not in the list")
                continue
            if _norm(quote) not in _norm(t.text):
                self.dropped.append(t.clause_ver_id + " " + str(slug) + ": quote_not_found")
                continue
            if all(slug != s for s, _ in out) and len(out) < self.max_topics:
                out.append((str(slug), quote.strip()))
        return out

    def verify(self, t: Text, links: Sequence[tuple[str, Optional[str]]]) -> dict[str, str]:
        """{slug: verdict} for the links; a link the answer leaves out is UNSURE. A failed call
        gives {} (nothing is recorded, the text is asked again next run)."""
        if not links:
            return {}
        cards = []
        for slug, quote in links:
            card = self._card(slug)
            card["quote"] = quote or ""
            cards.append(card)
        body = {"clause": tagged("clause", t.text, self.text_max_chars), "links": cards}
        slugs = [s for s, _ in links]
        got = self._ask(VERIFY_NODE, load_prompt("about_verify"), body, verify_schema(slugs))
        if not isinstance(got, Mapping) or got.get("_stop_reason") in ("refusal", "max_tokens"):
            return {}
        out = dict.fromkeys(slugs, UNSURE)
        items = got.get("verdicts")
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, Mapping):
                continue
            sid, verdict = item.get("id"), item.get("verdict")
            if sid in out and verdict in kid.VERDICT_VALUES:
                out[str(sid)] = str(verdict)
        return out

    def run(self, work: Work, texts: Mapping[str, Text]) -> list[Verdict]:
        """Every verdict of the work; texts left when the budget runs out are not judged."""
        out: list[Verdict] = []
        for t in work.propose:
            if self.exhausted:
                break
            links = self.propose(t)
            if self.exhausted and links:
                break
            for slug, verdict in self.verify(t, links).items():
                quote = dict(links).get(slug)
                out.append(Verdict(t.subject, slug, verdict, quote, t.clause_ver_id))
        for subj, slugs in sorted(work.reverify.items()):
            if self.exhausted:
                break
            t = texts[subj]
            verdicts = self.verify(t, [(s, None) for s in slugs if s in self.topics])
            for slug, verdict in verdicts.items():
                out.append(Verdict(subj, slug, verdict, None, t.clause_ver_id))
        return out

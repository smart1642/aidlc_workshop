"""The model part of Map B: the ambiguous pair choice and the change class (07-parse-ingest-kb.md
16, D-127).

- Model: node `compare` of config/models.yaml / SSM `/rqa/models/compare` (through the `LLM`
  port, rqa_common.adapters.bedrock). No model ID here, no sampling parameters.
- Prompts: ingest/compare/prompts/{pair,classify}.md under versions.lock (`pair@N`,
  `classify@N`); a file changed without a new version is refused. The version is stored in
  `meta.clause_change.prompt_version`.
- Input: clause texts inside `<old_clause>` / `<new_clause>` tags as data only (`<` `>` escaped),
  cut at `compare.text_max_chars`; output through `LLM.structured(schema)` (a tool-less call:
  the model has no tools to call).
- A result outside the schema, a refusal or a cut answer is asked once more; then the caller
  gets None (the row is stored with `change_class = NULL` and a `change_low_conf` review).
  A retryable LLM error (THROTTLED, UNAVAILABLE) is also tried once more; other errors give None.
- Quotes are checked against the texts (NFKC, whitespace removed): a quote that is not in its
  text is dropped and reported (`quote_not_found`).
"""

from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from glue import textsim
from rqa_common.errors import ConfigError, RqaError
from rqa_common.ports import LLM

NODE = "compare"
PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
PROMPTS = ("classify", "pair")
NONE_CHOICE = "none"
CLASSIFY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["change_class", "summary", "evidence_from", "evidence_to", "confidence"],
    "additionalProperties": False,
    "properties": {
        "change_class": {"type": "string", "enum": ["substantive", "editorial"]},
        "summary": {"type": "string"},
        "evidence_from": {"type": "string"},
        "evidence_to": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
}
PAIR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["choice", "confidence"],
    "additionalProperties": False,
    "properties": {
        "choice": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
}


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str


@functools.lru_cache(maxsize=4)
def load_prompt(name: str) -> Prompt:
    if name not in PROMPTS:
        raise ConfigError("unknown compare prompt: " + repr(name))
    path = PROMPT_DIR / (name + ".md")
    try:
        lock = json.loads((PROMPT_DIR / "versions.lock").read_text(encoding="utf-8"))
        data = path.read_bytes()
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read ingest/compare/prompts: " + str(e)) from e
    entry = lock.get(path.name) or {}
    if "sha256:" + hashlib.sha256(data).hexdigest() != entry.get("sha256"):
        raise ConfigError(path.name + " changed without a new version", hint="versions.lock")
    version = str(entry.get("version") or "")
    if not version.startswith(name + "@") or not version[len(name) + 1 :].isdigit():
        raise ConfigError(path.name + ": version must be " + name + "@<integer>")
    lines = data.decode("utf-8").splitlines()
    if lines and lines[0].startswith("<!--"):
        lines = lines[1:]
    return Prompt(name=name, version=version, text="\n".join(lines).strip() + "\n")


def tagged(tag: str, text: str, max_chars: int) -> str:
    """`<tag>text</tag>` with `<` and `>` of the text escaped (the text cannot close the tag)."""
    body = text[:max_chars].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "<" + tag + ">" + body + "</" + tag + ">"


def _clean(result: Any) -> dict[str, Any] | None:
    if not isinstance(result, Mapping) or result.get("_stop_reason") in (
        "refusal",
        "max_tokens",
        "no_output",
    ):
        return None
    return {k: v for k, v in result.items() if not str(k).startswith("_")}


def _confidence(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        return None
    return round(float(value), 4)


def parse_classification(result: Any, max_summary: int) -> dict[str, Any] | None:
    out = _clean(result)
    if out is None or set(out) != set(CLASSIFY_SCHEMA["properties"]):
        return None
    if out["change_class"] not in ("substantive", "editorial"):
        return None
    if not all(isinstance(out[k], str) for k in ("summary", "evidence_from", "evidence_to")):
        return None
    confidence = _confidence(out["confidence"])
    if confidence is None:
        return None
    summary = " ".join(out["summary"].split())
    if len(summary) > max_summary:
        summary = summary[: max_summary - 1] + "…"
    return {
        "change_class": out["change_class"],
        "summary": summary or None,
        "evidence_from": out["evidence_from"].strip() or None,
        "evidence_to": out["evidence_to"].strip() or None,
        "confidence": confidence,
    }


def parse_choice(result: Any, ids: Sequence[str]) -> tuple[str, float] | None:
    out = _clean(result)
    if out is None or set(out) != set(PAIR_SCHEMA["properties"]):
        return None
    choice, confidence = out["choice"], _confidence(out["confidence"])
    if confidence is None or not isinstance(choice, str):
        return None
    if choice != NONE_CHOICE and choice not in ids:
        return None
    return choice, confidence


def quote_in(quote: str | None, text: str) -> bool:
    return quote is None or textsim.normalize(quote) in textsim.normalize(text)


class Classifier:
    """Counts the model calls of one document against `compare.max_llm_calls`."""

    def __init__(self, llm: LLM, max_calls: int, text_max_chars: int, summary_max_chars: int):
        self.llm = llm
        self.max_calls = max_calls
        self.text_max_chars = text_max_chars
        self.summary_max_chars = summary_max_chars
        self.calls = 0
        self.errors: list[str] = []

    @property
    def exhausted(self) -> bool:
        return self.calls >= self.max_calls

    def _ask(self, prompt: Prompt, body: dict[str, Any], schema: dict[str, Any]) -> Any:
        """One structured call, a second one after a retryable error; None when it fails."""
        message = [{"role": "user", "content": [{"text": json.dumps(body, ensure_ascii=False)}]}]
        for attempt in range(2):
            if self.exhausted:
                return None
            self.calls += 1
            try:
                return self.llm.structured(NODE, message, schema, system=prompt.text)
            except RqaError as e:
                self.errors.append(e.code.value)
                if not e.retryable or attempt:
                    return None
        return None  # pragma: no cover - the loop always returns

    def classify(self, change_type: str, old: str | None, new: str | None) -> dict[str, Any] | None:
        prompt = load_prompt("classify")
        body = {
            "change_type": change_type,
            "old_clause": tagged("old_clause", old, self.text_max_chars) if old else "",
            "new_clause": tagged("new_clause", new, self.text_max_chars) if new else "",
        }
        for _ in range(2):
            got = parse_classification(
                self._ask(prompt, body, CLASSIFY_SCHEMA), self.summary_max_chars
            )
            if got is not None:
                got["prompt_version"] = prompt.version
                return got
            if self.exhausted:
                break
        return None

    def choose(self, new: str, candidates: Sequence[tuple[str, str]]) -> tuple[str, float] | None:
        """(old key or `none`, confidence) for an ambiguous new clause; None when it fails."""
        prompt = load_prompt("pair")
        ids = ["c" + str(i + 1) for i in range(len(candidates))]
        body = {
            "new_clause": tagged("new_clause", new, self.text_max_chars),
            "candidates": [
                {"id": cid, "text": tagged("old_clause", text, self.text_max_chars)}
                for cid, (_, text) in zip(ids, candidates, strict=True)
            ],
        }
        for _ in range(2):
            got = parse_choice(self._ask(prompt, body, PAIR_SCHEMA), ids)
            if got is not None:
                choice, confidence = got
                if choice == NONE_CHOICE:
                    return NONE_CHOICE, confidence
                return candidates[ids.index(choice)][0], confidence
            if self.exhausted:
                break
        return None

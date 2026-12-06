"""LLM grading: correctness and groundedness, 0~2 each (12-eval.md 5, D-069 · D-096).

- The model is the `grader` node of `config/models.yaml` / SSM `/rqa/models/grader` (read by the
  `LLM` adapter through `rqa_common.models`); no model ID here, no `temperature` sent.
- The prompt is `eval/prompts/grader.md` under `eval/prompts/versions.lock` (`grader@N`): a file
  changed without a new version is refused. The version goes to `app.eval_run.prompt_ver`.
- The answer comes back through `LLM.structured(schema)`. A broken result (not the schema, a
  value out of range, a refusal, a cut at max_tokens or an LLM error) is asked once more; still
  broken -> the item is left out of both means and counted in `judge_errors`.
- `no_answer` items and answers with `cannot_answer = true` never reach the model (code scores
  them, 6.1). Errors over `eval.judge_error_max` of the graded items fail the run.
"""

from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rqa_common.errors import ConfigError, RqaError
from rqa_common.ports import LLM

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
NODE = "grader"
CITED_MAX_CHARS = 4000
RATIONALE_MAX = 200
SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["correctness", "groundedness", "unsupported_claims", "rationale"],
    "additionalProperties": False,
    "properties": {
        "correctness": {"type": "integer", "enum": [0, 1, 2]},
        "groundedness": {"type": "integer", "enum": [0, 1, 2]},
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "rationale": {"type": "string", "maxLength": RATIONALE_MAX},
    },
}


@dataclass(frozen=True)
class Prompt:
    version: str
    text: str


@functools.lru_cache(maxsize=2)
def load_prompt(name: str = "grader") -> Prompt:
    path = PROMPT_DIR / (name + ".md")
    try:
        lock = json.loads((PROMPT_DIR / "versions.lock").read_text(encoding="utf-8"))
        data = path.read_bytes()
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read eval/prompts: " + str(e)) from e
    entry = lock.get(path.name) or {}
    if "sha256:" + hashlib.sha256(data).hexdigest() != entry.get("sha256"):
        raise ConfigError(path.name + " changed without a new version", hint="versions.lock")
    version = str(entry.get("version") or "")
    if not version.startswith(name + "@") or not version[len(name) + 1 :].isdigit():
        raise ConfigError(path.name + ": version must be " + name + "@<integer>")
    lines = data.decode("utf-8").splitlines()
    if lines and lines[0].startswith("<!--"):
        lines = lines[1:]
    return Prompt(version=version, text="\n".join(lines).strip() + "\n")


def parse_grade(result: Any) -> dict[str, Any] | None:
    """The structured result -> {correctness, groundedness, unsupported_claims, rationale}, or None
    when it is not inside the schema (wrong type, value between the scores, extra key ...)."""
    if not isinstance(result, Mapping):
        return None
    if result.get("_stop_reason") in ("refusal", "max_tokens"):
        return None
    out = {k: v for k, v in result.items() if not str(k).startswith("_")}
    if set(out) != set(SCHEMA["properties"]):
        return None
    for key in ("correctness", "groundedness"):
        value = out[key]
        if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1, 2):
            return None
    claims = out["unsupported_claims"]
    if not isinstance(claims, list) or not all(isinstance(c, str) for c in claims):
        return None
    rationale = out["rationale"]
    if not isinstance(rationale, str) or len(rationale) > RATIONALE_MAX:
        return None
    return out


@dataclass(frozen=True)
class Grade:
    scores: dict[str, Any] | None  # None = judge error after the retry
    attempts: int
    error: str | None = None


def grader_input(
    item: Mapping[str, Any], actual: Mapping[str, Any], cited_texts: Sequence[str], lang: str
) -> dict[str, Any]:
    question = item.get("q_en") if lang == "en" else item.get("q_ko")
    return {
        "question": question,
        "reference_answer": item.get("reference_answer") or "",
        "gold_quotes": [g.get("quote") for g in item.get("gold") or []],
        "answer": actual.get("answer") or "",
        "cited_texts": [t[:CITED_MAX_CHARS] for t in cited_texts],
    }


class Judge:
    def __init__(self, llm: LLM, *, max_tokens: int = 2000, prompt: Prompt | None = None) -> None:
        self.llm = llm
        self.max_tokens = max_tokens
        self.prompt = prompt or load_prompt()
        self.calls = 0

    def grade(
        self,
        item: Mapping[str, Any],
        actual: Mapping[str, Any],
        cited_texts: Sequence[str],
        lang: str = "ko",
    ) -> Grade:
        body = grader_input(item, actual, cited_texts, lang)
        messages = [{"role": "user", "content": [{"text": json.dumps(body, ensure_ascii=False)}]}]
        error = None
        for attempt in (1, 2):
            self.calls += 1
            try:
                result = self.llm.structured(
                    NODE, messages, SCHEMA, system=self.prompt.text, max_tokens=self.max_tokens
                )
            except RqaError as e:
                error = e.code.value
                continue
            scores = parse_grade(result)
            if scores is not None:
                return Grade(scores=scores, attempts=attempt)
            error = "schema"
        return Grade(scores=None, attempts=2, error=error)


def needs_model(item: Mapping[str, Any], actual: Mapping[str, Any]) -> bool:
    """Only answered, answerable items go to the model (6.1: the rest is scored by code)."""
    if item.get("type") == "no_answer":
        return False
    return not actual.get("cannot_answer") and not actual.get("error")


def error_rate_ok(errors: int, graded: int, limit: float) -> bool:
    return graded == 0 or errors / graded <= limit


class RuleGrader:
    """Fake `LLM` for `--fake` runs and tests: no model call. correctness 2 when a gold quote is
    in the answer (1 otherwise), groundedness 2 when every gold quote found is also in a cited
    text, 1 when some text is cited, 0 when none."""

    def __init__(self) -> None:
        self.calls = 0

    def converse(self, node: str, messages: list[dict[str, Any]], **kw: Any) -> dict[str, Any]:
        raise ConfigError("RuleGrader only answers structured calls")

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: str | None = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        from agent.sanitize import norm

        self.calls += 1
        body = json.loads(messages[-1]["content"][0]["text"])
        answer = norm(str(body.get("answer") or ""))
        quotes = [norm(str(q)) for q in body.get("gold_quotes") or [] if q]
        cited = [norm(str(t)) for t in body.get("cited_texts") or []]
        found = [q for q in quotes if q in answer]
        correctness = 2 if found else 1
        if not cited:
            groundedness = 0
        elif found and all(any(q in t for t in cited) for q in found):
            groundedness = 2
        else:
            groundedness = 1
        return {
            "correctness": correctness,
            "groundedness": groundedness,
            "unsupported_claims": [],
            "rationale": "rule-based fake grader",
            "_stop_reason": "tool_use",
        }

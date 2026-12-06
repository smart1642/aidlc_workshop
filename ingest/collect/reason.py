"""Reason summary of a new version (06-collect-dates.md 14.5, Q01 · CL-17).

Pure, no AWS: the `rqa-collect-reason` Lambda (handlers/reason.py) reads the stored body and calls
`material()` then `summarize()` with an `LLM` port (Bedrock in AWS, a fake in tests).

1. material: the agency's own revision reason, cut from the body text at the first reason
   heading (statutory reason for enactment or amendment, document history, revision memo), at
   most `reason.material_max_chars` code points, whitespace runs folded to one space. No heading
   -> no material -> nothing is asked and the columns stay empty.
2. generate (node `reason`, prompt `reason@n`): JSON `{summary, quote}`. The quote must be in the
   material character for character and at least `reason.quote_min_chars` long; the summary must
   be non-empty, at most `reason.summary_max_chars`, and every digit run in it must appear in the
   material (no made-up dates or numbers). A failed answer is asked once more, then dropped.
3. verify (node `reason`, prompt `reason_verify@n`, a separate call with the quote and the summary
   only): CORRECT keeps both; WRONG drops both; UNSURE keeps both and adds the check code
   `unsure`. An answer outside the three values counts as UNSURE.

Dates are never produced here (the date module decides them, 10).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from rqa_common.enums import CheckNeeded
from rqa_common.ports import LLM

NODE = "reason"
CORRECT, WRONG, UNSURE = "CORRECT", "WRONG", "UNSURE"
VERDICTS = (CORRECT, WRONG, UNSURE)

# outcome values (run summary and logs; not a contract enum)
NO_MATERIAL = "no_material"
QUOTE_FAILED = "quote_failed"
DROPPED_WRONG = "wrong"
KEPT = "kept"

GENERATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"summary": {"type": "string"}, "quote": {"type": "string"}},
    "required": ["summary", "quote"],
    "additionalProperties": False,
}
VERIFY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": list(VERDICTS)}},
    "required": ["verdict"],
    "additionalProperties": False,
}

# Headings the agencies put before their own revision reason (06 14.5 "재료").
REASON_HEADINGS: tuple[str, ...] = (
    r"(?:제\s*정?\s*[·ㆍ.]?\s*개정|제정|개정)\s*이유",
    r"개정\s*사유",
    r"reasons?\s+for\s+(?:the\s+)?(?:revision|change|amendment)s?",
    r"summary\s+of\s+(?:the\s+)?(?:changes|revisions?)",
    r"(?:document|revision|change)\s+history",
    r"history\s+of\s+changes",
)
_HEADING_RE = re.compile("|".join("(?:" + h + ")" for h in REASON_HEADINGS), re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_DIGITS_RE = re.compile(r"\d+")


@dataclass(frozen=True)
class Limits:
    quote_min_chars: int = 8
    summary_max_chars: int = 300
    material_max_chars: int = 4000

    @classmethod
    def from_thresholds(cls, t: Any) -> Limits:
        return cls(
            quote_min_chars=t.get_int("reason.quote_min_chars"),
            summary_max_chars=t.get_int("reason.summary_max_chars"),
            material_max_chars=t.get_int("reason.material_max_chars"),
        )


@dataclass
class Outcome:
    """What the reason step decided for one version."""

    status: str  # no_material · quote_failed · wrong · kept
    summary: str = ""
    quote: str = ""
    verdict: str = ""  # CORRECT · UNSURE (kept), WRONG (dropped), "" (not verified)
    attempts: int = 0  # generate calls made (0, 1 or 2)
    quote_ok_first: bool = False  # the first answer passed the quote check
    calls: int = 0  # model calls (generate + verify)
    problems: list[str] = field(default_factory=list)

    @property
    def check_codes(self) -> list[str]:
        return [CheckNeeded.UNSURE.value] if self.verdict == UNSURE else []

    @property
    def quote_ok(self) -> bool:
        """A quote passed the check within the allowed attempts."""
        return self.status in (KEPT, DROPPED_WRONG)

    def result_fields(self) -> dict[str, Any]:
        """Fields the reason step adds to the download result (finalize counts them)."""
        return {
            "reason_outcome": self.status,
            "reason_verdict": self.verdict or None,
            "reason_quote_ok_first": self.quote_ok_first,
            "reason_calls": self.calls,
        }


def material(text: str, max_chars: int) -> str:
    """The agency's revision reason: from the first reason heading, at most max_chars."""
    m = _HEADING_RE.search(text or "")
    if m is None:
        return ""
    folded = _WS_RE.sub(" ", text[m.start() :]).strip()
    return folded[:max_chars].strip()


def quote_ok(quote: str, source: str, min_chars: int) -> bool:
    """Exactly in the material and at least min_chars long (06 14.5 "인용 대조")."""
    return len(quote) >= min_chars and quote in source


def numbers_from(summary: str, source: str) -> bool:
    """Every digit run of the summary appears in the material (no made-up date or number)."""
    return all(d in source for d in _DIGITS_RE.findall(summary))


def _answer_problem(summary: str, quote: str, source: str, limits: Limits) -> str | None:
    if not summary:
        return "empty_summary"
    if len(summary) > limits.summary_max_chars:
        return "summary_too_long"
    if not quote_ok(quote, source, limits.quote_min_chars):
        return "quote_not_in_material" if len(quote) >= limits.quote_min_chars else "quote_short"
    if not numbers_from(summary, source):
        return "number_not_in_material"
    return None


def _user(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"role": "user", "content": [{"text": json.dumps(payload, ensure_ascii=False)}]}]


def summarize(
    llm: LLM,
    source: str,
    *,
    prompts: Sequence[str],
    limits: Limits,
    doc_id: str = "",
    title: str = "",
    max_tokens: int = 1000,
) -> Outcome:
    """Generate (at most twice) and verify one summary. `prompts` = (generate, verify) texts."""
    if not source.strip():
        return Outcome(NO_MATERIAL)
    generate_prompt, verify_prompt = prompts
    out = Outcome(QUOTE_FAILED)
    summary = quote = ""
    for attempt in (1, 2):
        answer = llm.structured(
            NODE,
            _user({"doc_id": doc_id, "title": title, "material": source}),
            GENERATE_SCHEMA,
            system=generate_prompt,
            max_tokens=max_tokens,
        )
        out.attempts, out.calls = attempt, out.calls + 1
        summary = str(answer.get("summary") or "").strip()
        quote = str(answer.get("quote") or "").strip()
        problem = _answer_problem(summary, quote, source, limits)
        if problem is None:
            out.quote_ok_first = attempt == 1
            break
        out.problems.append(problem)
    else:
        return out
    answer = llm.structured(
        NODE,
        _user({"quote": quote, "summary": summary}),
        VERIFY_SCHEMA,
        system=verify_prompt,
        max_tokens=max_tokens,
    )
    out.calls += 1
    verdict = str(answer.get("verdict") or "").strip().upper()
    if verdict not in VERDICTS:
        out.problems.append("verdict_unreadable")
        verdict = UNSURE
    out.verdict = verdict
    if verdict == WRONG:
        out.status = DROPPED_WRONG
        return out
    out.status, out.summary, out.quote = KEPT, summary, quote
    return out


def pass_rate(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Quote check pass rate over versions that had material (06 14.5 evidence, reason.*).

    `rows` are download results the reason step returned (`Outcome.result_fields()` merged in);
    rows the step did not touch are ignored."""
    tried = [r for r in rows if r.get("reason_outcome") not in (None, NO_MATERIAL)]
    passed = sum(1 for r in tried if r.get("reason_outcome") in (KEPT, DROPPED_WRONG))
    first = sum(1 for r in tried if r.get("reason_quote_ok_first"))
    verdicts = {v: sum(1 for r in tried if r.get("reason_verdict") == v) for v in VERDICTS}
    return {
        "tried": len(tried),
        "quote_ok": passed,
        "quote_ok_first": first,
        "rate": round(passed / len(tried), 4) if tried else None,
        "verdicts": verdicts,
        "calls": sum(int(r.get("reason_calls") or 0) for r in rows),
    }

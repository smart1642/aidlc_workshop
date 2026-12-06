"""AI assist by the Harness collect agent (06-collect-dates.md 14.4, Q05 · CL-14). Pure, no AWS.

Order (received decision 수집-R11): 1 HTTP -> 2 Playwright -> 3 Harness proposes candidates only
-> 4 the download Lambda checks and downloads them itself -> 5 still failing: ERROR
(`ai_assist_failed`), login / CAPTCHA / access block: BLOCKED (`ai_assist_blocked`).

1. `wants_assist`: after the rule path ended with one of ASSIST_REASONS on a versioned document
   row that the rules could have fetched (not an API, manual or skipped row), and only once.
2. `request_text`: the user message (JSON) for the Harness. The system prompt is the file
   `prompts/harness.md` (`harness@n`), set on the Harness by CDK.
3. `parse_answer`: the state machine puts the `invokeHarness` output at `$.harness` (Converse
   shape: `Output.Message.Content[].Text`, only the last answer). One JSON object is read from the
   text and checked; anything else is an `AnswerError`.

The candidate date is a hint only (logged, never written to a date column: 10 decides dates).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from rqa_common.enums import CollectStatus, FetchRoute

from .core import VERSIONED_KINDS, R

# reason values added by Q05 (06 7.4, D-160)
AI_ASSIST_FAILED = R.AI_ASSIST_FAILED
AI_ASSIST_BLOCKED = R.AI_ASSIST_BLOCKED

# Rule failures the Harness may try to repair: the page or the body link was not found, or the
# browser could not render it. Not: robots, block patterns, http 401/403/429/451 (access refused),
# domain, file checks (quarantine), transport errors, hub matching (14.2: no invented address).
ASSIST_REASONS = frozenset(
    {
        R.LINK_NOT_FOUND,
        R.LINK_RULE_MISSING,
        "http_404",
        "http_410",
        R.BROWSER_ERROR,
        R.BROWSER_WAIT_TIMEOUT,
    }
)
ASSIST_ROUTES = frozenset({FetchRoute.HTTP.value, FetchRoute.BROWSER.value})
ASSIST_STATUSES = frozenset(
    {CollectStatus.NOT_FOUND.value, CollectStatus.BLOCKED.value, CollectStatus.ERROR.value}
)

FOUND, NOT_FOUND, BLOCKED = "found", "not_found", "blocked"
ANSWER_STATUSES = (FOUND, NOT_FOUND, BLOCKED)
HINT_KEYS = ("link_pattern", "main_link", "attach_pattern")
NOTE_MAX_CHARS = 300
DATE_MAX_CHARS = 40
SELECTOR_MAX_CHARS = 200
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class AnswerError(ValueError):
    """The Harness answer is not one usable JSON object (-> ERROR ai_assist_failed)."""


@dataclass(frozen=True)
class Answer:
    status: str
    url: str | None = None
    page_url: str | None = None
    date: str | None = None
    selector: str | None = None
    note: str = ""

    def candidate(self) -> dict[str, Any]:
        """What the result row keeps of the proposal (run summary, logs; not a contract field)."""
        return {
            "status": self.status,
            "url": self.url,
            "page_url": self.page_url,
            "date": self.date,
            "selector": self.selector,
        }


def assist_pass(item: Mapping[str, Any]) -> bool:
    """The second download of an item: the state carries the Harness answer or its failure."""
    return "harness" in item or item.get("harness_error") is not None


def wants_assist(item: Mapping[str, Any], status: str, reason: str) -> bool:
    """A rule failure the Harness may repair (only once per item)."""
    return (
        reason in ASSIST_REASONS
        and status in ASSIST_STATUSES
        and item.get("kind") in VERSIONED_KINDS
        and (item.get("fetch_route") or FetchRoute.HTTP.value) in ASSIST_ROUTES
        and not item.get("api_kind")
        and not item.get("skip")
        and "assist" not in item
        and not assist_pass(item)
    )


def request_text(
    item: Mapping[str, Any], cfg: Mapping[str, Any], formats: Sequence[str], reason: str
) -> str:
    """The user message: the document row as JSON (data, not instructions; harness.md)."""
    match = dict(cfg.get("match") or {})
    fetch = dict(cfg.get("fetch") or {})
    hints = {
        "link_pattern": item.get("link_pattern") or match.get("link_pattern"),
        "main_link": fetch.get("main_link"),
        "attach_pattern": match.get("attach_pattern"),
    }
    payload = {
        "site_code": item.get("site_code"),
        "title": item.get("title") or "",
        "url": item.get("url"),
        "kind": item.get("kind"),
        "formats": list(formats),
        "allowed_domains": list(cfg.get("allowed_domains") or []),
        "failed_reason": reason,
        "hints": {k: hints[k] for k in HINT_KEYS if hints.get(k)},
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def answer_text(output: Any) -> str:
    """Text of the last answer from the `invokeHarness` output (`Output.Message.Content[].Text`)."""
    if not isinstance(output, Mapping):
        raise AnswerError("no Harness output")
    message = (output.get("Output") or {}).get("Message") or {}
    content = message.get("Content") if isinstance(message, Mapping) else None
    if not isinstance(content, list):
        raise AnswerError("Harness output has no Output.Message.Content")
    texts = [str(b["Text"]) for b in content if isinstance(b, Mapping) and b.get("Text")]
    if not texts:
        raise AnswerError("Harness answer has no text")
    return "\n".join(texts)


def _json_object(text: str) -> dict[str, Any]:
    body = _FENCE_RE.sub("", text.strip())
    try:
        value = json.loads(body)
    except ValueError:
        start, end = body.find("{"), body.rfind("}")
        if start < 0 or end <= start:
            raise AnswerError("Harness answer is not JSON") from None
        try:
            value = json.loads(body[start : end + 1])
        except ValueError:
            raise AnswerError("Harness answer is not JSON") from None
    if not isinstance(value, dict):
        raise AnswerError("Harness answer is not a JSON object")
    return value


def _text_or_none(data: Mapping[str, Any], key: str, max_chars: int) -> str | None:
    value = data.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise AnswerError("`" + key + "` must be a string or null")
    value = value.strip()
    if len(value) > max_chars:
        raise AnswerError("`" + key + "` is longer than " + str(max_chars))
    return value or None


def _url_or_none(data: Mapping[str, Any], key: str, max_chars: int) -> str | None:
    value = _text_or_none(data, key, max_chars)
    if value is None:
        return None
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise AnswerError("`" + key + "` is not an http(s) address")
    return value


def parse_answer(output: Any, *, max_chars: int, url_max_chars: int) -> Answer:
    """The checked proposal. `found` needs `url`; other statuses drop the addresses."""
    text = answer_text(output)
    if len(text) > max_chars:
        raise AnswerError("Harness answer is longer than " + str(max_chars))
    data = _json_object(text)
    status = data.get("status")
    if status not in ANSWER_STATUSES:
        raise AnswerError("`status` must be one of " + ", ".join(ANSWER_STATUSES))
    note = data.get("note")
    note_text = note.strip()[:NOTE_MAX_CHARS] if isinstance(note, str) else ""
    if status != FOUND:
        return Answer(status=str(status), note=note_text)
    url = _url_or_none(data, "url", url_max_chars)
    if url is None:
        raise AnswerError("`found` without `url`")
    return Answer(
        status=FOUND,
        url=url,
        page_url=_url_or_none(data, "page_url", url_max_chars),
        date=_text_or_none(data, "date", DATE_MAX_CHARS),
        selector=_text_or_none(data, "selector", SELECTOR_MAX_CHARS),
        note=note_text,
    )

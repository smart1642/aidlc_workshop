"""Pattern approval view (11-web.md 9.1 · 10, WB-14 Q19 part, D-090 · D-172).

The web never writes Git and never turns `approved: true` on by itself. It shows the
`date_rules` drafts of the deployed `config/sources.yaml` and, on a decision, adds one
`app.pattern_decision` row (INSERT only, account `rqa/aurora-app`, migration 0170). An approval
also returns the texts a person puts into a PR: a unified diff of `config/sources.yaml` that turns
that source's `approved: false` into `true` (header carries `RQA_GIT_SHA`), and a PR body.

- `site_code` of the API paths and of the table is the `source` code of a `sources.yaml` entry
  (rules are per source; D-172).
- `rule_hash(rules)`: sha256 of the rules mapping as key-sorted compact JSON, first 16 hex chars.
  A decision names the hash it saw; a different current hash is 400 INVALID `rule_hash`, so a
  decision is never recorded against rules the person did not see.
- `extraction`: over the latest collect run's result rows of the source (the same `result_row`
  values as the CSV), the share with at least one of enacted / effective / revised date filled,
  plus 3 sample rows. No run or no rows -> rate null.
- `approval_patch(text, source, git_sha)`: the diff; 400 INVALID `approved` when the entry has no
  `approved: false` to flip (already approved, or no rules).
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from rqa_common import collect_result
from rqa_common.errors import InvalidError, NotFoundError
from rqa_common.ports import Registry
from rqa_web.services.admin import SOURCES_FILE, load_sources_text, parse_sources
from rqa_web.services.registry import RowFilter, result_rows
from rqa_web.services.reviews import MEMO_MAX, check_pr_url

HASH_CHARS = 16
HASH_RE = re.compile(r"^[0-9a-f]{16}$")
SITE_RE = re.compile(r"^[A-Z][A-Z0-9_-]{1,31}$")
SAMPLES = 3
DATE_COLUMNS = ("enacted_date", "effective_date", "revised_date")
SAMPLE_COLUMNS = ("site_code", "version_name", *DATE_COLUMNS, "date_basis", "date_snippet")
ENTRY_RE = re.compile(r"^(?P<indent>\s*)-\s+\{?\s*source:\s*(?P<name>[^,\s}]+)")
APPROVED_FALSE_RE = re.compile(r"\bapproved:\s*false\b")

INSERT_SQL = (
    "INSERT INTO app.pattern_decision (site_code, rule_hash, decision, memo, pr_url, user_sub)"
    " VALUES (:site_code, :rule_hash, :decision, :memo, :pr_url, :user_sub)"
)


class PatternDecisionBody(BaseModel):
    """`{"rule_hash", "decision": "approve" | "reject" | "memo", "memo"?, "pr_url"?}`."""

    model_config = ConfigDict(extra="ignore")

    rule_hash: str = Field(pattern=HASH_RE.pattern)
    decision: Literal["approve", "reject", "memo"]
    memo: str | None = Field(default=None, max_length=MEMO_MAX)
    pr_url: str | None = None

    @field_validator("pr_url")
    @classmethod
    def _pr_url(cls, value: str | None) -> str | None:
        return check_pr_url(value)

    @field_validator("memo")
    @classmethod
    def _memo(cls, value: str | None) -> str | None:
        text = (value or "").strip()
        return text or None


def rule_hash(rules: Any) -> str:
    text = json.dumps(rules, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:HASH_CHARS]


def _entries(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Sources that carry a `date_rules` mapping, by source code."""
    return {
        str(src.get("source")): src
        for src in cfg["sources"]
        if isinstance(src, dict) and isinstance(src.get("date_rules"), dict)
    }


def extraction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    dated = [r for r in rows if any(r.get(c) for c in DATE_COLUMNS)]
    return {
        "n_rows": len(rows),
        "n_dated": len(dated),
        "rate": round(len(dated) / len(rows), 3) if rows else None,
        "samples": [{c: rows_value(r, c) for c in SAMPLE_COLUMNS} for r in rows[:SAMPLES]],
    }


def rows_value(row: dict[str, Any], column: str) -> str:
    value = row.get(column)
    return "" if value is None else str(value)


def _view(
    source: str, src: dict[str, Any], run: str | None, rows: list[dict[str, Any]]
) -> dict[str, Any]:
    rules = src["date_rules"]
    return {
        "site_code": source,
        "name": src.get("name"),
        "site_code_pattern": src.get("site_code_pattern"),
        "approved": bool(rules.get("approved")),
        "rule_hash": rule_hash(rules),
        "rules": rules,
        "run_id": run,
        "extraction": extraction(rows),
    }


def _source_rows(registry: Registry, run: str | None, source: str) -> list[dict[str, Any]]:
    if not run:
        return []
    return result_rows(registry, run, RowFilter(agency=source))[1]


def date_rules_view(registry: Registry, text: str | None = None) -> dict[str, Any]:
    """`GET /api/admin/sources/date-rules`: every source with rules, drafts first."""
    cfg = parse_sources(text if text is not None else load_sources_text())
    run = collect_result.latest_run_id(registry)
    items = [
        _view(name, src, run, _source_rows(registry, run, name))
        for name, src in _entries(cfg).items()
    ]
    items.sort(key=lambda i: (i["approved"], i["site_code"]))
    return {"schema_version": cfg.get("schema_version"), "run_id": run, "items": items}


def _entry_lines(lines: list[str], source: str) -> tuple[int, int]:
    """[start, end) line range of the `- source: <source>` entry (block or flow style)."""
    start = indent = -1
    for i, line in enumerate(lines):
        match = ENTRY_RE.match(line)
        if start < 0:
            if match and match.group("name").strip("'\"") == source:
                start, indent = i, len(match.group("indent"))
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if len(line) - len(line.lstrip()) <= indent:
            return start, i
    if start < 0:
        raise NotFoundError("no such source in " + SOURCES_FILE, hint="site_code")
    return start, len(lines)


def approval_patch(text: str, source: str, git_sha: str) -> str:
    """Unified diff of `config/sources.yaml`: `approved: false` -> `true` in the source's rules."""
    lines = text.splitlines(keepends=True)
    start, end = _entry_lines(lines, source)
    changed = list(lines)
    rules_indent = -1  # indent of the `date_rules:` key while inside its block
    for i in range(start, end):
        line = lines[i]
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if "date_rules:" in line:
            rest = line.split("date_rules:", 1)[1]
            if APPROVED_FALSE_RE.search(rest):
                changed[i] = line.replace(rest, APPROVED_FALSE_RE.sub("approved: true", rest, 1))
                break
            rules_indent = indent
            continue
        if rules_indent < 0 or not stripped or stripped.startswith("#"):
            continue
        if indent <= rules_indent:
            rules_indent = -1
            continue
        if APPROVED_FALSE_RE.match(stripped):
            changed[i] = APPROVED_FALSE_RE.sub("approved: true", line, 1)
            break
    else:
        raise InvalidError("no approved: false to change for " + source, hint="approved")
    diff = difflib.unified_diff(
        lines, changed, fromfile="a/" + SOURCES_FILE, tofile="b/" + SOURCES_FILE, n=3
    )
    head = (
        "rqa pattern approval: " + source + " date_rules approved: false -> true\n"
        "base RQA_GIT_SHA: " + git_sha + "\n\n"
    )
    return head + "".join(diff)


def pr_body(view: dict[str, Any], git_sha: str, memo: str | None) -> str:
    ext = view["extraction"]
    rate = "없음(최근 수집 행 없음)" if ext["rate"] is None else f"{ext['rate'] * 100:.1f}%"
    out = [
        "## 날짜 규칙 승인: " + view["site_code"],
        "",
        "- 출처: " + view["site_code"] + " (" + str(view.get("name") or "-") + ")",
        "- rule_hash: `" + view["rule_hash"] + "`",
        "- 기준 번들 RQA_GIT_SHA: `" + git_sha + "`",
        "- 최근 수집 실행: " + str(view.get("run_id") or "-"),
        f"- 추출률: {rate} ({ext['n_dated']}/{ext['n_rows']})",
        "",
        "### 표본 행",
        "",
        "| " + " | ".join(SAMPLE_COLUMNS) + " |",
        "|" + " --- |" * len(SAMPLE_COLUMNS),
    ]
    for sample in ext["samples"]:
        cells = [sample[c].replace("|", "\\|").replace("\n", " ") for c in SAMPLE_COLUMNS]
        out.append("| " + " | ".join(cells) + " |")
    if not ext["samples"]:
        out.append("| " + " | ".join("-" for _ in SAMPLE_COLUMNS) + " |")
    out += [
        "",
        "메모: " + (memo or "-"),
        "",
        "웹 패턴 승인 화면이 만든 글이다(11-web.md 9.1). 반영은 이 PR 머지로만 한다(H-30).",
    ]
    return "\n".join(out) + "\n"


def decide_rules(
    sql: Any,
    registry: Registry,
    site_code: str,
    body: PatternDecisionBody,
    sub: str,
    git_sha: str,
    text: str | None = None,
) -> dict[str, Any]:
    """`POST /api/admin/sources/{site_code}/date-rules/decision`: check, INSERT, texts."""
    if not SITE_RE.match(site_code):
        raise NotFoundError("no such source", hint="site_code")
    raw = text if text is not None else load_sources_text()
    entry = _entries(parse_sources(raw)).get(site_code)
    if entry is None:
        raise NotFoundError("no date_rules for this source", hint="site_code")
    current = rule_hash(entry["date_rules"])
    if body.rule_hash != current:
        raise InvalidError("rule_hash is not the current rules", hint="rule_hash")
    patch = approval_patch(raw, site_code, git_sha) if body.decision == "approve" else None
    run = collect_result.latest_run_id(registry)
    view = _view(site_code, entry, run, _source_rows(registry, run, site_code))
    sql.execute(
        INSERT_SQL,
        {
            "site_code": site_code,
            "rule_hash": current,
            "decision": body.decision,
            "memo": body.memo,
            "pr_url": body.pr_url,
            "user_sub": sub,
        },
    )
    return {
        "recorded": True,
        "site_code": site_code,
        "rule_hash": current,
        "decision": body.decision,
        "patch": patch,
        "pr_body": pr_body(view, git_sha, body.memo) if patch is not None else None,
    }

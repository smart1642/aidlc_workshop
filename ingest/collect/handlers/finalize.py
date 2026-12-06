"""`rqa-collect-finalize` (06-collect-dates.md 6.4): manifest, run summary, missing rows.

Input `{targets_key, map_result}`: Q04 (14.1) `map_result` is the Download Distributed Map's
`ResultWriterDetails`; the per-source results are read from S3 (ingest/collect/mapresult.py).
`discovered` (the per-source results inline) is still read when there is no `map_result`.
Rows of a source whose child execution FAILED are `missing_result` (counts.partial) and the
source is named in the summary warnings.

- rows of FAILED sources -> ERROR(discover_failed); rows the state machine caught ->
  ERROR(lambda_error); other input rows without a result -> NOT_FOUND(missing_result) and
  counts.partial = true;
- `dup_of` rows copy the first row's result row (site_code and url replaced);
- manifests/{run_id}.json with NEW/CHANGED versioned items only (schema-checked before writing,
  schema_version = the manifest schema's current version);
- RUN#{run_id}/META, and RUN/LATEST unless the run is COLLECT_FAILED;
- staging/crawl/run_id=…/summary.json and summary.md (the first screen a person reads);
- [2차] Q02: staging/crawl/run_id=…/review.jsonl (collect review lines, `review.item` shape;
  the next load puts them in review.item, Q15) and the summary sections review items · robots
  exceptions · size warnings · hub matching (06 14.2).
- [2차] Q18 (CL-16): one EMF line per source (`ingest/collect/metrics.py`).
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping, Sequence
from typing import Any

from rqa_common import s3keys
from rqa_common.config import bundle_path
from rqa_common.enums import ResultCode
from rqa_common.schemas import MANIFEST_SCHEMA_VERSION

from .. import mapresult, reason
from .. import metrics as collect_metrics
from ..core import VERSIONED_KINDS, R
from ..pipeline import Early, early_result
from ..store import manifest_items, res_sk
from ..targets import AUTO_ROUTES, HUB_ROUTES
from .deps import Deps, as_list, from_env, iso

STATUSES = ("NEW", "CHANGED", "UNCHANGED", "QUARANTINED", "BLOCKED", "NOT_FOUND", "ERROR")
OK_STATUSES = ("NEW", "CHANGED", "UNCHANGED")
FIRST_STRATA = ("MFDS", "ICH")  # hand-put order (4.4, H-27): these strata, then golden, then rest


def summary_key(run_id: str, ext: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "summary." + ext


def review_key(run_id: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "review.jsonl"


def review_lines(results: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Review lines of the download results, each id once (a dup row copies its first row)."""
    seen: set[str] = set()
    out = []
    for r in results:
        for line in as_list(r.get("review")):
            if line.get("id") not in seen:
                seen.add(line.get("id"))
                out.append(line)
    return out


def golden_codes() -> set[str]:
    try:
        text = bundle_path("config/golden_docs.csv").read_text(encoding="utf-8-sig")
    except OSError:
        return set()
    return {r["site_code"] for r in csv.DictReader(io.StringIO(text, newline=""))}


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    data = deps.store.get_json(str(event["targets_key"]))
    run_id, trigger = data["run_id"], data["trigger"]
    lost: list[str] = []  # sources whose Distributed Map child execution FAILED
    if event.get("map_result"):
        details = event["map_result"]
        discovered = mapresult.read(deps.store.objects, details, run_id)
        lost = mapresult.failed_sources(deps.store.objects, details, run_id)
    else:
        discovered = as_list(event.get("discovered"))
    failed = {d.get("source") for d in discovered if d.get("status") == "FAILED"}
    returned = [r for d in discovered for r in as_list(d.get("results"))]
    # the state machine's Catch Pass returns {site_code, status: ERROR, reason: lambda_error}
    # without a registry row: it is written here like a missing row
    lambda_failed = {r.get("site_code") for r in returned if not r.get("kind")}
    results: list[dict[str, Any]] = [r for r in returned if r.get("kind")]
    done = {r["site_code"] for r in results}
    partial = False
    for item in data["items"]:
        if item["site_code"] in done:
            continue
        if item["site_code"] in lambda_failed:
            reason = R.LAMBDA_ERROR
        else:
            reason = R.DISCOVER_FAILED if item["source"] in failed else R.MISSING_RESULT
        status = "NOT_FOUND" if reason == R.MISSING_RESULT else "ERROR"
        partial = partial or reason == R.MISSING_RESULT
        ctx = deps.context(run_id, trigger, item["source"])
        res = early_result(ctx, item, Early(status, reason))
        results.append(
            {**res, "stratum": item.get("stratum"), "fetch_route": item.get("fetch_route")}
        )
    results += _copy_dups(deps, run_id, data["dups"], results, data["rows"])
    counts = {s.lower(): sum(1 for r in results if r["status"] == s) for s in STATUSES}
    counts.update(discovered=len(data["items"]), partial=partial)
    sources = {i["source"] for i in data["items"]}
    ratio = deps.thresholds.get_float("collect.failed_source_ratio")
    result_code = (
        ResultCode.COLLECT_FAILED.value
        if sources and len(failed) / len(sources) >= ratio
        else ResultCode.OK.value
    )
    items = manifest_items([r for r in results if not r.get("dup_of")])  # a document once
    manifest_key = ""
    if items:
        manifest_key = deps.store.write_manifest(
            {
                "schema_version": MANIFEST_SCHEMA_VERSION,
                "run_id": run_id,
                "trigger": trigger,
                **(
                    {"target_account": data["target_account"]} if data.get("target_account") else {}
                ),
                "created_at": iso(deps.now()),
                "items": items,
            }
        )
    summary = build_summary(
        data,
        results,
        counts,
        result_code,
        failed,
        golden_codes(),
        quote_pass_min=deps.thresholds.get_float("reason.quote_pass_min"),
        lost=lost,
    )
    lines = review_lines(results)
    if lines:
        deps.store.objects.put(
            review_key(run_id),
            "".join(
                json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines
            ).encode(),
            content_type="application/x-ndjson",
        )
    deps.store.put_json(summary_key(run_id, "json"), summary)
    deps.store.objects.put(
        summary_key(run_id, "md"),
        summary_md(summary).encode("utf-8"),
        content_type="text/markdown; charset=utf-8",
    )
    deps.store.write_run(
        run_id,
        {
            "counts": counts,
            "result_code": result_code,
            "trigger": trigger,
            "started_at": data.get("started_at", ""),
            "finished_at": iso(deps.now()),
        },
        update_latest=result_code != ResultCode.COLLECT_FAILED.value,
    )
    collect_metrics.emit(data["items"], results, run_id=run_id)  # Q18 CL-16: EMF per source
    return {
        "manifest_key": manifest_key,
        "summary_key": summary_key(run_id, "json"),
        "n_items": len(items),
        "counts": counts,
        "result_code": result_code,
        "ingest_run_id": "ingest-" + run_id.split("-", 1)[1],
    }


def _copy_dups(
    deps: Deps,
    run_id: str,
    dups: Sequence[Mapping[str, str]],
    results: Sequence[Mapping[str, Any]],
    rows: Sequence[Mapping[str, str]],
) -> list[dict[str, Any]]:
    by_site = {r["site_code"]: r for r in results}
    urls = {r["site_code"]: r["url"] for r in rows}
    out = []
    for dup in dups:
        first = by_site.get(dup["dup_of"])
        if first is None:
            continue
        pk = "DOC#" + first["source"] + "#" + first["doc_id"]
        item = deps.store.registry.get(pk, res_sk(run_id, dup["dup_of"]))
        if item is None:
            continue
        item.update(
            SK=res_sk(run_id, dup["site_code"]),
            site_code=dup["site_code"],
            url=urls.get(dup["site_code"], item["url"]),
        )
        deps.store.registry.transact([{"Put": {"Item": item}}])
        out.append(
            {
                **first,
                "site_code": dup["site_code"],
                "url": item["url"],
                "dup_of": dup["dup_of"],
                "status": first["status"],
                "change_type": None,
            }
        )
    return out


def build_summary(
    data: Mapping[str, Any],
    results: Sequence[Mapping[str, Any]],
    counts: Mapping[str, Any],
    result_code: str,
    failed: set[Any],
    golden: set[str],
    *,
    quote_pass_min: float = 0.7,
    lost: Sequence[str] = (),
) -> dict[str, Any]:
    """summary.json (06 6.4; `reason` = the Q01 quote check pass rate, 14.5)."""
    table: dict[str, dict[str, int]] = {}
    reasons: dict[str, int] = {}
    for r in results:
        row = table.setdefault(str(r.get("stratum") or "?"), dict.fromkeys(STATUSES, 0))
        row[r["status"]] += 1
        if r.get("reason"):
            reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    auto = [
        r
        for r in results
        if (r.get("fetch_route") in AUTO_ROUTES or r.get("hub_auto") or r.get("browser_auto"))
        and not r.get("dup_of")
    ]
    auto_ok = sum(1 for r in auto if r["status"] in OK_STATUSES)
    in_raw = sorted(
        {
            str(r.get("stratum"))
            for r in results
            if r["status"] in OK_STATUSES and r.get("kind") in VERSIONED_KINDS
        }
    )
    manual = [r for r in results if r.get("reason") == R.MANUAL_REQUIRED]
    manual.sort(
        key=lambda r: (
            0 if r.get("stratum") in FIRST_STRATA else 1 if r["site_code"] in golden else 2,
            r["site_code"],
        )
    )
    mismatch = [
        {
            "site_code": r["site_code"],
            "fetch_route": r.get("fetch_route"),
            "kind": r.get("kind"),
            "reason": r["reason"],
        }
        for r in results
        if r.get("reason") in (R.LINK_RULE_MISSING, R.LINK_NOT_FOUND)
    ]
    warnings = []
    if data.get("user_agent_contact_missing"):
        warnings.append("user_agent contact is empty (CDK context collector_contact, H-25)")
    if failed:
        warnings.append("discover FAILED for sources: " + ", ".join(sorted(map(str, failed))))
    if lost:
        warnings.append(
            "Download child execution FAILED for sources (rows missing_result): "
            + ", ".join(sorted(lost))
        )
    reason_rate = reason.pass_rate([r for r in results if not r.get("dup_of")])
    if reason_rate["rate"] is not None and reason_rate["rate"] < quote_pass_min:
        warnings.append(
            "reason quote check pass rate "
            + str(reason_rate["rate"])
            + " is below reason.quote_pass_min "
            + str(quote_pass_min)
        )
    firsts = [r for r in results if not r.get("dup_of")]
    dropped = sorted(r["site_code"] for r in firsts if "size_drop" in as_list(r.get("warnings")))
    if dropped:
        warnings.append("file size dropped under size.drop_ratio: " + ", ".join(dropped))
    hub_rows = [r for r in firsts if r.get("fetch_route") in HUB_ROUTES]
    browser_rows = [r for r in firsts if r.get("fetch_route") == "browser"]
    assisted = [r for r in firsts if r.get("ai_assisted")]
    blocked = sorted(r["site_code"] for r in assisted if r.get("reason") == R.AI_ASSIST_BLOCKED)
    if blocked:  # 14.4 step 5: login / CAPTCHA / access block -> ops alert (SNS comes with Q18)
        warnings.append("AI assist stopped at a login, CAPTCHA or block: " + ", ".join(blocked))
    return {
        "run_id": data["run_id"],
        "result_code": result_code,
        "counts": dict(counts),
        "strata": table,
        "reasons": dict(sorted(reasons.items())),
        "automation": {
            "auto_targets": len(auto),
            "auto_ok": auto_ok,
            "rate": round(auto_ok / len(auto), 4) if auto else None,
        },
        "strata_in_raw": in_raw,
        "manual_rows": [
            {
                "site_code": r["site_code"],
                "url": r["url"],
                "reason": r["reason"],
                "golden": r["site_code"] in golden,
                "stratum": r.get("stratum"),
            }
            for r in manual
        ],
        "manual_put": (
            "python ingest/collect/manual_put.py --site-code <site_code> --url <url> "
            "--file <path> --result-run-id " + str(data["run_id"])
        ),
        "input_mismatch": mismatch,
        "reason": reason_rate,
        "review_items": [
            {"kind": x["kind"], "doc_id": x["doc_id"], "reason": x["reason"], "id": x["id"]}
            for x in review_lines(firsts)
        ],
        "robots_override": sorted(r["site_code"] for r in firsts if r.get("robots_override")),
        "size_drop": dropped,
        "host_skipped": sum(1 for r in firsts if r.get("reason") == R.HOST_SKIPPED),
        "hub": {
            "rows": len(hub_rows),
            "auto": sum(1 for r in hub_rows if r.get("hub_auto")),
            "ok": sum(1 for r in hub_rows if r.get("hub_auto") and r["status"] in OK_STATUSES),
            "mapping_missing": sum(1 for r in hub_rows if r.get("reason") == R.HUB_MAPPING_MISSING),
        },
        "browser": {
            "rows": len(browser_rows),
            "auto": sum(1 for r in browser_rows if r.get("browser_auto")),
            "ok": sum(
                1 for r in browser_rows if r.get("browser_auto") and r["status"] in OK_STATUSES
            ),
            "rendered_again": sum(1 for r in firsts if r.get("rendered_again")),
        },
        "harness": {  # 14.4: AI-assisted rows (ai_assisted, collector.stage harness), not manual
            "tried": len(assisted),
            "ok": sum(1 for r in assisted if r["status"] in OK_STATUSES),
            "failed": sum(1 for r in assisted if r.get("reason") == R.AI_ASSIST_FAILED),
            "blocked": len(blocked),
            "rows": [
                {
                    "site_code": r["site_code"],
                    "status": r["status"],
                    "reason": r.get("reason") or "",
                    "rule_reason": (r.get("ai_assist") or {}).get("rule_reason"),
                }
                for r in assisted
            ],
        },
        "warnings": warnings,
    }


def summary_md(s: Mapping[str, Any]) -> str:
    lines = [
        "# 수집 실행 요약 " + str(s["run_id"]),
        "",
        "- result_code: `" + str(s["result_code"]) + "`",
        "- 자동 대상 "
        + str(s["automation"]["auto_targets"])
        + "건 중 성공 "
        + str(s["automation"]["auto_ok"])
        + "건 (수집 자동화율 "
        + str(s["automation"]["rate"])
        + ")",
        "- raw/에 1건 이상 있는 층: " + (", ".join(s["strata_in_raw"]) or "없음"),
        "",
        "## 층 x status",
        "",
        "| 층 | " + " | ".join(STATUSES) + " |",
        "| --- |" + " --- |" * len(STATUSES),
    ]
    for stratum, row in s["strata"].items():
        lines.append("| " + stratum + " | " + " | ".join(str(row[x]) for x in STATUSES) + " |")
    lines += ["", "## reason별 건수", "", "| reason | 건수 |", "| --- | --- |"]
    lines += ["| " + k + " | " + str(v) + " |" for k, v in s["reasons"].items()]
    lines += [
        "",
        "## 손으로 받을 행 (H-27)",
        "",
        "명령 틀: `" + s["manual_put"] + "`",
        "",
        "| site_code | 층 | 골든 | url |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        "| "
        + r["site_code"]
        + " | "
        + str(r["stratum"])
        + " | "
        + ("Y" if r["golden"] else "")
        + " | "
        + r["url"]
        + " |"
        for r in s["manual_rows"]
    ]
    rr = s.get("reason") or {}
    if rr.get("tried"):
        lines += [
            "",
            "## 사유 요약 (Q01)",
            "",
            "- 재료가 있던 판 "
            + str(rr["tried"])
            + "건 중 인용 대조 통과 "
            + str(rr["quote_ok"])
            + "건 (통과율 "
            + str(rr["rate"])
            + ", 첫 답 통과 "
            + str(rr["quote_ok_first"])
            + "건) · 검증 "
            + ", ".join(k + " " + str(v) for k, v in rr["verdicts"].items())
            + " · 모델 호출 "
            + str(rr["calls"])
            + "회",
        ]
    hub = s.get("hub") or {}
    if hub.get("rows"):
        lines += [
            "",
            "## 허브 매칭 (Q02)",
            "",
            "- 허브 행 "
            + str(hub["rows"])
            + "건 중 자동 "
            + str(hub["auto"])
            + "건 · 성공 "
            + str(hub["ok"])
            + "건 · 매칭 실패(hub_mapping_missing) "
            + str(hub["mapping_missing"])
            + "건",
        ]
    browser = s.get("browser") or {}
    if browser.get("rows") or browser.get("rendered_again"):
        lines += [
            "",
            "## 브라우저 수집 (Q03)",
            "",
            "- browser 행 "
            + str(browser["rows"])
            + "건 중 자동 "
            + str(browser["auto"])
            + "건 · 성공 "
            + str(browser["ok"])
            + "건 · 짧은 HTML을 브라우저로 다시 받은 행 "
            + str(browser["rendered_again"])
            + "건",
        ]
    ai = s.get("harness") or {}
    if ai.get("tried"):
        lines += [
            "",
            "## AI 보완 (Q05, Harness — 손으로 넣은 manual과 다름)",
            "",
            "- 규칙 수집이 실패해 Harness에 물은 행 "
            + str(ai["tried"])
            + "건 중 성공 "
            + str(ai["ok"])
            + "건 · 실패(ai_assist_failed) "
            + str(ai["failed"])
            + "건 · 로그인·차단(ai_assist_blocked) "
            + str(ai["blocked"])
            + "건",
            "",
            "| site_code | status | reason | 규칙 실패 사유 |",
            "| --- | --- | --- | --- |",
        ]
        lines += [
            "| "
            + r["site_code"]
            + " | "
            + r["status"]
            + " | "
            + r["reason"]
            + " | "
            + str(r["rule_reason"] or "")
            + " |"
            for r in ai["rows"]
        ]
    if s.get("review_items"):
        lines += ["", "## 검토 항목 (review.jsonl, 다음 적재가 검토함에 싣는다)", ""]
        lines += [
            "- " + x["kind"] + ": " + x["doc_id"] + " (" + x["reason"] + ")"
            for x in s["review_items"]
        ]
    if s.get("robots_override"):
        lines += ["", "## robots 예외 (H-28)", "", "- " + ", ".join(s["robots_override"])]
    if s.get("host_skipped"):
        lines += ["", "- 호스트 연속 실패로 생략한 요청: " + str(s["host_skipped"]) + "건"]
    if s["input_mismatch"]:
        lines += ["", "## 입력 값과 어긋난 응답 (링크 규칙 확인, H-27)", ""]
        lines += ["- " + m["site_code"] + ": " + m["reason"] for m in s["input_mismatch"]]
    if s["warnings"]:
        lines += ["", "## 경고", ""] + ["- " + w for w in s["warnings"]]
    return "\n".join(lines) + "\n"


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

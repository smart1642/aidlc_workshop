"""Put a file downloaded by hand (06-collect-dates.md 12, D-029 · D-102). PEOPLE ONLY.

    python ingest/collect/manual_put.py --site-code PUB-MFDS-001 --url <original URL> \
        --file downloads/a.pdf [--doc-id ID --source SRC] [--result-run-id collect-…] \
        [--run-id collect-…] [--note "…"] [--emit-manifest]

The same `pipeline.ingest_body` as the download Lambda: file checks, hashes, judgement, dates,
raw/ + sidecar (`collector.stage = manual`, `trigger = manual`, `http = null`) and the registry
transaction, so the shapes are the same (acceptance). `--result-run-id` writes the result row
of that collect run (a BLOCKED row becomes NEW in the same CSV); otherwise the row goes under
the batch `--run-id` (default: the day's next free `collect-YYYY-MM-DD[-n]`, claimed with
attribute_not_exists). Each result is kept under staging/crawl/run_id={run_id}/manual/ so that
`--emit-manifest` (last call of a batch) writes one manifest of the batch's NEW/CHANGED rows.
RUN/LATEST is never changed. The caller account must be in allowed_accounts of CDK_CTX.
Agents never run this against AWS (AGENTS.md 7); tests use moto.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import UTC
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # `python ingest/collect/manual_put.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ingest.collect.cli import TARGETS, check_account, inside
from ingest.collect.config import SourcesConfig
from ingest.collect.handlers.deps import Deps, from_env, iso
from ingest.collect.pipeline import Body, Context, Early, early_result, ingest_body
from ingest.collect.store import manifest_items
from ingest.collect.targets import INPUT_COLUMNS, item_for, read_rows
from rqa_common import ids, s3keys
from rqa_common.config import bundle_path
from rqa_common.enums import CollectorStage
from rqa_common.errors import ConfigError, RqaError
from rqa_common.schemas import MANIFEST_SCHEMA_VERSION

MAX_RUN_NO = 99


def manual_prefix(run_id: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "manual/"


def find_item(
    cfg: SourcesConfig, site_code: str, url: str, doc_id: str | None, source: str | None
) -> dict[str, Any]:
    """The document item of a site_code (6.1 join); --doc-id/--source only when not found."""
    rows = {r["site_code"]: r for r in read_rows(bundle_path(TARGETS).read_bytes())}
    row = rows.get(site_code)
    if row is None:
        if not (doc_id and source):
            raise ConfigError(site_code + " is not in the input list: give --doc-id and --source")
        row = dict.fromkeys(INPUT_COLUMNS, "")
        row.update(site_code=site_code, url=url, source=source, kind="regulation", fetch="manual")
        item = item_for(cfg, row)
        item["doc_id"] = ids.check("doc_id", doc_id)
    else:
        item = item_for(cfg, row)
    item.update(url=url, skip=None)
    return item


def claim(deps: Deps, today: str, wanted: str | None) -> str:
    """The batch run_id: the given one (claimed if new) or the day's next free number."""
    meta = {"trigger": "manual", "started_at": iso(deps.now()), "result_code": "OK", "counts": {}}
    if wanted:
        ids.check("run_id", wanted)
        deps.store.claim_run(wanted, meta)  # an existing batch is fine: add to it
        return wanted
    for n in range(1, MAX_RUN_NO + 1):
        run_id = "collect-" + today + ("" if n == 1 else "-" + str(n))
        if deps.store.claim_run(run_id, meta):
            return run_id
    raise ConfigError("no free run_id left for " + today)


def put(
    deps: Deps,
    *,
    site_code: str,
    url: str,
    file: Path,
    doc_id: str | None = None,
    source: str | None = None,
    result_run_id: str | None = None,
    run_id: str | None = None,
    note: str = "",
) -> dict[str, Any]:
    data = inside(file).read_bytes()
    item = find_item(deps.cfg, site_code, url, doc_id, source)
    today = deps.now().astimezone(UTC).strftime("%Y-%m-%d")
    batch = claim(deps, today, run_id)
    res_run = ids.check("run_id", result_run_id) if result_run_id else batch
    ctx = Context(
        run_id=res_run,
        trigger="manual",
        store=deps.store,
        cfg=deps.cfg,
        thresholds=deps.thresholds,
        now=deps.now,
        sleep=deps.sleep,
    )
    body = Body(
        data=data,
        final_url=url,
        http=None,
        file_name=file.name,
        direct=True,
        stage=CollectorStage.MANUAL.value,
    )
    try:
        result = ingest_body(ctx, item, body)
    except Early as e:
        result = early_result(ctx, item, e)
    result.update(batch_run_id=batch, note=note)
    deps.store.put_json(manual_prefix(batch) + site_code + ".json", result)
    return result


def emit_manifest(deps: Deps, run_id: str) -> str:
    """manifests/{run_id}.json from the batch's kept results (NEW/CHANGED versioned only)."""
    results = [
        deps.store.get_json(k) for k in sorted(deps.store.objects.list(manual_prefix(run_id)))
    ]
    items = manifest_items(results)
    if not items:
        return ""
    return deps.store.write_manifest(
        {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "run_id": run_id,
            "trigger": "manual",
            "created_at": iso(deps.now()),
            "items": items,
        }
    )


def _caller() -> str:
    import boto3

    return str(boto3.client("sts").get_caller_identity()["Account"])


def main(
    argv: Sequence[str] | None = None, deps: Deps | None = None, caller: Callable[[], str] = _caller
) -> int:
    ap = argparse.ArgumentParser(description="put a file downloaded by hand (06 12)")
    ap.add_argument("--site-code", required=True)
    ap.add_argument("--url", required=True)
    ap.add_argument("--file", type=Path, required=True)
    ap.add_argument("--doc-id")
    ap.add_argument("--source")
    ap.add_argument("--result-run-id")
    ap.add_argument("--run-id")
    ap.add_argument("--note", default="")
    ap.add_argument("--emit-manifest", action="store_true")
    args = ap.parse_args(argv)
    try:
        check_account(caller)
        deps = deps or from_env()
        result = put(
            deps,
            site_code=args.site_code,
            url=args.url,
            file=args.file,
            doc_id=args.doc_id,
            source=args.source,
            result_run_id=args.result_run_id,
            run_id=args.run_id,
            note=args.note,
        )
        out: dict[str, Any] = {
            k: result.get(k)
            for k in (
                "site_code",
                "doc_id",
                "status",
                "reason",
                "s3_key",
                "version_id_provisional",
                "batch_run_id",
            )
        }
        if args.emit_manifest:
            out["manifest_key"] = emit_manifest(deps, result["batch_run_id"])
    except (RqaError, OSError) as e:
        print("manual_put: " + str(e), file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if result["status"] in ("NEW", "CHANGED", "UNCHANGED") else 1


if __name__ == "__main__":
    sys.exit(main())

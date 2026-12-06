"""KB smoke after a load (07-parse-ingest-kb.md 12.2, D-094). A person runs it (H-32).

    uv run python eval/kb_smoke.py --run-id ingest-2026-12-07-2 [--as-of 20261207] [--tokens]

Six checks against the main KB; any failure exits 1 and the agent step does not start:

1. failed documents: the latest ingestion job of the data source failed 0 documents;
2. self retrieval: an agency-stratified sample (`kb.smoke_sample`, seed = run_id) of current
   final pieces, each searched with its own body (header and head line left out, first 300
   chars) -> its own clause_ver_id ranks first at least `kb.smoke_self_top1_min` times (a first
   hit with the same body text counts);
3. agencies: one query per agency (eval/smoke_queries.yaml) -> at least 1 hit;
4. filter: with the `as_of = today` filter no hit has `valid_to <= today` (or starts later);
5. past as_of: searches at past dates return only pieces whose window holds that date;
6. old versions: pieces of older versions of the documents this run loaded do not come back
   for `as_of = today`.

`--tokens` also measures embedding tokens of the sample (Titan `inputTextTokenCount`) against the
curated estimate; write the ratio to docs/worklog.md (07 11.3).

KB and data source IDs and the data bucket come from RQA_KB_ID / RQA_KB_DATA_SOURCE_ID /
RQA_DATA_BUCKET when set, else SSM `/rqa/infra/*` (03-architecture.md 4.4). Real Retrieve and
ingestion calls happen only when a person runs it; the tests use fakes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

import yaml

from glue.curated_build import KB_PREFIX, estimate_tokens
from rqa_common import ports, s3keys
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError

REPO = Path(__file__).resolve().parents[1]
QUERIES_FILE = REPO / "eval" / "smoke_queries.yaml"
META_SUFFIX = ".metadata.json"
OPEN_END = 99991231
SELF_QUERY_CHARS = 300
NUMBER_OF_RESULTS = 30
OLD_PIECES_MAX = 20
PAST_DATES_MAX = 5
TZ = ZoneInfo("Asia/Seoul")


@dataclass(frozen=True)
class Piece:
    key: str
    clause_ver_id: str
    doc_id: str
    agency: str
    version: str
    valid_from: int
    valid_to: int
    doc_status: str
    body: str

    @property
    def current(self) -> bool:
        return self.doc_status == "final" and self.valid_to == OPEN_END


@dataclass(frozen=True)
class Hit:
    clause_ver_id: str
    text: str
    metadata: Mapping[str, Any]


@dataclass
class Check:
    no: int
    name: str
    ok: bool
    detail: str
    failures: list[str] = field(default_factory=list)


class Kb(Protocol):
    def retrieve(self, text: str, flt: Mapping[str, Any], n: int) -> list[Hit]: ...

    def latest_ingestion(self) -> Mapping[str, Any] | None: ...


Embed = Callable[[str], int]


# --- pieces ---------------------------------------------------------------------------------------


def body_of(text: str) -> str:
    """The piece body: the context header line and a `[머리]` line left out."""
    lines = text.split("\n")
    if lines and lines[0].startswith("["):
        lines = lines[1:]
    if lines and lines[0].startswith("[머리] "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def text_sha(text: str) -> str:
    return hashlib.sha256(" ".join(body_of(text).split()).encode("utf-8")).hexdigest()


def read_pieces(store: ports.ObjectStore, prefix: str = KB_PREFIX) -> list[Piece]:
    """Every `.txt` under curated/kb/ with its sidecar (a file without one is an error)."""
    keys = set(store.list(prefix))
    pieces = []
    for key in sorted(k for k in keys if k.endswith(".txt")):
        meta_key = key + META_SUFFIX
        if meta_key not in keys:
            raise InvalidError("sidecar missing for " + key)
        meta = json.loads(store.get(meta_key).decode("utf-8"))["metadataAttributes"]
        pieces.append(
            Piece(
                key=key,
                clause_ver_id=str(meta["clause_ver_id"]),
                doc_id=str(meta["doc_id"]),
                agency=str(meta["agency"]),
                version=str(meta["version"]),
                valid_from=int(meta["valid_from"]),
                valid_to=int(meta["valid_to"]),
                doc_status=str(meta["doc_status"]),
                body=body_of(store.get(key).decode("utf-8")),
            )
        )
    return pieces


def sample(pieces: Sequence[Piece], n: int, seed: str) -> list[Piece]:
    """Agency-stratified: agencies in name order take turns, each from its own shuffled list."""
    rng = random.Random(seed)  # noqa: S311 - a reproducible sample, not a secret
    by_agency: dict[str, list[Piece]] = {}
    for p in sorted(pieces, key=lambda p: p.key):
        by_agency.setdefault(p.agency, []).append(p)
    for members in by_agency.values():
        rng.shuffle(members)
    out: list[Piece] = []
    while len(out) < n and any(by_agency.values()):
        for agency in sorted(by_agency):
            if by_agency[agency] and len(out) < n:
                out.append(by_agency[agency].pop())
    return out


# --- filters --------------------------------------------------------------------------------------


def as_of_filter(as_of: int, **equals: str) -> dict[str, Any]:
    """`valid_from <= as_of < valid_to AND doc_status = final` (+ equals), 07 12.1."""
    parts: list[dict[str, Any]] = [
        {"lessThanOrEquals": {"key": "valid_from", "value": as_of}},
        {"greaterThan": {"key": "valid_to", "value": as_of}},
        {"equals": {"key": "doc_status", "value": "final"}},
    ]
    parts += [{"equals": {"key": k, "value": v}} for k, v in sorted(equals.items())]
    return {"andAll": parts}


def _int(meta: Mapping[str, Any], key: str) -> int:
    value = meta.get(key)
    if value is None:
        raise InvalidError("hit without " + key)
    return int(float(value))


def outside(hit: Hit, as_of: int) -> bool:
    """The hit's window does not hold as_of (or it is not final)."""
    m = hit.metadata
    return not (
        _int(m, "valid_from") <= as_of < _int(m, "valid_to") and m.get("doc_status") == "final"
    )


# --- checks ---------------------------------------------------------------------------------------


def check_failed_docs(kb: Kb) -> Check:
    job = kb.latest_ingestion()
    if job is None:
        return Check(1, "failed documents", False, "no ingestion job")
    stats = job.get("statistics") or {}
    failed = int(stats.get("numberOfDocumentsFailed", 0))
    status = str(job.get("status", ""))
    ok = failed == 0 and status == "COMPLETE"
    return Check(1, "failed documents", ok, "status " + status + ", failed " + str(failed))


def check_self(kb: Kb, picked: Sequence[Piece], need: int, today: int) -> Check:
    misses = []
    for p in picked:
        hits = kb.retrieve(p.body[:SELF_QUERY_CHARS], as_of_filter(today), NUMBER_OF_RESULTS)
        top = hits[0] if hits else None
        if top is None or (
            top.clause_ver_id != p.clause_ver_id and text_sha(top.text) != text_sha(p.body)
        ):
            misses.append(p.clause_ver_id + " -> " + (top.clause_ver_id if top else "no hit"))
    top1 = len(picked) - len(misses)
    return Check(
        2,
        "self retrieval",
        top1 >= need,
        str(top1) + "/" + str(len(picked)) + " first (need " + str(need) + ")",
        misses,
    )


def load_queries(path: Path = QUERIES_FILE) -> dict[str, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    queries = data.get("queries") if isinstance(data, dict) else None
    if not isinstance(queries, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in queries.items()
    ):
        raise ConfigError(str(path) + ": `queries` must map agency -> query text")
    return dict(queries)


def check_agencies(
    kb: Kb, pieces: Sequence[Piece], queries: Mapping[str, str], today: int
) -> Check:
    agencies = sorted({p.agency for p in pieces if p.current})
    failures = []
    for agency in agencies:
        query = queries.get(agency)
        if query is None:
            failures.append(agency + ": no query in eval/smoke_queries.yaml")
        elif not kb.retrieve(query, as_of_filter(today, agency=agency), NUMBER_OF_RESULTS):
            failures.append(agency + ": no hit")
    detail = str(len(agencies) - len(failures)) + "/" + str(len(agencies)) + " agencies"
    return Check(3, "agencies", not failures and bool(agencies), detail, failures)


def check_filter(kb: Kb, picked: Sequence[Piece], today: int) -> Check:
    leaks = []
    for p in picked:
        for hit in kb.retrieve(p.body[:SELF_QUERY_CHARS], as_of_filter(today), NUMBER_OF_RESULTS):
            if outside(hit, today):
                leaks.append(hit.clause_ver_id)
    return Check(
        4, "filter", not leaks, str(len(leaks)) + " hits outside today", sorted(set(leaks))
    )


def past_dates(pieces: Sequence[Piece], today: int, seed: str) -> list[int]:
    """Start dates (known, before today) of closed final windows: a sample of up to 5."""
    dates = sorted(
        {
            p.valid_from
            for p in pieces
            if p.doc_status == "final"
            and p.valid_to != OPEN_END
            and 10000101 < p.valid_from < today
        }
    )
    rng = random.Random(seed + "/past")  # noqa: S311 - reproducible
    return sorted(rng.sample(dates, min(PAST_DATES_MAX, len(dates))))


def check_past(kb: Kb, pieces: Sequence[Piece], today: int, seed: str) -> Check:
    dates = past_dates(pieces, today, seed)
    leaks = []
    for as_of in dates:
        holders = [
            p for p in pieces if p.doc_status == "final" and p.valid_from <= as_of < p.valid_to
        ]
        for p in holders[:3]:
            for hit in kb.retrieve(
                p.body[:SELF_QUERY_CHARS], as_of_filter(as_of), NUMBER_OF_RESULTS
            ):
                if outside(hit, as_of):
                    leaks.append(str(as_of) + ": " + hit.clause_ver_id)
    detail = str(len(dates)) + " past dates, " + str(len(leaks)) + " leaks"
    return Check(5, "past as_of", not leaks, detail, leaks)


def loaded_docs(store: ports.ObjectStore, run_id: str) -> set[str]:
    """doc_ids this run loaded (summary.json `loaded[]`)."""
    key = s3keys.staging_prefix("load", run_id) + "summary.json"
    summary = json.loads(store.get(key).decode("utf-8"))
    return {str(r["doc_id"]) for r in summary.get("loaded") or [] if r.get("doc_id")}


def check_old_versions(kb: Kb, pieces: Sequence[Piece], docs: Iterable[str], today: int) -> Check:
    wanted = set(docs)
    old = [p for p in pieces if p.doc_id in wanted and p.valid_to <= today]
    old_ids = {p.clause_ver_id for p in old}
    back = []
    for p in old[:OLD_PIECES_MAX]:
        for hit in kb.retrieve(
            p.body[:SELF_QUERY_CHARS], as_of_filter(today, doc_id=p.doc_id), NUMBER_OF_RESULTS
        ):
            if hit.clause_ver_id in old_ids:
                back.append(hit.clause_ver_id)
    detail = str(len(old)) + " old pieces of " + str(len(wanted)) + " documents"
    return Check(6, "old versions", not back, detail, sorted(set(back)))


def token_ratio(picked: Sequence[Piece], embed: Embed) -> float:
    """sum(actual embedding tokens) / sum(curated estimate) over the sample."""
    estimate = sum(estimate_tokens(p.body) for p in picked)
    actual = sum(embed(p.body) for p in picked)
    return actual / estimate if estimate else 0.0


# --- run ------------------------------------------------------------------------------------------


@dataclass
class Report:
    run_id: str
    as_of: int
    checks: list[Check]
    token_ratio: float | None = None

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "as_of": self.as_of,
            "ok": self.ok,
            "checks": [c.__dict__ for c in self.checks],
            "token_ratio": self.token_ratio,
        }


def run(
    run_id: str,
    *,
    store: ports.ObjectStore,
    kb: Kb,
    today: int,
    sample_n: int,
    self_top1_min: int,
    queries: Mapping[str, str],
    embed: Embed | None = None,
) -> Report:
    s3keys.staging_prefix("load", run_id)  # checks the run_id
    pieces = read_pieces(store)
    current = [p for p in pieces if p.current]
    picked = sample(current, sample_n, run_id)
    # Misses allowed stay those of the full sample (20 - 19 = 1) when fewer pieces exist.
    need = max(0, len(picked) - (sample_n - self_top1_min))
    checks = [
        check_failed_docs(kb),
        check_self(kb, picked, need, today),
        check_agencies(kb, pieces, queries, today),
        check_filter(kb, picked, today),
        check_past(kb, pieces, today, run_id),
        check_old_versions(kb, pieces, loaded_docs(store, run_id), today),
    ]
    if not picked:
        checks[1].ok = False
        checks[1].detail = "no current final piece in curated/kb/"
    ratio = token_ratio(picked, embed) if embed is not None else None
    return Report(run_id, today, checks, ratio)


def today_int(now: datetime | None = None) -> int:
    d = (now or datetime.now(TZ)).date()
    return int(d.strftime("%Y%m%d"))


def parse_as_of(text: str) -> int:
    if len(text) != 8 or not text.isdigit():
        raise InvalidError("--as-of must be YYYYMMDD: " + text)
    try:
        d = date(int(text[:4]), int(text[4:6]), int(text[6:8]))
    except ValueError as exc:
        raise InvalidError("--as-of must be YYYYMMDD: " + text) from exc
    if d > date.today() + timedelta(days=1):
        raise InvalidError("--as-of must not be in the future: " + text)
    return int(text)


def format_report(report: Report) -> str:
    lines = ["kb_smoke " + report.run_id + " as_of " + str(report.as_of)]
    for c in report.checks:
        lines.append(("PASS " if c.ok else "FAIL ") + str(c.no) + " " + c.name + ": " + c.detail)
        lines += ["     - " + f for f in c.failures[:10]]
    if report.token_ratio is not None:
        lines.append("token ratio (actual / estimate): " + format(report.token_ratio, ".3f"))
    lines.append("kb_smoke: " + ("OK" if report.ok else "FAILED"))
    return "\n".join(lines)


# --- AWS (people only) ----------------------------------------------------------------------------


class BedrockKb:  # pragma: no cover - real AWS calls, run by a person (H-32)
    def __init__(self, kb_id: str, data_source_id: str) -> None:
        import boto3

        self.kb_id, self.data_source_id = kb_id, data_source_id
        self.runtime = boto3.client("bedrock-agent-runtime")
        self.agent = boto3.client("bedrock-agent")

    def retrieve(self, text: str, flt: Mapping[str, Any], n: int) -> list[Hit]:
        resp = self.runtime.retrieve(
            knowledgeBaseId=self.kb_id,
            retrievalQuery={"text": text},
            retrievalConfiguration={
                "vectorSearchConfiguration": {
                    "numberOfResults": n,
                    "overrideSearchType": "HYBRID",
                    "filter": dict(flt),
                }
            },
        )
        return [
            Hit(
                clause_ver_id=str((r.get("metadata") or {}).get("clause_ver_id", "")),
                text=str((r.get("content") or {}).get("text", "")),
                metadata=r.get("metadata") or {},
            )
            for r in resp.get("retrievalResults", [])
        ]

    def latest_ingestion(self) -> Mapping[str, Any] | None:
        resp = self.agent.list_ingestion_jobs(
            knowledgeBaseId=self.kb_id,
            dataSourceId=self.data_source_id,
            sortBy={"attribute": "STARTED_AT", "order": "DESCENDING"},
            maxResults=1,
        )
        jobs = resp.get("ingestionJobSummaries") or []
        return jobs[0] if jobs else None


def titan_tokens(model_id: str) -> Embed:  # pragma: no cover - real model call, people only
    import boto3

    client = boto3.client("bedrock-runtime")

    def embed(text: str) -> int:
        resp = client.invoke_model(modelId=model_id, body=json.dumps({"inputText": text}))
        return int(json.loads(resp["body"].read())["inputTextTokenCount"])

    return embed


def infra_value(var: str) -> str:  # pragma: no cover - env or SSM, people only
    import os

    from rqa_common.config import infra_ssm_name

    if os.environ.get(var):
        return os.environ[var]
    import boto3

    return str(boto3.client("ssm").get_parameter(Name=infra_ssm_name(var))["Parameter"]["Value"])


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - wires AWS clients
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--as-of", help="YYYYMMDD (default: today in Asia/Seoul)")
    ap.add_argument("--tokens", action="store_true", help="measure embedding tokens (Titan)")
    ap.add_argument("--json", type=Path, help="also write the report as JSON")
    args = ap.parse_args(argv)
    from rqa_common.adapters.s3 import S3ObjectStore

    t = thresholds()
    embed = None
    if args.tokens:
        models = yaml.safe_load((REPO / "config" / "models.yaml").read_text(encoding="utf-8"))
        embed = titan_tokens(str(models["kb_embedding"]["model_id"]))
    report = run(
        args.run_id,
        store=S3ObjectStore(bucket=infra_value("RQA_DATA_BUCKET")),
        kb=BedrockKb(infra_value("RQA_KB_ID"), infra_value("RQA_KB_DATA_SOURCE_ID")),
        today=parse_as_of(args.as_of) if args.as_of else today_int(),
        sample_n=t.get_int("kb.smoke_sample"),
        self_top1_min=t.get_int("kb.smoke_self_top1_min"),
        queries=load_queries(),
        embed=embed,
    )
    print(format_report(report))
    if args.json:
        args.json.write_text(json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n")
    return 0 if report.ok else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

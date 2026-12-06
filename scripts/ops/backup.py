"""Export / restore before `make down-all` (13-infra-security-ops.md 6.7, P05) and the full
export into the data bucket (Q18, D-156).

    make export       # (people) -> RQA_EXPORT_DIR (default ~/rqa-export/{export_id}/)
    make restore      # (people) RQA_EXPORT_DIR=~/rqa-export/<id> after a fresh deploy
    make export-full  # (people) Aurora + registry -> s3://rqa-data-*/export/{export_id}/ (30 days)

AGENTS DO NOT RUN THIS (AGENTS.md 7 "AWS"): it reads and writes the real bucket, table and
cluster. `scripts/ops.sh` checks the account first; the unit tests use fakes.

- S3 raw/ manifests/ parsed/ curated/ kg/ eval/: objects -> s3/{key}; restore puts them into
  the (new) data bucket.
- registry `rqa-registry`: Scan -> registry.jsonl (DynamoDB JSON); restore BatchWriteItem.
- Aurora meta, kg, review, app: Data API `to_jsonb(row)` -> aurora/{table}.jsonl; restore
  `INSERT ... jsonb_populate_record` in FK order after the migrations of the deploy.

KB vectors, Cognito users and SSM `/rqa/models/*` are not exported (KB: StartIngestionJob from
curated/kb/, users: `make user`, models: the deploy). manifest.json holds the counts; restore
counts the target again and fails on any difference. The export holds collected source text: it
lives outside the repository (13 7.4) and is never committed.

Full export (Q18, D-156): `export/{export_id}/` in the data bucket, removed by the bucket's
lifecycle after `s3_export_expire_days` (30, D-089). Per Aurora table `aurora/{table}.csv` (header =
sorted column names, JSON values as JSON text, NULL empty) and `aurora/{table}.jsonl` (the
`to_jsonb` rows of the local export, so the R18 local reproduction reads one format), the registry
as `registry.jsonl` (the local export's DynamoDB JSON) and `manifest.json` (`kind: full`, counts,
columns). S3 data prefixes stay where they are (same bucket). Parquet is not written: no Parquet
library is a dependency; R18 decides it. The bucket is deleted by `make down-all`, so the local
`make export` stays the backup of a long break.
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import os
import re
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from rqa_common import ports
from rqa_common.errors import InvalidError

REPO = Path(__file__).resolve().parents[2]
S3_PREFIXES = ("raw/", "manifests/", "parsed/", "curated/", "kg/", "eval/")
# Aurora tables in FK order (db/migrations 0002~0005) with their primary key columns.
AURORA_TABLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("meta.clause", ("clause_ver_id",)),
    ("meta.clause_change", ("clause_key", "from_ver", "to_ver")),
    ("kg.node", ("id",)),
    ("kg.edge", ("id",)),
    ("kg.judgement", ("subject", "object", "kind")),
    ("review.item", ("id",)),
    ("review.decision", ("item_id", "ts")),
    ("app.query_log", ("id",)),
    ("app.eval_run", ("run_id",)),
    ("app.eval_item", ("run_id", "q_id")),
)
MANIFEST = "manifest.json"
REGISTRY_FILE = "registry.jsonl"
PAGE_ROWS = 200
BATCH_ROWS = 100
DYNAMO_BATCH = 25
EXPORT_ID_RE = re.compile(r"^export-\d{8}-\d{6}$")
FULL_PREFIX = "export/"  # 04-data-model.md 2: `export/{export_id}/...` (D-089)
CSV_TYPE = "text/csv; charset=utf-8"
JSONL_TYPE = "application/x-ndjson"
_TABLE_RE = re.compile(r"^[a-z_]+\.[a-z_]+$")


class Table(Protocol):
    """The registry table, raw DynamoDB JSON items (`{"pk": {"S": "..."}}`)."""

    def scan(self) -> Iterator[dict[str, Any]]: ...

    def put_batch(self, items: Sequence[Mapping[str, Any]]) -> None: ...


@dataclass
class Sources:
    store: ports.ObjectStore
    table: Table
    sql: ports.Sql


# --- helpers --------------------------------------------------------------------------------------


def new_export_id(now: datetime | None = None) -> str:
    return "export-" + (now or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")


def export_dir(raw: str | None, export_id: str, repo: Path = REPO) -> Path:
    """RQA_EXPORT_DIR or ~/rqa-export/{export_id}; never inside the repository (13 7.4)."""
    path = Path(raw).expanduser() if raw else Path.home() / "rqa-export" / export_id
    path = path.resolve()
    if path == repo.resolve() or repo.resolve() in path.parents:
        raise InvalidError("the export holds source text: put it outside the repository")
    return path


def local_path(root: Path, key: str) -> Path:
    """s3/{key} under root; a key that climbs out of it is refused."""
    target = (root / "s3" / key).resolve()
    if (root / "s3").resolve() not in target.parents:
        raise InvalidError("unsafe object key: " + repr(key))
    return target


def _check_table(name: str) -> str:
    if not _TABLE_RE.match(name):
        raise InvalidError("bad table name: " + name)
    return name


def encode_item(item: Mapping[str, Any]) -> dict[str, Any]:
    """DynamoDB JSON -> JSON-safe (binary as base64 under `B64` / `BS64`)."""
    return {k: _encode_value(v) for k, v in item.items()}


def _encode_value(value: Mapping[str, Any]) -> dict[str, Any]:
    ((kind, inner),) = value.items()
    if kind == "B":
        return {"B64": base64.b64encode(bytes(inner)).decode("ascii")}
    if kind == "BS":
        return {"BS64": [base64.b64encode(bytes(b)).decode("ascii") for b in inner]}
    if kind == "M":
        return {"M": {k: _encode_value(v) for k, v in inner.items()}}
    if kind == "L":
        return {"L": [_encode_value(v) for v in inner]}
    return {kind: inner}


def decode_item(item: Mapping[str, Any]) -> dict[str, Any]:
    return {k: _decode_value(v) for k, v in item.items()}


def _decode_value(value: Mapping[str, Any]) -> dict[str, Any]:
    ((kind, inner),) = value.items()
    if kind == "B64":
        return {"B": base64.b64decode(inner)}
    if kind == "BS64":
        return {"BS": [base64.b64decode(b) for b in inner]}
    if kind == "M":
        return {"M": {k: _decode_value(v) for k, v in inner.items()}}
    if kind == "L":
        return {"L": [_decode_value(v) for v in inner]}
    return {kind: inner}


def _write_jsonl(path: Path, rows: Iterable[Any]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
    return n


def _read_jsonl(path: Path) -> list[Any]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _chunks(rows: Sequence[Any], size: int) -> Iterator[Sequence[Any]]:
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


# --- Aurora ---------------------------------------------------------------------------------------


def select_rows(sql: ports.Sql, table: str, pk: Sequence[str]) -> list[str]:
    """Every row as `to_jsonb(row)::text`, page by page in primary key order."""
    _check_table(table)
    order = ", ".join(pk)
    # table and pk come from AURORA_TABLES (checked names), never from input
    stmt = "SELECT to_jsonb(t)::text AS row FROM %s t ORDER BY %s LIMIT :_limit OFFSET :_offset"
    stmt = stmt % (table, order)
    out: list[str] = []
    while True:
        page = sql.query(stmt, {"_limit": PAGE_ROWS, "_offset": len(out)})
        out += [str(r["row"]) for r in page]
        if len(page) < PAGE_ROWS:
            return out


def insert_rows(sql: ports.Sql, table: str, rows: Sequence[str]) -> int:
    """Rows back with their exact types; existing keys are kept (ON CONFLICT DO NOTHING)."""
    _check_table(table)
    stmt = "INSERT INTO %s SELECT * FROM jsonb_populate_record(NULL::%s, CAST(:row AS jsonb))"
    stmt = stmt % (table, table) + " ON CONFLICT DO NOTHING"
    if rows:
        sql.batch(stmt, [{"row": r} for r in rows], chunk=BATCH_ROWS)
    return len(rows)


def count_rows(sql: ports.Sql, table: str) -> int:
    _check_table(table)
    return int(sql.query("SELECT count(*) AS n FROM " + table)[0]["n"])  # noqa: S608


# --- export / restore -----------------------------------------------------------------------------


def export_all(
    src: Sources, root: Path, export_id: str, origin: Mapping[str, str]
) -> dict[str, Any]:
    """Everything into root; returns (and writes) manifest.json."""
    if not EXPORT_ID_RE.match(export_id):
        raise InvalidError("bad export id: " + export_id)
    if (root / MANIFEST).exists():
        raise InvalidError("an export already exists in " + str(root))
    s3_counts: dict[str, int] = {}
    for prefix in S3_PREFIXES:
        n = 0
        for key in src.store.list(prefix):
            target = local_path(root, key)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.store.get(key))
            n += 1
        s3_counts[prefix] = n
    registry = _write_jsonl(root / REGISTRY_FILE, (encode_item(i) for i in src.table.scan()))
    aurora = {
        table: _write_jsonl(root / "aurora" / (table + ".jsonl"), select_rows(src.sql, table, pk))
        for table, pk in AURORA_TABLES
    }
    manifest = {
        "export_id": export_id,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "origin": dict(origin),
        "counts": {"s3": s3_counts, "registry": registry, "aurora": aurora},
        "not_exported": ["KB vectors", "Cognito users", "SSM /rqa/models/*"],
    }
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def full_key(export_id: str, name: str) -> str:
    """`export/{export_id}/{name}`; the id is checked, the name is one of ours."""
    if not EXPORT_ID_RE.match(export_id):
        raise InvalidError("bad export id: " + export_id)
    return FULL_PREFIX + export_id + "/" + name


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def rows_csv(rows: Sequence[str]) -> tuple[bytes, list[str]]:
    """`to_jsonb` row texts -> CSV bytes (header = sorted union of columns) and the columns."""
    records = [json.loads(r) for r in rows]
    columns = sorted({k for rec in records for k in rec})
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    for rec in records:
        writer.writerow([_cell(rec.get(c)) for c in columns])
    return out.getvalue().encode("utf-8"), columns


def _jsonl_bytes(rows: Iterable[Any]) -> tuple[bytes, int]:
    lines = [json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows]
    return "".join(lines).encode("utf-8"), len(lines)


def export_full(src: Sources, export_id: str, origin: Mapping[str, str]) -> dict[str, Any]:
    """Aurora tables and the registry into `export/{export_id}/` of the data bucket."""
    manifest_key = full_key(export_id, MANIFEST)
    if src.store.exists(manifest_key):
        raise InvalidError("an export already exists at " + manifest_key)
    aurora: dict[str, int] = {}
    columns: dict[str, list[str]] = {}
    for table, pk in AURORA_TABLES:
        rows = select_rows(src.sql, table, pk)
        data, cols = rows_csv(rows)
        src.store.put(full_key(export_id, "aurora/" + table + ".csv"), data, content_type=CSV_TYPE)
        body, n = _jsonl_bytes(rows)  # the local export's lines (restore_all reads them)
        src.store.put(
            full_key(export_id, "aurora/" + table + ".jsonl"), body, content_type=JSONL_TYPE
        )
        aurora[table], columns[table] = n, cols
    body, registry = _jsonl_bytes(encode_item(i) for i in src.table.scan())
    src.store.put(full_key(export_id, REGISTRY_FILE), body, content_type=JSONL_TYPE)
    manifest = {
        "export_id": export_id,
        "kind": "full",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "origin": dict(origin),
        "formats": ["csv", "jsonl"],
        "counts": {"registry": registry, "aurora": aurora},
        "columns": columns,
        "not_exported": [
            "S3 data prefixes (already in the bucket)",
            "KB vectors",
            "Cognito users",
            "SSM /rqa/models/*",
        ],
    }
    src.store.put(
        manifest_key,
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        content_type="application/json",
    )
    return manifest


def read_manifest(root: Path) -> dict[str, Any]:
    path = root / MANIFEST
    if not path.is_file():
        raise InvalidError("no manifest.json in " + str(root) + " (not an export folder)")
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if not EXPORT_ID_RE.match(str(data.get("export_id", ""))):
        raise InvalidError("manifest.json has no valid export_id")
    return data


def restore_all(dst: Sources, root: Path) -> dict[str, Any]:
    """Put everything back, then count the target; returns the counts found."""
    manifest = read_manifest(root)
    s3_root = root / "s3"
    for path in sorted(p for p in s3_root.rglob("*") if p.is_file()) if s3_root.is_dir() else []:
        dst.store.put(path.relative_to(s3_root).as_posix(), path.read_bytes())
    items = [decode_item(i) for i in _read_jsonl(root / REGISTRY_FILE)]
    for part in _chunks(items, DYNAMO_BATCH):
        dst.table.put_batch(part)
    for table, _ in AURORA_TABLES:
        insert_rows(
            dst.sql, table, [str(r) for r in _read_jsonl(root / "aurora" / (table + ".jsonl"))]
        )
    found = {
        "s3": {p: sum(1 for _ in dst.store.list(p)) for p in S3_PREFIXES},
        "registry": sum(1 for _ in dst.table.scan()),
        "aurora": {table: count_rows(dst.sql, table) for table, _ in AURORA_TABLES},
    }
    return {"expected": manifest["counts"], "found": found}


def differences(result: Mapping[str, Any]) -> list[str]:
    """`what: expected -> found` lines; empty when the restore matches the export."""
    exp, got = result["expected"], result["found"]
    out = []
    for prefix, n in exp["s3"].items():
        if got["s3"].get(prefix) != n:
            out.append("s3 " + prefix + ": " + str(n) + " -> " + str(got["s3"].get(prefix)))
    if exp["registry"] != got["registry"]:
        out.append("registry: " + str(exp["registry"]) + " -> " + str(got["registry"]))
    for table, n in exp["aurora"].items():
        if got["aurora"].get(table) != n:
            out.append("aurora " + table + ": " + str(n) + " -> " + str(got["aurora"].get(table)))
    return out


# --- AWS (people only) ----------------------------------------------------------------------------


class DynamoTable:  # pragma: no cover - real AWS calls, people only
    def __init__(self, name: str) -> None:
        import boto3

        self.name = name
        self.client = boto3.client("dynamodb")

    def scan(self) -> Iterator[dict[str, Any]]:
        for page in self.client.get_paginator("scan").paginate(TableName=self.name):
            yield from page.get("Items", [])

    def put_batch(self, items: Sequence[Mapping[str, Any]]) -> None:
        request = {self.name: [{"PutRequest": {"Item": dict(i)}} for i in items]}
        while request:
            resp = self.client.batch_write_item(RequestItems=request)
            request = resp.get("UnprocessedItems") or {}


def aws_sources() -> tuple[Sources, dict[str, str]]:  # pragma: no cover - people only
    import boto3

    from rqa_common.adapters.s3 import S3ObjectStore
    from rqa_common.aurora import DataApi
    from rqa_common.config import infra_ssm_name

    ssm = boto3.client("ssm")

    def value(var: str) -> str:
        return os.environ.get(var) or str(
            ssm.get_parameter(Name=infra_ssm_name(var))["Parameter"]["Value"]
        )

    bucket, table, cluster = (
        value("RQA_DATA_BUCKET"),
        value("RQA_REGISTRY_TABLE"),
        value("RQA_AURORA_CLUSTER_ARN"),
    )
    # The cluster's RDS-managed master secret: owner of every table (DDL Lambda), reads app.*.
    desc = boto3.client("rds").describe_db_clusters(DBClusterIdentifier=cluster)["DBClusters"][0]
    secret = os.environ.get("RQA_EXPORT_SECRET_ARN") or desc["MasterUserSecret"]["SecretArn"]
    src = Sources(S3ObjectStore(bucket=bucket), DynamoTable(table), DataApi(cluster, secret))
    return src, {"bucket": bucket, "table": table}


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - wires AWS clients
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("action", choices=("export", "restore", "export-full"))
    args = ap.parse_args(argv)
    src, origin = aws_sources()
    if args.action == "export-full":
        export_id = new_export_id()
        manifest = export_full(src, export_id, origin)
        where = "s3://" + origin["bucket"] + "/" + full_key(export_id, "")
        print("export-full: " + where + " " + json.dumps(manifest["counts"], sort_keys=True))
        return 0
    if args.action == "export":
        export_id = new_export_id()
        root = export_dir(os.environ.get("RQA_EXPORT_DIR"), export_id)
        root.mkdir(parents=True, exist_ok=True)
        manifest = export_all(src, root, export_id, origin)
        print("export: " + str(root) + " " + json.dumps(manifest["counts"], sort_keys=True))
        return 0
    raw = os.environ.get("RQA_EXPORT_DIR")
    if not raw:
        raise InvalidError("set RQA_EXPORT_DIR to the export folder to restore")
    result = restore_all(src, export_dir(raw, "unused"))
    diff = differences(result)
    for line in diff:
        print("restore: count differs: " + line)
    print("restore: " + ("OK" if not diff else "FAILED"))
    print("restore: next, start a KB ingestion job (curated/kb/) and run `make user`")
    return 0 if not diff else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

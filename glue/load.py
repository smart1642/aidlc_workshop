"""Glue Python Shell jobs of the load (07-parse-ingest-kb.md 9 · 16, PI-06 · PI-07 · PI-13).

Steps per run: 1 read `staging/parse/run_id={run}/results.json` -> 2 group the versions by
document and read the registry -> 3 windows -> 4 lists + invariants -> 5 Aurora (one
transaction per document) -> 6 registry finalize -> 7 curated -> 8 `kg/presence.json` +
`staging/load/run_id={run}/summary.json`. A failing document goes to `failed_docs[]` and the
next one is loaded. `--dry_run true` stops after step 4 and writes `plan.json` only.

`--stage` splits the same code into the 2nd-phase Glue jobs (Q08, D-129):
- `abox` (`rqa-glue-abox-load`): steps 1~6 + Map B rows (`meta.clause_change`, the version
  verdict `REVISED` / `EDITORIAL` / `UNCHANGED`, glue/change_load.py) + presence; hands the
  documents over in `staging/load/run_id={run}/abox.json`.
- `curated` (`rqa-glue-curated-build`): reads abox.json, plans each handed-over document again
  from the same inputs and does step 7; writes summary.json.
- `all` (default, the 1st-phase `rqa-load`): both, document by document. The split gives the same
  summary.json, curated/kb/ objects, registry and Aurora rows (proved by the fingerprint test).
summary.json carries `fingerprints` = {doc_id: {file_sha, n_clauses, content_hash}} (07 17).

Q15 (06-collect-dates.md 14.2, D-170): the collect review lines (`staging/crawl/run_id=*/
review.jsonl`, written by the collect finalize of Q02 in the `review.item` line shape) are loaded
into `review.item` by the `abox` / `all` stage as `rqa_etl`, together with the leftover review
lines. Every file still in staging (7-day lifecycle) is read, so a collect run that started no
load is picked up by the next load; the ids are stable per run and the INSERT is
`ON CONFLICT DO NOTHING`, so reading a file twice adds nothing. A line that is not JSON or misses
`id` / `kind` / `reason` is counted in `collect_review_bad` and skipped (the run goes on).

Python 3.9 syntax. Glue runs this file as the script; `glue/`, `kg/`, `rqa_common` and
`config/` come in the bundle zip of `--extra-py-files` (`ensure_bundle_root` unpacks config/).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional, Protocol

from glue import abox_load as A
from glue import change_load as CH
from glue import curated_build as C
from glue import doc_load as D
from glue import gates as G
from glue import invalidate as INV
from glue import kg_load as KL
from glue import kg_propose as KP
from glue import notice as N
from glue import windows as W
from glue.model import DocFacts, Plan, VersionDoc, plan_document
from rqa_common import config, lifecycle, s3keys
from rqa_common.errors import ConfigError, InvalidError, NotFoundError, RqaError
from rqa_common.ports import LLM, ObjectStore, Registry, Sql

STAGES = ("all", "abox", "curated", "propose")
LOADABLE_STATUS = ("ok", "review")
HELD_KIND = "rules_mismatch"
# Q07 fallback split (07 15, D-040 · D-126): a `baseline` result is loaded, its review stays.
BASELINE_METHOD = "baseline"
TRANSACT_MAX = 100
CLAUSE_RULES_FILE = "config/clause_rules.yaml"


class TxSql(Sql, Protocol):
    def transaction(self) -> AbstractContextManager[Sql]: ...


@dataclass(frozen=True)
class Args:
    run_id: str
    manifest_key: str
    data_bucket: str = ""
    registry_table: str = ""
    cluster_arn: str = ""
    secret_arn: str = ""
    kb_prefix: str = C.KB_PREFIX
    dry_run: bool = False
    stage: str = "all"
    allow_shrink: str = ""
    export: bool = False  # Q10 (08 11.3): kg/export/run_id={run}/ snapshot after abox
    doc_ids: tuple[str, ...] = ()  # Q10 U3: sample documents of `--stage propose`


@dataclass
class Deps:
    store: ObjectStore
    registry: Registry
    sql: TxSql
    limits: D.LoadLimits
    stability: Mapping[str, str]
    now: Callable[[], datetime] = field(default=lambda: datetime.now(timezone.utc))
    kb_rule: G.ShrinkRule = field(default_factory=G.ShrinkRule)
    graph_rule: G.ShrinkRule = field(default_factory=G.ShrinkRule)
    notice_limits: N.NoticeLimits = field(default_factory=N.NoticeLimits)
    kg: Optional[KL.KgContext] = None  # Q10 rows, gate and presence (None: 1st-phase rows only)
    llm: Optional[LLM] = None  # `--stage propose` only
    propose_model: Callable[[str], str] = field(default=lambda node: node)


@dataclass
class Outcome:
    """One document handed from abox to curated (abox.json `docs[]`)."""

    doc_id: str
    pk: str
    this_run: list[str]
    guard: bool
    invalid: list[str] = field(default_factory=list)  # Q09: version_ids invalidated this run
    kb_held: list[str] = field(default_factory=list)  # Q09: clause_ver_ids kept out of the KB

    @property
    def source(self) -> str:
        return self.pk.split("#")[1]

    def to_json(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "pk": self.pk,
            "this_run": self.this_run,
            "guard": self.guard,
            "invalid": self.invalid,
            "kb_held": self.kb_held,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Outcome:
        return cls(
            doc_id=str(data["doc_id"]),
            pk=str(data["pk"]),
            this_run=[str(sk) for sk in data.get("this_run") or []],
            guard=bool(data.get("guard")),
            invalid=[str(v) for v in data.get("invalid") or []],
            kb_held=[str(c) for c in data.get("kb_held") or []],
        )


@dataclass
class RunState:
    summary: dict[str, Any]
    plan: dict[str, Any] = field(default_factory=dict)
    reviews: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    changes: dict[str, Any] = field(default_factory=dict)
    invalid: dict[str, list[INV.Invalidation]] = field(default_factory=dict)
    trigger: str = "manual"


def _truthy(value: str) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


NO_SHRINK = "none"  # the state machine always passes --allow_shrink; this value = no release


def shrink_reason(raw: Optional[str]) -> str:
    """The `--allow_shrink` reason ("" for none / `none`, at most 500 characters)."""
    text = str(raw or "").strip()
    return "" if text.lower() == NO_SHRINK else text[:500]


def parse_args(argv: Sequence[str]) -> Args:
    """Glue job arguments (unknown Glue-internal ones such as --job-bookmark-option are ignored)."""
    p = argparse.ArgumentParser(prog="rqa-load")
    p.add_argument("--run_id", required=True)
    p.add_argument("--manifest_key", required=True)
    for name in ("data_bucket", "registry_table", "cluster_arn", "secret_arn"):
        p.add_argument("--" + name, default="")
    p.add_argument("--kb_prefix", default=C.KB_PREFIX)
    p.add_argument("--dry_run", default="false")
    p.add_argument("--stage", default="all")
    p.add_argument("--allow_shrink", default="")
    p.add_argument("--export", default="false")
    p.add_argument("--doc_ids", default="")
    ns, _ = p.parse_known_args(list(argv))
    if ns.kb_prefix != C.KB_PREFIX:
        raise InvalidError("--kb_prefix must be " + C.KB_PREFIX + " (the KB data source prefix)")
    if ns.stage not in STAGES:
        raise InvalidError("--stage must be one of " + ", ".join(STAGES))
    if ns.stage == "curated" and _truthy(ns.dry_run):
        raise InvalidError("--dry_run is a plan of the abox stage (or all), not of curated")
    s3keys.staging_prefix("load", ns.run_id)  # checks the run_id
    return Args(
        run_id=ns.run_id,
        manifest_key=ns.manifest_key,
        data_bucket=ns.data_bucket,
        registry_table=ns.registry_table,
        cluster_arn=ns.cluster_arn,
        secret_arn=ns.secret_arn,
        kb_prefix=ns.kb_prefix,
        dry_run=_truthy(ns.dry_run),
        stage=ns.stage,
        allow_shrink=shrink_reason(ns.allow_shrink),
        export=_truthy(ns.export),
        doc_ids=KP.parse_doc_ids(ns.doc_ids),
    )


# --- bundle and config ---------------------------------------------------------------------------


def ensure_bundle_root(paths: Optional[Sequence[str]] = None) -> Path:
    """RQA_BUNDLE_ROOT for config/: as set, else the repo, else config/ unpacked from the bundle
    zip on sys.path (Glue `--extra-py-files`)."""
    try:
        return config.bundle_root()
    except RqaError:
        pass
    for entry in paths if paths is not None else sys.path:
        if not entry.endswith(".zip") or not os.path.isfile(entry):
            continue
        with zipfile.ZipFile(entry) as zf:
            names = [n for n in zf.namelist() if n.startswith("config/") and not n.endswith("/")]
            if "config/thresholds.yaml" not in names:
                continue
            root = Path(tempfile.mkdtemp(prefix="rqa-bundle-"))
            for name in names:
                target = (root / name).resolve()
                if root.resolve() not in target.parents:
                    raise ConfigError("unsafe path in the bundle zip: " + name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(name))
        os.environ["RQA_BUNDLE_ROOT"] = str(root)
        config.clear_cache()
        return root
    raise ConfigError("config/ not found: set RQA_BUNDLE_ROOT or add the bundle zip")


def key_stability_rules() -> dict[str, str]:
    """{method: stable|positional} from config/clause_rules.yaml (D-048)."""
    import yaml

    data = yaml.safe_load(config.bundle_path(CLAUSE_RULES_FILE).read_text(encoding="utf-8"))
    methods = (data or {}).get("methods") or {}
    return {str(k): str((v or {}).get("key_stability", A.POSITIONAL)) for k, v in methods.items()}


# --- step 1: inputs ------------------------------------------------------------------------------


def _json(store: ObjectStore, key: str) -> Any:
    return json.loads(store.get(key).decode("utf-8"))


def _flatten(node: Any) -> list[dict[str, Any]]:
    if isinstance(node, list):
        out: list[dict[str, Any]] = []
        for child in node:
            out.extend(_flatten(child))
        return out
    return [node] if isinstance(node, dict) else []


def read_results(store: ObjectStore, run_id: str) -> list[dict[str, Any]]:
    """Map A results (groups of version summaries, or `{status: failed, ...}` from its Catch)."""
    return _flatten(_json(store, s3keys.staging_prefix("parse", run_id) + "results.json"))


def read_reviews(store: ObjectStore, run_id: str) -> dict[str, list[dict[str, Any]]]:
    """staging/review/run_id={run}/*.jsonl lines grouped by doc_id."""
    out: dict[str, list[dict[str, Any]]] = {}
    for key in sorted(store.list(s3keys.staging_prefix("review", run_id))):
        if not key.endswith(".jsonl"):
            continue
        for line in store.get(key).decode("utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out.setdefault(str(row.get("doc_id") or ""), []).append(row)
    return out


COLLECT_REVIEW_FILE = "review.jsonl"
CRAWL_PREFIX = "staging/crawl/"  # s3keys.staging_prefix("crawl", run) without the run


def read_collect_reviews(store: ObjectStore) -> tuple[list[dict[str, Any]], int]:
    """(lines, bad): every `staging/crawl/run_id=*/review.jsonl` line still in staging."""
    lines: list[dict[str, Any]] = []
    bad = 0
    for key in sorted(store.list(CRAWL_PREFIX)):
        if not key.endswith("/" + COLLECT_REVIEW_FILE):
            continue
        for text in store.get(key).decode("utf-8").splitlines():
            if not text.strip():
                continue
            try:
                row = json.loads(text)
                D.review_params(row)
            except (ValueError, InvalidError, AttributeError):
                bad += 1
                continue
            lines.append(row)
    return lines, bad


def is_held(r: Mapping[str, Any]) -> bool:
    """A clause-drop version (`rules_mismatch`) is held out of the load (D-040), unless the parse
    summary says the fallback split produced it (`method = baseline`, 07 15): that one is loaded
    and its `rules_mismatch` review line (written by the parse) stays."""
    return (
        r.get("status") in LOADABLE_STATUS
        and HELD_KIND in (r.get("review_kinds") or [])
        and r.get("method") != BASELINE_METHOD
    )


def is_loadable(r: Mapping[str, Any]) -> bool:
    return (
        r.get("status") in LOADABLE_STATUS
        and not is_held(r)
        and lifecycle.is_loadable(lifecycle.version_status(r.get("doc_status")))
    )


def manifest_items(store: ObjectStore, key: str) -> dict[str, dict[str, Any]]:
    """{doc_id: first manifest item of the document} (title / doc_type / lang / issuer / url)."""
    data = _json(store, key)
    out: dict[str, dict[str, Any]] = {}
    for item in data.get("items") or []:
        if item.get("kind") not in (None, "regulation"):
            continue
        out.setdefault(str(item["doc_id"]), item)
    return out


def manifest_meta(store: ObjectStore, key: str) -> tuple[str, list[INV.Invalidation]]:
    """(`trigger`, `action: invalidate` items) of the manifest (Q09)."""
    data = _json(store, key)
    return str(data.get("trigger") or "manual"), INV.from_items(data.get("items") or [])


# --- step 2: versions of one document ------------------------------------------------------------


def doc_pk(source: str, doc_id: str) -> str:
    return "DOC#" + source + "#" + doc_id


def version_ord(version_id: str) -> int:
    """`2024-08-01` -> 20240801001, `.r2` -> ...002 (04-data-model.md 3.3, D-035)."""
    day, n = W.version_sort_key(version_id)
    return day * 1000 + n


def _clauses(store: ObjectStore, prefix: str) -> dict[str, Any]:
    data: dict[str, Any] = _json(store, prefix + "clauses.json")
    return data


def _opt(value: Any) -> Optional[str]:
    return str(value) if value not in (None, "") else None


def version_doc(
    clauses: Mapping[str, Any], facts: Mapping[str, Any], registry_sk: str
) -> VersionDoc:
    """A loadable version from its facts (this run's summary or the registry item)."""
    return VersionDoc(
        registry_sk=registry_sk,
        version_id=str(clauses["version_id"]),
        version_basis=str(facts.get("version_basis") or "collection"),
        doc_status=lifecycle.version_status(facts.get("doc_status")),
        file_sha=str(clauses["file_sha"]),
        parsed_prefix=str(facts["parsed_prefix"]),
        parser_version=str(clauses["parser_version"]),
        method=str(clauses.get("method") or "whole"),
        clauses=list(clauses.get("clauses") or []),
        version_label=_opt(facts.get("version_label")),
        published_at=_opt(facts.get("published_at")),
        effective_at=_opt(facts.get("effective_at")),
        repealed_date=_opt(facts.get("repealed_date")),
        trust=str(facts.get("trust") or "web_official"),
        source_url=_opt(facts.get("url")),
    )


@dataclass
class DocInput:
    doc: DocFacts
    pk: str
    versions: list[VersionDoc]
    items: dict[str, dict[str, Any]]  # registry VER items by SK
    this_run: list[str]  # registry SKs loaded from this run's results
    complete: bool  # every loadable version's clauses.json was read (else no closing)


def doc_input(
    store: ObjectStore,
    registry: Registry,
    summaries: Sequence[Mapping[str, Any]],
    item: Optional[Mapping[str, Any]],
    *,
    source: Optional[str] = None,
    doc_id: Optional[str] = None,
    exclude: Sequence[str] = (),
) -> DocInput:
    """The document's versions: this run's summaries + the registry's other loadable versions.
    A document with only an invalidation this run has no summaries (`source` / `doc_id` given);
    `exclude` = version_ids invalidated this run (also when the registry mark is missing)."""
    if summaries:
        source, doc_id = str(summaries[0]["source"]), str(summaries[0]["doc_id"])
    if not source or not doc_id:
        raise InvalidError("doc_input needs summaries or source and doc_id")
    pk = doc_pk(source, doc_id)
    gone = set(exclude)
    items = {str(i["SK"]): i for i in registry.query(pk, "VER#")}
    doc_row = registry.get(pk, "DOC") or {}
    m = dict(item or {})
    doc = DocFacts(
        source=source,
        doc_id=doc_id,
        title=str(m.get("title") or doc_row.get("title") or ""),
        doc_type=str(m.get("doc_type") or "regulation"),
        lang=_opt(m.get("lang")),
        issuer=_opt(m.get("issuer")),
        source_keys=tuple(str(k) for k in doc_row.get("source_keys") or ()),
    )
    versions: list[VersionDoc] = []
    this_run: list[str] = []
    for s in summaries:
        if str(s.get("version_id") or "") in gone:
            continue
        sk = str(s.get("registry_sk") or "")
        reg = items.get(sk, {})
        facts = {**reg, **{k: v for k, v in s.items() if v not in (None, "")}}
        facts.setdefault("url", m.get("url"))
        versions.append(version_doc(_clauses(store, str(s["parsed_prefix"])), facts, sk))
        if sk:
            this_run.append(sk)
    complete = True
    taken = {str(s.get("registry_sk") or "") for s in summaries}
    for sk, reg in sorted(items.items()):
        if sk in taken or not reg.get("parsed_prefix") or reg.get("status") == "FAILED":
            continue
        if not lifecycle.is_loadable(lifecycle.version_status(reg.get("doc_status"))):
            continue
        if str(reg.get("version_id") or "") in gone:
            continue
        try:
            versions.append(version_doc(_clauses(store, str(reg["parsed_prefix"])), reg, sk))
        except NotFoundError:
            complete = False
    return DocInput(doc, pk, versions, items, this_run, complete)


# --- step 7: registry ----------------------------------------------------------------------------


def update_op(
    pk: str, sk: str, values: Mapping[str, Any], remove: Sequence[str] = ()
) -> dict[str, Any]:
    """One TransactWriteItems Update with names for every attribute (no reserved-word trouble)."""
    names: dict[str, str] = {}
    vals: dict[str, Any] = {}
    sets = []
    for i, (k, v) in enumerate(sorted(values.items())):
        names["#s" + str(i)] = k
        vals[":v" + str(i)] = v
        sets.append("#s" + str(i) + " = :v" + str(i))
    expr = "SET " + ", ".join(sets)
    if remove:
        for i, k in enumerate(remove):
            names["#r" + str(i)] = k
        expr += " REMOVE " + ", ".join("#r" + str(i) for i in range(len(remove)))
    body: dict[str, Any] = {
        "Key": {"PK": pk, "SK": sk},
        "UpdateExpression": expr,
        "ExpressionAttributeNames": names,
        "ExpressionAttributeValues": vals,
    }
    return {"Update": body}


def finalize_ops(
    di: DocInput,
    plan: Plan,
    run_id: str,
    now: str,
    verdicts: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> list[dict[str, Any]]:
    """VER items get the confirmed values (+ the Map B verdict `status` / `revision_counts`,
    Q08); LATEST = the final version with the largest version_ord; DOC / LATEST
    `doc_status = withdrawn` when that version is repealed (D-099)."""
    ops = []
    for v in plan.versions:
        if not v.registry_sk:
            continue
        w = plan.vwin[v.version_id]
        values = {
            "version_id": v.version_id,
            "version_ord": version_ord(v.version_id),
            "version_basis": v.version_basis,
            "published_at": v.published_at or "",
            "effective_at": v.effective_at or "",
            "repealed_date": v.repealed_date or "",
            "doc_status": v.doc_status,
            "valid_from": w.valid_from,
            "valid_to": w.valid_to,
            "window_state": w.window_state,
            "parsed_prefix": v.parsed_prefix,
            "parser_version": v.parser_version,
        }
        values.update((verdicts or {}).get(v.registry_sk) or {})
        remove: list[str] = []
        if w.valid_from_basis:
            values["valid_from_basis"] = w.valid_from_basis
        else:
            remove.append("valid_from_basis")
        ops.append(update_op(di.pk, v.registry_sk, values, remove))
    finals = [v for v in plan.finals() if v.registry_sk]
    if finals:
        top = max(finals, key=lambda v: version_ord(v.version_id))
        reg = di.items.get(top.registry_sk, {})
        status = lifecycle.document_status(top.repealed_date)
        latest = {
            "ver_sk": top.registry_sk,
            "version_id": top.version_id,
            "version_ord": version_ord(top.version_id),
            "file_sha": top.file_sha,
            "valid_from": plan.vwin[top.version_id].valid_from,
            "doc_status": status,
            "run_id": run_id,
            "updated_at": now,
        }
        for k in ("content_hash", "etag", "last_modified", "url", "hash_basis"):
            if reg.get(k) not in (None, ""):
                latest[k] = reg[k]
        ops.append(update_op(di.pk, "LATEST", latest))
        ops.append(update_op(di.pk, "DOC", {"doc_status": status}))
    return ops


def write_registry(registry: Registry, ops: Sequence[dict[str, Any]]) -> None:
    for start in range(0, len(ops), TRANSACT_MAX):
        registry.transact(list(ops[start : start + TRANSACT_MAX]))


# --- one document --------------------------------------------------------------------------------


def _fail(state: RunState, doc_id: str, reason: str) -> None:
    state.summary["failed_docs"].append({"doc_id": doc_id, "reason": reason[:500]})


GUARD_KIND = "guardrails"  # Q09: review lines of rqa-guard-lambda (Guardrails G3)


def kb_held(reviews: Sequence[Mapping[str, Any]]) -> list[str]:
    """clause_ver_ids Guardrails G3 kept out of the KB (its `guardrails` review lines)."""
    return sorted(
        {
            str(r["clause_ver_id"])
            for r in reviews
            if r.get("kind") == GUARD_KIND and r.get("clause_ver_id")
        }
    )


def _count_kinds(state: RunState, reviews: Sequence[Mapping[str, Any]]) -> None:
    kinds = state.summary["review_kinds"]
    for r in reviews:
        kinds[str(r.get("kind"))] = kinds.get(str(r.get("kind")), 0) + 1


def _prev_final(plan: Plan, version_id: str) -> Optional[str]:
    finals = [v.version_id for v in plan.finals()]
    if version_id not in finals:
        return None
    i = finals.index(version_id)
    return finals[i - 1] if i > 0 else None


def invalidate_whole_document(
    args: Args, deps: Deps, state: RunState, di: DocInput, invalid: Sequence[str]
) -> Outcome:
    """Every loadable version of the document is invalid: mark them, close what is left of the
    document (meta.clause, kg), set DOC / LATEST `doc_status = invalid`; curated deletes all."""
    doc_id = di.doc.doc_id
    with deps.sql.transaction() as tx:
        marked = INV.mark(tx, doc_id, invalid, args.run_id)
        closed = A.close_graph(tx, doc_id, args.run_id)
    now = deps.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    ops = [update_op(di.pk, "DOC", {"doc_status": INV.INVALID})]
    if deps.registry.get(di.pk, "LATEST") is not None:
        ops.append(
            update_op(
                di.pk,
                "LATEST",
                {"doc_status": INV.INVALID, "run_id": args.run_id, "updated_at": now},
            )
        )
    write_registry(deps.registry, ops)
    s = state.summary
    s["n_clauses_invalidated"] += marked.meta
    s["n_closed_nodes"] += closed["node"]
    s["n_closed_edges"] += closed["edge"]
    s["invalidated"].append(
        {
            "doc_id": doc_id,
            "versions": list(invalid),
            "meta": marked.meta,
            "nodes": marked.nodes,
            "edges": marked.edges,
        }
    )
    return Outcome(doc_id, di.pk, [], False, list(invalid), [])


def kg_step(
    ctx: KL.KgContext,
    sql: Sql,
    state: RunState,
    plan: Plan,
    lists: D.DocLists,
    reviews: list[dict[str, Any]],
    run_id: str,
) -> None:
    """Q10 rows + TBox gate of one document (glue/kg_load.py); violations hold it back."""
    extra = KL.extend(ctx, plan, lists, sql, run_id)
    lists.tbox.extend(extra.violations)
    reviews.extend(extra.reviews)
    s = state.summary
    s.setdefault("kg_warnings", []).extend(extra.warnings)
    s.setdefault("kg_skipped", []).extend(extra.skipped)
    s.setdefault("vocab_queue", []).extend(extra.queue)
    counts = s.setdefault("kg_edges", {})
    for label, n in extra.counts.items():
        counts[label] = counts.get(label, 0) + n


def abox_document(
    args: Args,
    deps: Deps,
    state: RunState,
    summaries: Sequence[Mapping[str, Any]],
    item: Optional[Mapping[str, Any]],
    *,
    source: Optional[str] = None,
    doc_id: Optional[str] = None,
) -> Optional[tuple[Outcome, Optional[Plan], list[C.CuratedFile]]]:
    """Steps 2~6 of one document (+ Map B rows, + invalidation, Q09). None = held back, failed
    or a dry run. A whole-document invalidation returns no plan and no files."""
    run_id = args.run_id
    if summaries:
        doc_id = str(summaries[0]["doc_id"])
    invalid = sorted({i.version_id for i in state.invalid.get(str(doc_id), [])})
    di = doc_input(
        deps.store, deps.registry, summaries, item, source=source, doc_id=doc_id, exclude=invalid
    )
    doc_id = di.doc.doc_id
    if not di.versions:
        if not invalid or args.dry_run:
            if args.dry_run:
                state.plan[doc_id] = {"invalidate_all": invalid}
            return None
        return invalidate_whole_document(args, deps, state, di, invalid), None, []
    plan = plan_document(di.doc, di.versions)
    raw_changes = state.changes.pop(doc_id, None)
    staged = CH.parse_doc(raw_changes, run_id) if raw_changes is not None else None
    links = CH.links(plan, staged, CH.stored_rows(deps.sql, doc_id))
    reviews = state.reviews.pop(doc_id, [])
    held_kb = kb_held(reviews)
    lists = D.build_lists(plan, run_id, deps.stability, deps.limits, links, held_kb)
    if deps.kg is not None:
        kg_step(deps.kg, deps.sql, state, plan, lists, reviews, run_id)
    if lists.problems:
        _fail(state, doc_id, "invariants: " + "; ".join(lists.problems))
        state.reviews.setdefault(doc_id, []).extend(reviews)
        return None
    if lists.tbox:
        _fail(state, doc_id, "tbox_violation: " + "; ".join(lists.tbox))
        reviews.append(
            D.review_line(
                kind="tbox_violation",
                reason="minimum_check",
                run_id=run_id,
                doc_id=doc_id,
                target=doc_id,
                evidence="; ".join(lists.tbox)[:1000],
            )
        )
        state.reviews.setdefault(doc_id, []).extend(reviews)
        return None
    diff = D.diff_document(deps.sql, lists, deps.limits)
    guard_reason = None
    if diff.guard and invalid and di.complete:
        diff.guard = False  # an invalidation closes on purpose; the run gates still apply (D-076)
    if diff.guard:
        guard_reason = "close_guard"
        reviews.append(
            D.review_line(
                kind="rules_mismatch",
                reason="close_guard",
                run_id=run_id,
                doc_id=doc_id,
                target=doc_id,
                evidence="meta "
                + str(len(diff.invalidate))
                + "/"
                + str(diff.current)
                + ", graph "
                + str(len(diff.closed_nodes) + len(diff.closed_edges))
                + "/"
                + str(diff.graph_current),
            )
        )
    elif not di.complete:
        guard_reason = "clauses_unreadable"
        diff.guard = True
    verdicts = CH.verdicts(plan, staged, di.items)
    if args.dry_run:
        to_write, to_delete, unchanged_files = C.diff_files(deps.store, doc_id, lists.files)
        state.plan[doc_id] = {
            "upsert": len(diff.changed),
            "unchanged": diff.unchanged,
            "closed": {
                "clauses": 0 if diff.guard else len(diff.invalidate),
                "nodes": 0 if diff.guard else len(diff.closed_nodes),
                "edges": 0 if diff.guard else len(diff.closed_edges),
            },
            "kb_write": len(to_write),
            "kb_delete": 0 if diff.guard else len(to_delete),
            "kb_unchanged": unchanged_files,
            "held": [h for h in state.summary["held"] if h["doc_id"] == doc_id],
            "no_close": guard_reason,
            "changes": sum(len(p.rows) for p in staged.pairs) if staged else 0,
            "verdicts": {sk: v["status"] for sk, v in sorted(verdicts.items())},
            "invalidate": invalid,
            "kb_held": held_kb,
        }
        return None
    _count_kinds(state, reviews)
    with deps.sql.transaction() as tx:
        wrote = D.write_document(tx, lists, diff, run_id, deps.limits, reviews)
        n_changes = CH.write_changes(tx, staged, doc_id, run_id, deps.limits.batch_rows)
        marked = INV.mark(tx, doc_id, invalid, run_id)
    write_registry(
        deps.registry,
        finalize_ops(di, plan, run_id, deps.now().strftime("%Y-%m-%dT%H:%M:%SZ"), verdicts),
    )
    s = state.summary
    s["n_clauses_upserted"] += wrote.n_upserted
    s["n_nodes"] += len(lists.graph.nodes)
    s["n_edges"] += len(lists.graph.edges)
    s["n_closed_nodes"] += wrote.n_closed_nodes
    s["n_closed_edges"] += wrote.n_closed_edges
    s["n_clauses_invalidated"] += wrote.n_invalidated
    s["n_review"] += wrote.n_review
    s["n_changes"] += n_changes
    if invalid:
        s["invalidated"].append(
            {
                "doc_id": doc_id,
                "versions": invalid,
                "meta": marked.meta,
                "nodes": marked.nodes,
                "edges": marked.edges,
            }
        )
    if held_kb:
        s["kb_held"].append({"doc_id": doc_id, "clauses": held_kb})
    for sk, v in sorted(verdicts.items()):
        version = next(x.version_id for x in plan.versions if x.registry_sk == sk)
        s["revisions"].append(
            {
                "doc_id": doc_id,
                "source": di.doc.source,
                "registry_sk": sk,
                "version_id": version,
                "from_ver": _prev_final(plan, version),
                **v,
            }
        )
    staged_keys = staged.pair_keys() if staged else set()
    wanted = CH.wanted_pairs(plan, di.this_run)
    wanted += [p for p in INV.bridge_pairs(plan, invalid) if p not in wanted]
    for f, t in wanted:
        if (f, t) not in staged_keys:
            s["compare_missing"].append({"doc_id": doc_id, "from_ver": f, "to_ver": t})
    for f, t in CH.stale_pairs(plan, staged):
        s["compare_stale"].append({"doc_id": doc_id, "from_ver": f, "to_ver": t})
    if guard_reason:
        s["no_close"].append({"doc_id": doc_id, "reason": guard_reason})
    outcome = Outcome(doc_id, di.pk, list(di.this_run), diff.guard, invalid, held_kb)
    return outcome, plan, lists.files


def fingerprint(plan: Optional[Plan], files: Sequence[C.CuratedFile]) -> dict[str, Any]:
    """`{file_sha, n_clauses, content_hash}` of one document (07 17 2nd-phase load fingerprint):
    the current final version's file (else the last version's), every clause of the plan and
    the sha256 of its curated/kb/ objects (key + content sha256, sorted). A document left with
    no version (all invalidated, Q09) has an empty file_sha and 0 clauses."""
    lines = sorted(f.key + "\t" + hashlib.sha256(f.data).hexdigest() for f in files)
    top = (plan.current_final() or plan.versions[-1]) if plan and plan.versions else None
    return {
        "file_sha": top.file_sha if top else "",
        "n_clauses": sum(len(v.clauses) for v in plan.versions) if plan else 0,
        "content_hash": hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest(),
    }


def curated_document(
    deps: Deps,
    state: RunState,
    outcome: Outcome,
    plan: Optional[Plan],
    files: Sequence[C.CuratedFile],
) -> None:
    """Step 7 of one document: write its curated/kb/ objects (no deletes when guarded)."""
    written = C.write_files(deps.store, outcome.doc_id, files, delete=not outcome.guard)
    s = state.summary
    s["n_versions"] += len(outcome.this_run)
    s["kb_files_written"] += written.written_txt + written.written_meta
    s["kb_files_deleted"] += written.deleted
    s["kb_changed"] += written.changed
    s["loaded"].extend({"pk": outcome.pk, "sk": sk} for sk in outcome.this_run)
    s["fingerprints"][outcome.doc_id] = fingerprint(plan, files)


def replan(
    deps: Deps, outcome: Outcome, summaries: Sequence[Mapping[str, Any]], item: Any
) -> tuple[Optional[Plan], list[C.CuratedFile]]:
    """The curated stage: the same plan and files from the same inputs (D-129)."""
    di = doc_input(
        deps.store,
        deps.registry,
        summaries,
        item,
        source=outcome.source,
        doc_id=outcome.doc_id,
        exclude=outcome.invalid,
    )
    if di.doc.doc_id != outcome.doc_id:  # pragma: no cover - groups are keyed by doc_id
        raise InvalidError("abox.json and results.json disagree on " + outcome.doc_id)
    if not di.versions:
        if not outcome.invalid:
            raise InvalidError("no loadable version left of " + outcome.doc_id)
        return None, []  # the whole document was invalidated (Q09): every file goes
    plan = plan_document(di.doc, di.versions)
    return plan, D.kb_files(plan, deps.limits, outcome.kb_held)


# --- the run -------------------------------------------------------------------------------------


def empty_summary() -> dict[str, Any]:
    return {
        "n_versions": 0,
        "n_clauses_upserted": 0,
        "n_nodes": 0,
        "n_edges": 0,
        "kb_files_written": 0,
        "kb_files_deleted": 0,
        "kb_changed": 0,
        "n_held": 0,
        "held": [],
        "loaded": [],
        "failed_docs": [],
        "n_closed_nodes": 0,
        "n_closed_edges": 0,
        "n_clauses_invalidated": 0,
        "n_review": 0,
        "n_collect_review": 0,  # Q15: collect review lines offered to review.item (D-170)
        "collect_review_bad": 0,
        "n_changes": 0,
        "revisions": [],
        "compare_missing": [],
        "compare_stale": [],
        "no_close": [],
        "fingerprints": {},
        "header_version": C.HEADER_VERSION,
        # Q09 (07 17)
        "invalidated": [],
        "kb_held": [],
        "review_kinds": {},
        "gate": G.empty_gate(),
        "notice": None,
        "notice_skipped": None,
    }


def _version_ref(r: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "doc_id": r.get("doc_id"),
        "file_sha": r.get("file_sha"),
        "registry_sk": r.get("registry_sk"),
        "version_id": r.get("version_id"),
    }


def group_results(
    args: Args, deps: Deps, state: RunState
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]]:
    """Step 1: loadable versions by document (+ held / failed results noted in the state). A
    document with an invalidation and no version this run gets an empty group (Q09)."""
    results = read_results(deps.store, args.run_id)
    items = manifest_items(deps.store, args.manifest_key)
    state.trigger, invalidations = manifest_meta(deps.store, args.manifest_key)
    state.invalid = INV.by_doc(invalidations)
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in results:
        if is_held(r):
            state.summary["held"].append(dict(_version_ref(r), reason=HELD_KIND))
        elif r.get("status") == "failed":
            doc_id = str(r.get("doc_id") or "")
            state.reviews.setdefault(doc_id, []).append(
                D.review_line(
                    kind="parse_below",
                    reason="parse_failed",
                    run_id=args.run_id,
                    doc_id=doc_id or None,
                    target=doc_id + "#" + str(r.get("file_sha") or ""),
                    source_url=_opt((items.get(doc_id) or {}).get("url")),
                    payload={"file_sha": r.get("file_sha"), "status": "failed"},
                )
            )
        elif is_loadable(r):
            groups.setdefault(str(r["doc_id"]), []).append(r)
    for doc_id in state.invalid:
        groups.setdefault(doc_id, [])
    state.summary["n_held"] = len(state.summary["held"])
    return groups, items


def abox_key(run_id: str) -> str:
    return s3keys.staging_prefix("load", run_id) + "abox.json"


def finish_abox(args: Args, deps: Deps, state: RunState) -> None:
    """Leftover review lines (documents that did not load) + the graph shrink guard +
    `kg/presence.json` (a held run keeps the stored file, Q09)."""
    leftover = [ln for lines in state.reviews.values() for ln in lines]
    if leftover:
        _count_kinds(state, leftover)
        with deps.sql.transaction() as tx:
            state.summary["n_review"] += D.insert_reviews(tx, leftover, deps.limits.batch_rows)
    collect_lines, bad = read_collect_reviews(deps.store)  # Q15 (D-170)
    state.summary["collect_review_bad"] = bad
    state.summary["n_collect_review"] = len(collect_lines)
    if collect_lines:
        with deps.sql.transaction() as tx:
            D.insert_reviews(tx, collect_lines, deps.limits.batch_rows)
    gate = state.summary["gate"] = G.empty_gate(args.allow_shrink)
    # Q10 (08 11.2): every label and the Q10 keys when the KG context is loaded
    build = A.presence if deps.kg is None else KL.presence
    current = build(deps.sql, args.run_id, deps.now())
    if G.graph_gate(gate, G.stored_presence(deps.store), current, deps.graph_rule):
        _put_json(deps.store, s3keys.PRESENCE_KEY, current)
    if deps.kg is None:
        return
    queue = state.summary.get("vocab_queue") or []
    if queue:
        try:
            old = deps.store.get(s3keys.VOCAB_QUEUE_KEY)
        except NotFoundError:
            old = b""
        body = KL.merge_queue(old, queue)
        deps.store.put(s3keys.VOCAB_QUEUE_KEY, body, content_type="application/x-ndjson")
    if args.export:
        prefix = s3keys.kg_export_prefix(args.run_id)
        for name, body in KL.export_rows(deps.sql).items():
            deps.store.put(prefix + name + ".jsonl", body, content_type="application/x-ndjson")


def finish(args: Args, deps: Deps, state: RunState) -> dict[str, Any]:
    """The KB count gate + the revision notice, then summary.json (07 17, Q09)."""
    s = state.summary
    s["failed_docs"].sort(key=lambda d: str(d["doc_id"]))
    gate = s.get("gate") or G.empty_gate(args.allow_shrink)
    gate["allow_shrink"] = args.allow_shrink or gate.get("allow_shrink")
    prev = G.previous_summary(deps.store, deps.registry, args.run_id)
    s["gate"] = G.kb_gate(gate, G.kb_counts(deps.sql), G.kb_baseline(prev), deps.kb_rule)
    notice, skipped = N.build(
        run_id=args.run_id,
        trigger=state.trigger,
        revisions=s["revisions"],
        loaded=s["loaded"],
        review_kinds=s["review_kinds"],
        registry=deps.registry,
        sql=deps.sql,
        limits=deps.notice_limits,
    )
    s["notice"], s["notice_skipped"] = notice, skipped
    _put_json(deps.store, s3keys.staging_prefix("load", args.run_id) + "summary.json", s)
    return s


def run(args: Args, deps: Deps) -> dict[str, Any]:
    """The job of `args.stage`; returns summary.json (abox.json for abox, plan.json on a dry
    run)."""
    if args.stage == "curated":
        return run_curated(args, deps)
    if args.stage == "propose":
        return run_propose(args, deps)
    state = RunState(summary=empty_summary(), reviews=read_reviews(deps.store, args.run_id))
    state.changes = CH.read_changes(deps.store, args.run_id)
    groups, items = group_results(args, deps, state)
    handed: list[dict[str, Any]] = []
    for doc_id in sorted(groups):
        try:
            source = state.invalid[doc_id][0].source if doc_id in state.invalid else None
            done = abox_document(
                args, deps, state, groups[doc_id], items.get(doc_id), source=source, doc_id=doc_id
            )
            if done is None:
                continue
            outcome, plan, files = done
            if args.stage == "abox":
                handed.append(outcome.to_json())
            else:
                curated_document(deps, state, outcome, plan, files)
        except Exception as e:  # one document fails, the run goes on (07 9)
            _fail(state, doc_id, type(e).__name__ + ": " + str(e))
    if args.dry_run:
        out = {"run_id": args.run_id, "docs": state.plan, "held": state.summary["held"]}
        _put_json(deps.store, s3keys.staging_prefix("load", args.run_id) + "plan.json", out)
        return out
    finish_abox(args, deps, state)
    if args.stage == "abox":
        out = {"run_id": args.run_id, "summary": state.summary, "docs": handed}
        _put_json(deps.store, abox_key(args.run_id), out)
        return out
    return finish(args, deps, state)


def run_propose(args: Args, deps: Deps) -> dict[str, Any]:
    """kg-propose (Q10 U3): ABOUT verdicts of the `--doc_ids` documents of this run."""
    if not args.doc_ids:
        out = {"run_id": args.run_id, "doc_ids": [], "skipped": "no --doc_ids"}
        _put_json(deps.store, KP.summary_key(args.run_id), out)
        return out
    if deps.kg is None or deps.llm is None:
        raise ConfigError("--stage propose needs the kg context and an LLM")
    state = RunState(summary=empty_summary())
    groups, items = group_results(args, deps, state)
    plans = []
    for doc_id in sorted(set(args.doc_ids) & set(groups)):
        di = doc_input(deps.store, deps.registry, groups[doc_id], items.get(doc_id))
        plans.append(plan_document(di.doc, di.versions))
    pdeps = KP.ProposeDeps(
        store=deps.store,
        sql=deps.sql,
        llm=deps.llm,
        tbox=deps.kg.tbox,
        limits=KP.ProposeLimits.from_thresholds(config.thresholds()),
        model=deps.propose_model,
    )
    reviews = read_reviews(deps.store, args.run_id)
    held = {cv for doc_id in args.doc_ids for cv in kb_held(reviews.get(doc_id, []))}
    return KP.run(args.run_id, args.doc_ids, plans, pdeps, held)


def run_curated(args: Args, deps: Deps) -> dict[str, Any]:
    """curated-build: the documents abox handed over, planned again; summary.json at the end."""
    handoff = _json(deps.store, abox_key(args.run_id))
    if handoff.get("run_id") != args.run_id:
        raise InvalidError("abox.json belongs to another run: " + str(handoff.get("run_id")))
    state = RunState(summary=dict(empty_summary(), **handoff["summary"]))
    probe = RunState(summary=empty_summary())
    groups, items = group_results(args, deps, probe)
    state.trigger = probe.trigger
    for raw in handoff.get("docs") or []:
        outcome = Outcome.from_json(raw)
        try:
            if outcome.doc_id not in groups and not outcome.invalid:
                raise NotFoundError("no results of " + outcome.doc_id + " in this run")
            summaries = groups.get(outcome.doc_id, [])
            plan, files = replan(deps, outcome, summaries, items.get(outcome.doc_id))
            curated_document(deps, state, outcome, plan, files)
        except Exception as e:  # one document fails, the run goes on (07 9)
            _fail(state, outcome.doc_id, type(e).__name__ + ": " + str(e))
    return finish(args, deps, state)


def _put_json(store: ObjectStore, key: str, data: Any) -> None:
    body = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    store.put(key, body.encode("utf-8"), content_type="application/json")


def build_deps(args: Args) -> Deps:  # pragma: no cover - real AWS clients (Glue only)
    from rqa_common.adapters.dynamodb import DynamoRegistry
    from rqa_common.adapters.s3 import S3ObjectStore
    from rqa_common.aurora import DataApi

    t = config.thresholds()
    sql = DataApi(
        args.cluster_arn, args.secret_arn, resume_retries=t.get_int("aurora.resume_retries")
    )
    llm = None
    if args.stage == "propose" and args.doc_ids:
        from rqa_common.adapters.bedrock import BedrockLLM

        llm = BedrockLLM()
    return Deps(
        store=S3ObjectStore(bucket=args.data_bucket),
        registry=DynamoRegistry(table=args.registry_table),
        sql=sql,
        limits=D.LoadLimits.from_thresholds(t),
        stability=key_stability_rules(),
        kb_rule=G.ShrinkRule(
            t.get_float("load.shrink_ratio_max"), t.get_int("load.shrink_floor_rows")
        ),
        graph_rule=G.ShrinkRule(
            t.get_float("kg.shrink_ratio_max"), t.get_int("kg.shrink_floor_rows")
        ),
        notice_limits=N.NoticeLimits(
            t.get_int("ingest.notice_max_chars"), t.get_int("ingest.notice_summary_chars")
        ),
        kg=None if args.stage == "curated" else KL.KgContext.from_bundle(),
        llm=llm,
        propose_model=KP.model_id,
    )


def main(argv: Optional[Sequence[str]] = None, deps: Optional[Deps] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    ensure_bundle_root()
    out = run(args, deps or build_deps(args))
    failed = (out.get("summary") or out).get("failed_docs") or []
    print(json.dumps({"run_id": args.run_id, "stage": args.stage, "failed_docs": len(failed)}))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

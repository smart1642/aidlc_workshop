"""`rqa-guard-lambda`: load Guardrails G3 (07-parse-ingest-kb.md 17.3, PI-11, Q09): one document.

Event (built by `GuardMap` of the ingest state machine, after Map B):

    {"doc_id": "KGT-A", "source": "MFDS", "ingest_run_id": "ingest-2026-12-10"}

The guardrail `rqa-ingest-guard` (prompt attack filter only, Standard tier) checks the clause
texts of this run's loadable versions of the document, by the version's `trust`:

- `api_official`: not checked
- `web_official`: one call per batch of consecutive clauses (`ingest.guard_batch_chars`)
- `untrusted`: one call per clause
(a text longer than the batch is checked in parts; any part that trips holds the clause).

A batch the guardrail stops, a batch whose call fails after one retry (fail closed) and the
clauses past `ingest.guard_max_calls` are held: one `guardrails` review line per clause in
`staging/review/run_id={run}/{doc_id}.guard.jsonl` (reason `prompt_attack` · `guard_error` ·
`guard_budget`). abox-load inserts the lines and leaves those clauses out of curated/kb/ (they
stay in meta.clause and kg); the rest of the document loads.

No guardrail configured (`RQA_INGEST_GUARD_ID` empty, feature `ingest_guard` off) -> `off`.
The version list is the load's own (glue/load.py `doc_input`); no Aurora, no registry writes.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from glue import doc_load as D
from glue import load as L
from rqa_common import ports, s3keys
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, RqaError, from_boto

KIND = "guardrails"
SKIP_TRUST = "api_official"
PER_CLAUSE_TRUST = "untrusted"
INTERVENED = "GUARDRAIL_INTERVENED"


class Guard(Protocol):
    def intervened(self, text: str) -> bool:
        """True when the guardrail stops the text (raises an RqaError when the call fails)."""
        ...


class BedrockGuard:
    """ApplyGuardrail on `rqa-ingest-guard` (source INPUT: the prompt attack filter reads input)."""

    def __init__(self, guard_id: str, version: str, client: Any = None) -> None:
        self.guard_id = guard_id
        self.version = version
        self._client = client

    def _get(self) -> Any:  # pragma: no cover - boto3
        if self._client is None:
            import boto3

            self._client = boto3.client("bedrock-runtime")
        return self._client

    def intervened(self, text: str) -> bool:
        try:
            out = self._get().apply_guardrail(
                guardrailIdentifier=self.guard_id,
                guardrailVersion=self.version,
                source="INPUT",
                content=[{"text": {"text": text}}],
            )
        except Exception as e:  # botocore errors -> rqa errors (code only, no text)
            raise from_boto(e) from e
        return str(out.get("action")) == INTERVENED


@dataclass(frozen=True)
class Limits:
    batch_chars: int = 20000
    max_calls: int = 200

    @classmethod
    def from_thresholds(cls, t: Mapping[str, Any]) -> Limits:
        return cls(int(t["ingest.guard_batch_chars"]), int(t["ingest.guard_max_calls"]))


@dataclass
class Deps:
    store: ports.ObjectStore
    registry: ports.Registry
    guard: Guard | None
    limits: Limits = field(default_factory=Limits)
    sleep: Callable[[float], None] = time.sleep


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.object_store is None or rt.registry is None:
        raise ConfigError("the runtime profile needs object_store and registry adapters")
    guard_id = os.environ.get("RQA_INGEST_GUARD_ID", "").strip()
    version = os.environ.get("RQA_INGEST_GUARD_VERSION", "").strip() or "DRAFT"
    return Deps(
        store=rt.object_store,
        registry=rt.registry,
        guard=BedrockGuard(guard_id, version) if guard_id else None,
        limits=Limits.from_thresholds(thresholds()),
    )


def parts(text: str, size: int) -> list[str]:
    """The text in pieces of at most `size` characters (one piece when it fits)."""
    return [text[i : i + size] for i in range(0, len(text), size)] or [""]


def batches(clauses: Sequence[Mapping[str, Any]], trust: str, size: int) -> list[list[int]]:
    """Clause positions per call: one each (`untrusted`) or consecutive ones up to `size`."""
    if trust == PER_CLAUSE_TRUST:
        return [[i] for i in range(len(clauses))]
    out: list[list[int]] = []
    used = 0
    for i, c in enumerate(clauses):
        n = len(str(c.get("text") or ""))
        if out and used + n <= size:
            out[-1].append(i)
            used += n
        else:
            out.append([i])
            used = n
    return out


@dataclass
class DocGuard:
    run_id: str
    doc_id: str
    deps: Deps
    calls: int = 0
    held: dict[str, str] = field(default_factory=dict)  # clause_ver_id -> reason

    def _call(self, text: str) -> bool:
        guard = self.deps.guard
        if guard is None:  # pragma: no cover - run() returns `off` before
            raise ConfigError("no guardrail configured")
        self.calls += 1
        try:
            return guard.intervened(text)
        except RqaError as e:
            if not e.retryable:
                raise
            self.deps.sleep(1.0)
            self.calls += 1
            return guard.intervened(text)

    def check(self, texts: Sequence[str]) -> str | None:
        """None = passed; else the hold reason of the batch."""
        for text in texts:
            for piece in parts(text, self.deps.limits.batch_chars):
                if self.calls >= self.deps.limits.max_calls:
                    return "guard_budget"
                try:
                    if self._call(piece):
                        return "prompt_attack"
                except RqaError:
                    return "guard_error"
        return None

    def version(self, clauses: Sequence[Mapping[str, Any]], trust: str) -> None:
        if trust == SKIP_TRUST:
            return
        for batch in batches(clauses, trust, self.deps.limits.batch_chars):
            if trust == PER_CLAUSE_TRUST or len(batch) == 1:
                texts = [str(clauses[batch[0]].get("text") or "")]
            else:
                texts = ["\n\n".join(str(clauses[i].get("text") or "") for i in batch)]
            reason = self.check(texts)
            if reason:
                for i in batch:
                    self.held[str(clauses[i]["clause_ver_id"])] = reason


def review_lines(dg: DocGuard, trust_of: Mapping[str, str]) -> list[dict[str, Any]]:
    out = []
    for cvid, reason in sorted(dg.held.items()):
        line = D.review_line(
            kind=KIND,
            reason=reason,
            run_id=dg.run_id,
            doc_id=dg.doc_id,
            version_id=cvid.rsplit("@", 1)[1],
            target=cvid,
            payload={"trust": trust_of.get(cvid)},
        )
        line["clause_ver_id"] = cvid
        out.append(line)
    return out


def review_key(run_id: str, doc_id: str) -> str:
    return s3keys.staging_prefix("review", run_id) + doc_id + ".guard.jsonl"


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    run_id = str(event.get("ingest_run_id") or "")
    doc_id = str(event.get("doc_id") or "")
    s3keys.staging_prefix("review", run_id)  # checks the run_id
    if not doc_id or "/" in doc_id or ".." in doc_id:
        raise InvalidError("doc_id is required and has no path parts: " + repr(doc_id))
    if deps.guard is None:
        return {"doc_id": doc_id, "status": "off", "calls": 0, "held": 0}
    summaries = [
        r
        for r in L.read_results(deps.store, run_id)
        if r.get("doc_id") == doc_id and L.is_loadable(r)
    ]
    if not summaries:
        return {"doc_id": doc_id, "status": "skipped", "calls": 0, "held": 0}
    di = L.doc_input(deps.store, deps.registry, summaries, None)
    dg = DocGuard(run_id, doc_id, deps)
    trust_of: dict[str, str] = {}
    fresh = {str(s.get("file_sha")) for s in summaries}
    for v in di.versions:
        if v.file_sha not in fresh:
            continue  # older versions were checked when they came in
        for c in v.clauses:
            trust_of[str(c["clause_ver_id"])] = v.trust
        dg.version(v.clauses, v.trust)
    lines = review_lines(dg, trust_of)
    if lines:
        body = "".join(json.dumps(ln, ensure_ascii=False, sort_keys=True) + "\n" for ln in lines)
        deps.store.put(
            review_key(run_id, doc_id), body.encode("utf-8"), content_type="application/x-ndjson"
        )
    return {"doc_id": doc_id, "status": "ok", "calls": dg.calls, "held": len(lines)}


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

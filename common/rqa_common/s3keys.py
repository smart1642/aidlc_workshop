"""S3 key builders (04-data-model.md 2, received 03 1). Keys must match those paths to the letter.

One bucket `rqa-data-{account}`; prefixes split the stages. Every builder checks its ID inputs
with rqa_common.ids so a malformed key never reaches S3.
"""

from __future__ import annotations

import re

from rqa_common import ids
from rqa_common.errors import InvalidError

PRESENCE_KEY = "kg/presence.json"
# Q10 (05-contracts.md 10.2, 08-graph.md 9 · 11.3): name queue, ABOUT files, export.
VOCAB_QUEUE_KEY = "kg/staging/vocab_queue.jsonl"
STAGING_KINDS = ("parse", "review", "change", "crawl", "load")
METADATA_SUFFIX = ".metadata.json"

_EXT_RE = re.compile(r"^[a-z0-9]{1,10}$")


def _ext(ext: str) -> str:
    value = ext[1:] if ext.startswith(".") else ext
    if not _EXT_RE.match(value):
        raise InvalidError("invalid file extension: " + repr(ext), hint="lower-case, e.g. pdf")
    return value


def _run_id(run_id: str) -> str:
    """Contract pattern (received 04 1): writers use the narrower ids.RUN_ID_RE."""
    if not isinstance(run_id, str) or not ids.RUN_ID_CONTRACT_RE.match(run_id):
        raise InvalidError("invalid run_id: " + repr(run_id))
    return run_id


def _doc(source: str, doc_id: str, file_sha: str) -> str:
    ids.check("source", source)
    ids.check("doc_id", doc_id)
    ids.check("file_sha", file_sha)
    return source + "/" + doc_id + "/" + file_sha


def raw_key(source: str, doc_id: str, file_sha: str, ext: str) -> str:
    """`raw/{source}/{doc_id}/{file_sha}.{ext}`."""
    return "raw/" + _doc(source, doc_id, file_sha) + "." + _ext(ext)


def raw_meta_key(source: str, doc_id: str, file_sha: str) -> str:
    """`raw/{source}/{doc_id}/{file_sha}.meta.json`."""
    return "raw/" + _doc(source, doc_id, file_sha) + ".meta.json"


def review_same_label_key(run_id: str, source: str, doc_id: str, file_sha: str, ext: str) -> str:
    """`review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` (Q02, D-073)."""
    return (
        "review/same_label/run_id="
        + _run_id(run_id)
        + "/"
        + _doc(source, doc_id, file_sha)
        + "."
        + _ext(ext)
    )


def review_same_label_meta_key(run_id: str, source: str, doc_id: str, file_sha: str) -> str:
    """The `.meta.json` next to a held same-label body (Q02, D-073)."""
    return (
        "review/same_label/run_id=" + _run_id(run_id) + "/" + _doc(source, doc_id, file_sha)
    ) + ".meta.json"


def quarantine_prefix(run_id: str) -> str:
    """`raw/_quarantine/{run_id}/`."""
    return "raw/_quarantine/" + _run_id(run_id) + "/"


def parsed_prefix(source: str, doc_id: str, file_sha: str, parser_version: str) -> str:
    """`parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` (ends with `/`)."""
    ids.check("parser_version", parser_version)
    return "parsed/" + _doc(source, doc_id, file_sha) + "/" + parser_version + "/"


def ocr_key(source: str, doc_id: str, file_sha: str) -> str:
    """[2nd phase, Q06] `parsed/{source}/{doc_id}/{file_sha}/_ocr/textract.json`."""
    return "parsed/" + _doc(source, doc_id, file_sha) + "/_ocr/textract.json"


def manifest_key(run_id: str) -> str:
    """`manifests/{run_id}.json`."""
    return "manifests/" + _run_id(run_id) + ".json"


def staging_prefix(kind: str, run_id: str) -> str:
    """`staging/{kind}/run_id={run_id}/`, kind in parse, review, change, crawl, load."""
    if kind not in STAGING_KINDS:
        raise InvalidError("invalid staging kind: " + repr(kind), hint=", ".join(STAGING_KINDS))
    return "staging/" + kind + "/run_id=" + _run_id(run_id) + "/"


def kg_proposals_key(run_id: str) -> str:
    """`kg/proposals/run_id={run_id}/about.jsonl` (kg-propose proposals)."""
    return "kg/proposals/run_id=" + _run_id(run_id) + "/about.jsonl"


def kg_judgement_key(run_id: str) -> str:
    """`kg/judgement/run_id={run_id}.jsonl` (copy of the kg.judgement rows of a run)."""
    return "kg/judgement/run_id=" + _run_id(run_id) + ".jsonl"


def kg_export_prefix(run_id: str) -> str:
    """`kg/export/run_id={run_id}/` (nodes.jsonl · edges.jsonl · judgement.jsonl)."""
    return "kg/export/run_id=" + _run_id(run_id) + "/"


def kg_sample_key(label: str, run_id: str) -> str:
    """`kg/staging/samples/{label}_{run_id}.csv` (08 13.2 sample for a person, not committed)."""
    if label not in ("REFERENCES", "ABOUT", "EQUIVALENT_TO"):
        raise InvalidError("invalid sample label: " + repr(label))
    return "kg/staging/samples/" + label + "_" + _run_id(run_id) + ".csv"


def curated_key(doc_id: str, clause_ver_id: str, piece_no: int, n_pieces: int) -> str:
    """`curated/kb/{doc_id}/{file_stem}.txt`; `#p{n}` only when the clause is split."""
    ids.check("doc_id", doc_id)
    clause_key, _ = ids.split_clause_ver_id(clause_ver_id)
    if ids.split_clause_key(clause_key)[1] != doc_id:
        raise InvalidError("clause_ver_id does not belong to doc_id " + repr(doc_id))
    if (
        isinstance(n_pieces, bool)
        or isinstance(piece_no, bool)
        or n_pieces < 1
        or not 1 <= piece_no <= n_pieces
    ):
        raise InvalidError("piece_no must be 1..n_pieces: " + repr(piece_no) + "/" + repr(n_pieces))
    stem = ids.safe_name(clause_ver_id)
    if n_pieces > 1:
        stem += "#p" + str(piece_no)
    return "curated/kb/" + doc_id + "/" + stem + ".txt"


def curated_meta_key(curated_key: str) -> str:
    """The KB sidecar of `X.txt` is `X.txt.metadata.json`.

    TODO(확인 필요): Bedrock KB S3 data source naming `{file name}.metadata.json` is to be checked
    against the KB documentation at the P05 deploy (04-data-model.md 2).
    """
    if not curated_key.startswith("curated/kb/") or not curated_key.endswith(".txt"):
        raise InvalidError("not a curated key: " + repr(curated_key))
    return curated_key + METADATA_SUFFIX

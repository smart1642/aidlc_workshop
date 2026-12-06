"""Contract models: one Pydantic model per contract (05-contracts.md 1.1, received 12 #9).

The source is contracts/*.schema.json; tests/unit/contracts checks the four rules of D-026:
examples pass the schema, examples parse into these models, `dump()` output passes the schema,
and property names / required lists / enum values are the same.

Reader rules (D-074): unknown fields are ignored (`extra="ignore"`) and enum fields are plain
strings, so an unknown enum value never fails a read. The allowed values live in
rqa_common.enums and are attached as `EnumRef` metadata; writers validate against the schema.
`schema_version` follows `^1\\.[0-9]+$`; readers accept every `1.x`.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Literal, Optional, TypeVar, Union

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from rqa_common.enums import (
    AbortReason,
    ApiKind,
    AsOfSource,
    BlockAdapter,
    BlockType,
    CannotAnswerReason,
    ChangeClass,
    CheckNeeded,
    ClauseMethod,
    CollectorStage,
    CollectStatus,
    Cycle,
    DateBasis,
    DateFieldName,
    DatePick,
    DateWhere,
    DocRowStatus,
    DocStatus,
    DocType,
    EdgeDirection,
    EnvelopeStatus,
    ErrorCode,
    HashBasis,
    HashMode,
    KeyStability,
    Kind,
    Lang,
    ManifestAction,
    ManifestChangeType,
    NoticeReason,
    NumberSequence,
    PairMethod,
    QuestionType,
    ReportVerdict,
    SameLabelPolicy,
    ScoreSource,
    SearchMatch,
    SourceFormat,
    StageNode,
    StageStatus,
    StepChangeType,
    Trigger,
    Trust,
    VersionBasis,
    WindowState,
)
from rqa_common.errors import InvalidError

SCHEMA_VERSION = "1.0"
SCHEMA_VERSION_PATTERN = r"^1\.[0-9]+$"
# Current version per schema file (`x-schema-version`, 05-contracts.md 1.1). A file without the
# key is at SCHEMA_VERSION. Writers write this value; readers accept every 1.x.
SCHEMA_VERSIONS: dict[str, str] = {
    "manifest.schema.json": "1.1",
    "sources.schema.json": "1.2",
    "sse_events.schema.json": "1.1",
    "tool_outputs/search_clauses.schema.json": "1.2",
    "tool_outputs/get_clause.schema.json": "1.1",
    "tool_outputs/revision_chain.schema.json": "1.1",
    "kb_metadata.schema.json": "1.1",
    "clauses.schema.json": "1.1",
    "report.schema.json": "1.1",
    "clause_rules.schema.json": "1.1",
}
MANIFEST_SCHEMA_VERSION = SCHEMA_VERSIONS["manifest.schema.json"]


def schema_version_of(schema_file: str) -> str:
    """Current `schema_version` of a contract file (relative to contracts/)."""
    return SCHEMA_VERSIONS.get(schema_file, SCHEMA_VERSION)


class EnumRef:
    """Metadata: the str Enum that holds the allowed values of a string field.

    `empty=True` means the contract also allows "" (the source left it empty).
    """

    def __init__(self, enum: type[Enum], *, empty: bool = False) -> None:
        self.enum = enum
        self.empty = empty

    def __repr__(self) -> str:
        return "EnumRef(" + self.enum.__name__ + (", empty=True" if self.empty else "") + ")"


class Contract(BaseModel):
    """Base of every contract model: tolerant reader, schema-shaped writer."""

    model_config = ConfigDict(extra="ignore")

    def dump(self) -> dict[str, Any]:
        """JSON-ready dict with only the fields that were set (explicit nulls are kept)."""
        return self.model_dump(mode="json", exclude_unset=True)


SchemaVersion = Annotated[str, Field(pattern=SCHEMA_VERSION_PATTERN)]
C = TypeVar("C", bound=Contract)

# --- manifest -----------------------------------------------------------------------------------


class ManifestItem(Contract):
    source: str
    doc_id: str
    url: Optional[str] = None
    s3_key: str
    meta_key: Optional[str] = None
    mime: Optional[str] = None
    file_sha: str
    content_hash: Optional[str] = None
    prev_content_hash: Optional[str] = None
    change_type: Optional[Annotated[str, EnumRef(ManifestChangeType)]] = None
    version_id_provisional: Optional[str] = None
    version_basis_provisional: Optional[Annotated[str, EnumRef(VersionBasis)]] = None
    action: Annotated[str, EnumRef(ManifestAction)]
    doc_status: Optional[Annotated[str, EnumRef(DocStatus)]] = None
    needs_ocr: Optional[bool] = None
    ai_assisted: Optional[bool] = None
    force_reprocess: Optional[bool] = None
    version_id: Optional[str] = None
    reason: Optional[str] = None
    kind: Optional[Annotated[str, EnumRef(Kind)]] = None
    trust: Optional[Annotated[str, EnumRef(Trust)]] = None
    status: Optional[str] = None
    # 1.1 (P02, D-102): document facts for the load, also for rows without a document row
    title: Optional[str] = None
    doc_type: Optional[Annotated[str, EnumRef(DocType)]] = None
    lang: Optional[Annotated[str, EnumRef(Lang)]] = None
    issuer: Optional[str] = None


class Manifest(Contract):
    schema_version: SchemaVersion
    run_id: str
    trigger: Annotated[str, EnumRef(Trigger)]
    target_account: Optional[str] = None
    created_at: Optional[str] = None
    items: list[ManifestItem]


# --- blocks -------------------------------------------------------------------------------------


class BlockSrc(Contract):
    adapter: Optional[Annotated[str, EnumRef(BlockAdapter)]] = None
    ref: Optional[str] = None


class Block(Contract):
    block_id: str
    type: Annotated[str, EnumRef(BlockType)]
    text: str
    level: Optional[int] = None
    number_label: Optional[str] = None
    page: Optional[int] = None
    table: Optional[str] = None
    src: Optional[BlockSrc] = None
    ocr_conf: Optional[float] = None


class BlocksFile(Contract):
    schema_version: SchemaVersion
    source: Optional[str] = None
    doc_id: str
    file_sha: str
    parser_version: str
    blocks: list[Block]


# --- clauses ------------------------------------------------------------------------------------


class Clause(Contract):
    clause_key: str
    clause_ver_id: str
    source: str
    doc_id: str
    version_id: str
    version_basis: Annotated[str, EnumRef(VersionBasis)]
    published_at: Optional[str] = None
    effective_at: Optional[str] = None
    effective_override: Optional[str] = None
    section_path: list[str]
    number: Optional[str] = None
    text: str
    text_sha: str
    tables: Optional[list[str]] = None
    lang: Optional[Annotated[str, EnumRef(Lang)]] = None
    page: Optional[int] = None
    file_sha: str
    parser_version: str
    is_deleted: Optional[bool] = None
    rules_reviewed: Optional[bool] = None


class ClausesFile(Contract):
    schema_version: SchemaVersion
    source: Optional[str] = None
    doc_id: str
    version_id: str
    file_sha: str
    parser_version: str
    method: Optional[Annotated[str, EnumRef(ClauseMethod)]] = None
    clauses: list[Clause]


# --- report -------------------------------------------------------------------------------------


class ReportNumbering(Contract):
    skipped: Optional[int] = None
    duplicated: Optional[int] = None


class ReportCoverage(Contract):
    pages_low: Optional[list[int]] = None
    missing: int
    moved: Optional[int] = None
    known: Optional[int] = None


class ReportLength(Contract):
    median_tokens: Optional[float] = None
    p95_tokens: Optional[float] = None
    pieces: Optional[int] = None


class ReportTables(Contract):
    count: Optional[int] = None
    merged: Optional[int] = None
    row_col_mismatch: Optional[int] = None


class ReportComparedTable(Contract):
    found: Optional[bool] = None
    blocks: Optional[int] = None
    article_lines: Optional[int] = None
    diff_lines: Optional[int] = None


class ReportSchemaOk(Contract):
    blocks: Optional[bool] = None
    clauses: Optional[bool] = None


class Report(Contract):
    schema_version: SchemaVersion
    doc_id: str
    version_id: str
    parser_version: str
    method: Optional[str] = None
    clause_count: int
    expected_clauses: Optional[int] = None
    numbering: Optional[ReportNumbering] = None
    empty_clauses: Optional[int] = None
    coverage: ReportCoverage
    length: Optional[ReportLength] = None
    tables: Optional[ReportTables] = None
    scan_pages: Optional[list[int]] = None
    compared_table: Optional[ReportComparedTable] = None
    schema_ok: ReportSchemaOk
    verdict: Annotated[str, EnumRef(ReportVerdict)]
    review_kinds: Optional[list[str]] = None


# --- collect_result (18 CSV columns in order, then API-only fields) -----------------------------


class CollectResultRow(Contract):
    schema_version: Optional[SchemaVersion] = None
    site_code: str
    url: str
    kind: Annotated[str, EnumRef(Kind)]
    version_name: Optional[str] = None
    enacted_date: Optional[str] = None
    effective_date: Optional[str] = None
    revised_date: Optional[str] = None
    date_basis: Optional[Annotated[str, EnumRef(DateBasis, empty=True)]] = None
    date_snippet: Optional[str] = None
    confidence: Optional[Union[float, str]] = None
    is_current: Optional[bool] = None
    status: Annotated[str, EnumRef(CollectStatus)]
    reason_summary: Optional[str] = None
    reason_quote: Optional[str] = None
    source_url: Optional[str] = None
    check_needed: Annotated[str, EnumRef(CheckNeeded, empty=True)]
    ref_enfc: Optional[str] = None
    diff_vs_ref: Optional[str] = None
    history: Optional[list[Any]] = None


# --- sse_events ---------------------------------------------------------------------------------


class SseFilters(Contract):
    agency: Optional[list[Any]] = None
    doc_type: Optional[list[Any]] = None
    include_draft: Optional[bool] = None


class SseMeta(Contract):
    type: Literal["meta"]
    schema_version: Optional[SchemaVersion] = None
    query_id: str
    as_of: str
    version_basis: Optional[str] = None
    filters: Optional[SseFilters] = None
    as_of_source: Optional[Annotated[str, EnumRef(AsOfSource)]] = None


class SseStage(Contract):
    type: Literal["stage"]
    node: Annotated[str, EnumRef(StageNode)]
    status: Annotated[str, EnumRef(StageStatus)]
    tool_calls: Optional[int] = None


class Citation(Contract):
    n: int
    clause_ver_id: str
    clause_key: str
    version_id: str
    version_label: Optional[str] = None
    valid_from: str
    valid_to: Optional[str] = None
    published_at: Optional[str] = None
    effective_override: Optional[str] = None
    version_basis: Optional[str] = None
    doc_status: str
    source_url: str
    text_sha: str
    trust: Optional[Annotated[str, EnumRef(Trust)]] = None
    quote: Optional[str] = None
    agency: Optional[str] = None
    section_path: Optional[list[str]] = None


class Candidate(Contract):
    clause_ver_id: Optional[str] = None
    title: Optional[str] = None


class SseFinal(Contract):
    type: Literal["final"]
    answer: str
    citations: list[Citation]
    confidence: Optional[float] = None
    low_evidence: Optional[bool] = None
    cannot_answer: bool
    cannot_answer_reason: Optional[Annotated[str, EnumRef(CannotAnswerReason)]] = None
    candidates: Optional[list[Candidate]] = None
    question_type: Optional[Annotated[str, EnumRef(QuestionType)]] = None
    prompt_version: Optional[str] = None


class SseAbort(Contract):
    type: Literal["abort"]
    reason: Annotated[str, EnumRef(AbortReason)]


class SseError(Contract):
    type: Literal["error"]
    code: str
    retryable: bool
    message: Optional[str] = None
    detail: Optional[str] = None


SseEvent = Union[SseMeta, SseStage, SseFinal, SseAbort, SseError]
SSE_EVENT_MODELS: dict[str, type[Contract]] = {
    "meta": SseMeta,
    "stage": SseStage,
    "final": SseFinal,
    "abort": SseAbort,
    "error": SseError,
}


def parse_sse_event(data: dict[str, Any]) -> Optional[Contract]:
    """Read one SSE `data` object. An unknown event type is ignored (None, D-074)."""
    model = SSE_EVENT_MODELS.get(str(data.get("type")))
    if model is None:
        return None
    return parse(model, data)


# --- compose_output -----------------------------------------------------------------------------


class ComposeCitation(Contract):
    n: int
    clause_ver_id: str
    clause_key: Optional[str] = None
    version_id: Optional[str] = None
    valid_from: Optional[str] = None
    published_at: Optional[str] = None
    version_basis: Optional[str] = None
    source_url: Optional[str] = None
    trust: Optional[str] = None
    quote: str


class ComposeOutput(Contract):
    schema_version: Optional[SchemaVersion] = None
    question_type: Annotated[str, EnumRef(QuestionType)]
    answer: str
    citations: list[ComposeCitation]
    confidence: Optional[float] = None
    cannot_answer: bool
    cannot_answer_reason: Optional[Annotated[str, EnumRef(CannotAnswerReason)]]
    prompt_version: str


# --- envelope -----------------------------------------------------------------------------------


class EnvelopeError(Contract):
    code: Annotated[str, EnumRef(ErrorCode)]
    message: str
    retryable: bool
    hint: Optional[str] = None


class Envelope(Contract):
    schema_version: Optional[SchemaVersion] = None
    status: Annotated[str, EnumRef(EnvelopeStatus)]
    request_id: str
    result: Any = None
    error: Optional[EnvelopeError] = None


# --- tool_outputs -------------------------------------------------------------------------------


class SearchClauseItem(Contract):
    clause_ver_id: str
    clause_key: str
    doc_id: Optional[str] = None
    agency: Optional[str] = None
    piece_nos: list[int]
    excerpt: str
    score: float
    score_source: Optional[Annotated[str, EnumRef(ScoreSource)]] = None
    version_id: str
    version_label: Optional[str] = None
    valid_from: str
    valid_to: str
    published_at: Optional[str] = None
    version_basis: str
    window_state: Optional[str] = None
    source_url: str
    trust: Annotated[str, EnumRef(Trust)]
    dup_of: Optional[str] = None
    dup_members: Optional[list[dict[str, Any]]] = None  # Q11 (D-082)
    match: Optional[Annotated[str, EnumRef(SearchMatch)]] = None  # Q11 code channel (D-060)


class Notice(Contract):
    doc_id: str
    doc_status: str
    valid_to: Optional[str]
    replaced_by_doc_id: Optional[str]
    reason: Annotated[str, EnumRef(NoticeReason)]


class SearchClausesResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    as_of: str
    applied_filter: Optional[dict[str, Any]] = None
    queries: Optional[list[str]] = None
    items: list[SearchClauseItem]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None
    rerank_fallback: Optional[bool] = None  # Q11
    notices: Optional[list[Notice]] = None


class ClauseDetail(Contract):
    clause_ver_id: str
    clause_key: str
    doc_id: str
    agency: Optional[str] = None
    section_path: Optional[list[str]] = None
    number: Optional[str] = None
    version_id: str
    version_label: Optional[str] = None
    text: str
    text_html: Optional[str] = None
    text_sha: str
    valid_from: str
    valid_to: str
    published_at: Optional[str] = None
    effective_override: Optional[str] = None
    doc_status: str
    version_basis: str
    window_state: str
    source_url: Optional[str] = None
    file_sha: Optional[str] = None
    trust: Optional[str] = None


class GetClauseResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    found: bool
    clause: Optional[ClauseDetail] = None
    nearest_prior: Optional[dict[str, Any]] = None
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class RevisionStep(Contract):
    clause_ver_id: str
    version_id: str
    version_label: Optional[str] = None
    valid_from: str
    valid_to: str
    published_at: Optional[str] = None
    doc_status: str
    window_state: Optional[str] = None
    text_sha: Optional[str] = None
    change_type: Annotated[str, EnumRef(StepChangeType)]
    change_class: Optional[Annotated[str, EnumRef(ChangeClass)]] = None
    summary: Optional[str] = None
    edge_confidence: Optional[float] = None
    is_current: Optional[bool] = None
    pair_method: Optional[Annotated[str, EnumRef(PairMethod)]] = None
    skipped: Optional[int] = None


class RevisionChainResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    clause_key: str
    steps: list[RevisionStep]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


# --- tool_outputs, the 7 tools of the 2nd phase (05-contracts.md 8.3, Q13) ---------------------


class HistoryVersion(Contract):
    version_id: str
    version_label: Optional[str] = None
    valid_from: str
    valid_to: str
    version_basis: Optional[str] = None
    window_state: Optional[str] = None
    content_hash: Optional[str] = None
    doc_status: str
    substantive: int
    editorial: int
    compared: Optional[bool] = None


class RevisionHistoryResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    doc_id: str
    versions: list[HistoryVersion]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class VersionChange(Contract):
    clause_key: str
    from_key: Optional[str] = None
    from_ver: str
    to_ver: str
    change_type: str
    change_class: Optional[Annotated[str, EnumRef(ChangeClass)]] = None
    match_method: Optional[str] = None
    match_score: Optional[float] = None
    summary: Optional[str] = None
    evidence_from: Optional[str] = None
    evidence_to: Optional[str] = None
    diff: Optional[str] = None


class CompareVersionsResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    clause_key: Optional[str] = None
    doc_id: Optional[str] = None
    from_ver: Optional[str] = None
    to_ver: Optional[str] = None
    changes: list[VersionChange]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class SourceDoc(Contract):
    source: str
    doc_id: str
    title: Optional[str] = None
    latest_version_id: Optional[str] = None
    latest_valid_from: Optional[str] = None
    fetched_at: Optional[str] = None
    status: Optional[str] = None
    replaced_by: Optional[str] = None


class ListSourcesResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    agency: Optional[str] = None
    sources: list[SourceDoc]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class CardEdge(Contract):
    edge: str
    direction: Annotated[str, EnumRef(EdgeDirection)]
    labels: list[str]
    asOf: Optional[str] = None  # the TBox key name


class LabelCard(Contract):
    label: str
    props: list[str]
    edges: list[CardEdge]
    meaning: str
    time_rule: str
    enabled: Optional[bool] = None
    count: Optional[int] = None


class DescribeGraphResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    map: Optional[str] = None
    card: Optional[LabelCard] = None
    run_id: Optional[str] = None
    generated_at: Optional[str] = None
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class AnchorCandidate(Contract):
    node_id: str
    label: str
    name: str
    score: float
    match: Optional[str] = None
    doc_status: Optional[str] = None
    valid_to: Optional[str] = None


class FindAnchorResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    text: Optional[str] = None
    candidates: list[AnchorCandidate]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class GraphNode(Contract):
    id: str
    label: str
    props: dict[str, Any]
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    doc_status: Optional[str] = None


class GraphEdge(Contract):
    id: str
    label: str
    src: str
    dst: str
    confidence: Optional[float]
    evidence: Optional[str]
    draft: bool
    direction: Optional[Annotated[str, EnumRef(EdgeDirection)]] = None
    depth: Optional[int] = None


class GraphNeighborsResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    node_id: str
    as_of: Optional[str] = None
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


class PathEdge(Contract):
    id: str
    label: str
    src: str
    dst: str
    confidence: Optional[float]
    evidence: Optional[str] = None


class GraphPath(Contract):
    route: Optional[int] = None
    nodes: list[GraphNode]
    edges: list[PathEdge]


class TraverseResult(Contract):
    schema_version: Optional[SchemaVersion] = None
    anchor_id: Optional[str] = None
    as_of: Optional[str] = None
    routes: Optional[list[list[str]]] = None
    paths: list[GraphPath]
    not_confirmed: bool
    truncated: Optional[bool] = None
    next_offset: Optional[int] = None


# --- query_plan (09-retrieval-agent.md 4, D-022 · D-061) --------------------------------------


class SubQuestion(Contract):
    text: str
    agency: Optional[str] = None
    as_of: Optional[str] = None


class PlanQueries(Contract):
    ko: str
    en: str


class PlanFilters(Contract):
    as_of: Optional[str] = None
    agency: Optional[list[str]] = None
    doc_type: Optional[list[str]] = None
    include_draft: bool


class QueryPlan(Contract):
    schema_version: Optional[SchemaVersion] = None
    question_type: Annotated[str, EnumRef(QuestionType)]
    sub_questions: list[SubQuestion]
    queries: PlanQueries
    filters: PlanFilters
    clause_refs: list[str]
    out_of_scope: bool


# --- sources (config/sources.yaml, 06-collect-dates.md 3, D-022) ------------------------------
# The schema forbids unknown keys (06 3.1); the loader validates with it before these models.

Format = Annotated[str, EnumRef(SourceFormat)]


class RateLimit(Contract):
    min_interval_s: Optional[float] = None
    max_concurrency: Optional[int] = None
    connect_timeout_s: Optional[int] = None
    per_run_max: Optional[int] = None  # Q04 (1.1)


class Robots(Contract):
    respect: Optional[Literal[True]] = None


class HashCfg(Contract):
    mode: Optional[Annotated[str, EnumRef(HashMode)]] = None
    strip_patterns: Optional[list[str]] = None


class ScanCfg(Contract):
    min_chars_per_page: Optional[int] = None


class UnzipCfg(Contract):
    max_bytes: Optional[int] = None


class MatchCfg(Contract):
    link_pattern: Optional[str] = None
    attach_pattern: Optional[str] = None


class HubCfg(Contract):
    code_pattern: Optional[str] = None
    file_id_pattern: Optional[str] = None


class ParseCfg(Contract):
    method: Optional[Annotated[str, EnumRef(ClauseMethod)]] = None
    header_patterns: Optional[list[str]] = None
    footer_patterns: Optional[list[str]] = None


class ApiCfg(Contract):
    secret: str
    base_url: Optional[str] = None
    kind: Optional[Annotated[str, EnumRef(ApiKind)]] = None


class DateRule(Contract):
    name: Annotated[str, EnumRef(DateFieldName)]
    where: Annotated[str, EnumRef(DateWhere)]
    selector: Optional[str] = None
    label: Optional[str] = None
    regex: Optional[str] = None
    field: Optional[str] = None
    format: Optional[str] = None
    pick: Optional[Annotated[str, EnumRef(DatePick)]] = None
    basis: Annotated[str, EnumRef(DateBasis)]


class DateRules(Contract):
    approved: bool
    approved_by: Optional[int] = None
    fields: list[DateRule]


class FetchCfg(Contract):
    browser: Optional[bool] = None
    wait_for: Optional[str] = None  # Q03 (06 14.3)
    main_link: Optional[str] = None
    version: Optional[str] = None


class BackfillVersion(Contract):
    url: str
    label: Optional[str] = None


class Backfill(Contract):
    versions: list[BackfillVersion]


class SourceDefaults(Contract):
    user_agent: Optional[str] = None
    rate_limit: Optional[RateLimit] = None
    robots: Optional[Robots] = None
    hash: Optional[HashCfg] = None
    formats: Optional[list[Format]] = None
    size: Optional[dict[str, Union[list[int], float]]] = None  # formats + drop_ratio (1.1)
    scan: Optional[ScanCfg] = None
    unzip: Optional[UnzipCfg] = None
    block_patterns: Optional[list[str]] = None
    same_label_policy: Optional[Annotated[str, EnumRef(SameLabelPolicy)]] = None
    cycle: Optional[Annotated[str, EnumRef(Cycle)]] = None  # Q04 (1.1)


class SourceRow(SourceDefaults):
    source: str
    name: str
    stratum: str
    site_code_pattern: Optional[str] = None
    site_codes: Optional[list[str]] = None
    allowed_domains: list[str]
    trust: Annotated[str, EnumRef(Trust)]
    license: str
    attribution: str
    api: Optional[ApiCfg] = None
    match: Optional[MatchCfg] = None
    date_rules: Optional[DateRules] = None
    parse: Optional[ParseCfg] = None
    kind_default: Optional[Annotated[str, EnumRef(Kind)]] = None
    hub: Optional[HubCfg] = None


class DocRow(Contract):
    doc_id: str
    source: str
    title: Optional[str] = None
    site_code: str
    url: Optional[str] = None
    kind: Optional[Annotated[str, EnumRef(Kind)]] = None
    version_of: Optional[str] = None
    issuer: Optional[str] = None
    doc_type: Optional[Annotated[str, EnumRef(DocType)]] = None
    doc_status: Optional[Annotated[str, EnumRef(DocRowStatus)]] = None
    lang: Optional[Annotated[str, EnumRef(Lang)]] = None
    formats: Optional[list[Format]] = None
    api_params: Optional[dict[str, Union[str, int]]] = None
    backfill: Optional[Backfill] = None
    match: Optional[MatchCfg] = None
    parse: Optional[ParseCfg] = None
    hash: Optional[HashCfg] = None
    fetch: Optional[FetchCfg] = None
    expected_clauses: Optional[int] = None
    sets: Optional[list[str]] = None
    replaces: Optional[list[str]] = None
    robots_override: Optional[bool] = None
    reason: Optional[str] = None


class SourcesFile(Contract):
    schema_version: SchemaVersion
    defaults: SourceDefaults
    sources: list[SourceRow]
    docs: Optional[list[DocRow]] = None


# --- raw_meta (raw/{source}/{doc_id}/{file_sha}.meta.json, 06-collect-dates.md 8.2) ------------


class RawMetaHttp(Contract):
    status: int
    content_type: Optional[str] = None
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    length: Optional[int] = None


class RawMetaCollector(Contract):
    stage: Annotated[str, EnumRef(CollectorStage)]
    version: str
    image: Optional[str] = None


class RawMetaChecks(Contract):
    signature: str
    pages: Optional[int] = None
    encrypted: Optional[bool] = None
    scan_pages: Optional[int] = None


class RawMetaHash(Contract):
    content_hash: str
    hash_basis: Annotated[str, EnumRef(HashBasis)]
    hash_norm_version: str


class RawMetaVersion(Contract):
    version_id: str
    version_basis: Annotated[str, EnumRef(VersionBasis)]
    version_label: Optional[str] = None


class RawMetaDates(Contract):
    effective_date: Optional[str] = None
    date_basis: Annotated[str, EnumRef(DateBasis)]
    date_snippet: Optional[str] = None
    confidence: Optional[float] = None


class RawMetaPage(Contract):
    url: str
    file_sha: str
    s3_key: str


class RawMeta(Contract):
    schema_version: Optional[SchemaVersion] = None
    url: str
    final_url: str
    file_name: Optional[str]
    http: Optional[RawMetaHttp]
    fetched_at: str
    run_id: str
    trigger: Annotated[str, EnumRef(Trigger)]
    collector: RawMetaCollector
    ai_assisted: bool
    checks: RawMetaChecks
    hash: RawMetaHash
    version_provisional: RawMetaVersion
    dates: RawMetaDates
    page: Optional[RawMetaPage] = None
    license: str
    attribution: str


# --- clause_rules (config/clause_rules.yaml, 07-parse-ingest-kb.md 4 · 5, P04) ------------------


class ClauseRulesReplace(Contract):
    pattern: str
    repl: str


class ClauseRulesNormalize(Contract):
    circled_prefix: str
    replace: list[ClauseRulesReplace]
    strip_trailing_dot: Optional[bool] = None


class ClauseRulesSequences(Contract):
    ko_letters: Optional[str] = None
    lower_letters: Optional[str] = None
    upper_letters: Optional[str] = None


class ClauseRulesMarker(Contract):
    pattern: str
    own_only: Optional[bool] = None


class ClauseRulesStyle(Contract):
    name: str
    pattern: str
    depth: Optional[int] = None
    sequence: Optional[Annotated[str, EnumRef(NumberSequence)]] = None


class ClauseRulesOverride(Contract):
    proviso: str
    date: str
    range: str
    article: str
    sub_unit: Optional[str] = None


class ClauseRulesMethod(Contract):
    key_stability: Annotated[str, EnumRef(KeyStability)]
    clause_labels: Optional[list[str]] = None
    context_labels: Optional[list[str]] = None
    scope_markers: Optional[list[ClauseRulesMarker]] = None
    styles: Optional[list[ClauseRulesStyle]] = None
    paragraph_label: Optional[str] = None
    max_depth: Optional[int] = None
    max_skip: Optional[int] = None
    unnumbered_headings: Optional[list[str]] = None
    stop_headings: Optional[list[str]] = None
    effective_override: Optional[ClauseRulesOverride] = None
    symbols: Optional[dict[str, str]] = None
    min_markers: Optional[int] = None


class ClauseRulesMethods(Contract):
    law_kr: ClauseRulesMethod
    law_cfr: ClauseRulesMethod
    numbered: ClauseRulesMethod
    whole: ClauseRulesMethod
    outline: Optional[ClauseRulesMethod] = None
    parts_only: Optional[ClauseRulesMethod] = None
    table_rows: Optional[ClauseRulesMethod] = None
    webpage: Optional[ClauseRulesMethod] = None


class ClauseRulesCleanup(Contract):
    replace: Optional[list[ClauseRulesReplace]] = None
    foreign_ratio_min: Optional[float] = None
    foreign_min_chars: Optional[int] = None


class ClauseRulesComparedTable(Contract):
    name_pattern: str
    article_line: str
    diff_line: str
    min_lines: int


class ClauseRulesFile(Contract):
    schema_version: SchemaVersion
    normalize: ClauseRulesNormalize
    deleted_pattern: Optional[str] = None
    table_placeholder: Optional[str] = None
    cleanup: Optional[ClauseRulesCleanup] = None
    compared_table: Optional[ClauseRulesComparedTable] = None
    sequences: Optional[ClauseRulesSequences] = None
    methods: ClauseRulesMethods


# --- kb_metadata (curated/kb/... .txt.metadata.json, 04-data-model.md 6, P05) -----------------


class KbMetadataAttributes(Contract):
    agency: str
    doc_type: Annotated[str, EnumRef(DocType)]
    doc_id: str
    version: str
    valid_from: int
    valid_to: int
    doc_status: str
    published_at: Optional[int] = None
    version_basis: Annotated[str, EnumRef(VersionBasis)]
    window_state: Annotated[str, EnumRef(WindowState)]
    language: Annotated[str, EnumRef(Lang)]
    clause_key: str
    clause_ver_id: str
    piece_no: int
    file_sha: str
    trust: Annotated[str, EnumRef(Trust)]
    codes: Optional[list[str]] = None  # Q11 (D-075)
    dup_group: Optional[str] = None  # Q11 (D-075)


class KbMetadata(Contract):
    """Bedrock KB sidecar. No `schema_version` in the file (the KB fixes the shape)."""

    metadataAttributes: KbMetadataAttributes  # name fixed by Bedrock KB


# --- registry of contract files -> models -------------------------------------------------------

# Schema file (relative to contracts/) -> model. sse_events maps each oneOf branch by title.
CONTRACT_MODELS: dict[str, type[Contract]] = {
    "manifest.schema.json": Manifest,
    "blocks.schema.json": BlocksFile,
    "clauses.schema.json": ClausesFile,
    "report.schema.json": Report,
    "collect_result.schema.json": CollectResultRow,
    "compose_output.schema.json": ComposeOutput,
    "envelope.schema.json": Envelope,
    "tool_outputs/search_clauses.schema.json": SearchClausesResult,
    "tool_outputs/get_clause.schema.json": GetClauseResult,
    "tool_outputs/revision_chain.schema.json": RevisionChainResult,
    "tool_outputs/get_revision_history.schema.json": RevisionHistoryResult,
    "tool_outputs/compare_versions.schema.json": CompareVersionsResult,
    "tool_outputs/list_sources.schema.json": ListSourcesResult,
    "tool_outputs/describe_graph.schema.json": DescribeGraphResult,
    "tool_outputs/find_anchor.schema.json": FindAnchorResult,
    "tool_outputs/graph_neighbors.schema.json": GraphNeighborsResult,
    "tool_outputs/traverse.schema.json": TraverseResult,
    "sources.schema.json": SourcesFile,
    "raw_meta.schema.json": RawMeta,
    "clause_rules.schema.json": ClauseRulesFile,
    "kb_metadata.schema.json": KbMetadata,
    "query_plan.schema.json": QueryPlan,
}
# Contract files whose objects carry no `schema_version` (05-contracts.md 1: the KB fixes it).
NO_SCHEMA_VERSION_FIELD = frozenset({"kb_metadata.schema.json"})
SSE_SCHEMA = "sse_events.schema.json"


def parse(model: type[C], data: Any) -> C:
    """Read a contract object; a malformed one raises InvalidError (not a Pydantic error)."""
    try:
        return model.model_validate(data)
    except ValidationError as e:
        fields = sorted({".".join(str(p) for p in err["loc"]) for err in e.errors()})
        raise InvalidError(
            model.__name__ + " does not match its contract", hint=", ".join(fields)[:300]
        ) from None

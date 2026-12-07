"""Ports (Protocols) and the runtime profile that builds adapters (03-architecture.md 5).

Code knows only these Protocols. `runtime()` builds the adapters named by
config/runtime.{profile}.yaml (`ports: {llm: bedrock, vector_search: bedrock_kb, ...}`).
The `fake` profile is built in (no file). Each work card registers the adapters it adds with
`register_adapter()`; an adapter name nobody registered raises ConfigError.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import (
    Any,
    Callable,
    Optional,
    Protocol,
    runtime_checkable,
)

from rqa_common.config import bundle_path, settings
from rqa_common.errors import ConfigError

PORT_NAMES: tuple[str, ...] = (
    "llm",
    "vector_search",
    "rerank",
    "object_store",
    "registry",
    "sql",
    "guardrail",
    "memory",
)


@runtime_checkable
class LLM(Protocol):
    def converse(
        self,
        node: str,
        messages: list[dict[str, Any]],
        *,
        system: Optional[str] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        response_schema: Optional[dict[str, Any]] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]: ...

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: Optional[str] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        """Structured output: the only way to ask for JSON (D-096)."""
        ...


@runtime_checkable
class VectorSearch(Protocol):
    def retrieve(
        self, query: str, *, filters: dict[str, Any], k: int = 30
    ) -> list[dict[str, Any]]: ...


@runtime_checkable
class Rerank(Protocol):
    """[2nd phase, Q11]."""

    def top(self, query: str, candidates: list[dict[str, Any]], k: int) -> list[dict[str, Any]]: ...


@runtime_checkable
class ObjectStore(Protocol):
    def get(self, key: str) -> bytes: ...

    def put(self, key: str, data: bytes, *, content_type: Optional[str] = None) -> None: ...

    def list(self, prefix: str) -> Iterator[str]: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...


class TransactionCanceled(Exception):
    """A Registry.transact that DynamoDB cancelled. `reasons[i]` is the code for ops[i]
    (`None` = that op was fine, `ConditionalCheckFailed`, `TransactionConflict`, ...)."""

    def __init__(self, reasons: Sequence[Optional[str]]) -> None:
        super().__init__("transaction cancelled: " + ", ".join(str(r) for r in reasons))
        self.reasons: list[Optional[str]] = list(reasons)


@runtime_checkable
class Registry(Protocol):
    def get(self, pk: str, sk: str) -> Optional[dict[str, Any]]: ...

    def query(
        self, pk: str, sk_prefix: Optional[str] = None, *, index: Optional[str] = None
    ) -> list[dict[str, Any]]: ...

    def transact(self, ops: list[dict[str, Any]]) -> None:
        """`ops` in boto3 TransactItems shape ({"Put": {...}} / {"Delete": {...}} ...) with plain
        Python values (no type descriptors) and no TableName. A cancelled transaction raises
        TransactionCanceled."""
        ...


@runtime_checkable
class Sql(Protocol):
    def query(
        self, sql: str, params: Optional[Mapping[str, Any]] = None
    ) -> list[dict[str, Any]]: ...

    def execute(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> int: ...

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int: ...


GUARDS: tuple[str, ...] = ("input", "output")


@dataclass(frozen=True)
class GuardResult:
    """One `ApplyGuardrail` answer, reduced to what the agent decides on (Q14, D-142).

    - `intervened`: the guardrail changed or blocked the text (masking counts).
    - `blocked_by`: policies that block (`prompt_attack` · `content` · `topic` · `word` · `pii`).
      Masking (`ANONYMIZED`) and the grounding / relevance scores never appear here: the code
      compares the scores with `guardrails.grounding_min` itself.
    - `masked_text`: the text after masking, None when it is unchanged.
    - `grounding` / `relevance`: contextual grounding scores in [0, 1], None when not checked.
    """

    intervened: bool = False
    blocked_by: tuple[str, ...] = ()
    masked_text: Optional[str] = None
    grounding: Optional[float] = None
    relevance: Optional[float] = None

    def as_log(self) -> dict[str, Any]:
        return {
            "intervened": self.intervened,
            "blocked_by": list(self.blocked_by),
            "masked": self.masked_text is not None,
            "grounding": self.grounding,
            "relevance": self.relevance,
        }


@runtime_checkable
class Guardrail(Protocol):
    """[2nd phase, Q14] Guardrails G1 (`input`) and G2 (`output`) as standalone checks."""

    def apply(
        self,
        guard: str,
        text: str,
        *,
        grounding_source: Optional[str] = None,
        query: Optional[str] = None,
    ) -> GuardResult:
        """`guard` is `input` or `output`. RqaError (THROTTLED, UNAVAILABLE ...) on failure."""
        ...


@runtime_checkable
class Memory(Protocol):
    """[2nd phase, Q14] Short-term conversation memory per (actor, session) (D-084, D-143).

    A turn is `{"question": str, "meta": {...}}`: the question and structured values only, never
    the answer text.
    """

    def recent(self, actor_id: str, session_id: str, k: int) -> list[dict[str, Any]]:
        """Up to k turns of the session, newest first."""
        ...

    def append(self, actor_id: str, session_id: str, turn: Mapping[str, Any]) -> None: ...


@dataclass(frozen=True)
class Runtime:
    """One adapter per port. `rerank` is None until the 2nd phase (Q11); `guardrail` and
    `memory` until Q14."""

    llm: Optional[LLM]
    vector_search: Optional[VectorSearch]
    rerank: Optional[Rerank]
    object_store: Optional[ObjectStore]
    registry: Optional[Registry]
    sql: Optional[Sql]
    guardrail: Optional[Guardrail] = None
    memory: Optional[Memory] = None


AdapterFactory = Callable[[], Any]
_FACTORIES: dict[tuple[str, str], AdapterFactory] = {}


def register_adapter(port: str, name: str, factory: AdapterFactory) -> None:
    """Make `name` usable for `port` in config/runtime.{profile}.yaml."""
    if port not in PORT_NAMES:
        raise ConfigError("unknown port: " + repr(port))
    _FACTORIES[(port, name)] = factory


def _lazy(module: str, attr: str) -> AdapterFactory:
    """Factory that imports the adapter module only when a profile asks for it (boto3 is lazy)."""

    def build() -> Any:
        import importlib

        return getattr(importlib.import_module(module), attr)()

    return build


# AWS adapters added by P02 (03-architecture.md 5). Later cards add theirs the same way.
register_adapter("object_store", "s3", _lazy("rqa_common.adapters.s3", "S3ObjectStore"))
register_adapter("registry", "dynamodb", _lazy("rqa_common.adapters.dynamodb", "DynamoRegistry"))
# P06: the agent's model and KB search.
register_adapter("llm", "bedrock", _lazy("rqa_common.adapters.bedrock", "BedrockLLM"))
register_adapter(
    "vector_search", "bedrock_kb", _lazy("rqa_common.adapters.bedrock_kb", "BedrockKb")
)
# Q11: rerank in the rerank region (RQA_RERANK_REGION · RQA_RERANK_MODEL_ARN).
register_adapter(
    "rerank", "bedrock_rerank", _lazy("rqa_common.adapters.rerank_bedrock", "BedrockRerank")
)
# Q14: Guardrails G1 · G2 (RQA_GUARDRAIL_*) and AgentCore Memory (RQA_MEMORY_ID).
register_adapter(
    "guardrail",
    "bedrock_guardrail",
    _lazy("rqa_common.adapters.guardrail_bedrock", "BedrockGuardrail"),
)
register_adapter(
    "memory", "agentcore_memory", _lazy("rqa_common.adapters.memory_agentcore", "AgentCoreMemory")
)


def registered_adapters() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {port: [] for port in PORT_NAMES}
    for port, name in sorted(_FACTORIES):
        out[port].append(name)
    return out


def _fake_runtime() -> Runtime:
    from rqa_common.adapters.fake import fake_runtime

    return fake_runtime()


def _read_profile(profile: str) -> dict[str, str]:
    if not profile.replace("-", "").replace("_", "").isalnum():
        raise ConfigError("invalid runtime profile name: " + repr(profile))
    path = bundle_path("config/runtime." + profile + ".yaml")
    try:
        import yaml

        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as e:
        raise ConfigError("runtime profile file not found: " + path.name) from e
    except ImportError as e:  # pragma: no cover - depends on the installed extra
        raise ConfigError("PyYAML is not installed", hint="install rqa-common[yaml]") from e
    ports = data.get("ports") if isinstance(data, Mapping) else None
    if not isinstance(ports, Mapping):
        raise ConfigError(path.name + " needs a `ports:` mapping")
    unknown = sorted(set(ports) - set(PORT_NAMES))
    if unknown:
        raise ConfigError(path.name + ": unknown ports " + ", ".join(map(str, unknown)))
    return {str(k): str(v) for k, v in ports.items() if v is not None}


def runtime(profile: Optional[str] = None) -> Runtime:
    """Adapters for the profile (default RQA_RUNTIME_PROFILE). `fake` needs no file."""
    name = profile or settings().runtime_profile
    if name == "fake":
        return _fake_runtime()
    chosen = _read_profile(name)
    built: dict[str, Any] = dict.fromkeys(PORT_NAMES)
    for port, adapter in chosen.items():
        factory = _FACTORIES.get((port, adapter))
        if factory is None:
            raise ConfigError(
                "adapter " + repr(adapter) + " for port " + repr(port) + " is not available",
                hint="registered: " + ", ".join(registered_adapters()[port] or ["none"]),
            )
        built[port] = factory()
    return Runtime(**built)

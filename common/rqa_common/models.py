"""SSM model settings and the allow list (03 5, 09-retrieval-agent.md 7, D-060 · D-100).

Not a contract model module (those are in `schemas`). `config/models.yaml` is the source of truth
for model IDs: its `nodes` section is written to SSM `/rqa/models/{node}` at every deploy (RqaAgent)
and is also the default when SSM cannot be read. Code never holds a model ID string.

`get_model(node)` reads SSM per request with a 30 s cache. Order on failure: last good value ->
the `config/models.yaml` default -> ConfigError. An SSM value whose `model_id` is not in
`allowed[]` (or whose provider is not `bedrock`, R11 adds others) is replaced by the default and a
CONFIG_ERROR line is logged. SDK retries are off (`max_attempts = 1`); the caller counts retries.
Python 3.9 syntax.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Optional

from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError
from rqa_common.logging import get_logger

MODELS_FILE = "config/models.yaml"
SSM_PREFIX = "/rqa/models/"
# Nodes whose SSM parameter RqaAgent makes (09 7): P06 the agent and grader nodes, Q01 `reason`
# (collect reason summary, 06-collect-dates.md 14.5), Q08 `compare` (Map B, read by
# rqa-compare-lambda), Q10 `kg_propose` and `kg_verify` (Glue rqa-glue-kg-propose, 08 9).
NODES: tuple[str, ...] = (
    "query",
    "router",
    "evaluate",
    "compose",
    "grader",
    "reason",
    "compare",
    "kg_propose",
    "kg_verify",
)
PROVIDERS: tuple[str, ...] = ("bedrock",)
EFFORTS: tuple[str, ...] = ("low", "medium", "high")
BEDROCK_PREFIX = "bedrock/"
CACHE_TTL_S = 30.0

SOURCE_SSM = "ssm"
SOURCE_LAST = "last"
SOURCE_DEFAULT = "default"

_log = get_logger("models")


@dataclass(frozen=True)
class ModelCfg:
    """One node's model setting. `source` says where the value came from (ssm, last, default)."""

    node: str
    provider: str
    model_id: str
    effort: Optional[str] = None
    max_tokens: Optional[int] = None
    source: str = SOURCE_DEFAULT

    @property
    def bedrock_model_id(self) -> str:
        """The ID Bedrock takes: `model_id` without the `bedrock/` prefix (09 7)."""
        if self.model_id.startswith(BEDROCK_PREFIX):
            return self.model_id[len(BEDROCK_PREFIX) :]
        return self.model_id

    def log_fields(self) -> dict[str, Any]:
        """The `model_cfg` entry of the query log (no secrets: IDs and options only)."""
        return {
            "model_id": self.model_id,
            "effort": self.effort,
            "max_tokens": self.max_tokens,
            "source": self.source,
        }


@dataclass(frozen=True)
class ModelsFile:
    defaults: Mapping[str, ModelCfg]
    allowed: frozenset[str]


def ssm_name(node: str) -> str:
    if node not in NODES:
        raise ConfigError("unknown model node: " + repr(node), hint="one of " + ", ".join(NODES))
    return SSM_PREFIX + node


def parse_entry(node: str, raw: Any, *, source: str = SOURCE_DEFAULT) -> ModelCfg:
    """A `{provider, model_id, effort?, max_tokens?}` mapping -> ModelCfg (ConfigError if bad)."""
    if not isinstance(raw, Mapping):
        raise ConfigError("model setting for " + node + " must be a mapping")
    provider, model_id = raw.get("provider"), raw.get("model_id")
    if provider not in PROVIDERS:
        raise ConfigError("model setting for " + node + ": provider must be " + "/".join(PROVIDERS))
    if not isinstance(model_id, str) or not model_id.strip():
        raise ConfigError("model setting for " + node + ": model_id is required")
    effort = raw.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise ConfigError("model setting for " + node + ": effort must be one of low/medium/high")
    max_tokens = raw.get("max_tokens")
    if max_tokens is not None and (
        isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1
    ):
        raise ConfigError("model setting for " + node + ": max_tokens must be a positive integer")
    return ModelCfg(node, str(provider), model_id.strip(), effort, max_tokens, source)


def parse_models(data: Any, source: str = MODELS_FILE) -> ModelsFile:
    """The `nodes` and `allowed` sections of config/models.yaml (every NODES entry required)."""
    if not isinstance(data, Mapping):
        raise ConfigError(source + " must be a mapping")
    nodes = data.get("nodes")
    if not isinstance(nodes, Mapping):
        raise ConfigError(source + " needs a `nodes:` mapping")
    missing = [n for n in NODES if n not in nodes]
    if missing:
        raise ConfigError(source + ": nodes missing " + ", ".join(missing))
    allowed = data.get("allowed")
    if not isinstance(allowed, list) or not all(isinstance(a, str) and a for a in allowed):
        raise ConfigError(source + " needs an `allowed:` list of model IDs")
    defaults = {n: parse_entry(n, nodes[n]) for n in NODES}
    outside = sorted(c.model_id for c in defaults.values() if c.model_id not in allowed)
    if outside:
        raise ConfigError(source + ": default model IDs outside allowed[]: " + ", ".join(outside))
    return ModelsFile(defaults=defaults, allowed=frozenset(allowed))


def load_models_file(path: Optional[Path] = None) -> ModelsFile:
    target = path or bundle_path(MODELS_FILE)
    try:
        import yaml

        data = yaml.safe_load(target.read_text(encoding="utf-8"))
    except OSError as e:
        raise ConfigError("cannot read " + MODELS_FILE, hint=str(target)) from e
    except ImportError as e:  # pragma: no cover - depends on the installed extra
        raise ConfigError("PyYAML is not installed", hint="install rqa-common[yaml]") from e
    return parse_models(data, str(target.name))


def ssm_parameter_values(path: Optional[Path] = None) -> dict[str, str]:
    """`/rqa/models/{node}` -> JSON value, for CDK (the deploy writes exactly these, D-100)."""
    models = load_models_file(path)
    out: dict[str, str] = {}
    for node in NODES:
        cfg = models.defaults[node]
        value: dict[str, Any] = {"provider": cfg.provider, "model_id": cfg.model_id}
        if cfg.effort is not None:
            value["effort"] = cfg.effort
        if cfg.max_tokens is not None:
            value["max_tokens"] = cfg.max_tokens
        out[ssm_name(node)] = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return out


def _default_ssm_client() -> Any:  # pragma: no cover - needs boto3 and AWS
    import boto3
    from botocore.config import Config

    return boto3.client("ssm", config=Config(retries={"max_attempts": 1, "mode": "standard"}))


class ModelStore:
    """Per-node cache over SSM with the fallback order of the module docstring."""

    def __init__(
        self,
        *,
        ssm_client: Any = None,
        models: Optional[ModelsFile] = None,
        ttl_s: float = CACHE_TTL_S,
        clock: Callable[[], float] = time.monotonic,
        client_factory: Callable[[], Any] = _default_ssm_client,
    ) -> None:
        self._client = ssm_client
        self._client_factory = client_factory
        self._models = models
        self._ttl_s = ttl_s
        self._clock = clock
        self._cache: dict[str, tuple[float, ModelCfg]] = {}
        self._last: dict[str, ModelCfg] = {}
        self._lock = threading.Lock()

    @property
    def models(self) -> ModelsFile:
        if self._models is None:
            self._models = load_models_file()
        return self._models

    def _default(self, node: str) -> ModelCfg:
        cfg = self.models.defaults.get(node)
        if cfg is None:  # pragma: no cover - parse_models requires every node
            raise ConfigError("no default model for " + node, hint="config/models.yaml nodes")
        return cfg

    def _read_ssm(self, node: str) -> ModelCfg:
        if self._client is None:
            self._client = self._client_factory()
        response = self._client.get_parameter(Name=ssm_name(node))
        text = response["Parameter"]["Value"]
        try:
            raw = json.loads(text)
        except ValueError as e:
            raise ConfigError("SSM " + ssm_name(node) + " is not JSON") from e
        return parse_entry(node, raw, source=SOURCE_SSM)

    def get(self, node: str) -> ModelCfg:
        ssm_name(node)  # unknown node -> ConfigError before any call
        now = self._clock()
        with self._lock:
            hit = self._cache.get(node)
            if hit is not None and now - hit[0] < self._ttl_s:
                return hit[1]
        try:
            cfg = self._read_ssm(node)
        except Exception as e:  # SSM down, missing, malformed: fall back (09 7)
            last = self._last.get(node)
            fallback = replace(last, source=SOURCE_LAST) if last else self._default(node)
            _log.event(
                "model_cfg_fallback",
                level="WARN",
                node=node,
                error_type=type(e).__name__,
                fallback=fallback.source,
            )
            with self._lock:
                self._cache[node] = (now, fallback)
            return fallback
        if cfg.model_id not in self.models.allowed:
            _log.event(
                "model_cfg_not_allowed",
                level="WARN",
                error_code="CONFIG_ERROR",
                node=node,
                model_id=cfg.model_id,
            )
            cfg = self._default(node)
        with self._lock:
            self._cache[node] = (now, cfg)
            if cfg.source == SOURCE_SSM:
                self._last[node] = cfg
        return cfg

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()


_store: Optional[ModelStore] = None
_store_lock = threading.Lock()


def default_store() -> ModelStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = ModelStore()
        return _store


def set_default_store(store: Optional[ModelStore]) -> None:
    """Replace the process-wide store (tests, the fake CLI); None forgets it."""
    global _store
    with _store_lock:
        _store = store


def get_model(node: str) -> ModelCfg:
    """The model setting of `node` for this request (SSM, 30 s cache, fallbacks)."""
    return default_store().get(node)


class StaticModels:
    """A store that never calls SSM: every node is its config/models.yaml default (fake mode)."""

    def __init__(self, models: Optional[ModelsFile] = None) -> None:
        self._models = models

    def get(self, node: str) -> ModelCfg:
        ssm_name(node)
        if self._models is None:
            self._models = load_models_file()
        return self._models.defaults[node]

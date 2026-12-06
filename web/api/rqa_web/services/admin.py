"""Admin screen reads (11-web.md 9 #7 · 10, WB-14 Q15 part, D-066 · D-100 · D-102 · D-169).

View only. Nothing here writes SSM, Git or the registry: changing a model is R14
(`PUT /api/admin/models/{node}`, not built), changing sources is a Git PR, user roles are changed
in the Cognito console.

- `models_view(store, node)`: `GET /api/admin/models[/{node}]` — per node the value the agent
  reads now (`rqa_common.models.ModelStore`: SSM `/rqa/models/{node}`, else the last good value,
  else `config/models.yaml`; `source` says which), and the allow list. The source of truth is
  `config/models.yaml`; SSM is written from it at every deploy (D-100). Unknown node -> 404.
- `sources_view(registry)`: `GET /api/admin/sources` — the deployed `config/sources.yaml`
  (bundle) per source with the document count, `date_rules` approval and the effective
  `same_label_policy`, plus the registry state of the latest collect run per source (row status
  counts) and its freshness (hours since that run finished).
- `FakeSsm`: the local fake profile's SSM (the deploy values of `ssm_parameter_values`).
"""

from __future__ import annotations

import functools
from datetime import datetime, timedelta, timezone
from typing import Any

from rqa_common import collect_result, models
from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError, NotFoundError
from rqa_common.ports import Registry
from rqa_web.services.registry import source_of

SOURCES_FILE = "config/sources.yaml"
UTC_TZ = timezone(timedelta(0))  # mypy targets 3.10 (no datetime.UTC), D-109


class FakeSsm:
    """`get_parameter` over the deploy values (local fake profile only)."""

    def __init__(self) -> None:
        self.values = models.ssm_parameter_values()

    def get_parameter(self, Name: str) -> dict[str, Any]:
        if Name not in self.values:
            raise KeyError(Name)
        return {"Parameter": {"Name": Name, "Value": self.values[Name]}}


def _model(cfg: models.ModelCfg) -> dict[str, Any]:
    return {
        "node": cfg.node,
        "provider": cfg.provider,
        "model_id": cfg.model_id,
        "effort": cfg.effort,
        "max_tokens": cfg.max_tokens,
        "source": cfg.source,
    }


def models_view(store: models.ModelStore, node: str | None = None) -> dict[str, Any]:
    if node is not None and node not in models.NODES:
        raise NotFoundError("no such model node")
    nodes = [node] if node is not None else list(models.NODES)
    return {
        "items": [_model(store.get(n)) for n in nodes],
        "allowed": sorted(store.models.allowed),
        "source_of_truth": models.MODELS_FILE,
        "editable": False,  # R14 (D-066)
    }


@functools.lru_cache(maxsize=1)
def load_sources_text() -> str:
    """The deployed `config/sources.yaml` text (read once per process; Q19 patches it)."""
    try:
        return bundle_path(SOURCES_FILE).read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError("cannot read " + SOURCES_FILE, hint=SOURCES_FILE) from e


def parse_sources(text: str) -> dict[str, Any]:
    import yaml

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ConfigError(SOURCES_FILE + " is not YAML", hint=SOURCES_FILE) from e
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise ConfigError(SOURCES_FILE + " has no sources list", hint=SOURCES_FILE)
    return data


def load_sources() -> dict[str, Any]:
    """The deployed `config/sources.yaml`, parsed."""
    return parse_sources(load_sources_text())


def _hours_since(text: Any, now: datetime) -> float | None:
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC_TZ)
    return round((now - moment).total_seconds() / 3600, 1)


def sources_view(
    registry: Registry, data: dict[str, Any] | None = None, now: datetime | None = None
) -> dict[str, Any]:
    cfg = data if data is not None else load_sources()
    defaults = cfg.get("defaults") or {}
    run_id = collect_result.latest_run_id(registry)
    meta = registry.get("RUN#" + run_id, "META") if run_id else None
    counts: dict[str, dict[str, int]] = {}
    for res in registry.query(run_id, index=collect_result.INDEX) if run_id else []:
        status = str(res.get("row_status") or "")
        per = counts.setdefault(source_of(str(res.get("PK", ""))), {})
        per[status] = per.get(status, 0) + 1
    docs: dict[str, int] = {}
    for doc in cfg.get("docs") or []:
        docs[str(doc.get("source"))] = docs.get(str(doc.get("source")), 0) + 1
    items = []
    for src in cfg["sources"]:
        name = str(src.get("source"))
        rules = src.get("date_rules") or {}
        items.append(
            {
                "source": name,
                "name": src.get("name"),
                "stratum": src.get("stratum"),
                "trust": src.get("trust"),
                "site_code_pattern": src.get("site_code_pattern"),
                "allowed_domains": list(src.get("allowed_domains") or []),
                "formats": list(src.get("formats") or defaults.get("formats") or []),
                "n_docs": docs.get(name, 0),
                "date_rules_approved": bool(rules.get("approved")),
                "same_label_policy": src.get("same_label_policy")
                or defaults.get("same_label_policy"),
                "last_run_rows": counts.get(name, {}),
            }
        )
    finished = (meta or {}).get("finished_at")
    moment = now or datetime.now(UTC_TZ)
    return {
        "schema_version": cfg.get("schema_version"),
        "run": None
        if not run_id
        else {
            "run_id": run_id,
            "finished_at": finished,
            "freshness_hours": _hours_since(finished, moment) if finished else None,
        },
        "items": items,
        "editable": False,  # changes are Git PRs (11-web.md 9 #7)
    }

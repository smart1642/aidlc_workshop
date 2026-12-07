"""rqa_common.models: config/models.yaml, SSM cache, fallbacks and the allow list (09 7, D-060)."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from typing import Any, Optional

import pytest

from rqa_common import models
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39

ALLOWED = "bedrock/global.example.model-a"
OTHER = "bedrock/global.example.model-b"


def _file(**node_over: Any) -> models.ModelsFile:
    nodes = {n: {"provider": "bedrock", "model_id": ALLOWED, "effort": "low"} for n in models.NODES}
    nodes.update(node_over)
    return models.parse_models({"nodes": nodes, "allowed": [ALLOWED, OTHER]})


class FakeSsm:
    def __init__(self, values: dict[str, Any]) -> None:
        self.values = values
        self.calls: list[str] = []

    def get_parameter(self, Name: str) -> dict[str, Any]:
        self.calls.append(Name)
        value = self.values.get(Name)
        if isinstance(value, Exception):
            raise value
        if value is None:
            raise KeyError(Name)
        return {"Parameter": {"Value": value if isinstance(value, str) else json.dumps(value)}}


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _store(
    values: dict[str, Any], clock: Optional[Clock] = None
) -> tuple[models.ModelStore, FakeSsm]:
    ssm = FakeSsm(values)
    store = models.ModelStore(ssm_client=ssm, models=_file(), clock=clock or Clock())
    return store, ssm


def test_repo_models_file_has_every_node_inside_allowed() -> None:
    mf = models.load_models_file()
    assert set(mf.defaults) == set(models.NODES)
    for cfg in mf.defaults.values():
        assert cfg.model_id in mf.allowed
        assert cfg.provider == "bedrock"
        assert cfg.source == models.SOURCE_DEFAULT
    assert mf.defaults["compose"].effort == "medium"  # 09 7 table
    assert mf.defaults["router"].max_tokens == 4000


def test_ssm_parameter_values_are_the_file_values() -> None:
    values = models.ssm_parameter_values()
    assert sorted(values) == sorted("/rqa/models/" + n for n in models.NODES)
    query = json.loads(values["/rqa/models/query"])
    mf = models.load_models_file()
    assert query["model_id"] == mf.defaults["query"].model_id
    assert set(query) <= {"provider", "model_id", "effort", "max_tokens"}


def test_ssm_value_is_read_and_cached_for_30_seconds() -> None:
    clock = Clock()
    store, ssm = _store({"/rqa/models/query": {"provider": "bedrock", "model_id": OTHER}}, clock)
    first = store.get("query")
    assert (first.model_id, first.source) == (OTHER, models.SOURCE_SSM)
    assert first.bedrock_model_id == "global.example.model-b"
    clock.now += 29
    store.get("query")
    assert ssm.calls == ["/rqa/models/query"]
    # a new SSM value is used once the cache is older than 30 s
    ssm.values["/rqa/models/query"] = {"provider": "bedrock", "model_id": ALLOWED}
    clock.now += 2
    assert store.get("query").model_id == ALLOWED
    assert len(ssm.calls) == 2


def test_model_outside_allowed_falls_back_to_default_and_logs() -> None:
    store, _ = _store({"/rqa/models/compose": {"provider": "bedrock", "model_id": "bedrock/x.y"}})
    out = io.StringIO()
    with redirect_stdout(out):
        cfg = store.get("compose")
    assert (cfg.model_id, cfg.source) == (ALLOWED, models.SOURCE_DEFAULT)
    line = json.loads(out.getvalue().splitlines()[-1])
    assert line["event"] == "model_cfg_not_allowed"
    assert line["error_code"] == "CONFIG_ERROR"


def test_read_failure_uses_last_good_value_then_default() -> None:
    clock = Clock()
    store, ssm = _store({"/rqa/models/router": {"provider": "bedrock", "model_id": OTHER}}, clock)
    assert store.get("router").model_id == OTHER
    ssm.values["/rqa/models/router"] = RuntimeError("ssm down")
    clock.now += 31
    with redirect_stdout(io.StringIO()):
        last = store.get("router")
    assert (last.model_id, last.source) == (OTHER, models.SOURCE_LAST)
    # a node never read before falls back to the file default
    with redirect_stdout(io.StringIO()):
        cfg = store.get("evaluate")
    assert (cfg.model_id, cfg.source) == (ALLOWED, models.SOURCE_DEFAULT)


def test_malformed_ssm_values_fall_back() -> None:
    store, _ = _store(
        {
            "/rqa/models/query": "not json",
            "/rqa/models/router": {"provider": "openai", "model_id": OTHER},
            "/rqa/models/compose": {"provider": "bedrock", "model_id": OTHER, "max_tokens": 0},
        }
    )
    with redirect_stdout(io.StringIO()):
        for node in ("query", "router", "compose"):
            assert store.get(node).source == models.SOURCE_DEFAULT


def test_unknown_node_is_config_error() -> None:
    store, ssm = _store({})
    with pytest.raises(ConfigError):
        store.get("planner")
    assert ssm.calls == []
    with pytest.raises(ConfigError):
        models.StaticModels(_file()).get("planner")


@pytest.mark.parametrize(
    ("data", "needle"),
    [
        ([], "mapping"),
        ({"allowed": [ALLOWED]}, "nodes"),
        ({"nodes": {"query": {}}, "allowed": [ALLOWED]}, "missing"),
        (
            {"nodes": {n: {"provider": "bedrock", "model_id": ALLOWED} for n in models.NODES}},
            "allowed",
        ),
        (
            {
                "nodes": {n: {"provider": "bedrock", "model_id": OTHER} for n in models.NODES},
                "allowed": [ALLOWED],
            },
            "outside",
        ),
        (
            {
                "nodes": {
                    n: {"provider": "bedrock", "model_id": ALLOWED, "effort": "max"}
                    for n in models.NODES
                },
                "allowed": [ALLOWED],
            },
            "effort",
        ),
        (
            {"nodes": dict.fromkeys(models.NODES, "x"), "allowed": [ALLOWED]},
            "mapping",
        ),
        (
            {"nodes": {n: {"provider": "bedrock"} for n in models.NODES}, "allowed": [ALLOWED]},
            "model_id",
        ),
    ],
)
def test_parse_models_rejects_bad_files(data: Any, needle: str) -> None:
    with pytest.raises(ConfigError) as info:
        models.parse_models(data)
    assert needle in info.value.message


def test_static_models_and_default_store() -> None:
    static = models.StaticModels(_file())
    assert static.get("grader").model_id == ALLOWED
    store, _ = _store({"/rqa/models/query": {"provider": "bedrock", "model_id": OTHER}})
    models.set_default_store(store)
    try:
        assert models.get_model("query").model_id == OTHER
        assert models.default_store() is store
        store.clear()
    finally:
        models.set_default_store(None)
    assert models.ModelCfg("query", "bedrock", "plain-id").bedrock_model_id == "plain-id"
    fields = models.ModelCfg("query", "bedrock", ALLOWED, "low", 10).log_fields()
    assert fields == {"model_id": ALLOWED, "effort": "low", "max_tokens": 10, "source": "default"}


def test_unreadable_models_file(tmp_path: Any) -> None:
    with pytest.raises(ConfigError):
        models.load_models_file(tmp_path / "missing.yaml")

"""rqa_common.config: settings(), bundle_path(), thresholds()."""

from __future__ import annotations

from pathlib import Path

import pytest

from rqa_common import config
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39


def test_settings_reads_on_access() -> None:
    s = config.settings({"RQA_DATA_BUCKET": "rqa-data-111111111111", "RQA_ENV": "dev"})
    assert s.data_bucket == "rqa-data-111111111111"
    assert s.env == "dev"
    assert s.aurora_database == "rqa"  # default
    assert s.log_level == "INFO"
    assert s.get("kb_id") is None
    assert s.get("aurora_database") == "rqa"


def test_settings_missing_value_raises_config_error() -> None:
    s = config.settings({})
    with pytest.raises(ConfigError) as info:
        _ = s.registry_table
    assert "RQA_REGISTRY_TABLE" in info.value.message
    with pytest.raises(ConfigError):
        _ = config.settings({"RQA_KB_ID": ""}).kb_id
    with pytest.raises(ConfigError):
        s.get("no_such_setting")


def test_settings_default_reads_os_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "aws")
    assert config.settings().runtime_profile == "aws"
    assert isinstance(config.Settings.env, config._Env)


def test_bundle_path_inside_root(tmp_path: Path) -> None:
    env = {"RQA_BUNDLE_ROOT": str(tmp_path)}
    assert config.bundle_path("config/thresholds.yaml", env) == tmp_path / "config/thresholds.yaml"


@pytest.mark.parametrize("rel", ["", "/etc/passwd", "../outside.yaml", "config/../../x", "a\\b"])
def test_bundle_path_rejects_escape(tmp_path: Path, rel: str) -> None:
    with pytest.raises(ConfigError):
        config.bundle_path(rel, {"RQA_BUNDLE_ROOT": str(tmp_path)})


def test_bundle_root_lambda_and_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo_root: Path
) -> None:
    assert config.bundle_root({"AWS_LAMBDA_FUNCTION_NAME": "rqa-collect-download"}) == Path(
        "/var/task"
    )
    monkeypatch.chdir(repo_root / "contracts")
    assert config.bundle_root({}) == repo_root
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigError):
        config.bundle_root({})


def test_repo_thresholds_have_the_card_areas(
    monkeypatch: pytest.MonkeyPatch, repo_root: Path
) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(repo_root))
    t = config.thresholds()
    assert t.get_int("aurora.resume_retries") == 5
    areas = {key.split(".")[0] for key in t}
    assert {"aurora", "collect", "dates", "parse", "curated"} <= areas  # P00-P04
    assert t.get_float("dates.confidence.api_field") == 0.95
    assert t.get_int("collect.retry_max") == 2
    assert len(t) >= 1
    assert config.thresholds() is t  # cached
    with pytest.raises(ConfigError):
        t["aurora.no_such_key"]
    assert "aurora.no_such_key" not in t


def test_parse_thresholds_rules() -> None:
    t = config.parse_thresholds("agent:\n  timeout_s: 60\neval:\n  gate:\n    min: 0.5\n")
    assert dict(t) == {"agent.timeout_s": 60, "eval.gate.min": 0.5}
    assert t.get_float("eval.gate.min") == 0.5
    assert t.get_float("agent.timeout_s") == 60.0
    with pytest.raises(ConfigError):
        t.get_int("eval.gate.min")
    assert len(config.parse_thresholds("")) == 0


@pytest.mark.parametrize(
    "text",
    [
        "flat_key: 1\n",  # needs {area}.{name}
        "a:\n  b:\n    c:\n      d: 1\n",  # four levels
        "Agent:\n  x: 1\n",  # upper case
        "- 1\n- 2\n",  # not a mapping
        "a: [unclosed\n",  # YAML error
    ],
)
def test_parse_thresholds_rejects(text: str) -> None:
    with pytest.raises(ConfigError):
        config.parse_thresholds(text)


def test_thresholds_bool_is_not_a_number() -> None:
    t = config.parse_thresholds("ops:\n  flag: true\n")
    with pytest.raises(ConfigError):
        t.get_float("ops.flag")


def test_thresholds_missing_file(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    with pytest.raises(ConfigError):
        config.thresholds({"RQA_BUNDLE_ROOT": str(tmp_path)})


def test_infra_ssm_name_follows_the_env_var_rule() -> None:
    # 03-architecture.md 4.4: key = variable name without RQA_, lower case.
    assert config.infra_ssm_name("RQA_DATA_BUCKET") == "/rqa/infra/data_bucket"
    assert config.infra_ssm_name("RQA_AURORA_CLUSTER_ARN") == "/rqa/infra/aurora_cluster_arn"
    assert config.infra_env_var("/rqa/infra/registry_table") == "RQA_REGISTRY_TABLE"
    for var in ("RQA_AURORA_DATABASE", "RQA_KB_ID", "RQA_WEB_URL"):
        assert config.infra_env_var(config.infra_ssm_name(var)) == var


@pytest.mark.parametrize("var", ["RQA_NOT_A_SETTING", "DATA_BUCKET", "rqa_data_bucket", ""])
def test_infra_ssm_name_rejects_unknown_variables(var: str) -> None:
    with pytest.raises(ConfigError):
        config.infra_ssm_name(var)


@pytest.mark.parametrize(
    "name", ["/rqa/models/compose", "/rqa/infra/nope", "/rqa/infra/DATA_BUCKET", "data_bucket"]
)
def test_infra_env_var_rejects_other_names(name: str) -> None:
    with pytest.raises(ConfigError):
        config.infra_env_var(name)


def test_setting_vars_lists_declared_variables() -> None:
    names = config.setting_vars()
    assert names[0] == "RQA_ENV"
    assert "RQA_TEST_PG_DSN" in names
    assert len(names) == len(set(names))

"""Typed settings, start values and bundle paths (03-architecture.md 4.2 · 4.3).

- settings(): environment variables -> typed values. Every field is optional at start-up; reading a
  missing one raises ConfigError ("inject only where used"). `.env` is never read automatically.
- thresholds(): config/thresholds.yaml, keys `{area}.{name}` or `{area}.{group}.{name}`. Reading an
  unknown key raises ConfigError so a typo never becomes a silent default.
- bundle_path(rel): the only way to open config/*.yaml and kg/*.yaml; the path must stay inside
  the bundle root (RQA_BUNDLE_ROOT; Lambda /var/task; locally the repository root).
- infra_ssm_name(var) / infra_env_var(name): SSM `/rqa/infra/{key}` <-> environment variable, key =
  the variable name without `RQA_`, lower case (03-architecture.md 4.4). CDK publishes with the
  first, `make env` reads back with the second.
"""

from __future__ import annotations

import functools
import os
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, Optional, overload

from rqa_common.errors import ConfigError

THRESHOLDS_FILE = "config/thresholds.yaml"
INFRA_SSM_PREFIX = "/rqa/infra/"
LAMBDA_ROOT = "/var/task"
_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){1,2}$")


class _Env:
    """Descriptor: one environment variable, read on access; missing -> ConfigError."""

    def __init__(self, var: str, default: Optional[str] = None) -> None:
        self.var = var
        self.default = default

    @overload
    def __get__(self, obj: None, objtype: Optional[type] = None) -> _Env: ...

    @overload
    def __get__(self, obj: Settings, objtype: Optional[type] = None) -> str: ...

    def __get__(self, obj: Optional[Settings], objtype: Optional[type] = None) -> Any:
        if obj is None:
            return self
        value = obj.environ.get(self.var) or self.default
        if not value:
            raise ConfigError(
                "missing environment variable " + self.var,
                hint="set " + self.var + " (03-architecture.md 4.3)",
            )
        return value


class Settings:
    """Environment variables of 03-architecture.md 4.3 (only those code reads)."""

    env = _Env("RQA_ENV")
    region = _Env("RQA_REGION")
    data_bucket = _Env("RQA_DATA_BUCKET")
    registry_table = _Env("RQA_REGISTRY_TABLE")
    aurora_cluster_arn = _Env("RQA_AURORA_CLUSTER_ARN")
    aurora_secret_arn = _Env("RQA_AURORA_SECRET_ARN")
    aurora_readonly_secret_arn = _Env("RQA_AURORA_READONLY_SECRET_ARN")
    aurora_database = _Env("RQA_AURORA_DATABASE", "rqa")
    kb_id = _Env("RQA_KB_ID")
    kb_data_source_id = _Env("RQA_KB_DATA_SOURCE_ID")
    runtime_arn = _Env("RQA_RUNTIME_ARN")
    cognito_user_pool_id = _Env("RQA_COGNITO_USER_POOL_ID")
    cognito_client_id = _Env("RQA_COGNITO_CLIENT_ID")
    cognito_domain = _Env("RQA_COGNITO_DOMAIN")
    web_url = _Env("RQA_WEB_URL")
    collect_sfn_arn = _Env("RQA_COLLECT_SFN_ARN")
    ingest_sfn_arn = _Env("RQA_INGEST_SFN_ARN")
    runtime_profile = _Env("RQA_RUNTIME_PROFILE")
    log_level = _Env("RQA_LOG_LEVEL", "INFO")
    git_sha = _Env("RQA_GIT_SHA")
    collector_contact = _Env("RQA_COLLECTOR_CONTACT")
    collect_browser = _Env("RQA_COLLECT_BROWSER", "off")  # "on": feature playwright (Q03)
    collect_harness = _Env("RQA_COLLECT_HARNESS", "off")  # "on": feature harness (Q05)
    rerank_region = _Env("RQA_RERANK_REGION")
    rerank_model_arn = _Env("RQA_RERANK_MODEL_ARN")
    gateway_url = _Env("RQA_GATEWAY_URL")  # Q13: the MCP URL of rqa-gw (Runtime -> tools)
    guardrail_input_id = _Env("RQA_GUARDRAIL_INPUT_ID")
    guardrail_input_version = _Env("RQA_GUARDRAIL_INPUT_VERSION")
    guardrail_output_id = _Env("RQA_GUARDRAIL_OUTPUT_ID")
    guardrail_output_version = _Env("RQA_GUARDRAIL_OUTPUT_VERSION")
    memory_id = _Env("RQA_MEMORY_ID")
    memory_client_ids = _Env("RQA_MEMORY_CLIENT_IDS")
    test_pg_dsn = _Env("RQA_TEST_PG_DSN")
    auth_mode = _Env("RQA_AUTH_MODE")

    def __init__(self, environ: Optional[Mapping[str, str]] = None) -> None:
        self.environ: Mapping[str, str] = dict(os.environ if environ is None else environ)

    def get(self, name: str) -> Optional[str]:
        """The value of a field, or None when it is not set (no ConfigError)."""
        field = type(self).__dict__.get(name)
        if not isinstance(field, _Env):
            raise ConfigError("unknown setting: " + name)
        return self.environ.get(field.var) or field.default


def setting_vars() -> tuple[str, ...]:
    """Every environment variable Settings knows, in declaration order."""
    return tuple(v.var for v in vars(Settings).values() if isinstance(v, _Env))


def infra_ssm_name(var: str) -> str:
    """`RQA_DATA_BUCKET` -> `/rqa/infra/data_bucket`. Only variables Settings knows."""
    if var not in setting_vars():
        raise ConfigError("not a known RQA_ environment variable: " + repr(var))
    return INFRA_SSM_PREFIX + var[len("RQA_") :].lower()


def infra_env_var(name: str) -> str:
    """`/rqa/infra/data_bucket` -> `RQA_DATA_BUCKET` (the reverse of infra_ssm_name)."""
    if not name.startswith(INFRA_SSM_PREFIX):
        raise ConfigError("not an /rqa/infra/ parameter: " + repr(name))
    var = "RQA_" + name[len(INFRA_SSM_PREFIX) :].upper()
    if var not in setting_vars() or infra_ssm_name(var) != name:
        raise ConfigError("unknown /rqa/infra/ key: " + repr(name))
    return var


def settings(environ: Optional[Mapping[str, str]] = None) -> Settings:
    """Settings read from the environment (or the given mapping, for tests and Glue)."""
    return Settings(environ)


def bundle_root(environ: Optional[Mapping[str, str]] = None) -> Path:
    """RQA_BUNDLE_ROOT, else /var/task in Lambda, else the nearest ancestor of cwd with config/."""
    env = os.environ if environ is None else environ
    root = env.get("RQA_BUNDLE_ROOT")
    if root:
        return Path(root).resolve()
    if env.get("AWS_LAMBDA_FUNCTION_NAME"):
        return Path(LAMBDA_ROOT)
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "config").is_dir():
            return candidate
    raise ConfigError("bundle root not found", hint="set RQA_BUNDLE_ROOT or run from the repo root")


def bundle_path(rel: str, environ: Optional[Mapping[str, str]] = None) -> Path:
    """Absolute path of a file in the bundle. `rel` must be relative and stay inside the root."""
    if not rel or Path(rel).is_absolute() or "\\" in rel:
        raise ConfigError("bundle path must be relative: " + repr(rel))
    root = bundle_root(environ)
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise ConfigError("bundle path leaves the bundle root: " + repr(rel))
    return path


class Thresholds(Mapping[str, Any]):
    """Flat `{area}.{name}` view of config/thresholds.yaml. Unknown key -> ConfigError."""

    def __init__(self, values: Mapping[str, Any], source: str = THRESHOLDS_FILE) -> None:
        self._values = dict(values)
        self._source = source

    def __getitem__(self, key: str) -> Any:
        try:
            return self._values[key]
        except KeyError:
            raise ConfigError(
                "unknown threshold key " + repr(key), hint="add it to " + self._source
            ) from None

    def __contains__(self, key: object) -> bool:
        return key in self._values

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def get_int(self, key: str) -> int:
        value = self[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError("threshold " + key + " is not an integer")
        return value

    def get_float(self, key: str) -> float:
        value = self[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError("threshold " + key + " is not a number")
        return float(value)


def _flatten(node: Mapping[str, Any], prefix: str, out: dict[str, Any]) -> None:
    for key, value in node.items():
        name = prefix + str(key)
        if isinstance(value, Mapping):
            _flatten(value, name + ".", out)
        else:
            if not _KEY_RE.match(name):
                raise ConfigError(
                    "bad threshold key " + repr(name), hint="{area}.{name} or {area}.{group}.{name}"
                )
            out[name] = value


def parse_thresholds(text: str, source: str = THRESHOLDS_FILE) -> Thresholds:
    """Parse thresholds YAML text (nested mappings are flattened with dots)."""
    try:
        import yaml
    except ImportError as e:  # pragma: no cover - depends on the installed extra
        raise ConfigError("PyYAML is not installed", hint="install rqa-common[yaml]") from e
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ConfigError("cannot parse " + source + ": " + type(e).__name__) from e
    if data is None:
        data = {}
    if not isinstance(data, Mapping):
        raise ConfigError(source + " must be a mapping")
    flat: dict[str, Any] = {}
    _flatten(data, "", flat)
    return Thresholds(flat, source)


@functools.lru_cache(maxsize=8)
def _load_thresholds(path: str) -> Thresholds:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError("cannot read " + THRESHOLDS_FILE, hint=str(path)) from e
    return parse_thresholds(text)


def thresholds(environ: Optional[Mapping[str, str]] = None) -> Thresholds:
    """Start values from config/thresholds.yaml (cached per file path)."""
    return _load_thresholds(str(bundle_path(THRESHOLDS_FILE, environ)))


def clear_cache() -> None:
    """Forget cached thresholds (tests, or a long-lived process after a config change)."""
    _load_thresholds.cache_clear()

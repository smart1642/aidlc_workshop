"""Ctx: CDK context -> typed, checked values (13-infra-security-ops.md 1.2 · 2).

- `account` and `allowed_accounts` are required and come from `-c` only (never cdk.json).
- The region string lives here once (REGION_DEFAULT); code reads `ctx.region`.
- `phase` picks a preset of layers (stacks / big switches) and features (switches inside stacks);
  `layers` replaces the preset, `features` adds (`+x` or `x`) or removes (`-x`) from it.
- A resource exists only when its feature AND that feature's layer are on (rule 1). Unknown names
  (rule 3) and broken dependencies (rule 4) fail before any stack is built.
- Keys of later cards are added by those cards (P01 reads only what its stacks use; P02 adds
  `map_concurrency` and `collector_contact` — the User-Agent contact, passed with -c only and
  never committed, D-028; P06 adds `runtime_idle_seconds`, `runtime_max_lifetime_seconds` and
  `cognito_domain_prefix`; Q03 adds `browser_memory_mb` — 2048, raised to 4096 if Chromium runs
  out of memory, 06-collect-dates.md 14.3); Q18 adds `alarm_email` — the operations SNS
  subscription, -c only and never committed — and `s3_export_expire_days`; Q05 adds
  `harness_timeout_seconds` and `harness_max_iterations` of the Harness rqa_collect_harness, 14.4;
  Q17 adds `github_repo` — required while feature `oidc_ci` is on, -c only and never committed —
  `github_env` and `github_oidc_provider_arn`).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from aws_cdk import aws_logs as logs
from constructs import Node

REGION_DEFAULT = "ap-northeast-2"
RERANK_REGION_DEFAULT = "ap-northeast-1"  # Q11: Rerank only (13 2.1 `rerank_region`)
# Phase 1 during P00~P09; the first Q card (Q01) raised the default to 2 (14-delivery-plan.md 3.3).
PHASE_DEFAULT = 2
# rqa-collect-browser memory (Q03, 06 14.3): 2 GB, 4 GB when Chromium runs out (H-42)
BROWSER_MEMORY_MB = (2048, 3008, 4096)
# Harness rqa_collect_harness (Q05, 06 14.4): the invokeHarness Task stops at 15 minutes, so the
# Harness's own limit stays under it (it keeps running after the Task times out).
HARNESS_TIMEOUT_MAX = 900
HARNESS_ITERATIONS_MAX = 100
GUARDRAIL_PROFILE_DEFAULT = "apac.guardrail.v1:0"  # Q14: Standard tier profile (09 11.1)
GUARDRAIL_PROFILE_RE = re.compile(r"^[a-z]+\.guardrail\.v\d+:\d+$")
MEMORY_EXPIRY_DEFAULT = 30  # Q14: AgentCore Memory event expiry in days (7..365)
ACCOUNT_RE = re.compile(r"^\d{12}$")
REGION_RE = re.compile(r"^[a-z]{2}(-[a-z]+)+-\d$")
# Cognito domain prefix: lower case letters, digits and hyphens, no reserved words.
DOMAIN_PREFIX_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
# Cognito callback fallback (13 3.6): the CloudFront site root, https and a trailing slash.
WEB_ORIGIN_RE = re.compile(r"^https://[a-z0-9.-]+\.[a-z]{2,}/$")
DOMAIN_RESERVED = ("aws", "amazon", "cognito")
# GitHub OIDC (Q17, 13 5.2 · 9.1): `owner/repo`, the deploy environment name and an existing
# account provider to reuse instead of creating one (an account holds one provider per URL).
GITHUB_REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")
GITHUB_ENV_RE = re.compile(r"^[A-Za-z0-9._-]{1,255}$")
GITHUB_ENV_DEFAULT = "rqa-deploy"
OIDC_PROVIDER_ARN_RE = re.compile(
    r"^arn:aws[a-z-]*:iam::\d{12}:oidc-provider/token\.actions\.githubusercontent\.com$"
)
# Operations SNS e-mail (13 2.1 `alarm_email`, Q18): passed with -c only and never committed.
EMAIL_RE = re.compile(r"^[^@\s,;()<>]+@[^@\s,;()<>]+\.[a-zA-Z]{2,}$")
# AgentCore Runtime session limits (13 2.1, received decision infra-R9: values written out).
RUNTIME_IDLE_MAX = 28800

ENVS = ("dev", "stg", "prod")
PROFILES = ("dev", "prodlike")
VECTORS = ("aurora", "s3vectors")
NAG_LEVELS = ("warn", "error")
_R = logs.RetentionDays
LOG_RETENTION: dict[int, logs.RetentionDays] = {
    1: _R.ONE_DAY,
    3: _R.THREE_DAYS,
    5: _R.FIVE_DAYS,
    7: _R.ONE_WEEK,
    14: _R.TWO_WEEKS,
    30: _R.ONE_MONTH,
    60: _R.TWO_MONTHS,
    90: _R.THREE_MONTHS,
    120: _R.FOUR_MONTHS,
    150: _R.FIVE_MONTHS,
    180: _R.SIX_MONTHS,
    365: _R.ONE_YEAR,
    400: _R.THIRTEEN_MONTHS,
    545: _R.EIGHTEEN_MONTHS,
    731: _R.TWO_YEARS,
    1827: _R.FIVE_YEARS,
    3653: _R.TEN_YEARS,
}

LAYERS = ("base", "aurora", "kb", "agent", "ingest", "web", "obs", "harness")
# Layer -> layer it needs (2.2: kb needs aurora).
LAYER_DEPENDS = {"kb": "aurora", "harness": "agent"}  # harness lives in RqaAgent (Q05)
PHASE_LAYERS: dict[int, frozenset[str]] = {
    1: frozenset({"base", "aurora", "kb", "agent", "ingest", "web"}),
    2: frozenset({"base", "aurora", "kb", "agent", "ingest", "web", "obs"}),
}

# Feature -> the layer whose stack holds it (2.2 table).
FEATURE_LAYER: dict[str, str] = {
    "kb_main": "kb",
    "ddl": "aurora",
    "cognito": "base",
    "runtime": "agent",
    "ssm_models": "agent",
    "collect_sfn": "ingest",
    "ingest_sfn": "ingest",
    "glue_load": "ingest",
    "web_api": "web",
    "spa": "web",
    "gateway": "agent",
    "policy": "agent",
    "tool_lambdas": "agent",
    "memory": "agent",
    "guardrails": "agent",
    "ingest_guard": "agent",
    "harness": "harness",
    "playwright": "ingest",
    "scheduler": "ingest",
    "textract": "ingest",
    "map_b": "ingest",
    "glue_split": "ingest",
    "sns_revision": "ingest",
    "oidc_ci": "base",
    "pretoken_lambda": "base",
    "s3_tables": "base",
    "kb_compare": "kb",
    "rerank": "agent",
}
# Feature -> feature it needs (rule 4). ddl -> layer aurora holds through FEATURE_LAYER.
FEATURE_DEPENDS = {
    "policy": "gateway",
    "gateway": "tool_lambdas",
    "kb_main": "ddl",
    "scheduler": "collect_sfn",
    "map_b": "ingest_guard",
    "glue_split": "glue_load",
    "runtime": "kb_main",
    "tool_lambdas": "kb_main",  # Q13: the search tool reads the KB
    "web_api": "runtime",
    "rerank": "runtime",
    "memory": "runtime",
    "guardrails": "runtime",
}
_PHASE1_FEATURES = frozenset(
    {
        "kb_main",
        "ddl",
        "cognito",
        "runtime",
        "ssm_models",
        "collect_sfn",
        "ingest_sfn",
        "glue_load",
        "web_api",
        "spa",
    }
)
PHASE_FEATURES: dict[int, frozenset[str]] = {
    1: _PHASE1_FEATURES,
    2: _PHASE1_FEATURES
    | {
        "gateway",
        "policy",
        "tool_lambdas",
        "memory",
        "guardrails",
        "ingest_guard",
        "playwright",
        "scheduler",
        "textract",
        "map_b",
        "glue_split",
        "sns_revision",
        "oidc_ci",
        "rerank",
    },
}


class ContextError(ValueError):
    """A context value that must stop `cdk synth`."""


def _text(raw: Mapping[str, Any], key: str, default: str | None = None) -> str:
    value = raw.get(key, default)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ContextError("context `" + key + "` is required (pass -c " + key + "=...)")
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        raise ContextError("context `" + key + "` must be a string")
    return str(value).strip()


def _int(raw: Mapping[str, Any], key: str, default: int) -> int:
    value = raw.get(key, default)
    if isinstance(value, bool):
        raise ContextError("context `" + key + "` must be an integer")
    try:
        return int(str(value).strip())
    except ValueError:
        raise ContextError("context `" + key + "` must be an integer, got " + repr(value)) from None


def _float(raw: Mapping[str, Any], key: str, default: float) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool):
        raise ContextError("context `" + key + "` must be a number")
    try:
        return float(str(value).strip())
    except ValueError:
        raise ContextError("context `" + key + "` must be a number, got " + repr(value)) from None


def _bool(raw: Mapping[str, Any], key: str, default: bool) -> bool:
    value = raw.get(key, default)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "1", "yes"):
        return True
    if text in ("false", "0", "no"):
        return False
    raise ContextError("context `" + key + "` must be true or false, got " + repr(value))


def _list(raw: Mapping[str, Any], key: str) -> list[str] | None:
    """Comma-separated string (`-c layers=base,aurora`) or a JSON list; None when absent."""
    value = raw.get(key)
    if value is None:
        return None
    items = value if isinstance(value, list) else str(value).split(",")
    return [str(item).strip() for item in items if str(item).strip()]


def _choice(value: str, key: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise ContextError("context `" + key + "` must be one of " + ", ".join(allowed))
    return value


def resolve_layers(phase: int, given: list[str] | None) -> frozenset[str]:
    layers = frozenset(given) if given is not None else PHASE_LAYERS[phase]
    unknown = sorted(layers - set(LAYERS))
    if unknown:
        raise ContextError("unknown layers: " + ", ".join(unknown))
    if "base" not in layers:
        raise ContextError("layer `base` cannot be turned off (RqaSecurity and RqaData need it)")
    for layer, needs in LAYER_DEPENDS.items():
        if layer in layers and needs not in layers:
            raise ContextError("layer `" + layer + "` needs layer `" + needs + "`")
    return layers


def resolve_features(phase: int, given: list[str] | None) -> frozenset[str]:
    features = set(PHASE_FEATURES[phase])
    for item in given or []:
        sign, name = (item[0], item[1:]) if item[0] in "+-" else ("+", item)
        if name not in FEATURE_LAYER:
            raise ContextError("unknown feature: " + name)
        if sign == "+":
            features.add(name)
        else:
            features.discard(name)
    return frozenset(features)


def check_dependencies(layers: frozenset[str], features: frozenset[str]) -> None:
    def effective(name: str) -> bool:
        return name in features and FEATURE_LAYER[name] in layers

    for feature, needs in FEATURE_DEPENDS.items():
        if effective(feature) and not effective(needs):
            raise ContextError("feature `" + feature + "` needs feature `" + needs + "`")


def check_snapshot_key(final_snapshot: bool, key_retained: bool) -> None:
    """A final Aurora snapshot is useless once its KMS key is deleted (6.4)."""
    if final_snapshot and not key_retained:
        raise ContextError("aurora_final_snapshot=true needs the KMS key removal policy RETAIN")


def _github(
    raw: Mapping[str, Any], features: frozenset[str], layers: frozenset[str]
) -> tuple[str, str, str]:
    """(`github_repo`, `github_env`, `github_oidc_provider_arn`); the repository is required
    while feature `oidc_ci` is on (its roles trust exactly that repository, 13 5.2)."""
    repo = str(raw.get("github_repo") or "").strip()
    if repo and not GITHUB_REPO_RE.match(repo):
        raise ContextError("github_repo must look like owner/repo")
    if not repo and "oidc_ci" in features and FEATURE_LAYER["oidc_ci"] in layers:
        raise ContextError(
            "context `github_repo` is required while feature oidc_ci is on "
            "(-c github_repo=owner/repo, or -c features=-oidc_ci)"
        )
    env = _text(raw, "github_env", GITHUB_ENV_DEFAULT)
    if not GITHUB_ENV_RE.match(env):
        raise ContextError("github_env: letters, digits, '.', '_' and '-' only")
    arn = str(raw.get("github_oidc_provider_arn") or "").strip()
    if arn and not OIDC_PROVIDER_ARN_RE.match(arn):
        raise ContextError(
            "github_oidc_provider_arn must be the token.actions.githubusercontent.com provider"
        )
    return repo, env, arn


@dataclass(frozen=True)
class Ctx:
    account: str
    allowed_accounts: tuple[str, ...]
    region: str = REGION_DEFAULT
    env: str = "dev"
    profile: str = "dev"
    phase: int = PHASE_DEFAULT
    layers: frozenset[str] = PHASE_LAYERS[1]
    features: frozenset[str] = PHASE_FEATURES[1]
    vector: str = "aurora"
    aurora_engine_version: str = "16.6"
    aurora_min_acu: float = 0.0
    aurora_max_acu: float = 4.0
    aurora_auto_pause_seconds: int = 300
    aurora_final_snapshot: bool = False
    log_retention_days: int = 14
    s3_noncurrent_days: int = 7
    nag_level: str = "warn"
    map_concurrency: int = 5
    collector_contact: str = ""
    runtime_idle_seconds: int = 900
    runtime_max_lifetime_seconds: int = 28800
    cognito_domain_prefix: str = ""
    web_reserved_concurrency: int = 10
    web_origin: str = ""
    rerank_region: str = RERANK_REGION_DEFAULT
    github_repo: str = ""
    github_env: str = GITHUB_ENV_DEFAULT
    github_oidc_provider_arn: str = ""
    browser_memory_mb: int = 2048
    harness_timeout_seconds: int = 600
    harness_max_iterations: int = 30
    guardrail_profile: str = GUARDRAIL_PROFILE_DEFAULT
    memory_expiry_days: int = MEMORY_EXPIRY_DEFAULT
    alarm_email: str = ""
    s3_export_expire_days: int = 30

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> Ctx:
        account = _text(raw, "account")
        if not ACCOUNT_RE.match(account):
            raise ContextError("context `account` must be 12 digits")
        allowed = _list(raw, "allowed_accounts")
        if not allowed:
            raise ContextError("context `allowed_accounts` is required (comma-separated)")
        for item in allowed:
            if not ACCOUNT_RE.match(item):
                raise ContextError("every `allowed_accounts` entry must be 12 digits")
        region = _text(raw, "region", REGION_DEFAULT)
        if not REGION_RE.match(region):
            raise ContextError("context `region` is not a region name: " + repr(region))
        phase = _int(raw, "phase", PHASE_DEFAULT)
        if phase not in PHASE_LAYERS:
            raise ContextError("context `phase` must be 1 or 2")
        layers = resolve_layers(phase, _list(raw, "layers"))
        features = resolve_features(phase, _list(raw, "features"))
        check_dependencies(layers, features)
        min_acu = _float(raw, "aurora_min_acu", 0.0)
        max_acu = _float(raw, "aurora_max_acu", 4.0)
        if not 0 <= min_acu <= max_acu or max_acu < 1 or (min_acu * 2) % 1 or (max_acu * 2) % 1:
            raise ContextError("aurora ACU: 0 <= min <= max, max >= 1, steps of 0.5")
        pause = _int(raw, "aurora_auto_pause_seconds", 300)
        if not 300 <= pause <= 86400:
            raise ContextError("aurora_auto_pause_seconds must be 300..86400")
        retention = _int(raw, "log_retention_days", 14)
        if retention not in LOG_RETENTION:
            raise ContextError("log_retention_days must be a CloudWatch retention value")
        noncurrent = _int(raw, "s3_noncurrent_days", 7)
        if noncurrent < 1:
            raise ContextError("s3_noncurrent_days must be at least 1")
        map_concurrency = _int(raw, "map_concurrency", 5)
        if not 1 <= map_concurrency <= 40:
            raise ContextError("map_concurrency must be 1..40")
        contact = str(raw.get("collector_contact") or "").strip()
        if len(contact) > 200 or any(c in contact for c in "\r\n()"):
            raise ContextError("collector_contact: one short line without parentheses")
        idle = _int(raw, "runtime_idle_seconds", 900)
        lifetime = _int(raw, "runtime_max_lifetime_seconds", 28800)
        if not 60 <= idle <= lifetime <= RUNTIME_IDLE_MAX:
            raise ContextError(
                "runtime: 60 <= runtime_idle_seconds <= runtime_max_lifetime_seconds <= 28800"
            )
        prefix = str(raw.get("cognito_domain_prefix") or "").strip()
        if prefix and (
            not DOMAIN_PREFIX_RE.match(prefix) or any(w in prefix for w in DOMAIN_RESERVED)
        ):
            raise ContextError(
                "cognito_domain_prefix: lower case letters, digits, hyphens; no aws/amazon/cognito"
            )
        web_concurrency = _int(raw, "web_reserved_concurrency", 10)
        if not 0 <= web_concurrency <= 100:
            raise ContextError("web_reserved_concurrency must be 0..100")
        web_origin = str(raw.get("web_origin") or "").strip()
        if web_origin and not WEB_ORIGIN_RE.match(web_origin):
            raise ContextError("web_origin must look like https://d1234abcd.cloudfront.net/")
        rerank_region = _text(raw, "rerank_region", RERANK_REGION_DEFAULT)
        if not REGION_RE.match(rerank_region):
            raise ContextError(
                "context `rerank_region` is not a region name: " + repr(rerank_region)
            )
        github_repo, github_env, oidc_arn = _github(raw, features, layers)
        browser_memory = _int(raw, "browser_memory_mb", 2048)
        if browser_memory not in BROWSER_MEMORY_MB:
            raise ContextError("browser_memory_mb must be 2048, 3008 or 4096")
        harness_timeout = _int(raw, "harness_timeout_seconds", 600)
        if not 60 <= harness_timeout <= HARNESS_TIMEOUT_MAX:
            raise ContextError("harness_timeout_seconds must be 60..900 (invokeHarness Task limit)")
        harness_iterations = _int(raw, "harness_max_iterations", 30)
        if not 1 <= harness_iterations <= HARNESS_ITERATIONS_MAX:
            raise ContextError("harness_max_iterations must be 1..100")
        guardrail_profile = _text(raw, "guardrail_profile", GUARDRAIL_PROFILE_DEFAULT)
        if not GUARDRAIL_PROFILE_RE.match(guardrail_profile):
            raise ContextError(
                "context `guardrail_profile` must look like apac.guardrail.v1:0: "
                + repr(guardrail_profile)
            )
        memory_expiry = _int(raw, "memory_expiry_days", MEMORY_EXPIRY_DEFAULT)
        if not 7 <= memory_expiry <= 365:
            raise ContextError("memory_expiry_days must be 7..365")
        alarm_email = str(raw.get("alarm_email") or "").strip()
        if alarm_email and (len(alarm_email) > 254 or not EMAIL_RE.match(alarm_email)):
            raise ContextError("alarm_email must be one e-mail address")
        export_days = _int(raw, "s3_export_expire_days", 30)
        if not 1 <= export_days <= 365:
            raise ContextError("s3_export_expire_days must be 1..365")
        engine = _text(raw, "aurora_engine_version", "16.6")
        if not re.match(r"^\d+\.\d+$", engine):
            raise ContextError("aurora_engine_version must look like 16.6")
        return cls(
            account=account,
            allowed_accounts=tuple(allowed),
            region=region,
            env=_choice(_text(raw, "env", "dev"), "env", ENVS),
            profile=_choice(_text(raw, "profile", "dev"), "profile", PROFILES),
            phase=phase,
            layers=layers,
            features=features,
            vector=_choice(_text(raw, "vector", "aurora"), "vector", VECTORS),
            aurora_engine_version=engine,
            aurora_min_acu=min_acu,
            aurora_max_acu=max_acu,
            aurora_auto_pause_seconds=pause,
            aurora_final_snapshot=_bool(raw, "aurora_final_snapshot", False),
            log_retention_days=retention,
            s3_noncurrent_days=noncurrent,
            nag_level=_choice(_text(raw, "nag_level", "warn"), "nag_level", NAG_LEVELS),
            map_concurrency=map_concurrency,
            collector_contact=contact,
            runtime_idle_seconds=idle,
            runtime_max_lifetime_seconds=lifetime,
            cognito_domain_prefix=prefix,
            web_reserved_concurrency=web_concurrency,
            web_origin=web_origin,
            rerank_region=rerank_region,
            github_repo=github_repo,
            github_env=github_env,
            github_oidc_provider_arn=oidc_arn,
            browser_memory_mb=browser_memory,
            harness_timeout_seconds=harness_timeout,
            harness_max_iterations=harness_iterations,
            guardrail_profile=guardrail_profile,
            memory_expiry_days=memory_expiry,
            alarm_email=alarm_email,
            s3_export_expire_days=export_days,
        )

    @classmethod
    def from_node(cls, node: Node) -> Ctx:
        """Read every key this class knows from the app's context."""
        keys = list(cls.__dataclass_fields__)
        raw = {key: node.try_get_context(key) for key in keys}
        return cls.from_mapping({k: v for k, v in raw.items() if v is not None})

    def assert_allowed_account(self) -> None:
        if self.account not in self.allowed_accounts:
            raise ContextError("account is not in allowed_accounts: synth stopped")

    def on(self, layer: str) -> bool:
        if layer not in LAYERS:
            raise ContextError("unknown layer: " + layer)
        return layer in self.layers

    def feature(self, name: str) -> bool:
        if name not in FEATURE_LAYER:
            raise ContextError("unknown feature: " + name)
        return name in self.features and FEATURE_LAYER[name] in self.layers

    @property
    def domain_prefix(self) -> str:
        """Hosted UI prefix: context value, else `rqa-{env}-{last 4 digits of the account}`."""
        return self.cognito_domain_prefix or "rqa-" + self.env + "-" + self.account[-4:]

    @property
    def log_retention(self) -> logs.RetentionDays:
        return LOG_RETENTION[self.log_retention_days]

    @property
    def prodlike(self) -> bool:
        return self.profile == "prodlike"

    @property
    def key_retained(self) -> bool:
        """KMS key RETAIN: prodlike, or a final snapshot that needs the key (6.4)."""
        return self.prodlike or self.aurora_final_snapshot

    @property
    def availability_zones(self) -> tuple[str, str]:
        """The two subnet AZs (2a · 2c in Seoul), built from the region so no lookup is needed."""
        return (self.region + "a", self.region + "c")

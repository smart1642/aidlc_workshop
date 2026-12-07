"""Resource names in one place (03-architecture.md 4.1, 13-infra-security-ops.md 1.1).

`rqa-{area}-{role}` for regional names, `rqa-{use}-{account}` for globally unique S3 names,
`rqa/{name}` for secrets, `/rqa/infra/{key}` for SSM (key rule shared with rqa_common.config).
"""

from __future__ import annotations

import re

from rqa_cdk.config import Ctx
from rqa_common.config import infra_ssm_name

PREFIX = "rqa"
_PART_RE = re.compile(r"^[a-z][a-z0-9-]*[a-z0-9]$")


def name(*parts: str) -> str:
    """`name("aurora", "ddl")` -> `rqa-aurora-ddl`."""
    for part in parts:
        if not _PART_RE.match(part):
            raise ValueError("name parts are lower case letters, digits and hyphens: " + part)
    return "-".join((PREFIX, *parts))


def bucket(ctx: Ctx, use: str) -> str:
    """`bucket(ctx, "data")` -> `rqa-data-{account}`."""
    return name(use) + "-" + ctx.account


def secret(role: str) -> str:
    """`secret("aurora-etl")` -> `rqa/aurora-etl`."""
    if not _PART_RE.match(role):
        raise ValueError("secret names are lower case letters, digits and hyphens: " + role)
    return PREFIX + "/" + role


def ssm_infra(env_var: str) -> str:
    """`ssm_infra("RQA_DATA_BUCKET")` -> `/rqa/infra/data_bucket` (03-architecture.md 4.4)."""
    return infra_ssm_name(env_var)


# Fixed names used by more than one module.
REGISTRY_TABLE = name("registry")
AURORA_CLUSTER = name("aurora")
AURORA_DATABASE = "rqa"
DATA_KEY_ALIAS = "alias/" + name("data")
# Operations SNS topic: created by RqaObservability (Q18), published to by name from the collect
# (Q04) and ingest (Q09) state machines (13 5 rule 5).
OPS_TOPIC = name("ops")
# DB users -> secret names (04-data-model.md 5). Order is the table order there.
DB_USERS: dict[str, str] = {
    "rqa_kb": secret("aurora-kb"),
    "rqa_etl": secret("aurora-etl"),
    "rqa_app": secret("aurora-app"),
    "rqa_logwriter": secret("aurora-logwriter"),
    "rqa_readonly": secret("aurora-readonly"),
}
LAW_API_SECRET = secret("law-api")
# Cognito (P06, 13 3.3): kept in RqaData so users and `sub` survive `make pause` / `make down`.
USER_POOL = name("users")
SPA_CLIENT = name("spa")
# Groups in rank order, highest first (11-web.md: admin > dev > reviewer > user).
COGNITO_GROUPS = ("admin", "dev", "reviewer", "user")
SPA_CALLBACK_LOCAL = "http://localhost:5173/"
# Q17 (13 3.3 · 5.2): the eval job's M2M client, its secret and the resource server of its scope.
CI_M2M_CLIENT = name("ci", "m2m")
CI_COGNITO_SECRET = secret("ci-cognito")
API_RESOURCE_SERVER = name("api")
# AgentCore Runtime (P06, 13 3.4). The service takes [a-zA-Z][a-zA-Z0-9_]{0,47} only, so the
# runtime itself is `rqa_qa_runtime`; its role keeps the hyphen name `rqa-qa-runtime` (D-118).
RUNTIME_NAME = "rqa_qa_runtime"
# Harness of the collect AI assist (Q05, 06 14.4). The service takes [a-zA-Z][a-zA-Z0-9_]{0,39}
# only, so the baseline name `rqa-collect-harness` becomes `rqa_collect_harness` (D-160, as
# D-118); its role keeps the hyphen name `rqa-collect-runtime`.
HARNESS_NAME = "rqa_collect_harness"
# Web (P07, 13 3.6): FastAPI Lambda (make pause / resume use this name too, scripts/ops.sh) and
# the CognitoCallback custom resource handler.
WEB_API_FUNCTION = name("web", "api")
WEB_CFG_FUNCTION = name("web", "cfg")
PRETOKEN_FUNCTION = name("pretoken")  # Q13 feature pretoken_lambda (rqa_role claim)

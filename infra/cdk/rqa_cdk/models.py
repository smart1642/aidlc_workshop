"""Model IDs from config/models.yaml for CDK (03-architecture.md 4.4, D-100).

P05: the KB embedding model (`kb_embedding`). P06: the models the Runtime may call and their
ARNs (global inference profile + the foundation models it routes to). Q11: the rerank model ARN
in the rerank region. The model ID is never
written in CDK code; ARNs are built here with the stack's region and account.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml
from aws_cdk import ArnFormat, Stack

from rqa_cdk.config import ContextError

REPO_ROOT = Path(__file__).resolve().parents[3]
MODELS_FILE = REPO_ROOT / "config" / "models.yaml"


def load_models(path: Path = MODELS_FILE) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ContextError(str(path) + " must be a mapping")
    return data


def embedding(path: Path = MODELS_FILE) -> tuple[str, int]:
    """(model_id, dimensions) of `kb_embedding`."""
    entry = load_models(path).get("kb_embedding") or {}
    model_id, dims = entry.get("model_id"), entry.get("dimensions")
    if not isinstance(model_id, str) or not model_id or not isinstance(dims, int) or dims < 1:
        raise ContextError("config/models.yaml kb_embedding needs model_id and dimensions")
    return model_id, dims


def rerank_model_id(path: Path = MODELS_FILE) -> str:
    """`rerank.model_id` (Q11): the model the search tool reranks with in the rerank region."""
    entry = load_models(path).get("rerank") or {}
    model_id = entry.get("model_id")
    if not isinstance(model_id, str) or not model_id or model_id.startswith(BEDROCK_PREFIX):
        raise ContextError("config/models.yaml rerank needs a plain Bedrock model_id")
    return model_id


def rerank_model_arn(stack: Stack, region: str, path: Path = MODELS_FILE) -> str:
    """`arn:aws:bedrock:{rerank_region}::foundation-model/{model_id}` (no account part)."""
    return stack.format_arn(
        service="bedrock",
        region=region,
        account="",
        resource="foundation-model",
        resource_name=rerank_model_id(path),
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )


def foundation_model_arn(stack: Stack, model_id: str) -> str:
    """`arn:aws:bedrock:{region}::foundation-model/{model_id}` (no account part)."""
    return stack.format_arn(
        service="bedrock",
        account="",
        resource="foundation-model",
        resource_name=model_id,
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )


BEDROCK_PREFIX = "bedrock/"
# Nodes the Runtime reads (09 7); `grader` runs in the eval script (P08), not in the Runtime.
RUNTIME_NODES = ("query", "router", "compose", "evaluate")


def runtime_model_ids(path: Path = MODELS_FILE) -> list[str]:
    """Bedrock IDs the Runtime may call: `allowed[]` without the models only `grader` uses
    (13 5.1: Haiku and Sonnet in phase 1, Opus is not for the Runtime)."""
    data = load_models(path)
    nodes = data.get("nodes") or {}
    allowed = [str(m) for m in data.get("allowed") or []]
    if not allowed or not isinstance(nodes, dict):
        raise ContextError("config/models.yaml needs nodes and allowed[]")
    used = {str((nodes.get(n) or {}).get("model_id")) for n in RUNTIME_NODES}
    grader_only = {str((nodes.get("grader") or {}).get("model_id"))} - used
    ids = [m for m in allowed if m not in grader_only]
    missing = sorted(used - set(allowed))
    if missing:
        raise ContextError(
            "config/models.yaml: node models not in allowed[]: " + ", ".join(missing)
        )
    return [m[len(BEDROCK_PREFIX) :] if m.startswith(BEDROCK_PREFIX) else m for m in ids]


def harness_model(path: Path = MODELS_FILE) -> tuple[str, int]:
    """(Bedrock model ID, max output tokens per invocation) of the Harness (Q05, 06 14.4): the
    top-level `harness` entry of config/models.yaml, which must be in `allowed[]`."""
    from rqa_common.errors import ConfigError
    from rqa_common.models import parse_entry

    data = load_models(path)
    try:
        cfg = parse_entry("harness", data.get("harness"))
    except ConfigError as e:
        raise ContextError("config/models.yaml harness: " + str(e)) from None
    if cfg.model_id not in [str(m) for m in data.get("allowed") or []]:
        raise ContextError("config/models.yaml harness model is not in allowed[]")
    if cfg.max_tokens is None:
        raise ContextError("config/models.yaml harness needs max_tokens")
    model_id = cfg.model_id
    base = model_id[len(BEDROCK_PREFIX) :] if model_id.startswith(BEDROCK_PREFIX) else model_id
    return base, cfg.max_tokens


def node_model_ids(nodes: Iterable[str], path: Path = MODELS_FILE) -> list[str]:
    """Bedrock IDs (without `bedrock/`) of the given `nodes` entries (Q08: `compare` for
    rqa-compare-lambda). Each must be in `allowed[]` (D-060)."""
    data = load_models(path)
    table = data.get("nodes") or {}
    allowed = {str(m) for m in data.get("allowed") or []}
    out: list[str] = []
    for node in nodes:
        model_id = (table.get(node) or {}).get("model_id") if isinstance(table, dict) else None
        if not isinstance(model_id, str) or model_id not in allowed:
            raise ContextError(
                "config/models.yaml: node " + node + " needs a model_id that is in allowed[]"
            )
        bare = model_id[len(BEDROCK_PREFIX) :] if model_id.startswith(BEDROCK_PREFIX) else model_id
        if bare not in out:
            out.append(bare)
    return out


def invoke_arns(stack: Stack, model_ids: Iterable[str]) -> list[str]:
    """ARNs for `bedrock:InvokeModel*`: a `global.` / `apac.` profile in this account and region,
    plus the foundation model behind it in any region (the profile routes the call; H-77)."""
    out: list[str] = []
    for model_id in model_ids:
        prefix, _, base = model_id.partition(".")
        if prefix in ("global", "apac", "us", "eu", "jp", "au") and base:
            out.append(
                stack.format_arn(
                    service="bedrock",
                    resource="inference-profile",
                    resource_name=model_id,
                    arn_format=ArnFormat.SLASH_RESOURCE_NAME,
                )
            )
            out.append("arn:" + stack.partition + ":bedrock:*::foundation-model/" + base)
            if prefix == "global":
                out.append("arn:" + stack.partition + ":bedrock:::foundation-model/" + base)
        else:
            out.append(foundation_model_arn(stack, model_id))
    return out


# Q17 (13 5.2 `rqa-ci-github`): the eval job runs the query node (retrieval pass) and the grader.
EVAL_NODES = ("query", "grader")


def eval_model_ids(path: Path = MODELS_FILE) -> list[str]:
    """Bedrock IDs the evaluation job calls itself: the query node and the grader."""
    nodes = load_models(path).get("nodes") or {}
    ids = []
    for node in EVAL_NODES:
        model_id = (nodes.get(node) or {}).get("model_id") if isinstance(nodes, dict) else None
        if not isinstance(model_id, str) or not model_id:
            raise ContextError("config/models.yaml nodes." + node + ".model_id is missing")
        bare = model_id[len(BEDROCK_PREFIX) :] if model_id.startswith(BEDROCK_PREFIX) else model_id
        if bare not in ids:
            ids.append(bare)
    return ids

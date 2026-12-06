"""Model IDs from config/models.yaml for CDK (03-architecture.md 4.4, D-100).

P05: the KB embedding model (`kb_embedding`). The model ID is never written in CDK code; its
foundation-model ARN is built here with the stack's region.
"""

from __future__ import annotations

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


def foundation_model_arn(stack: Stack, model_id: str) -> str:
    """`arn:aws:bedrock:{region}::foundation-model/{model_id}` (no account part)."""
    return stack.format_arn(
        service="bedrock",
        account="",
        resource="foundation-model",
        resource_name=model_id,
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )

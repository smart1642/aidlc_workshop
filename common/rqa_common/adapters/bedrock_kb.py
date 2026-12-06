"""`VectorSearch` port on Bedrock Knowledge Bases Retrieve (07-kb.md, 09-retrieval-agent.md 2 · 3,
P06). KB ID from RQA_KB_ID.

`retrieve(query, filters=..., k=...)` asks for HYBRID search and turns the neutral filter of the
tools (`{"all": [{"key", "op", "value"}]}`, ops eq / ne / in / lte / gt over kb_metadata fields)
into the KB filter (`andAll` / `equals` / `notEquals` / `in` / `lessThanOrEquals` /
`greaterThan`). One condition is sent alone (`andAll` needs two or more). Results come back as
`{"text", "score", "metadata"}` like the fake. HYBRID with filters on this KB is checked at the
first deploy (HANDOFF H-79).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import ConfigError, InvalidError, from_boto

OPS = {
    "eq": "equals",
    "ne": "notEquals",
    "in": "in",
    "lte": "lessThanOrEquals",
    "gt": "greaterThan",
}
SEARCH_TYPE = "HYBRID"


def kb_filter(filters: Optional[Mapping[str, Any]]) -> Optional[dict[str, Any]]:
    """Neutral filter -> Bedrock KB filter (None when there is no condition)."""
    conds = list((filters or {}).get("all") or [])
    out: list[dict[str, Any]] = []
    for cond in conds:
        op = OPS.get(str(cond.get("op")))
        if op is None or not cond.get("key"):
            raise InvalidError("unknown KB filter condition " + repr(cond), hint="filter")
        out.append({op: {"key": str(cond["key"]), "value": cond.get("value")}})
    if not out:
        return None
    if len(out) == 1:
        return out[0]
    return {"andAll": out}


class BedrockKb:
    """Built by every `runtime("aws")`; the KB ID and the client are needed only on `retrieve`."""

    def __init__(
        self, kb_id: Optional[str] = None, client: Any = None, search_type: str = SEARCH_TYPE
    ) -> None:
        self.kb_id = kb_id
        self._client = client
        # HYBRID by default; the evaluator switches it to SEMANTIC for GR-17 (eval --search-type)
        self.search_type = search_type

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - boto3
            import boto3
            from botocore.config import Config

            from rqa_common.config import thresholds

            config = Config(
                retries={"max_attempts": 1, "mode": "standard"},
                read_timeout=max(1, thresholds().get_int("tools.kb_timeout_s")),
                connect_timeout=3,
            )
            self._client = boto3.client(
                "bedrock-agent-runtime", region_name=settings().region or None, config=config
            )
        return self._client

    def retrieve(self, query: str, *, filters: dict[str, Any], k: int = 30) -> list[dict[str, Any]]:
        if not self.kb_id:
            self.kb_id = settings().environ.get("RQA_KB_ID") or None
        if not self.kb_id:
            raise ConfigError("RQA_KB_ID is not set")
        vector: dict[str, Any] = {"numberOfResults": int(k), "overrideSearchType": self.search_type}
        translated = kb_filter(filters)
        if translated is not None:
            vector["filter"] = translated
        try:
            response = self._get_client().retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={"text": query},
                retrievalConfiguration={"vectorSearchConfiguration": vector},
            )
        except Exception as e:
            raise from_boto(e) from e
        out: list[dict[str, Any]] = []
        for r in response.get("retrievalResults") or []:
            out.append(
                {
                    "text": str((r.get("content") or {}).get("text") or ""),
                    "score": float(r.get("score") or 0.0),
                    "metadata": dict(r.get("metadata") or {}),
                }
            )
        return out

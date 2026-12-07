"""`Rerank` port on Bedrock Rerank in the rerank region (09-retrieval-agent.md 2.1 step 8, Q11).

- Region and model ARN come from `RQA_RERANK_REGION` / `RQA_RERANK_MODEL_ARN` (03-architecture.md
  4.3; CDK fills them from `Ctx.rerank_region` and config/models.yaml `rerank`). No region or
  model string in code.
- `top(query, candidates, k)`: every candidate needs a non-empty `text`; the result is the best
  `k` candidates (copies) with `score` = the relevance score of the model, best first. The caller
  (tools/search/impl.py) keeps its own ids in the candidates.
- No retries in the client (`max_attempts = 1`) and the read timeout `search.rerank_timeout_s`:
  the search tool counts its one retry and falls back to KB order itself (`rerank_fallback`).
- AWS errors become rqa errors (`from_boto`). The request shape is checked at the first deploy
  (HANDOFF H-114).
"""

from __future__ import annotations

from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import InvalidError, from_boto

RERANK_TYPE = "BEDROCK_RERANKING_MODEL"


def rerank_request(
    query: str, candidates: list[dict[str, Any]], k: int, model_arn: str
) -> dict[str, Any]:
    """The `bedrock-agent-runtime` Rerank request for one query (inline text sources)."""
    sources = []
    for c in candidates:
        text = str(c.get("text") or "")
        if not text.strip():
            raise InvalidError("rerank candidate without text", hint="text")
        sources.append(
            {
                "type": "INLINE",
                "inlineDocumentSource": {"type": "TEXT", "textDocument": {"text": text}},
            }
        )
    return {
        "queries": [{"type": "TEXT", "textQuery": {"text": query}}],
        "sources": sources,
        "rerankingConfiguration": {
            "type": RERANK_TYPE,
            "bedrockRerankingConfiguration": {
                "numberOfResults": min(int(k), len(candidates)),
                "modelConfiguration": {"modelArn": model_arn},
            },
        },
    }


class BedrockRerank:
    """Built by `runtime("aws")`; region, model ARN and client are needed only on `top`."""

    def __init__(
        self,
        model_arn: Optional[str] = None,
        region: Optional[str] = None,
        client: Any = None,
    ) -> None:
        self.model_arn = model_arn
        self.region = region
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - boto3
            import boto3
            from botocore.config import Config

            from rqa_common.config import thresholds

            config = Config(
                retries={"max_attempts": 1, "mode": "standard"},
                read_timeout=max(1, int(thresholds().get_float("search.rerank_timeout_s"))),
                connect_timeout=2,
            )
            self._client = boto3.client(
                "bedrock-agent-runtime", region_name=self._region(), config=config
            )
        return self._client

    def _region(self) -> str:
        return self.region or settings().rerank_region

    def _arn(self) -> str:
        return self.model_arn or settings().rerank_model_arn  # ConfigError when unset

    def top(self, query: str, candidates: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        if k < 1:
            raise InvalidError("k must be at least 1")
        if not candidates:
            return []
        request = rerank_request(query, candidates, k, self._arn())
        try:
            response = self._get_client().rerank(**request)
        except Exception as e:
            raise from_boto(e) from e
        out: list[dict[str, Any]] = []
        for r in response.get("results") or []:
            index = int(r.get("index", -1))
            if not 0 <= index < len(candidates):
                raise InvalidError("rerank result index out of range", hint=str(index))
            item = dict(candidates[index])
            item["score"] = float(r.get("relevanceScore") or 0.0)
            out.append(item)
        out.sort(key=lambda c: -float(c["score"]))
        return out[:k]

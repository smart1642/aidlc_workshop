"""rqa_common.adapters.rerank_bedrock and FakeRerank with stub clients (no AWS, Q11)."""

from __future__ import annotations

from typing import Any, Optional

import pytest

from rqa_common import ports
from rqa_common.adapters.fake import FakeRerank
from rqa_common.adapters.rerank_bedrock import BedrockRerank, rerank_request
from rqa_common.config import Settings
from rqa_common.errors import ConfigError, InvalidError, ThrottledError, UnavailableError

pytestmark = pytest.mark.py39
ARN = "arn:aws:bedrock:region-x::foundation-model/test-rerank"  # fake value


class ClientError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class Stub:
    def __init__(self, response: Any = None, error: Optional[Exception] = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def rerank(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


CANDS = [
    {"id": "a", "text": "alpha", "score": 0.9},
    {"id": "b", "text": "beta", "score": 0.5},
    {"id": "c", "text": "gamma", "score": 0.1},
]


def test_request_shape_and_results_best_first() -> None:
    stub = Stub(
        {"results": [{"index": 2, "relevanceScore": 0.8}, {"index": 0, "relevanceScore": 0.3}]}
    )
    out = BedrockRerank(model_arn=ARN, client=stub).top("q", CANDS, 2)
    assert [(c["id"], c["score"]) for c in out] == [("c", 0.8), ("a", 0.3)]
    req = stub.calls[0]
    assert req["queries"] == [{"type": "TEXT", "textQuery": {"text": "q"}}]
    assert req["sources"][1]["inlineDocumentSource"]["textDocument"]["text"] == "beta"
    conf = req["rerankingConfiguration"]["bedrockRerankingConfiguration"]
    assert conf == {"numberOfResults": 2, "modelConfiguration": {"modelArn": ARN}}
    assert CANDS[2]["score"] == 0.1  # inputs are not changed


def test_empty_candidates_need_no_call_and_bad_k_or_text_is_invalid() -> None:
    stub = Stub({"results": []})
    assert BedrockRerank(model_arn=ARN, client=stub).top("q", [], 3) == []
    assert stub.calls == []
    with pytest.raises(InvalidError):
        BedrockRerank(model_arn=ARN, client=stub).top("q", CANDS, 0)
    with pytest.raises(InvalidError):
        rerank_request("q", [{"id": "x", "text": "  "}], 1, ARN)


def test_aws_errors_and_bad_index() -> None:
    with pytest.raises(ThrottledError):
        BedrockRerank(model_arn=ARN, client=Stub(error=ClientError("ThrottlingException"))).top(
            "q", CANDS, 1
        )
    bad = Stub({"results": [{"index": 7, "relevanceScore": 0.5}]})
    with pytest.raises(InvalidError):
        BedrockRerank(model_arn=ARN, client=bad).top("q", CANDS, 1)


def test_model_arn_comes_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RQA_RERANK_MODEL_ARN", raising=False)
    with pytest.raises(ConfigError):
        BedrockRerank(client=Stub({"results": []})).top("q", CANDS, 1)
    monkeypatch.setenv("RQA_RERANK_MODEL_ARN", ARN)
    monkeypatch.setenv("RQA_RERANK_REGION", "region-x")
    stub = Stub({"results": [{"index": 1, "relevanceScore": 0.4}]})
    rr = BedrockRerank(client=stub)
    assert rr.top("q", CANDS, 1)[0]["id"] == "b"
    assert rr._region() == Settings().rerank_region == "region-x"


def test_registered_for_the_aws_profile() -> None:
    assert "bedrock_rerank" in ports.registered_adapters()["rerank"]


def test_fake_rerank_scripted_scores_and_failures() -> None:
    fake = FakeRerank().script({"c": 0.99})
    assert [c["id"] for c in fake.top("q", CANDS, 2)] == ["c", "a"]
    fake.fail(2)
    for _ in range(2):
        with pytest.raises(UnavailableError):
            fake.top("q", CANDS, 1)
    assert fake.top("q", CANDS, 1)[0]["id"] == "c"
    boom = FakeRerank().fail(1, ThrottledError("slow"))
    with pytest.raises(ThrottledError):
        boom.top("q", CANDS, 1)
    assert len(fake.calls) == 4

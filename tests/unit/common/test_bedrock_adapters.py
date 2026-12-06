"""rqa_common.adapters.bedrock / bedrock_kb with stub clients (no AWS, 09 7, D-096)."""

from __future__ import annotations

from typing import Any, Optional

import pytest

from rqa_common import ports
from rqa_common.adapters.bedrock import EFFORT_FIELD, BedrockLLM, parse_structured
from rqa_common.adapters.bedrock_kb import BedrockKb, kb_filter
from rqa_common.errors import ConfigError, InvalidError, ThrottledError
from rqa_common.models import ModelCfg

pytestmark = pytest.mark.py39


class ClientError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class Stub:
    def __init__(self, response: Any = None, error: Optional[Exception] = None) -> None:
        self.response = response
        self.error = error
        self.calls: list = []

    def _do(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response

    def converse(self, **kwargs: Any) -> Any:
        return self._do(**kwargs)

    def retrieve(self, **kwargs: Any) -> Any:
        return self._do(**kwargs)


def _cfg(node: str) -> ModelCfg:
    return ModelCfg(node, "bedrock", "bedrock/test-model-a", effort="low", max_tokens=123)


def _plain(node: str) -> ModelCfg:
    return ModelCfg(node, "bedrock", "test-model-b")


MSGS = [{"role": "user", "content": [{"text": "q"}]}]


def test_converse_request_has_no_sampling_and_no_prefix() -> None:
    stub = Stub({"output": {"message": {"content": [{"text": "a"}]}}, "stopReason": "end_turn"})
    llm = BedrockLLM(client=stub, models=_cfg)
    out = llm.converse("router", MSGS, system="sys", tools=[{"toolSpec": {"name": "t"}}])
    assert out["stopReason"] == "end_turn"
    req = stub.calls[0]
    assert req["modelId"] == "test-model-a"
    assert req["inferenceConfig"] == {"maxTokens": 123}
    assert req["additionalModelRequestFields"] == {EFFORT_FIELD: {"effort": "low"}}
    assert req["toolConfig"] == {"tools": [{"toolSpec": {"name": "t"}}]}
    assert req["system"] == [{"text": "sys"}]
    for banned in ("temperature", "topP", "top_k"):
        assert banned not in str(req)


def test_converse_without_options() -> None:
    stub = Stub({"output": {"message": {"content": []}}, "stopReason": "end_turn"})
    BedrockLLM(client=stub, models=_plain).converse("query", MSGS, max_tokens=50)
    req = stub.calls[0]
    assert req["inferenceConfig"] == {"maxTokens": 50}
    assert "system" not in req
    assert "toolConfig" not in req
    assert "additionalModelRequestFields" not in req


def test_structured_uses_a_strict_tool_with_auto_choice() -> None:
    response = {
        "output": {
            "message": {"content": [{"toolUse": {"name": "emit", "input": {"answer": "x"}}}]}
        },
        "stopReason": "tool_use",
        "usage": {"inputTokens": 3, "outputTokens": 1},
    }
    stub = Stub(response)
    schema = {"type": "object"}
    out = BedrockLLM(client=stub, models=_cfg).structured("compose", MSGS, schema, system="s")
    assert out == {
        "answer": "x",
        "_usage": {"inputTokens": 3, "outputTokens": 1},
        "_stop_reason": "tool_use",
    }
    tool_config = stub.calls[0]["toolConfig"]
    assert tool_config["toolChoice"] == {"auto": {}}
    spec = tool_config["tools"][0]["toolSpec"]
    assert spec["strict"] is True
    assert spec["inputSchema"] == {"json": schema}
    assert stub.calls[0]["system"][0]["text"].startswith("s\n\n")


def test_converse_with_response_schema_goes_structured() -> None:
    stub = Stub(
        {"output": {"message": {"content": [{"text": '{"a": 1}'}]}}, "stopReason": "end_turn"}
    )
    out = BedrockLLM(client=stub, models=_plain).converse("query", MSGS, response_schema={})
    assert out["a"] == 1


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        ({"stopReason": "guardrail_intervened"}, "refusal"),
        ({"stopReason": "refusal"}, "refusal"),
        ({"stopReason": "max_tokens"}, "max_tokens"),
        (
            {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "no json"}]}}},
            "no_output",
        ),
        (
            {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "{bad"}]}}},
            "no_output",
        ),
        (
            {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "[1]"}]}}},
            "no_output",
        ),
    ],
)
def test_parse_structured_stop_reasons(response: Any, expected: str) -> None:
    out = parse_structured(response)
    assert out["_stop_reason"] == expected
    assert [k for k in out if not k.startswith("_")] == []


def test_aws_errors_are_mapped() -> None:
    llm = BedrockLLM(client=Stub(error=ClientError("ThrottlingException")), models=_plain)
    with pytest.raises(ThrottledError):
        llm.converse("router", MSGS)


def test_kb_filter_translation() -> None:
    assert kb_filter(None) is None
    assert kb_filter({"all": []}) is None
    one = kb_filter({"all": [{"key": "agency", "op": "eq", "value": "MFDS"}]})
    assert one == {"equals": {"key": "agency", "value": "MFDS"}}
    many = kb_filter(
        {
            "all": [
                {"key": "valid_from", "op": "lte", "value": 20260301},
                {"key": "valid_to", "op": "gt", "value": 20260301},
                {"key": "doc_status", "op": "in", "value": ["final"]},
                {"key": "window_state", "op": "ne", "value": "collected"},
            ]
        }
    )
    assert many == {
        "andAll": [
            {"lessThanOrEquals": {"key": "valid_from", "value": 20260301}},
            {"greaterThan": {"key": "valid_to", "value": 20260301}},
            {"in": {"key": "doc_status", "value": ["final"]}},
            {"notEquals": {"key": "window_state", "value": "collected"}},
        ]
    }
    with pytest.raises(InvalidError):
        kb_filter({"all": [{"key": "a", "op": "like", "value": "x"}]})
    with pytest.raises(InvalidError):
        kb_filter({"all": [{"op": "eq", "value": "x"}]})


def test_kb_retrieve_hybrid_and_result_shape() -> None:
    stub = Stub(
        {
            "retrievalResults": [
                {"content": {"text": "t"}, "score": 0.5, "metadata": {"clause_ver_id": "c"}},
                {"content": {}, "metadata": None},
            ]
        }
    )
    kb = BedrockKb(kb_id="KB1", client=stub)
    filters = {"all": [{"key": "agency", "op": "eq", "value": "MFDS"}]}
    out = kb.retrieve("q", filters=filters, k=7)
    assert out == [
        {"text": "t", "score": 0.5, "metadata": {"clause_ver_id": "c"}},
        {"text": "", "score": 0.0, "metadata": {}},
    ]
    call = stub.calls[0]
    assert call["knowledgeBaseId"] == "KB1"
    vector = call["retrievalConfiguration"]["vectorSearchConfiguration"]
    assert vector["overrideSearchType"] == "HYBRID"
    assert vector["numberOfResults"] == 7
    assert vector["filter"] == {"equals": {"key": "agency", "value": "MFDS"}}
    kb.retrieve("q", filters={}, k=3)
    assert "filter" not in stub.calls[1]["retrievalConfiguration"]["vectorSearchConfiguration"]
    kb.search_type = "SEMANTIC"  # eval --search-type (GR-17)
    kb.retrieve("q", filters={}, k=3)
    semantic = stub.calls[2]["retrievalConfiguration"]["vectorSearchConfiguration"]
    assert semantic["overrideSearchType"] == "SEMANTIC"


def test_kb_needs_an_id_and_maps_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RQA_KB_ID", raising=False)
    with pytest.raises(ConfigError):
        BedrockKb(client=Stub()).retrieve("q", filters={})
    kb = BedrockKb(kb_id="KB1", client=Stub(error=ClientError("ThrottlingException")))
    with pytest.raises(ThrottledError):
        kb.retrieve("q", filters={})


def test_adapters_registered_and_satisfy_the_ports() -> None:
    names = ports.registered_adapters()
    assert "bedrock" in names["llm"]
    assert "bedrock_kb" in names["vector_search"]
    assert isinstance(BedrockLLM(client=Stub(), models=_plain), ports.LLM)
    assert isinstance(BedrockKb(kb_id="k", client=Stub()), ports.VectorSearch)

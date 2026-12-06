"""Building the agent's ports per mode (09-retrieval-agent.md 1.1 · 8.1, 03-architecture.md 5).

- `fake_wiring()`: `RuleLLM` + the fake corpus behind `Sql` / `VectorSearch`; models from
  config/models.yaml without SSM; Q14 the rule-based `FakeGuardrail` and an in-memory
  `FakeMemory` (memory clients from `RQA_MEMORY_CLIENT_IDS`, none by default). No network.
- `aws_wiring()`: profile `aws` (`config/runtime.aws.yaml`: llm -> bedrock, vector_search ->
  bedrock_kb, Q11 rerank -> bedrock_rerank) and two Data API clients: `rqa/aurora-readonly`
  for the tools, `rqa/aurora-logwriter` (RQA_AURORA_SECRET_ARN) for `app.query_log` and, since
  Q12, the review node's `review.item` INSERT (D-053). Q14: Guardrails G1 / G2 only when CDK
  passed `RQA_GUARDRAIL_INPUT_ID` (feature `guardrails`), Memory only with `RQA_MEMORY_ID`
  (feature `memory`). Q13: with `RQA_GATEWAY_URL` the tools are the MCP client of rqa-gw
  (`Wiring.for_token`, one per request with the caller's token) and there is no readonly client.
  Only the Runtime uses it; tests never do.
- `Recorder` / `Replayer`: `--record` writes every port call result as JSONL, `--replay` gives
  them back in order, so a prompt change can be re-run at no cost (only fake-made records are
  kept in the repository). Guardrails and Memory are not recorded: a recorded or replayed run
  has neither.
"""

from __future__ import annotations

import dataclasses
import json
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.fake import CorpusKb, CorpusSql, RuleLLM, load_corpus
from agent.flow import AgentDeps
from agent.memory import parse_client_ids
from agent.tools_local import LocalTools, Tools
from rqa_common.adapters.fake import FakeGuardrail, FakeMemory
from rqa_common.config import settings
from rqa_common.errors import ConfigError
from rqa_common.models import StaticModels, default_store
from rqa_common.ports import Sql
from tools.common import ToolDeps

RECORDED = {
    "llm": ("converse", "structured"),
    "sql": ("query",),
    "kb": ("retrieve",),
    "rerank": ("top",),  # Q11
}


@dataclass
class Wiring:
    deps: AgentDeps
    log_sql: Sql | None
    wake: Sql | None = None  # Sql used for `SELECT 1` at request start (8.1)
    gateway: Callable[[str], Tools] | None = None  # Q13: token -> tools behind rqa-gw

    def for_token(self, token: str) -> Wiring:
        """The wiring of one request: with a Gateway, tools that carry the caller's token."""
        if self.gateway is None:
            return self
        deps = dataclasses.replace(self.deps, tools=self.gateway(token))
        return dataclasses.replace(self, deps=deps)


def local_deps(tools: Tools) -> ToolDeps:
    """The ports of in-process tools (record mode, `cli tool`); CONFIG_ERROR behind a Gateway."""
    if not isinstance(tools, LocalTools):
        raise ConfigError("in-process tools needed (not the Gateway)", hint="RQA_GATEWAY_URL")
    return tools.deps


class Recorder:
    """Proxy that appends `{port, method, result}` lines for the methods in RECORDED."""

    def __init__(self, port: str, inner: Any, out: Any) -> None:
        self._port, self._inner, self._out = port, inner, out

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._inner, name)
        if name not in RECORDED.get(self._port, ()):
            return attr

        def call(*args: Any, **kwargs: Any) -> Any:
            result = attr(*args, **kwargs)
            line = {"port": self._port, "method": name, "result": result}
            self._out.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
            return result

        return call


class Replayer:
    """Gives back recorded results per (port, method) in order; runs out -> ConfigError."""

    def __init__(self, path: Path) -> None:
        self._queues: dict[tuple[str, str], deque[Any]] = defaultdict(deque)
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                self._queues[(item["port"], item["method"])].append(item["result"])

    def has(self, port: str) -> bool:
        """The file holds calls of `port` (a record made without rerank replays without it)."""
        return any(p == port for p, _ in self._queues)

    def port(self, port: str) -> Any:
        replayer = self

        class _Port:
            def __getattr__(self, name: str) -> Any:
                def call(*args: Any, **kwargs: Any) -> Any:
                    queue = replayer._queues.get((port, name))
                    if not queue:
                        raise ConfigError("replay file has no more " + port + "." + name + " calls")
                    return queue.popleft()

                return call

        return _Port()


def fake_wiring(corpus_path: Path | None = None) -> tuple[Wiring, CorpusSql, CorpusKb]:
    corpus = load_corpus(corpus_path) if corpus_path else load_corpus()
    sql, kb = CorpusSql(corpus), CorpusKb(corpus)
    tools = LocalTools(ToolDeps(sql=sql, kb=kb))
    deps = AgentDeps(
        llm=RuleLLM(),
        tools=tools,
        models=StaticModels(),
        review_sql=sql,
        guard=FakeGuardrail(),
        memory=FakeMemory(),
        memory_clients=parse_client_ids(settings().environ.get("RQA_MEMORY_CLIENT_IDS")),
    )
    return Wiring(deps=deps, log_sql=sql, wake=sql), sql, kb


def with_record(wiring: Wiring, out: Any) -> Wiring:
    tools = local_deps(wiring.deps.tools)
    new_tools = LocalTools(
        ToolDeps(
            sql=Recorder("sql", tools.sql, out),
            kb=Recorder("kb", tools.kb, out),
            today=tools.today,
            rerank=Recorder("rerank", tools.rerank, out) if tools.rerank is not None else None,
        )
    )
    deps = AgentDeps(
        llm=Recorder("llm", wiring.deps.llm, out),
        tools=new_tools,
        models=wiring.deps.models,
        clock=wiring.deps.clock,
        today=wiring.deps.today,
    )
    return Wiring(deps=deps, log_sql=None, wake=None)


def replay_wiring(path: Path) -> Wiring:
    rep = Replayer(path)
    rerank = rep.port("rerank") if rep.has("rerank") else None
    tools = LocalTools(ToolDeps(sql=rep.port("sql"), kb=rep.port("kb"), rerank=rerank))
    deps = AgentDeps(llm=rep.port("llm"), tools=tools, models=StaticModels())
    return Wiring(deps=deps, log_sql=None, wake=None)


def aws_wiring() -> Wiring:  # pragma: no cover - needs AWS (the Runtime container)
    from agent.tools_gateway import GatewayTools, http_connect
    from rqa_common.aurora import DataApi
    from rqa_common.config import thresholds
    from rqa_common.ports import runtime

    s = settings()
    rt = runtime("aws")
    if rt.llm is None:
        raise ConfigError("runtime.aws.yaml needs llm", hint="config/runtime.aws.yaml")
    retries = thresholds().get_int("aurora.resume_retries")
    logwriter = DataApi(
        s.aurora_cluster_arn, s.aurora_secret_arn, s.aurora_database, resume_retries=retries
    )
    # Q14: guards / memory only where CDK passed their ids (features guardrails / memory)
    guard = rt.guardrail if s.environ.get("RQA_GUARDRAIL_INPUT_ID") else None
    memory = rt.memory if s.environ.get("RQA_MEMORY_ID") else None
    clients = parse_client_ids(s.environ.get("RQA_MEMORY_CLIENT_IDS"))
    url = s.get("gateway_url")
    if url:  # Q13 (AG-11): tools behind rqa-gw; no readonly secret, KB or presence here (D-079)
        timeout = thresholds().get_float("agent.tool_timeout_s")

        def gateway(token: str) -> Tools:
            return GatewayTools(http_connect(url, token, timeout), timeout)

        unset = GatewayTools(lambda: None)  # replaced per request by Wiring.for_token
        deps = AgentDeps(
            llm=rt.llm,
            tools=unset,
            models=default_store(),
            review_sql=logwriter,
            guard=guard,
            memory=memory,
            memory_clients=clients,
        )
        return Wiring(deps=deps, log_sql=logwriter, wake=logwriter, gateway=gateway)
    if rt.vector_search is None:
        raise ConfigError("runtime.aws.yaml needs vector_search", hint="config/runtime.aws.yaml")
    readonly = DataApi(
        s.aurora_cluster_arn,
        s.aurora_readonly_secret_arn,
        s.aurora_database,
        resume_retries=retries,
    )
    # Q11: rerank only where CDK passed the rerank model (feature `rerank`); else KB order
    rerank = rt.rerank if s.environ.get("RQA_RERANK_MODEL_ARN") else None
    tools = LocalTools(ToolDeps(sql=readonly, kb=rt.vector_search, rerank=rerank))
    deps = AgentDeps(
        llm=rt.llm,
        tools=tools,
        models=default_store(),
        review_sql=logwriter,
        guard=guard,
        memory=memory,
        memory_clients=clients,
    )
    return Wiring(deps=deps, log_sql=logwriter, wake=readonly)

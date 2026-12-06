"""`run_qa --target runtime` (agent-docs/design/12-eval.md 4.1 · 9.3, EV-11, D-166).

The answer of each item comes from the deployed AgentCore Runtime `rqa_qa_runtime`, called the
way the web API calls it (11-web.md 4.1) but with a Cognito machine-to-machine token of the CI
client `rqa-ci-m2m` instead of a user's token:

- `M2MToken`: the client credentials grant against `https://{RQA_COGNITO_DOMAIN}/oauth2/token`
  with the client id, secret and scope of the secret `RQA_CI_COGNITO_SECRET_ARN` (JSON
  `{client_id, client_secret, scope}`, made by CDK, 13 3.3). The token is cached until
  `expires_in` minus `REFRESH_MARGIN_S`; its value is never logged.
- `RuntimeInvoker`: `POST https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{ARN}/
  invocations` with `Authorization: Bearer`, the session header `sha256(client_id:session_id)`
  (D-065) and `Accept: text/event-stream`; reads the SSE frames up to the end event
  (`final` / `abort` / `error`). Non-200, a connection failure or a timeout -> UnavailableError
  for that item (no retry: the same request never runs twice). The Runtime skips Memory for this
  client (its id is not in `RQA_MEMORY_CLIENT_IDS`, D-084).
- `RuntimeAgent`: the `QaAgent` port. `ask` goes to the Runtime; the retrieval pass (query node
  plan, top 5/10, candidates), clause texts, model ids and prompt versions stay in this process
  (`LocalAgent` over `aws_wiring()` with the CI role's own permissions, 13 5.2), so the scores
  are the same as with `--target local`. What only the in-process agent records (router tool
  list, tool output sizes, cited paths, LLM call count, tokens) is absent from a Runtime answer
  and those Q16 log metrics stay null; the router stage's `tool_calls` gives `n_tool_calls`.

Timeouts are the web API's (`web.runtime_*_timeout_s`). No AWS call in tests (httpx transports).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any
from urllib.parse import quote

import httpx

from eval.run_qa import LocalAgent
from rqa_common.config import settings, thresholds
from rqa_common.errors import ConfigError, UnavailableError

SESSION_HEADER = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"
SECRET_ENV = "RQA_CI_COGNITO_SECRET_ARN"  # noqa: S105 - the variable name, not a value
REFRESH_MARGIN_S = 300
END_TYPES = ("final", "abort", "error")


def runtime_url(region: str, runtime_arn: str) -> str:
    return (
        "https://bedrock-agentcore."
        + region
        + ".amazonaws.com/runtimes/"
        + quote(runtime_arn, safe="")
        + "/invocations"
    )


def _timeout() -> httpx.Timeout:
    t = thresholds()
    return httpx.Timeout(
        t.get_float("web.runtime_read_timeout_s"),
        connect=t.get_float("web.runtime_connect_timeout_s"),
    )


class M2MToken:
    """Client credentials access token of the CI client (cached)."""

    def __init__(
        self,
        *,
        domain: str,
        secret_json: str,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        try:
            data = json.loads(secret_json)
        except ValueError:
            raise ConfigError("the CI Cognito secret is not JSON") from None
        if not isinstance(data, dict) or not all(
            isinstance(data.get(k), str) and data.get(k) for k in ("client_id", "client_secret")
        ):
            raise ConfigError("the CI Cognito secret needs client_id and client_secret")
        if not domain:
            raise ConfigError("RQA_COGNITO_DOMAIN is not set", hint="python -m eval.ci_env")
        self.client_id: str = data["client_id"]
        self._secret: str = data["client_secret"]
        self.scope: str = str(data.get("scope") or "")
        self.url = "https://" + domain + "/oauth2/token"
        self._transport = transport
        self._clock = clock
        self._token: str | None = None
        self._expires = 0.0

    def get(self) -> str:
        if self._token is not None and self._clock() < self._expires:
            return self._token
        form = {"grant_type": "client_credentials"}
        if self.scope:
            form["scope"] = self.scope
        try:
            with httpx.Client(timeout=_timeout(), transport=self._transport) as client:
                response = client.post(self.url, data=form, auth=(self.client_id, self._secret))
        except httpx.HTTPError as e:
            raise UnavailableError("token endpoint: " + type(e).__name__) from None
        if response.status_code != 200:
            raise UnavailableError("token endpoint status " + str(response.status_code))
        body = response.json()
        token = body.get("access_token") if isinstance(body, dict) else None
        if not isinstance(token, str) or not token:
            raise UnavailableError("token endpoint gave no access_token")
        ttl = float(body.get("expires_in") or 3600)
        self._token = token
        self._expires = self._clock() + max(ttl - REFRESH_MARGIN_S, 0.0)
        return token


def parse_sse(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    """`event:` / `data:` frames -> the JSON of each `data` (comments such as `: ping` dropped)."""
    data: list[str] = []
    for line in lines:
        if line == "":
            if data:
                yield json.loads("\n".join(data))
                data = []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("data:"):
            data.append(line[5:].lstrip(" "))
    if data:
        yield json.loads("\n".join(data))


class RuntimeInvoker:
    """One SSE request to the Runtime per question."""

    def __init__(
        self,
        *,
        region: str,
        runtime_arn: str,
        token: M2MToken,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not region or not runtime_arn:
            raise ConfigError("RQA_REGION and RQA_RUNTIME_ARN are needed for --target runtime")
        self.url = runtime_url(region, runtime_arn)
        self.token = token
        self._transport = transport

    def session(self, session_id: str) -> str:
        """Session header value bound to the client (D-065): 64 hex characters."""
        raw = (self.token.client_id + ":" + session_id).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def invoke(self, body: Mapping[str, Any]) -> list[dict[str, Any]]:
        headers = {
            "Authorization": "Bearer " + self.token.get(),
            SESSION_HEADER: self.session(str(body["session_id"])),
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        events: list[dict[str, Any]] = []
        try:
            with (
                httpx.Client(timeout=_timeout(), transport=self._transport) as client,
                client.stream("POST", self.url, json=dict(body), headers=headers) as response,
            ):
                if response.status_code != 200:
                    response.read()
                    raise UnavailableError("runtime status " + str(response.status_code))
                for event in parse_sse(response.iter_lines()):
                    events.append(event)
                    if event.get("type") in END_TYPES:
                        break
        except httpx.HTTPError as e:
            raise UnavailableError("runtime: " + type(e).__name__) from None
        except ValueError:
            raise UnavailableError("runtime sent a frame that is not JSON") from None
        return events


class RuntimeAgent(LocalAgent):
    """`QaAgent` whose `ask` is the deployed Runtime (the rest is `LocalAgent`)."""

    def __init__(self, wiring: Any, invoker: RuntimeInvoker) -> None:
        super().__init__(wiring)
        self.invoker = invoker

    def ask(self, question: str, as_of: str | None) -> dict[str, Any]:
        from agent.service import new_ids

        session_id, query_id = new_ids()
        body: dict[str, Any] = {"question": question, "session_id": session_id}
        body["query_id"] = query_id
        if as_of:
            body["as_of"] = as_of
        started = time.monotonic()
        events = self.invoker.invoke(body)
        end: dict[str, Any] = next((e for e in events if e.get("type") in END_TYPES), {})
        if not end:
            end = {"type": "error", "code": "stream_closed"}
        tool_calls = None
        for e in events:
            if e.get("type") == "stage" and e.get("node") == "router" and "tool_calls" in e:
                tool_calls = e["tool_calls"]
        return {
            "end": end,
            "n_tool_calls": tool_calls,
            "n_llm_calls": None,
            "tokens": None,
            "latency_ms": int((time.monotonic() - started) * 1000),
        }


def runtime_parts(
    secret_reader: Callable[[str], str],
    *,
    transport: httpx.BaseTransport | None = None,
) -> RuntimeInvoker:
    """The invoker from settings: `RQA_REGION`, `RQA_RUNTIME_ARN`, `RQA_COGNITO_DOMAIN` and the
    secret named by `RQA_CI_COGNITO_SECRET_ARN` (eval/ci_env.py writes them)."""
    s = settings()
    secret_id = s.environ.get(SECRET_ENV)
    if not secret_id:
        raise ConfigError(SECRET_ENV + " is not set", hint="python -m eval.ci_env")
    token = M2MToken(
        domain=s.get("cognito_domain") or "", secret_json=secret_reader(secret_id),
        transport=transport,
    )  # fmt: skip
    token.get()  # fail before the first item when the client cannot log in
    return RuntimeInvoker(
        region=s.get("region") or "",
        runtime_arn=s.get("runtime_arn") or "",
        token=token,
        transport=transport,
    )

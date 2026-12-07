"""Dependencies of the collect Lambdas, built from the environment (03-architecture.md 4 · 5).

RQA_RUNTIME_PROFILE=aws gives the S3 and DynamoDB adapters; sources.yaml and thresholds come
from the bundle; the User-Agent contact from RQA_COLLECTOR_CONTACT (CDK context
collector_contact, D-028). Tests build `Deps` directly with moto adapters and a fake transport.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from rqa_common import ports
from rqa_common.config import Thresholds, settings, thresholds
from rqa_common.errors import ConfigError

from .. import VERSION
from ..config import SourcesConfig, load_sources, render_user_agent
from ..http import Fetcher, Transport, Urllib3Transport
from ..lawapi import LawApi, read_secret
from ..pipeline import Context
from ..store import Store


@dataclass
class Deps:
    store: Store
    cfg: SourcesConfig
    thresholds: Thresholds
    transport: Transport
    contact: str | None = None
    browser: bool = False  # feature playwright: rqa-collect-browser is deployed (Q03, 14.3)
    harness: bool = False  # feature harness: the state machine can ask the Harness (Q05, 14.4)
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    sleep: Callable[[float], None] = time.sleep
    secret: Callable[[str], str] = read_secret
    account_id: Callable[[], str] = field(default=lambda: _caller_account())

    def user_agent(self) -> tuple[str, bool]:
        template = str(self.cfg.defaults.get("user_agent") or "rqa-collector/{version}")
        return render_user_agent(template, VERSION, self.contact)

    def fetcher(self, source: str) -> Fetcher:
        t = self.thresholds
        cfg = self.cfg.source_cfg(source)
        return Fetcher(
            transport=self.transport,
            user_agent=self.user_agent()[0],
            connect_timeout=float(
                (cfg.get("rate_limit") or {}).get(
                    "connect_timeout_s", t.get_int("collect.connect_timeout_s")
                )
            ),
            read_timeout=float(t.get_int("collect.read_timeout_s")),
            max_redirects=t.get_int("collect.max_redirects"),
            retry_max=t.get_int("collect.retry_max"),
            retry_backoff_s=list(t["collect.retry_backoff_s"]),
            sleep=self.sleep,
        )

    def law_api(self, source: str) -> LawApi | None:
        """The API client of a source, or None while api.base_url is not set (H-61)."""
        api = self.cfg.source_cfg(source).get("api") or {}
        if not api.get("base_url"):
            return None
        return LawApi(
            base_url=api["base_url"],
            key=self.secret(api["secret"]),
            transport=self.transport,
            user_agent=self.user_agent()[0],
            connect_timeout=float(self.thresholds.get_int("collect.connect_timeout_s")),
            read_timeout=float(self.thresholds.get_int("collect.read_timeout_s")),
        )

    def context(self, run_id: str, trigger: str, source: str, *, with_api: bool = False) -> Context:
        return Context(
            run_id=run_id,
            trigger=trigger,
            store=self.store,
            cfg=self.cfg,
            thresholds=self.thresholds,
            fetcher=self.fetcher(source),
            law=self.law_api(source) if with_api else None,
            now=self.now,
            sleep=self.sleep,
            harness=self.harness,
        )


def _caller_account() -> str:
    import boto3

    return str(boto3.client("sts").get_caller_identity()["Account"])


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.registry is None or rt.object_store is None:
        raise ConfigError("the runtime profile needs registry and object_store adapters")
    return Deps(
        store=Store(rt.registry, rt.object_store),
        cfg=load_sources(),
        thresholds=thresholds(),
        transport=Urllib3Transport(),
        contact=settings().collector_contact,
        browser=settings().get("collect_browser") == "on",
        harness=settings().get("collect_harness") == "on",
    )


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def as_list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []

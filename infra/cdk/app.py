"""rqa CDK app (13-infra-security-ops.md 1.2).

context -> Ctx (account / allowed_accounts required) -> account guard -> stacks -> tags -> cdk-nag.
P01 builds RqaSecurity, RqaNetwork (layer aurora) and RqaData; P02 adds RqaIngest (layer ingest,
collect part; P05 adds the ingest part); P06 adds RqaAgent (layer agent) and Cognito in
RqaData; P07 adds RqaWeb (layer web); Q18 adds RqaObservability (layer obs, naming-rule ARNs
only). No fromLookup: account and region come from context only. Run with `make synth` (fake
account) or `npx cdk ...`.
"""

from __future__ import annotations

from aws_cdk import App, Environment

from rqa_cdk.config import Ctx
from rqa_cdk.nag import apply_nag
from rqa_cdk.stacks.agent import AgentStack
from rqa_cdk.stacks.data import DataStack
from rqa_cdk.stacks.ingest import IngestStack
from rqa_cdk.stacks.network import NetworkStack
from rqa_cdk.stacks.observability import ObservabilityStack
from rqa_cdk.stacks.security import SecurityStack
from rqa_cdk.stacks.web import WebStack
from rqa_cdk.tags import apply_tags


def build(app: App) -> App:
    ctx = Ctx.from_node(app.node)
    ctx.assert_allowed_account()
    env = Environment(account=ctx.account, region=ctx.region)
    SecurityStack(app, "RqaSecurity", ctx=ctx, env=env)
    network = NetworkStack(app, "RqaNetwork", ctx=ctx, env=env) if ctx.on("aurora") else None
    data = DataStack(app, "RqaData", ctx=ctx, network=network, env=env)
    agent = AgentStack(app, "RqaAgent", ctx=ctx, data=data, env=env) if ctx.on("agent") else None
    if ctx.on("ingest"):
        IngestStack(app, "RqaIngest", ctx=ctx, data=data, agent=agent, env=env)
    if ctx.on("web"):
        WebStack(app, "RqaWeb", ctx=ctx, data=data, agent=agent, env=env)
    if ctx.on("obs"):
        ObservabilityStack(app, "RqaObservability", ctx=ctx, env=env)
    apply_tags(app, ctx)
    apply_nag(app, ctx)
    return app


if __name__ == "__main__":
    build(App()).synth()

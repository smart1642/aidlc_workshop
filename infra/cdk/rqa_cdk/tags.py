"""Tags on every resource (03-architecture.md 4.1): project=rqa, env, and layer per stack."""

from __future__ import annotations

from aws_cdk import Stack, Tags
from constructs import Construct

from rqa_cdk.config import Ctx

PROJECT = "rqa"
# Stack id -> `layer` tag (cost tag value; not the context `layers` switch).
STACK_LAYER: dict[str, str] = {
    "RqaSecurity": "common",
    "RqaNetwork": "common",
    "RqaObservability": "common",
    "RqaData": "data",
    "RqaAgent": "agent",
    "RqaWeb": "web",
    "RqaIngest": "ingest",
}


def apply_tags(app: Construct, ctx: Ctx) -> None:
    Tags.of(app).add("project", PROJECT)
    Tags.of(app).add("env", ctx.env)
    for child in app.node.children:
        if isinstance(child, Stack):
            layer = STACK_LAYER.get(child.node.id)
            if layer is None:
                raise ValueError("no layer tag for stack " + child.node.id)
            Tags.of(child).add("layer", layer)

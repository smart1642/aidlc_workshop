"""cdk-nag (AwsSolutions pack) on the whole app (13-infra-security-ops.md 1.1).

`nag_level=warn` (P01 default): findings are printed to stderr as warnings and synth goes on.
`nag_level=error` (prodlike / the Q17 gate): findings fail synth. Acknowledged rules go next to
the construct with `Validations.of(construct).acknowledge(id=..., reason=...)` and a reason.
"""

from __future__ import annotations

import sys
from typing import Any, TextIO

import jsii
from aws_cdk import (
    Acknowledgment,
    IPolicyValidationPlugin,
    PolicyValidationPluginReport,
    Validations,
)
from cdk_nag import AwsSolutionsChecks
from constructs import Construct

from rqa_cdk.config import Ctx


@jsii.implements(IPolicyValidationPlugin)
class WarnOnly:
    """Run a validation plugin, print its findings, report success."""

    def __init__(self, inner: Any, out: TextIO | None = None) -> None:
        self._inner = inner
        self._out = out
        self.findings: list[str] = []

    @property
    def name(self) -> str:
        return str(self._inner.name) + "-warn-only"

    @property
    def rule_ids(self) -> list[str] | None:
        ids = self._inner.rule_ids
        return list(ids) if ids else None

    @property
    def version(self) -> str | None:
        version = self._inner.version
        return str(version) if version else None

    def validate(self, context: Any) -> PolicyValidationPluginReport:
        report = self._inner.validate(context)
        out = self._out or sys.stderr
        for violation in report.violations:
            for resource in violation.violating_resources:
                where = resource.construct_path or resource.template_path
                line = "[cdk-nag warn] " + violation.rule_name + " " + str(where)
                self.findings.append(line)
                print(line + " - " + violation.description, file=out)
        return PolicyValidationPluginReport(success=True, violations=[])


def apply_nag(app: Construct, ctx: Ctx) -> Any:
    """Add the AwsSolutions checks; returns the plugin added (for tests)."""
    pack = AwsSolutionsChecks()
    plugin = WarnOnly(pack) if ctx.nag_level == "warn" else pack
    Validations.of(app).add_plugins(plugin)
    return plugin


def acknowledge(construct: Construct, reason: str, *rule_ids: str) -> None:
    """Acknowledge AwsSolutions rules on a construct (and its children) with the reason."""
    if not reason.strip() or not rule_ids:
        raise ValueError("an acknowledgment needs rule ids and a reason")
    Validations.of(construct).acknowledge(*(Acknowledgment(id=r, reason=reason) for r in rule_ids))

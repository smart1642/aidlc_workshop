"""Evidence of Q10 U1 (08-graph.md 14 checklist): every temporal fixture passes the TBox gate and
the misfit check with all Q10 rows (KG-09 · KG-12)."""

from __future__ import annotations

import pytest

from glue import doc_load as D
from glue import kg_load as KL
from kg import tbox
from tests.unit.glue.memsql import MemSql
from tests.unit.glue.temporal import NAMES, STABILITY, plan_for

pytestmark = pytest.mark.py39
RUN = "ingest-2026-12-06"
CTX = KL.KgContext.build(tbox.load(), [])


@pytest.mark.parametrize("name", NAMES)
def test_gate_has_zero_violations(name: str) -> None:
    plan = plan_for(name)
    lists = D.build_lists(plan, RUN, STABILITY, D.LoadLimits())
    extra = KL.extend(CTX, plan, lists, MemSql(), RUN)
    assert extra.violations == []
    assert lists.tbox == []
    assert extra.counts["ISSUED_BY"] == 1  # every fixture issuer is a vocab agency

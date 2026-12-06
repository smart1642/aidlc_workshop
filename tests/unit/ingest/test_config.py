"""ingest/collect/config.py: sources.yaml schema + loader checks (06-collect-dates.md 3.1)."""

from __future__ import annotations

import copy
import csv
import io
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
import yaml

from ingest.collect import config as c
from rqa_common import schemas
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT

SOURCES = REPO_ROOT / "config/sources.yaml"


def _data() -> dict[str, Any]:
    return yaml.safe_load(SOURCES.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _targets() -> list[dict[str, str]]:
    text = (REPO_ROOT / "config/targets_public.csv").read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def test_committed_file_passes_schema_model_and_loader() -> None:
    cfg = c.load_sources(SOURCES)
    assert len(cfg.sources) == 15
    assert set(cfg.docs_by_site) == {"PUB-LAW-028", "PUB-LAW-029"}
    schemas.parse(schemas.SourcesFile, cfg.data)
    cfg.check_input(_targets())  # every input row matches its source


def test_committed_values_come_from_the_input_list_only() -> None:
    cfg = c.load_sources(SOURCES)
    hosts: dict[str, set[str | None]] = {}
    for row in _targets():
        hosts.setdefault(row["source"], set()).add(urlsplit(row["url"]).hostname)
    for code, row in cfg.sources.items():
        assert set(row["allowed_domains"]) == hosts[code], code
        assert row["license"] == "확인 필요"
        assert "match" not in row
        assert "base_url" not in row.get("api", {})
        assert row.get("date_rules", {"approved": False})["approved"] is False
    assert {k for k, r in cfg.sources.items() if r.get("formats") == ["pdf"]} == {
        "FDA",
        "EMA",
        "WHO",
    }
    assert cfg.source_cfg("FDA")["rate_limit"]["min_interval_s"] == 60
    assert "@" not in SOURCES.read_text(encoding="utf-8")


def test_merge_is_leaf_by_leaf_and_lists_are_replaced() -> None:
    assert c.merged({"a": {"x": 1, "y": 2}, "l": [1, 2]}, {"a": {"y": 3}, "l": [9]}, None) == {
        "a": {"x": 1, "y": 3},
        "l": [9],
    }
    cfg = c.load_sources(SOURCES)
    doc = cfg.doc_cfg("LAW", cfg.docs_by_site["PUB-LAW-028"])
    assert doc["formats"] == ["api"]  # source row replaces the default list
    assert doc["rate_limit"] == {
        "min_interval_s": 0.4,
        "max_concurrency": 1,
        "connect_timeout_s": 10,
    }
    assert doc["doc_id"] == "LAW-PHARM-ACT"
    assert cfg.doc("law-pharm-act") is cfg.docs_by_site["PUB-LAW-028"]


def _rule(**kw: Any) -> dict[str, Any]:
    """A date_rules field (10.4); None values are dropped."""
    rule = {"name": "effective_date", "where": "text", "basis": "text_effective", **kw}
    return {k: v for k, v in rule.items() if v is not None}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["sources"][0].update(robots_override=True), "schema"),
        (lambda d: d["sources"][0].update(robots={"respect": False}), "schema"),
        (lambda d: d["defaults"].update(user_agent="rqa-collector/1 (+a@b.example)"), "schema"),
        (lambda d: d["sources"][0].update(allowed_domains=["*.law.go.kr"]), "schema"),
        (lambda d: d["sources"][0].update(site_codes=["PUB-LAW-001"]), "schema"),  # both keys
        (lambda d: d["sources"][1]["allowed_domains"].append("www.law.go.kr"), "loader"),
        (lambda d: d["docs"].append(dict(d["docs"][0], site_code="PUB-LAW-030")), "loader"),
        (lambda d: d["docs"][1].update(doc_id="law-pharm-act"), "loader"),
        (lambda d: d["docs"][1].update(version_of="NO-SUCH-DOC"), "loader"),
        (lambda d: d["docs"][1].pop("version_of"), "schema"),
        (lambda d: d["docs"][0].update(site_code="PUB-FDA-001"), "loader"),
        (lambda d: d["sources"].append(copy.deepcopy(d["sources"][0])), "loader"),
        (lambda d: d["sources"][0]["date_rules"]["fields"].append({"name": "x"}), "schema"),
        (
            lambda d: d["sources"][1]["date_rules"]["fields"].append(_rule(regex="(?P<date>[")),
            "loader",
        ),
        (
            lambda d: d["sources"][1]["date_rules"]["fields"].append(_rule(regex="no group")),
            "schema",
        ),
        (
            lambda d: d["sources"][1]["date_rules"]["fields"].append(
                _rule(where="page", selector="div > p", regex=None)
            ),
            "loader",
        ),
    ],
)
def test_bad_files_fail(change: Any, message: str) -> None:
    data = _data()
    change(data)
    with pytest.raises(ConfigError, match=message):
        c.validate(data)


def test_unreadable_file_and_bad_input(tmp_path: Path) -> None:
    bad = tmp_path / "s.yaml"
    bad.write_text("a: [", encoding="utf-8")
    with pytest.raises(ConfigError, match="cannot read"):
        c.load_sources(bad)
    cfg = c.load_sources(SOURCES)
    with pytest.raises(ConfigError, match="duplicate"):
        cfg.check_input([{"site_code": "PUB-LAW-001", "source": "LAW"}] * 2)
    with pytest.raises(ConfigError, match="not in sources"):
        cfg.check_input([{"site_code": "PUB-XX-001", "source": "XX"}])
    with pytest.raises(ConfigError, match="does not match"):
        cfg.check_input([{"site_code": "PUB-FDA-001", "source": "LAW"}])
    with pytest.raises(ConfigError):
        cfg.source("XX")


def test_site_codes_list_instead_of_pattern() -> None:
    data = _data()
    row = data["sources"][2]
    del row["site_code_pattern"]
    row["site_codes"] = ["PUB-FDA-001"]
    cfg = c.validate(data)
    assert cfg.matches("FDA", "PUB-FDA-001")
    assert not cfg.matches("FDA", "PUB-FDA-002")


def test_user_agent_contact_only_from_the_environment_value() -> None:
    tpl = "rqa-collector/{version} (+{contact})"
    assert c.render_user_agent(tpl, "0.1.0", "ops.example") == (
        "rqa-collector/0.1.0 (+ops.example)",
        False,
    )
    assert c.render_user_agent(tpl, "0.1.0", None) == ("rqa-collector/0.1.0", True)
    assert c.render_user_agent(tpl, "0.1.0", "  ") == ("rqa-collector/0.1.0", True)
    with pytest.raises(ConfigError):
        c.render_user_agent(tpl, "0.1.0", "x)\r\nInjected: 1")


def test_agency_groups(tmp_path: Path) -> None:
    cfg = c.load_sources(SOURCES)
    assert c.load_agency_groups(cfg, REPO_ROOT / "config/agency_groups.yaml") == {
        "KR": ["LAW", "MFDS"],
        "EU": ["EC", "EMA"],
    }
    for text, msg in [("KR: [LAW, XX]\n", "unknown"), ("KR: LAW\n", "list"), ("- a\n", "map")]:
        p = tmp_path / "g.yaml"
        p.write_text(text, encoding="utf-8")
        with pytest.raises(ConfigError, match=msg):
            c.load_agency_groups(cfg, p)


def test_network_is_blocked_in_collect_tests() -> None:
    with pytest.raises(RuntimeError, match="network call"):
        socket.create_connection(("192.0.2.1", 80))

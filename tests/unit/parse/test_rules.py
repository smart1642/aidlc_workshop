"""config/clause_rules.yaml loader: schema, regex compile, `label` groups (07 4 · 5, D-022)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from ingest.parse.rules import METHODS, OPTIONAL_METHODS, load_rules, parse_rules
from rqa_common.errors import ConfigError, InvalidError
from tests.unit.helpers import REPO_ROOT

RULES = REPO_ROOT / "config/clause_rules.yaml"


def _data() -> dict:
    return yaml.safe_load(RULES.read_text(encoding="utf-8"))


def _bytes(data: dict) -> bytes:
    return yaml.safe_dump(data, allow_unicode=True).encode("utf-8")


def test_repository_rules_load_with_every_method() -> None:
    rules = load_rules(RULES)
    assert set(rules.methods) == set(METHODS) | set(OPTIONAL_METHODS)
    assert rules.method("law_kr").key_stability == "stable"
    assert rules.method("law_cfr").key_stability == "stable"
    assert rules.method("numbered").key_stability == "positional"
    assert rules.method("whole").key_stability == "positional"
    assert rules.method("numbered").max_depth == 3
    assert rules.circled_prefix == "c"
    assert rules.table_placeholder.format(n=2) == "[표 2]"
    assert rules.raw == RULES.read_bytes().replace(b"\r\n", b"\n")


def test_bundle_default_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    assert load_rules().method("law_kr").clause_labels


def test_unknown_key_is_rejected() -> None:
    data = _data()
    data["methods"]["law_kr"]["typo"] = 1
    with pytest.raises(ConfigError, match="schema"):
        parse_rules(_bytes(data))


def test_bad_key_stability_is_rejected() -> None:
    data = _data()
    data["methods"]["numbered"]["key_stability"] = "maybe"
    with pytest.raises(ConfigError, match="methods/numbered/key_stability"):
        parse_rules(_bytes(data))


def test_missing_method_is_rejected() -> None:
    data = _data()
    del data["methods"]["whole"]
    with pytest.raises(ConfigError):
        parse_rules(_bytes(data))


def test_label_group_is_required() -> None:
    data = _data()
    data["methods"]["law_kr"]["clause_labels"] = ["^제\\d+조"]
    with pytest.raises(ConfigError, match="label"):
        parse_rules(_bytes(data))


def test_broken_regex_is_rejected() -> None:
    data = _data()
    data["methods"]["law_kr"]["context_labels"] = ["^(제"]
    with pytest.raises(ConfigError):
        parse_rules(_bytes(data))


def test_yaml_syntax_error_and_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot parse"):
        parse_rules(b"a: [1, 2")
    with pytest.raises(ConfigError, match="cannot read"):
        load_rules(tmp_path / "none.yaml")


def test_unknown_method_name() -> None:
    with pytest.raises(InvalidError):
        load_rules(RULES).method("no_such_method")


def test_crlf_bytes_hash_like_lf() -> None:
    raw = RULES.read_bytes()
    assert parse_rules(raw.replace(b"\n", b"\r\n")).raw == parse_rules(raw).raw

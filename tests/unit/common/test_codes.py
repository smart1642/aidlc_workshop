"""rqa_common.codes: clause numbers from running text, normalized like clause keys."""

from __future__ import annotations

from typing import Any

import pytest

from rqa_common import codes
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("약사법 시행규칙 제12조의2에 따른 보고 기준은?", ["제12조의2"]),
        ("제 5 조 와 제7조를 비교해 줘", ["제5조", "제7조"]),
        ("What does § 211.68 say about automatic equipment?", ["211.68"]),
        ("Section 3.1.2 of the guideline", ["3.1.2"]),
        ("제3조, 그리고 다시 제3조", ["제3조"]),
        ("숫자만 2024년 12월 31일 기준", []),
        ("버전 12345.6은 번호가 아님", []),
        ("", []),
    ],
)
def test_extract_codes(text: str, expected: list[str]) -> None:
    assert codes.extract_codes(text) == expected


def test_normalize_code_follows_clause_key_rules() -> None:
    assert codes.normalize_code("12 조") == "제12조"
    assert codes.normalize_code("§ 211.68") == "211.68"
    assert codes.normalize_code("1.") == "1"
    assert codes.normalize_code("①") == "c1"


def test_rules_come_from_clause_rules_yaml() -> None:
    rules = codes.load_code_rules()
    assert len(rules.patterns) >= 3
    assert all("label" in p.groupindex for p in rules.patterns)


def _rules(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "normalize": {"circled_prefix": "c", "replace": [], "strip_trailing_dot": True},
        "methods": {
            "law_kr": {"clause_labels": ["^(?P<label>Art\\s*\\d+)(?=\\s|$)"]},
            "law_cfr": {"clause_labels": []},
            "numbered": {"styles": []},
        },
    }
    data.update(over)
    return data


def test_parse_code_rules_with_custom_data() -> None:
    rules = codes.parse_code_rules(_rules())
    assert codes.extract_codes("see Art 4 and Art 10", rules) == ["Art4", "Art10"]


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"normalize": {}},
        _rules(methods={"law_kr": {}}),
        _rules(
            methods={
                "law_kr": {"clause_labels": []},
                "law_cfr": {"clause_labels": []},
                "numbered": {"styles": []},
            }
        ),
        _rules(
            methods={
                "law_kr": {"clause_labels": ["(unclosed"]},
                "law_cfr": {},
                "numbered": {},
            }
        ),
        _rules(methods={"law_kr": {"clause_labels": ["Art\\d+"]}, "law_cfr": {}, "numbered": {}}),
    ],
)
def test_parse_code_rules_rejects_bad_data(data: Any) -> None:
    with pytest.raises(ConfigError):
        codes.parse_code_rules(data)


def test_missing_rules_file(tmp_path: Any) -> None:
    codes.clear_cache()
    with pytest.raises(ConfigError):
        codes.load_code_rules(tmp_path / "none.yaml")

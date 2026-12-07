"""Fake meta.clause rows and KB hits for the tool and agent tests (all values invented)."""

from __future__ import annotations

from typing import Any

KEY = "MFDS/MFDS-GMP-REG/제12조의2"
DOC = "MFDS-GMP-REG"
TEXT_V1 = "제조업자는 중대한 일탈이 발생한 경우 7일 이내에 보고하여야 한다."
TEXT_V2 = "제조업자는 중대한 일탈이 발생한 경우 지체 없이 보고하여야 한다."


def clause_row(
    version_id: str = "2024-08-01",
    *,
    key: str = KEY,
    doc_id: str = DOC,
    source: str = "MFDS",
    valid_from: int = 20240801,
    valid_to: int = 99991231,
    doc_status: str = "final",
    text: str = TEXT_V2,
    window_state: str = "open",
    version_basis: str = "effective",
    number: str = "제12조의2",
) -> dict[str, Any]:
    return {
        "clause_ver_id": key + "@" + version_id,
        "clause_key": key,
        "doc_id": doc_id,
        "version_id": version_id,
        "source": source,
        "version_label": version_id + " 개정",
        "valid_from": valid_from,
        "valid_to": valid_to,
        "doc_status": doc_status,
        "version_basis": version_basis,
        "window_state": window_state,
        "text_sha": "sha256:" + ("a" * 63) + version_id[-1],
        "file_sha": "b" * 64,
        "number": number,
        "source_url": "https://example.org/mfds/gmp",
        "trust": "web_official",
        "published_at": None,
        "effective_override": None,
        "section_path": '["제3장", "제12조의2"]',
        "text": text,
        "text_html": None,
    }


def hit(cvid: str, score: float, piece_no: int = 1, text: str = TEXT_V2) -> dict[str, Any]:
    return {
        "text": "[MFDS | GMP 규정 | 2024-08-01 시행 | 제12조의2 (1/1)]\n" + text,
        "score": score,
        "metadata": {"clause_ver_id": cvid, "piece_no": piece_no, "doc_id": DOC},
    }

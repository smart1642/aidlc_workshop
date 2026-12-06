"""S3 key builders equal received 03 1 paths to the letter (invariant 5)."""

from __future__ import annotations

import pytest

from rqa_common import s3keys
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39

SHA = "4be0" + "0" * 60
PV = "parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d"


def test_raw_keys() -> None:
    assert (
        s3keys.raw_key("MFDS", "MFDS-GMP-REG", SHA, "hwpx") == f"raw/MFDS/MFDS-GMP-REG/{SHA}.hwpx"
    )
    assert s3keys.raw_key("FDA", "21CFR211", SHA, ".pdf") == f"raw/FDA/21CFR211/{SHA}.pdf"
    assert s3keys.raw_meta_key("FDA", "21CFR211", SHA) == f"raw/FDA/21CFR211/{SHA}.meta.json"
    assert s3keys.quarantine_prefix("collect-2026-12-10") == "raw/_quarantine/collect-2026-12-10/"


def test_review_same_label_keys() -> None:
    # Q02 (04-data-model.md 2, D-073): held bodies of same-label changes
    run = "collect-2026-12-10"
    assert (
        s3keys.review_same_label_key(run, "FDA", "21CFR211", SHA, ".pdf")
        == f"review/same_label/run_id={run}/FDA/21CFR211/{SHA}.pdf"
    )
    assert (
        s3keys.review_same_label_meta_key(run, "FDA", "21CFR211", SHA)
        == f"review/same_label/run_id={run}/FDA/21CFR211/{SHA}.meta.json"
    )
    with pytest.raises(InvalidError):
        s3keys.review_same_label_key("../x", "FDA", "21CFR211", SHA, "pdf")
    with pytest.raises(InvalidError):
        s3keys.review_same_label_key(run, "FDA", "21CFR211", "nothex", "pdf")


def test_parsed_and_ocr_keys() -> None:
    assert (
        s3keys.parsed_prefix("MFDS", "MFDS-GMP-REG", SHA, PV)
        == f"parsed/MFDS/MFDS-GMP-REG/{SHA}/{PV}/"
    )
    assert (
        s3keys.ocr_key("MFDS", "MFDS-GMP-REG", SHA)
        == f"parsed/MFDS/MFDS-GMP-REG/{SHA}/_ocr/textract.json"
    )


def test_manifest_and_staging_keys() -> None:
    assert s3keys.manifest_key("collect-2026-12-10") == "manifests/collect-2026-12-10.json"
    for kind in ("parse", "review", "change", "load"):
        assert (
            s3keys.staging_prefix(kind, "ingest-2026-12-10-2")
            == f"staging/{kind}/run_id=ingest-2026-12-10-2/"
        )
    assert (
        s3keys.staging_prefix("crawl", "collect-2026-12-10")
        == "staging/crawl/run_id=collect-2026-12-10/"
    )


def test_curated_keys_match_received_examples() -> None:
    key = s3keys.curated_key("21CFR211", "FDA/21CFR211/211.100(a)@2026-03-01", 1, 1)
    assert key == "curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt"
    piece = s3keys.curated_key("MFDS-GMP-REG", "MFDS/MFDS-GMP-REG/별표1@2024-08-01", 2, 3)
    assert piece == "curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt"
    assert s3keys.curated_meta_key(piece) == piece + ".metadata.json"
    assert s3keys.PRESENCE_KEY == "kg/presence.json"


@pytest.mark.parametrize(
    ("args", "what"),
    [
        (("raw_key", "mfds", "MFDS-GMP-REG", SHA, "pdf"), "lower-case source"),
        (("raw_key", "MFDS", "MFDS-GMP-REG", SHA, "p/df"), "bad extension"),
        (("raw_key", "MFDS", "MFDS-GMP-REG", SHA.upper(), "pdf"), "upper-case sha"),
        (("raw_meta_key", "MFDS", "MFDS GMP", SHA), "space in doc_id"),
        (("parsed_prefix", "MFDS", "MFDS-GMP-REG", SHA, "parse-0.4.0"), "bad parser_version"),
        (("manifest_key", "collect_2026-12-10"), "bad run_id"),
        (("quarantine_prefix", "../x"), "path escape in run_id"),
    ],
)
def test_builders_reject_bad_ids(args: tuple, what: str) -> None:
    fn = getattr(s3keys, args[0])
    with pytest.raises(InvalidError):
        fn(*args[1:])


def test_staging_kind_is_closed_list() -> None:
    with pytest.raises(InvalidError):
        s3keys.staging_prefix("athena", "collect-2026-12-10")


@pytest.mark.parametrize(("piece_no", "n_pieces"), [(0, 1), (2, 1), (1, 0), (True, 1)])
def test_curated_key_piece_bounds(piece_no: int, n_pieces: int) -> None:
    with pytest.raises(InvalidError):
        s3keys.curated_key("21CFR211", "FDA/21CFR211/211.100(a)@2026-03-01", piece_no, n_pieces)


def test_curated_key_doc_mismatch_and_meta_key() -> None:
    with pytest.raises(InvalidError):
        s3keys.curated_key("OTHER-DOC", "FDA/21CFR211/211.100(a)@2026-03-01", 1, 1)
    with pytest.raises(InvalidError):
        s3keys.curated_meta_key("raw/FDA/21CFR211/x.txt")


def test_q10_kg_keys() -> None:
    assert s3keys.VOCAB_QUEUE_KEY == "kg/staging/vocab_queue.jsonl"
    assert s3keys.kg_proposals_key("ingest-2026-12-06") == (
        "kg/proposals/run_id=ingest-2026-12-06/about.jsonl"
    )
    assert (
        s3keys.kg_judgement_key("ingest-2026-12-06")
        == "kg/judgement/run_id=ingest-2026-12-06.jsonl"
    )
    assert s3keys.kg_export_prefix("ingest-2026-12-06-2") == "kg/export/run_id=ingest-2026-12-06-2/"
    with pytest.raises(InvalidError):
        s3keys.kg_judgement_key("../x")
    assert (
        s3keys.kg_sample_key("ABOUT", "ingest-2026-12-06")
        == "kg/staging/samples/ABOUT_ingest-2026-12-06.csv"
    )
    with pytest.raises(InvalidError):
        s3keys.kg_sample_key("ISSUED_BY", "ingest-2026-12-06")

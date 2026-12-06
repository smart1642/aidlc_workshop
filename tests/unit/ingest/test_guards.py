"""Pure Q02 rules (06-collect-dates.md 14.2): shrink, rows hash, host streak, hub matching."""

from __future__ import annotations

import pytest

from ingest.collect import core, guards
from ingest.collect.guards import ShrinkLimits
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError

LIM = ShrinkLimits(prev_min_chars=2000, ratio=0.2)
RUN = "collect-2026-12-04"

# --- shrink ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("prev", "new_chars", "fmt", "expected"),
    [
        ({"text_chars": 5000, "fmt": "pdf"}, 999, "pdf", True),
        ({"text_chars": 5000, "fmt": "pdf"}, 1000, "pdf", False),  # exactly 20%: not under
        ({"text_chars": 1999, "fmt": "pdf"}, 10, "pdf", False),  # previous body too short
        ({"text_chars": 5000, "fmt": "pdf"}, 10, "html", False),  # format changed: exempt
        ({"fmt": "pdf"}, 10, "pdf", False),  # an item written before Q02
        (None, 10, "pdf", False),
    ],
)
def test_shrink(prev: dict[str, object] | None, new_chars: int, fmt: str, expected: bool) -> None:
    assert guards.shrunk(prev, new_chars, fmt, LIM) is expected


def test_shrink_limits_from_thresholds() -> None:
    lim = ShrinkLimits.from_thresholds(thresholds())
    assert (lim.prev_min_chars, lim.ratio) == (2000, 0.2)
    assert thresholds().get_int("collect.host_fail_streak") == 2


# --- rows hash --------------------------------------------------------------------------------

TABLE = "Title  A | 2024-01-01\nTitle B | 2025-02-02\n\n  Title C | 2026-03-03 \n"


def test_rows_hash_ignores_row_order_and_blank_lines() -> None:
    reordered = "Title C | 2026-03-03\nTitle  A |  2024-01-01\n\n\nTitle B | 2025-02-02"
    a = core.content_hash(b"1", TABLE, mode="rows", min_chars=10)
    b = core.content_hash(b"2", reordered, mode="rows", min_chars=10)
    assert a == b
    assert a[1] == "text"
    # text mode sees the order
    assert core.content_hash(b"1", TABLE, min_chars=10) != core.content_hash(
        b"2", reordered, min_chars=10
    )


def test_rows_hash_sees_a_changed_or_repeated_row_and_strips_patterns() -> None:
    base = core.content_hash(b"1", TABLE, mode="rows", min_chars=10)
    changed = TABLE.replace("2025-02-02", "2025-02-03")
    assert core.content_hash(b"1", changed, mode="rows", min_chars=10) != base
    assert core.content_hash(b"1", TABLE + "Title B | 2025-02-02\n", mode="rows", min_chars=10) != (
        base
    )
    stamped = TABLE + "Updated 12:01:02\n"
    assert (
        core.content_hash(
            b"1", stamped, mode="rows", strip_patterns=[r"^Updated .*$"], min_chars=10
        )
        == base
    )
    assert core.rows_for_hash("") == ""


# --- same label policy -------------------------------------------------------------------------


def test_same_label_policy_default_and_values() -> None:
    assert guards.same_label_policy({}) == "auto_r2"
    assert guards.same_label_policy({"same_label_policy": "review"}) == "review"
    with pytest.raises(ValueError, match="nope"):
        guards.same_label_policy({"same_label_policy": "nope"})


# --- host streak --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reason", "effect"),
    [
        ("block_pattern", "count"),
        ("shrink", "count"),
        ("http_429", "count"),
        ("connect_timeout", "count"),
        ("read_timeout", "count"),
        ("dns", "count"),
        ("tls", "count"),
        ("http_403", "keep"),
        ("host_skipped", "keep"),
        ("", "reset"),
        ("http_404", "reset"),
        ("size", "reset"),
    ],
)
def test_streak_effect(reason: str, effect: str) -> None:
    assert guards.streak_effect(reason) == effect


def test_next_state_counts_resets_and_starts_a_new_run() -> None:
    s1 = guards.next_state(None, RUN, "h.example.test", "http_429", "t1")
    assert s1 is not None
    assert (s1["PK"], s1["SK"], s1["streak"], s1["last_failure_reason"]) == (
        "HOST#h.example.test",
        "STATE",
        1,
        "http_429",
    )
    s2 = guards.next_state(s1, RUN, "h.example.test", "block_pattern", "t2")
    assert s2 is not None
    assert s2["streak"] == 2
    assert guards.host_blocked(s2, RUN, 2)
    assert not guards.host_blocked(s2, "collect-2026-12-05", 2)  # the next run starts again
    assert not guards.host_blocked(s1, RUN, 2)
    assert guards.next_state(s2, RUN, "h.example.test", "http_403", "t3") is None
    reset = guards.next_state(s2, RUN, "h.example.test", "", "t3")
    assert reset is not None
    assert reset["streak"] == 0
    assert guards.next_state(reset, RUN, "h.example.test", "", "t4") is None  # already 0
    other = guards.next_state(s2, "collect-2026-12-05", "h.example.test", "dns", "t5")
    assert other is not None
    assert (other["run_id"], other["streak"]) == ("collect-2026-12-05", 1)
    fresh = guards.next_state(s2, "collect-2026-12-05", "h.example.test", "", "t5")
    assert fresh is not None
    assert fresh["streak"] == 0


# --- hub matching -------------------------------------------------------------------------------

HUB = """<html><body>
<a href="/q2r2.pdf">Q2(R2) Validation of Analytical Procedures</a>
<a href="/q2r2a.pdf">Q2(R2)A Annex</a>
<a href="/eq2.pdf">EQ2(R2) other</a>
<a href="/q14.pdf">Q14 Analytical Procedure Development</a>
<a href="#top">Q2(R2)</a>
<a href="/q2r2.pdf">Q2(R2) again</a>
<a href="/annex1.pdf">Annex 1   Manufacture of  Sterile Medicinal Products</a>
<a href="/annex1-old.pdf">Annex 1 Manufacture of Sterile Medicinal Products (2008)</a>
</body></html>"""
BASE = "https://hub.example.test/guidelines/"


def test_doc_code_from_the_title() -> None:
    pattern = r"(?P<code>[A-Z]\d+(?:\([A-Z]\d+\))?)"
    assert guards.doc_code("ICH Q2(R2) Validation", pattern) == "Q2(R2)"
    assert guards.doc_code("Q14 development", r"Q\d+") == "Q14"
    assert guards.doc_code("no code here", r"Q\d+") is None
    assert guards.doc_code("Q14", None) is None


def test_hub_candidates_by_code_is_a_whole_token_and_unique() -> None:
    got = guards.hub_candidates(HUB, BASE, code="Q2(R2)", title="ignored")
    assert got == ["https://hub.example.test/q2r2.pdf"]
    assert guards.hub_candidates(HUB, BASE, code="Q14", title="") == [
        "https://hub.example.test/q14.pdf"
    ]
    assert guards.hub_candidates(HUB, BASE, code="Q99", title="") == []


def test_hub_candidates_by_title_needs_the_same_folded_text() -> None:
    got = guards.hub_candidates(
        HUB, BASE, code=None, title="annex 1 manufacture of sterile medicinal products"
    )
    assert got == ["https://hub.example.test/annex1.pdf"]
    assert guards.hub_candidates(HUB, BASE, code=None, title="") == []


def test_hub_candidates_two_hits_are_returned_for_the_caller_to_refuse() -> None:
    html = '<a href="/a.pdf">Q7 Part A</a><a href="/b.pdf">Q7 Part B</a>'
    assert len(guards.hub_candidates(html, BASE, code="Q7", title="")) == 2


def test_file_id_and_att_key() -> None:
    url = "https://board.example.test/down.do?fileId=F123&seq=1"
    assert guards.file_id(url, r"fileId=(?P<id>[A-Z0-9]+)") == "F123"
    assert guards.file_id(url, r"nothing=(?P<id>\d+)") is None
    assert guards.file_id(url, None) is None
    assert guards.att_sk("F123") == "ATT#F123"


# --- size drop · review line ------------------------------------------------------------------


def test_size_dropped() -> None:
    assert guards.size_dropped(1000, 499, 0.5)
    assert not guards.size_dropped(1000, 500, 0.5)
    assert not guards.size_dropped(None, 1, 0.5)
    assert not guards.size_dropped(0, 1, 0.5)


def test_review_line_id_is_stable_and_shaped_like_parse_lines() -> None:
    a = guards.review_line(
        kind="same_label_changed", run_id=RUN, doc_id="D", reason="same_label_held", file_sha="f"
    )
    b = guards.review_line(
        kind="same_label_changed", run_id=RUN, doc_id="D", reason="same_label_held", file_sha="f"
    )
    c = guards.review_line(
        kind="same_label_changed", run_id="collect-x", doc_id="D", reason="same_label_held"
    )
    assert a["id"] == b["id"] != c["id"]
    assert a["id"].startswith("rv-")
    assert len(a["id"]) == 27
    assert set(a) == {
        "id",
        "kind",
        "doc_id",
        "version_id",
        "clause_ver_id",
        "reason",
        "evidence",
        "run_id",
        "source_url",
        "confidence",
        "impact",
        "payload",
    }


def test_unknown_threshold_key_is_refused() -> None:
    with pytest.raises(ConfigError):
        thresholds().get_int("collect.shrink_nope")


# --- store shapes of the Q02 rows (pure plan_write) ---------------------------------------------


def _rec(**kw: object) -> object:
    from ingest.collect.store import Record

    base: dict[str, object] = {
        "run_id": RUN,
        "source": "FDA",
        "doc_id": "D",
        "site_code": "PUB-FDA-001",
        "url": "https://docs.example.test/a.pdf",
        "kind": "regulation",
        "status": "UNCHANGED",
    }
    base.update(kw)
    return Record(**base)  # type: ignore[arg-type]


def test_revert_puts_latest_back_only_if_it_did_not_move() -> None:
    from ingest.collect.core import Prior
    from ingest.collect.store import plan_write

    old = {"SK": "VER#2026-12-01#aa", "version_id": "2026-12-01", "version_ord": 20261201001}
    old.update(content_hash="aa", file_sha="fa", valid_from=20261201, text_chars=3000)
    rec = _rec(reason="reverted", same_version=old, file_sha="fa", content_hash="aa")
    prior = Prior(latest={"ver_sk": "VER#2026-12-02#bb"}, doc=None, versions=[old])
    plan = plan_write(rec, prior)  # type: ignore[arg-type]
    put = plan.ops[0]["Put"]
    assert put["Item"]["ver_sk"] == old["SK"]
    assert put["Item"]["text_chars"] == 3000
    assert put["ConditionExpression"] == "ver_sk = :cur"
    assert put["ExpressionAttributeValues"] == {":cur": "VER#2026-12-02#bb"}


def test_att_item_goes_with_the_row_and_known_attachment_keeps_latest() -> None:
    from ingest.collect.core import Prior
    from ingest.collect.store import plan_write

    ver = {"SK": "VER#2026-12-01#aa"}
    rec = _rec(file_id="F1", file_sha="fa", same_version=ver)
    ops = plan_write(rec, Prior(latest={"ver_sk": ver["SK"]}, doc=None, versions=[]))  # type: ignore[arg-type]
    att = [o["Put"]["Item"] for o in ops.ops if "Put" in o and o["Put"]["Item"]["SK"] == "ATT#F1"]
    assert att[0]["ver_sk"] == ver["SK"]
    # no body received (known attachment): LATEST is not touched
    rec2 = _rec(reason="known_attachment", same_version=ver)
    ops2 = plan_write(rec2, Prior(latest={"ver_sk": ver["SK"]}, doc=None, versions=[]))  # type: ignore[arg-type]
    assert not any("Update" in o for o in ops2.ops)

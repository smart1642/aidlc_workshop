"""agent/wiring.py with a rerank port (Q11): record -> replay keeps the rerank results."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from agent.wiring import Replayer, fake_wiring, replay_wiring, with_record
from rqa_common.adapters.fake import FakeRerank

ARGS: dict[str, Any] = {"query": "중대한 일탈 보고", "lang": "ko", "top_k": 3}


def _search(wiring: Any) -> dict[str, Any]:
    env = wiring.deps.tools.call_full("search_clauses", ARGS)
    assert env["status"] == "ok"
    return dict(env["result"])


def test_record_and_replay_with_rerank(tmp_path: Path) -> None:
    wiring, _, _ = fake_wiring()
    wiring.deps.tools.deps.rerank = FakeRerank()
    buf = io.StringIO()
    recorded = _search(with_record(wiring, buf))
    assert {i["score_source"] for i in recorded["items"]} == {"rerank"}
    path = tmp_path / "rec.jsonl"
    path.write_text(buf.getvalue(), encoding="utf-8")
    assert Replayer(path).has("rerank")
    replayed = _search(replay_wiring(path))
    assert [i["clause_ver_id"] for i in replayed["items"]] == [
        i["clause_ver_id"] for i in recorded["items"]
    ]
    assert replayed["rerank_fallback"] is False


def test_a_record_without_rerank_replays_without_it(tmp_path: Path) -> None:
    wiring, _, _ = fake_wiring()
    buf = io.StringIO()
    recorded = _search(with_record(wiring, buf))
    path = tmp_path / "rec.jsonl"
    path.write_text(buf.getvalue(), encoding="utf-8")
    assert not Replayer(path).has("rerank")
    replayed = _search(replay_wiring(path))
    assert replayed["items"] == recorded["items"]
    assert {i["score_source"] for i in replayed["items"]} == {"kb"}

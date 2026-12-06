"""Local runs (09-retrieval-agent.md 1.1 "로컬 실행").

    python -m agent.cli ask "질문" [--as-of YYYY-MM-DD] [--fake] [--record FILE | --replay FILE]
    python -m agent.cli tool <name> [--args '{...}'] [--query Q] [--clause-key K]
        [--clause-ver-id V] [--as-of YYYY-MM-DD] [--top-k N] [--fake]

`ask` prints the stage / meta events to stderr (one JSON per line) and the end event JSON to
stdout (`final` also passes contracts/compose_output.schema.json). Without `--fake` or `--replay`
it uses the `aws` profile and needs the Runtime environment variables: run it only where AWS
calls are allowed (a person, never the tests). Exit code: 0 final, 1 abort / error, 2 bad usage.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TextIO

from agent.service import answer, new_ids, parse_request
from agent.wiring import Wiring, fake_wiring, local_deps, replay_wiring, with_record
from rqa_common.errors import RqaError
from tools.run import call_tool

LOCAL_USER = "local-cli"


def _wiring(args: argparse.Namespace) -> Wiring:
    if args.replay:
        return replay_wiring(Path(args.replay))
    if args.fake:
        return fake_wiring()[0]
    from agent.wiring import aws_wiring  # pragma: no cover - AWS only

    return aws_wiring()  # pragma: no cover


def _ask(args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    session_id, query_id = new_ids()
    body: dict[str, Any] = {
        "question": args.question,
        "session_id": session_id,
        "query_id": query_id,
    }
    if args.as_of:
        body["as_of"] = args.as_of
    request = parse_request(body, LOCAL_USER)
    wiring = _wiring(args)
    record_file = None
    if args.record:
        record_file = Path(args.record).open("w", encoding="utf-8")  # noqa: SIM115 - closed below
        wiring = with_record(wiring, record_file)
    end: dict[str, Any] = {}

    def emit(event: dict[str, Any]) -> None:
        nonlocal end
        if event["type"] in ("final", "abort", "error"):
            end = event
            out.write(json.dumps(event, ensure_ascii=False, indent=2) + "\n")
        else:
            err.write(json.dumps(event, ensure_ascii=False) + "\n")

    try:
        with contextlib.redirect_stdout(err):  # JSON log lines go to stderr, stdout stays JSON
            answer(request, wiring, emit)
    finally:
        if record_file is not None:
            record_file.close()
    return 0 if end.get("type") == "final" else 1


def _tool(args: argparse.Namespace, out: TextIO) -> int:
    try:
        tool_args = json.loads(args.args or "{}")
    except ValueError:
        out.write(json.dumps({"error": "--args is not JSON"}) + "\n")
        return 2
    if not isinstance(tool_args, dict):
        out.write(json.dumps({"error": "--args must be a JSON object"}) + "\n")
        return 2
    for key, value in (
        ("query", args.query),
        ("clause_key", args.clause_key),
        ("clause_ver_id", args.clause_ver_id),
        ("as_of", args.tool_as_of),
        ("top_k", args.top_k),
    ):
        if value is not None:
            tool_args[key] = value
    wiring = _wiring(args)
    env = call_tool(args.name, tool_args, local_deps(wiring.deps.tools), for_llm=False)
    out.write(json.dumps(env, ensure_ascii=False, indent=2) + "\n")
    return 0 if env["status"] == "ok" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m agent.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    ask = sub.add_parser("ask", help="one question; events to stderr, end event to stdout")
    ask.add_argument("question")
    ask.add_argument("--as-of", dest="as_of")
    tool = sub.add_parser("tool", help="call one tool alone")
    tool.add_argument("name")
    tool.add_argument("--args", default="{}")
    tool.add_argument("--query")
    tool.add_argument("--clause-key", dest="clause_key")
    tool.add_argument("--clause-ver-id", dest="clause_ver_id")
    tool.add_argument("--as-of", dest="tool_as_of")
    tool.add_argument("--top-k", dest="top_k", type=int)
    for p in (ask, tool):
        p.add_argument("--fake", action="store_true", help="fake corpus and rule-based model")
        p.add_argument("--replay", help="replay a --record file")
    ask.add_argument("--record", help="write every port call to this JSONL file")
    return parser


def main(
    argv: Sequence[str] | None = None, out: TextIO | None = None, err: TextIO | None = None
) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ask":
            return _ask(args, out, err)
        return _tool(args, out)
    except RqaError as e:
        err.write(json.dumps({"error": e.code.value, "message": e.message, "hint": e.hint}) + "\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())

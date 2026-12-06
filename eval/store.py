"""Saving an evaluation run (agent-docs/design/12-eval.md 6.3, EV-05).

One run = `{run, items, metrics}`:

- local file `eval/out/{run_id}.json` (git-ignored) — always;
- `--save all`: Aurora `app.eval_run` then `app.eval_item` (logwriter account, INSERT only,
  04-data-model.md 3: the run row first, then the items in one batch; a duplicate `run_id` fails)
  and the S3 copy `eval/runs/{run_id}/result.json`.

The same values go to every place (acceptance criterion): the file is written from the same dicts
the INSERTs use. Baselines: `eval/baselines/qa_{split}.json` / `dates.json` hold
`{run_id, golden_sha, metrics}` of a reference run; a person commits them by PR (D-060 · D-102).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from eval import runinfo
from rqa_common.errors import ConfigError
from rqa_common.ports import ObjectStore, Sql

BASELINE_DIR = runinfo.REPO / "eval" / "baselines"
RUN_COLUMNS = (
    "run_id",
    "ts",
    "git_sha",
    "profile",
    "models",
    "prompt_ver",
    "kind",
    "parser_version",
    "summary",
)
ITEM_COLUMNS = (
    "run_id",
    "q_id",
    "q_type",
    "expected",
    "actual",
    "scores",
    "router_ok",
    "all_agencies_cited",
    "passed",
)
INSERT_RUN = (
    "INSERT INTO app.eval_run (run_id, ts, git_sha, profile, models, prompt_ver, kind, "
    "parser_version, summary) VALUES (:run_id, CAST(:ts AS timestamptz), :git_sha, :profile, "
    ":models, :prompt_ver, :kind, :parser_version, :summary)"
)
INSERT_ITEM = (
    "INSERT INTO app.eval_item (run_id, q_id, q_type, expected, actual, scores, router_ok, "
    "all_agencies_cited, passed) VALUES (:run_id, :q_id, :q_type, :expected, :actual, :scores, "
    ":router_ok, :all_agencies_cited, :passed)"
)


def s3_key(run_id: str) -> str:
    return "eval/runs/" + run_id + "/result.json"


def local_path(run_id: str) -> Path:
    return runinfo.out_dir() / (run_id + ".json")


def run_params(run: Mapping[str, Any]) -> dict[str, Any]:
    """`app.eval_run` row: `prompt_ver` is a text column, so the per-node map goes as JSON text."""
    row = {c: run.get(c) for c in RUN_COLUMNS}
    if isinstance(row["prompt_ver"], Mapping):
        row["prompt_ver"] = json.dumps(row["prompt_ver"], ensure_ascii=False, sort_keys=True)
    return row


def item_params(run_id: str, items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [{**{c: item.get(c) for c in ITEM_COLUMNS}, "run_id": run_id} for item in items]


def save(
    result: Mapping[str, Any],
    *,
    sql: Sql | None = None,
    object_store: ObjectStore | None = None,
) -> list[str]:
    """Write the run everywhere it goes; returns the places written."""
    run = result["run"]
    run_id = str(run["run_id"])
    path = local_path(run_id)
    if path.exists():
        raise ConfigError(run_id + " is already stored in " + str(path), hint="--run-id")
    places = []
    if sql is not None:
        sql.execute(INSERT_RUN, run_params(run))
        sql.batch(INSERT_ITEM, item_params(run_id, result["items"]))
        places.append("aurora")
    if object_store is not None:
        data = runinfo.dumps(result).encode("utf-8")
        object_store.put(s3_key(run_id), data, content_type="application/json")
        places.append("s3://<data-bucket>/" + s3_key(run_id))
    runinfo.write_json(path, result)
    places.insert(0, str(path))
    return places


def baseline_path(kind: str, split: str | None = None) -> Path:
    name = "dates.json" if kind == "dates" else "qa_" + str(split) + ".json"
    return BASELINE_DIR / name


def load_baseline(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = runinfo.read_json(path)
    if not isinstance(data, dict) or "metrics" not in data or "golden_sha" not in data:
        raise ConfigError(str(path) + ": a baseline holds {run_id, golden_sha, metrics}")
    return data


def baseline_record(result: Mapping[str, Any]) -> dict[str, Any]:
    """What a person copies to eval/baselines/ (by PR) from a reference run."""
    run = result["run"]
    return {
        "run_id": run["run_id"],
        "golden_sha": run["summary"]["golden_sha"],
        "metrics": result["metrics"],
    }

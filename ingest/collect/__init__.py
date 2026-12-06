"""Collect (agent-docs/design/06-collect-dates.md, P02).

Layers: `config` (sources.yaml loader) and `core` (pure checks, hashes, judgement) know no AWS;
`store` writes S3 and the registry through rqa_common ports; `handlers/` are the four Lambdas of
the `rqa-collect` state machine; `cli` (plan/start) and `manual_put` are run by people.
"""

VERSION = "0.1.0"
PRODUCT = "rqa-collector"  # robots product token and User-Agent name (06 9.1, D-028)

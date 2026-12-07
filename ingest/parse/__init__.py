"""Parse (agent-docs/design/07-parse-ingest-kb.md 2~7, P04).

raw/ -> blocks.json -> clauses.json + report.json under
`parsed/{source}/{doc_id}/{file_sha}/{parser_version}/`.

Layers: `rules` (clause_rules.yaml loader), `adapters/` (format -> common blocks; `textract` for
scan pages, Q06), `headers` (running headers / footers), `textfix` (small text rules, hyphens,
translation blocks, 신구조문 대비표, Q06), `tables` (table -> rows, Q06), `split/` (blocks ->
clauses, clause_key normalization; `baseline` fallback in `pipeline`, Q07), `quality`
(report.json), `version` (parser_version), `pipeline` (one document, no AWS), `handler`
(the `rqa-parse-lambda` container entry point), `cli` (local runs).

VERSION is the `parse-{semver}` part of parser_version. Python dependencies of the `parse` group
and rqa_common.dates belong to it (D-039): when their lock changes, raise VERSION and add the new
fingerprint to LOCK_FINGERPRINTS (tests/unit/parse/test_version.py fails until you do).
"""

VERSION = "0.4.0"
# parse semver -> fingerprint of the locked `parse` group + rqa_common.dates.DATES_VERSION
# (ingest.parse.version.lock_fingerprint). One entry per released semver, newest last.
LOCK_FINGERPRINTS = {
    "0.1.0": "340cafaf51aea4d1",  # rqa_common.dates P02 placeholder (DATES_VERSION p02-placeholder)
    "0.2.0": "aff6e67b0c888de4",  # rqa_common.dates P03 engine (DATES_VERSION p03-1)
    "0.3.0": "aff6e67b0c888de4",  # Q06 Textract scan pages + 14 rules (same lock, D-039)
    "0.4.0": "aff6e67b0c888de4",  # Q07 general-rule fallback `baseline` (same lock)
}

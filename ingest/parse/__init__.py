"""Parse (agent-docs/design/07-parse-ingest-kb.md 2~7, P04).

raw/ -> blocks.json -> clauses.json + report.json under
`parsed/{source}/{doc_id}/{file_sha}/{parser_version}/`.

Layers: `rules` (clause_rules.yaml loader), `adapters/` (format -> common blocks), `headers`
(running headers / footers), `split/` (blocks -> clauses, clause_key normalization), `quality`
(report.json), `version` (parser_version), `pipeline` (one document, no AWS), `handler`
(the `rqa-parse-lambda` container entry point), `cli` (local runs).

VERSION is the `parse-{semver}` part of parser_version. Python dependencies of the `parse` group
and rqa_common.dates belong to it (D-039): when their lock changes, raise VERSION and add the new
fingerprint to LOCK_FINGERPRINTS (tests/unit/parse/test_version.py fails until you do).
"""

VERSION = "0.1.0"
# parse semver -> fingerprint of the locked `parse` group + rqa_common.dates.DATES_VERSION
# (ingest.parse.version.lock_fingerprint). One entry per released semver, newest last.
LOCK_FINGERPRINTS = {
    "0.1.0": "340cafaf51aea4d1",
}

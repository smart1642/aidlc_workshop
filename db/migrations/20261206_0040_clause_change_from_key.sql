-- 0040 meta.clause_change.from_key (Q08, D-128): the old side's clause_key of a compared pair.
-- Added column only (nullable, 05-contracts.md 10): the received DDL keys a row by the new key,
-- so a renumbered / similarity / LLM pair needs the old key to rebuild its SUPERSEDES edge and to
-- show the diff. NULL for `added` rows; equal to clause_key for `deleted` rows.
ALTER TABLE meta.clause_change ADD COLUMN IF NOT EXISTS from_key text;

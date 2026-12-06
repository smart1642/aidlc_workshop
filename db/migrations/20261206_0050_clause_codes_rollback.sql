-- Rollback of 0050: drop the GIN index and the column (values are rebuilt by the next load).
DROP INDEX IF EXISTS meta.clause_codes_gin;
ALTER TABLE meta.clause DROP COLUMN IF EXISTS codes;

-- 0050 Q11: meta.clause.codes text[] + GIN (04-data-model.md 4 · 7, D-060 · D-130).
-- Values: rqa_common.codes.clause_codes(number) = the dotted code and its upper prefixes
-- (`211.100(a)` -> {211.100.a, 211.100, 211}). Filled by the clause load (Glue rqa-load); a row
-- without values (NULL) is still found through `number` by search_clauses until it is filled.
-- Additive only: the column is nullable and existing grants (table level) cover it.
ALTER TABLE meta.clause ADD COLUMN IF NOT EXISTS codes text[];
CREATE INDEX IF NOT EXISTS clause_codes_gin ON meta.clause USING gin (codes);

-- Rollback of 0170: drop the pattern decision table (its grants go with it).
REVOKE INSERT ON app.pattern_decision FROM rqa_app;
DROP TABLE IF EXISTS app.pattern_decision;

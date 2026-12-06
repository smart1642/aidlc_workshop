-- Rollback of 0001: drop the schemas in reverse order. Run by hand only (never on stack delete).
-- rqa_test and bedrock_integration only after the knowledge base is gone (04-data-model.md 4.1).
-- Dropping meta also drops the migration ledger meta.schema_migration.
DROP SCHEMA IF EXISTS rqa_test CASCADE;
DROP SCHEMA IF EXISTS bedrock_integration CASCADE;
DROP SCHEMA IF EXISTS app CASCADE;
DROP SCHEMA IF EXISTS review CASCADE;
DROP SCHEMA IF EXISTS kg CASCADE;
DROP SCHEMA IF EXISTS meta CASCADE;
DROP EXTENSION IF EXISTS vector;

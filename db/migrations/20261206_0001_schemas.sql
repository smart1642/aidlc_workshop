-- 0001 schemas and extensions (agent-docs/design/04-data-model.md 4.1, received 03 3.2).
-- One statement per line ending in ";" (the runner splits on it; no DO $$ blocks).
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS meta;
CREATE SCHEMA IF NOT EXISTS kg;
CREATE SCHEMA IF NOT EXISTS review;
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS bedrock_integration;
CREATE SCHEMA IF NOT EXISTS rqa_test;

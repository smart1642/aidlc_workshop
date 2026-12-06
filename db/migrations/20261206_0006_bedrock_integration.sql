-- 0006 bedrock_integration: knowledge base vector store (04-data-model.md 4.2, received 03 3.8).
-- Created in P01, filled by the knowledge base in P05. Column names follow the AWS "Aurora as a
-- knowledge base vector store" example (to be compared line by line at deploy time).
CREATE TABLE bedrock_integration.bedrock_kb (
  id              uuid PRIMARY KEY,
  embedding       vector(1024),
  chunks          text,
  metadata        json,
  custom_metadata jsonb
);
CREATE INDEX bedrock_kb_embedding_hnsw ON bedrock_integration.bedrock_kb USING hnsw (embedding vector_cosine_ops);
CREATE INDEX bedrock_kb_chunks_gin ON bedrock_integration.bedrock_kb USING gin (to_tsvector('simple', chunks));
CREATE INDEX bedrock_kb_custom_md_gin ON bedrock_integration.bedrock_kb USING gin (custom_metadata);

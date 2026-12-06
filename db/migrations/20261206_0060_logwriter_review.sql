-- 0060 Q12: the agent's review node writes review.item as rqa_logwriter (04-data-model.md 5,
-- 09-retrieval-agent.md 9.1, D-053). One INSERT grant: no SELECT / UPDATE, so the node writes
-- INSERT ... ON CONFLICT DO NOTHING (no conflict target: naming one needs SELECT) and never
-- reads or changes the queue.
GRANT USAGE ON SCHEMA review TO rqa_logwriter;
GRANT INSERT ON review.item TO rqa_logwriter;

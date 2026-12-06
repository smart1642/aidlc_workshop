-- 0120 Q18: index of the web's daily request count (11-web.md 11, D-057 · D-154).
-- `POST /api/chat` counts app.query_log rows WHERE user_sub = :sub AND ts >= Seoul midnight.
-- Additive only: one index, no column change.
CREATE INDEX IF NOT EXISTS query_log_user_ts_idx ON app.query_log (user_sub, ts DESC);

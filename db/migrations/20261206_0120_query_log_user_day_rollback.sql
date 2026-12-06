-- Rollback of 0120: drop the daily count index.
DROP INDEX IF EXISTS app.query_log_user_ts_idx;

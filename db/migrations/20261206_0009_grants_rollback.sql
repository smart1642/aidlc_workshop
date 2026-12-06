-- Rollback of 0009: take back every grant of 0009. The users stay (the custom resource owns them).
ALTER DEFAULT PRIVILEGES IN SCHEMA app REVOKE SELECT ON TABLES FROM rqa_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg REVOKE SELECT, INSERT, UPDATE ON TABLES FROM rqa_etl;
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg REVOKE SELECT ON TABLES FROM rqa_readonly, rqa_app;
REVOKE SELECT ON ALL TABLES IN SCHEMA meta, kg FROM rqa_readonly;
REVOKE USAGE ON SCHEMA meta, kg FROM rqa_readonly;
REVOKE INSERT ON app.query_log, app.eval_run, app.eval_item FROM rqa_logwriter;
REVOKE USAGE ON SCHEMA app FROM rqa_logwriter;
REVOKE INSERT ON review.decision FROM rqa_app;
REVOKE SELECT ON ALL TABLES IN SCHEMA meta, kg, app, review FROM rqa_app;
REVOKE USAGE ON SCHEMA meta, kg, app, review FROM rqa_app;
REVOKE ALL ON SCHEMA rqa_test FROM rqa_etl;
REVOKE SELECT ON review.decision FROM rqa_etl;
REVOKE SELECT, INSERT ON review.item FROM rqa_etl;
REVOKE SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA meta, kg FROM rqa_etl;
REVOKE USAGE ON SCHEMA meta, kg, review FROM rqa_etl;
REVOKE SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA bedrock_integration FROM rqa_kb;
REVOKE USAGE ON SCHEMA bedrock_integration FROM rqa_kb;
GRANT USAGE ON SCHEMA public TO PUBLIC;

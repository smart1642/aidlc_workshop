-- 0009 grants for the 5 DB users (04-data-model.md 5, received 03 4). The users themselves are
-- created by the AuroraDdl custom resource before migrations run; their passwords come from the
-- secrets rqa/aurora-{kb,etl,app,logwriter,readonly} and never appear in a file.
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA bedrock_integration TO rqa_kb;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA bedrock_integration TO rqa_kb;
GRANT USAGE ON SCHEMA meta, kg, review TO rqa_etl;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA meta, kg TO rqa_etl;
GRANT SELECT, INSERT ON review.item TO rqa_etl;
GRANT SELECT ON review.decision TO rqa_etl;
GRANT ALL ON SCHEMA rqa_test TO rqa_etl;
GRANT USAGE ON SCHEMA meta, kg, app, review TO rqa_app;
GRANT SELECT ON ALL TABLES IN SCHEMA meta, kg, app, review TO rqa_app;
GRANT INSERT ON review.decision TO rqa_app;
GRANT USAGE ON SCHEMA app TO rqa_logwriter;
GRANT INSERT ON app.query_log, app.eval_run, app.eval_item TO rqa_logwriter;
GRANT USAGE ON SCHEMA meta, kg TO rqa_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA meta, kg TO rqa_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg GRANT SELECT ON TABLES TO rqa_readonly, rqa_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg GRANT SELECT, INSERT, UPDATE ON TABLES TO rqa_etl;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT SELECT ON TABLES TO rqa_app;

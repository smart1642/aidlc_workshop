-- 0170 Q19: pattern approval decisions (11-web.md 9.1, 04-data-model.md 3, D-090 · D-172).
-- Additive table outside the received DDL. One row per decision on a `date_rules` draft of
-- config/sources.yaml; rows are only added (no UPDATE / DELETE grant anywhere). SELECT for
-- rqa_app comes from the `app` default privileges of 0009; the one new grant is INSERT.
CREATE TABLE IF NOT EXISTS app.pattern_decision (
  site_code text NOT NULL,
  rule_hash text NOT NULL,
  decision  text NOT NULL,
  memo      text,
  pr_url    text,
  user_sub  text NOT NULL,
  ts        timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (site_code, rule_hash, ts),
  CHECK (decision IN ('approve', 'reject', 'memo')),
  CHECK (rule_hash ~ '^[0-9a-f]{16}$')
);
GRANT INSERT ON app.pattern_decision TO rqa_app;

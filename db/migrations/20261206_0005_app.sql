-- 0005 app: query log and evaluation runs (04-data-model.md 4.2, received 03 3.7).
CREATE TABLE app.query_log (
  id                   text PRIMARY KEY,
  ts                   timestamptz NOT NULL DEFAULT now(),
  session_id           text NOT NULL,
  user_sub             text NOT NULL,
  q_type               text,
  tools                jsonb,
  n_tool_calls         int,
  n_llm_calls          int,
  latency_ms           int,
  tokens               jsonb,
  cannot_answer        bool,
  cannot_answer_reason text,
  citations            jsonb,
  model_cfg            jsonb,
  trace_id             text,
  question             text,                                 -- proposed
  intent               jsonb,                                -- proposed
  answer_basis         jsonb,                                -- proposed
  abort_reason         text                                  -- proposed
);
CREATE INDEX query_log_ts_idx ON app.query_log (ts DESC);
CREATE TABLE app.eval_run (
  run_id         text PRIMARY KEY,
  ts             timestamptz NOT NULL DEFAULT now(),
  git_sha        text,
  profile        text,
  models         jsonb,
  prompt_ver     text,
  kind           text NOT NULL DEFAULT 'qa',                 -- proposed
  parser_version text,                                       -- proposed
  summary        jsonb                                       -- proposed
);
CREATE TABLE app.eval_item (
  run_id             text NOT NULL REFERENCES app.eval_run(run_id),
  q_id               text NOT NULL,
  q_type             text,
  expected           jsonb,
  actual             jsonb,
  scores             jsonb,
  router_ok          bool,
  all_agencies_cited bool,
  passed             bool,
  PRIMARY KEY (run_id, q_id)
);

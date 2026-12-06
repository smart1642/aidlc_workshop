-- 0002 meta: clause text and clause changes (04-data-model.md 4.2, received 03 3.3 · 3.4).
-- Column names and order are the received DDL; "proposed" columns are marked as there.
CREATE TABLE meta.clause (
  clause_ver_id      text PRIMARY KEY,
  clause_key         text NOT NULL,
  doc_id             text NOT NULL,
  version_id         text NOT NULL,
  text               text NOT NULL,
  text_html          text,
  text_sha           text NOT NULL,
  valid_from         int  NOT NULL,
  valid_to           int  NOT NULL DEFAULT 99991231,
  doc_status         text NOT NULL,
  effective_override date,
  file_sha           text NOT NULL,
  parsed_prefix      text NOT NULL,
  source             text NOT NULL,                          -- proposed
  version_label      text,                                   -- proposed
  version_basis      text NOT NULL,                          -- proposed
  published_at       date,                                   -- proposed
  window_state       text NOT NULL,                          -- proposed
  section_path       text[] NOT NULL DEFAULT '{}',           -- proposed
  number             text,                                   -- proposed
  lang               text,                                   -- proposed
  source_url         text,                                   -- proposed
  trust              text NOT NULL DEFAULT 'web_official',   -- proposed
  rules_reviewed     boolean,                                -- proposed (filled from phase 2)
  run_id             text NOT NULL,                          -- proposed
  updated_at         timestamptz NOT NULL DEFAULT now()      -- proposed
);
CREATE INDEX clause_key_idx ON meta.clause (clause_key, valid_from);
CREATE INDEX clause_doc_ver_idx ON meta.clause (doc_id, version_id);
CREATE INDEX clause_status_idx ON meta.clause (doc_status);
CREATE TABLE meta.clause_change (
  clause_key      text NOT NULL,
  from_ver        text NOT NULL DEFAULT '',
  to_ver          text NOT NULL DEFAULT '',
  change_type     text NOT NULL,
  match_method    text,
  match_score     real,
  change_class    text,
  summary         text,
  evidence_from   text,
  evidence_to     text,
  model           text,
  prompt_version  text,
  confidence      real,
  run_id          text NOT NULL,
  doc_id          text NOT NULL,                             -- proposed
  created_at      timestamptz NOT NULL DEFAULT now(),        -- proposed
  PRIMARY KEY (clause_key, from_ver, to_ver)
);
CREATE INDEX clause_change_doc_idx ON meta.clause_change (doc_id, to_ver);

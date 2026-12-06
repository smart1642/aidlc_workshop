-- 0004 review: review queue and decisions (04-data-model.md 4.2, received 03 3.6, proposed DDL).
CREATE TABLE review.item (
  id            text PRIMARY KEY,
  kind          text NOT NULL,
  doc_id        text,
  version_id    text,
  clause_ver_id text,
  reason        text NOT NULL,
  evidence      text,
  run_id        text NOT NULL,
  source_url    text,
  confidence    real,
  impact        text,
  payload       jsonb NOT NULL DEFAULT '{}',
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX review_item_kind_idx ON review.item (kind, created_at DESC);
CREATE TABLE review.decision (
  item_id  text NOT NULL REFERENCES review.item(id),
  decision text NOT NULL,
  memo     text,
  pr_url   text,
  user_sub text NOT NULL,
  ts       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (item_id, ts)
);
